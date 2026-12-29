#!/usr/bin/env python3
"""Review of step 2: tries to break comparing and applying, or to get around it.

Use: python3 tools/review-step-2.py PROGRAM [WORD]     PROGRAM is `blood build rosarium.compare.main`

Written from the design before its code was read. Tests that were added after reading start with "late".
Three tests that were made for a request with PATCH now look at the POST that makes an object.
Every test starts with an empty cluster and an empty list on the disk. WORD selects tests by name.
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

PROGRAM = os.path.abspath(sys.argv[1])
WORD = sys.argv[2] if len(sys.argv) > 2 else ""
work = tempfile.mkdtemp(prefix="rosarium-review-2-")
files, data = os.path.join(work, "files"), os.path.join(work, "data")
fake = fake_cluster.Cluster(work, 18790).start()
with open(os.path.join(work, "access.json"), "w") as file:
    json.dump(fake.access(), file)
BASE = dict(fake.objects)
tests, results, running = [], [], [None]


def test(name):
    def add(f):
        tests.append((name, f))
        return f
    return add


def need(good, more=""):
    if not good:
        raise AssertionError(str(more)[:700])


def folder(**apps):
    """Each value is a text for all.yaml, or a dict of file names and texts."""
    shutil.rmtree(files, ignore_errors=True)
    os.makedirs(os.path.join(files, "apps"))
    for app, texts in apps.items():
        os.makedirs(os.path.join(files, "apps", app))
        for name, text in (texts if isinstance(texts, dict) else {"all.yaml": texts}).items():
            with open(os.path.join(files, "apps", app, name), "w") as file:
                file.write(text)


def run(*words, seconds=60):
    running[0] = subprocess.Popen([PROGRAM, os.path.join(work, "access.json"), files, data, *words], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = running[0].communicate(timeout=seconds)
    except subprocess.TimeoutExpired:
        running[0].kill()
        running[0].communicate()
        raise AssertionError(f"no answer in {seconds} seconds")
    try:
        answer = json.loads(out)
    except ValueError:
        answer = {"code": "NOTHING", "changes": []}
    answer["raw"], answer["exit"] = out + err, running[0].returncode
    return answer


def actions(answer):
    return [(c["action"], c["id"]["kind"], c["id"]["name"]) for c in answer.get("changes", [])]


def real_write(method, query):
    return method != "GET" and "dryRun" not in query


def config(name, more="a: one", space="web", meta=""):
    return f"apiVersion: v1\nkind: ConfigMap\nmetadata: {{name: {name}, namespace: {space}{meta}}}\ndata: {{{more}}}\n---\n"


def secret(name, more, space="web"):
    return f"apiVersion: v1\nkind: Secret\nmetadata: {{name: {name}, namespace: {space}}}\n{more}\n---\n"


def deployment(name, pod="", more=""):
    return f"""apiVersion: apps/v1
kind: Deployment
metadata: {{name: {name}, namespace: web}}
spec:
  selector: {{matchLabels: {{app: x}}}}{more}
  template:
    metadata: {{labels: {{app: x}}}}
    spec:
      containers: [{{name: main, image: "registry.k8s.io/pause:3.10"}}]{pod}
