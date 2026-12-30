# Check of the repairs of the minor findings

30 December 2026. By an agent that wrote neither the code nor an earlier review. Checked: commit `4749a3c`, with Blood 0.0.26, on the owner's Mac, with the pretend cluster only. `src/` has not changed since that commit.

**Result: one serious fault, new in this commit, and five minor ones.** The first look can say that the cluster is like the files when Rosarium could not open the files. The answer to it then allows changes that the owner never saw. Of the eight findings that were to be repaired, 1, 2, 3, 6, 9 and 10 are repaired, and 5 and 8 only partly. The repairs of 1, 2 and 5 each brought at least one of the faults below.

"Serious" follows the assignment: data can be lost, something foreign is touched, a secret leaks, somebody gets more rights, the result differs from the files, or a rule is broken.

## Findings

The tests are in `tools/review-minor.py`.

| Nr | Severity | Place | What goes wrong | Test |
|---|---|---|---|---|
| 1 | **Serious**, new | `src/round.blood:154-160` | The first look counts as "nothing is different" when the list of changes is empty. It is also empty when no app could be compared, because the private key is missing or a secret was made for another key. Example: a new server and an empty cluster, one app in an `.age` file, and `follow` before `recovery-key --restore`. The first look says "changes nothing now, because the cluster is like the files". The owner confirms. When the key comes, the same commit is applied without a question. In the test, the empty cluster got the app | `late: the first look does not say that the cluster is like the files…` fails |
| 2 | Minor, new | `src/backup.blood:18` | `backup` with a folder that does not start with `/` always fails, for example `sudo rosarium backup .` or `sudo rosarium backup backups`. After `cd`, the step looks for `$1` again, now from inside the new folder. The answer says that the place "cannot be written, or it cannot be kept private". Nothing is lost, and the new folder is removed | `late: a backup works with a folder that is given from where the owner is…` fails |
| 3 | Minor, a rest of the old finding 5 | `src/backup.blood:18` | The second `cp` copies everything again, not only the note. It empties and rewrites files that `sync` had just put on the disk, and no `sync` follows. When it breaks off after the note was copied, the note is there and a file is cut off. In the test, `owned.json` had 4096 of 100000 bytes. `restore` checks the note but not whether the files are whole, so only the checksum that the owner wrote down shows it | `late: the second copy of a backup leaves alone…` and `late: a backup that breaks off during the second copy…` fail |
| 4 | Minor, new | `src/round.blood:155-160`, `src/act.blood:89` | Every empty first look of one beginning has the same number and hash, whatever the commit is. `confirm` compares the number, the hash and the lines, but not the commit. So a preview that was shown for one commit also confirms a later one, when that has no differences either. With finding 1, the later commit can hold an app that cannot be opened. The code promises: "When the commit or the cluster changes, a change gets a new number" | `late: the preview of an empty first look gets another number…` fails. That `confirm` then accepts it was read, because it needs user number 0 |
| 5 | Minor, a rest of the old finding 8 | `src/check_files.blood:78` | A binary `.age` file counts as whole when everything after `--- ` is gone. A text file with only empty lines between its beginning and its end counts, too. The program that opens the files refuses both, so only the warning before the commit is missing | `age: a file that was cut inside its beginning…` fails for 2 of 14 cuts, and `late: an encrypted file in the text form with only empty lines…` fails |
| 6 | Minor, new, read only | `src/backup.blood:18`, `src/install.blood:25` | `sync` without a name waits for every file system of the server, and the step has 120 seconds. A slow USB disk or a network disk that hangs can make a good backup fail. The new folder is then removed | Read, not run |

**Why number 1 is serious, and where it ends.** The design names rule S2: the effect is shown before the confirmation. Here the text shown is false. `status` does name the missing key as a fault at the same time. Read in the code: deleting stored data, taking over objects of others, and more than five deletes still wait afterwards. What gets through is making objects, and changing or deleting a few of its own. Before this commit, nothing waited in this case and the first look stayed open, so the owner saw the differences once the key was there. When some apps can be opened and others cannot, the first look was already incomplete before this commit, but did not claim that all is equal. These last three sentences were read, not run.

**A way to repair them, not tried:** for 1, do not offer the empty first look while `r.closed` has entries. For 4, put the commit into its hash. For 2, make the folder absolute before the step. For 3 and 6, copy only the note the second time, and call `sync` only for the new files, before and after the note.

## The earlier findings

