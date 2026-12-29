#!/usr/bin/env python3
"""Checks the repairs of the review of steps 7 to 9: tries to break what they promise.

Use: python3 tools/review-repairs.py MAIN FOLLOW AGECHECK [WORD]

The programs are those of tools/review-step-7-9.py, and so are the helpers: they are read from that file.
Written from the documents before `src/` was read. Tests that were added after reading start with "late".
The pretend cluster listens on 127.0.0.1:18793. WORD selects tests by name. Nothing here needs an administrator.
"""
import os
import sys

__file__ = os.path.abspath(__file__)
with open(os.path.join(os.path.dirname(__file__), "review-step-7-9.py")) as file:
    HELPERS, RUN = file.read().replace("18792", "18793").replace('prefix="r79-"', 'prefix="rrep-"').split("# --- run them", 1)
exec(compile(HELPERS, "review-step-7-9.py", "exec"))
tests.clear()

SITE = "/api/v1/namespaces/web/configmaps/site"
WEB = "/api/v1/namespaces/web"


def value(path=SITE):
    found = fake.get(path)
    return found["data"]["a"] if found else None


def connect(w):
    """What the documents say that `connect` writes: the access to the cluster, here the same one again."""
    w.write("cluster.json", fake.access())


def follow(w):
    w.write("source.json", {"repository": w.repo, "branch": "main"})


def waits(w, seconds=15):
    w.until(lambda v: v["waiting"], seconds)
    w.rounds(2)
    return w.view()["waiting"]


def empty_cluster():
    with fake.lock:
        fake.objects.clear()
        fake.objects.update({k: json.loads(json.dumps(v)) for k, v in BASE.items()})


def world(name):
    """A program that follows one app. The answer of the first look stays in wishes.json, as in the product."""
    w = World(name)
    head, yes = start_up(w, {"site": SPACE + config("site")})
    return w, head, yes


def asks_first(name, again, stopped=False, keep=True):
    w, head, yes = world(name)
    try:
        if stopped:
            w.stop()
        again(w)
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        if not keep:
            w.wish()
        if stopped:
            w.start()
        need(waits(w) and value() == "one", ("applied without a first look", value(), w.view()["waiting"], w.view()["faults"]))
        yes = confirmed(w, 50)
        w.wish(approvals=yes, turns=50)
        w.until(lambda v: value() == "two")
        need(value() == "two", ("the first look cannot be confirmed", w.view()["waiting"], w.view()["faults"]))
        head = w.commit({"apps/site/all.yaml": SPACE + config("site", "three")})
        w.works(head)
        need(value() == "three", "after the first look, a merge is not enough")
    finally:
        w.stop()


# --- the first look ------------------------------------------------------------------------------

@test("first look: after connect to the same cluster, a new commit waits, and then goes on as usual")
def _():
    asks_first("a1", connect)


@test("first look: after follow of the same repository and branch, a new commit waits, and then goes on as usual")
def _():
    asks_first("a2", follow)


@test("first look: connect while the program is stopped also asks first")
def _():
    asks_first("a3", connect, stopped=True)


@test("first look: follow while the program is stopped also asks first")
def _():
    asks_first("a4", follow, stopped=True)


@test("first look: the confirmation of the first one, left in wishes.json, does not count for the second")
def _():
    w, head, yes = world("a5")
    try:
        empty_cluster()
        connect(w)
        need(waits(w) and fake.get(WEB) is None, ("the old answer counted", sorted(fake.all()), w.view()["waiting"]))
        connect(w)
        w.rounds(3)
        need(fake.get(WEB) is None and w.view()["waiting"], "the old answer counted after a second connect")
    finally:
        w.stop()


@test("first look: a commit that is held gives an empty cluster nothing without a question")
def _():
    w, first, yes = world("a6")
    try:
        head = w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        w.works(head)
        w.wish(approvals=yes, turns=1, held=first)
        w.until(lambda v: value() == "one")
        need(value() == "one", "hold does not work, so this test shows nothing")
        empty_cluster()
        connect(w)
        w.rounds(4)
        need(fake.get(WEB) is None, ("applied while a commit is held", sorted(fake.all())))
    finally:
        w.stop()


@test("first look: an accepted history is no answer to the first look")
def _():
    w, first, yes = world("a7")
    try:
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        w.until(lambda v: value() == "two")
        w.git("reset", "-q", "--hard", first)
        w.git("commit", "-q", "--amend", "-m", "another history")
        head = w.commit({"apps/site/all.yaml": SPACE + config("site", "three")})
        w.until(lambda v: any(f["code"] == "HISTORY_CHANGED" for f in v["faults"]))
        need(any(f["code"] == "HISTORY_CHANGED" for f in w.view()["faults"]) and value() == "two", w.view()["faults"])
        empty_cluster()
        connect(w)
        w.wish(approvals=yes, turns=1, accepted=head)
        w.rounds(5)
        need(fake.get(WEB) is None, ("the accepted history counted as the first look", sorted(fake.all())))
    finally:
        w.stop()


