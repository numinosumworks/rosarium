#!/usr/bin/env python3
"""Installs, changes and removes ten real homelab apps with commits only. Then measures with 50 apps.

Use: sudo python3 tools/homelab-test.py PROGRAM

PROGRAM is `blood build rosarium.main`. Only for a throwaway machine with k3s as a service and an empty
cluster. The apps are in tools/homelab/apps. Their images are not on Docker Hub.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real_cluster  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.abspath(sys.argv[1])
APPS = sorted(os.listdir(os.path.join(HERE, "homelab/apps")))
# The secrets that the files name: app, name and key.
SECRETS = [("linkding", "login", "password"), ("vaultwarden", "admin", "token"), ("miniflux", "database", "password"), ("backup", "password", "password")]
PATHS = {"whoami": "/health", "homepage": "/api/healthcheck", "uptime-kuma": "/", "forgejo": "/api/healthz", "jellyfin": "/health", "linkding": "/health", "vaultwarden": "/alive", "miniflux": "/healthcheck", "audiobookshelf": "/healthcheck"}
STORED = {"uptime-kuma", "forgejo", "jellyfin", "linkding", "vaultwarden", "audiobookshelf", "miniflux", "backup"}
failed, began = [], time.time()
work = tempfile.mkdtemp(prefix="rosarium-homelab-")
repo, data, sock = (os.path.join(work, name) for name in ("repo", "data", "s"))
os.makedirs(repo)
ENV = {"PATH": os.environ["PATH"], "HOME": work, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.test",
       "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.test"}
cluster = real_cluster.Cluster()
kubectl = real_cluster.kubectl


def check(name, good, more=""):
    print(f"{time.time() - began:4.0f} s  " + ("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:2500]}"), flush=True)
    if not good:
        failed.append(name)


def git(*words):
    return subprocess.run(["git", *words], cwd=repo, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(message):
    git("add", "-A")
    git("commit", "-q", "-m", message)
    return git("rev-parse", "HEAD")


def rosarium(*words):
    done = subprocess.run([PROGRAM, *words, "--json", "--socket", sock], capture_output=True, text=True, timeout=200)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"broken": done.stdout + done.stderr}


def confirmed(*words):
    preview = rosarium(*words)
    return rosarium(*words, "--confirm", preview["confirm"]) if preview.get("confirm") else preview


def until(what, seconds):
    end = time.time() + seconds
    while time.time() < end:
        seen = rosarium("status")
        if seen.get("ok") and what(seen):
            return seen
        time.sleep(1)
    return rosarium("status")


def runs(head):
    return lambda s: s["running_commit"] == head and s["healthy"]


def answers(app):
    """What the app itself answers at its address inside the cluster."""
    if app == "backup":
        jobs = json.loads(kubectl("get", "jobs", "-n", "backup", "-o", "json"))["items"]
        return any(j.get("status", {}).get("succeeded") for j in jobs)
    address = kubectl("get", "service", app, "-n", app, "-o", "jsonpath={.spec.clusterIP}")
    for _ in range(20):
        try:
            with urllib.request.urlopen(f"http://{address}{PATHS[app]}", timeout=5) as answer:
                return answer.status == 200
        except (urllib.error.URLError, OSError):
            time.sleep(1)
    return False


def volumes():
    return {f"{c['metadata']['namespace']}/{c['metadata']['name']}": c["metadata"]["uid"] for c in json.loads(kubectl("get", "pvc", "-A", "-o", "json"))["items"]}


def memory():
    text = open(f"/proc/{program.pid}/status").read()
    return tuple(int(re.search(name + r":\s+(\d+) kB", text)[1]) / 1000 for name in ("VmRSS", "VmHWM"))


def details():
    return kubectl("get", "pods", "-A", "-o", "wide"), rosarium("apps"), rosarium("status")


git("init", "-q", "-b", "main")
log = open(os.path.join(work, "log"), "ab")
program = subprocess.Popen([PROGRAM, "serve", "--data", data, "--socket", sock, "--interval", "5", "--settle", "5", "--folders", "yes"], stdout=log, stderr=log, env=ENV)
try:
    until(lambda s: True, 20)
    check("the owner connects the k3s of this server", confirmed("connect").get("changed"), rosarium("connect"))
    check("the owner makes a recovery key", rosarium("recovery-key").get("ok"))
    shutil.copytree(os.path.join(HERE, "homelab/apps"), os.path.join(repo, "apps"))
    for app, name, key in SECRETS:
        made = rosarium("secret", "--app", app, "--name", name, "--namespace", app, key)
        with open(os.path.join(repo, made["file"]), "w") as file:
            file.write(made["text"])
    done = subprocess.run([PROGRAM, "doctor", "--check-files", repo], capture_output=True, text=True)
    check("doctor finds nothing in the files that it cannot use", done.returncode == 0, done.stdout)
    head = commit("ten apps")
    check("the owner chooses the repository", confirmed("follow", repo, "main").get("changed"))
    seen = until(lambda s: s["waiting"], 60)
    check("the owner allows the first look", confirmed("confirm", str(seen["waiting"][0]["number"])).get("changed"), seen)
    seen = until(runs(head), 1500)
    check("ten apps are installed with one commit", runs(head)(seen) and seen["apps"] == 10, details())
    until(lambda s: answers("backup"), 150)
    for app in APPS:
        check(f"{app} works", answers(app), details())
    kept = volumes()

    # --- change ---
    for app in APPS:
        for name in os.listdir(os.path.join(repo, "apps", app)):
            path = os.path.join(repo, "apps", app, name)
            text = open(path).read()
            if "value: UTC" in text:
                open(path, "w").write(text.replace("value: UTC", "value: Europe/Berlin"))
    head = commit("another time zone for all apps")
    seen = until(runs(head), 900)
    check("ten apps are changed with one commit", runs(head)(seen), details())
    zones = {app: kubectl("get", "cronjob" if app == "backup" else "deployment", app, "-n", app, "-o", "yaml").count("value: Europe/Berlin") for app in APPS}
    check("each has the change", all(zones.values()), zones)
    for app in APPS:
        check(f"{app} works after the change", answers(app), details())
    check("every volume is still the same", volumes() == kept, (kept, volumes()))

    # --- a broken version ---
    path = os.path.join(repo, "apps/linkding/linkding.yaml")
    text = open(path).read()
    open(path, "w").write(text.replace("linkding:1.44.1", "linkding:0.0.0-nothing").replace("path: /health", "path: /wrong"))
    broken = commit("a version of linkding that does not exist")
    print(f"{time.time() - began:4.0f} s        waiting ten minutes, as at home", flush=True)
    until(lambda s: any(a["app"] == "linkding" and a["state"] == "went back" for a in rosarium("apps").get("apps", [])), 900)
    check("a broken app goes back to its last working version by itself", "linkding:1.44.1" in kubectl("get", "deployment", "linkding", "-n", "linkding", "-o", "yaml") and answers("linkding") and volumes() == kept, details())
    check("explain names the commit that failed", broken[:12] in json.dumps(rosarium("explain", "linkding")), rosarium("explain", "linkding"))
    open(path, "w").write(text)
    head = commit("the version that works")
    check("the next commit is followed", runs(head)(until(runs(head), 300)), details())

    # --- remove ---
    shutil.rmtree(os.path.join(repo, "apps/whoami"))
    commit("no whoami")
    seen = until(lambda s: s["waiting"], 100)
    check("an app without stored data also waits, because its namespace goes", seen["waiting"] and "Namespace whoami" in json.dumps(seen["waiting"]), seen)
    confirmed("confirm", str(seen["waiting"][0]["number"]))
    for app in APPS:
        shutil.rmtree(os.path.join(repo, "apps", app), ignore_errors=True)
    os.makedirs(os.path.join(repo, "apps/last"))
    with open(os.path.join(repo, "apps/last/all.yaml"), "w") as file:
        file.write("apiVersion: v1\nkind: Namespace\nmetadata: {name: last}\n")
    head = commit("no apps")
    seen = until(lambda s: s["newest_commit"] == head and s["waiting"], 100)
    time.sleep(15)
    check("removing apps with stored data waits, and nothing is lost", volumes() == kept and all(answers(app) for app in STORED - {"backup"}), details())
    # Every app that loses data is a question of its own.
    for _ in range(3 * len(APPS)):
        seen = until(lambda s: s["waiting"] or runs(head)(s), 200)
        if not seen["waiting"]:
            break
        confirmed("confirm", str(seen["waiting"][0]["number"]))
        time.sleep(10)
    seen = until(runs(head), 300)
    spaces = kubectl("get", "namespaces", "-o", "name")
    check("after the owner allows it, all ten apps are gone", not any(f"namespace/{app}\n" in spaces + "\n" for app in APPS) and volumes() == {}, (spaces, volumes(), seen))

    # --- fifty apps ---
    for number in range(50):
        os.makedirs(os.path.join(repo, f"apps/app-{number}"))
        with open(os.path.join(repo, f"apps/app-{number}/all.yaml"), "w") as file:
            file.write(open(os.path.join(HERE, "homelab/apps/whoami/whoami.yaml")).read().replace("whoami\n", f"app-{number}\n").replace("replicas: 2", "replicas: 1"))
    head = commit("fifty apps")
    seen = until(runs(head), 900)
    check("fifty apps run", runs(head)(seen) and seen["apps"] == 51, details())
    time.sleep(120)
    now, most = memory()
    size = os.path.getsize(PROGRAM) / 1_000_000
    print(f"      the program is {size:.1f} MB, and with 50 apps it uses {now:.1f} MB of memory, at most {most:.1f} MB", flush=True)
    check("the program is under 20 MB", size < 20, size)
    check("it uses under 50 MB of memory with 50 apps", now < 50 and most < 50, (now, most))
finally:
    program.terminate()
    program.wait(20)
    if failed:
        print(open(os.path.join(work, "log")).read()[-6000:])
print("PASS" if not failed else f"FAILED: {failed}")
sys.exit(1 if failed else 0)
