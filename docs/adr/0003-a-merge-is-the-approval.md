# 0003. A merge is the approval

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Risky steps need the owner's approval, and an agent must not approve its own request (S4). The owner already reads and merges a pull request.

## Decision

What is merged is applied without a second question, except for three kinds of changes. These wait for `sudo rosarium confirm`: deleting stored data or something that contains it, deleting more than five objects in one commit, and taking over objects that something else made.

## Options considered

| Option | Good | Bad |
|---|---|---|
| The merge counts, with three exceptions | Works from a phone, and data stays safe | Depends on who can merge |
| Confirm every change on the server | Two locks | The owner stops reading what they confirm |
| The merge counts for everything | Simplest | One moved folder can delete all data |

## Consequences

- If an agent uses the owner's GitHub login, it could merge its own pull request. The README tells the owner to give it its own login without that right, and to protect the branch.
- When the history of the branch was rewritten, Rosarium stops and asks the owner.
