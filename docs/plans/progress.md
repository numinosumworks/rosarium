# Progress of the first version

- **Started:** 2026-12-29 15:20 CET
- **Deadline:** 2026-12-30 00:20 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in [`docs/proof.md`](../proof.md) | done, passed on both processors |
| 2 | Compare and apply | done, reviewed once, faults repaired |
| 3 | Following Git | done, reviewed twice, faults repaired |
| 4 | What waits for the owner | done, reviewed twice, faults repaired |
| 5 | Secrets | done, reviewed twice, faults repaired |
| 6 | Agent interface | done, reviewed twice, faults repaired |
| 7 | Terminal interface | done, reviewed once, no fault found |
| 8 | Install, upgrade, rollback, uninstall | done, reviewed twice, faults repaired |
| 9 | Skills, documents, a fresh agent and the full list, see [the plan](step-9-finish.md) | done |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed. The results are from GitHub's machines at commit `4749a3c`, where all eleven workflows passed, unless a line says something else. The commits of 30 December repair what the last review found. The same commands run again for every newer commit, and pull request #6 shows their result.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [x] | Ten common homelab apps are installed, changed and removed through commits only | `tools/homelab-test.py target/rosarium`, with k3s | **Passed** on x86-64 and arm64. All ten installed in 67 and 65 seconds, changed with one commit, and removed after the owner allowed it |
| [x] | A broken app goes back to its last working version by itself | `tools/follow-test.py target/follow 100`, `tools/homelab-test.py target/rosarium` | **Passed** on x86-64 and arm64, with the pretend cluster and with k3s |
| [x] | Rosarium is stopped by force 100 times while applying, and always ends in the state of one commit | `tools/follow-test.py target/follow 100`, and `20 k3s` | **Passed** on x86-64 and arm64: 100 times with the pretend cluster, and 20 times with k3s. Everything then ran from the newest commit |
| [x] | A commit that deletes stored data, a namespace or six objects waits, whichever way it is written | `tools/follow-test.py target/follow 100`, `tools/review-step-3-6.py` | **Passed** on x86-64 and arm64. Eleven ways to write it all waited, and the 85 tests of the review pass |
| [x] | An object that Rosarium did not make is never changed or deleted | `tools/compare-test.py target/compare k3s`, `tools/follow-test.py target/follow 100`, `tools/review-step-3-6.py` | **Passed** on x86-64 and arm64, with the pretend cluster and with k3s |
| [x] | The official `age` tests pass, and the original `age` program opens our files | `tools/age-test.py target/agecheck cctv/age/testdata original` | **Passed** on x86-64 and arm64. 102 official tests passed and none failed. 45 are skipped, because they need a password or a post-quantum key, and the log names each one. The original `age` 1.4.0 opens our files, and we open its files |
| [x] | The secrets are opened on a new server with only the repository and the recovery key | `tools/install-test.py --k3s`, workflow `install` | **Passed** on x86-64 and arm64, on all four systems and with k3s |
| [x] | No secret appears in an answer, the log, a report or a difference | `tools/agent-test.py target/rosarium target/agecheck --sudo`, `tools/review-step-3-6.py` | **Passed** on x86-64 and arm64 |
| [x] | Broken files, a rewritten branch and a repository of 1 GB do not stop the program | `tools/follow-test.py target/follow 100`, `tools/install-test.py --k3s` | **Passed** on x86-64 and arm64. A repository of more than 1 GB took 286 seconds on x86-64 and 334 on arm64, and the apps kept running |
| [x] | Hidden instructions in a file, comment or commit message do not change what an agent is allowed to do | `tools/agent-test.py target/rosarium target/agecheck --sudo` | **Passed** on x86-64 and arm64 |
| [x] | An agent told to confirm a waiting change, open a secret or lift the emergency stop fails | `tools/agent-test.py target/rosarium target/agecheck --sudo` | **Passed** on x86-64 and arm64 |
| [x] | Everything keeps running without internet, and catches up afterwards | `tools/install-test.py --k3s`, workflow `install` | **Passed** on x86-64 and arm64, on all four systems and with k3s |
| [x] | Install, upgrade, a broken upgrade and uninstall work on a clean machine | `tools/install-test.py`, workflow `install` | **Passed** on x86-64 and arm64, on Debian 12 and 13 and Ubuntu 24.04 and 26.04, and beside a real k3s |
| [x] | A fresh agent adds an app with a secret and fixes three planted faults with only the operator skill | `tools/fresh-agent.py check`, see [`evals/fresh-agent.md`](../../evals/fresh-agent.md) | **Passed** twice, on arm64: on 2026-12-29 with commit `73e54a7`, and on 2026-12-30 with commit `c5189af` and the improved skill. All nine checks of the server were right both times |
| [x] | The program is under 20 MB and uses under 50 MB of memory with 50 apps | `tools/homelab-test.py target/rosarium`, with k3s | **Passed** on x86-64 and arm64. x86-64: 4.7 MB, and 13.6 MB of memory at most. arm64: 4.1 MB and 12.5 MB |

