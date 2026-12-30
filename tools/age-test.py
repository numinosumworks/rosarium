#!/usr/bin/env python3
"""Runs the official tests of the `age` format, and lets the original `age` open our files and the other way round.

Use: python3 tools/age-test.py PROGRAM TESTDATA [original]

PROGRAM is `blood build rosarium.agecheck.main`, and TESTDATA the folder `age/testdata` of
https://github.com/C2SP/CCTV. With `original`, the programs `age` and `age-keygen` must be there.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import zlib

PROGRAM, FOLDER = os.path.abspath(sys.argv[1]), sys.argv[2]
# Rosarium opens files for X25519 keys only, as the owner decided. These need something else.
OTHER = ("scrypt", "hybrid", "armor_scrypt", "armor_hybrid")
# For the files that must fail before a key matters, and so name none. It is the key of the test `x25519`.
ANY = "AGE-SECRET-KEY-1EGTZVFFV20835NWYV6270LXYVK2VKNX2MMDKWYKLMGR48UAWX40Q2P2LM0"
failed, passed, skipped = [], 0, []
work = tempfile.mkdtemp(prefix="rosarium-age-")


def ours(*words):
    return subprocess.run([PROGRAM, *words], capture_output=True, text=True, timeout=120).stdout


for name in sorted(os.listdir(FOLDER)):
    with open(os.path.join(FOLDER, name), "rb") as file:
        head, _, body = file.read().partition(b"\n\n")
    facts = [line.split(": ", 1) for line in head.decode().split("\n")]
    keys, wanted = [v for k, v in facts if k == "identity"], dict(facts)
    if name.startswith(OTHER):
        skipped.append(name)
        continue
    if wanted.get("compressed") == "zlib":
        body = zlib.decompress(body)
    path = os.path.join(work, "file")
    with open(path, "wb") as file:
        file.write(body)
    # Rosarium tries each of its keys. The first one that fits counts.
    said = [ours("open", key, path).strip() for key in keys or [ANY]]
    best = next((s for s in said if s != "no match"), said[0])
    expect = "success " + wanted["payload"] if wanted["expect"] == "success" else wanted["expect"]
    if best == expect:
        passed += 1
    else:
        failed.append(name)
        print(f"WRONG {name}: wanted {expect!r}, got {said}")
print(f"{passed} official tests passed, {len(failed)} failed")
print(f"{len(skipped)} skipped, because they need a password or a post-quantum key: {' '.join(skipped)}")

if sys.argv[3:] == ["original"]:
    lines = [subprocess.run(["age-keygen", "-pq=false"], capture_output=True, text=True, check=True).stdout for _ in range(2)]
    pairs = [(next(l for l in one.split("\n") if l.startswith("AGE-SECRET-KEY-")), one.split("public key: ")[1].split("\n")[0]) for one in lines]
    for size in (0, 1, 47, 48, 65535, 65536, 65537, 200000):
        plain = os.path.join(work, "plain")
        with open(plain, "w") as file:
            file.write(("rosarium " * (size // 9 + 1))[:size])
        with open(plain, "rb") as file:
            text = file.read()
        with open(os.path.join(work, "ours.age"), "w") as file:
            file.write(ours("seal", pairs[0][1], pairs[1][1], plain))
        for private, public in pairs:
            with open(os.path.join(work, "key"), "w") as file:
                file.write(private + "\n")
            theirs = subprocess.run(["age", "-d", "-i", os.path.join(work, "key"), os.path.join(work, "ours.age")], capture_output=True)
            good = theirs.stdout == text and theirs.returncode == 0
            for form in ([], ["-a"]):
                subprocess.run(["age", *form, "-r", public, "-o", os.path.join(work, "theirs.age"), plain], check=True)
                good = good and ours("open", private, os.path.join(work, "theirs.age")).strip() == "success " + hashlib.sha256(text).hexdigest()
            if not good:
                failed.append(f"original age with {size} bytes")

    # A new server, with only the encrypted files and the recovery key from the original program.
    old, new, plain = os.path.join(work, "old"), os.path.join(work, "new"), os.path.join(work, "plain")
    os.mkdir(old, 0o700)
    os.mkdir(new, 0o700)
    first = ours("make", old, plain)
    ours("recovery", old, pairs[0][1])
    with open(os.path.join(work, "secret.age"), "w") as file:
        file.write(ours("make", old, plain))
    before = ours("read", new, os.path.join(work, "secret.age"))
    ours("restore", new, pairs[0][0])
    with open(plain, "rb") as file:
        wanted = "success " + hashlib.sha256(file.read()).hexdigest()
    after = ours("read", new, os.path.join(work, "secret.age")).strip()
    modes = {name: oct(os.stat(os.path.join(new, name)).st_mode & 0o777) for name in os.listdir(new)}
    if not (first.startswith("KEY_MISSING") and before.startswith("KEY_MISSING") and after == wanted and set(modes.values()) == {"0o600"}):
        failed.append(f"a new server: {first!r} {before!r} {after!r} {modes}")
    print("the original age opened our files, and we opened its files" if not failed else "")
print("PASS" if not failed else f"FAILED: {failed}")
sys.exit(1 if failed else 0)
