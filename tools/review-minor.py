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
    """As the product makes it: private, with the note and the folder `data`, which holds everything else.

    Corrected after reading: at first it was open to all and had files next to `data`, which the product never makes.
    """
    part = part_of(name)
    os.chmod(part, 0o700)
    for path in ("data/a.log", "data/zz-last", "data/.hidden", "rosarium-backup.json"):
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
    for broken in ("data/source.json", "data/a.log", "data/zz-last", "data/.hidden"):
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


@test("backup: a link does not lead into another private folder, also when the folder around it is a link")
def _():
    part, other = full_part("h4-part"), made("h4-other")
    # Corrected after reading: at first it also tried names that end with a slash. The product makes the name, and it ends with a Z.
    os.symlink(other, os.path.join(work, "h4-link"))
    os.symlink(work, os.path.join(work, "h4-around"))
    for place in ("h4-link", "h4-around/h4-link"):
        done = hand_over(os.path.join(work, place), part)
        need(done.returncode != 0 and not os.listdir(other), ("written through the link", place, os.listdir(other)))


@test("backup: a folder that has something in it, or that others can enter, gets nothing")
def _():
    part = full_part("h5-part")
    for name, mode, inside in (("h5-hidden", 0o700, ".x"), ("h5-open", 0o755, ""), ("h5-group", 0o770, ""), ("h5-sticky-open", 0o1777, "")):
        place = made(name, mode)
        if inside:
            open(os.path.join(place, inside), "w").close()
        done = hand_over(place, part)
        need(done.returncode != 0 and files_in(place) == ([inside] if inside else []), (name, done.returncode, files_in(place)))


# --- added after reading the code ----------------------------------------------------------------

@test("late: the first look does not say that the cluster is like the files when an app cannot be opened")
def _():
    w = World("n1")
    try:
        # A key from the documents of `age`, as in tools/age-test.py. It protects nothing.
        with open(os.path.join(ROOT, "tools/age-test.py")) as file:
            key = next(line for line in file if line.startswith("ANY = ")).split('"')[1]
        keys, plain = os.path.join(w.at, "keys"), os.path.join(w.at, "plain")
        os.mkdir(keys, 0o700)
        with open(plain, "w") as file:
            file.write(SPACE + config("site"))
        age = lambda *words: subprocess.run([AGECHECK, *words], capture_output=True, text=True, timeout=60).stdout
        need(age("restore", keys, key) == "ok\n", "no key was made, so this test shows nothing")
        sealed = age("make", keys, plain)
        need(sealed.startswith(BEGIN), "nothing was encrypted, so this test shows nothing")
        w.commit({"apps/site/all.yaml.age": sealed})
        follow(w)
        w.write("cluster.json", fake.access())
        w.start()
        w.until(lambda v: v["waiting"] or v["faults"])
        w.rounds(2)
        seen = w.view()
        if not seen["waiting"]:
            return
        said = json.dumps(seen["waiting"][0]["does"])
        w.wish(approvals=confirmed(w, 50), turns=50)
        w.rounds(3)
        # What `recovery-key --restore` writes.
        for name in ("secret-keys", "recovery-key.pub"):
            shutil.copy(os.path.join(keys, name), os.path.join(w.data, name + ".new"))
            os.replace(os.path.join(w.data, name + ".new"), os.path.join(w.data, name))
        w.until(lambda v: value(), 15)
        need("like the files" not in said, ("said", said, "faults", [f["code"] for f in seen["faults"]], "after the key came, without another question, the cluster got", value()))
    finally:
        w.stop()


