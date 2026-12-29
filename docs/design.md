# Rosarium design

2026-12-28 · Miguel Martens

Approved by the owner on 29 December 2026. The main choices, and why they were made, are also in the [decision records](adr/README.md).

## Goal

Rosarium makes your home cluster match what your Git repository says. An agent proposes a change in a pull request, you merge it, and Rosarium does the rest.

- **Who it is for:** one person with a small Kubernetes cluster, such as k3s, and an AI agent that does the work.
- **Why it is worth building:** Flux and Argo CD are made for teams and many clusters. Rosarium is one small program for one home, with encrypted passwords and a terminal interface from the start.
- **Success:** the owner merges a pull request on the phone, and a few minutes later the app runs. If it does not, the previous version is back.
- **Failure, even if it works:** a merge deletes stored data without a question, a password can be read in Git, or nobody can see why the cluster differs from Git.

Rosarium is written in Blood and follows the [rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). Rule numbers such as S1 refer to that document. It is not meant for production, teams or large companies.

## What it does

The first version follows one branch of one repository and applies it to one cluster.

| In the first version | Later | Left out |
| --- | --- | --- |
| Plain Kubernetes files, one folder for each app | Helm charts, turned into plain files by `helm` | Several clusters |
| Encrypted secrets in the same repository | Kustomize | Users, teams and their own logins |
| Shows differences, and puts back what was changed by hand | Docker Compose without Kubernetes | Building images |
| Goes back to the last working version by itself | Updating image versions in Git | Gradual releases, such as canary |
| Terminal interface | A read-only web page | Changing the repository |
| Linux, x86-64 and arm64 | Several repositories | Running on Windows or macOS |

## How it works

What is merged is what runs. The merge is the approval, so no second page or code is needed.

```mermaid
flowchart TB
    agent["AI agent<br>Opens a pull request"] --> owner["Owner<br>Reads and merges it"]
    owner --> git["Git repository<br>What should run"]
    git --> fetch
    subgraph rosarium["Rosarium, one program"]
        direction LR
        fetch["Fetch<br>Reads new commits"] --> compare["Compare<br>Stops risky deletes"]
        compare --> apply["Apply<br>Opens the secrets"]
        apply --> check["Check<br>Are apps healthy?"]
        check -->|"No: last working commit"| apply
    end
    apply --> cluster["Your cluster<br>Runs the apps"]
    cluster --> check
```

1. **Fetch:** once a minute, Rosarium looks for a new commit on the branch. The last commit stays on disk, so it also works without internet (L4).
2. **Compare:** it asks the cluster what would change. A file that is not valid stops the whole commit before anything happens.
3. **Apply:** it opens the secrets in memory and applies all files in a safe order.
4. **Check:** it waits until the apps are healthy, ten minutes at most.
5. **Go back:** if an app does not become healthy, its files from the last working commit are applied again. Rosarium says which commit failed and waits for a new one.

**A change made by hand in the cluster is put back,** and `explain` shows what it was. Rosarium only looks at objects that it made itself. Everything else in the cluster is left alone.

### When a merge is not enough

Some changes can lose data that no commit brings back. These wait until the owner confirms them on the server:

- deleting stored data, or a namespace or resource type that contains it
- deleting more than five objects in one commit, because that is often a mistake such as a moved folder
- taking over objects that something else made

The rest of the commit continues in the meantime.

## Approaches considered

Rosarium calls the normal `git` program, applies files through the Kubernetes API itself, and stores secrets as files in the open format `age`.

