"""A pretend cluster for tests: the part of the Kubernetes API that Rosarium uses, on 127.0.0.1.

It remembers which fields belong to whom, as server-side apply does. Real k3s stays the judge:
`tools/cluster-test.py` checks the same things there.
"""
import base64
import copy
import http.server
import json
import os
import socket
import ssl
import subprocess
import threading
import time
import uuid

KINDS = {
    "/api/v1": [("Namespace", "namespaces", False), ("ConfigMap", "configmaps", True), ("Secret", "secrets", True), ("Service", "services", True), ("ServiceAccount", "serviceaccounts", True),
                ("PersistentVolumeClaim", "persistentvolumeclaims", True), ("PersistentVolume", "persistentvolumes", False), ("Pod", "pods", True)],
    "/apis/apps/v1": [("Deployment", "deployments", True), ("StatefulSet", "statefulsets", True), ("DaemonSet", "daemonsets", True)],
    "/apis/batch/v1": [("Job", "jobs", True), ("CronJob", "cronjobs", True)],
    "/apis/networking.k8s.io/v1": [("Ingress", "ingresses", True), ("NetworkPolicy", "networkpolicies", True)],
    "/apis/rbac.authorization.k8s.io/v1": [("Role", "roles", True), ("RoleBinding", "rolebindings", True), ("ClusterRole", "clusterroles", False), ("ClusterRoleBinding", "clusterrolebindings", False)],
    "/apis/storage.k8s.io/v1": [("StorageClass", "storageclasses", False)],
    "/apis/apiextensions.k8s.io/v1": [("CustomResourceDefinition", "customresourcedefinitions", False)],
}
SKIPPED = {("apiVersion",), ("kind",), ("metadata", "name"), ("metadata", "namespace"), ("metadata", "uid"), ("metadata", "resourceVersion")}


def fields(value, path=()):
    """The places in an object, with the members of a named list by their name."""
    if isinstance(value, dict) and value:
        return {p for key, one in value.items() for p in fields(one, path + (key,))} - SKIPPED
    if is_named(value):
        return {p for one in value for p in fields(one, path + ("[" + one["name"] + "]",))}
    return {path}


def is_named(value):
    return isinstance(value, list) and bool(value) and all(isinstance(one, dict) and "name" in one for one in value)


def nested(places):
    """Places as the cluster writes them in `fieldsV1`."""
    out = {}
    for path in places:
        at = out
        for part in path:
            at = at.setdefault('k:{"name":"' + part[1:-1] + '"}' if part.startswith("[") else "f:" + part, {})
    return out


def places_of(nest, path=()):
    if not nest:
        return {path}
    return {p for key, one in nest.items() if key != "." for p in places_of(one, path + (("[" + json.loads(key[2:])["name"] + "]") if key.startswith("k:") else key[2:],))}


def read(value, path):
    for part in path:
        if part.startswith("[") and isinstance(value, list):
            value = next((one for one in value if one.get("name") == part[1:-1]), None)
        elif isinstance(value, dict):
            value = value.get(part)
        else:
            return None
    return value


def write(value, path, new):
    for i, part in enumerate(path):
        last = i == len(path) - 1
        if part.startswith("["):
            found = next((one for one in value if one.get("name") == part[1:-1]), None)
            if found is None:
                found = {"name": part[1:-1]}
                value.append(found)
            value = found
        elif last:
            value[part] = copy.deepcopy(new)
        else:
            if not isinstance(value.get(part), (dict, list)):
                value[part] = [] if path[i + 1].startswith("[") else {}
            value = value[part]


def remove(value, path):
    parent = read(value, path[:-1])
    part = path[-1]
    if part.startswith("["):
        if isinstance(parent, list):
            parent[:] = [one for one in parent if one.get("name") != part[1:-1]]
    elif isinstance(parent, dict):
        parent.pop(part, None)
        if len(path) > 1 and (not parent or part == "name"):
            remove(value, path[:-1])


