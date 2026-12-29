"""A real k3s behind the same functions as tools/fake_cluster.py. Only for throwaway machines, as root."""
import json
import ssl
import subprocess
import time
import urllib.error
import urllib.request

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


def kubectl(*words, text=None):
    done = subprocess.run(["k3s", "kubectl", *words], input=text, capture_output=True, text=True, timeout=120)
    if done.returncode != 0:
        raise RuntimeError(f"{words}: {done.stderr}")
    return done.stdout.strip()


class Cluster:
    def __init__(self):
        kubectl("apply", "-f", "-", text=ADMIN)
        with open("/var/lib/rancher/k3s/server/tls/server-ca.crt") as file:
            self.ca = file.read()
        self.token = kubectl("create", "token", "rosarium", "--namespace=rosarium-system", "--duration=5h")

    def access(self):
        return {"server": "https://127.0.0.1:6443", "ca": self.ca, "token": self.token}

    def ask(self, method, path, value=None, kind="application/json"):
        request = urllib.request.Request("https://127.0.0.1:6443" + path, method=method, data=None if value is None else json.dumps(value).encode(), headers={"Authorization": f"Bearer {self.token}", "Content-Type": kind})
        with urllib.request.urlopen(request, context=ssl.create_default_context(cadata=self.ca), timeout=30) as answer:
            return json.load(answer)

    def get(self, path):
        try:
            return self.ask("GET", path)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    def put(self, path, value):
        self.ask("POST", path.rpartition("/")[0] + "?fieldManager=kubectl", value)

    def edit(self, path, place, value, manager="kubectl-edit"):
        for part in reversed(place):
            value = {part: value}
        self.ask("PATCH", f"{path}?fieldManager={manager}", value, "application/merge-patch+json")

    def delete(self, path):
        self.ask("DELETE", path)
        for _ in range(120):
            if self.get(path) is None:
                return
            time.sleep(0.5)
        raise RuntimeError(f"{path} does not go away")

    def stop(self):
        subprocess.run(["systemctl", "stop", "k3s"], check=True)

    def start(self):
        subprocess.run(["systemctl", "start", "k3s"], check=True)
        return self

    def all(self):
        """Every object that a file of these tests, or a person, can have made."""
        found = {}
        for base, plural in [("/api/v1", "namespaces"), ("/api/v1", "configmaps"), ("/api/v1", "persistentvolumeclaims"), ("/apis/apps/v1", "deployments"), ("/apis/apps/v1", "statefulsets")]:
            for one in self.ask("GET", f"{base}/{plural}")["items"]:
                space = one["metadata"].get("namespace")
                if (space or one["metadata"]["name"]).startswith("kube-") or one["metadata"]["name"] == "kube-root-ca.crt":
                    continue
                found[f"{base}/namespaces/{space}/{plural}/{one['metadata']['name']}" if space else f"{base}/{plural}/{one['metadata']['name']}"] = one
        return found

    def written(self):
        """Changes when Rosarium writes anything."""
        return {path: (one["metadata"]["uid"], [m["time"] for m in one["metadata"].get("managedFields", []) if m["manager"] == "rosarium"]) for path, one in self.all().items()}
