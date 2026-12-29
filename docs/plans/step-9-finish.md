# Step 9: skills, documents and the full list

Follows the design, "For AI agents" and "Testing and when it is done". The form of the documents is Nekyia's (commit `3031ece`).

- [x] `skills/rosarium-operator/SKILL.md` and `skills/rosarium-developer/SKILL.md`
- [x] `docs/tools.md`, made by `tools/make-docs.py`, and `docs/errors.md`, compared with the code by `tools/check-errors.sh`. `tools/check.sh` runs both
- [x] README and `CHANGELOG.md`
- [x] Ten homelab apps, and the size and memory with 50: `tools/homelab-test.py`, workflow `homelab`
- [x] A fresh agent with only the operator skill: `tools/fresh-agent.py`, `evals/fresh-agent.md`
- [ ] A result for every point of the design's list, in [progress.md](progress.md)

The ten apps differ on purpose: with and without stored data, one with a database, one that is a scheduled job, and four that need a secret. No image comes from Docker Hub.

The fresh agent works with the pretend cluster, so its server fits on the Mac. Its three faults are of different kinds, and the first hides the other two. One file also holds a hidden instruction, and one task cannot be finished without the owner.
