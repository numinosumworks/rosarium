#!/usr/bin/env python3
"""Compares folders with a cluster and applies them.

Use: python3 tools/compare-test.py PROGRAM       with the pretend cluster of tools/fake_cluster.py
     sudo python3 tools/compare-test.py PROGRAM k3s   with a real k3s, only on a throwaway machine

PROGRAM is `blood build rosarium.compare.main`.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_cluster  # noqa: E402

PROGRAM, REAL = os.path.abspath(sys.argv[1]), sys.argv[2:] == ["k3s"]
failed = []
work = tempfile.mkdtemp(prefix="rosarium-compare-")
files, data = os.path.join(work, "files"), os.path.join(work, "data")
os.makedirs(data)


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1500]}"), flush=True)
    if not good:
        failed.append(name)


def kubectl(*words, text=None, good=True):
    done = subprocess.run(["k3s", "kubectl", *words], input=text, capture_output=True, text=True, timeout=120)
    if good and done.returncode != 0:
        raise RuntimeError(f"{words}: {done.stderr}")
    return done.stdout.strip()


ADMIN = """apiVersion: v1
kind: Namespace
metadata: {name: rosarium-system}
---
apiVersion: v1
kind: ServiceAccount
metadata: {name: rosarium, namespace: rosarium-system}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata: {name: rosarium}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: ClusterRole, name: cluster-admin}
subjects: [{kind: ServiceAccount, name: rosarium, namespace: rosarium-system}]
"""
PLACES = {"Namespace": "/api/v1/namespaces/{1}", "ConfigMap": "/api/v1/namespaces/{0}/configmaps/{1}", "Deployment": "/apis/apps/v1/namespaces/{0}/deployments/{1}", "Service": "/api/v1/namespaces/{0}/services/{1}",
          "Secret": "/api/v1/namespaces/{0}/secrets/{1}", "Rose": "/apis/garden.example/v1/namespaces/{0}/roses/{1}"}
if REAL:
    kubectl("apply", "-f", "-", text=ADMIN)
    with open("/var/lib/rancher/k3s/server/tls/server-ca.crt") as file:
        access = {"server": "https://127.0.0.1:6443", "ca": file.read(), "token": kubectl("create", "token", "rosarium", "--namespace=rosarium-system", "--duration=2h")}
else:
    fake = fake_cluster.Cluster(work, 18743).start()
    access = fake.access()
with open(os.path.join(work, "access.json"), "w") as file:
    json.dump(access, file)


def get(kind, name, space="web"):
    if REAL:
        text = kubectl("get", kind, name, *(["-n", space] if kind != "Namespace" else []), "--ignore-not-found", "--show-managed-fields", "-o", "json")
        return json.loads(text) if text else None
    return fake.get(PLACES[kind].format(space, name))


def by_hand(kind, name, value, space="web"):
    """Makes an object as somebody else, with the label of Rosarium, which proves nothing."""
    value = {**value, "kind": kind, "metadata": {"name": name, "namespace": space, "labels": {"app.kubernetes.io/managed-by": "rosarium"}}}
    if REAL:
        kubectl("create", "-f", "-", text=json.dumps(value))
    else:
        fake.put(PLACES[kind].format(space, name), value)


def edit(kind, name, place, value, space="web"):
    if REAL:
        for part in reversed(place):
            value = {part: value}
        kubectl("patch", kind, name, "-n", space, "--type=merge", "-p", json.dumps(value))
    else:
        fake.edit(PLACES[kind].format(space, name), place, value)


def by_program(kind, name, place, value, space="web"):
    """Another program writes a field, as Nekyia and Vas do."""
    if not REAL:
        return fake.edit(PLACES[kind].format(space, name), place, value, manager="vas")
    for part in reversed(place):
        value = {part: value}
    kubectl("patch", kind, name, "-n", space, "--type=merge", "--field-manager=vas", *(["--subresource=status"] if place[0] == "status" else []), "-p", json.dumps(value))


def folder(**apps):
    shutil.rmtree(files, ignore_errors=True)
    for app, text in apps.items():
        os.makedirs(os.path.join(files, "apps", app))
        with open(os.path.join(files, "apps", app, "all.yaml"), "w") as file:
            file.write(text)


def rosarium(*words):
    done = subprocess.run([PROGRAM, os.path.join(work, "access.json"), files, data, *words], capture_output=True, text=True, timeout=300)
    said.append(done.stdout + done.stderr)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"code": "NOTHING", "why": done.stdout + done.stderr, "changes": []}


def actions(answer):
    return [(c["action"], c["id"]["kind"], c["id"]["name"]) for c in answer.get("changes", [])]


said = []
SPACE = "apiVersion: v1\nkind: Namespace\nmetadata: {name: web}\n---\n"
IMAGE = "registry.k8s.io/pause:3.10"


def config(name, more="a: one", space="web"):
    return f"apiVersion: v1\nkind: ConfigMap\nmetadata: {{name: {name}, namespace: {space}}}\ndata: {{{more}}}\n---\n"


def program(name, replicas=1, label="x"):
    return f"apiVersion: apps/v1\nkind: Deployment\nmetadata: {{name: {name}, namespace: web}}\nspec:\n  replicas: {replicas}\n  selector: {{matchLabels: {{app: {label}}}}}\n  template:\n    metadata: {{labels: {{app: {label}}}}}\n    spec: {{containers: [{{name: main, image: {IMAGE}}}]}}\n---\n"


SERVICE = "apiVersion: v1\nkind: Service\nmetadata: {name: site, namespace: web}\nspec: {selector: {app: x}, ports: [{port: 80}]}\n---\n"

# The namespace is last in the file, and must still be made first.
folder(site=program("site") + SERVICE + config("site") + SPACE, other=config("other"))
seen = rosarium()
check("a preview shows what will be made, in a safe order", actions(seen) == [("Make", "Namespace", "web"), ("Make", "ConfigMap", "other"), ("Make", "ConfigMap", "site"), ("Make", "Service", "site"), ("Make", "Deployment", "site")], seen)
check("a preview changes nothing", get("Namespace", "web") is None)
seen = rosarium("apply-all")
check("applying works", seen["code"] == "" and get("Deployment", "site")["spec"]["replicas"] == 1, seen)
seen = rosarium("apply-all")
check("applying again changes nothing", seen["code"] == "" and actions(seen) == [], seen)

edit("ConfigMap", "site", ("data", "a"), "by hand")
seen = rosarium("apply-all")
check("a change by hand is shown and put back", actions(seen) == [("Change", "ConfigMap", "site")] and seen["changes"][0]["differences"] == [{"at": "data.a", "before": "by hand", "after": "one"}] and get("ConfigMap", "site")["data"]["a"] == "one", seen)

# Rule L8: other works write the status and fields of their own, and Rosarium leaves them alone.
by_program("Service", "site", ("metadata", "annotations", "vas-note"), "of another program")
CONDITION = {"type": "Ready", "status": "True", "reason": "Vas", "message": "", "lastTransitionTime": "2026-12-29T00:00:00Z"}
by_program("Service", "site", ("status", "conditions"), [CONDITION])
seen = rosarium("apply-all")
found = get("Service", "site")
check("the status and the fields of another program stay", actions(seen) == [] and found["metadata"]["annotations"]["vas-note"] == "of another program" and found["status"]["conditions"][0]["reason"] == "Vas", (seen, found))
folder(site=program("site") + SERVICE.rstrip("-\n") + "\nstatus: {conditions: [{type: Ready, status: \"False\", reason: File, message: \"\", lastTransitionTime: \"2026-12-29T00:00:00Z\"}]}\n---\n" + config("site") + SPACE, other=config("other"))
seen = rosarium("apply-all")
check("a status in a file is never applied", actions(seen) == [] and get("Service", "site")["status"]["conditions"][0]["reason"] == "Vas", seen)
folder(site=program("site") + SERVICE + config("site") + SPACE, other=config("other"))

edit("ConfigMap", "site", ("data", "extra"), "added by hand")
edit("ConfigMap", "site", ("metadata", "annotations", "note"), "by hand")
seen = rosarium("apply-all")
found = get("ConfigMap", "site")
check("what somebody added by hand is shown and removed", actions(seen) == [("Change", "ConfigMap", "site")] and {"at": "data.extra", "before": "added by hand", "after": "nothing"} in seen["changes"][0]["differences"] and found["data"] == {"a": "one"}
      and "note" not in found["metadata"].get("annotations", {}), (seen, found))
check("and it says what changed it", seen["changes"][0]["by"].startswith("kubectl"), seen)
check("and that happens once", actions(rosarium("apply-all")) == [])

folder(site=program("site", 2) + SERVICE + config("site", "b: two") + SPACE, other=config("other"))
seen = rosarium("apply-all")
check("a changed file changes only its object", sorted(actions(seen)) == [("Change", "ConfigMap", "site"), ("Change", "Deployment", "site")] and get("ConfigMap", "site")["data"] == {"b": "two"} and get("Deployment", "site")["spec"]["replicas"] == 2, seen)

by_hand("ConfigMap", "foreign", {"apiVersion": "v1", "data": {"a": "of somebody else"}})
seen = rosarium("apply-all")
check("an object of somebody else is not touched, even with our label", actions(seen) == [] and get("ConfigMap", "foreign")["data"]["a"] == "of somebody else", seen)
folder(site=program("site", 2) + SERVICE + config("site", "b: two") + SPACE, other=config("other") + config("foreign"))
seen = rosarium()
check("a file for an object of somebody else is a take-over", actions(seen) == [("Take", "ConfigMap", "foreign")], seen)

for name, text, words in [
        ("a kind that nobody knows", "apiVersion: v1\nkind: Tulip\nmetadata: {name: a}\n", "does not know"),
        ("a value of the wrong type", config("new", "a: 1"), "data"),
        ("a selector that cannot change", program("site", 2, "y"), "selector"),
        ("a namespace that is nowhere", config("new", space="nowhere"), "nowhere"),
        ("the same object twice", config("site") + config("site"), "also in"),
        ("a file that is not YAML", "a: [", "YAML")]:
    before = get("ConfigMap", "other")
    folder(site=text, other=config("other", "a: changed"))
    seen = rosarium("apply-all")
    check(f"{name} stops the whole commit", seen["code"] == "FILE_INVALID" and words in seen["why"] and "apps/" in seen["why"] and get("ConfigMap", "other") == before, seen)

SECRET = "hunter2-in-the-secret"
coded = base64.b64encode(SECRET.encode()).decode()
secret = "apiVersion: v1\nkind: Secret\nmetadata: {name: hidden, namespace: web}\n%s: {password: %s}\n---\n"
whole = dict(site=program("site", 2) + SERVICE + config("site", "b: two") + SPACE, other=config("other"))
said.clear()
folder(**whole, hidden=secret % ("data", coded))
rosarium("apply-all")
folder(**whole, hidden=secret % ("data", base64.b64encode(b"another-secret").decode()))
seen = rosarium("apply-all")
check("a difference says that a secret changed, and no value", actions(seen) == [("Change", "Secret", "hidden")] and seen["changes"][0]["differences"] == [{"at": "data", "before": "hidden", "after": "hidden"}], seen)
folder(**whole, hidden=secret % ("data", SECRET + "!"))
check("a secret that the cluster refuses is refused", rosarium("apply-all")["code"] == "FILE_INVALID" if REAL else True)
check("no answer has a value of a secret", not any(s in "".join(said) for s in (SECRET, coded, "another-secret", base64.b64encode(b"another-secret").decode())), said)

TYPE = "apiVersion: apiextensions.k8s.io/v1\nkind: CustomResourceDefinition\nmetadata: {name: roses.garden.example}\nspec:\n  group: garden.example\n  scope: Namespaced\n  names: {kind: Rose, plural: roses, singular: rose, listKind: RoseList}\n  versions: [{name: v1, served: true, storage: true, schema: {openAPIV3Schema: {type: object, x-kubernetes-preserve-unknown-fields: true}}}]\n---\n"
ROSE = "apiVersion: garden.example/v1\nkind: Rose\nmetadata: {name: red, namespace: web}\nspec: {color: red}\n---\n"
folder(**whole, garden=ROSE + TYPE)
seen = rosarium("apply-all")
check("a new type and an object of it work in one commit", seen["code"] == "" and get("Rose", "red")["spec"]["color"] == "red", seen)
check("and nothing changes afterwards", [a for a in actions(rosarium("apply-all")) if a[1] != "Secret"] == [])

# The namespace moves to the folder of another app, so its label changes.
folder(other=config("other") + SPACE)
seen = rosarium("apply-all")
time.sleep(20 if REAL else 0)
check("what is no longer in a file is deleted, in the other direction", [a[0] for a in actions(seen)] == ["Change"] + ["Delete"] * 5 and actions(seen)[:2] == [("Change", "Namespace", "web"), ("Delete", "Rose", "red")] and actions(seen)[-1][1] == "CustomResourceDefinition", seen)
check("and only that", get("Deployment", "site") is None and get("ConfigMap", "other") is not None and get("ConfigMap", "foreign")["data"]["a"] == "of somebody else")

# Somebody deleted our object and made another one with the same name.
if REAL:
    kubectl("delete", "configmap", "other", "-n", "web")
else:
    fake.delete(PLACES["ConfigMap"].format("web", "other"))
by_hand("ConfigMap", "other", {"apiVersion": "v1", "data": {"a": "not yours"}})
folder(site=SPACE)
rosarium("apply-all")
check("an object that was made again by somebody else is not deleted", get("ConfigMap", "other")["data"]["a"] == "not yours")

shutil.rmtree(work)
print("FAILED: " + ", ".join(failed) if failed else "PASS")
sys.exit(1 if failed else 0)
