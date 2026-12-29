# 0001. Kubernetes first, Docker Compose later

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Homelabs run apps with Kubernetes or with Docker Compose. Supporting both from the start doubles the work and the ways to fail.

## Decision

The first version applies to one Kubernetes cluster and is tested with k3s.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Kubernetes | One clear interface with a preview, and it also fits Rubedo later | Useless for a server with only Docker |
| Docker Compose | Simpler for one server | No preview, no ownership, and nothing for Rubedo |

## Consequences

- The README says that a server with only Docker is not supported yet.
- Helm charts and Kustomize also come later. `helm` can turn a chart into plain files by hand.