class Cluster:
    def __init__(self, folder, port, token="token-of-the-pretend-cluster"):
        self.folder, self.port, self.token = folder, port, token
        self.objects, self.lock, self.count = {}, threading.RLock(), 100
        self.asked, self.changed, self.trouble, self.sockets = [], [], None, set()
        self.not_ready = lambda one: "broken" in json.dumps(one.get("spec", {}))
        self.put("/api/v1/namespaces/default", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "default"}})
        self.make_certificate()

    # --- for tests -----------------------------------------------------------------------------

    def put(self, path, value, manager="kubectl", new=True):
        """Makes or replaces an object as somebody else would."""
        with self.lock:
            value = copy.deepcopy(value)
            old = self.objects.get(path)
            meta = value.setdefault("metadata", {})
            meta.setdefault("name", path.split("/")[-1])
            if old is None or new:
                meta["uid"], meta["creationTimestamp"] = str(uuid.uuid4()), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                meta["managedFields"] = [entry(manager, "Update", value["apiVersion"], fields(value))]
            self.store(path, value)

    def edit(self, path, place, new, manager="kubectl-edit"):
        """Changes one field by hand."""
        with self.lock:
            value = self.objects[path]
            write(value, place, new)
            owners = value["metadata"].setdefault("managedFields", [])
            for m in owners:
                m["fieldsV1"] = nested(places_of(m["fieldsV1"]) - {tuple(place)})
            owners.append(entry(manager, "Update", value["apiVersion"], {tuple(place)}))
            self.store(path, value)

    def get(self, path):
        with self.lock:
            return copy.deepcopy(self.objects.get(path))

    def all(self):
        with self.lock:
            return copy.deepcopy(self.objects)

    def written(self):
        """Changes when Rosarium writes anything."""
        return len(self.changed)

    def access(self):
        with open(os.path.join(self.folder, "api-ca.pem")) as file:
            return {"server": f"https://127.0.0.1:{self.port}", "ca": file.read(), "token": self.token}

    # --- the API -------------------------------------------------------------------------------

    def store(self, path, value):
        self.count += 1
        value["metadata"]["resourceVersion"] = str(self.count)
        self.objects[path] = value
        self.settle(path, value)

    def settle(self, path, value):
        """What the programs inside a cluster would do."""
        kind, spec = value.get("kind"), value.get("spec", {})
        value["metadata"].setdefault("generation", 1)
        good = not self.not_ready(value)
        if kind in ("Deployment", "StatefulSet"):
            wanted = spec.get("replicas", 1)
            ready = wanted if good else 0
            value["status"] = {"observedGeneration": value["metadata"]["generation"], "replicas": wanted, "updatedReplicas": wanted, "readyReplicas": ready, "availableReplicas": ready}
        elif kind == "DaemonSet":
            value["status"] = {"observedGeneration": value["metadata"]["generation"], "desiredNumberScheduled": 1, "updatedNumberScheduled": 1, "numberAvailable": 1 if good else 0}
        elif kind == "Job":
            value["status"] = {"conditions": [{"type": "Complete" if good else "Failed", "status": "True"}]}
        elif kind == "PersistentVolumeClaim":
            value["status"] = {"phase": "Bound"}
        elif kind == "CustomResourceDefinition":
            value["status"] = {"conditions": [{"type": "Established", "status": "True"}]}

    def kinds(self, base):
        found = list(KINDS.get(base, []))
        for one in self.objects.values():
            if one.get("kind") == "CustomResourceDefinition":
                s = one["spec"]
                found += [(s["names"]["kind"], s["names"]["plural"], s["scope"] == "Namespaced") for v in s["versions"] if base == f"/apis/{s['group']}/{v['name']}"]
        return found

    def list_at(self, path):
        """The objects below a list address such as `/api/v1/namespaces/web/pods` or `/api/v1/pods`."""
        parts = path.strip("/").split("/")
        base = "/" + "/".join(parts[:2] if parts[0] == "api" else parts[:3])
        rest = path[len(base):].strip("/").split("/")
        plural = rest[-1]
        kind = next((k for k in self.kinds(base) if k[1] == plural), None)
        if kind is None or len(rest) not in (1, 3):
            return None
        head = f"{base}/namespaces/{rest[1]}/{plural}/" if len(rest) == 3 else base + "/"
        return {"kind": kind[0] + "List", "apiVersion": base.split("/", 2)[2], "metadata": {"resourceVersion": str(self.count)},
                "items": [o for p, o in self.objects.items() if p.startswith(head) and p.split("/")[-2] == plural and (len(rest) == 3 or p.count("/") in (base.count("/") + 2, base.count("/") + 4))]}

    def one_store(self, path):
        """All versions of a type show the same objects."""
        for one in self.objects.values():
            if one.get("kind") == "CustomResourceDefinition":
                s = one["spec"]
                for v in s["versions"]:
                    head = f"/apis/{s['group']}/{v['name']}/"
                    if path.startswith(head) and s["names"]["plural"] in path[len(head):].split("/"):
                        return f"/apis/{s['group']}/{s['versions'][0]['name']}/" + path[len(head):]
        return path

    def answer(self, method, path, query, body):
        with self.lock:
            path = self.one_store(path)
            if method == "GET":
                groups = [b for b in KINDS if b == path] or [1 for o in self.objects.values() if o.get("kind") == "CustomResourceDefinition" and path.startswith(f"/apis/{o['spec']['group']}/") and path.count("/") == 3]
                if groups:
                    return 200, {"kind": "APIResourceList", "resources": [{"name": p, "kind": k, "namespaced": s, "verbs": ["get", "list", "patch", "delete"]} for k, p, s in self.kinds(path)]}
                if path == "/apis":
                    return 200, {"kind": "APIGroupList", "groups": [{"name": b.split("/")[2], "versions": [{"groupVersion": b[6:], "version": b.split("/")[3]}], "preferredVersion": {"version": b.split("/")[3]}} for b in KINDS if b.startswith("/apis/")]}
                versions = [v["name"] for o in self.objects.values() if o.get("kind") == "CustomResourceDefinition" and path == f"/apis/{o['spec']['group']}" for v in o["spec"]["versions"]]
                if versions:
                    return 200, {"kind": "APIGroup", "versions": [{"version": v} for v in sorted(set(versions))]}
                if path in self.objects:
                    return 200, self.objects[path]
                found = self.list_at(path)
                # For a group that it does not know, a real cluster answers with plain text.
                return (200, found) if found else (404, status(404, "not found") if any(path.startswith(b + "/") for b in KINDS) else "404 page not found")
            if method == "POST":
                return self.make(path, query, json.loads(body))
            if method == "PATCH" and body.startswith("["):
                return self.patch_owners(path, json.loads(body))
            if method == "PATCH":
                return self.patch(path, query, json.loads(body))
            if method == "DELETE":
                one = self.objects.get(path)
                if one is None:
                    return 404, status(404, "not found")
                wanted = (json.loads(body) if body else {}).get("preconditions", {}).get("uid")
                if wanted and wanted != one["metadata"]["uid"]:
                    return 409, status(409, "the UID is another one")
                self.changed.append(("DELETE", path))
                self.delete(path)
                return 200, status(200, "deleted")
        return 405, status(405, "no")

    def delete(self, path):
        one = self.objects[path]
        if one["metadata"].get("finalizers"):
            one["metadata"]["deletionTimestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            return
        del self.objects[path]
        inside = path + "/" if one["kind"] == "Namespace" else None
        if one["kind"] == "CustomResourceDefinition":
            s = one["spec"]
            for p in [p for p in self.objects if p.startswith(f"/apis/{s['group']}/") and p.split("/")[-2] == s["names"]["plural"]]:
                self.objects.pop(p, None)
        if inside:
            name = path.split("/")[-1]
            for p in [p for p in self.objects if f"/namespaces/{name}/" in p]:
                self.objects.pop(p, None)

    def make(self, path, query, body):
        """Only for an object that is not there. Its fields belong to the maker, as after any other change."""
        path += "/" + body["metadata"]["name"]
        if path in self.objects:
            return 409, status(409, "already exists")
        code, new = self.patch(path, query, body)
        if code == 201:
            new["metadata"]["managedFields"][0]["operation"] = "Update"
            self.changed[-1] = ("POST", path)
        return code, new

    def patch_owners(self, path, steps):
        """The only JSON patch that Rosarium sends: other owners for the same fields."""
        one = self.objects.get(path)
        if one is None:
            return 404, status(404, "not found")
        if [s["path"] for s in steps] != ["/metadata/resourceVersion", "/metadata/managedFields"] or steps[0]["value"] != one["metadata"]["resourceVersion"]:
            return 409, status(409, "the test failed")
        one["metadata"]["managedFields"] = steps[1]["value"]
        self.store(path, one)
        return 200, one

    def patch(self, path, query, body):
        parts = path.split("/")
        base = "/".join(parts[:3] if parts[1] == "api" else parts[:4])
        rest = path[len(base):].strip("/").split("/")
        kind = next((k for k in self.kinds(base) if k[1] == rest[-2]), None)
        if kind is None or kind[2] != (len(rest) == 4):
            return 404, status(404, "the server could not find the requested resource")
        if len(rest) == 4 and f"/api/v1/namespaces/{rest[1]}" not in self.objects:
            return 404, status(404, f'namespaces "{rest[1]}" not found')
        meta = body.get("metadata", {})
        if body.get("kind") != kind[0] or meta.get("name") != rest[-1] or (len(rest) == 4 and meta.get("namespace") != rest[1]):
            return 400, status(400, "the object does not fit the address")
        for key, one in (body.get("data") or {}).items() if kind[0] in ("ConfigMap", "Secret") else []:
            if not isinstance(one, str):
                return 500, status(500, f"failed to create typed patch object: .data.{key}: expected string, got {one!r}")
            try:
                base64.b64decode(one if kind[0] == "Secret" else "", validate=True)
            except ValueError:
                return 500, status(500, f"failed to convert new object (web/{meta['name']}; /v1, Kind=Secret) to proper version (/v1): illegal base64 data: {one}")
        if kind[0] in ("Deployment", "StatefulSet") and "selector" not in body.get("spec", {}):
            return 422, status(422, f'{kind[0]} "{rest[-1]}" is invalid: spec.selector: Required value', "spec.selector")
        old, dry, force, manager = self.objects.get(path), "dryRun" in query, query.get("force") == "true", query["fieldManager"]
        if old is None and "uid" in meta:
            return 409, status(409, "the UID is there, but the object is not")
        if old is not None and meta.get("uid", old["metadata"]["uid"]) != old["metadata"]["uid"]:
            return 409, status(409, "the UID is another one")
        new = copy.deepcopy(old) if old else {"apiVersion": body["apiVersion"], "kind": body["kind"], "metadata": {k: meta[k] for k in ("name", "namespace") if k in meta}}
        owners = new["metadata"].setdefault("managedFields", [])
        mine = next((m for m in owners if m["manager"] == manager and m["operation"] == "Apply"), None)
        wanted = fields(body)
        for m in owners:
            if m is mine:
                continue
            taken = places_of(m["fieldsV1"]) & wanted
            different = {p for p in taken if read(old, p) != read(body, p)}
            if different and not force:
                return 409, status(409, f"conflict with {m['manager']}")
            m["fieldsV1"] = nested(places_of(m["fieldsV1"]) - different)
        others = {p for m in owners if m is not mine for p in places_of(m["fieldsV1"])}
        for p in places_of(mine["fieldsV1"]) - wanted - others if mine else []:
            remove(new, p)
        for p in sorted(wanted):
            write(new, p, read(body, p))
        for p in {p[:i] for p in wanted for i, part in enumerate(p) if part.startswith("[")}:
            names = [one["name"] for one in read(body, p)]
            read(new, p).sort(key=lambda one: names.index(one["name"]) if one["name"] in names else len(names))
        if mine is None:
            mine = entry(manager, "Apply", body["apiVersion"], wanted)
            owners.append(mine)
        mine["fieldsV1"] = nested(wanted)
        new["metadata"]["managedFields"] = [m for m in owners if m["fieldsV1"]]
        for place in {"Deployment": [("spec", "selector")], "StatefulSet": [("spec", "selector"), ("spec", "volumeClaimTemplates")], "Job": [("spec", "template")], "PersistentVolumeClaim": [("spec", "storageClassName"), ("spec", "accessModes")]}.get(kind[0], []):
            if old and read(old, place) != read(new, place):
                return 422, status(422, f'{kind[0]} "{rest[-1]}" is invalid: {".".join(place)}: Invalid value: field is immutable', ".".join(place))
        same = old is not None and all(new.get(k) == old.get(k) for k in set(new) | set(old) if k not in ("status",))
        if old is None:
            new["metadata"].update({"uid": str(uuid.uuid4()), "creationTimestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "generation": 1})
        elif new.get("spec") != old.get("spec"):
            new["metadata"]["generation"] = old["metadata"].get("generation", 1) + 1
        if not dry and not same:
            self.store(path, new)
            self.changed.append(("PATCH", path))
        return 200 if old else 201, new

    # --- the server ----------------------------------------------------------------------------

    def make_certificate(self):
        def openssl(*words):
            subprocess.run(["openssl", *words], check=True, capture_output=True, cwd=self.folder)

        with open(os.path.join(self.folder, "ext"), "w") as file:
            file.write("subjectAltName=IP:127.0.0.1\n")
        openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", "api-ca.key", "-out", "api-ca.pem", "-days", "2",
                "-subj", "/CN=pretend", "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign")
        openssl("req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", "api.key", "-out", "api.csr", "-subj", "/CN=api")
        openssl("x509", "-req", "-in", "api.csr", "-CA", "api-ca.pem", "-CAkey", "api-ca.key", "-CAcreateserial", "-out", "api.pem", "-days", "2", "-extfile", "ext")

    def start(self):
        cluster = self

        class Api(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def setup(self):
                super().setup()
                cluster.sockets.add(self.connection)

            def work(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                path, _, words = self.path.partition("?")
                query = dict(w.partition("=")[::2] for w in words.split("&") if w)
                cluster.asked.append((self.command, path, query))
                if self.headers.get("Authorization") != f"Bearer {cluster.token}":
                    code, value = 401, status(401, "who are you")
                elif cluster.trouble and (found := cluster.trouble(self.command, path, query, body)):
                    code, value = found
                else:
                    code, value = cluster.answer(self.command, path, query, body)
                data = value.encode() if isinstance(value, str) else json.dumps(value).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_PATCH = do_DELETE = do_POST = do_PUT = work

            def log_message(self, *_):
                pass

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *_):
                """Broken connections are a part of the tests."""

        self.server = Server(("127.0.0.1", self.port), Api)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(os.path.join(self.folder, "api.pem"), os.path.join(self.folder, "api.key"))
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        for one in list(self.sockets):
            try:
                # Closing alone does not end a connection that another thread still reads.
                socket.socket.shutdown(one, socket.SHUT_RDWR)
                one.close()
            except OSError:
                pass
        self.sockets.clear()


def entry(manager, operation, version, places):
    return {"manager": manager, "operation": operation, "apiVersion": version, "fieldsType": "FieldsV1", "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "fieldsV1": nested(places)}


def status(code, message, field=None):
    return {"kind": "Status", "code": code, "message": message, "details": {"causes": [{"field": field, "message": message}]} if field else {}}