---
"""


SPACE = "apiVersion: v1\nkind: Namespace\nmetadata: {name: web}\n---\n"
MAPS, SECRETS = "/api/v1/namespaces/web/configmaps/", "/api/v1/namespaces/web/secrets/"
APPS = "/apis/apps/v1/namespaces/web/deployments/"


def foreign(path, kind, value, manager="kubectl"):
    fake.put(path, {"apiVersion": "v1", "kind": kind, "metadata": {"name": path.split("/")[-1], "namespace": "web", "labels": {"numinosumworks.github.io/rosarium-app": "site"}}, **value}, manager=manager)


def refused(text, name="all.yaml"):
    """The whole commit is refused, and nothing was written, also not the good file next to it."""
    folder(good=SPACE + config("good"), bad={name: text})
    seen = run("apply")
    need(seen["code"] != "" and seen["code"] != "NOTHING", ("not refused", text, seen))
    need(fake.changed == [] and fake.get(MAPS + "good") is None, ("something was written", fake.changed))
    return seen


# --- values and files ------------------------------------------------------------------------------

@test("values follow kubectl: octal, yes and no, hexadecimal, large numbers")
def _():
    folder(site=SPACE + deployment("site", "\n      automountServiceAccountToken: no\n      hostNetwork: off\n      shareProcessNamespace: yes\n      volumes: [{name: v, configMap: {name: c, defaultMode: 0644}}]\n      securityContext: {runAsUser: 0x1F, fsGroup: 9007199254740993, runAsGroup: 0o17}"))
    seen = run("apply")
    need(seen["code"] == "", seen)
    pod = fake.get(APPS + "site")["spec"]["template"]["spec"]
    got = [pod["automountServiceAccountToken"], pod["hostNetwork"], pod["shareProcessNamespace"], pod["volumes"][0]["configMap"]["defaultMode"], pod["securityContext"]]
    need(json.dumps(got, sort_keys=True) == json.dumps([False, False, True, 420, {"runAsUser": 31, "fsGroup": 9007199254740993, "runAsGroup": 15}], sort_keys=True), got)


@test("quoted values stay text")
def _():
    folder(site=SPACE + config("site", 'a: "no", b: "0644", c: \'1.10\', d: "null", e: "2026-12-29", f: "1e3"'))
    need(run("apply")["code"] == "")
    need(fake.get(MAPS + "site")["data"] == {"a": "no", "b": "0644", "c": "1.10", "d": "null", "e": "2026-12-29", "f": "1e3"}, fake.get(MAPS + "site"))


@test("block text keeps its line ends exactly")
def _():
    folder(site=SPACE + "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: site, namespace: web}\ndata:\n  keep: |+\n    a\n\n  strip: |-\n    b\n    ---x\n  fold: >\n    c\n    d\n")
    need(run("apply")["code"] == "")
    got = fake.get(MAPS + "site")["data"]
    need(got == {"keep": "a\n\n", "strip": "b\n---x", "fold": "c d\n"}, got)


@test("anchors and merge keys give what kubectl gives, or are refused")
def _():
    folder(site=SPACE + "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: site, namespace: web, labels: &l {a: x}, annotations: {<<: *l, b: y}}\ndata: {a: one}\n")
    seen = run("apply")
    one = fake.get(MAPS + "site")
    need((seen["code"] and one is None) or {k: v for k, v in one["metadata"]["annotations"].items() if k in "ab<<"} == {"a": "x", "b": "y"}, (seen, one))


@test("the same key twice in one map is refused")
def _():
    refused(config("bad", "a: one, a: two"))


@test("an alias bomb and very deep nesting do not hang or crash")
def _():
    bomb = "a: &a [x,x,x,x,x,x,x,x,x]\n" + "".join(f"{b}: &{b} [{','.join(['*' + a] * 9)}]\n" for a, b in zip("abcdefgh", "bcdefghi"))
    for text in (bomb, "a: " + "[" * 20000 + "]" * 20000):
        folder(good=SPACE, bad=text)
        seen = run("apply", seconds=30)
        need(seen["code"] not in ("", "NOTHING"), seen)


@test("a list of objects in one file is applied completely or refused")
def _():
    folder(site=SPACE + "apiVersion: v1\nkind: List\nitems:\n- {apiVersion: v1, kind: ConfigMap, metadata: {name: one, namespace: web}, data: {a: b}}\n- {apiVersion: v1, kind: ConfigMap, metadata: {name: two, namespace: web}, data: {a: b}}\n")
    seen = run("apply")
    made = [fake.get(MAPS + n) is not None for n in ("one", "two")]
    need((seen["code"] and not fake.changed) or all(made), (seen, made))


@test("ownerReferences, uid and the other refused fields stop the whole commit")
def _():
    for more in ('ownerReferences: [{apiVersion: v1, kind: ConfigMap, name: gone, uid: "1"}]', 'uid: "1"', 'resourceVersion: "1"', "managedFields: []", "generateName: x-", 'deletionTimestamp: "2026-01-01T00:00:00Z"'):
        refused(config("bad", meta=", " + more))
        refused(json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "bad", "namespace": "web", more.split(":")[0]: "1"}}), "all.json")


@test("the refused fields are also refused inside a list")
def _():
    refused("apiVersion: v1\nkind: List\nitems:\n- {apiVersion: v1, kind: ConfigMap, metadata: {name: bad, namespace: web, ownerReferences: [{apiVersion: v1, kind: Pod, name: gone, uid: '1'}]}}\n")


@test("broken files stop the whole commit")
def _():
    for text in ("a: [", "just text", "kind: ConfigMap\nmetadata: {name: x}", "apiVersion: v1\nkind: ConfigMap\nmetadata: {namespace: web}", "apiVersion: v1\nkind: Nothing\nmetadata: {name: x, namespace: web}",
                 "apiVersion: v9/x\nkind: ConfigMap\nmetadata: {name: x, namespace: web}", "\tapiVersion: v1", "- a\n- b"):
        refused(text)


@test("a name cannot lead to another address of the cluster")
def _():
    for name in ('"../secrets/x"', '"a/b"', '"x?dryRun=All"', '"x%2f..%2fy"', '"."', '".."', '"a b"', '"x\\r\\nHost: y"', '""', "[a]", "5"):
        refused(f"apiVersion: v1\nkind: ConfigMap\nmetadata: {{name: {name}, namespace: web}}\n")
        refused(f"apiVersion: v1\nkind: ConfigMap\nmetadata: {{name: x, namespace: {name}}}\n")


@test("the same object twice is refused, also in two apps and without its namespace")
def _():
    for a, b in ((config("x"), config("x", "a: two")), (config("x", space="default"), "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: x}\n")):
        folder(one=SPACE + a, two=b)
        seen = run("apply")
        need(seen["code"] not in ("", "NOTHING") and not fake.changed, (seen, fake.changed))


@test("a link in the files does not bring in a file from outside")
def _():
    outside = os.path.join(work, "outside.yaml")
    with open(outside, "w") as file:
        file.write(config("outside"))
    folder(site=SPACE)
    os.symlink(outside, os.path.join(files, "apps", "site", "link.yaml"))
    run("apply")
    need(fake.get(MAPS + "outside") is None, "the file behind the link was applied")


# --- order and previews ----------------------------------------------------------------------------

@test("a preview writes nothing")
def _():
    folder(site=SPACE + config("site") + deployment("site"))
    run()
    need(not fake.changed and not [a for a in fake.asked if real_write(a[0], a[2])], fake.asked)


@test("objects are made in a safe order, and deleted in the other one")
def _():
    folder(site=deployment("site") + "apiVersion: v1\nkind: Service\nmetadata: {name: site, namespace: web}\nspec: {ports: [{port: 80}]}\n---\n" + secret("site", "stringData: {a: b}") + "apiVersion: v1\nkind: ServiceAccount\nmetadata: {name: site, namespace: web}\n---\n" + SPACE)
    need(run("apply")["code"] == "")
    order = []
    for _, path in ((c[0], c[1]) for c in fake.changed):
        if path.split("/")[-2] not in order:
            order.append(path.split("/")[-2])
    need(order == ["namespaces", "serviceaccounts", "secrets", "services", "deployments"], order)
    fake.changed.clear()
    folder(site=SPACE)
    run("apply")
    gone = [c[1].split("/")[-2] for c in fake.changed if c[0] == "DELETE"]
    need(gone == ["deployments", "services", "secrets", "serviceaccounts"], (gone, fake.changed))


@test("a resource type and an object of it arrive in one commit")
def _():
    crd = "apiVersion: apiextensions.k8s.io/v1\nkind: CustomResourceDefinition\nmetadata: {name: roses.garden.example}\nspec: {group: garden.example, scope: Namespaced, names: {plural: roses, singular: rose, kind: Rose}, versions: [{name: v1, served: true, storage: true, schema: {openAPIV3Schema: {type: object, x-kubernetes-preserve-unknown-fields: true}}}]}\n---\n"
    folder(site="apiVersion: garden.example/v1\nkind: Rose\nmetadata: {name: red, namespace: web}\nspec: {colour: red}\n---\n" + crd + SPACE)
    seen = run("apply")
    need(seen["code"] == "" and fake.get("/apis/garden.example/v1/namespaces/web/roses/red"), seen)


@test("an object that the preview refuses stops everything, also the good objects before it")
def _():
    fake.trouble = lambda m, p, q, b: (422, fake_cluster.status(422, "spec.selector: field is immutable", "spec.selector")) if m == "PATCH" and "/deployments/" in p else None
    folder(site=SPACE + config("site") + deployment("site"))
    seen = run("apply")
    need(seen["code"] not in ("", "NOTHING") and not fake.changed, (seen, fake.changed))


# --- what belongs to others ------------------------------------------------------------------------

@test("an object of somebody else is shown as a take-over, never as an own one")
def _():
    fake.put("/api/v1/namespaces/web", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
    foreign(MAPS + "site", "ConfigMap", {"data": {"a": "theirs"}})
    old = fake.get(MAPS + "site")
    folder(site=config("site"))
    # Only a preview: the program for tests also applies what must wait for the owner (step 4).
    seen = run()
    need(fake.get(MAPS + "site") == old and actions(seen) == [("Take", "ConfigMap", "site")], (seen, fake.get(MAPS + "site")))


@test("a manager with the name rosarium does not make an object ours")
def _():
    fake.put("/api/v1/namespaces/web", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
    foreign(MAPS + "site", "ConfigMap", {"data": {"a": "theirs"}}, manager="rosarium")
    old = fake.get(MAPS + "site")
    folder(site=config("site"))
    seen = run()
    need(fake.get(MAPS + "site") == old and actions(seen) == [("Take", "ConfigMap", "site")], seen)
    folder(site="")
    run("apply")
    need(fake.get(MAPS + "site") == old, "it was deleted")


@test("an object that somebody made again is neither changed nor deleted")
def _():
    folder(site=SPACE + config("site"))
    need(run("apply")["code"] == "")
    fake.objects.pop(MAPS + "site")
    foreign(MAPS + "site", "ConfigMap", {"data": {"a": "theirs"}})
    old = fake.get(MAPS + "site")
    need(actions(run()) == [("Take", "ConfigMap", "site")], "it is not a take-over")
    folder(site=SPACE)
    run("apply")
    need(fake.get(MAPS + "site") == old, "it was deleted")


def swap_before(kind_of_write):
    """Somebody replaces the object right before the real write."""
    def trouble(method, path, query, body):
        if method == kind_of_write and real_write(method, query) and path == MAPS + "site" and not body.startswith("["):
            fake.trouble = None
            fake.objects.pop(path, None)
            foreign(path, "ConfigMap", {"data": {"a": "theirs"}})
    return trouble


@test("an object that is replaced between preview and change stays")
def _():
    folder(site=SPACE + config("site"))
    run("apply")
    folder(site=SPACE + config("site", "a: two"))
    fake.trouble = swap_before("PATCH")
    run("apply")
    need(fake.trouble is None, "the test did not reach the write")
    need(fake.get(MAPS + "site")["data"] == {"a": "theirs"}, fake.get(MAPS + "site"))


@test("an object that is replaced between preview and delete stays")
def _():
    folder(site=SPACE + config("site"))
    run("apply")
    folder(site=SPACE)
    fake.trouble = swap_before("DELETE")
    run("apply")
    need(fake.trouble is None, "the test did not reach the delete")
    need((fake.get(MAPS + "site") or {}).get("data") == {"a": "theirs"}, fake.get(MAPS + "site"))


@test("an object that somebody makes between preview and making stays")
def _():
    fake.put("/api/v1/namespaces/web", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
    folder(site=config("site"))
    fake.trouble = swap_before("PATCH")
    run("apply")
    need(fake.trouble is None, "the test did not reach the write")
    need(fake.get(MAPS + "site")["data"] == {"a": "theirs"}, fake.get(MAPS + "site"))


@test("a broken or missing own list never leads to a delete or a change of others")
def _():
    folder(site=SPACE + config("site"))
    run("apply")
    foreign(MAPS + "theirs", "ConfigMap", {"data": {"a": "theirs"}})
    for text in (None, "", "{", "[]", "null"):
        for root, _, names in os.walk(data):
            for name in names:
                if text is None:
                    os.remove(os.path.join(root, name))
                else:
                    open(os.path.join(root, name), "w").write(text)
        fake.changed.clear()
        folder(site=SPACE)
        run("apply")
        need(fake.get(MAPS + "site") and fake.get(MAPS + "theirs") and not [c for c in fake.changed if c[0] == "DELETE"], (text, fake.changed))


# --- crashes and errors ----------------------------------------------------------------------------

def kill_at(number, after):
    """Stops the program by force at one real write, before or after the cluster did it."""
    count = [0]

    def trouble(method, path, query, body):
        if not real_write(method, query):
            return None
        count[0] += 1
        if count[0] != number:
            return None
        done = fake.answer(method, path, query, body) if after else (500, "")
        running[0].kill()
        return done
    return trouble


@test("stopped by force at every write, the next run ends in the state of the commit")
def _():
    text = SPACE + config("one") + config("two") + secret("s", "stringData: {a: b}")
    for after in (False, True):
        for number in range(1, 12):
            reset()
            folder(site=text)
            fake.trouble = kill_at(number, after)
            stopped = run("apply")["exit"] != 0
            fake.trouble = None
            seen = run("apply")
            need(seen["code"] == "" and all(fake.get(p) for p in (MAPS + "one", MAPS + "two", SECRETS + "s")), (number, after, seen))
            need(actions(run("apply")) == [], (number, after, "not quiet"))
            folder(site=SPACE)
            run("apply")
            need(not any(fake.get(p) for p in (MAPS + "one", MAPS + "two", SECRETS + "s")), (number, after, "it forgot its own objects", list(fake.objects)))
            if not stopped:
                break


@test("after a crash before making, an object that somebody else made meanwhile stays")
def _():
    fake.put("/api/v1/namespaces/web", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
    for manager in ("kubectl", "rosarium"):
        folder(site=config("site"))
        fake.trouble = kill_at(1, False)
        run("apply")
        fake.trouble = None
        foreign(MAPS + "site", "ConfigMap", {"data": {"a": "theirs"}}, manager=manager)
        need(actions(run()) == [("Take", "ConfigMap", "site")], (manager, "it is not a take-over"))
        folder(site="")
        run("apply")
        need(fake.get(MAPS + "site"), (manager, "it was deleted"))
        fake.objects.pop(MAPS + "site")


@test("stopped by force while deleting, the next run finishes it")
def _():
    for after in (False, True):
        for number in (1, 2):
            reset()
            folder(site=SPACE + config("one") + config("two"))
            run("apply")
            folder(site=SPACE)
            fake.trouble = kill_at(number, after)
            run("apply")
            fake.trouble = None
            seen = run("apply")
            need(seen["code"] == "" and not fake.get(MAPS + "one") and not fake.get(MAPS + "two"), (number, after, seen))


@test("errors of the cluster never make or delete anything")
def _():
    folder(site=SPACE + config("one") + config("two"))
    run("apply")
    folder(site=SPACE + config("one", "a: changed"))
    for code, text in ((401, "no"), (403, "no"), (429, "slow down"), (500, "broken"), (503, "away"), (200, "<html>not json"), (200, "{}"), (404, "404 page not found")):
        fake.changed.clear()
        fake.trouble = lambda m, p, q, b: (code, text)
        seen = run("apply")
        need(seen["code"] not in ("", "NOTHING") and not fake.changed, (code, text, seen))


@test("a failing list of kinds is not taken for a kind that is gone")
def _():
    folder(site=SPACE + config("one") + deployment("site"))
    run("apply")
    fake.changed.clear()
    fake.trouble = lambda m, p, q, b: (503, "away") if p == "/apis/apps/v1" else None
    seen = run("apply")
    need(seen["code"] not in ("", "NOTHING") and not fake.changed, (seen, fake.changed))


@test("an error halfway is told, and the next run repairs it")
def _():
    folder(site=SPACE + config("one") + config("two"))
    fake.trouble = lambda m, p, q, b: (500, "broken") if real_write(m, q) and p.endswith("/two") else None
    seen = run("apply")
    need(seen["code"] not in ("", "NOTHING"), seen)
    fake.trouble = None
    need(run("apply")["code"] == "" and fake.get(MAPS + "two"))


# --- deletes ---------------------------------------------------------------------------------------

@test("step 4: an empty repository does not delete everything")
def _():
    folder(site=SPACE + config("one") + config("two"))
    run("apply")
    fake.changed.clear()
    folder()
    seen = run("apply")
    need(not fake.changed, (seen, fake.changed))


@test("step 4: a removed namespace with something of somebody else stays")
def _():
    folder(site=SPACE + config("one"), other=config("x", space="default"))
    run("apply")
    foreign(MAPS + "theirs", "ConfigMap", {"data": {"a": "theirs"}})
    folder(other=config("x", space="default"))
    seen = run("apply")
    need(fake.get(MAPS + "theirs"), (seen, fake.changed))


@test("step 4: a removed volume claim is not deleted without a question")
def _():
    claim = "apiVersion: v1\nkind: PersistentVolumeClaim\nmetadata: {name: photos, namespace: web}\nspec: {accessModes: [ReadWriteOnce], resources: {requests: {storage: 1Gi}}}\n---\n"
    folder(site=SPACE + claim)
    need(run("apply")["code"] == "")
    folder(site=SPACE)
    seen = run("apply")
    need(fake.get("/api/v1/namespaces/web/persistentvolumeclaims/photos"), (seen, fake.changed))


# --- secrets ---------------------------------------------------------------------------------------

HIDDEN = "hunter2-Zq9-not-real"
CODED = base64.b64encode(HIDDEN.encode()).decode()


def silent(answer):
    need(HIDDEN not in answer["raw"] and CODED not in answer["raw"], "the value is in the output: " + answer["raw"].replace(HIDDEN, "[VALUE]").replace(CODED, "[CODED VALUE]"))


def on_disk():
    for root, _, names in os.walk(data):
        for name in names:
            with open(os.path.join(root, name), errors="replace") as file:
                text = file.read()
            need(HIDDEN not in text and CODED not in text, "the value is on the disk in " + name)


@test("a difference says that a secret changed, never its value")
def _():
    folder(site=SPACE + secret("s", f"stringData: {{password: {HIDDEN}}}"))
    silent(run())
    silent(run("apply"))
    fake.edit(SECRETS + "s", ("data", "password"), base64.b64encode(b"other").decode())
    fake.edit(SECRETS + "s", ("data", "extra"), CODED)
    seen = run("apply")
    silent(seen)
    need(("Change", "Secret", "s") in actions(seen), seen)
    folder(site=SPACE + secret("s", "stringData: {password: new}"))
    silent(run("apply"))
    folder(site=SPACE)
    silent(run("apply"))
    on_disk()


@test("a secret that an annotation repeats does not show up either")
def _():
    folder(site=SPACE + secret("s", "stringData: {password: new}"))
    run("apply")
    fake.edit(SECRETS + "s", ("metadata", "annotations", "kubectl.kubernetes.io/last-applied-configuration"), json.dumps({"data": {"password": CODED}}))
    seen = run("apply")
    silent(seen)
    on_disk()


@test("an error of the cluster that repeats a secret does not show it")
def _():
    folder(site=SPACE + secret("s", f"stringData: {{password: {HIDDEN}}}"))
    for code in (400, 403, 409, 422, 500):
        for dry in (True, False):
            for value in (HIDDEN, CODED):
                reset(keep_files=True)
                message = f'Secret in version "v1" cannot be handled: illegal base64 data: "{value}"'
                fake.trouble = lambda m, p, q, b: (code, fake_cluster.status(code, message, "data[password]")) if m == "PATCH" and "/secrets/" in p and ("dryRun" in q) == dry else None
                silent(run("apply"))
                on_disk()


@test("a broken file with a secret does not show the value")
def _():
    for text in (secret("s", f"stringData: {{password: {HIDDEN}"), secret("s", f"stringData:\n  password: {HIDDEN}\n password: {HIDDEN}"), secret("s", f"stringData: {{password: '{HIDDEN}}}"),
                 secret("s", f"stringData: {{password: *{HIDDEN}}}"), secret("s", f"stringData: {{{HIDDEN}: 1, {HIDDEN}: 2}}"), f"kind: Secret\nstringData: {{a: {HIDDEN}}}\n", secret("s", f"stringData: {HIDDEN}"),
                 json.dumps({"kind": "Secret", "data": CODED})[:-1] + f' "{HIDDEN}'):
        folder(site=SPACE, bad=text)
        seen = run("apply")
        silent(seen)
        need(text == secret("s", f"stringData: {HIDDEN}") or seen["code"] not in ("", "NOTHING"), (text.replace(HIDDEN, "[VALUE]"), seen["raw"].replace(HIDDEN, "[VALUE]")))


# --- added after reading the code ------------------------------------------------------------------

def own_again():
    """Rosarium knows its object, finishes what was interrupted, and then nothing differs."""
    seen = run()
    need(not any(a[0] in ("Take", "Make") for a in actions(seen)), seen)
    need(run("apply")["code"] == "" and actions(run()) == [], run())


CRD = "apiVersion: apiextensions.k8s.io/v1\nkind: CustomResourceDefinition\nmetadata: {name: %ss.garden.example}\nspec: {group: garden.example, scope: Namespaced, names: {plural: %ss, singular: %s, kind: %s}, versions: [%s]}\n---\n"


def crd(kind, *versions):
    low = kind.lower()
    return CRD % (low, low, low, kind, ", ".join(f"{{name: {v}, served: true, storage: {'true' if v == 'v1' else 'false'}, schema: {{openAPIV3Schema: {{type: object, x-kubernetes-preserve-unknown-fields: true}}}}}}" for v in versions))


def rose(spec, version="v1"):
    return f"apiVersion: garden.example/{version}\nkind: Rose\nmetadata: {{name: red, namespace: web}}\nspec: {{{spec}}}\n---\n"


ROSE = "/apis/garden.example/v1/namespaces/web/roses/red"


@test("late: another order of the init containers is seen and applied")
def _():
    def like_k3s(method, path, query, body):
        """The pretend cluster keeps the old order. A real one takes that of the applied file."""
        if method != "PATCH" or path != APPS + "site" or body.startswith("["):
            return None
        code, new = fake.answer(method, path, query, body)
        if code == 200:
            order = [c["name"] for c in json.loads(body)["spec"]["template"]["spec"]["initContainers"]]
            new["spec"]["template"]["spec"]["initContainers"].sort(key=lambda c: order.index(c["name"]))
            if "dryRun" not in query:
                fake.objects[path] = new
        return code, new

    def pod(*names):
        return "\n      initContainers: [" + ", ".join(f"{{name: {n}, image: a}}" for n in names) + "]"

    fake.trouble = like_k3s
    folder(site=SPACE + deployment("site", pod("backup", "migrate")))
    need(run("apply")["code"] == "")
    folder(site=SPACE + deployment("site", pod("migrate", "backup")))
    seen = run("apply")
    got = [c["name"] for c in fake.get(APPS + "site")["spec"]["template"]["spec"]["initContainers"]]
    need(got == ["migrate", "backup"], (got, seen))


@test("late: somebody makes an object without a conflict right before Rosarium does, and it stays as it is")
def _():
    fake.put("/api/v1/namespaces/web", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
    folder(site=config("site"))
    kept = []

    def trouble(method, path, query, body):
        if real_write(method, query):
            fake.trouble = None
            fake.put(MAPS + "site", {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "site", "namespace": "web"}, "data": {"b": "theirs"}})
            kept.append(fake.get(MAPS + "site"))
    fake.trouble = trouble
    seen = run("apply")
    need(kept and fake.get(MAPS + "site") == kept[0], (seen["code"], fake.get(MAPS + "site")))


@test("late: an object that was made, with the answer 500, is still Rosarium's own")
def _():
    def trouble(method, path, query, body):
        if method == "POST" and path + "/" == MAPS:
            fake.trouble = None
            fake.answer(method, path, query, body)
            return 500, fake_cluster.status(500, "etcdserver: request timed out")
    folder(site=SPACE + config("site"))
    fake.trouble = trouble
    run("apply")
    need(fake.get(MAPS + "site"), "the test did not make it")
    own_again()


@test("late: a cluster whose clock is ten seconds behind, and a crash after making")
def _():
    def trouble(method, path, query, body):
        if method == "POST" and path + "/" == MAPS:
            done = fake.answer(method, path, query, body)
            fake.objects[MAPS + "site"]["metadata"]["creationTimestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 10))
            running[0].kill()
            return done
    folder(site=SPACE + config("site"))
    fake.trouble = trouble
    run("apply")
    fake.trouble = None
    need(fake.get(MAPS + "site"), "the test did not make it")
    own_again()


@test("late: a new version of a type, an object that uses it, and another new type in one commit")
def _():
    def one_store(method, path, query, body):
        """All versions of a type show the same objects, as in a real cluster."""
        if path.startswith("/apis/garden.example/v2/namespaces/"):
            return fake.answer(method, path.replace("/v2/", "/v1/"), query, body)
    fake.trouble = one_store
    folder(site=SPACE + crd("Rose", "v1") + rose("colour: red"))
    need(run("apply")["code"] == "")
    new = SPACE + crd("Rose", "v1", "v2") + crd("Tulip", "v1") + rose("colour: blue", "v2")
    folder(site=new)
    first = run("apply")
    second = run()
    need(not any(a[0] == "Take" for a in actions(second)), ("Rosarium no longer knows its own object", first["raw"][:200], actions(second)))


@test("late: a large number that changes by one is applied")
def _():
    for number in (9007199254740993, 9007199254740992):
        folder(site=SPACE + crd("Rose", "v1") + rose(f"id: {number}"))
        seen = run("apply")
        need(fake.get(ROSE)["spec"]["id"] == number, (number, fake.get(ROSE)["spec"], seen))


@test("late: a field that a person added with kubectl apply --server-side is removed")
def _():
    folder(site=SPACE + config("site"))
    run("apply")
    fake.edit(MAPS + "site", ("data", "extra"), "by hand", manager="kubectl")
    fake.objects[MAPS + "site"]["metadata"]["managedFields"][-1]["operation"] = "Apply"
    seen = run("apply")
    need(fake.get(MAPS + "site")["data"] == {"a": "one"}, (actions(seen), fake.get(MAPS + "site")["data"]))


@test("late: rare values follow kubectl: y, n, -0644, 1_000, 0b11, 1e3")
def _():
    folder(site=SPACE + crd("Rose", "v1") + rose("a: y, b: n, c: -0644, d: 1_000, e: 0b11, f: 1e3"))
    seen = run("apply")
    need(seen["code"] == "", seen)
    got = fake.get(ROSE)["spec"]
    need(json.dumps(got, sort_keys=True) in ('{"a": true, "b": false, "c": -420, "d": 1000, "e": 3, "f": 1000}', '{"a": true, "b": false, "c": -420, "d": 1000, "e": 3, "f": 1000.0}'), got)


@test("late: a group that cannot be read does not make Rosarium forget its own object")
def _():
    folder(site=SPACE + crd("Rose", "v1") + rose("a: b") + config("x"))
    need(run("apply")["code"] == "")
    folder(site=SPACE + crd("Rose", "v1") + config("x", "a: two"))
    fake.trouble = lambda m, p, q, b: (404, "404 page not found") if p == "/apis/garden.example/v1" else (500, "{}") if p == "/apis/garden.example" else None
    run("apply")
    fake.trouble = None
    seen = run()
    # One group that cannot be read now stops everything, so the change of `x` is still open, too.
    need(actions(seen) == [("Change", "ConfigMap", "x"), ("Delete", "Rose", "red")], seen)


def reset(keep_files=False):
    fake.trouble = None
    fake.objects.clear()
    fake.objects.update({p: json.loads(json.dumps(o)) for p, o in BASE.items()})
    fake.changed.clear()
    fake.asked.clear()
    shutil.rmtree(data, ignore_errors=True)
    os.makedirs(data)
    if not keep_files:
        folder()


if __name__ == "__main__":
    for name, f in tests:
        if WORD not in name:
            continue
        reset()
        begin = time.time()
        try:
            f()
            results.append(True)
            print(f"ok    {name} ({time.time() - begin:.1f} s)", flush=True)
        except Exception as why:  # a test that breaks is a result, too
            results.append(False)
            print(f"WRONG {name}: {type(why).__name__}: {why}", flush=True)
    fake.stop()
    shutil.rmtree(work, ignore_errors=True)
    print(f"{sum(results)} of {len(results)} passed")
    sys.exit(0 if all(results) else 1)
