#!/usr/bin/env python3
"""Checks the repairs of the minor findings in docs/plans/review-repairs.md: tries to break what they promise.

Use: python3 tools/review-minor.py MAIN FOLLOW AGECHECK [WORD]

The programs are those of tools/review-step-7-9.py. The helpers are read from tools/review-repairs.py, which reads the others.
Written from the documents before `src/` was read. Tests that were added after reading start with "late".
The pretend cluster listens on 127.0.0.1:18793. WORD selects tests by name. Nothing here needs an administrator.
"""
import os

__file__ = os.path.abspath(__file__)
with open(os.path.join(os.path.dirname(__file__), "review-repairs.py")) as file:
    TEXT = file.read()
exec(compile(TEXT.split("# --- the first look", 1)[0], "review-repairs.py", "exec"))
# Its helpers for the step of `backup`.
exec(compile("def hand_over(" + TEXT.split("def hand_over(", 1)[1].split('@test("late: a backup works', 1)[0], "review-repairs.py", "exec"))

import base64  # noqa: E402


def same_again(w, again):
    """`follow` or `connect` once more while cluster and files are equal. Gives what waits."""
    again(w)
    need(waits(w), ("nothing to confirm", w.view()["apps"], w.view()["faults"]))
    return w.view()["waiting"]


def waiting_apps(w):
    return [a for a in w.view()["apps"] if a["state"] == "waiting"]


# --- the first look when nothing is different ----------------------------------------------------

def ends(name, again):
    w, head, yes = world(name)
    try:
        written = fake.written()
        seen = same_again(w, again)
        number = str(seen[0]["number"])
        for words in (("status", "--json"), ("explain", number, "--json")):
            need(json.loads(w.command(*words).stdout).get("ok"), words)
        need(fake.written() == written, "it wrote to the cluster before the answer")
        w.wish(approvals=confirmed(w, 50), turns=50)
        w.until(lambda v: not v["waiting"] and not any(a["state"] == "waiting" for a in v["apps"]))
        w.rounds(2)
        need(not w.view()["waiting"] and not waiting_apps(w), ("the answer does not end it", w.view()["waiting"], w.view()["apps"]))
        need(json.loads(w.command("status", "--json").stdout)["healthy"], w.command("status", "--json").stdout)
        w.works(w.commit({"apps/site/all.yaml": SPACE + config("site", "two")}))
        need(value() == "two", "after the first look, a merge is not enough")
    finally:
        w.stop()


@test("equal: after follow, the owner can confirm, it is healthy, and the next merge is enough")
def _():
    ends("m1", follow)


@test("equal: after connect, the owner can confirm, it is healthy, and the next merge is enough")
def _():
    ends("m2", connect)


@test("equal: a commit between preview and answer is not applied by that answer")
def _():
    w, head, yes = world("m3")
    try:
        same_again(w, follow)
        old = confirmed(w, 50)
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        w.wish(approvals=old, turns=50)
        w.rounds(5)
        need(value() == "one" and w.view()["waiting"], ("applied what the owner did not see", value(), w.view()["waiting"]))
        w.wish(approvals=confirmed(w, 60), turns=60)
        w.until(lambda v: value() == "two")
        need(value() == "two", "a new answer does not count")
    finally:
        w.stop()


@test("equal: a change by hand between preview and answer is not put back by that answer")
def _():
    w, head, yes = world("m4")
    try:
        same_again(w, follow)
        old = confirmed(w, 50)
        w.stop()
        fake.edit(SITE, ("data", "a"), "by hand")
        w.wish(approvals=old, turns=50)
        w.start()
        w.until(lambda v: v["rounds"] > 2)
        w.rounds(4)
        need(value() == "by hand" and w.view()["waiting"], ("put back what the owner did not see", value(), w.view()["waiting"]))
    finally:
        w.stop()


@test("equal: the answer does not count for another repository with the same commit")
def _():
    w, head, yes = world("m5")
    try:
        same_again(w, follow)
        old = confirmed(w, 50)
        other = os.path.join(w.at, "other")
        w.git("clone", "-q", w.repo, other)
        w.stop()
        w.repo = other
        follow(w)
        w.wish(approvals=old, turns=50)
        w.start()
        need(waits(w), ("the answer for one repository counted for another", w.view()["apps"], w.view()["faults"]))
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        w.rounds(5)
        need(value() == "one", "a commit of the other repository was applied")
    finally:
        w.stop()


