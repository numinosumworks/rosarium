# Review of steps 7 to 9, and of the repairs of steps 1 to 6

29 December 2026. By an agent that did not write the code. Reviewed at commit `10e6392` with Blood 0.0.26, on the owner's Mac, with the pretend cluster only.

**Result: three serious faults.** One was seen from start to end: after `connect`, a new cluster gets everything without the first look that the preview promises. Of the second, a race against `sudo rosarium backup`, only the decisive step was tried. The third was only read. All 16 serious faults of the earlier reviews are repaired.

"Serious" follows the assignment: data can be lost, something foreign is touched, a secret leaks, somebody gets more rights, the result differs from the files, or a rule is broken.

## Findings

The tests are in `tools/review-step-7-9.py`.

| Nr | Severity | Place | What goes wrong | Test |
|---|---|---|---|---|
| 1 | Serious | `src/round.blood:248-251`, `src/round.blood:156-163`, `src/act.blood:162-165` | `connect` says "Applies nothing there until you confirm the first look". That is not true in two cases. **Same address:** a new beginning is recognised only by the address of the server. Example: k3s is installed again, so it is empty and still at `https://127.0.0.1:6443`. After `connect`, Rosarium applies the whole repository at once. `follow` with the same repository and branch makes the same promise and has the same gap (read, not run). **Another address:** `connect` leaves the old confirmations in `wishes.json`, and the first look does not check whether one was used. Example: the owner confirmed the first look on cluster A, and connects cluster B, also empty, before the next commit. The list of changes is the same, so the old answer counts. Whoever connects a wrong cluster by mistake has no chance to stop. Objects that somebody else made still wait | `late: another cluster gets nothing…`, `late: a cluster that was installed again…` |
| 2 | Serious, needs a race | `src/install.blood:209-215`, from `src/backup.blood:31` | `backup FOLDER` makes a new folder inside FOLDER as root, and then runs one `cp` for each file, by path. Who owns FOLDER can rename the new folder meanwhile, and put a folder of their own there with links in it. `cp -a` writes through such a link. Example: the agent names its own folder in the command for the owner, and puts a link `data/source.json` to a file in `/etc` there. Root then replaces that file. From general knowledge, `-a` also gives it to the user `rosarium`. A sticky folder such as `/tmp` is safe. A way out: make the copy where only root can write, and hand it over in one step | `late: the copy of a backup…` shows that `cp` of GNU writes through the link. The race itself was read, not run |
| 3 | Serious, needs the owner's confirmation | `src/backup.blood:61-71`, `src/install.blood:224-232` | The preview of `restore` names the repository and the branch, but not the owner's other choices that come with the backup: the confirmations and the accepted history in `wishes.json`, the change limit, and the trusted key of the Git server. Example: an agent changes a backup in a folder that it can write, sets the limit to 100 and accepts a rewritten history. The owner sees the usual text. The checksum in the preview does not help, because `backup` never shows one to compare. On a server without keys, a `cluster.json` or a key in the backup is used too, although the preview says that the keys stay. `source.json` is also read again after the checksum was made, so a file that changes in between shows another repository than the checksum stands for | Read, not run |
| 4 | Minor | `src/install.blood:419-435`, `197-201`, `285` | After an upgrade that was cut off, `CHANGE_CUT_OFF` tells the owner to run `rollback`. That starts the old version with the data as the new one left it, and moves the good copy to `/var/lib/rosarium-before-TIME`. The fault then disappears, and nothing names that place. The preview does say that the knowledge stays as it is now, and the copy is never deleted. It matters once a version changes the form of its data | Read, not run |
| 5 | Minor | `src/install.blood:268-269`, `421` | When the copy before an upgrade fails, for example on a full disk, the spare program `UNCHECKED` stays behind. The next `rollback` then offers the version that runs already, instead of the one before. A second `rollback` works | Read, not run |
| 6 | Minor | `src/install.blood:209-215`, `269` | The copy before an upgrade is made while the service runs. A temporary file of the service can disappear between the list and the copy, and then the upgrade or backup is refused. Nothing is lost | Read, not run |
| 7 | Minor | `src/check_files.blood:45`, `61-63` | `doctor --check-files` says nothing about a Secret that is not encrypted, or an `.age` file that is cut off. The skill tells the agent to run it before a commit. `SECRET_NOT_ENCRYPTED` only comes afterwards, when Git already remembers the value | `late: files that the owner must not commit…` |

### Looked at, and no fault

- **A service that was taken over** could exchange a folder in its data while root copies it (`src/install.blood:211-214`). It already has all rights in the cluster, and so in practice on a k3s server. Copying after the service stopped would still be better.
- **The note in a backup**, `rosarium-backup.json`: I expected it to follow a link. It replaces the link instead. A test shows it.
- **Links in what `restore` reads** are refused, also when they appear after the preview.
- **`install.sh` and `upgrade`** run nothing of a release before its signature and checksum are right. Read, and tried only as far as they refuse.
- **`10e6392`**: the short view "read for the first time" also counts as the end of an earlier request. `sync` can then answer early, but says so truthfully.
- **The terminal interface**: no text of a server controlled the terminal, and nothing was confirmed without a preview that was read.

## The repairs of steps 1 to 6

The tests of both earlier reviews were run again, and I looked at the code of each repair. Numbers are those of the earlier reports.

