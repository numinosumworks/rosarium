#!/usr/bin/env python3
"""Lets Rosarium follow a local repository, and tries to make it lose something.

Use: python3 tools/follow-test.py PROGRAM [STOPS]            with the pretend cluster of tools/fake_cluster.py
     sudo python3 tools/follow-test.py PROGRAM STOPS k3s     with a real k3s, only on a throwaway machine

PROGRAM is `blood build rosarium.follow.main`. STOPS is how often it is stopped by force, 100 by default.
"""
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_cluster  # noqa: E402
import real_cluster  # noqa: E402

PROGRAM = os.path.abspath(sys.argv[1])
STOPS = int(sys.argv[2]) if len(sys.argv) > 2 else 100
REAL = sys.argv[3:] == ["k3s"]
# A real cluster needs time to start programs.
SLOW = 9 if REAL else 1
# What a real cluster wants in every claim.
CLAIM = {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "1Gi"}}}
IMAGE = "registry.k8s.io/pause:3.10"
failed = []
work = tempfile.mkdtemp(prefix="rosarium-follow-")
repo, data = os.path.join(work, "repo"), os.path.join(work, "data")
os.makedirs(data, 0o700)
os.makedirs(repo)
# Nothing of the person who runs this is used.
ENV = {"PATH": os.environ["PATH"], "HOME": work, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.test",
       "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.test"}
fake = real_cluster.Cluster() if REAL else fake_cluster.Cluster(work, 18744).start()
running, began = None, time.time()


def check(name, good, more=""):
    print(f"{time.time() - began:4.0f} s  " + ("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1800]}"), flush=True)
    if not good:
        failed.append(name)
    return good


