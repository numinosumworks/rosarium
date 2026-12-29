# 0005. Apply files through the Kubernetes API

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Rosarium has to know which objects are its own, and show what will change before it changes something (S2).

## Decision

Rosarium uses the server-side apply of Kubernetes itself, without `kubectl`.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Server-side apply | The cluster remembers what belongs to Rosarium, and has a preview | Uses Blood's encryption, but only inside the home |
| Call `kubectl` | Proven | Another program, and its text output is harder to explain |

## Consequences

- The cluster must be on the same machine or home network, because Blood's encryption must stay off the internet (BL4).
- Objects that something else made are left alone, unless the owner confirms.