| Finding | Repaired? | Why |
|---|---|---|
| 1, no way to end the first look | Yes, with the new faults 1 and 4 | After `follow` and `connect` something waits, the answer ends it, `status` is healthy, and the next merge is enough |
| 2, another private folder | Yes, with the new fault 2 | A link is refused, also when the folder around it is a link. I went through an exchange before each part of the step, by reading, and found no way into a foreign folder: the folder must have the name that Rosarium chose, lie in the folder that was named, and be the one that `cd` entered |
| 3, folder with the setgid bit | Yes | Tested. Nobody else can enter the finished backup |
| 4 | Open on purpose | Not checked |
| 5, the note comes last | Partly, with the new fault 6 | A break during the first `cp` leaves no note. A break during the second can, see fault 3. `docs/plans/progress.md` says that "a backup that was cut off is refused", which is not always true |
| 6, the recovery key in the preview | Yes, as read | The line appears exactly when the file of the backup is used. Links were refused before that |
| 7 | Open on purpose | Not checked |
| 8, cut `.age` files | Partly | The two cases of the review are found. See fault 5 |
| 9, huge `.age` files | Yes | The size is looked at before reading. The limit is the one of the server, 1500000 bytes. 400 MB used less than 100 MB of memory |
| 10, the working folder of `backup` | Yes, as read | `uninstall` removes it, with and without `--with-data` |

## The questions of the task

- **Can the answer count for something the owner did not see?** Yes, for files that could not be opened (1), and for a later commit without differences (4). Not for a commit with differences, a change by hand, another repository with the same commit, a second `follow` or `connect`, or an accepted history. These were tested.
- **`HAND_OVER`:** names of the backup folder with spaces, quotes, line breaks, `*`, `$()` and a leading `-` work. Read, not run: `..` is resolved before the step runs, a full disk makes a `cp` fail and the folder is removed, and a FOLDER whose own name ends with a line break is refused, because the shell cuts it off.
- **`is_whole_age`:** I found no good file that it refuses. Accepted: text form with Windows line ends, without a last line end, and large; binary form with one key, two keys, a password, a body line that is full, and 1 MB. The test makes these files after the description of the format, not with the original program.
- **The new line in `tools/install-test.py`** is right. It proves that the agent exchanged a folder at least once, but not at which moment. Nothing there tests faults 1 to 4.

## Tests and results

| What | Result |
|---|---|
| `tools/review-minor.py` | 15 of 22 pass |
| `tools/review-repairs.py` | 21 of 22 pass. The one that fails needs the original `age` program |
| `tools/review-step-7-9.py`, with port 18793 | 35 of 35 pass |

| Test in `tools/review-minor.py` | Result |
|---|---|
| equal: after follow, the owner can confirm | Pass |
| equal: after connect, the owner can confirm | Pass |
| equal: a commit between preview and answer | Pass |
| equal: a change by hand between preview and answer | Pass |
| equal: another repository with the same commit | Pass |
| equal: a used answer, and a second follow or connect | Pass |
| equal: an accepted history | Pass |
| equal: stopped by force | Pass |
| age: whole files are accepted | Pass |
| age: a file that was cut inside its beginning | **Fails**, a fault, number 5 |
| age: over the limit, and 400 MB | Pass |
| backup: every file arrives, also with the setgid bit | Pass |
| backup: a copy that breaks off has no note | Pass, for the first `cp` |
| backup: odd names | Pass |
| backup: a link | Pass |
| backup: a folder that is not empty or not private | Pass |
| late: the first look when an app cannot be opened | **Fails**, a fault, number 1 |
| late: the number of an empty first look | **Fails**, a fault, number 4 |
| late: a folder given from where the owner is | **Fails**, a fault, number 2 |
| late: the second copy leaves alone what is on the disk | **Fails**, a fault, number 3 |
| late: a break during the second copy | **Fails**, a fault, number 3 |
| late: a text form with only empty lines | **Fails**, a fault, number 5 |

**Order of work:** the first 16 tests were committed as `8319ac6` before a command showed a file of `src/`. `tools/review-repairs.py` and `tools/review-step-7-9.py`, which I read for their helpers, quote small parts of the step of `backup`.

**Tests of mine that were wrong:** in the first run, 12 of 16 passed. Three of the four that failed were wrong tests. Two used a backup folder that was open to all and had files next to `data`, which the product never makes. One tried names that end with a slash, but the product makes the name and it ends with a `Z`. They are corrected and say so.

**Limits of the tests for number 3:** they put a shell function in the place of `sync`. In the last one, the note is made first, so that `cp` takes it first. The product makes it last. Which one `cp` takes first depends on the file system, so I cannot say how often this happens on a real server.

## Not checked

- **Needs user number 0 or systemd:** `backup`, `restore` and `uninstall` from start to end, `confirm`, `follow` and `connect` as commands, the race of the old finding 2, a real power loss and a real full disk. I did not look at runs on GitHub
- The original `age` program, because this Mac does not have it
- A real k3s
- The old findings 4 and 7, and `tools/check.sh`, `tools/review-step-2.py` and `tools/review-step-3-6.py`
- The shared rules themselves. What S2 says was taken from `docs/design.md`

**Refused tool calls:** a hook of the Mac refused five calls and asked for facts each time. I dropped three of them: a first look at two documents, which it refused twice, and a command that also deleted a cache file. For the two new files, I stated the facts and wrote them, as the hook asked.