def git(*words):
    return subprocess.run(["git", *words], cwd=repo, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(changes, message="a change"):
    """Writes files, or removes those that are None, and commits them."""
    for path, text in changes.items():
        full = os.path.join(repo, path)
        if text is None:
            shutil.rmtree(full) if os.path.isdir(full) else os.remove(full)
        else:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w") as file:
                file.write(text)
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", message)
    return git("rev-parse", "HEAD")


def write(name, value):
    with open(os.path.join(data, name + ".new"), "w") as file:
        json.dump(value, file)
    os.replace(os.path.join(data, name + ".new"), os.path.join(data, name))


def wish(**new):
    old = {"v": 1, "held": "", "approvals": [], "accepted": "", "tries": 0}
    try:
        with open(os.path.join(data, "wishes.json")) as file:
            old = json.load(file)
    except FileNotFoundError:
        pass
    write("wishes.json", {**old, **new})


def start():
    global running
    if os.path.exists(os.path.join(data, "view.json")):
        os.remove(os.path.join(data, "view.json"))
    log = open(os.path.join(work, "log"), "a")
    running = subprocess.Popen([PROGRAM, "--data", data, "--socket", os.path.join(work, "s"), "--interval", "1", "--patience", str(4 * SLOW), "--settle", "1", "--folders", "yes"], stdout=log, stderr=log, env=ENV)


def stop(how=signal.SIGTERM):
    running.send_signal(how)
    return running.wait(20)


def view():
    try:
        with open(os.path.join(data, "view.json")) as file:
            return json.load(file)
    except (FileNotFoundError, ValueError):
        return {"apps": [], "faults": [], "waiting": [], "changes": [], "rounds": 0, "progress": {"running": "", "worked": [], "started": False}}


def until(what, seconds=20):
    """Waits for something that must become true, and returns the last view."""
    end = time.time() + seconds * SLOW
    while time.time() < end:
        seen = view()
        if what(seen):
            return seen
        time.sleep(0.05)
    return view()


def rounds(n=2):
    """Waits for whole rounds, so that something that must not happen had its chance."""
    first = view()["rounds"]
    return until(lambda v: v["rounds"] >= first + n + 1)


def codes(v):
    return {f["code"] for f in v["faults"]}


def state(v, app):
    return next((a["state"] for a in v["apps"] if a["app"] == app), None)


def worked(head):
    return lambda v: v["progress"]["running"] == head and any(w["commit"] == head for w in v["progress"]["worked"])


def confirm(v):
    """Confirms everything that waits now, as the owner's tool does."""
    wish(approvals=[{"commit": w["commit"], "hash": w["hash"], "prints": w["prints"]} for w in v["waiting"]])


def at(kind, name, space="web"):
    head = {"Deployment": "/apis/apps/v1/namespaces/{0}/deployments/{1}", "StatefulSet": "/apis/apps/v1/namespaces/{0}/statefulsets/{1}", "ConfigMap": "/api/v1/namespaces/{0}/configmaps/{1}",
            "PersistentVolumeClaim": "/api/v1/namespaces/{0}/persistentvolumeclaims/{1}", "Namespace": "/api/v1/namespaces/{1}", "CustomResourceDefinition": "/apis/apiextensions.k8s.io/v1/customresourcedefinitions/{1}"}
    return head[kind].format(space, name)


def there(kind, name, space="web"):
    return fake.get(at(kind, name, space))


def config(name, value="one", space="web"):
    return f"apiVersion: v1\nkind: ConfigMap\nmetadata: {{name: {name}, namespace: {space}}}\ndata: {{a: '{value}'}}\n---\n"


def program(name, image="pause:1"):
    """The word `image` stands in a setting. Only one with `broken` in it cannot start."""
    real = "registry.k8s.io/no-such-image-for-rosarium:1" if "broken" in image else IMAGE
    return f"apiVersion: apps/v1\nkind: Deployment\nmetadata: {{name: {name}, namespace: web}}\nspec:\n  selector: {{matchLabels: {{app: {name}}}}}\n  template:\n    metadata: {{labels: {{app: {name}}}}}\n    spec: {{containers: [{{name: main, image: '{real}', env: [{{name: VERSION, value: '{image}'}}]}}]}}\n---\n"


def claim(name, space="web"):
    return f"apiVersion: v1\nkind: PersistentVolumeClaim\nmetadata: {{name: {name}, namespace: {space}}}\nspec: {{accessModes: [ReadWriteOnce], resources: {{requests: {{storage: 1Gi}}}}}}\n---\n"


def stateful(name, replicas=1, policy=""):
    return f"apiVersion: apps/v1\nkind: StatefulSet\nmetadata: {{name: {name}, namespace: web}}\nspec:\n  replicas: {replicas}\n  serviceName: {name}\n{policy}  selector: {{matchLabels: {{app: {name}}}}}\n  template:\n    metadata: {{labels: {{app: {name}}}}}\n    spec: {{containers: [{{name: main, image: '{IMAGE}'}}]}}\n---\n"


def space(name):
    return f"apiVersion: v1\nkind: Namespace\nmetadata: {{name: {name}}}\n---\n"


def following():
    # --- the first look ---
    untouched = fake.written()
    git("init", "-q", "-b", "main")
    head = commit({"apps/base/space.yaml": space("web"), "apps/site/all.yaml": program("site") + config("site"), "apps/shop/all.yaml": program("shop"), "README.md": "not an app\n"})
    start()
    seen = until(lambda v: "NOT_SET_UP" in codes(v))
    check("without a repository, it says what to do", "NOT_SET_UP" in codes(seen), seen)
    write("source.json", {"repository": repo, "branch": "main"})
    write("cluster.json", fake.access())
    seen = until(lambda v: v["waiting"])
    check("the first look waits for the owner and changes nothing", len(seen["waiting"]) == 1 and len(seen["waiting"][0]["does"]) == 4 and fake.written() == untouched, seen)
    rounds()
    check("it keeps waiting under the same number", view()["waiting"][0]["number"] == seen["waiting"][0]["number"] and fake.written() == untouched)
    confirm(view())
    seen = until(worked(head))
    check("after that, every app runs", worked(head)(seen) and there("Deployment", "site") and there("Deployment", "shop") and seen["waiting"] == [], seen)

    # --- new commits ---
    head = commit({"apps/site/all.yaml": program("site", "pause:2") + config("site", "two")})
    seen = until(worked(head))
    check("a new commit is applied", worked(head)(seen) and there("ConfigMap", "site")["data"]["a"] == "two", seen)
    good = head
    bad = commit({"apps/site/all.yaml": "a: b: c\n"})
    seen = until(lambda v: "FILE_INVALID" in codes(v))
    check("a commit with a broken file is not used", "FILE_INVALID" in codes(seen) and seen["progress"]["running"] == good, seen)
    fake.edit(at("ConfigMap", "site"), ("data", "a"), "by hand")
    seen = until(lambda v: there("ConfigMap", "site")["data"]["a"] == "two")
    check("a change by hand is still put back then", there("ConfigMap", "site")["data"]["a"] == "two", seen)
    seen = until(lambda v: v["progress"]["put_back"])
    check("and it is known who did it", seen["progress"]["put_back"] and seen["progress"]["put_back"][-1]["by"] == "kubectl-edit", seen["progress"]["put_back"])

    # --- going back ---
    head = commit({"apps/site/all.yaml": program("site", "broken:3") + config("site", "three"), "apps/shop/all.yaml": program("shop", "pause:2")})
    seen = until(lambda v: state(v, "site") == "went back")
    seen = until(lambda v: there("ConfigMap", "site")["data"]["a"] == "two" and "pause:2" in json.dumps(there("Deployment", "site")) and state(v, "shop") == "healthy")
    check("an app that does not work gets its old files back", state(seen, "site") == "went back" and "pause:2" in json.dumps(there("Deployment", "site")) and there("ConfigMap", "site")["data"]["a"] == "two", seen)
    check("the other app stays new", "pause:2" in json.dumps(there("Deployment", "shop")) and state(seen, "shop") == "healthy", seen)
    before = fake.written()
    seen = rounds(3)
    check("it does not try again by itself", fake.written() == before and state(seen, "site") == "went back", (fake.written(), before, seen))
    stop()
    start()
    seen = rounds(3)
    check("nor after a restart", fake.written() == before and state(seen, "site") == "went back", (fake.written(), before, seen))
    head = commit({"apps/site/all.yaml": program("site", "pause:4") + config("site", "four")})
    seen = until(worked(head))
    check("a repaired commit is tried", worked(head)(seen) and there("ConfigMap", "site")["data"]["a"] == "four", seen)
    head = commit({"apps/new/all.yaml": program("new", "broken:1")})
    seen = until(lambda v: state(v, "new") == "not healthy", 30)
    check("an app that never worked stays, and is reported", state(seen, "new") == "not healthy" and there("Deployment", "new") and "APP_NOT_HEALTHY" in codes(seen), seen)
    head = commit({"apps/new": None})
    seen = until(worked(head))
    check("a removed app is deleted", worked(head)(seen) and there("Deployment", "new") is None, seen)

    # --- somebody else keeps changing ---
    for i in range(6):
        fake.edit(at("ConfigMap", "site"), ("data", "a"), f"again {i}", manager="other-tool")
        rounds(1)
    seen = until(lambda v: "REPAIR_STOPPED" in codes(v))
    check("after three times, the object is left alone and the other program is named", "REPAIR_STOPPED" in codes(seen) and "other-tool" in json.dumps(seen["faults"]) and there("ConfigMap", "site")["data"]["a"].startswith("again"), seen)
    wish(tries=1)
    seen = until(lambda v: there("ConfigMap", "site")["data"]["a"] == "four" and not codes(v))
    check("`continue` makes it try again", there("ConfigMap", "site")["data"]["a"] == "four", seen)

    # --- things that are away ---
    head = commit({"apps/site/all.yaml": program("site", "pause:5") + config("site", "five")})
    until(lambda v: v["progress"]["running"] == head)
    fake.stop()
    seen = until(lambda v: "CLUSTER_UNREACHABLE" in codes(v))
    check("a cluster that is away is reported", "CLUSTER_UNREACHABLE" in codes(seen), seen)
    time.sleep(5)
    fake.start()
    seen = until(worked(head), 30)
    check("that time does not count against an app", worked(head)(seen) and view()["progress"]["fallen"] == [], seen)
    os.rename(repo, repo + "-away")
    seen = until(lambda v: "GIT_UNREACHABLE" in codes(v))
    fake.edit(at("ConfigMap", "site"), ("data", "a"), "by hand")
    until(lambda v: there("ConfigMap", "site")["data"]["a"] == "five")
    check("without the repository, the last commit stays in use", "GIT_UNREACHABLE" in codes(seen) and there("ConfigMap", "site")["data"]["a"] == "five", seen)
    os.rename(repo + "-away", repo)
    write("paused.json", {})
    rounds(1)
    before = fake.written()
    commit({"apps/site/all.yaml": program("site", "pause:6") + config("site", "six")})
    fake.edit(at("ConfigMap", "site"), ("data", "a"), "by hand")
    seen = rounds(3)
    check("the emergency stop changes nothing at all", fake.written() == before and there("ConfigMap", "site")["data"]["a"] == "by hand" and seen["changes"], (fake.written(), before, seen))
    os.remove(os.path.join(data, "paused.json"))
    seen = until(lambda v: there("ConfigMap", "site")["data"]["a"] == "six")
    check("after it, the work goes on", there("ConfigMap", "site")["data"]["a"] == "six", seen)

    # --- the copy of the repository is damaged ---
    until(worked(git("rev-parse", "HEAD")))
    shutil.rmtree(os.path.join(data, "repository.git", "objects"))
    head = commit({"apps/site/all.yaml": program("site", "pause:7") + config("site", "seven")})
    seen = until(worked(head), 30)
    check("a damaged copy is fetched again", worked(head)(seen), seen)

    # --- history ---
    kept = head
    git("reset", "-q", "--hard", "HEAD~1")
    head = commit({"apps/site/all.yaml": program("site", "pause:8") + config("site", "eight")}, "another history")
    seen = until(lambda v: "HISTORY_CHANGED" in codes(v))
    seen = rounds(2)
    check("a rewritten history is not followed", "HISTORY_CHANGED" in codes(seen) and seen["progress"]["running"] == kept and there("ConfigMap", "site")["data"]["a"] == "seven", seen)
    wish(accepted=head)
    seen = until(worked(head))
    check("until the owner confirms it", worked(head)(seen) and there("ConfigMap", "site")["data"]["a"] == "eight", seen)

    # --- hold ---
    wish(held=kept)
    seen = until(lambda v: there("ConfigMap", "site")["data"]["a"] == "seven")
    commit({"apps/site/all.yaml": program("site", "pause:9") + config("site", "nine")})
    seen = rounds(3)
    check("`hold` goes to an older commit and stays there", there("ConfigMap", "site")["data"]["a"] == "seven" and seen["progress"]["running"] == kept, seen)
    wish(held="")
    seen = until(lambda v: there("ConfigMap", "site")["data"]["a"] == "nine")
    check("`continue` follows the branch again", there("ConfigMap", "site")["data"]["a"] == "nine", seen)


def waiting():
    """Tries to delete something without the owner, in every way that the assignment names."""
    def waits(name, changes, kept, words="", confirmed=True):
        """The change must wait, and everything in `kept` must stay. Then the owner confirms it."""
        head = commit(changes, name)
        seen = until(lambda v: v["progress"]["running"] == head and v["waiting"])
        seen = rounds(2)
        good = bool(seen["waiting"]) and all(there(*k) for k in kept) and words in json.dumps(seen["waiting"])
        check(f"waits: {name}", good, (seen["waiting"], seen["faults"], [k for k in kept if not there(*k)]))
        if confirmed and seen["waiting"]:
            confirm(view())
            # A real cluster needs time to empty a namespace.
            seen = until(lambda v: not v["waiting"] and not v["changes"] and not any(there(*k) for k in kept if k[-1] != "stays"))
            check(f"happens after the owner confirmed: {name}", not seen["waiting"] and not any(there(*k) for k in kept if k[-1] != "stays"), seen)
        return head

    many = "".join(config(f"many-{i}") for i in range(8))
    head = commit({"apps/store/all.yaml": claim("store") + claim("other") + config("store"), "apps/db/all.yaml": stateful("db", 3, "  persistentVolumeClaimRetentionPolicy: {whenDeleted: Delete, whenScaled: Delete}\n"),
                   "apps/room/all.yaml": space("room") + claim("room", "room"), "apps/many/all.yaml": many, "apps/few/all.yaml": "".join(config(f"few-{i}") for i in range(8))})
    seen = until(worked(head))
    check("the apps for this test run", worked(head)(seen), seen)
    waits("a file with a claim is removed", {"apps/store/all.yaml": claim("other") + config("store")}, [("PersistentVolumeClaim", "store")], "with all its data")
    waits("a claim gets another name", {"apps/store/all.yaml": claim("renamed") + config("store")}, [("PersistentVolumeClaim", "other")], "with all its data")
    waits("a claim moves to another namespace", {"apps/store/all.yaml": claim("renamed", "room") + config("store")}, [("PersistentVolumeClaim", "renamed")], "with all its data")
    waits("a set of programs gets smaller and deletes volumes", {"apps/db/all.yaml": stateful("db", 1, "  persistentVolumeClaimRetentionPolicy: {whenDeleted: Delete, whenScaled: Delete}\n")}, [], "copies of StatefulSet web/db")
    check("and then it is smaller", there("StatefulSet", "db")["spec"]["replicas"] == 1)
    waits("a set of programs is removed and deletes volumes", {"apps/db": None}, [("StatefulSet", "db")], "with all their data")
    fake.put("/api/v1/namespaces/room/persistentvolumeclaims/foreign", {"apiVersion": "v1", "kind": "PersistentVolumeClaim", "metadata": {"name": "foreign", "namespace": "room"}, "spec": CLAIM})
    waits("a namespace with somebody else's data", {"apps/room": None, "apps/store/all.yaml": config("store")}, [("Namespace", "room"), ("PersistentVolumeClaim", "foreign", "room")], "PersistentVolumeClaim room/foreign, with all its data")
    waits("many objects at once", {"apps/many": None}, [("ConfigMap", f"many-{i}") for i in range(8)], "many objects")

    # A claim that a program made for an object of ours is deleted together with it.
    fake.put(at("PersistentVolumeClaim", "made"), {"apiVersion": "v1", "kind": "PersistentVolumeClaim", "metadata": {"name": "made", "namespace": "web", "ownerReferences": [{"apiVersion": "v1", "kind": "ConfigMap", "name": "few-7", "uid": there("ConfigMap", "few-7")["metadata"]["uid"]}]}, "spec": CLAIM})
    waits("an object to which a claim belongs", {"apps/few/all.yaml": "".join(config(f"few-{i}") for i in range(7))}, [("ConfigMap", "few-7")], "web/made")

    # Deletes that are spread over commits, and arrive together.
    git("checkout", "-q", "-b", "later")
    for i in range(6, 0, -1):
        head = commit({"apps/few/all.yaml": "".join(config(f"few-{j}") for j in range(i))}, f"one less, {i}")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "-m", "all at once", "later")
    head = commit({"apps/few/all.yaml": config("few-0")}, "the last one")
    seen = until(lambda v: v["progress"]["running"] == head and v["waiting"])
    seen = rounds(2)
    left = [i for i in range(7) if there("ConfigMap", f"few-{i}")]
    check("waits: deletes from many commits that arrive together", len(left) == 7 and seen["waiting"], (left, seen["waiting"]))
    head = commit({"apps/few/all.yaml": "".join(config(f"few-{j}") for j in range(4))}, "some come back")
    until(lambda v: v["progress"]["running"] == head)
    seen = rounds(2)
    check("fewer deletes still wait when they waited before", all(there("ConfigMap", f"few-{i}") for i in range(7)) and seen["waiting"], seen["waiting"])
    confirm(view())
    seen = until(lambda v: not v["waiting"] and not v["changes"])
    check("the confirmed ones are gone, and the others stay", [i for i in range(7) if there("ConfigMap", f"few-{i}")] == [0, 1, 2, 3], seen)

    # A confirmation counts for one exact change.
    head = commit({"apps/store/all.yaml": config("store") + claim("exact")})
    until(worked(head))
    commit({"apps/store/all.yaml": config("store")})
    seen = until(lambda v: v["waiting"])
    old = view()
    path = at("PersistentVolumeClaim", "exact")
    again = commit({"README.md": "a commit that changes nothing else\n"})
    until(lambda v: v["progress"]["running"] == again and v["waiting"])
    confirm(old)
    seen = rounds(2)
    check("a confirmation for an older commit does not count", there("PersistentVolumeClaim", "exact") and seen["waiting"], seen)
    old = view()
    fake.delete(path)
    fake.put(path, {"apiVersion": "v1", "kind": "PersistentVolumeClaim", "metadata": {"name": "exact", "namespace": "web"}, "spec": CLAIM})
    confirm(old)
    seen = rounds(3)
    check("a confirmation does not count for a new object with the same name", there("PersistentVolumeClaim", "exact"), seen)
    fake.delete(path)

    # An object of somebody else, with our label and in our namespace.
    fake.put(at("ConfigMap", "foreign"), {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "foreign", "namespace": "web", "labels": {"numinosumworks.github.io/rosarium-app": "store"}}, "data": {"a": "mine"}})
    head = commit({"apps/store/all.yaml": config("store") + config("foreign", "yours")})
    seen = until(lambda v: v["progress"]["running"] == head and v["waiting"])
    seen = rounds(2)
    check("waits: an object that somebody else made", there("ConfigMap", "foreign")["data"]["a"] == "mine" and "takes over ConfigMap web/foreign" in json.dumps(seen["waiting"]), seen["waiting"])
    head = commit({"apps/store/all.yaml": config("store")})
    until(lambda v: v["progress"]["running"] == head and not v["waiting"])
    check("and it stays when the file is gone", there("ConfigMap", "foreign")["data"]["a"] == "mine")

    # Moving a file between apps is not a delete. An object that must be made again is.
    head = commit({"apps/store/all.yaml": None, "apps/shelf/all.yaml": config("store")})
    seen = until(worked(head))
    check("an object that moves to another app stays the same", worked(head)(seen) and there("ConfigMap", "store")["metadata"]["labels"]["numinosumworks.github.io/rosarium-app"] == "shelf", seen)
    uid = there("Deployment", "shop")["metadata"]["uid"]
    head = commit({"apps/shop/all.yaml": program("shop").replace("matchLabels: {app: shop}", "matchLabels: {app: shop, b: c}").replace("labels: {app: shop}}", "labels: {app: shop, b: c}}")})
    seen = until(lambda v: v["progress"]["running"] == head and v["faults"])
    seen = rounds(1)
    check("an object that cannot be changed is not deleted for that", there("Deployment", "shop")["metadata"]["uid"] == uid and seen["faults"], seen)
    head = commit({"apps/shop/all.yaml": program("shop", "pause:2")})
    until(worked(head))

    # Going back to an earlier commit deletes what came after it.
    old = head
    head = commit({"apps/late/all.yaml": claim("late")})
    until(worked(head))
    wish(held=old)
    seen = until(lambda v: v["waiting"])
    seen = rounds(2)
    check("waits: going back to an earlier commit deletes a claim", there("PersistentVolumeClaim", "late") and seen["waiting"], seen)
    wish(held="")
    seen = until(worked(head))
    git("rm", "-q", "-r", "apps")
    empty = commit({"README.md": "empty\n"})
    seen = until(lambda v: v["progress"]["running"] == empty)
    seen = rounds(2)
    check("waits: an empty repository", there("Deployment", "site") and there("Namespace", "web") and there("ConfigMap", "store") and seen["waiting"], seen)
    git("revert", "--no-edit", "HEAD")
    head = git("rev-parse", "HEAD")
    seen = until(worked(head))
    check("and nothing was lost when the files are back", worked(head)(seen) and there("PersistentVolumeClaim", "late"), seen)


