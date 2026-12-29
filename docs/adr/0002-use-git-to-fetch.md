# 0002. Use git to fetch the repository

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Rosarium must read a repository on the internet. Blood's own Git package only reads repositories that are already on the disk, and Blood's unaudited encryption must stay off the internet (BL4).

## Decision

Rosarium calls the program `git`, with a key that can only read. This is an exception to L1.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Call `git` | Works with every Git server | A second program |
| Blood's own Git package | One program | Cannot fetch |

## Consequences

- Rosarium never writes to Git, so a fault in it cannot change the source.
- The last commit stays on disk, so it also works without internet (L4).
- `git` runs on content that others wrote. Hooks, submodules and other ways to start programs must be off.
