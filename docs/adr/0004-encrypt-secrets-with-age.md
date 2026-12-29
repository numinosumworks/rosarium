# 0004. Encrypt whole files with age

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Apps need passwords, and everything else about them is in Git. The owner must be able to open the secrets without Rosarium, also after the server broke.

## Decision

Secrets are whole files in the open format `age`, encrypted for two keys: one on the server and a recovery key that the owner keeps elsewhere. Rosarium refuses to encrypt until the recovery key exists.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Whole files with `age` | A small open standard with official tests | A pull request does not show which part changed |
| SOPS | Shows the names of the values | A larger format with more to get wrong |
| Only a reference to a separate safe | Nothing secret in Git | One more server to run and keep safe |

## Consequences

- Blood's cryptography is not audited, so the official `age` tests and the original `age` program check our results.
- The advice is to keep the repository private.
- A secret that was ever stored unencrypted must be replaced, because Git remembers it.