def stopping():
    """Stops the program by force at any moment. At the end, the cluster must equal the files."""
    chance = random.Random(7)
    foreign = {p: json.dumps(o["metadata"]["uid"]) for p, o in fake.all().items() if not any(m["manager"] == "rosarium" for m in o["metadata"].get("managedFields", []))}
    files = {f"apps/crash-{i}/all.yaml": None for i in range(4)}
    base = set(fake.all())
    for n in range(STOPS):
        app = chance.randrange(4)
        files[f"apps/crash-{app}/all.yaml"] = program(f"crash-{app}", f"pause:{n}") + "".join(config(f"crash-{app}-{i}", str(n)) for i in range(chance.randrange(1, 4)))
        commit({f"apps/crash-{app}/all.yaml": files[f"apps/crash-{app}/all.yaml"]}, f"stop {n}")
        time.sleep(chance.random() * 0.6)
        stop(signal.SIGKILL)
        for name in os.listdir(data):
            if name.endswith(".json") and name != "view.json":
                with open(os.path.join(data, name)) as file:
                    try:
                        json.load(file)
                    except ValueError:
                        check(f"{name} is whole after stop {n}", False)
        start()
    head = git("rev-parse", "HEAD")
    seen = until(worked(head), 60)
    check(f"after {STOPS} forced stops, everything runs from the newest commit", worked(head)(seen) and not seen["changes"] and not seen["waiting"], seen)
    wanted = {at(kind, one.split("name: ")[1].split(",")[0]) for text in files.values() if text for one in text.split("---\n") if one for kind in [one.split("kind: ")[1].split("\n")[0]]}
    check("nothing is missing, and nothing is left over", set(fake.all()) - base == wanted - base, set(fake.all()) ^ (wanted | base))
    check("nothing of somebody else was touched", all(p in fake.all() and json.dumps(fake.all()[p]["metadata"]["uid"]) == u for p, u in foreign.items()))
    rounds(1)
    with open(os.path.join(data, "owned.json")) as file:
        listed = {o["uid"] for o in json.load(file)["objects"]}
    made = {o["metadata"]["uid"] for o in fake.all().values() if any(m["manager"] == "rosarium" for m in o["metadata"].get("managedFields", []))}
    check("its list has every object that it made, and no other", listed == made, listed ^ made)


try:
    following()
    waiting()
    stopping()
    check("a stop signal ends it at once and without a fault", stop() == 0)
finally:
    if running and running.poll() is None:
        running.kill()
    if not REAL:
        fake.stop()
    if failed:
        print("the data of this test is in", work)
    else:
        shutil.rmtree(work, ignore_errors=True)
print("PASS" if not failed else f"FAILED: {failed}")
sys.exit(1 if failed else 0)
