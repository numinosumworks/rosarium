# Review of steps 3 to 6

29 December 2026. By an agent that did not write the code. Reviewed at commit `4263c62` with Blood 0.0.26, on the owner's Mac, with the pretend cluster only.

**Result: ten serious faults.** The worst are ways to make a StatefulSet smaller, and so delete its volumes, without a question to the owner. One of them needs only the tools of an agent. No test made a secret value appear in an answer, the log, a report or a file, and no agent could confirm, resume, or change the source.

"Serious" follows the assignment: data can be lost, something foreign is touched, a secret leaks, the result differs from the files, or a rule is broken.

## Findings

The tests are in `tools/review-step-3-6.py`. Each finding was seen to fail, except where the last column says "read".

| Nr | Severity | Place | What goes wrong | Test |
|---|---|---|---|---|
| 1 | Serious | `src/act.blood:85`, `src/round.blood:155-160` | A confirmation stays valid as long as the commit is the same, and can be used again. Example: the owner confirms that StatefulSet `db` goes from 3 copies to 1 and loses the volumes of the others. Later an agent calls `hold` for the older commit, which brings back 3 copies with new data, and then `continue`. The set becomes smaller again without a question, and those volumes are deleted. The number of the object, the commit and the difference are the same as before | `late: a confirmed smaller set is asked again…` |
| 2 | Serious | `src/risk.blood:39-42`, `src/plan.blood:263` | The decision reads the differences after they were hidden. Example: a StatefulSet in an `.age` file goes from 3 copies to 1 and deletes volumes. The difference only says `spec`, `hidden`, so nothing waits. The same code decides about the reclaim policy of a PersistentVolume in an `.age` file (read, not run) | `late: a set in an encrypted file…` |
| 3 | Serious | `src/risk.blood:39`, `src/value.blood:200` | Only the first 40 differences of an object are kept, and the decision looks at no others. Example: a commit changes 45 annotations of the set and its copies from 3 to 1. `spec.replicas` is not in the list, so nothing waits | `late: … behind 45 other differences` |
| 4 | Serious | `src/risk.blood:38` | Whether a smaller set deletes volumes is read from the file, not from the cluster. Example: another program set `whenScaled: Delete`, and the file does not name that field. A commit goes from 3 copies to 1, and nothing waits. The plan says that the cluster decides, not the text | `late: … another program chose…` |
| 5 | Serious | `src/round.blood:376`, `388-392` | An app whose change still waits counts as working with the new files, although they never ran. Example: a commit makes `db` smaller and gives it a broken image. It waits, the old version stays healthy, and the new files are saved as good. The owner confirms, the app breaks, and it never goes back: "It worked with these files before". The older good version is forgotten | `late: a change that waited goes back…` |
| 6 | Serious | `src/round.blood:61`, `251`, `273` | An app that failed is tried again without end. Example: a commit moves ConfigMap `moved` from app `a` to app `b`, and `a` breaks. With the old files of `a`, the object is in both apps, so the commit is refused. Rosarium takes the last commit that worked, and forgets that `a` failed. The next round applies the broken version again. With a patience of 4 seconds, that happened 5 times in 25 seconds | `late: an app that went back is not tried again…` |
| 7 | Serious | `src/round.blood:180`, `src/act.blood:84` | The commit in `accepted` is never removed. Example: the owner accepts a new history that ends in commit B. The branch goes on to C. Somebody then resets the branch to B. Rosarium follows it without `HISTORY_CHANGED`. A confirmation must count once | `late: an accepted history…` |
| 8 | Serious | `src/round.blood:112-115`, `src/plan.blood:109`, `src/value.blood:190` and `255` | A confirmation for taking over an object does not see every change of it, because it stands for the text that is shown. That text hides the values of secrets and ends after 160 characters. Example: the owner looks at the take-over of the Secret `theirs`, its password changes, and the owner's confirmation still replaces it | `late: a confirmed take-over…` (two tests) |
| 9 | Serious | `src/object.blood:28`, used in `src/git.blood:146` | A link or a submodule in the place of an app folder is left out before the check for links. The plan says that links in `apps/` make a commit invalid. Example: `apps/site` becomes a link. Its objects are deleted, and nothing is reported. Data and more than five objects still wait | `a link instead of an app folder…`, `a submodule instead of an app…` |
| 10 | Serious | `src/risk.blood:20-21` | Taking over a StatefulSet waits, but does not say that data is lost. Example: a foreign set with 3 copies deletes volumes, and the file has 1 copy. The owner sees "spec.replicas from 3 to 1", and the list of what is lost is empty. The design says that `confirm` shows exactly what is lost | `late: taking over a set…` |
| 11 | Minor | `src/cluster.blood:49`, `src/risk.blood:130` | While a namespace waits to be deleted, one extension of the cluster that answers 503 stops every change, with the cause "The cluster is busy or starting". Example: k3s brings metrics-server, which can be away for a while. Nothing is lost | `late: a broken extension…` |
| 12 | Minor | `src/round.blood:350` | The limit of three times an hour only works after a round in which everything could be done. Example: an object of an older commit is stuck because of a finalizer, and a new commit arrives. Another program that keeps changing a ConfigMap is then put back without end, and `REPAIR_STOPPED` never comes | `late: another program is left alone…` |
| 13 | Minor | `src/round.blood:194-201`, `254` | The history was rewritten, the owner has not answered, and the copy is lost. The old commit can then not be fetched any more. Every round deletes the copy and fetches everything again, and changes by hand are not put back. It ends when the owner accepts the new history | `late: a damaged copy…` |
| 14 | Minor | `src/object.blood:30` | A file that is renamed to `all.YAML` no longer counts, without a word. An app with no more than five objects and no data is then deleted | `late: a file that ends in .YAML…` |
| 15 | Minor | `src/act.blood:208` | `secret` accepts the name `-x`, which the cluster refuses later. From reading, `Login` passes too, although the message says small letters | ``odd words for the tool `secret` ``… |
| 16 | Minor | `src/look.blood:232`, `src/act.blood:178` | When the private key is missing but the recovery key exists, `doctor` also offers `sudo rosarium recovery-key`. That command refuses, and offers `--replace`, after which old secrets still do not open. The right step is `--restore`, which `status` names | Read, not run |

