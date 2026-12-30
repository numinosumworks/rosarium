#!/usr/bin/env python3
"""Installs, upgrades, breaks, restores and removes Rosarium on a machine with systemd.

Use: sudo python3 tools/install-test.py RELEASES [--busy] [--k3s]

RELEASES is the folder that tools/make-test-releases.sh filled. Only for a throwaway machine. The
repository comes over ssh from a server that this test starts on 127.0.0.1. With --k3s, k3s must run
as a service. Without it, the pretend cluster is used. With --busy, other programs may change their
own files meanwhile, so only /etc, /usr/local and everything named after Rosarium is compared.

The parts about the machine are from Nekyia, tools/install-test.py, commit 3031ece.
"""
import json
import os
import pwd
import shutil
import stat
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_cluster  # noqa: E402
import real_cluster  # noqa: E402

RELEASES = os.path.abspath(sys.argv[1])
K3S = "--k3s" in sys.argv
BUSY = "--busy" in sys.argv
MOUNTS = []
UNIT, PROGRAM, DATA = "/etc/systemd/system/rosarium.service", "/usr/local/bin/rosarium", "/var/lib/rosarium"
SSH_PORT = 18722
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1500]}"), flush=True)
    if not good:
        failed.append(name)


def run(*words, user=None, cwd="/", timeout=400, text=None):
    line = (["runuser", "-u", user, "--"] if user else []) + list(words)
    return subprocess.run(line, capture_output=True, text=True, timeout=timeout, cwd=cwd, input=text)


def rosarium(*words, user=None):
    done = run("rosarium", *words, "--json", user=user)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"broken": done.stdout + done.stderr}


def confirmed(*words, user=None):
    preview = rosarium(*words, user=user)
    return rosarium(*words, "--confirm", preview["confirm"], user=user) if preview.get("confirm") else preview


def install(release="first", file=None):
    return run("sh", os.path.join(RELEASES, "install.sh"), "--file", file or os.path.join(RELEASES, release + ".release"))


def upgrade(release):
    return confirmed("upgrade", "--file", os.path.join(RELEASES, release + ".release"))


def wait(what, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.3)
    return False


def status():
    return rosarium("status")


def version():
    return status().get("version")


def active():
    return run("systemctl", "is-active", "rosarium").stdout.strip()


def machine():
    """What an installation could leave behind: the files of the system, users, groups and services."""
    found = {}
    for top in ("/etc", "/usr/local", "/var/lib", "/run", "/var/log/rosarium", "/opt", "/srv"):
        for folder, folders, files in os.walk(top):
            if any(folder.startswith(skip) for skip in ("/var/lib/rancher", "/var/lib/kubelet", "/var/lib/systemd", "/run/", "/var/lib/cni", "/var/lib/private", "/var/lib/docker", "/var/lib/containerd")):
                folders.clear()
                continue
            for name in folders + files:
                path = os.path.join(folder, name)
                if path == "/run/utmp":
                    continue
                try:
                    state = os.lstat(path)
                    if not os.path.isfile(path):
                        inside = ""
                    elif top in ("/opt", "/usr/local"):
                        inside = (state.st_size, state.st_mtime_ns)
                    else:
                        # The lists of users have copies that end in a dash, with the state before.
                        inside = open(path, "rb").read() if not path.endswith("-") and state.st_size < 1000000 else ""
                    if BUSY and path == "/etc/mtab":
                        # The kernel's list of mounts. Beside other programs it changes at any time, so only what names
                        # Rosarium counts there. The others are printed below. On a clean machine, all of it counts.
                        MOUNTS.append(set(inside.decode().splitlines()))
                        inside = sorted(line for line in MOUNTS[-1] if "rosarium" in line)
                    if not BUSY or top in ("/etc", "/usr/local") or "rosarium" in path:
                        found[path] = (state.st_mode, state.st_uid, inside)
                except OSError:
                    pass
    return found