| Earlier serious finding | Result | Where |
|---|---|---|
| Step 2, 1: another order of a list | Repaired | `src/value.blood:229-231` |
| Step 2, 2: making changes a foreign object | Repaired, it uses `POST` now | `src/plan.blood`, `apply_change` |
| Step 2, 3: an answer 500 after making | Repaired | The same place |
| Step 2, 4: a new version of a type | Repaired | `src/plan.blood`, `compare_one` |
| Step 2, 5: large numbers | Repaired | `src/value.blood`, `is_whole` |
| Step 2, 6: a group that cannot be read | Repaired, by its test | `src/plan.blood`, `compare_all` |
| Steps 3 to 6, 1: a confirmation counts again | Repaired, also after a stop by force. The first look is not covered, see finding 1 | `src/round.blood:142-166` |
| 2, 3 and 4: smaller sets that are hidden, behind 40 differences, or changed by another program | Repaired, the decision uses the whole objects from the cluster | `src/risk.blood:35-47` |
| 5: an app that still waits counts as working | Repaired | `src/round.blood`, `look_at_apps` |
| 6: an app that failed is tried without end | Repaired | `src/round.blood`, `round_inner` |
| 7: an accepted history counts again | Repaired | `src/round.blood`, `look_at_branch` |
| 8: a take-over that changed since | Repaired | `src/value.blood`, `print_of_all` |
| 9: a link or submodule instead of an app folder | Repaired | `src/git.blood:146-147` |
| 10: a take-over does not say what is lost | Repaired | `src/risk.blood:35-47`, used in `compare_one` |

I found no new serious fault that these repairs made.

## Tests and results

| What | Result |
|---|---|
| `tools/review-step-7-9.py` | 31 of 35 pass. In the last complete run it was 30. The test of control characters failed there because of a mistake in the test, and passed alone after I corrected it |
| `tools/check.sh` | Passes, with 57 unit tests and 46 of 46 tests of the review of step 2 |
| `tools/review-step-3-6.py` | 84 of 85 pass, in a copy that uses port 18792. The other one is a wrong test, see below |

**The four that fail:** both tests for finding 1, the one for finding 2, and the one for finding 7.

**The test of steps 3 to 6 that failed:** "a secret value is nowhere…" named the file `secret-keys`. That file must hold the key. The test passed five times when it ran alone. The reason is a mistake in it: `leaks` reads each file once but looks for several values, so it really checks only one of them, by chance. I corrected this in my copy, left out `secret-keys`, and ran ten tests about secrets again. All passed. The file in the repository still has the mistake.

**Order of work:** I committed the first tests as `88d089e` before a command showed anything of `src/` or `install.sh`. Before that I had read all of `tools/screen-test.py` and most of `tools/agent-test.py`, which is more than their heads. The tests that start with `late` came from reading the code.

These tests of mine were wrong, and I corrected them:

| Test | What was wrong with it |
|---|---|
| Control characters, long texts, line break | The pretend answers had wrong fields, so the screen refused them. The line break test passed for that reason only. They now have the right form, and the tests of control characters and line breaks check that the text was shown |
| Control characters, again | It took normal movements of the cursor for hostile ones, and then looked for a word that a long text pushes away |
| Every documented command | Whether somebody is the owner is decided by the running server. Without one, `SERVER_NOT_RUNNING` is right. `recovery-key --restore` asks for the key first |
| Wrong words | `mcp` answers on standard error, because standard output is for its protocol |
| Safe to paste | It did not understand a quote inside quotes. The command was safe |
| Every command of an agent | Two reports in the same second have the same name, and the second is refused |
| Tools of others, and folder without apps | They expected more than the documents promise. Plain secrets moved to a `late` test, and the empty folder was removed |

### Passed

- Terminal interface: control characters, line breaks, long and two-column texts, a preview that was not read to its end, a small window, an outdated preview, a key pressed many times, pasted text, every other key, 14 kinds of nonsense from the server, a server that goes away, 100 window sizes
- `doctor --check-files`: a good folder, links, a pipe, files without rights, a file of 3 GB, 3000 files, hostile names, files of other tools, a folder that is not there, a YAML bomb
- Commands: documented commands, wrong words, commands that are safe to paste, `install.sh` without rights
- The whole program: every command of an agent, hostile names of files and commits
- Late: `sync` during the first reading, a confirmation that counts once, also after a stop by force, the note of a backup

## Not checked

- **Needs a server with systemd and an administrator:** `install`, `upgrade`, `rollback`, `uninstall`, `backup` and `restore` beyond their refusal, and so findings 2 to 6 from start to end. `tools/install-test.py` was not run. It pretends a cut-off upgrade by making one file, and does not test the `rollback` after it
- What the owner's commands do for user number 0. My tests write what `connect` and `confirm` would write
- Anything with a real k3s, a real SSH server or GitHub
- A changed, unsigned or older release. The unit tests for the signature ran as part of `tools/check.sh`, and I added none
- `tools/make-release.sh` and the workflows were not run
- Another user on the socket, the group `rosarium`, a full disk, a power loss
- The minor findings of the earlier reviews, beyond their tests

A hook of the Mac stopped four of my steps until I had stated some facts. One of them would have deleted a cache folder of Python. I left that out.
