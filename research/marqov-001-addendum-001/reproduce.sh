#!/usr/bin/env bash
# Verify the sealed files, rebuild the frozen environment, rerun the probe at three commits.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(git -C "$here" rev-parse --show-toplevel)
work=${WORK:-$(mktemp -d)}; mkdir -p "$work/out"
(cd "$here" && sha256sum -c --quiet SHA256SUMS)
(cd "$here/../marqov-001" && sha256sum -c --quiet SHA256SUMS.publication)
git -C "$repo" fetch -q origin main fix/local-zero-width
for c in a801f53c264623d2d6491830bd6efabcd6f355e9 ce175c1335630a5789f86b30ca0ec0bdcd8884e6 69b1dd134b9704c6e48105d8dc0a08f8e2b4ce30; do
  mkdir -p "$work/$c"; git -C "$repo" archive "$c" | tar -x -C "$work/$c"
done
if [ -z "${PY:-}" ]; then
  (cd "$work/a801f53c264623d2d6491830bd6efabcd6f355e9" && UV_PROJECT_ENVIRONMENT="$work/venv" uv sync --frozen --python 3.12 --all-extras -q)
  PY="$work/venv/bin/python"
fi
for c in "$work"/????????????????????????????????????????; do "$PY" -W ignore "$here/probe.py" "$c" > "$work/out/$(basename "$c").json"; done
python3 "$here/check.py" "$work/out"
diff -r "$here/evidence" "$work/out" && echo "ADDENDUM_001=REPRODUCED"