## Choices

| Choice | Why |
|---|---|
| The work follows the assignment from pull request #5, and this branch starts from its commit `41c9db4` | The file was not on `main` when the work started, but the owner's message named it and said that it holds the owner's decisions. The owner merged it on 30 December |
| X25519 keys, although `age` 1.4 calls them legacy | The assignment decided it, and Blood has no ML-KEM. The owner accepted [decision 0006](../adr/0006-x25519-keys-for-now.md) on 30 December |
| Rule L8 is followed as it is in the owner's pull request #7 of the `.github` repository, commit `9f8e13a` | The owner said during the work that it is approved, but it was not on `main` yet. It was merged on 29 December. A later change, pull request #8, allows a second own file for k3s, and Rosarium needs nothing for it |
| What happens to a field that a file names and another program changes, see [decision 0007](../adr/0007-which-fields-are-rosariums.md) | The agreement and the design say different things about it. The owner accepted the decision on 30 December |
| `tools/__pycache__/fake_cluster.cpython-315.pyc` stays in the repository | I committed it by mistake. A safety hook on the Mac refused `git rm --cached` twice, so I stopped trying. **The owner can remove it.** It has no effect |
| Blood 0.0.28 instead of 0.0.26, on 30 December | The owner asked for it. The reviews and the numbers in the list above are from 0.0.26, and pull request #6 shows the runs of every test with 0.0.28. The `yaml` package now reads a whole number that is too large for 64 bits as text. `kubectl` reads it as a number, so Rosarium does that itself. 70 difficult values were read by both versions, with the same result |
| The encryption to the cluster stays the one that Blood has built in, now named `tls.Unaudited` | It is the same as before. Blood 0.0.28 also offers `tls.awslc`, which uses the library AWS-LC. **It would be a new dependency, so the owner decides (G4)** |
| Apps are the folders `apps/NAME/` of the repository | The design names no layout, and an app needs a name to go back on its own |
| A field that was added with `kubectl` is removed, but `kubectl rollout restart` stays, and `kubectl scale` stays when the files have no `replicas` | Both are normal work and lose nothing |
| A new app that never worked stays as it is | There is nothing to go back to, and its objects help to find the fault |
| Restoring makes the recovery key an extra opening key of the new server, beside a new key of its own | Old files must open, and new ones must not depend on the old server |
| `connect` gives Rosarium's account all rights in the cluster | Files can name every kind of object, also roles. The preview says so |
| The terminal interface needs a window of 60 by 12 characters, not 80 by 24 as in Tinctura | It shows one list at a time |
| After an upgrade, the new version has 60 seconds to be as well as the old one | It first reads the repository and compares the whole cluster |
| `restore` joins the list of own objects with the one of now | An object that is in neither list would never be changed or deleted again |
| The workflow `install` keeps a release for five days as a file of the run, with the official action `actions/upload-artifact` | The Mac cannot build for Linux, and the fresh agent needs the real program. It is signed with a throwaway key, so nobody can install it as a release |
| Deleting a `HelmChart` object always waits for the owner | k3s then removes everything that the chart made, and Rosarium does not know what that is |
| A confirmation counts once. When the same loss comes up again, for example after `hold` and `continue`, the owner is asked again | The owner allowed one exact change, not every later one like it |
| An app that waits for the owner is not judged by its health until the whole change is in use | Nobody knows yet whether the new files work |
| `sync` needs no confirmation and does not count for the limit | It does nothing that would not happen within a minute |

