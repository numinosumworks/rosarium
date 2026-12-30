# Review of steps 1 and 2

29 December 2026. By an agent that did not write the code. Reviewed at commit `7112a39` with Blood 0.0.26, on the owner's Mac, with the pretend cluster only.

**Result: six serious faults.** Most need a rare moment. The first one does not: a changed order of init containers is never applied, and nobody is told. No secret value leaked in any test that copies what a real cluster does.

"Serious" follows the assignment: data can be lost, something foreign is touched, a secret leaks, the result differs from the files, or a rule is broken.

## Findings

The tests are in `tools/review-step-2.py`. All of these were seen to fail, except where the last column says "read".

| Nr | Severity | Place | What goes wrong | Test |
|---|---|---|---|---|
| 1 | Serious | `src/value.blood:196-201`, used in `src/plan.blood:227-229` | Lists whose members have names are compared by name only, so another order is no difference. Example: a commit moves the init container `migrate` before `backup`. The preview of the cluster has the new order, but Rosarium finds nothing to change and never applies it. The same comparison is used for `env`, where a variable can only use earlier ones | `late: another order of the init containers…` |
| 2 | Serious | `src/plan.blood:278-283` | Making an object is an apply that also works on an object that exists. Example: after the preview, somebody makes ConfigMap `site` with `b: theirs`. There is no conflict, so the cluster answers 200. Rosarium has then added `a: one` and its label to the foreign object, and only afterwards says `BELONGS_TO_OTHER` | `late: somebody makes an object without a conflict…` |
| 3 | Serious | `src/plan.blood:279-282` | Every answer except 201 counts as "nothing was made", and the object leaves the own list. Example: the cluster makes it, but answers 500 with `etcdserver: request timed out`. Rosarium then sees its own object as foreign. It waits for the owner, or stays for ever when the file is removed | `late: an object that was made, with the answer 500…` |
| 4 | Serious | `src/plan.blood:199-202`, `279-283` and `319` | An object that uses a new version of its type counts as new, without a look at the cluster. Example: one commit adds `v2` to the type `Rose`, moves Rose `red` to `v2`, and adds another type `Tulip`. The apply answers 200, because `red` exists. Rosarium says that something else made it and removes its own object from its list | `late: a new version of a type…` |
| 5 | Serious, rare | `src/value.blood:208` | Numbers are compared as floating point. Example: a field changes from 9007199254740993 to 9007199254740992. Rosarium finds no difference and never applies it | `late: a large number that changes by one…` |
| 6 | Serious, rare | `src/plan.blood:159`, with `src/cluster.blood:105-106` | When the old version of a type answers 404 and its group answers an error such as 500, Rosarium takes the kind for gone and forgets the object. With the next save of the list, an object that was removed from the files stays for ever, and nobody is told | `late: a group that cannot be read…` |
| 7 | Minor | `src/plan.blood:79` | After a crash between making an object and writing down its number, the clocks of Rosarium and the cluster are compared, with one second of room. With a cluster clock that is ten seconds behind, Rosarium's own object is shown as a take-over. This errs on the safe side | `late: a cluster whose clock is ten seconds behind…` |
| 8 | Minor | `src/value.blood:95-122` | Some values differ from `kubectl`, against the plan. `y` and `n` stay text instead of true and false, `-0644` is -644 instead of -420, and `1_000` and `0b11` stay text. The expected values come from the source of `sigs.k8s.io/yaml` 1.4.0 | `late: rare values follow kubectl…` |
| 9 | Minor | `src/fields.blood:10` | Only the operation `Update` counts as a change by hand. A field that a person added with `kubectl apply --server-side` stays, against ADR 0007, which is still Proposed | `late: a field that a person added with kubectl apply --server-side…` |
| 10 | Minor | `src/fields.blood:10` | For a similar reason, `kubectl scale` stays when the file names no `replicas`, because it writes through a subresource | Read, not run |
| 11 | Minor | `src/cluster.blood:48`, `src/plan.blood:226` and `247` | An answer 500 or 403 to a preview becomes `FILE_INVALID`. A broken webhook in the cluster would then be blamed on a file | Read, not run |
| 12 | Minor | `src/compare.blood:31-35` | The program for tests follows a link to a file outside the folder. It is not in the product. How the product reads files belongs to step 3 | `a link in the files…` |

### One suspicion that needs a real k3s