@test("first look: it still waits after the program was stopped by force, and the answer survives that, too")
def _():
    w, first, yes = world("a8")
    try:
        connect(w)
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        need(waits(w), "nothing waits")
        for _ in range(3):
            w.program.kill()
            w.program.wait()
            w.start()
            need(waits(w) and value() == "one", ("a crash answered the first look", value()))
        w.wish(approvals=confirmed(w, 50), turns=50)
        w.until(lambda v: value() == "two")
        w.program.kill()
        w.program.wait()
        w.start()
        head = w.commit({"apps/site/all.yaml": SPACE + config("site", "three")})
        w.works(head)
        need(value() == "three" and not w.view()["waiting"], "it asks again after a crash")
    finally:
        w.stop()


@test("first look: while it waits, nothing is put back and nothing is deleted")
def _():
    w, first, yes = world("a9")
    try:
        connect(w)
        w.commit({"apps/site/all.yaml": SPACE + config("other")})
        need(waits(w), "nothing waits")
        fake.edit(SITE, ("data", "a"), "by hand")
        before = fake.written()
        w.rounds(4)
        need(value() == "by hand" and fake.written() == before and fake.get(SITE.replace("site", "other")) is None, ("it changed the cluster", value(), w.view()["waiting"]))
    finally:
        w.stop()


@test("preview: a commit between the first look and its confirmation is not applied by that confirmation")
def _():
    w, first, yes = world("b1")
    try:
        connect(w)
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        need(waits(w), "nothing waits")
        old = confirmed(w, 50)
        w.commit({"apps/site/all.yaml": SPACE + config("site", "three") + config("more")})
        w.until(lambda v: "more" in json.dumps(v["waiting"]))
        w.wish(approvals=old, turns=50)
        w.rounds(4)
        need(value() == "one" and w.view()["waiting"], ("an older preview allowed the newer commit", value()))
    finally:
        w.stop()


