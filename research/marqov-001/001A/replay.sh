#!/usr/bin/env bash
# RLT-MARQOV-001A independent replay (v3). Every hash is mandatory.
# Requires: git, uv, sha256sum, network access to GitHub and PyPI.
# Usage: bash replay.sh BUNDLE_DIR [WORKDIR]
#   BUNDLE_DIR holds diff_harness.py, verify_evidence.py, reference-observations.json
set -euo pipefail

BUNDLE="$(realpath "$1")"
WORK="$(realpath -m "${2:-$PWD/rlt-marqov-001a-replay}")"
COMMIT=a801f53c264623d2d6491830bd6efabcd6f355e9
LOCK_SHA256=37acf14504e9363c8cdf4f14a9be59a8349d2ec18eed1d57a1a1b5a413bb4774
HARNESS_SHA256=7851c9c3af157d2b7090a03fc70f2b87419334194fa949c536fc7213b7b61e3f
VERIFIER_SHA256=8c7ca65bc3a7261c3cfe72da4f116f030eab3e13d7b4e259b480b7d962618a2c
REFERENCE_SHA256=8473da03b1a1b218d9096f94f5adafa02daaa8526fea56665b3e177ca70a27e9

check() { test "$(sha256sum "$1" | cut -d' ' -f1)" = "$2" || { echo "HASH MISMATCH: $1"; exit 2; }; }
check "$BUNDLE/diff_harness.py" "$HARNESS_SHA256"
check "$BUNDLE/verify_evidence.py" "$VERIFIER_SHA256"
check "$BUNDLE/reference-observations.json" "$REFERENCE_SHA256"

mkdir -p "$WORK"; cd "$WORK"
[ -d marqov-sdk ] || git clone https://github.com/thinkthoughts/marqov-sdk
cd marqov-sdk
git -c advice.detachedHead=false checkout -q "$COMMIT"
test "$(git rev-parse HEAD)" = "$COMMIT"
check uv.lock "$LOCK_SHA256"

uv sync --frozen --python 3.12 --all-extras
test -z "$(git status --porcelain)" || { echo "worktree modified by sync"; exit 2; }

status=0
for seed in 0 1 2; do
  uv run --frozen python -I "$BUNDLE/diff_harness.py" --trials 300 --seed "$seed" \
    --out "$WORK/evidence-seed$seed.json" > "$WORK/harness-seed$seed.txt" || status=1
done
uv run --frozen python -I "$BUNDLE/verify_evidence.py" "$WORK" "$HARNESS_SHA256" | tee "$WORK/acceptance.txt" || status=1

# Pinned suite. The proxy test asserts the caller's own proxy settings, so it
# runs separately with proxy variables cleared.
PROXY_TEST=tests/test_platform_transport.py::TestNetrc::test_environment_proxies_are_still_honoured
uv run --frozen pytest -q -p no:cacheprovider --deselect "$PROXY_TEST" | tail -1 | tee "$WORK/suite.txt" || status=1
grep -q "^2530 passed, 21 skipped, 1 deselected, 2 xfailed" "$WORK/suite.txt" || { echo "suite totals differ from 2530 passed"; status=1; }
env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u ALL_PROXY -u all_proxy -u NO_PROXY -u no_proxy \
  uv run --frozen pytest -q -p no:cacheprovider "$PROXY_TEST" | tail -1 | tee -a "$WORK/suite.txt" || status=1

echo "replay status: $status (0 = every acceptance condition and the pinned suite hold)"
sha256sum "$WORK"/evidence-seed*.json "$WORK/acceptance.txt" "$WORK/suite.txt"
exit $status
