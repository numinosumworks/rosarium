#!/usr/bin/env python3
"""Drives the throwaway test: sudo python3 proof/run.py PROGRAM AGE AGE_KEYGEN

Only for a throwaway machine with k3s, because it changes the cluster.
"""
import base64, hashlib, json, os, subprocess, sys, tempfile, time

program, age, keygen = (os.path.abspath(p) for p in sys.argv[1:4])
work = tempfile.mkdtemp(prefix="proof-")
clean = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": work, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}


def run(*words, text=None, good=True):
    done = subprocess.run(words, input=text, capture_output=True, text=True, env=clean, timeout=300)
    if good and done.returncode != 0:
        raise SystemExit(f"FAILED {words[0]} {words[1:3]}: {done.stderr[-2000:]}")
    return done.stdout


def kubectl(*words, text=None, good=True):
    return run("k3s", "kubectl", *words, text=text, good=good)


# 50 objects: a namespace, 46 settings, a service, an app and a secret.
source, bare, copy = (os.path.join(work, n) for n in ("source", "bare.git", "copy"))
os.makedirs(source + "/app")
def put(name, text):
    with open(f"{source}/app/{name}", "w") as f: f.write(text)
put("namespace.yaml", "apiVersion: v1\nkind: Namespace\nmetadata:\n  name: proof\n")
for i in range(46):
    put(f"config-{i}.yaml", f"apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: config-{i}\n  namespace: proof\ndata:\n  number: \"{i}\"\n")
put("service.yaml", "apiVersion: v1\nkind: Service\nmetadata:\n  name: web\n  namespace: proof\nspec:\n  selector: {app: web}\n  ports: [{port: 80}]\n")
put("deployment.yaml", "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web\n  namespace: proof\nspec:\n  replicas: 1\n  selector: {matchLabels: {app: web}}\n  template:\n"
    "    metadata: {labels: {app: web}}\n    spec: {containers: [{name: web, image: registry.k8s.io/pause:3.10}]}\n")
# Since age 1.4, X25519 keys are no longer the default.
run(keygen, "-pq=false", "-o", f"{work}/key")
public = [l.split(": ")[1].strip() for l in open(f"{work}/key") if "public key" in l][0]
hidden = base64.b64encode(os.urandom(24)).decode()
secret = f"apiVersion: v1\nkind: Secret\nmetadata:\n  name: hidden\n  namespace: proof\nstringData:\n  password: \"{hidden}\"\n"
run(age, "-a", "-r", public, "-o", f"{source}/app/secret.yaml.age", text=secret)
run("git", "init", "--quiet", "--initial-branch=main", source)
run("git", "-C", source, "add", "-A")
run("git", "-C", source, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--quiet", "-m", "start")
run("git", "clone", "--quiet", "--bare", source, bare)
os.mkdir(copy)

kubectl("create", "serviceaccount", "proof")
kubectl("create", "clusterrolebinding", "proof", "--clusterrole=cluster-admin", "--serviceaccount=default:proof")
with open(f"{work}/token", "w") as f: f.write(kubectl("create", "token", "proof"))
settings = json.loads(kubectl("config", "view", "--raw", "--output=json"))["clusters"][0]["cluster"]
with open(f"{work}/ca", "wb") as f: f.write(base64.b64decode(settings["certificate-authority-data"]))

began = time.time()
out = run(program, "apply", settings["server"], f"{work}/ca", f"{work}/token", "file://" + bare, copy, f"{work}/key")
took = time.time() - began
lines = [l.split() for l in out.splitlines()]
print("\n".join(l for l in out.splitlines() if "config-" not in l or "config-1 " in l + " "))
assert hidden not in out, "the secret is in the output"
assert ["opened", "app/secret.yaml.age", hashlib.sha256(secret.encode()).hexdigest()] in lines, "the secret was not opened"
assert ["read", "50"] in lines
preview = {l[2]: l[1] for l in lines if l[0] == "preview"}
# The namespace is only made afterwards, so its objects answer 404 in the preview.
assert preview["/api/v1/namespaces/proof"] == "201" and len(preview) == 50, preview
first = {l[2]: l[3] for l in lines if l[0] == "first" and l[1] in ("200", "201")}
second = {l[2]: l[3] for l in lines if l[0] == "second" and l[1] == "200"}
assert len(first) == len(second) == 50, (len(first), len(second))
changed = [k for k in first if first[k] != second[k]]
# The cluster itself changes the status of an app while it starts.
print("changed by the second run:", changed)
assert [k for k in changed if "/deployments/" not in k and "/namespaces/proof" != k[-17:]] == []
assert base64.b64decode(kubectl("get", "secret", "hidden", "--namespace=proof", "--output=jsonpath={.data.password}")).decode() == hidden
assert len(json.loads(kubectl("get", "configmaps", "--namespace=proof", "--selector=!x", "--output=json"))["items"]) >= 46

# Now that everything exists, a preview of the whole commit must work and change nothing.
versions = lambda: {(i["kind"], i["metadata"]["name"]): i["metadata"]["resourceVersion"] for i in json.loads(kubectl("get", "configmaps,services,secrets", "--namespace=proof", "--output=json"))["items"]}
before = versions()
out = run(program, "apply", settings["server"], f"{work}/ca", f"{work}/token", "file://" + bare, copy, f"{work}/key")
again = [l.split() for l in out.splitlines()]
assert all(l[1] == "200" for l in again if l[0] == "preview") and sum(l[0] == "preview" for l in again) == 50
assert versions() == before, "applying the same again changed something"
print(f"50 objects: preview, first and second time in {took:.1f} s together")
print("PASS")
