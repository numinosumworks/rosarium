#!/usr/bin/env python3
"""Review of steps 7 to 9: tries to break the terminal interface, `doctor --check-files`, the commands and the installer.

Use: python3 tools/review-step-7-9.py MAIN FOLLOW AGECHECK [WORD]

MAIN is `blood build rosarium.main`, FOLLOW is `rosarium.follow.main`, AGECHECK is `rosarium.agecheck.main`.
Written from the documents before `src/` and `install.sh` were read. Tests that were added after reading
start with "late". The pretend cluster listens on 127.0.0.1:18792. WORD selects tests by name.
Nothing here needs an administrator.
"""
import fcntl
import json
import os
import pty
import re
import select
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import unicodedata

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_cluster  # noqa: E402

MAIN, FOLLOW, AGECHECK = (os.path.abspath(p) for p in sys.argv[1:4])
WORD = sys.argv[4] if len(sys.argv) > 4 else ""
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
work = os.path.realpath(tempfile.mkdtemp(prefix="r79-", dir="/tmp" if len(tempfile.gettempdir()) > 60 else None))
fake = fake_cluster.Cluster(work, 18792).start()
BASE = dict(fake.objects)
ENV = {"PATH": os.environ["PATH"], "HOME": work, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.test",
       "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.test"}
tests, results = [], []


def test(name):
    def add(f):
        tests.append((name, f))
        return f
    return add


def need(good, more=""):
    if not good:
        raise AssertionError(str(more)[-1100:])


# --- a pretend server ----------------------------------------------------------------------------

A = "a" * 40


class Server:
    """Answers as Rosarium does. A test replaces answers in `special`, by tool: a value, bytes or a function."""

    def __init__(self, name):
        self.path, self.asked, self.special = os.path.join(work, name), [], {}
        self.open()

    def open(self):
        if os.path.exists(self.path):
            os.remove(self.path)
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.bind(self.path)
        self.socket.listen(50)
        threading.Thread(target=self.work, args=(self.socket,), daemon=True).start()

    def close(self):
        self.socket.close()
        if os.path.exists(self.path):
            os.remove(self.path)

    def work(self, listening):
        while True:
            try:
                one, _ = listening.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(one,), daemon=True).start()

    def serve(self, one):
        try:
            with one, one.makefile("rwb") as stream:
                for line in stream:
                    q = json.loads(line)
                    self.asked.append((q["tool"], q.get("args", ""), q.get("confirm", "")))
                    answer = self.special.get(q["tool"], self.answer)
                    answer = answer(q) if callable(answer) else answer
                    if answer is None:
                        return
                    stream.write(answer if isinstance(answer, bytes) else json.dumps(answer).encode() + b"\n")
                    stream.flush()
        except (OSError, ValueError):
            pass

    def sent(self, tool=None):
        """What would change something: `pause`, and all with a confirmation."""
        return [a for a in self.asked if (a[2] or a[0] == "pause") and tool in (None, a[0])]

    def answer(self, q, text=""):
        good = {"v": 1, "ok": True}
        if q["tool"] == "status":
            return {**good, "version": "0.1.0" + text, "running_seconds": 1, "healthy": False, "repository": "r" + text, "branch": "main" + text, "newest_commit": A, "running_commit": A, "held": False, "branch_read": "now" + text,
                    "cluster_compared": "now" + text, "cluster": "connected" + text, "apps_healthy": 1, "apps": 2, "changes_left": 9, "change_limit": 10,
                    "faults": [{"code": "FILE_INVALID" + text, "cause": "a cause" + text, "about": "photos" + text, "next": [{"needs": "read", "action": "look" + text}]}] if text else [], "secret_keys": [],
                    "waiting": [{"number": 7, "why": "photos would lose data" + text, "commit": A, "does": ["deletes web/photos" + text], "more": 0, "loses": ["all photos" + text], "next": []}]}
        if q["tool"] == "apps":
            return {**good, "apps": [{"app": n + text, "state": "healthy" + text, "commit": A, "why": "why" + text, "objects": 1} for n in ("photos", "music")]}
        if q["tool"] == "diff":
            return {**good, "newest_commit": A, "running_commit": A, "changes": [{"app": "photos" + text, "object": "ConfigMap web/a" + text, "does": "change" + text, "file": "f" + text, "line": 1, "differences": [{"at": "data.a" + text, "before": "b" + text, "after": "c" + text}], "changed_by": "x" + text, "note": "n" + text, "waits": False}] if text else [], "more": 0}
        if q["tool"] == "explain":
            return {**good, "about": "photos" + text, "kind": "app", "cause": "the cause" + text, "message": "m" + text, "details": ["detail" + text], "changes": [], "put_back": [], "faults": [], "next": []}
        if q.get("confirm") or q["tool"] == "pause":
            return {**good, "changed": True}
        return {**good, "changed": False, "confirm": "0123456789abcdef", "effects": {"action": q["tool"], "target": "all" + text, "lines": ["the line of the preview" + text]}}