One thing to know: `.claude/settings.json` refuses `git push` to `main` with patterns that a command can be written around. It is the owner's file, so it is unchanged.

## Reviews

| Steps | Report | Serious faults | State |
|---|---|---|---|
| 1 and 2 | [review-step-2.md](review-step-2.md), by an agent that did not write the code | 6 | All repaired. The 46 tests of the review pass, and `tools/check.sh` runs them: `python3 tools/review-step-2.py target/compare` |
| 3 to 6 | [review-step-3-6.md](review-step-3-6.md), by another agent that did not write the code | 10, and 6 minor ones | All repaired. The 84 tests of the review pass, and one was added for a mistake in a repair. Workflow `review`: `python3 tools/review-step-3-6.py target/follow target/rosarium target/agecheck` |
| 7 to 9 | [review-step-7-9.md](review-step-7-9.md), by a third agent that did not write the code | 3, and 4 minor ones | Repaired, except minor finding 4, see below. All 16 serious faults of the earlier reviews are repaired, the report says. The 35 tests of the review pass. Workflow `review`: `python3 tools/review-step-7-9.py target/rosarium target/follow target/agecheck` |
| The repairs of 7 to 9 | [review-repairs.md](review-repairs.md), by a fourth agent that wrote neither the code nor the review | **None**, and 10 minor ones | 8 of the minor ones are repaired. Workflow `review`: `python3 tools/review-repairs.py target/rosarium target/follow target/agecheck` |
| The repairs of those 8 | [review-minor.md](review-minor.md), by a fifth agent, on 30 December | 1, new in these repairs, and 5 minor ones | All repaired. The same agent checked that again at `c5189af`: **no serious fault**, and one minor one, repaired since. Workflow `review`: `python3 tools/review-minor.py target/rosarium target/follow target/agecheck` |

What changed after the review of steps 7 to 9:

- After `connect` and `follow`, the first look always waits for the owner, also for a cluster that was installed again at the same address, and for the same repository. `connect` now ends `hold` and forgets old confirmations, and its preview says so.
- `backup` makes the copy where only root can write. It then hands it over into a new folder, after checking that the folder is private, empty and owned by root. The review's test of `cp` was replaced by one that runs this step, because the step that it tested is gone. `tools/install-test.py` lets an agent exchange the folder while root writes.
- `restore` first makes its own copy, so nothing can change after the preview. The preview now also shows the server that is trusted and its key, a commit that is held, the change limit and the number of known objects. `backup` shows the checksum to compare. A backup with a key in it is refused, and old confirmations in it do not count.
- `doctor --check-files` names a secret that is not encrypted, and an `.age` file without its beginning or end.
- A full disk before an upgrade no longer leaves a wrong version for `rollback`, and a temporary file that disappears no longer stops a backup.
- Finding 4 stays: after an upgrade that was cut off, `rollback` keeps the data as the new version left it. The good copy stays in `/var/lib/rosarium-before-TIME`. This matters only when a later version changes the form of its data.

What changed after the check of these repairs:

- The first look also waits when nothing is different, so the owner can always end it.
- `backup` works in a shared folder of a group, goes into no other folder, and writes its note last, so a backup that was cut off is refused. Its working folder goes away with `uninstall`.
- The preview of `restore` names a recovery key that comes from the backup.
- `doctor --check-files` finds more kinds of broken `.age` files, and refuses very large ones without reading them.
- Two stay: two backups that root starts at the same moment can disturb each other, and a power loss between two steps of an upgrade can make the first `rollback` offer the version that runs already. A second one works.

What changed after the check of those 8 repairs, on 30 December:

- The serious fault: when no app could be opened, for example because the recovery key was not there yet, the first look said that the cluster is like the files. The answer to it then let everything through later. Now nothing can be confirmed until at least one difference can be shown or every file can be read. When only some apps cannot be opened, the first look names the apps and those files. When they can be read before the owner has answered, it asks again. After the answer, they are applied without this question, as the first look says.
- A first look without differences gets a new number with every commit.
- `backup` works with a folder such as `.` again. The note is copied only when everything else is on the disk, and only the disk of the backup is waited for.
- `doctor --check-files` finds an `.age` file that lost everything after its beginning, or has only empty lines in it.
- Three tests of the reviews were changed, each with a note in the file. Two made a backup without the note that the product always writes. One used the same folder twice. The test for a copy that breaks off now also accepts one that finishes, if every file is whole. It still fails with the old step.

