# Error codes

Every answer that is not `ok`, and every fault, has a fixed code, a plain cause and what to do next.

## Faults of apps and files

| Code | Meaning | What to do |
|---|---|---|
| `FILE_INVALID` | A file cannot be used, or the cluster refuses what is in it. The whole commit stays out, and the last working one stays in use | Repair the file at the place that the cause names, in a new commit |
| `APP_NOT_HEALTHY` | An app does not work with its new files. Its last working files are back, or it never worked before | Look at `explain APP`, and repair it in a new commit |
| `BELONGS_TO_OTHER` | Something else made the object in the same moment, so Rosarium left it alone | Look at the next comparison. Taking the object over then waits for the owner |
| `REPAIR_STOPPED` | Something keeps changing an object. Rosarium put it back three times in an hour, and now leaves it alone | Find out what changes it. Take the field out of the file or stop the other program, and then use `continue` |
| `WAITING_FOR_OWNER` | A change could lose something, so it waits | Look at `explain NUMBER`, and give the owner the command `sudo rosarium confirm NUMBER` |

## Faults of secrets

| Code | Meaning | What to do |
|---|---|---|
| `KEY_MISSING` | There is no recovery key yet, or the key of this server is missing or damaged | The owner runs `sudo rosarium recovery-key`, or on a new server `sudo rosarium recovery-key --restore` |
| `RECOVERY_KEY_EXISTS` | There is a recovery key already | Nothing. With `--replace`, every secret must be encrypted again |
| `SECRET_CANNOT_BE_OPENED` | An encrypted file was made for another key, was changed, or is cut off. Nothing of its app changes | Put the last good file back from Git. When there is none, make it again with `secret`, which gives a new value |
| `SECRET_NOT_ENCRYPTED` | A secret is in the repository for everyone to read | Make it again with `secret`, with a new value, because Git remembers the old one |

## Faults of the repository

| Code | Meaning | What to do |
|---|---|---|
| `GIT_UNREACHABLE` | New commits cannot be read. The last commit stays in use | Do what the cause says: check the connection, the address or the key for the repository |
| `HISTORY_CHANGED` | The branch no longer contains the last commit, so somebody rewrote it. Nothing new is applied | Find out who did it. The owner can allow the new history |
| `COMMIT_MISSING` | An app went back to a commit that is no longer in the repository. Nothing of that app changes | Use `continue`, which tries the newest files again |
| `COPY_DAMAGED` | Rosarium's copy of the repository cannot be read | Nothing. Rosarium fetches it again |

## Faults of the cluster and the server

| Code | Meaning | What to do |
|---|---|---|
| `NOT_SET_UP` | No repository or no cluster was chosen yet | The owner runs the command in `next` |
| `STARTING` | Rosarium has just started and has not compared the cluster yet, or it reads a repository for the first time | Ask again in a few seconds. A large repository takes some minutes |
| `CLUSTER_UNREACHABLE` | The cluster does not answer or has a fault, so nothing can be applied | Check that the cluster runs |
| `CLUSTER_NOT_SUITABLE` | `connect` cannot use this cluster or this configuration | Do what the cause says. It needs an address, an authority and a token |
| `DATA_UNREADABLE` | A file in the data folder cannot be read or changed | The owner checks the folder and the free space |
| `DATA_DAMAGED` | One of Rosarium's own files is damaged | `doctor --repair` puts it aside, and the preview says what that means |
| `CHANGE_CUT_OFF` | An upgrade, rollback or restore did not end, for example because the power failed. `doctor` can also show this for a moment while one runs | The owner runs the command in `next` |
| `SERVER_NOT_RUNNING` | Nothing answers on the socket | The owner starts Rosarium |
| `CANNOT_LISTEN` | The socket cannot be made | The owner checks that Rosarium runs as its system service |
| `STORE_IN_USE` | Another Rosarium uses the same data folder | The owner stops the other one |

## Refused requests

| Code | Meaning | What to do |
|---|---|---|
| `APPROVAL_NEEDED` | Only the owner can do this | Give the owner the exact command in `next`. An agent never runs it itself |
| `CHANGES_PAUSED` | The emergency stop is on | The owner runs `sudo rosarium resume` |
| `CHANGE_LIMIT_REACHED` | There were too many changes in the last hour | Wait until the time in `until`, or the owner runs `sudo rosarium limit NUMBER` |
| `CHANGES_NOT_SAFE` | The log of changes cannot be read or written, so nothing was changed | Check the data folder and the free space |
| `PREVIEW_OUTDATED` | The change would do something else than the preview that was confirmed | Read the new preview, and confirm that one |
| `NOT_FOUND` | There is no app, commit or waiting change with this name or number. A changed commit or cluster gives a waiting change a new number | Look at `status` or `apps` |
| `NOT_ALLOWED` | This user may not open the socket | The owner adds the user to the group `rosarium` |
| `TOO_MANY_CALLS` | One user has too many programs that ask at the same time | Try again in a few seconds |
| `WRONG_USE` | The command or its options are not as expected | Use the form that `cause` shows |
| `UNKNOWN_COMMAND` | This command or tool does not exist | Look at `cause` for the ones that do |
| `REPORT_NOT_SAVED` | The report cannot be written into the current folder | Run `report` in a folder where this user can write |

## Installing and upgrading

| Code | Meaning | What to do |
|---|---|---|
| `INSTALL_FAILED` | Rosarium could not be installed, and what was begun was removed again | Look at `cause`, and at the log with the command in `next` |
| `NOT_INSTALLED` | Rosarium is not a service on this server | The owner installs it |
| `RELEASE_INVALID` | The file is not a release for this server, is older, or was changed | Download it again. Never install a file that this code refuses |
| `UPGRADE_FAILED` | The new version was not healthy, and the version before runs again | Use `report`, and stay on the version that works |
| `NO_VERSION_BEFORE` | There is no earlier version to go back to | Nothing. An upgrade keeps the version before it |
| `BACKUP_FAILED` | The backup could not be made or put back | Look at `cause`. After a failed `restore`, everything is as before |
| `UNINSTALL_FAILED` | A part could not be removed | Repair what `cause` says, and run the command again |

## In the terminal interface

| Code | Meaning | What to do |
|---|---|---|
| `NO_TERMINAL` | `ui` was started without a terminal | Use `status` and the other commands |
| `NO_ANSWER` | The answer of the running Rosarium cannot be read | Check that the program and the service have the same version |
| `RESULT_NOT_KNOWN` | The screen was closed before the answer to a change came | Look at `status` to see whether it happened |
