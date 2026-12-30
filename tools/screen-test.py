#!/usr/bin/env python3
"""Runs `rosarium ui` in a pretend terminal, beside a pretend server that also misbehaves.

Use: python3 tools/screen-test.py PROGRAM
"""
import fcntl
import json
import os
import pty
import re
import select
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

PROGRAM = os.path.abspath(sys.argv[1])
folder = tempfile.mkdtemp(prefix="rs-", dir="/tmp" if len(tempfile.gettempdir()) > 60 else None)
wrong = []
EVIL = "\x1b]0;owned\x07\x1b[2J\x1b[31mred\u202e\x9b5n"


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[-900:]!r}"), flush=True)
    if not good:
        wrong.append(name)


class Server:
    """Answers as Rosarium does. `silent` tools get no answer."""

    def __init__(self, name):
        self.path, self.asked, self.silent, self.evil = os.path.join(folder, name), [], set(), ""
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.bind(self.path)
        self.socket.listen(20)
        threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        while True:
            try:
                one, _ = self.socket.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(one,), daemon=True).start()

    def serve(self, one):
        with one, one.makefile("rwb") as stream:
            for line in stream:
                q = json.loads(line)
                self.asked.append((q["tool"], q.get("args", ""), q.get("confirm", "")))
                if q["tool"] in self.silent:
                    time.sleep(60)
                    return
                stream.write(json.dumps(self.answer(q)).encode() + b"\n")
                stream.flush()

    def answer(self, q):
        good = {"v": 1, "ok": True}
        if q["tool"] == "status":
            return {**good, "version": "0.1.0", "running_seconds": 1, "healthy": False, "repository": "r", "branch": "main", "newest_commit": "a" * 40, "running_commit": "a" * 40, "held": False, "branch_read": "now",
                    "cluster_compared": "now", "cluster": "connected", "apps_healthy": 1, "apps": 2, "changes_left": 9, "change_limit": 10, "faults": [], "secret_keys": [],
                    "waiting": [{"number": 7, "why": "the app photos would lose stored data" + self.evil, "commit": "a" * 40, "does": ["deletes PersistentVolumeClaim web/photos"], "more": 0, "loses": ["all photos"], "next": []}]}
        if q["tool"] == "apps":
            return {**good, "apps": [{"app": n + self.evil, "state": "healthy", "commit": "a" * 40, "why": self.evil, "objects": 1} for n in ("photos", "music")]}
        if q["tool"] == "diff":
            return {**good, "newest_commit": "a" * 40, "running_commit": "a" * 40, "changes": [], "more": 0}
        if q.get("confirm") or q["tool"] == "pause":
            return {**good, "changed": True}
        return {**good, "changed": False, "confirm": "0123456789abcdef", "effects": {"action": q["tool"], "target": "all", "lines": ["the line of the preview" + self.evil]}}