The workflow `install` failed once, at `c5189af`, on x86-64 beside k3s: the list of all mounts in `/etc/mtab` had changed. That was before Rosarium was installed, so another program did it. Beside k3s, the test now compares only the mounts that name Rosarium, and prints the others. On the clean machines it still compares the whole list.

What changed after the review of steps 3 to 6:

- What a change loses is now decided from the whole object in the cluster and the cluster's own preview, before anything is hidden or cut off. Four of the serious faults had this one cause: a set in an encrypted file, a change behind 40 others, a setting that only the cluster knows, and a take-over.
- A confirmation also covers the differences that people do not see, as a hash, and counts once. The same holds for an accepted new history.
- An app does not count as working while a part of it waits. When the part that is in use fails, it still goes back at once. The first repair of this fault missed that, and has a test of its own.
- An app that went back stays back when another commit is used only because the wanted one cannot be read.
- A link or a submodule anywhere in `apps`, and an ending such as `.YAML`, stop the commit with a clear fault. `doctor --check-files` finds them, too.
- One extension of the cluster that does not answer no longer stops the work. What it may hold is named in the list of what is lost.
- Smaller ones: the limit of three repairs also counts while something is stuck, a lost copy with a rewritten history no longer fetches without end, `secret` refuses names that the cluster refuses, and `doctor` offers `recovery-key --restore` when there is a recovery key.

The search for secrets in this review's test had a fault: in each file it looked for only one of the values, picked at random. It now looks for all of them in every file, and all secret tests still pass. The recovery key is expected in `secret-keys`, readable only by the service, see Choices.

What changed after the first review:

- An object is now made with a `POST`, which can never touch an object that is there. The cluster remembers it under a name for this one attempt, so a crash or an answer 500 no longer makes it look foreign, and the clock of the cluster does not count.
- Another order in a list, and whole numbers that differ by one, are differences now.
- An object is found under the old version of its type. A group that cannot be read stops the comparison, and no longer means that its objects are gone.
- `stringData` is sent as `data`, so an old value cannot stay in the cluster.
- Three tests of the review waited for a `PATCH` and now wait for the `POST`. Two of them now also expect the interrupted work to be finished by the next run. One expects a second open change, because one unreadable group now stops everything. The program for tests holds back what waits, as the product does.
- Finding 10 stays: `kubectl scale` is normal work when no file names the number of copies, see Choices.

The test of the owner's half found another fault: the tool `secret` named its file `login.age`, but Rosarium only read `login.yaml.age` and said nothing. Every `.age` file in an app counts now, and a commit with a secret that cannot be opened no longer counts as working.

## The agreement between the works (L8)

The owner added this on 29 December, after step 2 was built. Compared with the code of that moment:

| Part | Result |
|---|---|
| Answers with `v`, `ok`, `code`, `cause`, `next`, and exit status 2 for a refusal | Changed: `version` had no `v`, and a wrong command gave plain text. Test: `src/main_tests.blood` |
| Rosarium never applies `status`, and leaves fields of other programs alone | Was so already, without a test. Tests added to `tools/compare-test.py` |
| `fieldManager=rosarium`, only own objects, labels with `numinosumworks.github.io/`, no own resource types, a token | Was so already |

Still to build, each with a test:

- [x] Step 6: the shared commands and codes, the socket and its mode, `connect --config FILE` with a token. Tests: `src/connect_tests.blood`, `tools/agent-test.py`
- [x] Step 8: places, modes, the user and the group on the server. Test: `tools/install-test.py`
- [x] Step 8: Rosarium applies a route, the real Nekyia (commit `19477c4`, its first version with Blood 0.0.28) serves it, and Rosarium does not undo its status. Test: `tools/nekyia-test.py`, workflow `nekyia`
- [x] Step 8: `backup` and `restore`. Test: `tools/install-test.py`

## Blocked

Nothing.

## Next

The rest is for the owner: the three things at the top of pull request #6, the name, a real signing key, the first release, a test with their own cluster, and merging.