@test("added: the first look names an app that cannot be opened, and asks again when it can")
def _():
    # Not by the reviewer: added with the repair of finding 1.
    w = World("n1b")
    try:
        # A key from the documents of `age`, as in tools/age-test.py. It protects nothing.
        with open(os.path.join(ROOT, "tools/age-test.py")) as file:
            key = next(line for line in file if line.startswith("ANY = ")).split('"')[1]
        keys, plain = os.path.join(w.at, "keys"), os.path.join(w.at, "plain")
        os.mkdir(keys, 0o700)
        with open(plain, "w") as file:
            file.write(SPACE + config("site"))
        age = lambda *words: subprocess.run([AGECHECK, *words], capture_output=True, text=True, timeout=60).stdout
        need(age("restore", keys, key) == "ok\n", "no key was made, so this test shows nothing")
        sealed = age("make", keys, plain)
        need(sealed.startswith(BEGIN), "nothing was encrypted, so this test shows nothing")
        w.commit({"apps/site/all.yaml.age": sealed, "apps/other/a.yaml": SPACE.replace("name: web", "name: other")})
        follow(w)
        w.write("cluster.json", fake.access())
        w.start()
        w.until(lambda v: v["waiting"] and v["faults"])
        old = w.view()["waiting"][0]
        need(any("cannot show" in line and "apps/site/all.yaml.age" in line for line in old["does"]), old["does"])
        for name in ("secret-keys", "recovery-key.pub"):
            shutil.copy(os.path.join(keys, name), os.path.join(w.data, name + ".new"))
            os.replace(os.path.join(w.data, name + ".new"), os.path.join(w.data, name))
        w.until(lambda v: v["waiting"] and not v["faults"], 15)
        new = w.view()["waiting"][0]
        need((old["number"], old["hash"]) != (new["number"], new["hash"]) and not any("cannot show" in line for line in new["does"]), (old, new))
        # The answer to the old question must not count for the new one.
        w.wish(approvals=[{"commit": old["commit"], "hash": old["hash"], "prints": old["prints"], "turn": 50}], turns=50)
        w.rounds(3)
        need(w.view()["waiting"] and value() is None, ("applied without a question", value()))
    finally:
        w.stop()


@test("late: the preview of an empty first look gets another number with another commit")
def _():
    w, head, yes = world("n2")
    try:
        old = same_again(w, follow)[0]
        second = w.commit({"README.md": "x"})
        w.until(lambda v: v["waiting"] and v["waiting"][0]["commit"] == second)
        new = w.view()["waiting"][0]
        need(new["commit"] == second, "the new commit is not shown")
        # `confirm` compares the number, the hash and the lines, and nothing else.
        need((old["number"], old["hash"]) != (new["number"], new["hash"]), ("the same number and hash for two commits", old["number"], old["commit"][:7], new["commit"][:7]))
    finally:
        w.stop()


def step_in(folder, place, part, before=""):
    """As hand_over, but started in `folder`, and with `before` in front of the step."""
    step = next(line for line in open(os.path.join(ROOT, "src/backup.blood")) if line.startswith("const HAND_OVER")).split('r#"')[1].rsplit('"#', 1)[0].replace("= 0:700", f"= {os.getuid()}:700")
    gnu = "/opt/homebrew/opt/coreutils/libexec/gnubin:" + os.environ["PATH"]
    return subprocess.run(["bash", "-c", before + step, "sh", place, part], cwd=folder, env={"PATH": gnu}, capture_output=True, text=True)


@test("late: a backup works with a folder that is given from where the owner is, such as `backup .`")
def _():
    around, part = made("n3"), full_part("n3-part")
    os.mkdir(around + "/there", 0o700)
    # Corrected after the repair: the second name was the same folder again, and no longer empty.
    os.mkdir(around + "/here", 0o700)
    os.mkdir(around + "/sub")
    os.mkdir(around + "/sub/there", 0o700)
    done = [(place, step_in(around, place, part).returncode) for place in (os.path.join(around, "there"), "./here", "sub/there")]
    need(all(code == 0 for _, code in done), done)


@test("late: the second copy of a backup leaves alone what the first one wrote to the disk")
def _():
    part, place = full_part("n4-part"), made("n4-place")
    # `sync` stands between the two copies. This one marks what is on the disk then.
    # Corrected in the second check: only the first time, because the repaired step calls it once more at the end.
    done = step_in(work, place, part, "sync() { [ -e marked ] || printf marked > data/source.json; : > marked; }; ")
    with open(place + "/data/source.json") as file:
        text = file.read()
    need(done.returncode == 0 and text == "marked", ("written a second time", done.returncode, text))