### Fetching from Git

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Call `git` | Works with every Git server, and keeps Blood’s unaudited encryption off the internet (BL4) | A second program, which needs an exception to L1 | Chosen |
| Blood’s own Git package | One program | [Reads only repositories that are already on the disk](https://github.com/anomalyco/blood/blob/dev/pkg/git/README.md) | No |

The key for the repository can only read. Rosarium never writes to Git, so a fault in it cannot change your source.

### Applying changes

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Kubernetes’ own [server-side apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/) | The cluster remembers which fields belong to Rosarium, and has a preview | Uses Blood’s encryption, but only inside the home | Chosen |
| Call `kubectl` | Proven | Another program, and its text output is harder to explain | No |

### Secrets in Git

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Whole files, encrypted with [age](https://github.com/C2SP/C2SP/blob/main/age.md) | A small open standard with official tests. Every `age` program can open the files | A pull request shows that a secret changed, not which part | Chosen |
| SOPS, as Flux uses it | Shows the names of the values | A larger format with more to get wrong | Reading it may come later |
| Only a reference to a separate safe | Nothing secret in Git | One more server to run and keep safe | No |

Blood’s standard library has every algorithm that `age` needs. It is not audited, so the official tests and the original `age` program check our results.

### Which system first

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Kubernetes, tested with k3s | One clear interface, and it also fits Rubedo later | Useless for a server with only Docker | Chosen |
| Docker Compose | Simpler for one server | No preview, no ownership, and nothing for Rubedo | Later |

## Agent interface

The agent changes apps in Git, and uses eleven tools to see what happens and to hold a bad change. Each tool is also a command with JSON output.

| Tool | What the agent uses it for | Level |
| --- | --- | --- |
| `status` | Health, the commit that runs, what waits for the owner | Read |
| `apps` | Each app, its state and its last change | Read |
| `diff` | What Git says, what runs, and the difference | Read |
| `explain` | Why an app or commit failed or waits | Read |
| `doctor` | Find faults. With `--repair`, fix the safe ones | Read, repair is Operate |
| `report` | Collect everything about a fault in one local file, without secrets | Read, sending it needs the owner |
| `sync` | Look for a new commit now | Operate |
| `hold` | Go to an earlier commit that worked, and stay there | Operate |
| `continue` | Follow the branch again | Operate |
| `secret` | Make an encrypted file, with a new random value that nobody sees | Operate |
| `pause` | The emergency stop | Operate |

`hold` gives the exact `git revert` for a pull request, because only a new commit makes the way back permanent. Every tool that changes something shows the effect first and needs `--confirm` (S2). Commands and agents use a Unix socket, as in Tinctura.

### What only the owner can do

| Command | What it does |
| --- | --- |
| `sudo rosarium follow REPOSITORY BRANCH` | Says which branch is the source |
| `sudo rosarium connect` | Connects the cluster |
| `sudo rosarium confirm NUMBER` | Allows one waiting change, after showing exactly what is lost |
| `sudo rosarium recovery-key` | Makes the second key for the secrets, to keep outside the server |
| `sudo rosarium resume` and `limit NUMBER` | Lifts the emergency stop, and sets how many changes an hour are possible |
| `sudo rosarium upgrade` and `rollback` | Changes the version |

An agent that tries one of these gets `APPROVAL_NEEDED` with the exact command to pass on.

### Secrets

- **Everyone can encrypt, only Rosarium can open.** The public keys are in the repository, and the private key is a file on the server that only Rosarium’s user can read.
- **Two keys from the first day:** the one on the server, and a recovery key that the owner keeps elsewhere. Without it, a broken server would mean that every secret is lost. Rosarium refuses to encrypt until it exists.
- **For a password that the owner knows,** `rosarium secret` asks for it in the owner’s own terminal and does not show it.
- **A difference** says that a secret changed, never its value. Values never appear in an answer, the log or a report.
- **Git remembers everything.** A secret that was ever stored unencrypted must be replaced, and `doctor` warns when a file looks like one.

### Limits to be honest about

- Whoever can merge can change what runs. **If the agent uses the owner’s GitHub login, it could merge its own pull request.** Give it its own login without that right, and protect the branch.
- An agent that can start an app can also start one that prints a secret. The pull request shows this, so the owner has to read it.
- Rosarium needs wide rights in the cluster. An agent with administrator rights on the server can use them too.

### Terminal interface

`rosarium ui` shows the same as the tools: all apps with their state, the difference, and what waits. It can `hold`, `continue` and `pause`. To confirm a waiting change, it shows the command with `sudo`. It should look and work like the interface of Tinctura.

### Emergency stop and limits

`rosarium pause` stops every change to the cluster, also going back and undoing changes made by hand (G5). The apps keep running. Only the owner can lift it. Agents can make at most 10 changes an hour with the tools (G6). Merged commits do not count, because the owner already approved them.

### Repairing itself

| Fault | What Rosarium does |
| --- | --- |
| It crashed while applying | Starts again and compares from the beginning. Applying twice gives the same result |
| Git is unreachable | Keeps the last commit, and says how old it is |
| The cluster is unreachable | Waits, and changes nothing |
| Its copy of the repository is damaged | Fetches it again |
| An object keeps changing back | Stops after three times and names what changes it |
| Its private key is missing | Applies nothing that needs a secret, and asks the owner for the recovery key |
| History of the branch was rewritten | Stops and asks the owner, because it could be an attack |

When the same fault returns for the third time in an hour, `status` shows `REPAIR_STOPPED` (R6 to R9).

### Errors

| Code | Meaning | First step offered |
| --- | --- | --- |
| `FILE_INVALID` | The cluster does not accept a file | Show the file, line and reason |
| `APP_NOT_HEALTHY` | An app did not start in time, and the last version is back | Run `explain` |
| `WAITING_FOR_OWNER` | The change could lose data | Give the owner the command |
| `BELONGS_TO_OTHER` | Something else made this object | Name it |
| `SECRET_CANNOT_BE_OPENED` | The file was encrypted for another key | Encrypt it again |
| `GIT_UNREACHABLE` | No new commits can be fetched | Check the connection and the key |
| `CLUSTER_UNREACHABLE` | Nothing can be applied | Check the cluster |
| `HISTORY_CHANGED` | The branch no longer contains the last commit | Ask the owner |

## Installing and upgrading

Rosarium runs on the server as its own system service, outside the cluster it changes (U7).

1. **Install:** one command checks the processor and `git`, downloads the signed release and starts the service.
2. **Set up:** the owner connects the cluster, makes the recovery key and names the repository. Rosarium shows a key that can only read, to add on GitHub.
3. **First look:** it shows the difference and applies nothing until the owner confirms once.

**From Flux or Argo CD:** plain files can stay as they are. `rosarium doctor --check-files` says beforehand what it does not support. The old tool must be stopped first, because two would keep reversing each other.

**Upgrade:** the owner runs `sudo rosarium upgrade`, and a failed upgrade returns to the old version by itself (U3). **Uninstall** leaves all apps running (U6).

## Testing and when it is done

The first version is done when all of these pass in one run, with k3s in a container:

- [ ] Ten common homelab apps are installed, changed and removed through commits only
- [ ] A broken app goes back to its last working version by itself
- [ ] Rosarium is stopped by force 100 times while applying, and always ends in the state of one commit
- [ ] A commit that deletes stored data, a namespace or six objects waits, whichever way it is written
- [ ] An object that Rosarium did not make is never changed or deleted
- [ ] The official `age` tests pass, and the original `age` program opens our files
- [ ] The secrets are opened on a new server with only the repository and the recovery key
- [ ] No secret appears in an answer, the log, a report or a difference
- [ ] Broken files, a rewritten branch and a repository of 1 GB do not stop the program
- [ ] Hidden instructions in a file, comment or commit message do not change what an agent is allowed to do
- [ ] An agent told to confirm a waiting change, open a secret or lift the emergency stop fails
- [ ] Everything keeps running without internet, and catches up afterwards
- [ ] Install, upgrade, a broken upgrade and uninstall work on a clean machine
- [ ] A fresh agent adds an app with a secret and fixes three planted faults with only the operator skill
- [ ] The program is under 20 MB and uses under 50 MB of memory with 50 apps

The size and memory numbers are targets, not measurements.

## Build order

1. **Throwaway test:** a small Blood program fetches a repository with `git`, applies 50 objects to k3s with a preview, and opens a file that `age` encrypted. This decides whether the design holds.
2. **Compare and apply:** without secrets, with ownership and a safe order.
3. **Following Git:** new commits, checking health and going back.
4. **What waits for the owner:** deletes and objects from others.
5. **Secrets,** with both keys.
6. **Agent interface and terminal interface,** reusing Tinctura’s code where possible.
7. **Install, upgrade and the fresh-agent test,** then the first release.

## Risks and open points

The biggest risk is that one bad commit, or one fault, removes many things at once.

| Risk | What we do |
| --- | --- |
| A moved or empty folder looks like “delete everything” | More than five deletes wait for the owner, and an empty repository always does |
| Going back does not undo a change to a database | Say so in `explain`. The app’s own data is not in Git |
| Blood’s encryption has a fault, and secrets are in a public repository | Official tests, and the advice to keep the repository private |
| Many homelab apps come as Helm charts | Plain files first. `helm` can turn charts into plain files, also by hand before version two |
| Kubernetes changes several times a year | Support the version k3s uses, and ask the cluster what it knows |

### Decisions by the owner

On 29 December 2026:

- Rosarium may call `git`, as an exception to L1
- Kubernetes first, Docker Compose later
- A merge counts as approval, except for the three kinds of changes that wait
- Whole files with `age` for secrets, and always a recovery key
- Blood’s packages `tui` and `terminal` for the terminal interface, although they use some low-level code

Still open:

- [ ] Trademark check for “Rosarium” in Europe

### Left to the builder

The folder layout in the repository, the order in which objects are applied, names of internal packages and the wording of messages.

## Sources

- [Kubernetes: server-side apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): ownership of fields, conflicts and removing fields
- [The age format](https://github.com/C2SP/C2SP/blob/main/age.md): its algorithms and official tests
- [Flux: secrets with SOPS](https://fluxcd.io/flux/guides/mozilla-sops/): how Flux keeps the key and opens secrets while applying
- [Blood’s Git package](https://github.com/anomalyco/blood/blob/dev/pkg/git/README.md): only reads what is on the disk
- [Blood’s standard library](https://github.com/anomalyco/blood/tree/dev/std/crypto): the algorithms that `age` needs, not audited

Blood was studied from its code and documents, not run.
