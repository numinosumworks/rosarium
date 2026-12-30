# Step 0: set up

- One package, `rosarium`, in `src/`, with the pinned Blood 0.0.26 and only approved packages.
- `tools/check.sh` runs every quick check. GitHub runs it on x86-64 and arm64.
- `.github/actions/blood` installs Blood in every workflow, with a checked sum.

**End check:** `check` passes on both processors.
