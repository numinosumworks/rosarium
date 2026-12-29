# Changelog

What changed in each release, for the people and agents who use Rosarium. Versions follow [Semantic Versioning](https://semver.org/).

## 0.1.0 (not released yet)

The first version, for homelabs only.

- **Following Git:** reads one branch over `https` or `ssh` every minute, and applies the files in `apps/NAME/`. A broken file stops its commit, and the last working one stays in use.
- **Health:** an app that does not work with its new files goes back to its last working ones by itself.
- **What waits for the owner:** deleting stored data, a namespace or a type, deleting more than five objects, taking over an object that something else made, the first look, and a rewritten history.
- **Changes by hand:** are put back. Rosarium stops after three times in an hour and names what keeps changing the object.
- **Secrets:** stay encrypted in the repository in the format of `age`, for the key of the server and the recovery key of the owner.
- **For agents:** eleven tools, as commands with `--json` and over MCP with `rosarium mcp`. `hold` goes back to an earlier commit at once.
- **Emergency stop:** `rosarium pause` stops every change while the apps keep running. Only the owner can lift it.
- **Finding faults:** `explain`, `doctor` and `report`, with a fixed code and a next step for each fault. `doctor --check-files` checks the files of Flux or Argo CD before a move.
- **For people:** `rosarium ui` in the terminal.
- **System service:** install, upgrade, rollback, backup, restore and uninstall on Debian 12 and 13 and Ubuntu 24.04 and 26.04, on x86-64 and arm64. An upgrade that is not healthy goes back by itself.

### Known limits

- While `git` reads a very large commit, changes by hand are not put back. Reading ends after 30 minutes at most.
- During an emergency stop, a broken app does not go back by itself.
- Going back does not undo what a new version did to its own database.
- The secrets use X25519 keys, which newer versions of `age` call legacy.