@test("equal: a used answer does not count for a second follow or connect")
def _():
    w, head, yes = world("m6")
    try:
        same_again(w, follow)
        old = confirmed(w, 50)
        w.wish(approvals=old, turns=50)
        w.until(lambda v: not v["waiting"])
        for again in (follow, connect):
            again(w)
            w.rounds(3)
            need(waits(w), ("the used answer counted again", again.__name__))
            w.commit({"apps/site/all.yaml": SPACE + config("site", again.__name__)})
            w.rounds(4)
            need(value() == "one", ("applied without a question", again.__name__))
            w.commit({"apps/site/all.yaml": SPACE + config("site", "one")})
            w.rounds(3)
    finally:
        w.stop()


@test("equal: an accepted history does not answer it")
def _():
    w, head, yes = world("m7")
    try:
        same_again(w, follow)
        w.wish(accepted=head)
        w.rounds(3)
        need(w.view()["waiting"], "the accepted history ended the first look")
        w.commit({"apps/site/all.yaml": SPACE + config("site", "two")})
        w.rounds(4)
        need(value() == "one", "applied without a first look")
    finally:
        w.stop()


@test("equal: it waits after a stop by force, and the answer stays after another one")
def _():
    w, head, yes = world("m8")
    try:
        same_again(w, follow)
        w.program.kill()
        w.program.wait()
        w.start()
        need(waits(w), "a crash answered it")
        w.wish(approvals=confirmed(w, 50), turns=50)
        w.until(lambda v: not v["waiting"])
        w.program.kill()
        w.program.wait()
        w.start()
        w.until(lambda v: v["rounds"] > 2)
        w.rounds(3)
        need(not w.view()["waiting"] and not waiting_apps(w), "it asks again after a crash")
    finally:
        w.stop()


# --- encrypted files -----------------------------------------------------------------------------

BEGIN, END = "-----BEGIN AGE ENCRYPTED FILE-----", "-----END AGE ENCRYPTED FILE-----"


def b64(data):
    return base64.b64encode(data).decode().rstrip("=")


def age_file(recipients=1, size=100, stanza=None):
    """The shape of a file as C2SP/age.md describes it, with chance instead of real encryption."""
    head = "age-encryption.org/v1\n"
    for _ in range(recipients):
        head += stanza or f"-> X25519 {b64(os.urandom(32))}\n{b64(os.urandom(32))}\n"
    return head.encode() + f"--- {b64(os.urandom(32))}\n".encode() + os.urandom(16) + os.urandom(size + 16)


def armor(data, line_end="\n"):
    text = base64.b64encode(data).decode()
    lines = [text[i:i + 64] for i in range(0, len(text), 64)]
    return line_end.join([BEGIN, *lines, END, ""]).encode()


def check_age(name, data):
    top = folder_with("age-" + name.replace(" ", "-"), {})
    os.makedirs(top + "/apps/x")
    with open(top + "/apps/x/login.age", "wb") as file:
        file.write(data)
    status, answer, done = files_check(top)
    return status, done.stdout


@test("age: whole files are accepted, in both forms and with other line ends")
def _():
    # A body of 48 bytes fills a line, so the format wants an empty line after it.
    full = f"-> other {b64(os.urandom(8))}\n{b64(os.urandom(48))}\n\n"
    password = f"-> scrypt {b64(os.urandom(16))} 18\n{b64(os.urandom(32))}\n"
    good = {
        "binary": age_file(), "binary two keys": age_file(2), "binary smallest": age_file(size=1), "binary full line": age_file(stanza=full),
        "binary password": age_file(stanza=password), "binary large": age_file(size=1_000_000),
        "text": armor(age_file()), "text two keys": armor(age_file(2)), "text windows": armor(age_file(), "\r\n"),
        "text no last line end": armor(age_file()).rstrip(b"\n"), "text large": armor(age_file(size=1_000_000)),
    }
    wrong = []
    for name, data in good.items():
        status, out = check_age(name, data)
        if status != 0:
            wrong.append((name, out[:300]))
    need(not wrong, wrong)