def differences(before, after):
    for line in sorted(MOUNTS[0] ^ MOUNTS[-1]) if MOUNTS else []:
        print("      another mount came or went: " + line, flush=True)
    return sorted([p for p in set(after) ^ set(before)] + [p for p in after if p in before and after[p] != before[p]])


work = tempfile.mkdtemp(prefix="rosarium-install-")
os.chmod(work, 0o755)
repo = os.path.join(work, "repo")
ENV = {"PATH": os.environ["PATH"], "HOME": work, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.test",
       "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.test"}


def git(*words):
    return subprocess.run(["git", *words], cwd=repo, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def commit(message, value, more=""):
    os.makedirs(os.path.join(repo, "apps/site"), exist_ok=True)
    with open(os.path.join(repo, "apps/site/all.yaml"), "w") as file:
        file.write("apiVersion: v1\nkind: Namespace\nmetadata: {name: web}\n---\napiVersion: v1\nkind: ConfigMap\nmetadata: {name: site, namespace: web}\ndata: {a: '%s'}\n%s" % (value, more))
    git("add", "-A")
    git("commit", "-q", "-m", message)
    return git("rev-parse", "HEAD")


SITE = "/api/v1/namespaces/web/configmaps/site"


def site():
    found = cluster.get(SITE)
    return found["data"]["a"] if found else None


# A server for the repository, as at home. Only this key of the machine is known to nobody yet.
os.mkdir(repo)
git("init", "-q", "-b", "main")
first = commit("first", "one")
run("useradd", "--create-home", "--shell", "/bin/sh", "keeper")
for name in ("agent", "stranger"):
    run("useradd", "--create-home", name)
allowed = os.path.join(work, "allowed")
open(allowed, "w").close()
os.chmod(allowed, 0o644)
run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(work, "server-key"))
settings = os.path.join(work, "sshd_config")
with open(settings, "w") as file:
    file.write(f"Port {SSH_PORT}\nListenAddress 127.0.0.1\nHostKey {work}/server-key\nAuthorizedKeysFile {allowed}\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nUsePAM no\nStrictModes no\nPidFile none\n")
os.makedirs("/run/sshd", exist_ok=True)
# A new user has a locked password, and without PAM the server would refuse it.
run("usermod", "--password", "*", "keeper")
run("chown", "-R", "keeper", repo)
ENV["GIT_CONFIG_COUNT"], ENV["GIT_CONFIG_KEY_0"], ENV["GIT_CONFIG_VALUE_0"] = "1", "safe.directory", "*"
SSHD = ["/usr/sbin/sshd", "-D", "-e", "-f", settings]
sshd = subprocess.Popen(SSHD, stderr=open(os.path.join(work, "sshd.log"), "w"))
address = f"ssh://keeper@127.0.0.1:{SSH_PORT}{repo}"
cluster = real_cluster.Cluster() if K3S else fake_cluster.Cluster(work, 18746).start()
before = machine()

