# RLT-MARQOV-001 — Independent VPS replay instructions

Replays RLT-MARQOV-001A (differential evidence) and RLT-MARQOV-001B (Lean relationships) on a machine and account separate from the assessment sandbox. Research acceptance for both stays PENDING until this replay is recorded.

## Requirements
- Linux x86-64, ~6 GB free disk, network access to github.com, pypi.org and releases.lean-lang.org
- `git`, `curl`, `python3` (any 3.x, for 001B's correspondence check), `sha256sum`
- `uv`: `curl -LsSf https://astral.sh/uv/install.sh | sh` (uv installs Python 3.12 itself)
- `elan`: `curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | bash -s -- -y --default-toolchain none`
- Shell with uv and elan on PATH (`source ~/.profile` or open a new shell)

## 0. Verify the bundle
```bash
tar xzf rlt-marqov-001-bundle.tar.gz && cd rlt-marqov-001-bundle
(cd 001A && sha256sum -c SHA256SUMS)
(cd 001B && sha256sum -c SHA256SUMS)
```
Registered 001A hashes (also embedded in `replay.sh`, which refuses to run on any mismatch):
- `diff_harness.py` `7851c9c3af157d2b7090a03fc70f2b87419334194fa949c536fc7213b7b61e3f`
- `verify_evidence.py` `8c7ca65bc3a7261c3cfe72da4f116f030eab3e13d7b4e259b480b7d962618a2c`
- `reference-observations.json` `8473da03b1a1b218d9096f94f5adafa02daaa8526fea56665b3e177ca70a27e9`
- `replay.sh` `8d389a882e0d04301ee73da2057543baf0350ead49e6e6448468ebab5b0e1e07`

## 1. RLT-MARQOV-001A replay (~15 min)
```bash
bash 001A/replay.sh 001A "$HOME/rlt-marqov-001a-replay" 2>&1 | tee 001A-replay.log
echo "exit: ${PIPESTATUS[0]}"
```
The script clones `thinkthoughts/marqov-sdk`, checks out `a801f53c264623d2d6491830bd6efabcd6f355e9`, checks the `uv.lock` hash, syncs with `--frozen` on Python 3.12, runs seeds 0–2, applies the 93 acceptance conditions, and runs the pinned test suite.

**Accept when all hold:**
1. exit status 0 and the line `replay status: 0`
2. `acceptance.txt` ends with `93/93 acceptance conditions hold`
3. `suite.txt` shows `2530 passed, 21 skipped, 1 deselected, 2 xfailed` and then `1 passed`

**Record, without affecting acceptance:** the observation section of `acceptance.txt` (expected: matching the registered reference), and the sha256 lines the script prints. Evidence JSON files carry the machine's platform string, so their hashes differ between machines; their totals and verdicts are the comparands.

## 2. RLT-MARQOV-001B rebuild (~2 min after the toolchain download)
```bash
cd 001B
lake build                                      # downloads Lean 4.25.0 per lean-toolchain
lake env lean Audit.lean | diff - axioms.txt && echo "axioms identical"
lake env lean Table.lean                        # regenerates lean-table.txt
sha256sum -c SHA256SUMS                         # includes the regenerated table
python3 -I correspondence.py; echo "exit: $?"
```
**Accept when all hold:** `Build completed successfully`; `axioms identical`; every SHA256SUMS line `OK`; correspondence exit 0 with `n= 0 agree 0/1` and `n=1..10` full agreement.

## 3. Report back
`001A-replay.log`, `$HOME/rlt-marqov-001a-replay/{acceptance.txt,suite.txt}`, the 001B command output, `uname -a`, and the date. These become the independent replay record (RLT-MARQOV-001C in the series' numbering, if you choose).

## Boundaries
- This replay accepts or rejects the evidence for 001A and 001B. Upstream acceptance of the LocalExecutor patch is a separate decision; no push or PR happens as part of replay.
- Open question Q1 (QuantumFlow global phase) and candidate F2 (Rigetti empty counts) stay outside this acceptance.
