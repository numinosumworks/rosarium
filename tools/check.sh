#!/bin/sh
# Runs every quick check and stops at the first failure.
set -eu
cd "$(dirname "$0")/.."

# Downloads the packages when this computer does not have them yet. That must not change package.lock.
blood pkg fetch
git diff --exit-code package.lock
blood check
blood lint
blood test
blood build rosarium.main -o target/rosarium
tools/check-errors.sh
python3 tools/make-docs.py target/rosarium --check
blood build rosarium.compare.main -o target/compare
python3 tools/compare-test.py target/compare
python3 tools/review-step-2.py target/compare
# The other tests are in workflows of their own. Here, their programs must only build.
blood build rosarium.follow.main -o target/follow
blood build rosarium.agecheck.main -o target/agecheck
python3 tools/agent-test.py target/rosarium target/agecheck
tools/check-screen.sh
python3 tools/screen-test.py target/rosarium
