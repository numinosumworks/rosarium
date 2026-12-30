#!/usr/bin/env python3
"""Rosarium applies a route, and the real Nekyia serves it. From the agreement between the works (L8).

Use: sudo python3 tools/nekyia-test.py ROSARIUM NEKYIA

Both are programs. Only for a throwaway machine with k3s and its Traefik as a service: Nekyia changes
the settings of k3s. It uses port 80 on 127.0.0.1.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROSARIUM, NEKYIA = (os.path.abspath(path) for path in sys.argv[1:3])
failed, programs = [], []
work = tempfile.mkdtemp(prefix="rosarium-nekyia-")
ENV = {"PATH": os.environ["PATH"], "HOME": work, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.test",
       "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.test"}
APP = """apiVersion: v1
kind: Namespace
metadata: {name: whoami}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: whoami, namespace: whoami}
spec:
  selector: {matchLabels: {app: whoami}}
  template:
    metadata: {labels: {app: whoami}}
    spec:
      containers:
        - {name: whoami, image: "ghcr.io/traefik/whoami:v1.11.0", readinessProbe: {httpGet: {path: /health, port: 80}}}
---
apiVersion: v1
kind: Service
metadata: {name: whoami, namespace: whoami}
spec: {selector: {app: whoami}, ports: [{port: 80}]}
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {name: home, namespace: whoami}
spec: {gatewayClassName: nekyia, listeners: [{name: http, port: 80, protocol: HTTP}]}
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {name: whoami, namespace: whoami}
spec: {parentRefs: [{name: home}], hostnames: [HOST], rules: [{backendRefs: [{name: whoami, port: 80}]}]}
"""


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:2000]}"), flush=True)
    if not good:
        failed.append(name)


def wait(what, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if what():
                return True
        except (RuntimeError, KeyError, IndexError, ValueError):
            pass
        time.sleep(1)
    return False


def kubectl(*words):
    done = subprocess.run(["k3s", "kubectl", *words], capture_output=True, text=True, timeout=120)
    if done.returncode != 0:
        raise RuntimeError(f"{words}: {done.stderr}")
    return done.stdout.strip()


def start(program, name, *words):
    log = open(os.path.join(work, name + ".log"), "ab")
    programs.append(subprocess.Popen([program, "serve", "--data", os.path.join(work, name), "--socket", os.path.join(work, name + ".sock"), *words], stdout=log, stderr=log, env=ENV))


def ask(program, name, *words):
    done = subprocess.run([program, *words, "--json", "--socket", os.path.join(work, name + ".sock")], capture_output=True, text=True, timeout=400)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"broken": done.stdout + done.stderr}


def rosarium(*words):
    return ask(ROSARIUM, "rosarium", *words)


def nekyia(*words):
    return ask(NEKYIA, "nekyia", *words)


def confirmed(tell, *words):
    preview = tell(*words)
    return tell(*words, "--confirm", preview["confirm"]) if preview.get("confirm") else preview


def get(host):
    try:
        with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1/", headers={"Host": host}), timeout=5) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code
    except OSError as error:
        return str(error)


def route():
    return json.loads(kubectl("get", "httproute", "whoami", "-n", "whoami", "-o", "json", "--show-managed-fields"))


def git(*words):
    return subprocess.run(["git", *words], cwd=repo, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(message, host):
    os.makedirs(os.path.join(repo, "apps/whoami"), exist_ok=True)
    with open(os.path.join(repo, "apps/whoami/all.yaml"), "w") as file:
        file.write(APP.replace("HOST", host))
    git("add", "-A")
    git("commit", "-q", "-m", message)
    return git("rev-parse", "HEAD")


repo = os.path.join(work, "repo")
for name in ("repo", "nekyia", "routes", "certificates"):
    os.mkdir(os.path.join(work, name), 0o700)
git("init", "-q", "-b", "main")
try:
    check("k3s runs with Traefik", wait(lambda: kubectl("get", "deployment", "-n", "kube-system", "traefik", "-o", "name"), 240))
    # The order of the agreement: the cluster, Nekyia, Rosarium.
    start(NEKYIA, "nekyia", "--routes", os.path.join(work, "routes"), "--certificates", os.path.join(work, "certificates"), "--listen", "127.0.0.1")
    wait(lambda: nekyia("status")["ok"], 20)
    check("Nekyia allows the names", confirmed(nekyia, "allow", "*.home.example").get("changed"), nekyia("status"))
    answer = confirmed(nekyia, "connect")
    check("Nekyia connects the cluster", answer.get("changed") and wait(lambda: nekyia("status")["cluster"] == "connected"), (answer, nekyia("status")))
    start(ROSARIUM, "rosarium", "--interval", "5", "--settle", "5", "--folders", "yes")
    wait(lambda: rosarium("status")["ok"], 20)
    answer = confirmed(rosarium, "connect")
    check("Rosarium connects the same cluster", answer.get("changed"), answer)
    check("Rosarium makes its keys", rosarium("recovery-key").get("ok"))
    head = commit("whoami with a route", "whoami.home.example")
    check("Rosarium follows the repository", confirmed(rosarium, "follow", repo, "main").get("changed"))
    wait(lambda: rosarium("status")["waiting"])
    confirmed(rosarium, "confirm", str(rosarium("status")["waiting"][0]["number"]))
    check("Rosarium applies the route", wait(lambda: rosarium("status")["running_commit"] == head and rosarium("status")["healthy"], 200), (rosarium("status"), rosarium("apps")))
    check("Nekyia serves it", wait(lambda: get("whoami.home.example") == 200), (get("whoami.home.example"), nekyia("routes")))

    def said():
        return {c["type"]: c["status"] for p in route()["status"]["parents"] for c in p["conditions"]}

    check("Nekyia writes that into the status of the route", wait(lambda: said() == {"Accepted": "True", "ResolvedRefs": "True"}), route())
    before = route()
    for _ in range(3):
        rosarium("sync")
        time.sleep(6)
    after = route()
    check("Rosarium does not undo that status", after["status"] == before["status"] and after["metadata"]["resourceVersion"] == before["metadata"]["resourceVersion"], (before, after))
    check("and sees no difference in it", rosarium("diff")["changes"] == [] and rosarium("status")["faults"] == [], (rosarium("diff"), rosarium("status")))
    owners = {(m["manager"], m.get("subresource", "")) for m in after["metadata"]["managedFields"]}
    check("each has its own fields", ("rosarium", "") in owners and any(sub == "status" and name != "rosarium" for name, sub in owners), owners)
    head = commit("another name", "hello.home.example")
    check("a commit moves the route", wait(lambda: get("hello.home.example") == 200 and get("whoami.home.example") == 404), (get("hello.home.example"), get("whoami.home.example"), rosarium("status")))
    check("and both programs are content", wait(lambda: rosarium("status")["running_commit"] == head and rosarium("status")["healthy"] and said()["Accepted"] == "True"), (rosarium("status"), route()))
finally:
    for program in programs:
        program.terminate()
        program.wait(40)
    if failed:
        for name in ("rosarium", "nekyia"):
            path = os.path.join(work, name + ".log")
            print(name, open(path).read()[-3000:] if os.path.exists(path) else "has no log")
print("PASS" if not failed else f"FAILED: {failed}")
sys.exit(1 if failed else 0)