**`stringData` in a Secret** may leave old passwords in the cluster. The [Kubernetes documentation](https://kubernetes.io/docs/concepts/configuration/secret/) says that `stringData` "does not work well with server-side apply". Rosarium sends it unchanged. When a password is removed from `stringData` in a file, the old value could stay in `data`. The pretend cluster stores `stringData` as an ordinary field, and `tools/compare-test.py` only uses `data`, so neither would show it. I did not confirm this.

### For the review of steps 3 and 4

`apply_change` (`src/plan.blood:263`) does a `Take` or `Delete` without looking at `waits`. Everything therefore depends on its caller. I did not read the caller in the product. A check inside `apply_change` would be a second lock.

## Does the pretend cluster hide faults?

Yes, in these places:

- **Order of lists:** it keeps the old order. The merge code of Kubernetes (`structured-merge-diff` 6.3.0) takes the order of the applied file. This hides finding 1.
- **Versions of a type:** it stores `v1` and `v2` of one object as two objects. This hides finding 4.
- **`stringData`:** it is never turned into `data`, see the suspicion above.
- **Types of fields:** it checks only a few, so it accepts `stringData: text`.
- **Time:** a namespace and a new type are gone or ready at once, and its clock is always that of Rosarium. This hides finding 7.

My tests for findings 1 and 4 change its answers to do what a real cluster does. That behaviour comes from source code and general knowledge, not from a run with k3s.

## Tests and results

33 of 46 passed. The author's own `tools/compare-test.py` also passed.

**The order of work was not kept completely.** I composed the first 37 tests before I read the code. A hook of the Mac stopped the command that saved them, while the commands that showed `src/` ran at the same time. I then saved the same text and committed it as `92e64e7`. The nine tests that start with `late` came from reading the code.

After the first run, I corrected tests that were wrong themselves:

| Test | What was wrong with it |
|---|---|
| Values follow `kubectl` | It compared the order of names in an object |
| Object of somebody else, manager with the name `rosarium`, object made again, crash before making | They expected the program for tests to hold back a take-over. It applies everything, and waiting is step 4. They now check that a take-over is shown. Two also lacked a namespace |
| Error that repeats a secret | It put the value into the name of a field, and Rosarium showed it. I know of no case where a real cluster does that, so the value is now only in the message |
| Broken file with a secret | It expected Rosarium to refuse `stringData: text`, which only the cluster can know |

### Passed

- Values follow `kubectl`: octal, yes and no, hexadecimal, large numbers
- Quoted values stay text
- Block text keeps its line ends
- Anchors and merge keys give what `kubectl` gives, or are refused
- The same key twice is refused
- An alias bomb and very deep nesting do not hang or crash
- A list of objects in one file is applied completely or refused
- `ownerReferences`, `uid` and the other refused fields stop the whole commit
- The refused fields are also refused inside a list
- Broken files stop the whole commit
- A name cannot lead to another address of the cluster
- The same object twice is refused, also in two apps and without its namespace
- A preview writes nothing
- Objects are made in a safe order, and deleted in the other one
- A resource type and an object of it arrive in one commit
- An object that the preview refuses stops everything
- An object of somebody else is shown as a take-over
- A manager with the name `rosarium` does not make an object ours
- An object that somebody made again is neither changed nor deleted
- An object that is replaced between preview and change stays
- An object that is replaced between preview and delete stays
- An object that somebody makes between preview and making stays, when a value conflicts (without a conflict, see finding 2)
- A broken or missing own list never leads to a delete or a change of others
- Stopped by force at every write, before and after the cluster did it, the next run ends in the state of the commit
- After a crash before making, an object that somebody else made meanwhile stays
- Stopped by force while deleting, the next run finishes it
- Errors of the cluster never make or delete anything
- A failing list of kinds is not taken for a kind that is gone
- An error halfway is told, and the next run repairs it
- A difference says that a secret changed, never its value
- A secret that an annotation repeats does not show up
- An error of the cluster that repeats a secret does not show it
- A broken file with a secret does not show the value

### Failed

- Nine tests with `late`: findings 1 to 9
- A link in the files: finding 12
- Three tests with `step 4`: an empty repository, a removed namespace with a foreign object, and a removed volume claim. The program for tests deletes them without a question. The design builds that waiting in step 4, so this is no fault of step 2. These tests must run again through the real program

## Not checked

- Anything with a real k3s, including findings 1 to 4 and the suspicion about `stringData`
- The rest of `src/`: git, health, risk, round, serve, state, log and secret
- The code in `proof/`. For step 1, I read only `docs/proof.md`, and did not open its run on GitHub
- `blood check`, `blood lint`, `blood test` and the whole `tools/check.sh`. I only built and ran the program for tests
- `tools/follow-test.py` and `tools/real_cluster.py`
- Certificates, redirects and slow answers of the cluster, and a full disk while the own list is saved
- A cluster with many objects, and how much memory it takes
