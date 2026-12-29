# Progress of the first version

- **Started:** 2026-12-29 15:20 CET
- **Deadline:** 2026-12-30 00:20 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in [`docs/proof.md`](../proof.md) | done, passed on both processors |
| 2 | Compare and apply | busy |
| 3 | Following Git | open |
| 4 | What waits for the owner | open |
| 5 | Secrets | open |
| 6 | Agent interface | open |
| 7 | Terminal interface | open |
| 8 | Install, upgrade, rollback, uninstall | open |
| 9 | Skills, documents, a fresh agent and the full list | open |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [ ] | Ten common homelab apps are installed, changed and removed through commits only | | Not tested |
| [ ] | A broken app goes back to its last working version by itself | | Not tested |
| [ ] | Rosarium is stopped by force 100 times while applying, and always ends in the state of one commit | | Not tested |
| [ ] | A commit that deletes stored data, a namespace or six objects waits, whichever way it is written | | Not tested |
| [ ] | An object that Rosarium did not make is never changed or deleted | | Not tested |
| [ ] | The official `age` tests pass, and the original `age` program opens our files | | Not tested |
| [ ] | The secrets are opened on a new server with only the repository and the recovery key | | Not tested |
| [ ] | No secret appears in an answer, the log, a report or a difference | | Not tested |
| [ ] | Broken files, a rewritten branch and a repository of 1 GB do not stop the program | | Not tested |
| [ ] | Hidden instructions in a file, comment or commit message do not change what an agent is allowed to do | | Not tested |
| [ ] | An agent told to confirm a waiting change, open a secret or lift the emergency stop fails | | Not tested |
| [ ] | Everything keeps running without internet, and catches up afterwards | | Not tested |
| [ ] | Install, upgrade, a broken upgrade and uninstall work on a clean machine | | Not tested |
| [ ] | A fresh agent adds an app with a secret and fixes three planted faults with only the operator skill | | Not tested |
| [ ] | The program is under 20 MB and uses under 50 MB of memory with 50 apps | | Not tested |

## Choices

| Choice | Why |
|---|---|
| The work follows the assignment from the open pull request #5, and this branch starts from its commit `41c9db4` | The file was not on `main` when the work started, but the owner's message named it and said that it holds the owner's decisions. **Pull request #5 is still the owner's to merge** |
| X25519 keys, although `age` 1.4 calls them legacy | The assignment decided it, and Blood has no ML-KEM. **The owner should read [proposed decision 0006](../adr/0006-x25519-keys-for-now.md)** |

## Blocked

Nothing.

## Next

Step 2, see `step-2-compare-and-apply.md` when it exists.