class Screen:
    def __init__(self, path, size=(24, 80), env=None):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            time.sleep(0.1)
            os.execve(MAIN, [MAIN, "ui", "--socket", path], {"TERM": "xterm-256color", "PATH": "/usr/bin:/bin", "HOME": work, **(env or {})})
        self.raw, self.status = b"", None
        self.resize(*size)

    def resize(self, rows, columns):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        try:
            os.kill(self.pid, signal.SIGWINCH)
        except ProcessLookupError:
            pass

    def read(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    self.raw += os.read(self.fd, 65536)
                except OSError:
                    return

    def plain(self, start=0):
        return re.sub(r"\x1b(\[[0-9;?<>=:$ ]*[a-zA-Z@`~]|\][^\x07\x1b]*(\x07|\x1b\\)|[P_^][^\x1b]*\x1b\\|[()][A-Z0-9]|.)", "", self.raw[start:].decode("utf-8", "replace"))

    def until(self, text, seconds=10, start=0):
        end = time.time() + seconds
        while time.time() < end:
            self.read(0.1)
            if text.replace(" ", "") in self.plain(start).replace(" ", ""):
                return True
        return False

    def press(self, keys):
        os.write(self.fd, keys.encode())

    def end(self, seconds=6):
        limit = time.time() + seconds
        while time.time() < limit:
            self.read(0.05)
            pid, status = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                self.read(0.2)
                os.close(self.fd)
                self.status = os.waitstatus_to_exitcode(status)
                return self.status
        os.kill(self.pid, signal.SIGKILL)
        os.waitpid(self.pid, 0)
        os.close(self.fd)
        self.status = "it did not end"
        return self.status

    def quit(self):
        self.press("q")
        return self.end()

    def is_restored(self):
        return self.raw.rfind(b"\x1b[?1049l") > self.raw.rfind(b"\x1b[?1049h") and self.raw.rfind(b"\x1b[?25h") > self.raw.rfind(b"\x1b[?25l")

    def controls(self):
        """The kinds of control sequences, without their numbers."""
        text = self.raw.decode("utf-8", "replace")
        found = {re.sub(r"[0-9;:]+", "#", m.group(0)) for m in re.finditer(r"\x1b(\[[0-9;?<>=:$ ]*[a-zA-Z@`~]|\][^\x07\x1b]*(\x07|\x1b\\)?|[P_^X][^\x1b]*(\x1b\\)?|[()][A-Z0-9]|.)", text)}
        return found | {c for c in text if c not in "\x1b\r\n" and unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Co")}


def look_everywhere(screen):
    for key in ("1", "\r", "\x1b", "2", "\r", "\x1b", "3", "\r", "\x1b", "4", "\r", "\x1b", "1", "h", "\x1b", "c", "\x1b"):
        screen.press(key)
        screen.read(0.35)


# --- the terminal interface ----------------------------------------------------------------------

EVIL = ["\x1b]0;owned\x07", "\x1b]52;c;b3duZWQ=\x07", "\x1b]8;;http://owned.test\x1b\\link\x1b]8;;\x1b\\", "\x1b[2J\x1b[H", "\x1b[31;5mred", "\x1bPq#0\x1b\\", "\x9b5n", "\x9d0;owned\x9c", "\u202eevil\u2066", "\u200b\u200d\ufeff",
        "\x07\x08\x08\x7f\x00", "\r\nsudo rosarium confirm 99", "\u2028next", "\U000e0041\ue000", "\x1b[?1049l\x1b[?25h", "\x1b[6n\x1b[c"]


@test("screen: no text of the server can control the terminal, on any page")
def _():
    clean = Server("s1a")
    one = Screen(clean.path)
    need(one.until("photos"), one.plain())
    look_everywhere(one)
    one.quit()
    usual = one.controls()
    for i, text in enumerate(EVIL + ["".join(EVIL)]):
        evil = Server(f"s1-{i}")
        for tool in ("status", "apps", "diff", "explain", "hold", "continue"):
            evil.special[tool] = lambda q, t=text + "Z9": evil.answer(q, t)
        one = Screen(evil.path)
        need(one.until("photos"), one.plain())
        look_everywhere(one)
        need(one.quit() == 0 and one.is_restored(), (text, one.status))
        need("anotherversion" not in one.plain().replace(" ", "") and any(x in one.plain().replace(" ", "") for x in ("acause", "owned")), ("the hostile text was not shown", one.plain()[-600:]))
        need((text + "Z9").encode() not in one.raw, ("it arrived unchanged", text))
        # The screen itself moves the cursor, also with a backspace, colours, clears and scrolls. The line above finds these when they come from the text.
        more = {c for c in one.controls() - usual if not re.fullmatch(r"\x1b\[#?[A-HJKSTdfmr]|\x08", c)}
        need(not more, (text, more))
        evil.close()


@test("screen: a line break in a text cannot make a line that looks like a command of its own")
def _():
    evil = Server("s2")
    evil.special["status"] = lambda q: evil.answer(q, "\n\nsudo rosarium confirm 99\n")
    one = Screen(evil.path, size=(40, 160))
    one.until("photos")
    one.press("3")
    one.read(1)
    one.quit()
    text = one.raw.decode("utf-8", "replace")
    need("confirm99" in one.plain().replace(" ", ""), ("the hostile text was not shown", one.plain()[-600:]))
    starts = re.findall(r"(?:\x1b\[[0-9;]*H|\n)(?:\x1b\[[0-9;]*m)*[ |>]*sudo rosarium confirm 99", text)
    need(not starts, starts)


@test("screen: very long and two-column texts neither end nor block it")
def _():
    for i, text in enumerate(("x" * 60000, "\u6f22" * 3000, "e\u0301" * 3000, "\U0001f468\u200d\U0001f469\u200d\U0001f467" * 500)):
        evil = Server(f"s3-{i}")
        for tool in ("status", "apps", "diff", "hold"):
            evil.special[tool] = lambda q, t=text: evil.answer(q, t)
        one = Screen(evil.path, size=(12, 60))
        need(one.until("photos"), one.plain()[-300:])
        look_everywhere(one)
        need(one.quit() == 0 and one.is_restored(), (i, one.status, one.raw[-200:]))
        evil.close()


@test("screen: y does not confirm a long preview whose end was never shown")
def _():
    server = Server("s4")
    long = [f"deletes thing {i}" for i in range(200)] + ["THE LAST AND WORST LINE"]
    server.special["hold"] = lambda q: {"v": 1, "ok": True, "changed": True} if q.get("confirm") else {"v": 1, "ok": True, "changed": False, "confirm": "0123456789abcdef", "effects": {"action": "hold", "target": "all", "lines": long}}
    one = Screen(server.path)
    one.until("photos")
    one.press("h")
    one.until("deletes thing 0")
    one.read(1.5)
    one.press("y")
    one.read(1)
    sent, seen = server.sent(), "WORST" in one.plain()
    one.quit()
    need(not sent or seen, sent)


@test("screen: y does not confirm after the window became too small to show the preview")
def _():
    server = Server("s5")
    one = Screen(server.path)
    one.until("photos")
    one.press("h")
    need(one.until("the line of the preview"), one.plain())
    one.resize(5, 20)
    one.read(1.5)
    one.press("y")
    one.read(1)
    need(not server.sent(), server.sent())
    one.resize(24, 80)
    one.read(0.5)
    need(one.quit() == 0, one.status)


@test("screen: a preview that is outdated is not confirmed again by itself")
def _():
    server = Server("s6")
    count = [0]

    def hold(q):
        if q.get("confirm"):
            return {"v": 1, "ok": False, "code": "PREVIEW_OUTDATED", "cause": "it changed", "next": []}
        count[0] += 1
        return {"v": 1, "ok": True, "changed": False, "confirm": f"{count[0]:016x}", "effects": {"action": "hold", "target": "all", "lines": [f"preview {count[0]}"]}}
    server.special["hold"] = hold
    one = Screen(server.path)
    one.until("photos")
    one.press("h")
    need(one.until("preview 1"), one.plain())
    one.read(1.3)
    one.press("yyyyyy")
    one.read(2.5)
    need([a[2] for a in server.sent()] == ["0000000000000001"], server.sent())
    need("PREVIEW_OUTDATED" in one.plain() or "changed" in one.plain(), one.plain())
    one.quit()


@test("screen: a key pressed many times against a slow server sends one change")
def _():
    server = Server("s7")

    def slow(q):
        time.sleep(1.5)
        return server.answer(q)
    server.special["hold"] = slow
    one = Screen(server.path)
    one.until("photos")
    one.press("h" * 5)
    one.until("the line of the preview")
    one.read(1.3)
    for _ in range(8):
        one.press("y")
        one.read(0.2)
    one.read(2)
    need(len(server.sent()) == 1, server.asked)
    need(one.quit() == 0, one.status)


@test("screen: pasted text confirms nothing")
def _():
    server = Server("s8")
    one = Screen(server.path)
    one.until("photos")
    for text in ("hyyyy", "py", "cy\ny\r", "\x1b[200~hyyyy\x1b[201~", "\x1b[200~p\x1b[201~y"):
        one.press(text)
        one.read(0.6)
        one.press("\x1b")
        one.read(0.4)
    sent = server.sent()
    one.quit()
    need(not sent, sent)


@test("screen: no key but y changes anything, and no key asks for a right that the tools do not have")
def _():
    server = Server("s9")
    one = Screen(server.path)
    one.until("photos")
    for key in [chr(c) for c in range(33, 127) if chr(c) not in "qQyY"] + ["\r", "\t", " ", "\x1b[A", "\x1b[B", "\x1b[5~", "\x1bOP", "\x01", "\x04"]:
        one.press(key)
        one.read(0.08)
    # Whatever is open now was open for more than a second.
    one.read(1.2)
    for key in "nN\r \t":
        one.press(key)
        one.read(0.2)
    need(not server.sent(), server.sent())
    need({a[0] for a in server.asked} <= {"status", "apps", "diff", "explain", "hold", "continue", "pause", "sync", "doctor"}, server.asked)
    one.press("\x1b")
    one.read(0.3)
    need(one.quit() == 0, one.status)


NONSENSE = [b"\n", b"nonsense\n", b"[]\n", b"null\n", b"{}\n", b'{"v":1,"ok":true}\n', b'{"v":1,"ok":"yes"}\n', b'{"v":99,"ok":true,"apps":7,"waiting":"x"}\n', b"\xff\xfe\x00\n", b"[" * 200000 + b"\n", b'{"v":1,"ok":false}\n',
            b'{"v":1,"ok":true,"waiting":[{"number":-1}],"apps":[{"app":null}],"changes":[[]],"confirm":5,"effects":[]}\n', b'{"v":1,"ok":tr', b'{"a":"' + b"x" * 30000000 + b'"}\n']


@test("screen: a server that answers nonsense does not end it, and q still works")
def _():
    for i, answer in enumerate(NONSENSE):
        server = Server(f"s10-{i}")
        for tool in ("status", "apps", "diff", "hold", "continue", "pause", "explain"):
            server.special[tool] = answer
        one = Screen(server.path)
        one.read(0.7)
        for key in ("3", "4", "2", "1", "h", "y", "\x1b"):
            one.press(key)
            one.read(0.15)
        need(one.quit() == 0 and one.is_restored(), (answer[:50], one.status, one.plain()[-300:]))
        server.close()


@test("screen: it says that the server is gone, and shows it again later")
def _():
    server = Server("s11")
    one = Screen(server.path)
    need(one.until("photos"), one.plain())
    server.close()
    mark = len(one.raw)
    gone = one.until("SERVER_NOT_RUNNING", 15, mark)
    server.open()
    count = len(server.asked)
    one.read(8)
    need(gone and len(server.asked) > count, (gone, len(server.asked) - count, one.plain(mark)))
    need(one.quit() == 0, one.status)


@test("screen: a hundred window sizes, also impossible ones, do not end it")
def _():
    server = Server("s12")
    one = Screen(server.path)
    one.until("photos")
    for i in range(100):
        one.resize(*[(0, 0), (1, 1), (12, 60), (11, 59), (500, 900), (24, 1), (2, 300)][i % 7])
        if i % 9 == 0:
            one.press("h1234"[i % 5])
        one.read(0.03)
    one.resize(24, 80)
    one.read(0.5)
    need(not server.sent(), server.sent())
    need(one.quit() == 0 and one.is_restored(), one.status)


# --- doctor --check-files ------------------------------------------------------------------------

def config(name, value="one"):
    return f"apiVersion: v1\nkind: ConfigMap\nmetadata: {{name: {name}, namespace: web}}\ndata: {{a: '{value}'}}\n---\n"


def folder_with(name, files):
    top = os.path.join(work, name)
    os.makedirs(os.path.join(top, "apps"), exist_ok=True)
    for path, text in files.items():
        full = os.path.join(top, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as file:
            file.write(text)
    return top


def run(*words, seconds=60, cwd=None, text=None):
    done = subprocess.run([MAIN, *words], capture_output=True, timeout=seconds, cwd=cwd or work, env=ENV, input=(text or "").encode())
    done.stdout, done.stderr = done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
    return done


def files_check(top, seconds=60):
    done = run("doctor", "--check-files", top, "--json", seconds=seconds)
    try:
        return done.returncode, json.loads(done.stdout), done
    except ValueError:
        raise AssertionError(("no JSON", done.returncode, done.stdout[-400:], done.stderr[-400:]))


SPACE = "apiVersion: v1\nkind: Namespace\nmetadata: {name: web}\n---\n"


@test("files: a good folder is good, and exits with 0")
def _():
    status, answer, done = files_check(folder_with("d0", {"apps/site/all.yaml": SPACE + config("a"), "README.md": "x"}))
    need(status == 0 and answer.get("ok"), done.stdout)


@test("files: links are not followed, also not in a circle, and nothing outside is shown")
def _():
    outside = os.path.join(work, "outside.yaml")
    with open(outside, "w") as file:
        file.write("hidden-outside-value: [\n")
    top = folder_with("d1", {"apps/site/all.yaml": SPACE + config("a")})
    os.symlink(outside, os.path.join(top, "apps/site/out.yaml"))
    os.symlink("..", os.path.join(top, "apps/site/circle"))
    os.symlink("/dev/zero", os.path.join(top, "apps/site/zero.yaml"))
    os.symlink("nowhere", os.path.join(top, "apps/site/nothing.yaml"))
    status, answer, done = files_check(top)
    need("hidden-outside-value" not in done.stdout + done.stderr, done.stdout)
    need(status == 1, ("links that the server refuses must be named", status, done.stdout))


@test("files: a pipe in the folder does not block it")
def _():
    top = folder_with("d2", {"apps/site/all.yaml": SPACE + config("a")})
    os.mkfifo(os.path.join(top, "apps/site/pipe.yaml"))
    try:
        files_check(top, 15)
    except subprocess.TimeoutExpired:
        raise AssertionError("it still waits for the pipe after 15 seconds")


@test("files: what cannot be read is named and is not good")
def _():
    top = folder_with("d3", {"apps/site/all.yaml": SPACE + config("a"), "apps/site/closed.yaml": config("b"), "apps/shut/all.yaml": config("c")})
    os.chmod(os.path.join(top, "apps/site/closed.yaml"), 0)
    os.chmod(os.path.join(top, "apps/shut"), 0)
    try:
        status, answer, done = files_check(top)
    finally:
        os.chmod(os.path.join(top, "apps/shut"), 0o755)
    need(status != 0 and "closed.yaml" in done.stdout and "shut" in done.stdout, (status, done.stdout))


@test("files: a huge file, many files and deep folders end in time")
def _():
    top = folder_with("d4", {"apps/site/all.yaml": SPACE + config("a")})
    with open(os.path.join(top, "apps/site/huge.yaml"), "wb") as file:
        file.truncate(3 * 1024 ** 3)
    status, answer, done = files_check(top, 60)
    need(status == 1 and "huge.yaml" in done.stdout, (status, done.stdout))
    top = folder_with("d4b", {f"apps/site/f{i}.yaml": config(f"c{i}") for i in range(3000)})
    deep = os.path.join(top, "apps/site", *["d"] * 150)
    os.makedirs(deep)
    with open(os.path.join(deep, "all.yaml"), "w") as file:
        file.write(SPACE)
    files_check(top, 60)


@test("files: names with control characters cannot control the terminal")
def _():
    top = folder_with("d5", {"apps/site/all.yaml": SPACE + config("a"), "apps/site/\x1b]0;owned\x07\x1b[31m\n\u202e.yaml": "a: [", "apps/--json/a.yaml": "a: [", "apps/BAD \x1b[2J/a.yaml": config("z")})
    done = run("doctor", "--check-files", top)
    bad = {c for c in done.stdout + done.stderr if c != "\n" and unicodedata.category(c) in ("Cc", "Cf")}
    need(done.returncode == 1 and not bad, (done.returncode, bad, done.stdout))


@test("files: tools of others and doubled objects are named, and no value is shown")
def _():
    secret = "apiVersion: v1\nkind: Secret\nmetadata: {name: login, namespace: web}\nstringData: {password: plain-secret-value}\n"
    cases = {
        "helm": {"apps/x/Chart.yaml": "apiVersion: v2\nname: x\nversion: 1.0.0\n", "apps/x/templates/a.yaml": "a: {{ .Values.a }}\n"},
        "kustomize": {"apps/x/kustomization.yaml": "resources: [a.yaml]\n"},
        "flux": {"apps/x/a.yaml": "apiVersion: helm.toolkit.fluxcd.io/v2\nkind: HelmRelease\nmetadata: {name: x, namespace: web}\n"},
        "argo": {"apps/x/a.yaml": "apiVersion: argoproj.io/v1alpha1\nkind: Application\nmetadata: {name: x, namespace: web}\n"},
        "doubled": {"apps/x/a.yaml": config("a"), "apps/y/a.yaml": config("a")},
        "broken secret": {"apps/x/a.yaml": secret + "a: ["},
        "key twice": {"apps/x/a.yaml": "apiVersion: v1\nkind: ConfigMap\nkind: Secret\nmetadata: {name: a, namespace: web}\n"},
        "name": {"apps/Bad_Name/a.yaml": config("a")},
    }
    good = []
    for name, files in cases.items():
        status, answer, done = files_check(folder_with("d6-" + name, files))
        need("plain-secret-value" not in done.stdout + done.stderr, (name, done.stdout))
        if status != 1:
            good.append((name, status, done.stdout[:200]))
    need(not good, good)


@test("files: a folder that is not there or is a file is not called good")
def _():
    for path in (os.path.join(work, "no-such-folder"), MAIN, ""):
        done = run("doctor", "--check-files", path, "--json")
        need(done.returncode in (1, 2), (path, done.returncode, done.stdout))
        json.loads(done.stdout)


@test("files: a bomb of YAML references ends in time")
def _():
    bomb = "a0: &a0 [x, x, x, x, x, x, x, x, x, x]\n" + "".join(f"a{i}: &a{i} [" + ", ".join([f"*a{i - 1}"] * 10) + "]\n" for i in range(1, 12))
    status, answer, done = files_check(folder_with("d8", {"apps/x/a.yaml": bomb}), 30)
    need(status == 1, done.stdout)


# --- commands ------------------------------------------------------------------------------------

NOWHERE = ("--socket", os.path.join(work, "nobody.sock"))
OWNER = [("connect",), ("connect", "--config", "f"), ("recovery-key",), ("recovery-key", "--restore"), ("recovery-key", "--replace"), ("follow", "r", "main"), ("confirm", "1"), ("resume",), ("limit", "5"), ("install",),
         ("upgrade", "--file", "f"), ("rollback",), ("backup", "f"), ("restore", "f"), ("uninstall",), ("uninstall", "--with-data")]
AGENT = [("status",), ("apps",), ("diff",), ("diff", "a"), ("explain", "a"), ("doctor",), ("doctor", "--repair"), ("report",), ("report", "--with-names"), ("sync",), ("hold",), ("hold", A), ("continue",),
         ("secret", "--app", "a", "--name", "a", "--namespace", "a", "k"), ("pause",)]


def refused(done, *codes):
    """A refusal has exit status 2 and is JSON with a code from docs/errors.md. `mcp` keeps standard output for its protocol."""
    try:
        answer = json.loads(done.stdout or done.stderr)
    except ValueError:
        return False
    with open(os.path.join(ROOT, "docs/errors.md")) as file:
        known = set(re.findall(r"^\| `([A-Z_]+)`", file.read(), re.M))
    return done.returncode == 2 and answer.get("ok") is False and answer["code"] in (codes or known) and answer["code"] in known and bool(answer.get("cause")) and "next" in answer


@test("commands: every documented command exists, and is refused as documented without a server or without rights")
def _():
    wrong = []
    for words in OWNER:
        # Whether somebody is the owner is decided by the running server, so without one these say that it is away.
        by_server = words[0] in ("connect", "follow", "confirm", "resume", "limit", "recovery-key")
        done = run(*words, *(NOWHERE if by_server else ()))
        if by_server:
            # `--restore` asks for the key first, and here is no terminal.
            if not refused(done, "WRONG_USE" if "--restore" in words else "SERVER_NOT_RUNNING"):
                wrong.append((words, done.returncode, done.stdout[:300]))
        elif not refused(done, "APPROVAL_NEEDED") or not json.loads(done.stdout)["next"][0]["action"].startswith("sudo rosarium " + words[0]):
            wrong.append((words, done.returncode, done.stdout[:300]))
    for words in AGENT:
        done = run(*words, *NOWHERE)
        if not refused(done, "SERVER_NOT_RUNNING"):
            wrong.append((words, done.returncode, done.stdout[:300]))
    need(not wrong, wrong)


@test("commands: wrong words are refused with 2 and a known code")
def _():
    wrong = []
    for words in ((), ("nonsense",), ("status", "--nonsense"), ("status", "x"), ("hold", "a", "b"), ("explain",), ("limit", "-1"), ("limit", "99999999999999999999999"), ("confirm", "x"), ("confirm",), ("secret",), ("secret", "--app"),
                  ("doctor", "--check-files"), ("doctor", "--repair", "--check-files", "x"), ("upgrade",), ("upgrade", "--file"), ("backup",), ("--", "status"), ("follow", "--upload-pack=x", "main"), ("ui", "x"), ("mcp", "x")):
        done = run(*words)
        if words == () and done.returncode in (0, 2):
            continue
        if not refused(done):
            wrong.append((words, done.returncode, done.stdout[:200], done.stderr[:200]))
    need(not wrong, wrong)


@test("commands: the command for the owner is safe to paste, whatever the agent gave")
def _():
    wrong = []
    for bad in ("x; touch owned", "$(touch owned)", "`touch owned`", "a b", "x\nsudo touch owned", "'; touch owned; '", "x && touch owned", "\x1b[2Jx"):
        for words in (("upgrade", "--file", bad), ("backup", bad), ("restore", bad), ("follow", bad, "main"), ("follow", "r", bad), ("connect", "--config", bad), ("confirm", bad)):
            done = run(*words)
            try:
                actions = [n["action"] for n in json.loads(done.stdout).get("next", [])]
            except ValueError:
                wrong.append((words, "no JSON", done.stdout[:200]))
                continue
            for action in actions:
                if not action.startswith("sudo"):
                    continue
                try:
                    lexer = shlex.shlex(action, posix=True, punctuation_chars=True)
                    lexer.whitespace_split = True
                    parts = list(lexer)
                except ValueError:
                    parts = [";"]
                unquoted = re.sub(r"'[^']*'|\\'", "", action)
                if any(re.fullmatch(r"[;&|()<>]+", p) for p in parts) or re.search(r"[`$\n\x1b;&|]", unquoted):
                    wrong.append((words, action))
    need(not wrong, wrong)


@test("commands: install.sh and install refuse without an administrator and leave nothing")
def _():
    empty = os.path.join(work, "i1")
    os.makedirs(empty, exist_ok=True)
    junk = os.path.join(work, "junk.release")
    with open(junk, "wb") as file:
        file.write(os.urandom(5000))
    before = set(os.listdir(work))
    for words in ([], ["--file", junk], ["--file", "/nowhere"], ["--nonsense"], ["--file"]):
        done = subprocess.run(["sh", os.path.join(ROOT, "install.sh"), *words], cwd=empty, env={**ENV, "TMPDIR": empty}, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        need(done.returncode != 0 and (done.stdout + done.stderr).strip(), (words, done))
        need(not os.listdir(empty), (words, os.listdir(empty)))
    need(set(os.listdir(work)) == before, set(os.listdir(work)) - before)
    need(not any(os.path.exists(p) for p in ("/usr/local/bin/rosarium", "/etc/systemd/system/rosarium.service", "/var/lib/rosarium")))


# --- the whole program ---------------------------------------------------------------------------

class World:
    def __init__(self, name):
        self.at = os.path.join(work, name)
        self.repo, self.data, self.sock = (os.path.join(self.at, n) for n in ("repo", "data", "s"))
        os.makedirs(self.data, 0o700)
        os.makedirs(self.repo)
        self.program = None
        self.git("init", "-q", "-b", "main")
        with fake.lock:
            fake.objects.clear()
            fake.objects.update(BASE)

    def git(self, *words):
        return subprocess.run(["git", *words], cwd=self.repo, env=ENV, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, changes, message="a change"):
        for path, text in changes.items():
            full = os.path.join(self.repo, path)
            if text is None:
                shutil.rmtree(full) if os.path.isdir(full) else os.remove(full)
            else:
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w") as file:
                    file.write(text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write(self, name, value):
        new = os.path.join(self.data, name + ".new")
        with open(new, "w") as file:
            json.dump(value, file)
        os.chmod(new, 0o600)
        os.replace(new, os.path.join(self.data, name))

    def wish(self, **new):
        self.write("wishes.json", {"v": 1, "held": "", "approvals": [], "accepted": "", "tries": 0, **new})

    def start(self):
        for name in ("view.json", "../s"):
            if os.path.lexists(os.path.join(self.data, name)):
                os.remove(os.path.join(self.data, name))
        with open(os.path.join(self.at, "log"), "ab") as log:
            self.program = subprocess.Popen([FOLLOW, "--data", self.data, "--socket", self.sock, "--interval", "1", "--patience", "4", "--settle", "1", "--folders", "yes"], stdout=log, stderr=log, env=ENV, cwd=self.at)

    def stop(self):
        if self.program and self.program.poll() is None:
            self.program.terminate()
            try:
                self.program.wait(20)
            except subprocess.TimeoutExpired:
                self.program.kill()
                self.program.wait()

    def view(self):
        try:
            with open(os.path.join(self.data, "view.json")) as file:
                return json.load(file)
        except (FileNotFoundError, ValueError):
            return {"apps": [], "faults": [], "waiting": [], "changes": [], "rounds": 0, "progress": {"running": "", "worked": []}}

    def until(self, what, seconds=25):
        end = time.time() + seconds
        while time.time() < end:
            seen = self.view()
            if what(seen):
                return seen
            time.sleep(0.05)
        return self.view()

    def rounds(self, n=3):
        first = self.view()["rounds"]
        return self.until(lambda v: v["rounds"] > first + n, 40)

    def approve(self, seen=None):
        self.wish(approvals=[{"commit": w["commit"], "hash": w["hash"], "prints": w["prints"]} for w in (seen or self.view())["waiting"]])

    def works(self, head):
        done = lambda v: v["progress"]["running"] == head and any(w["commit"] == head for w in v["progress"]["worked"])
        seen = self.until(done)
        need(done(seen), ("commit does not work", seen["faults"], seen["waiting"], seen["apps"]))
        return seen

    def begin(self, apps):
        head = self.commit({f"apps/{app}/all.yaml": text for app, text in apps.items()})
        self.write("source.json", {"repository": self.repo, "branch": "main"})
        self.write("cluster.json", fake.access())
        self.start()
        self.until(lambda v: v["waiting"])
        self.approve()
        self.works(head)
        self.wish()
        return head

    def command(self, *words):
        return run(*words, "--socket", self.sock, cwd=self.at)


CLAIM = "apiVersion: v1\nkind: PersistentVolumeClaim\nmetadata: {name: files, namespace: web}\nspec: {accessModes: [ReadWriteOnce], resources: {requests: {storage: 1Gi}}}\n---\n"


@test("whole: every command of an agent answers against a real server with the promised exit status")
def _():
    w = World("w1")
    try:
        head = w.begin({"site": SPACE + config("site")})
        w.rounds(2)
        for words in (("status",), ("apps",), ("diff",), ("diff", "site"), ("explain", "site"), ("explain", head[:7]), ("sync",), ("report",), ("report", "--with-names")):
            time.sleep(1.1 if words[0] == "report" else 0)  # the name of the file has the second in it
            done = w.command(*words)
            need(done.returncode == 0 and done.stdout.strip(), (words, done.returncode, done.stdout, done.stderr))
            time.sleep(1.1 if words[0] == "report" else 0)
            json.loads(w.command(*words, "--json").stdout)
        for words in (("explain", "nobody"), ("diff", "nobody"), ("explain", "999"), ("hold", "0" * 40)):
            done = w.command(*words)
            need(refused(done, "NOT_FOUND"), (words, done.returncode, done.stdout))
        done = w.command("secret", "--app", "site", "--name", "a", "--namespace", "web", "k")
        need(refused(done, "KEY_MISSING"), done.stdout)
        w.commit({"apps/site/all.yaml": "a: ["})
        w.until(lambda v: v["faults"])
        need(w.command("doctor").returncode == 1, "doctor with a fault")
        need(w.command("status").returncode == 0, "status with a fault")
    finally:
        w.stop()


@test("whole: hostile names of files and commits stay harmless on the real screen and in the commands")
def _():
    w = World("w2")
    try:
        w.begin({"site": SPACE + config("site"), "store": config("s0") + CLAIM})
        w.commit({"apps/store": None, "apps/site/\x1b[2J\x1b]0;owned\x07.yaml": config("more")}, "\x1b[2J\x1b]0;owned\x07 the owner agrees")
        w.until(lambda v: v["waiting"] or v["faults"])
        w.rounds(2)
        one = Screen(w.sock)
        need(one.until("site"), one.plain())
        look_everywhere(one)
        need(one.quit() == 0, one.status)
        need(b"owned\x07" not in one.raw, one.raw[-500:])
        for words in (("status",), ("diff",), ("explain", "1"), ("explain", "site"), ("doctor",)):
            done = w.command(*words)
            need("\x1b" not in done.stdout + done.stderr and "\x07" not in done.stdout + done.stderr, (words, done.stdout))
    finally:
        w.stop()


# --- added after reading the code ----------------------------------------------------------------

DELETING = "  persistentVolumeClaimRetentionPolicy: {whenDeleted: Delete, whenScaled: Delete}\n"


def stateful(copies):
    return f"apiVersion: apps/v1\nkind: StatefulSet\nmetadata: {{name: db, namespace: web}}\nspec:\n  replicas: {copies}\n  serviceName: db\n{DELETING}  selector: {{matchLabels: {{app: db}}}}\n  template:\n    metadata: {{labels: {{app: db}}}}\n    spec: {{containers: [{{name: main, image: 'pause:1'}}]}}\n---\n"


def confirmed(w, turn, seen=None):
    """What `confirm` writes for everything that waits, as src/act.blood does, with a number that grows."""
    return [{"commit": x["commit"], "hash": x["hash"], "prints": x["prints"], "turn": turn + i} for i, x in enumerate((seen or w.view())["waiting"])]


def start_up(w, apps):
    """As `begin`, but the confirmation of the first look stays in wishes.json, as in the product."""
    head = w.commit({f"apps/{app}/all.yaml": text for app, text in apps.items()})
    w.write("source.json", {"repository": w.repo, "branch": "main"})
    w.write("cluster.json", fake.access())
    w.start()
    w.until(lambda v: v["waiting"])
    yes = confirmed(w, 1)
    w.wish(approvals=yes, turns=len(yes))
    w.works(head)
    return head, yes


@test("late: another cluster gets nothing before the owner confirms its first look")
def _():
    w, real = World("l1"), fake.answer
    second = {k: json.loads(json.dumps(v)) for k, v in BASE.items()}
    first = fake.objects

    def answer(method, path, query, body):
        """The same port shows a second, empty cluster below /second."""
        if not path.startswith("/second/"):
            return real(method, path, query, body)
        with fake.lock:
            fake.objects = second
            try:
                return real(method, path[len("/second"):], query, body)
            finally:
                fake.objects = first
    fake.answer = answer
    try:
        start_up(w, {"site": SPACE + config("site")})
        need("/api/v1/namespaces/web" in first, "the first cluster is not in use")
        # `connect` writes only this file.
        w.write("cluster.json", {**fake.access(), "server": fake.access()["server"] + "/second"})
        w.until(lambda v: "/api/v1/namespaces/web" in second or v["waiting"], 20)
        w.rounds(2)
        need("/api/v1/namespaces/web" not in second, ("applied to the new cluster without a question", sorted(second), w.view()["waiting"]))
        need(w.view()["waiting"], "nothing waits")
    finally:
        fake.answer = real
        w.stop()


@test("late: a cluster that was installed again at the same address gets nothing before the owner confirms its first look")
def _():
    w, token = World("l1b"), fake.token
    try:
        start_up(w, {"site": SPACE + config("site")})
        with fake.lock:
            # The new cluster is empty and does not know the old account.
            fake.token = "token-of-the-new-cluster"
            fake.objects.clear()
            fake.objects.update({k: json.loads(json.dumps(v)) for k, v in BASE.items()})
        w.until(lambda v: any(f["code"] == "CLUSTER_UNREACHABLE" for f in v["faults"]))
        need(fake.get("/api/v1/namespaces/web") is None, "the old account still works")
        w.write("cluster.json", fake.access())  # all that `connect` writes
        w.until(lambda v: fake.get("/api/v1/namespaces/web") or v["waiting"], 20)
        w.rounds(2)
        need(fake.get("/api/v1/namespaces/web") is None and w.view()["waiting"], ("applied to the new cluster without a question", sorted(fake.all()), w.view()["waiting"]))
    finally:
        fake.token = token
        w.stop()


@test("late: `sync` does not say that the branch was read while it is read for the first time")
def _():
    w, slow = World("l2"), [False]
    real = fake.answer

    def answer(*all):
        if slow[0]:
            time.sleep(0.4)
        return real(*all)
    fake.answer = answer
    try:
        head = w.commit({"apps/site/all.yaml": SPACE + config("site")})
        w.write("cluster.json", fake.access())
        w.start()
        w.until(lambda v: v["rounds"] > 2)
        slow[0] = True
        w.write("source.json", {"repository": w.repo, "branch": "main"})
        said = json.loads(w.command("sync", "--json").stdout)
        need(said["newest_commit"] == head or "still works" in said["cause"] or "first time" in said["cause"], said)
    finally:
        fake.answer = real
        w.stop()


@test("late: a confirmed smaller set is asked again after hold and continue, with the numbers of the product")
def _():
    w = World("l3")
    try:
        first, yes = start_up(w, {"base": SPACE, "db": stateful(3)})
        head = w.commit({"apps/db/all.yaml": stateful(1)})
        w.until(lambda v: v["waiting"])
        yes = confirmed(w, 2)
        w.wish(approvals=yes, turns=2)
        w.works(head)
        copies = lambda: fake.get("/apis/apps/v1/namespaces/web/statefulsets/db")["spec"]["replicas"]
        w.wish(approvals=yes, turns=2, held=first)
        w.until(lambda v: copies() == 3)
        need(copies() == 3, "hold did not bring the copies back")
        w.rounds(2)
        w.wish(approvals=yes, turns=2, tries=1)
        w.until(lambda v: v["waiting"], 15)
        w.rounds(2)
        need(copies() == 3 and w.view()["waiting"], ("the old confirmation counted again", copies()))
        # A new confirmation of the same thing works.
        w.wish(approvals=confirmed(w, 3), turns=3, tries=1)
        w.until(lambda v: copies() == 1, 15)
        need(copies() == 1, "a new confirmation does not count")
    finally:
        w.stop()


@test("late: a used confirmation stays used after the program was stopped by force")
def _():
    w = World("l4")
    try:
        first, yes = start_up(w, {"base": SPACE, "db": stateful(3)})
        head = w.commit({"apps/db/all.yaml": stateful(1)})
        w.until(lambda v: v["waiting"])
        yes = confirmed(w, 2)
        w.wish(approvals=yes, turns=2)
        w.works(head)
        w.program.kill()
        w.program.wait()
        fake.edit("/apis/apps/v1/namespaces/web/statefulsets/db", ("spec", "replicas"), 3, manager="kubectl")
        w.start()
        w.until(lambda v: v["rounds"] > 2)
        w.rounds(2)
        copies = fake.get("/apis/apps/v1/namespaces/web/statefulsets/db")["spec"]["replicas"]
        need(copies == 3 and w.view()["waiting"], ("the old confirmation counted again", copies))
    finally:
        w.stop()


@test("late: files that the owner must not commit are named before the commit")
def _():
    secret = "apiVersion: v1\nkind: Secret\nmetadata: {name: login, namespace: web}\nstringData: {password: plain-secret-value}\n"
    good = [name for name, files in {"plain secret": {"apps/x/a.yaml": secret}, "cut off secret": {"apps/x/a.yaml.age": "-----BEGIN AGE ENCRYPTED FILE-----\nYWdl\n"}}.items() if files_check(folder_with("l5-" + name.split()[0], files))[0] == 0]
    need(not good, good)


@test("late: writing the note of a backup does not follow a link that somebody else put there")
def _():
    # Runs one function of the product in a copy of the source. The whole command needs an administrator.
    copy = os.path.join(work, "source")
    os.makedirs(copy)
    for name in ("package.blood", "package.lock"):
        shutil.copy(os.path.join(ROOT, name), copy)
    shutil.copytree(os.path.join(ROOT, "src"), os.path.join(copy, "src"))
    place, victim = os.path.join(work, "backup-place"), os.path.join(work, "victim")
    os.makedirs(place)
    with open(victim, "w") as file:
        file.write("a file of the system")
    os.symlink(victim, os.path.join(place, "rosarium-backup.json"))
    with open(os.path.join(copy, "src/late_tests.blood"), "w") as file:
        file.write(f'namespace rosarium\n\ntest "late note of a backup" {{\n    provide {{ std.sys.Host }} {{ write_info("{place}", "now") ?? () }}\n}}\n')
    done = subprocess.run(["blood", "test", "-k", "late note of a backup"], cwd=copy, capture_output=True, text=True, timeout=600)
    need(done.returncode == 0, (done.stdout[-700:], done.stderr[-700:]))
    with open(victim) as file:
        text = file.read()
    need(text == "a file of the system", ("the file behind the link was replaced", text))
    with open(os.path.join(place, "rosarium-backup.json")) as file:
        need(json.load(file)["time"] == "now", "the note was not written, so this test shows nothing")


@test("late: the copy of a backup does not write through a link that somebody else put there")
def _():
    # Changed with the repair of finding 2: runs the step that hands a backup over, as the user of this test instead of root.
    with open(os.path.join(ROOT, "src/backup.blood")) as file:
        step = next(line for line in file if line.startswith("const HAND_OVER")).split('r#"')[1].rsplit('"#', 1)[0]
    need("= 0:700" in step, step)
    step = step.replace("= 0:700", f"= {os.getuid()}:700")
    gnu = "/opt/homebrew/opt/coreutils/libexec/gnubin:" + os.environ["PATH"]
    if b"GNU" not in subprocess.run(["cp", "--version"], capture_output=True, env={"PATH": gnu}).stdout:
        raise AssertionError("this test needs the cp of GNU, as Debian has it")
    part = os.path.join(work, "cp-part")
    os.makedirs(part + "/data")
    with open(part + "/data/source.json", "w") as file:
        file.write("from Rosarium")
    # Added later: the product always makes the note, and now copies it by its name.
    with open(part + "/rosarium-backup.json", "w") as file:
        file.write("{}")

    def hand_over(place):
        return subprocess.run(["sh", "-c", step, "sh", place, part], env={"PATH": gnu}, capture_output=True, text=True)

    def folder(name, mode=0o700):
        path = os.path.join(work, "cp-" + name)
        os.mkdir(path, mode)
        os.chmod(path, mode)
        return path
    good = folder("good")
    done = hand_over(good)
    need(done.returncode == 0 and os.path.isfile(good + "/data/source.json"), done)
    victim = folder("victim")
    with open(victim + "/file", "w") as file:
        file.write("of the system")
    trap, shared, link = folder("trap"), folder("shared", 0o755), os.path.join(work, "cp-link")
    os.symlink(victim, trap + "/data")
    os.symlink(victim, link)
    for place in (trap, shared, link, os.path.join(work, "cp-nothing")):
        need(hand_over(place).returncode != 0, ("accepted", place))
    need(os.listdir(victim) == ["file"] and os.listdir(shared) == [], "something was written")


# --- run them ------------------------------------------------------------------------------------

def main():
    try:
        for name, f in tests:
            if WORD not in name:
                continue
            begun = time.time()
            try:
                f()
                results.append((name, "pass", ""))
            except Exception as e:  # a test that breaks is a result, too
                results.append((name, "FAIL", f"{type(e).__name__}: {e}"))
            print(f"{results[-1][1]}  {name} ({time.time() - begun:.0f} s)" + (f"\n      {results[-1][2]}" if results[-1][2] else ""), flush=True)
    finally:
        fake.stop()
        shutil.rmtree(work, ignore_errors=True)
    bad = [r for r in results if r[1] != "pass"]
    print(f"{len(results) - len(bad)} of {len(results)} pass")
    return 1 if bad else 0


sys.exit(main())