@test("late: a backup that breaks off during the second copy has no note, or has all files")
def _():
    # The note is made first here, so that cp takes it first. The product makes it last, and the file system decides about the order.
    part, place = made("n5-part"), made("n5-place")
    with open(part + "/rosarium-backup.json", "w") as file:
        file.write("{}")
    os.mkdir(part + "/data")
    with open(part + "/data/owned.json", "w") as file:
        file.write("x" * 100_000)
    # After `sync`, a program that writes more than 4 blocks is killed, as by a power loss.
    done = step_in(work, place, part, "sync() { ulimit -c 0; ulimit -f 4; }; cp() { command cp --reflink=never \"$@\"; }; ")
    size = os.path.getsize(place + "/data/owned.json")
    # Changed after the repair: the second copy is only the small note, so it can finish. The old step broke off here.
    need(done.returncode != 0 or size == 100_000, ("it says that all is copied, and owned.json has", size, "of 100000 bytes"))
    need(not os.path.exists(place + "/rosarium-backup.json") or size == 100_000, ("the note is there, and owned.json has", size, "of 100000 bytes"))


@test("late: an encrypted file in the text form with only empty lines inside is named")
def _():
    need(check_age("blank inside", f"{BEGIN}\n\n\n{END}\n".encode())[0] == 1, "called good")


# --- the second check: a first look with files that cannot be opened -----------------------------
#
# Written before the new src/round.blood was read. The first look must promise:
# 1. It never says that the cluster is like the files while a file could not be read. It names every such file.
# 2. Before the answer, nothing in the cluster changes.
# 3. An answer counts only for what was shown. When a file can be read later, or another one no longer, it is asked again.
# 4. What was not shown gets into the cluster only when the owner was told which file is missing in the first look.
# 5. Losing data and taking over foreign objects still wait on their own, also when the file is opened later.
# 6. While the first look is open, something waits or a fault says why. When every file can be read, the owner can end it.

OPEN = SPACE + config("open")
FREE = SITE.replace("site", "open")


class Sealed(World):
    """A pretend server with files for a key that can be put there and taken away."""

    def __init__(self, name):
        super().__init__(name)
        with open(os.path.join(ROOT, "tools/age-test.py")) as file:
            key = next(line for line in file if line.startswith("ANY = ")).split('"')[1]
        self.keys = os.path.join(self.at, "keys")
        os.mkdir(self.keys, 0o700)
        need(self.age("restore", self.keys, key) == "ok\n", "no key was made, so this test shows nothing")

    def age(self, *words):
        return subprocess.run([AGECHECK, *words], capture_output=True, text=True, timeout=60).stdout

    def seal(self, text):
        with open(os.path.join(self.at, "plain"), "w") as file:
            file.write(text)
        out = self.age("make", self.keys, os.path.join(self.at, "plain"))
        need(out.startswith(BEGIN), "nothing was encrypted, so this test shows nothing")
        return out

    def give_key(self):
        for name in ("recovery-key.pub", "secret-keys"):
            shutil.copy(os.path.join(self.keys, name), os.path.join(self.data, name + ".new"))
            os.replace(os.path.join(self.data, name + ".new"), os.path.join(self.data, name))

    def take_key(self):
        os.remove(os.path.join(self.data, "secret-keys"))

    def go(self, files):
        head = self.commit(files)
        follow(self)
        self.write("cluster.json", fake.access())
        self.start()
        self.look()
        return head

    def look(self):
        """Two whole rounds later: promises 1 and 6."""
        self.until(lambda v: v["rounds"] > 0 and (v["waiting"] or v["faults"] or v["apps"]))
        self.rounds(2)
        seen = self.view()
        closed = [f for f in seen["faults"] if f["code"] in ("KEY_MISSING", "SECRET_CANNOT_BE_OPENED")]
        if any("has not confirmed the first look" in a["why"] for a in seen["apps"]):
            need(seen["waiting"] or seen["faults"], ("stuck without a reason", seen["apps"]))
            for x in seen["waiting"]:
                said = json.dumps(x["does"])
                need(not closed or "like the files" not in said, said)
                need(all(f["about"] in said for f in closed), ("a file that cannot be opened is not named", said, closed))
        return seen

    def answer(self, turn, seen=None):
        self.wish(approvals=confirmed(self, turn, seen), turns=turn + 5)
        self.rounds(4)


def is_told(seen, path):
    return any(path in line for x in seen["waiting"] for line in x["does"])