class Screen:
    def __init__(self, server, size=(24, 80), env=None):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(PROGRAM, [PROGRAM, "ui", "--socket", server], {"TERM": "xterm-256color", "PATH": "/usr/bin:/bin", "HOME": folder, **(env or {})})
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", *size, 0, 0))
        os.kill(self.pid, signal.SIGWINCH)
        self.before = termios.tcgetattr(self.fd)
        self.raw, self.status = b"", None

    def read(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    self.raw += os.read(self.fd, 65536)
                except OSError:
                    return

    def until(self, text, seconds=10):
        """Waits for a text. The screen sends only what changed, so moves between words are left out."""
        end = time.time() + seconds
        while time.time() < end:
            self.read(0.1)
            if text.replace(" ", "") in self.plain().replace(" ", ""):
                return True
        return False

    def plain(self):
        return re.sub(r"\x1b(\[[0-9;?<>=:$ ]*[a-zA-Z@`~]|\][^\x07\x1b]*(\x07|\x1b\\)|[P_^][^\x1b]*\x1b\\|[()][A-Z0-9]|.)", "", self.raw.decode("utf-8", "replace"))

    def press(self, keys):
        os.write(self.fd, keys.encode())

    def end(self, seconds=5):
        limit = time.time() + seconds
        while time.time() < limit:
            self.read(0.05)
            pid, status = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                self.read(0.2)
                self.status = os.waitstatus_to_exitcode(status)
                return self.status
        os.kill(self.pid, signal.SIGKILL)
        os.waitpid(self.pid, 0)
        return "it did not end"

    def is_restored(self):
        """The first screen is back and the cursor is there."""
        return self.raw.rfind(b"\x1b[?1049l") > self.raw.rfind(b"\x1b[?1049h") and self.raw.rfind(b"\x1b[?25h") > self.raw.rfind(b"\x1b[?25l")


try:
    server = Server("a.sock")
    one = Screen(server.path)
    check("it shows the apps", one.until("photos: healthy"), one.plain())
    one.press("3")
    check("it shows what waits with the command of the owner", one.until("sudo rosarium confirm 7") and "LOST" in one.plain(), one.plain())
    one.press("1h")
    check("a preview comes first", one.until("the line of the preview") and [a for a in server.asked if a[0] == "hold"] == [("hold", "", "")], server.asked)
    one.press("y")
    one.read(0.5)
    check("a key that comes too early confirms nothing", not [a for a in server.asked if a[2]], server.asked)
    time.sleep(1.2)
    one.press("yyyy")
    one.read(1)
    check("then y confirms once, with the value of the preview", [a for a in server.asked if a[2]] == [("hold", "", "0123456789abcdef")], server.asked)
    one.press("q")
    check("q ends it cleanly", one.end() == 0 and one.is_restored(), (one.status, one.raw[-200:]))
    check("nothing of the owner was ever asked", not {a[0] for a in server.asked} - {"status", "apps", "diff", "explain", "hold", "continue", "pause"}, server.asked)

    one = Screen(server.path)
    one.until("photos: healthy")
    one.press("\x03")
    check("Ctrl+C ends it cleanly", one.end() != "it did not end" and one.is_restored(), one.raw[-200:])
    for name in ("SIGTERM", "SIGHUP"):
        one = Screen(server.path)
        one.until("photos: healthy")
        os.kill(one.pid, getattr(signal, name))
        check(f"{name} ends it, and the terminal is as before", one.end() != "it did not end" and one.is_restored(), (one.status, one.raw[-200:]))

    # --- a server that does not answer ---
    slow = Server("b.sock")
    slow.silent = {"apps", "hold"}
    one = Screen(slow.path)
    one.until("Rosarium 0.1.0")
    one.press("p")
    one.until("emergency stop")
    time.sleep(1.2)
    one.press("y")
    one.read(1.5)
    check("the emergency stop does not wait for another answer", ("pause", "", "") in slow.asked, slow.asked)
    one.press("q")
    check("q works while the server is silent", one.end() == 0, one.status)
    slow.silent = {"pause"}
    one = Screen(slow.path)
    one.until("photos: healthy")
    one.press("p")
    one.until("emergency stop")
    time.sleep(1.2)
    one.press("y")
    one.read(0.5)
    one.press("q")
    check("without an answer to a change, it says that nobody knows", one.end() == 2 and "RESULT_NOT_KNOWN" in one.plain(), one.plain()[-400:])
    one = Screen(os.path.join(folder, "nobody.sock"))
    check("without a server it says so", one.until("SERVER_NOT_RUNNING"), one.plain())
    one.press("q")
    one.end()

    # --- text that wants to control the terminal ---
    evil = Server("c.sock")
    evil.evil = EVIL
    one = Screen(evil.path)
    one.until("photos")
    for key in ("3", "4", "2", "1", "h"):
        one.press(key)
        one.read(0.7)
    one.press("q")
    one.end()
    good = Screen(server.path)
    good.until("photos")
    good.press("q")
    good.end()
    check("text from an app cannot control the terminal", b"owned" not in b"".join(re.findall(rb"\x1b\][^\x07\x1b]*", one.raw)) and b"\x9b5n" not in one.raw and "\u202e".encode() not in one.raw and one.raw.count(b"\x1b[2J") <= good.raw.count(b"\x1b[2J"), one.raw[-300:])

    # --- other terminals ---
    one = Screen(server.path, size=(10, 40))
    check("a small window asks for a larger one", one.until("make the window larger"), one.plain())
    one.press("q")
    one.end()
    one = Screen(server.path, env={"NO_COLOR": "1", "TERM": "vt100"})
    check("it works without colours", one.until("> photos"), one.plain())
    one.press("q")
    one.end()
    done = subprocess.run([PROGRAM, "ui", "--socket", server.path], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    check("without a terminal it refuses and names a command", done.returncode == 2 and json.loads(done.stdout)["code"] == "NO_TERMINAL" and "\x1b" not in done.stdout, done)
    done = subprocess.run([PROGRAM, "ui", "--json"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    check("a wrong word is refused before the terminal changes", done.returncode == 2 and "\x1b" not in done.stdout, done)
finally:
    shutil.rmtree(folder, ignore_errors=True)
print("FAILED: " + str(wrong) if wrong else "PASS")
sys.exit(1 if wrong else 0)