# Refused before anything runs.
good = open(os.path.join(RELEASES, "first.release"), "rb").read()
damaged = os.path.join(RELEASES, "damaged.release")
for what, data in (("a changed program", good[:-9] + bytes([good[-9] ^ 1]) + good[-8:]), ("a changed version", good.replace(b"version 0.1.0", b"version 0.1.9", 1)),
                   ("a file that is cut off", good[:len(good) // 2]), ("a file without a signature", good.replace(b"signature ", b"signatur ", 1)), ("another file", b"#!/bin/sh\necho no\n"), ("an empty file", b"")):
    open(damaged, "wb").write(data)
    done = install(file=damaged)
    check(f"install.sh refuses {what}", done.returncode != 0 and "Rosarium was not installed" in done.stderr, done)
done = run("sh", os.path.join(RELEASES, "install.sh"), "--file", os.path.join(RELEASES, "first.release"), user="agent")
check("install.sh needs an administrator", done.returncode != 0 and "administrator" in done.stderr, done)
after = machine()
check("after all this, the machine is as before", after == before, differences(before, after))

# Install.
done = install()
check("one command installs Rosarium", done.returncode == 0 and active() == "active", done)
check("the installation says what the agent may not have, and what comes next", "without a password" in done.stdout and "usermod" in done.stdout and "sudo rosarium connect" in done.stdout, done.stdout)
check("a second time, nothing changes", install().returncode == 0 and version() == "0.1.0")
listening = run("ss", "-Hltnp").stdout
check("Rosarium opens no port", "rosarium" not in listening, listening)
main_pid = run("systemctl", "show", "--property=MainPID", "--value", "rosarium").stdout.strip()
state = open(f"/proc/{main_pid}/status").read()
check("the service runs without any right of an administrator", f"Uid:\t{pwd.getpwnam('rosarium').pw_uid}\t" in state and "CapEff:\t0000000000000000" in state and "CapBnd:\t0000000000000000" in state and "NoNewPrivs:\t1" in state, state)
modes = {path: (oct(stat.S_IMODE(os.stat(path).st_mode)), pwd.getpwuid(os.stat(path).st_uid).pw_name) for path in (DATA, "/run/rosarium/rosarium.sock", PROGRAM)}
check("the places have the modes and owners of the agreement", modes == {DATA: ("0o700", "rosarium"), "/run/rosarium/rosarium.sock": ("0o660", "rosarium"), PROGRAM: ("0o755", "root")}, modes)
check("a user outside the group cannot use it", rosarium("status", user="stranger").get("code") == "NOT_ALLOWED", rosarium("status", user="stranger"))
run("usermod", "--append", "--groups", "rosarium", "agent")
check("a user of the group can", rosarium("status", user="agent").get("ok") is True, rosarium("status", user="agent"))
check("an agent cannot read its data", run("ls", DATA, user="agent").returncode != 0)
for words in (("upgrade", "--file", "/x"), ("rollback",), ("uninstall",), ("backup", "/tmp"), ("restore", "/tmp"), ("install",)):
    answer = rosarium(*words, user="agent")
    check(f"an agent cannot run {words[0]}", answer.get("code") == "APPROVAL_NEEDED" and answer["next"][0]["action"].startswith("sudo rosarium " + words[0]), answer)

# Set up.
if K3S:
    preview = rosarium("connect")
    check("connect shows what it makes first", preview.get("confirm") and "all rights" in str(preview) and cluster.get("/api/v1/namespaces/rosarium-system") is None, preview)
    answer = confirmed("connect")
else:
    access = cluster.access()
    config = os.path.join(work, "config")
    with open(config, "w") as file:
        json.dump({"apiVersion": "v1", "kind": "Config", "current-context": "home", "contexts": [{"name": "home", "context": {"cluster": "home", "user": "home"}}],
                   "clusters": [{"name": "home", "cluster": {"server": access["server"], "certificate-authority": "api-ca.pem"}}], "users": [{"name": "home", "user": {"token": access["token"]}}]}, file)
    answer = confirmed("connect", "--config", config)
check("the owner connects the cluster", answer.get("changed"), answer)
preview = rosarium("follow", address, "main")
key = run("ssh-keygen", "-lf", os.path.join(work, "server-key.pub")).stdout.split()[1]
check("follow shows the fingerprint of the server", key in str(preview) and preview.get("confirm"), (key, preview))
answer = confirmed("follow", address, "main")
check("the owner chooses the repository", answer.get("changed"), answer)
public = next((step["action"] for step in answer.get("next", []) if "ssh-ed25519" in step["action"]), "")
check("Rosarium shows its own key", public, answer)
check("without its key, the repository stays closed", wait(lambda: any(f["code"] == "GIT_UNREACHABLE" and "does not accept the key" in f["cause"] for f in status()["faults"])), status())
with open(allowed, "w") as file:
    file.write('restrict,command="git-upload-pack \'%s\'" %s\n' % (repo, public[public.index("ssh-ed25519"):]))
rosarium("sync")
check("the first look waits for the owner", wait(lambda: status()["waiting"]) and site() is None, (status(), open(os.path.join(work, "sshd.log")).read()[-800:]))
answer = confirmed("confirm", str(status()["waiting"][0]["number"]))
check("after the owner confirms, the app is there", answer.get("changed") and wait(lambda: site() == "one" and status()["healthy"]) or "recovery" in str(status()), (answer, status()))
done = run("rosarium", "recovery-key", "--json")
private = json.loads(done.stdout).get("private", "")
check("the owner gets the recovery key", private.startswith("AGE-SECRET-KEY-1"), "")
uid = cluster.get(SITE)["metadata"]["uid"]


def as_before(value="one"):
    """The app still runs, is the same object, and Rosarium still follows and repairs."""
    return cluster.get(SITE)["metadata"]["uid"] == uid and wait(lambda: site() == value and status().get("healthy"))


check("everything is healthy", as_before(), status())


def follows(value, seconds=90):
    commit("value " + value, value)
    run("chown", "-R", "keeper", repo)
    rosarium("sync")
    return wait(lambda: site() == value and status().get("healthy"), seconds)


# Crashes.
for number in range(3):
    run("systemctl", "kill", "--signal=KILL", "rosarium")
    check(f"after crash {number + 1}, the system starts it again", wait(lambda: status().get("healthy")) and as_before(), (active(), status()))
run("systemctl", "kill", "--signal=KILL", "rosarium")
time.sleep(4)
check("after the fourth crash in an hour, it stays off, and the app runs", active() == "failed" and site() == "one", active())
answer = rosarium("status", user="agent")
check("the agent then learns what the owner can do", answer.get("code") == "SERVER_NOT_RUNNING" and answer["next"][0] == {"action": "sudo systemctl restart rosarium", "needs": "owner"}, answer)
run("systemctl", "reset-failed", "rosarium")
run("systemctl", "restart", "rosarium")
check("the owner starts it again", wait(lambda: status().get("ok")) and as_before(), status())

# Upgrade.
preview = rosarium("upgrade", "--file", os.path.join(RELEASES, "second.release"))
check("an upgrade shows what it does first", preview.get("confirm") and "0.1.0" in str(preview) and "0.2.0" in str(preview) and version() == "0.1.0", preview)
answer = upgrade("second")
check("the upgrade works", answer.get("changed") and version() == "0.2.0" and as_before(), (answer, status()))
check("the new version follows the branch", follows("two"), status())
check("the same version again changes nothing", upgrade("second").get("changed") is False)
answer = upgrade("first")
check("an older version is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)
open(damaged, "wb").write(good.replace(b"version 0.1.0", b"version 0.4.0", 1))
answer = confirmed("upgrade", "--file", damaged)
check("a changed release is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)
own = open(DATA + "/owned.json").read()
for release, what in (("ends", "ends, and destroys what Rosarium knows"), ("silent", "never answers"), ("forgets", "forgets the repository")):
    answer = upgrade(release)
    check(f"a version that {what} is taken back by itself", answer.get("code") == "UPGRADE_FAILED" and version() == "0.2.0" and as_before("two") and json.load(open(DATA + "/owned.json")) == json.loads(own), (answer, status()))
    check("nothing is left of it", not os.path.exists("/var/lib/rosarium-unfinished") and not os.path.exists(DATA + ".old") and not os.path.exists(DATA + ".part"), os.listdir("/var/lib"))
check("after the way back, it still follows the branch", follows("three"), status())
rosarium("pause", user="agent")
check("during the emergency stop, there is no upgrade and no rollback", confirmed("rollback").get("code") == "CHANGES_PAUSED" and upgrade("ends").get("code") == "CHANGES_PAUSED")
rosarium("resume")

answer = confirmed("rollback")
check("rollback goes back to the version before", answer.get("changed") and version() == "0.1.0" and as_before("three"), (answer, status()))
check("a second rollback goes forward again", confirmed("rollback").get("changed") and version() == "0.2.0" and as_before("three"), status())
log = open("/var/log/rosarium/system-changes.log").read()
check("every change is in the log, with its result", all(text in log for text in ('"action":"install"', '"action":"upgrade"', '"action":"rollback"', '"result":"done"', '"result":"failed: ')), log)
folder = os.stat("/var/log/rosarium")
check("neither the service nor the agent can change that log", folder.st_uid == 0 and folder.st_mode & 0o022 == 0 and all(run("sh", "-c", "echo x >> /var/log/rosarium/system-changes.log", user=user).returncode != 0 for user in ("rosarium", "agent")), oct(folder.st_mode))

# Without internet: no repository and no way out, and the server starts again.
sshd.terminate()
sshd.wait()
if not K3S:
    run("ip", "link", "set", "eth0", "down")
rosarium("sync")
check("a repository that is away is a fault with a next step", wait(lambda: "GIT_UNREACHABLE" in [f["code"] for f in status()["faults"]]), status())
run("systemctl", "restart", "rosarium")
wait(lambda: status().get("cluster") == "connected" and status()["cluster_compared"])
cluster.edit(SITE, ("data", "a"), "by hand")
check("without internet, the app stays as in the last commit, also after a restart", wait(lambda: site() == "three") and cluster.get(SITE)["metadata"]["uid"] == uid, (site(), status()))
if not K3S:
    run("ip", "link", "set", "eth0", "up")
commit("made meanwhile", "later")
run("chown", "-R", "keeper", repo)
sshd = subprocess.Popen(SSHD, stderr=open(os.path.join(work, "sshd.log"), "a"))
check("with internet, it catches up by itself", wait(lambda: site() == "later" and status().get("healthy"), 200), status())
check("and goes on", follows("three"), status())

if K3S:
    # A repository of more than 1 GB, also when it is counted as 1024 MiB, of which the apps are a small part.
    os.makedirs(os.path.join(repo, "photos"))
    for number in range(22):
        with open(os.path.join(repo, f"photos/{number}.raw"), "wb") as file:
            file.write(os.urandom(52_000_000))
    # How long it takes is measured, not promised. The server that packs it runs on the same machine.
    began = time.time()
    check("a repository of 1 GB is followed", follows("big", 900) and int(run("du", "-sm", DATA + "/repository.git").stdout.split()[0]) > 1024, (status(), run("du", "-sm", DATA + "/repository.git").stdout))
    print(f"      that took {time.time() - began:.0f} seconds", flush=True)
    peak = int(run("systemctl", "show", "--property=MemoryPeak", "--value", "rosarium").stdout.strip())
    print(f"      the service with git used at most {peak // 1_000_000} MB, with the files that the system keeps in memory", flush=True)
    check("and the next small commit too", follows("three"), status())

# An upgrade that the power cut off.
open("/var/lib/rosarium-unfinished", "w").close()
check("doctor says when a change was cut off", "CHANGE_CUT_OFF" in [f["code"] for f in rosarium("doctor").get("faults", [])], rosarium("doctor"))
os.remove("/var/lib/rosarium-unfinished")

# Backup and restore.
place = os.path.join(work, "backups")
os.makedirs(place)
answer = rosarium("backup", place)
saved = answer.get("effects", {}).get("target", "")
saved_sum = str(answer).split("checksum ")[1][:16] if "checksum " in str(answer) else ""
check("a backup is one folder that only root can read", answer.get("changed") and os.path.isfile(saved + "/data/owned.json") and stat.S_IMODE(os.stat(saved).st_mode) == 0o700, answer)
text = run("grep", "-rliE", "PRIVATE KEY|AGE-SECRET-KEY|\"token\"", saved).stdout
check("no key and no token is in it", text == "" and not [n for n in os.listdir(saved + "/data") if n in ("cluster.json", "repository-key", "secret-keys")], (text, os.listdir(saved + "/data")))
# An agent owns the folder, and exchanges every new backup for a link while root still writes it.
theirs, victim = "/home/agent/backups", "/etc/rosarium-victim"
run("install", "-d", "-o", "agent", theirs)
os.makedirs(victim + "/data", 0o700)
open(victim + "/data/source.json", "w").write("of the system")
racer = subprocess.Popen(["runuser", "-u", "agent", "--", "sh", "-c", f"cd {theirs}; while :; do for f in rosarium-backup-*Z; do [ -d \"$f\" ] && [ ! -L \"$f\" ] && mv \"$f\" \"gone-$(date +%N)\" && ln -s {victim} \"$f\"; done; done"], stderr=subprocess.DEVNULL)
for _ in range(8):
    rosarium("backup", theirs)
    time.sleep(1.1)
racer.kill()
racer.wait()
run("pkill", "-u", "agent", "-x", "sh")
check("the agent did exchange a backup", any(name.startswith("gone-") for name in os.listdir(theirs)), os.listdir(theirs))
check("root writes nothing through a link that an agent put into its folder", open(victim + "/data/source.json").read() == "of the system" and os.listdir(victim) == ["data"] and os.listdir(victim + "/data") == ["source.json"], run("ls", "-laR", victim, theirs).stdout[-1500:])
shutil.rmtree(victim)
shutil.rmtree(theirs)
check("a folder that is no backup is refused", rosarium("restore", "/etc").get("code") == "BACKUP_FAILED" and active() == "active")
os.symlink("/etc/shadow", saved + "/data/link")
check("a backup with a link is refused", rosarium("restore", saved).get("code") == "BACKUP_FAILED")
os.remove(saved + "/data/link")
added = "---\napiVersion: v1\nkind: ConfigMap\nmetadata: {name: later, namespace: web}\ndata: {b: c}\n"
commit("another object", "three", added)
run("chown", "-R", "keeper", repo)
rosarium("sync")
LATER = "/api/v1/namespaces/web/configmaps/later"
check("another object comes after the backup", wait(lambda: cluster.get(LATER) and status().get("healthy")), status())
preview = rosarium("restore", saved)
shown = [line.split("checksum ")[1][:16] for line in str(preview).split("'") if "checksum " in line]
check("the preview of a restore shows what comes with it, and the checksum that backup showed", shown and shown[0] == saved_sum and "Trusts the server" in str(preview) and "changes in an hour" in str(preview), (preview, saved_sum))
planted = os.path.join(saved, "data/cluster.json")
open(planted, "w").write("{}")
check("a backup with a key of somebody else is refused", rosarium("restore", saved).get("code") == "BACKUP_FAILED")
os.remove(planted)
answer = confirmed("restore", saved)
check("the restore works, and all apps stay", answer.get("changed") and as_before("three") and cluster.get(LATER), (answer, status()))
check("Rosarium still knows what it made after the backup", "later" in open(DATA + "/owned.json").read())
check("it can still remove it", follows("four") and wait(lambda: cluster.get(LATER) is None), status())
made = rosarium("secret", "--app", "site", "--name", "login", "--namespace", "web", "password", user="agent")
with open(os.path.join(repo, made.get("file", "apps/site/login.age")), "w") as file:
    file.write(made.get("text", ""))
LOGIN = "/api/v1/namespaces/web/secrets/login"
check("a secret from the repository reaches the cluster", follows("four") and wait(lambda: cluster.get(LOGIN)), (made.get("code"), status()))
opened = (cluster.get(LOGIN) or {}).get("data")
check("the secrets keep their keys", status()["secret_keys"] != [] and private not in run("grep", "-r", "AGE-SECRET-KEY", DATA).stdout)

# Uninstall.
preview = rosarium("uninstall")
check("uninstall shows what it does first", preview.get("confirm") and active() == "active" and "Keeps" in str(preview) and "keep running" in str(preview), preview)
answer = confirmed("uninstall")
check("uninstall removes the program and the service", answer.get("changed") and not os.path.exists(PROGRAM) and not os.path.exists(UNIT), answer)
check("the app keeps running", site() == "four" and cluster.get(SITE)["metadata"]["uid"] == uid)
check("the access to the cluster is gone from this server", not os.path.exists(DATA + "/cluster.json"))
if K3S:
    check("the account is gone from the cluster", wait(lambda: "rosarium" not in real_cluster.kubectl("get", "clusterrolebindings,namespaces", "-o", "name")), real_cluster.kubectl("get", "clusterrolebindings,namespaces", "-o", "name"))
check("the data stays", os.path.isfile(DATA + "/owned.json"))
check("a new installation knows the repository again", install().returncode == 0 and wait(lambda: status().get("repository") == address), status())
answer = confirmed("connect") if K3S else confirmed("connect", "--config", config)
commit("after the new installation", "five")
run("chown", "-R", "keeper", repo)
rosarium("sync")
wait(lambda: "from four to five" in str(status()["waiting"]))
first = status()["waiting"] or [{"number": 0}]
check("connected again, it first asks, and still knows its app as its own", answer.get("changed") and "changes ConfigMap web/site" in str(first) and site() == "four", (answer, status()))
answer = confirmed("confirm", str(first[0]["number"]))
check("then it goes on with the same app", answer.get("changed") and wait(lambda: site() == "five" and status().get("healthy")) and cluster.get(SITE)["metadata"]["uid"] == uid, (answer, status()))
answer = confirmed("uninstall", "--with-data")
check("uninstall with the data", answer.get("changed"), answer)
run("gpasswd", "--delete", "agent", "rosarium")
after = machine()
left = [p for p in differences(before, after) if not (K3S and p.startswith(("/etc/rancher", "/etc/cni")))]
check("then the machine is as before the installation", not left, left)
check("and the app still runs", site() == "five")

# A new server and an empty cluster, with only the repository and the recovery key.
if K3S:
    real_cluster.kubectl("delete", "namespace", "web")
else:
    for path in [p for p in cluster.all() if "/web" in p]:
        cluster.objects.pop(path)
check("the new cluster is empty", cluster.get(LOGIN) is None and site() is None)
install()
answer = confirmed("connect") if K3S else confirmed("connect", "--config", config)
check("the new server connects", answer.get("changed"), answer)
done = run("rosarium", "recovery-key", "--restore", "--json", text=private + "\n")
check("the owner gives it the recovery key", done.returncode == 0 and private not in done.stdout + done.stderr, done.returncode)
answer = confirmed("follow", address, "main")
public = next((step["action"] for step in answer.get("next", []) if "ssh-ed25519" in step["action"]), "")
with open(allowed, "w") as file:
    file.write('restrict,command="git-upload-pack \'%s\'" %s\n' % (repo, public[public.index("ssh-ed25519"):]))
check("the new server follows the repository, and says so while it still reads it", answer.get("changed") and wait(lambda: status().get("repository") == address, 10), (answer, status()))
began = time.time()
wait(lambda: status()["waiting"], 900)
print(f"      the first reading took {time.time() - began:.0f} seconds", flush=True)
answer = confirmed("confirm", str((status()["waiting"] or [{"number": 0}])[0]["number"]))
check("the app is back", answer.get("changed") and wait(lambda: site() == "five" and status().get("healthy")), (answer, status()))
check("and its secret has the same value as before", opened and (cluster.get(LOGIN) or {}).get("data") == opened, "the values differ")
if failed:
    print(run("journalctl", "--unit=rosarium", "--no-pager", "--lines=80").stdout)
    print(open(os.path.join(work, "sshd.log")).read()[-1500:])
sshd.terminate()
if not K3S:
    cluster.stop()
shutil.rmtree(work, ignore_errors=True)
for name in ("keeper", "agent", "stranger"):
    run("userdel", "--remove", name)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
