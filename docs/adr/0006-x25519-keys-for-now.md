# 0006. X25519 keys for now, and post-quantum keys as soon as Blood can

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

Decision 0004 chose `age`, and the assignment for the first version chose its X25519 keys. In version 1.4, the makers of `age` call these keys legacy. A quantum computer of the future could open files that were encrypted with them, and Git keeps every old file. The new keys combine ML-KEM-768 with X25519. Blood 0.0.26 has no ML-KEM.

## Decision

The first version uses X25519 keys, as the owner decided. The README says what that means. Rosarium changes to the new keys when Blood's standard library has ML-KEM-768.

## Options considered

| Option | Good | Bad |
|---|---|---|
| X25519 now | Works today, checked with the official tests | A copy of the repository could be opened in the future |
| Write ML-KEM in Rosarium | Safe against that | Self-written cryptography that nobody audited |
| Wait with secrets | No risk | No encrypted secrets in the first version |

## Consequences

- The advice to keep the repository private matters more.
- The change needs new keys, and every secret must be encrypted again. A password that was in a repository that others could copy should then be replaced, too.
- The original `age` program still opens our files, but prints a warning.
