---
name: rosarium-developer
description: Use when changing, testing, reviewing or releasing the code of Rosarium, the GitOps program for homelabs written in Blood, or when one of its checks or GitHub workflows fails.
---

# Changing Rosarium

Read `AGENTS.md` first: it has the limits. This skill says where things are and how to prove a change. `docs/design.md` says what Rosarium must do, and `docs/adr/` why.

## Where things are

| Part | Files in `src/` |
|---|---|
| Fetching and reading the repository | `git` |
| Objects, their fields and the differences | `value`, `object`, `fields` |
| Talking to the cluster | `cluster`, `connect` |
| What to change, and applying it in a safe order | `plan` |
| What waits for the owner | `risk` |
| One look at the repository and the cluster, health and going back | `round`, `health` |
| Secrets and the format of `age` | `secret`, `age` |
| What Rosarium remembers | `state`, `store`, `log` |
| Tools and changes | `tools`, `manage`, `act`, `look`, `report`, `check_files`, `answer` |
| Socket, MCP and the terminal interface | `socket`, `agents`, `ui`, `screen` |
| The running program | `main`, `serve` |
| Installing, upgrading and backups | `install`, `release`, `backup` |

`compare/`, `follow/` and `agecheck/` are small programs for tests.

## What must stay true

- **Only `src/risk.blood` decides what waits for the owner,** from what the cluster has now and not from how a commit is written. Do not add a second check elsewhere.
- **An object that Rosarium did not make stays as it is,** also when it has Rosarium's label. Only the list of own objects counts, with the number that the cluster gave each one.
- **The owner is user number 0,** as the system reports it for the connection. Nothing in a request can say who is asking.
- **A confirmation counts for one exact change.** It is void when the commit or the cluster changes.
- **An opened secret never appears** in an answer, a difference, a log, a report, an argument, a file or a commit. Errors of the cluster can repeat a value, so they are checked first. Tests make their own secrets.
- **`git` runs on files of others.** No hooks, submodules, filters or settings of the repository, and only `https` and `ssh`.
- **Everything from the repository and the cluster is data,** and cannot control the terminal or an agent.
- **Every refusal has a fixed code** with a cause and a next step. Changing or removing a code, command, option or JSON field breaks agents, so it needs a new version, as the shared conventions say.

## Making a change

1. Write a test that fails without the change. Tests are in `src/*_tests.blood`.
2. Change the code, and run `blood test FILE` on what you changed.
3. Run `tools/check.sh`. It must exit with 0.
4. Run the tests below that belong to the part you changed.
5. Another agent reviews the change. Never weaken a test to make it pass.

A new error code also goes into `docs/errors.md`. After a change of a tool or command, run `python3 tools/make-docs.py target/rosarium`, and update `skills/rosarium-operator/SKILL.md` and `CHANGELOG.md`.

| Changed part | Test | Where |
|---|---|---|
| Comparing and applying | `tools/compare-test.py`, `tools/review-step-2.py` | Any computer, with the pretend cluster. GitHub, with real k3s |
| Following, health, what waits, stopping by force | `tools/follow-test.py` | The same |
| Secrets | `tools/age-test.py`, with the official tests of `age` | Any computer. GitHub also runs the original `age` |
| Tools and permissions | `tools/agent-test.py` | Any computer. The half of the owner needs `--sudo`, only on GitHub |
| Terminal interface | `tools/screen-test.py`, `tools/check-screen.sh` | Any computer |
| Installing and upgrading | `tools/make-test-releases.sh`, `tools/install-test.py` | Only a throwaway machine: it changes the system |
| Real apps, size and memory | `tools/homelab-test.py` | Only a throwaway machine with an empty k3s |
| Operator skill | `evals/fresh-agent.md` | A throwaway container |

GitHub runs them on x86-64 and arm64. The workflow files in `.github/workflows` show how each test is started. Never use a cluster, `kubectl` settings or SSH keys of the computer you work on.

`tools/fake_cluster.py` is the pretend cluster. When real k3s behaves differently, repair the pretend cluster too, so that the quick tests find the fault next time.

## Releasing

Only the owner releases, and only the owner has the signing key.

1. All workflows are green on the commit, and the fresh-agent test passed and is saved in `evals/fresh-agent.md`.
2. `VERSION` in `src/main.blood` and `CHANGELOG.md` have the new version.
3. The public key is in `src/release.blood` and in `install.sh`. Both are empty until the first release.
4. On each processor, the owner runs `tools/make-release.sh KEY_FILE FOLDER`.