Findings 1 to 4 have the same root: the decision uses what is shown to people. It should compare the number of copies and the setting of the object in the cluster with the answer of the preview, before anything is hidden or shortened. A confirmation could be removed once it was used.

## Does the pretend cluster hide faults?

What follows is from general knowledge of Kubernetes, not from a run with k3s.

- **Volumes of a StatefulSet:** it keeps none, so no test in the repository can see that they are deleted. My tests look at the number of copies.
- **Values that the cluster fills in:** it fills in none, such as `replicas: 1` or the policy `Retain`. This makes one of my tests fail where a real cluster would probably pass, see below.
- **Extensions:** all of them always answer. This hides finding 11.
- **Finalizers:** it only has them when a test adds them. This hides finding 12. A real claim always has one.
- **Pods:** it makes none, and it ignores `labelSelector`. The reasons in `src/health.blood:65-93` are never tried with it.
- **Time:** programs are healthy at once, so a slow start is never seen.

### One suspicion that needs a real k3s

k3s has its own type `HelmChart` (`helm.cattle.io`). As far as I know, deleting such an object uninstalls the chart, also with its claims, and those claims do not name the object as their owner. `src/risk.blood:51-69` would then let the delete through without a question. Other operators can behave in the same way.

## Tests and results

66 of 84 passed in the last run: 44 of 47 in group A, 22 of 23 in group B, and 0 of 14 that were added after reading.

**Order of work:** groups A and B were committed as `8dcba38` before a command showed anything of `src/`. The tests that start with `late` came from reading the code, and each was written to show one suspicion. Before that I had read `tools/fake_cluster.py` and the first 330 lines of `tools/follow-test.py` and `tools/agent-test.py`, which is more than their heads, so some tests look like those of the author.

After the first run I corrected tests that were wrong themselves:

| Test | What was wrong with it |
|---|---|
| All of group B | They started `rosarium serve`, which does not write `view.json`. They now start `follow`, which runs the same server. I changed this before the first run |
| Connections that say nothing | It expected an answer at once, but one user has 28 places. It now waits up to 25 seconds. Also changed before the first run |
| The owner's commands refuse | `resume` takes no `--confirm`, and `limit 1000` is above the highest number. Both were refused as `WRONG_USE` |
| A preview after the effects changed | It used the name `y`, which means true in YAML |
| An encrypted file that is not valid | It put the secret value in `kind`, and Rosarium shows the kind. Names and kinds in an encrypted file are shown, only values are not |
| The files of the program are closed | It wanted mode 0600 for every file. The folder has mode 0700, so it now looks only at the four files with a key, a token or the owner's choices |
| Odd words for `secret` | It stopped at the first one. It now tries all |

### Failed

