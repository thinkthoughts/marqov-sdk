# RLT-MARQOV-001A — Differential evidence verification (revision 2)

**Parent:** RLT-MARQOV-001 (rev 2)
**Pinned source:** `thinkthoughts/marqov-sdk` @ `a801f53c264623d2d6491830bd6efabcd6f355e9`, clean worktree
**Pinned dependencies:** repository `uv.lock` sha256 `37acf14504e9363c8cdf4f14a9be59a8349d2ec18eed1d57a1a1b5a413bb4774`, `uv sync --frozen --python 3.12 --all-extras`
**Registered bundle (SHA256SUMS):**

| File | sha256 |
|---|---|
| `diff_harness.py` (v3) | `7851c9c3af157d2b7090a03fc70f2b87419334194fa949c536fc7213b7b61e3f` |
| `verify_evidence.py` | `8c7ca65bc3a7261c3cfe72da4f116f030eab3e13d7b4e259b480b7d962618a2c` |
| `reference-observations.json` | `8473da03b1a1b218d9096f94f5adafa02daaa8526fea56665b3e177ca70a27e9` |
| `replay.sh` | `8d389a882e0d04301ee73da2057543baf0350ead49e6e6448468ebab5b0e1e07` |

**Date:** 2026-12-08 (revision 2, after the second independent review)
**Attribution:** Follows rlt-fro.now/attribution/. AI assistance: Claude (Anthropic, Opus 5.5) evaluated both independent reviews (ChatGPT), wrote harness v3, the acceptance checker and replay script, and drafted this record under Dan Hawkley's direction.
**Acceptance boundary:** Research acceptance PENDING independent VPS replay. Every run recorded here is reproduction by the same party in the same sandbox.

---

## 1. Second review: evaluation

| # | Review suggestion | Verdict | Evidence and action |
|---|---|---|---|
| 1 | Numerical cancellation in √(‖a‖² + ‖b‖² − 2\|⟨a\|b⟩\|) | **Confirmed.** For unit vectors at true distance δ the closed form reads exactly 0 for every δ ≤ 10⁻⁸; its resolution floor is ≈ 2×10⁻⁸ (√ε of the cancelling terms). At the 10⁻⁷ threshold it reads 9.996×10⁻⁸, so v2 verdicts at the threshold were correct to about 0.04 %. | v3 computes ‖a − e^{−i arg⟨a\|b⟩} b‖ directly; it resolves δ = 10⁻¹² as 1.000×10⁻¹². Connects to RLT-FP-001: the decision quantity is now computed in a form whose rounding error is O(ε), instead of O(√ε). |
| 2 | Check components for finite values | **Confirmed, and more serious than stated: v2 accepted NaN vectors.** `abs(nan − 1) > TOL` evaluates False, so a NaN norm passed the norm gate, and `max(0.0, nan)` returns `0.0`, so the distance read 0. A NaN state counted as perfect agreement. | v3 rejects non-finite components first and phrases every gate so NaN fails it. NaN and ±inf controls added. v3 reproduces every v2 total exactly, so no NaN reached the v2 comparator: v2's conclusions stand, now on a sound comparator. |
| 3 | Require the harness hash | **Agreed.** | `replay.sh` embeds and enforces the sha256 of the harness, the checker and the reference file before running anything; `verify_evidence.py` also checks the harness hash recorded inside every evidence file. |
| 4 | Keep exact-phase agreement separate | **Agreed;** already a separate column, now excluded from acceptance and compared with a registered reference as an observation. | §3.1, §4 |
| 5 | QuantumFlow global phase as an independent question | **Agreed.** | Registered as open question **Q1** (§5); outside this record's acceptance. |
| 6 | Expected totals and controls as acceptance conditions | **Agreed.** | `verify_evidence.py`: 93 explicit conditions (§4). Demonstrated to fail on tampered evidence and on a wrong harness hash. |

## 2. Harness v3 (summary of all changes since v1)

- Comparator: shape → finite components → unit norm (|‖v‖ − 1| < 10⁻⁷, NaN-failing) → direct phase-aligned distance < 10⁻⁷.
- Counts are of executed comparisons only; empty circuits regenerate.
- Identity wires dropped by Braket/pyQuil round trips are restored at the dropped positions; the SDK's `widen_counts()` is checked against the specification distribution.
- Exit status 1 on any unexplained mismatch or failed control.
- Per-implementation maximum aligned distance among agreements is recorded (margin to threshold).