@test("closed: with one app open and one closed, only what was shown or named gets into the cluster")
def _():
    w = Sealed("p1")
    try:
        w.go({"apps/open/a.yaml": OPEN, "apps/site/a.yaml.age": w.seal(config("site"))})
        seen = w.look()
        need(fake.get(WEB) is None, "something was made before the answer")
        w.answer(50)
        need(value() is None, "a closed file was applied")
        need(any(f["code"] == "KEY_MISSING" for f in w.view()["faults"]), "the missing key is no longer named after the answer")
        w.give_key()
        w.until(lambda v: value() or v["waiting"], 15)
        w.rounds(2)
        need(value() is None or is_told(seen, "apps/site/a.yaml.age"), "applied, and the owner was never told about the file")
        if w.view()["waiting"]:
            w.answer(60)
        need(value(FREE) == "one" and value() == "one" and not w.view()["waiting"], ("it does not end", value(FREE), value(), w.view()["faults"]))
    finally:
        w.stop()


@test("closed: the key comes between preview and answer, and the old answer does not count")
def _():
    w = Sealed("p2")
    try:
        w.go({"apps/open/a.yaml": OPEN, "apps/site/a.yaml.age": w.seal(config("site"))})
        old = w.look()
        w.stop()
        w.give_key()
        w.wish(approvals=confirmed(w, 50, old), turns=50)
        w.start()
        w.look()
        need(fake.get(WEB) is None and w.view()["waiting"], ("the old answer counted", sorted(fake.all())[-3:]))
        need("site" in json.dumps(w.view()["waiting"][0]["does"]), "the opened app is not shown")
        w.answer(60)
        need(value() == "one" and value(FREE) == "one", "a new answer does not count")
    finally:
        w.stop()


@test("closed: the key goes away between preview and answer, and the old answer does not count")
def _():
    w = Sealed("p3")
    try:
        w.give_key()
        w.go({"apps/open/a.yaml": OPEN, "apps/site/a.yaml.age": w.seal(config("site"))})
        old = w.look()
        w.stop()
        w.take_key()
        w.wish(approvals=confirmed(w, 50, old), turns=50)
        w.start()
        w.look()
        need(fake.get(WEB) is None and w.view()["waiting"], "the old answer counted")
    finally:
        w.stop()


@test("closed: of two closed files only one can be opened later, and that is asked again")
def _():
    w = Sealed("p4")
    try:
        w.go({"apps/open/a.yaml": OPEN, "apps/site/a.yaml.age": w.seal(config("site")), "apps/lost/a.yaml.age": armor(age_file()).decode()})
        old = w.look()
        need(len(old["faults"]) >= 2, old["faults"])
        w.give_key()
        w.until(lambda v: not any(f["code"] == "KEY_MISSING" for f in v["faults"]))
        seen = w.look()
        need(any(f["code"] == "SECRET_CANNOT_BE_OPENED" for f in seen["faults"]), ("the file for another key is not named", seen["faults"]))
        w.answer(50, old)
        need(fake.get(WEB) is None, "the old answer counted")
        w.answer(60)
        need(value() == "one" and value(FREE) == "one", ("what can be opened does not go on", w.view()["waiting"]))
        # A new file in place of the lost one is a later commit.
        w.commit({"apps/lost/a.yaml.age": w.seal(config("lost"))})
        w.until(lambda v: value(SITE.replace("site", "lost")))
        need(value(SITE.replace("site", "lost")) == "one", ("a repaired file does not go on", w.view()["waiting"], w.view()["faults"]))
    finally:
        w.stop()


@test("closed: a new commit while a file is closed is asked again, also when it changes only the closed file")
def _():
    w = Sealed("p5")
    try:
        w.go({"apps/site/a.yaml.age": w.seal(SPACE + config("site"))})
        for turn, files in ((50, {"apps/site/a.yaml.age": w.seal(SPACE + config("site", "two"))}), (60, {"apps/open/a.yaml": config("open")})):
            # Corrected: at first both apps had the same namespace, so the commit was not valid once the key was there.
            old = w.look()
            head = w.commit(files)
            w.until(lambda v: v["progress"]["running"] == head)
            w.answer(turn, old)
            w.look()
            # Corrected after reading: with no difference to show, nothing waits here, and a fault says why.
            need(fake.get(WEB) is None and (w.view()["waiting"] or w.view()["faults"]), ("the answer for the older commit counted", turn))
            w.give_key()
            w.rounds(3)
            need(fake.get(WEB) is None and w.view()["waiting"], ("the older answer counted once the key was there", turn, fake.get(WEB), w.view()["waiting"], w.view()["faults"]))
            w.take_key()
            w.rounds(3)
    finally:
        w.stop()


