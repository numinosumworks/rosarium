# Rules

Rosarium follows the [Numinosum Works rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). They apply only to Numinosum Works projects written in Blood.

Only the owner can approve an exception or change a rule. No exceptions are possible for S1, S4 and S7.

## Exceptions

Each one needs the rule number, the reason and when it will be looked at again.

| Rule | Exception | Reason | Looked at again |
|---|---|---|---|
| L1 | Rosarium calls the program `git` to fetch the repository | Blood's Git package cannot fetch, and Blood's encryption must stay off the internet (BL4). See [decision 0002](docs/adr/0002-use-git-to-fetch.md) | Before the first release, and when Blood can fetch safely by itself |