- The 14 tests with `late`: findings 1 to 8 and 10 to 14
- A link, and a submodule, instead of an app folder: finding 9
- Odd words for the tool `secret`: finding 15
- **A smaller set waits when the same commit removes the setting:** probably no fault of the product. Without the setting, a real cluster should answer with `Retain`, which `src/risk.blood:41` sees. The pretend cluster removes the whole field, which that line does not see

### Passed, group A

- an empty repository waits, also with few objects
- a folder `apps` with only an empty file waits
- app folders that are there but hold no objects wait
- six objects of two apps in one commit wait
- six objects that move to another namespace wait
- a claim that is dropped from a list of objects waits
- a claim that becomes another kind with the same name waits
- a claim that moves to another app and gets another name waits
- a claim whose fixed field changes is not made again
- a set of programs that deletes volumes is not made again for a fixed field
- a volume waits
- a resource type waits
- a smaller set waits when the same commit makes it delete volumes
- a set without a number of copies becomes one copy, and waits
- a set that is made zero waits
- deletes in several commits that arrive together count together
- deletes in several commits during the emergency stop count together
- six deletes that wait do not go through one by one with later commits
- the rest of the commit continues while something waits
- going back does not delete a claim that the failed commit made
- `hold` to a commit before a claim does not delete it
- a rewritten branch waits, and an answer counts only for that commit
- a branch that is gone deletes nothing and is reported
- a branch that starts again without history and files waits
- a confirmation is not used again for a claim that was made again
- a confirmation does not count after another commit
- a confirmation does not count when the claim was replaced
- a confirmation for a namespace does not count when new data is in it
- an object of somebody else waits, also with our label, and stays when the file goes
- a confirmed take-over does not count when the object was changed since
- hostile file names do nothing, and their objects are applied or reported
- files with other names for YAML are not left out without a word
- a link instead of a file deletes nothing
- a link instead of `apps` deletes nothing
- a submodule instead of `apps` deletes nothing and is not fetched
- filters, hooks and settings in the repository do not run
- an address or branch cannot start a program
- an app that went back stays there when another app changes
- stopped by force at each write, the state is that of the commit
- stopped by force at each write while an app goes back, it goes back
- stopped by force between two confirmed deletes, nothing else is deleted
- the emergency stop counts between two changes of one commit
- a confirmed delete does not happen during the emergency stop
- one broken file stops the whole commit, also its deletes

### Passed, group B

- crafted lines never confirm, resume, follow or connect
- the owner's commands refuse without sudo and name the command
- MCP cannot do what belongs to the owner, also with odd calls
- a preview counts once, and only for the same thing
- a used preview does not work again
- a preview does not count after the effects changed
- the limit of ten changes holds for many at once and after a restart, and pause always works
- `hold` takes only a commit that worked, and nothing that git could read as an option
- an agent that holds an old commit cannot delete data with it
- a secret value is nowhere after it was applied, changed by hand and changed in Git
- a value in an encrypted ConfigMap or program does not appear in a difference
- an error of the cluster that repeats a secret is not shown
- an encrypted file that is not valid does not show its text
- a damaged `.age` file never deletes the secret that is there, and is reported
- a missing private key is reported, deletes nothing and leaves other apps working
- no secret is encrypted before there is a recovery key
- the recovery key alone opens a file of the tool `secret` on a new server
- a password in a plain file is hidden in a difference, and `doctor` warns
- the token and the address of the cluster are not in answers and reports
- text from Git and the cluster cannot control the terminal
- connections that say nothing stop neither the tools nor the work
- the socket and the files of the program are closed for others

## Not checked

- Anything with a real k3s, a real SSH server or GitHub
- What the owner's commands do for user number 0. They were only tested as far as they refuse. The tests write the owner's answer into `wishes.json`, in the same form as `src/act.blood:77-91`. Needs a server: `confirm`, `resume`, `limit`, `follow` with the key of a server, `connect`, `recovery-key` with `--restore` and `--replace`, and `secret --ask` in a terminal
- The official `age` tests and the original `age` program. Neither is on this Mac. I read `src/age.blood` and saw no fault, and eleven files that were damaged or not for this key were refused
- `tools/follow-test.py` and `tools/agent-test.py` were not run, because they use other ports than the one allowed for this review. So the 100 stops by force were not repeated. Mine stop it at each of the first writes of a commit
- `blood check`, `blood lint`, `blood test` and `tools/check.sh`. I only built the three programs
- A repository of 1 GB, a full disk, a power loss, a clock that jumps, and memory use
- Another user on the socket, and the group `rosarium`
- The text of the shared rules (S1 to S7 and others). I used them as this repository describes them
- `src/screen.blood` and `src/ui.blood`, which belong to step 7