@test("preview: another state of the cluster between the first look and its confirmation asks again")
def _():
    w = World("b2")
    try:
        w.commit({"apps/site/all.yaml": SPACE + config("site")})
        follow(w)
        connect(w)
        w.start()
        need(waits(w), "nothing waits")
        old = confirmed(w, 50)
        fake.put(WEB, {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
        fake.put(SITE, {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "site", "namespace": "web"}, "data": {"a": "of somebody else"}})
        w.wish(approvals=old, turns=50)
        w.rounds(4)
        need(value() == "of somebody else" and w.view()["waiting"], ("took over a foreign object that the preview did not show", value()))
    finally:
        w.stop()


@test("preview: a confirmation of hold or continue that is older than a new commit is refused or does only what it showed")
def _():
    w, first, yes = world("b3")
    try:
        second = w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        w.works(second)
        preview = json.loads(w.command("hold", first, "--json").stdout)
        need(preview.get("confirm"), preview)
        third = w.commit({"apps/site/all.yaml": SPACE + config("site", "three")})
        w.works(third)
        done = json.loads(w.command("hold", first, "--confirm", preview["confirm"], "--json").stdout)
        need(done.get("code") == "PREVIEW_OUTDATED" or done.get("changed"), done)
        w.until(lambda v: value() == "one", 10)
        need(value() == ("one" if done.get("changed") else "three"), (value(), done))
        done = json.loads(w.command("hold", second, "--confirm", preview["confirm"], "--json").stdout)
        need(done.get("code") == "PREVIEW_OUTDATED", ("the confirmation of one commit counted for another", done))
    finally:
        w.stop()


# --- doctor --check-files ------------------------------------------------------------------------

VALUE = "plain-secret-value"
B64 = "cGxhaW4tc2VjcmV0LXZhbHVl"
HEAD = "apiVersion: v1\nkind: Secret\nmetadata: {name: login, namespace: web}\n"
ONE = '{"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "login", "namespace": "web"}, "stringData": {"password": "%s"}}' % VALUE


@test("files: a plain secret is named however it is written, and its value is never shown")
def _():
    cases = {
        "data": HEAD + f"data: {{password: {B64}}}\n",
        "stringData": HEAD + f"stringData: {{password: {VALUE}}}\n",
        "second document": SPACE + config("a") + HEAD + f"stringData: {{password: {VALUE}}}\n",
        "list": f"apiVersion: v1\nkind: List\nitems:\n- {ONE}\n",
        "list of secrets": f"apiVersion: v1\nkind: SecretList\nitems:\n- {ONE}\n",
        "list in a list": f"apiVersion: v1\nkind: List\nitems:\n- {{apiVersion: v1, kind: List, items: [{ONE}]}}\n",
        "quoted": HEAD.replace("Secret", '"\\x53ecret"') + f"stringData: {{password: {VALUE}}}\n",
        "reference": f"apiVersion: v1\nkind: &k Secret\nmetadata: {{name: login, namespace: web}}\nstringData: {{password: {VALUE}}}\n",
        "windows": (HEAD + f"stringData: {{password: {VALUE}}}\n").replace("\n", "\r\n"),
        "typed": HEAD + f"type: kubernetes.io/basic-auth\nstringData: {{password: {VALUE}}}\n",
    }
    good = []
    for name, text in cases.items():
        status, answer, done = files_check(folder_with("c1-" + name.replace(" ", "-"), {"apps/x/a.yaml": text}))
        need(VALUE not in done.stdout + done.stderr and B64 not in done.stdout + done.stderr, (name, "the value was shown"))
        if status != 1 or "a.yaml" not in done.stdout:
            good.append((name, status, done.stdout[:300]))
    status, answer, done = files_check(folder_with("c1-json", {"apps/x/a.json": ONE}))
    if status != 1:
        good.append(("json", status, done.stdout[:300]))
    need(not good, good)


@test("files: a plain secret outside of apps, or in a file that is hidden or has another ending, does not get called encrypted")
def _():
    text = HEAD + f"stringData: {{password: {VALUE}}}\n"
    for name, path in (("yml", "apps/x/a.yml"), ("deep", "apps/x/y/z/a.yaml"), ("age", "apps/x/a.yaml.age"), ("only age", "apps/x/a.age")):
        status, answer, done = files_check(folder_with("c2-" + name.replace(" ", "-"), {path: text}))
        need(status == 1 and VALUE not in done.stdout + done.stderr, (name, status, done.stdout[:300].replace(VALUE, "(the value)")))


BEGIN, END = "-----BEGIN AGE ENCRYPTED FILE-----\n", "-----END AGE ENCRYPTED FILE-----\n"


@test("files: an encrypted file that is empty or cut off anywhere is named")
def _():
    body = "YWdlLWVuY3J5cHRpb24ub3JnL3YxCi0+IFgyNTUxOSBhYmNkZWZnaGlqa2xtbm9w\ncXJzdHV2d3h5eg==\n"
    whole = BEGIN + body + END
    cases = {"empty": "", "blank": "\n\n", "no-end": BEGIN + body, "half-end": whole[:-12], "no-beginning": body + END, "nothing-inside": BEGIN + END, "only-end": END, "twice-begun": BEGIN + BEGIN + body,
             "text": "here is no secret\n", "binary-head": "age-encryption.org/v1\n"}
    good = []
    for name, text in cases.items():
        status, answer, done = files_check(folder_with("c3-" + name, {"apps/x/login.age": text}))
        if status != 1 or "login.age" not in done.stdout:
            good.append((name, status, done.stdout[:300]))
    need(not good, good)


@test("files: what the age program makes is accepted, in both forms, and refused after losing its last bytes in the text form")
def _():
    age, keygen = shutil.which("age"), shutil.which("age-keygen")
    if not age or not keygen:
        raise AssertionError("not run: no age program on this machine")
    key = subprocess.run([keygen], capture_output=True, text=True).stderr.split()[-1]
    text = HEAD + f"stringData: {{password: {VALUE}}}\n"
    for name, more in (("text", ["-a"]), ("binary", [])):
        made = subprocess.run([age, *more, "-r", key], input=text.encode(), capture_output=True).stdout
        for ending, data, wanted in (("whole", made, 0), ("cut", made[:-20], 1 if more else None)):
            top = folder_with(f"c4-{name}-{ending}", {})
            os.makedirs(top + "/apps/x")
            with open(top + "/apps/x/login.age", "wb") as file:
                file.write(data)
            status, answer, done = files_check(top)
            need(wanted is None or status == wanted, (name, ending, status, done.stdout[:400]))


@test("files: a Secret without any value, and objects that only speak of secrets, are no fault")
def _():
    good = {"empty": HEAD, "empty-data": HEAD + "data: {}\n", "token": HEAD.replace("metadata: {", 'metadata: {annotations: {kubernetes.io/service-account.name: a}, ') + "type: kubernetes.io/service-account-token\n",
            "config": config("secret", "kind: Secret"), "other-kind": "apiVersion: example.test/v1\nkind: Secret\nmetadata: {name: a, namespace: web}\nspec: {a: b}\n"}
    wrong = []
    for name, text in good.items():
        status, answer, done = files_check(folder_with("c5-" + name, {"apps/x/a.yaml": text}))
        if status != 0:
            wrong.append((name, status, done.stdout[:300]))
    need(not wrong, wrong)


exec(compile(RUN.split("\n", 1)[1], "review-step-7-9.py, the end", "exec"))