@test("closed: everything closed, then everything open and equal, and the owner can end it")
def _():
    w = Sealed("p6")
    try:
        w.give_key()
        w.go({"apps/site/a.yaml.age": w.seal(SPACE + config("site"))})
        w.answer(10)
        need(value() == "one", "the first look cannot be confirmed")
        w.take_key()
        follow(w)
        w.until(lambda v: any(f["code"] == "KEY_MISSING" for f in v["faults"]))
        old = w.look()
        w.give_key()
        w.until(lambda v: not v["faults"])
        seen = w.look()
        need(seen["waiting"], ("nothing to confirm", seen["apps"]))
        w.answer(50, old)
        need(w.view()["waiting"], "the answer about the closed file ended the look at the open one")
        w.answer(60)
        need(not w.view()["waiting"] and not waiting_apps(w), ("it does not end", w.view()["waiting"], w.view()["apps"]))
        need(json.loads(w.command("status", "--json").stdout)["healthy"], w.command("status", "--json").stdout)
        w.works(w.commit({"apps/site/a.yaml.age": w.seal(SPACE + config("site", "two"))}))
        need(value() == "two", "after the first look, a merge is not enough")
    finally:
        w.stop()


@test("closed: a file opened after the first look does not take over a foreign object without a question")
def _():
    w = Sealed("p7")
    try:
        fake.put(WEB, {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "web"}})
        fake.put(SITE, {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "site", "namespace": "web"}, "data": {"a": "of somebody else"}})
        w.go({"apps/site/a.yaml.age": w.seal(config("site"))})
        w.answer(50)
        w.give_key()
        w.until(lambda v: not v["faults"] and v["waiting"], 15)
        w.look()
        need(value() == "of somebody else" and w.view()["waiting"], ("taken over without a question", value(), w.view()["waiting"]))
    finally:
        w.stop()


@test("closed: a file opened after the first look does not delete stored data without a question")
def _():
    w = Sealed("p8")
    claim = "/api/v1/namespaces/web/persistentvolumeclaims/files"
    try:
        w.give_key()
        w.go({"apps/open/a.yaml": OPEN, "apps/site/a.yaml.age": w.seal(config("site") + CLAIM)})
        w.answer(10)
        need(fake.get(claim), "the claim was not made, so this test shows nothing")
        w.take_key()
        w.commit({"apps/site/a.yaml.age": w.seal(config("site"))})
        follow(w)
        w.until(lambda v: any(f["code"] == "KEY_MISSING" for f in v["faults"]))
        w.look()
        w.answer(50)
        need(fake.get(claim), "deleted while the file was closed")
        w.give_key()
        w.until(lambda v: not v["faults"] and v["waiting"], 15)
        w.look()
        need(fake.get(claim) and "files" in json.dumps(w.view()["waiting"]), ("deleted without a question", w.view()["waiting"]))
    finally:
        w.stop()


# --- added to the second check after reading the code --------------------------------------------

@test("late: the first look also tells about a plain file that stays out because its app has a closed one")
def _():
    w = Sealed("q1")
    try:
        w.go({"apps/open/a.yaml": OPEN, "apps/site/plain.yaml": config("plain"), "apps/site/a.yaml.age": w.seal(config("site"))})
        said = json.dumps(w.look()["waiting"][0]["does"])
        w.answer(50)
        need(value(SITE.replace("site", "plain")) is None, "a part of the app was applied")
        w.give_key()
        w.until(lambda v: value(), 15)
        w.rounds(2)
        need(value(SITE.replace("site", "plain")) is None or "plain" in said or "app site" in said, ("applied, and the first look said only", said))
    finally:
        w.stop()


@test("late: a backup that breaks off while its note is copied fails, and the note is empty")
def _():
    part, place = full_part("q2-part"), made("q2-place")
    done = step_in(work, place, part, "sync() { ulimit -c 0; ulimit -f 0; }; cp() { command cp --reflink=never \"$@\"; }; ")
    note = place + "/rosarium-backup.json"
    need(done.returncode != 0 and files_in(place + "/data") == files_in(part + "/data"), (done.returncode, files_in(place)))
    # `restore` refuses a note that is no JSON.
    need(not os.path.exists(note) or os.path.getsize(note) == 0, os.path.getsize(note))


exec(compile(RUN.split("\n", 1)[1], "review-step-7-9.py, the end", "exec"))