@test("age: a file that was cut inside its beginning is named, in both forms")
def _():
    data = age_file(2)
    beginning = data.index(b"\n--- ") + 48
    wrong = []
    for at in (0, 5, 21, 22, 30, 80, 120, beginning - 20, beginning):
        if check_age(f"cut {at}", data[:at])[0] != 1:
            wrong.append(("binary", at, beginning))
    text = armor(data)
    for at in (10, 36, 100, len(text) - 36, len(text) - 10):
        if check_age(f"text cut {at}", text[:at])[0] != 1:
            wrong.append(("text", at))
    need(not wrong, wrong)


@test("age: a file over the limit of the server is named, and one of 400 MB does not fill the memory")
def _():
    status, out = check_age("too large", age_file(size=2_000_000))
    need(status == 1 and "login.age" in out, (status, out[:300]))
    top = folder_with("age-huge", {"apps/x/a.yaml": SPACE})
    with open(top + "/apps/x/huge.age", "wb") as file:
        file.write(age_file())
        file.truncate(400_000_000)
    child = subprocess.Popen([MAIN, "doctor", "--check-files", top, "--json"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV, cwd=work)
    out = child.stdout.read().decode()
    used = os.wait4(child.pid, 0)[2].ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    need(used < 100_000_000 and "huge.age" in out, (used, out[:300]))


# --- the step that hands a backup over -----------------------------------------------------------

def made(name, mode=0o700):
    path = os.path.join(work, name)
    os.mkdir(path)
    os.chmod(path, mode)
    return path


def full_part(name):
    part = part_of(name)
    os.makedirs(part + "/logs")
    for path in ("logs/a.log", "zz-last", ".hidden", "rosarium-backup.json"):
        with open(os.path.join(part, path), "w") as file:
            file.write(path)
    return part


def files_in(top):
    return sorted(os.path.relpath(os.path.join(at, f), top) for at, _, names in os.walk(top) for f in names)


@test("backup: every file arrives, also in a folder with the setgid bit, and nobody else can enter")
def _():
    part = full_part("h1-part")
    for name, mode in (("h1-plain", 0o700), ("h1-group", 0o2700)):
        place = made(name, mode)
        done = hand_over(place, part)
        need(done.returncode == 0 and files_in(place) == files_in(part), (name, done.stderr, files_in(place)))
        need(os.stat(place).st_mode & 0o077 == 0, (name, oct(os.stat(place).st_mode)))


@test("backup: a copy that breaks off fails and has no note")
def _():
    for broken in ("data/source.json", "logs/a.log", "zz-last", ".hidden"):
        name = "h2-" + broken.replace("/", "-")
        part, place = full_part(name + "-part"), made(name)
        os.chmod(os.path.join(part, broken), 0)
        done = hand_over(place, part)
        need(done.returncode != 0, (broken, "reported success"))
        need("rosarium-backup.json" not in files_in(place), (broken, "the note is there without all files", files_in(place)))


@test("backup: odd names of the folder are taken as they are")
def _():
    part = full_part("h3-part")
    for i, name in enumerate(("with space", "$(touch owned)", "a;touch owned", "line\nend", "line-end\n", "*", "-n", "'quote\"", "\u00fc")):
        os.mkdir(os.path.join(work, f"h3-{i}"))
        place = made(os.path.join(f"h3-{i}", name))
        done = hand_over(place, part)
        need(done.returncode == 0 and files_in(place) == files_in(part), (name, done.stderr, files_in(place)))
    need(not os.path.exists("owned"), "a name was run as a command")


@test("backup: a link, also with a slash or a point after it, does not lead into another private folder")
def _():
    part, other = full_part("h4-part"), made("h4-other")
    os.symlink(other, os.path.join(work, "h4-link"))
    for end in ("", "/", "/.", "//"):
        hand_over(os.path.join(work, "h4-link") + end, part)
        need(not os.listdir(other), ("written through the link", end, os.listdir(other)))


@test("backup: a folder that has something in it, or that others can enter, gets nothing")
def _():
    part = full_part("h5-part")
    for name, mode, inside in (("h5-hidden", 0o700, ".x"), ("h5-open", 0o755, ""), ("h5-group", 0o770, ""), ("h5-sticky-open", 0o1777, "")):
        place = made(name, mode)
        if inside:
            open(os.path.join(place, inside), "w").close()
        done = hand_over(place, part)
        need(done.returncode != 0 and files_in(place) == ([inside] if inside else []), (name, done.returncode, files_in(place)))


exec(compile(RUN.split("\n", 1)[1], "review-step-7-9.py, the end", "exec"))
