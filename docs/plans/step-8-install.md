# Step 8: install, upgrade, rollback, uninstall

Follows the design, "Installing and upgrading", and [the agreement between the works](https://github.com/numinosumworks/.github/pull/7) (L8). The commands are Nekyia's (commit `3031ece`), without its ports, routes and Traefik.

- [x] A signed release: `src/release.blood`, `install.sh`, `tools/make-release.sh`
- [x] `install`, `upgrade --file`, `rollback` and `uninstall`: `src/install.blood`
- [x] `backup` and `restore`: `src/backup.blood`
- [ ] The whole life of an installation on clean machines: `tools/install-test.py`, workflow `install`
- [x] A route that Rosarium applies and the real Nekyia serves: `tools/nekyia-test.py`, workflow `nekyia`

Rules:

- A new version must answer, and must know and reach everything that the one before did. Otherwise the old program and what it knew come back.
- No way back may forget an object that Rosarium made, or it would be nobody's. The two lists of own objects are joined. An entry too many does no harm, because the cluster must agree with each one.
- An emergency stop survives every way back.
- Keys and the access to the cluster are in no backup. A restore leaves those of this server as they are.
- `uninstall` changes nothing in the cluster but Rosarium's own account.

The key for releases is empty in the repository. The owner makes the real one, so until then nobody can install a release. The tests use a throwaway key.