## 3. Results (seeds 0, 1, 2; identical totals on each)

### 3.1 Agreement, seed 0

| Implementation | Executed | Agree | Exact phase | Restored | Max aligned distance |
|---|---|---|---|---|---|
| simulate, dict, QASM 2, QASM 3, Qiskit rt, PennyLane rt | 300 each | 300 each | 139 each | 0 | 7.33×10⁻¹⁶ |
| Cirq round trip | 300 | 300 | 137 | 0 | 7.57×10⁻¹⁶ |
| pyQuil, Braket round trips | 300 each | 300 each | 139 each | 67 each | 7.33×10⁻¹⁶ |
| Qiskit Statevector | 300 | 300 | 300 | 0 | 1.80×10⁻¹⁶ |
| Cirq Simulator | 300 | 300 | 108 | 0 | 6.63×10⁻¹⁶ |
| PennyLane default.qubit | 300 | 300 | 300 | 0 | 1.76×10⁻¹⁶ |

**Totals:** 3 600/3 600 statevector comparisons per seed (10 800 overall); `widen_counts` 205, 211, 209 (625 overall), all agreeing. The largest aligned distance over all agreements and seeds is 9.1×10⁻¹⁶, eight orders of magnitude below the threshold.

### 3.2 Controls (identical verdicts on all seeds)

| Control | Kind | Random circuits accepted | Fixed probe |
|---|---|---|---|
| ref + orthogonal unit vector | must reject | 0/300 | rejected |
| 2·ref | must reject | 0/300 | rejected |
| NaN component | must reject | 0/300 | rejected |
| inf component | must reject | 0/300 | rejected |
| perturbed, distance 2×10⁻⁷ | must reject (above threshold) | 0/300 | rejected |
| perturbed, distance 5×10⁻⁸ | must accept (below threshold) | 300/300 | accepted |
| global phase | must accept | 300/300 | accepted |
| qubit order reversed | structural | 88/300 (seed 0) | rejected |
| rotation sign flipped | structural | 158/300 | rejected |
| last gate dropped | structural | 129/300 | rejected |
| extra X on qubit 0 | structural | 14/300 | rejected |

A structural mutant accepted on a random circuit is equal to the reference there up to global phase (palindromic states, `Rx(π)` vs `Rx(−π)`, a final gate acting on an eigenstate); fixed probes establish detection.

## 4. Acceptance conditions (`verify_evidence.py`, 31 per seed, 93 total)

Hard conditions, each required for every seed:
1. seed and trial count (300); pinned commit; clean worktree; `uv.lock` hash; harness hash; Python 3.12.x;
2. 12 implementations, each 300 executed = 300 agree, 0 errors; totals 3 600 executed and 3 600 agree;
3. `widen_counts` executed = agree = 205 / 211 / 209 for seeds 0 / 1 / 2;
4. the five must-reject controls accepted on 0 circuits; the two must-accept controls accepted on every circuit; all eleven fixed-probe verdicts as registered;
5. harness failure list empty.

Observations, compared with `reference-observations.json` and reported without affecting the exit status: exact-phase counts, restored-wire counts, structural-mutant acceptance counts.

Checker self-tests: real evidence 93/93, exit 0; one tampered field (NaN control accepted once) 92/93, exit 1; wrong harness hash 90/93, exit 1.

Replay outside the pinned suite also requires `2530 passed, 21 skipped, 1 deselected, 2 xfailed` with the proxy test deselected, and that test passing with proxy variables cleared.

## 5. Open question Q1 (separate research question)

QuantumFlow 1.0.2 `run()` computes `Rz(θ)` as `ZPow(θ/π)` = e^{iθ/2}·Rz(θ) and `Y` as Z then X = −iY, while its `asoperator()` gives the textbook matrices. States from `Circuit.simulate()` and `LocalExecutor.raw_result` therefore equal the textbook state up to a global phase, which leaves every probability unchanged. Whether `run()` should match `asoperator()` exactly is a question for `marqov-dev/marqov-quantumflow`. It sits outside 001A acceptance, outside the SDK PR, and awaits Dan's decision on whether to open it as its own thread.

## 6. Same-party script validation

`replay.sh` from a fresh GitHub clone with all three hashes enforced: replay status 0, 93/93 conditions, observations matching the reference, suite `2530 passed, 21 skipped, 1 deselected, 2 xfailed`, proxy test passing in isolation. This validates the procedure; independence comes from the VPS run.
