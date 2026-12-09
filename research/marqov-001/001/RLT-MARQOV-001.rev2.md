# RLT-MARQOV-001 — Kernel specification–implementation assessment of marqov-sdk

**Subject:** `thinkthoughts/marqov-sdk` (fork of `marqov-dev/marqov-sdk`), branch `main`
**Pinned commit:** `a801f53c264623d2d6491830bd6efabcd6f355e9` ("docs: add an installation page listing every extra (#336)")
**Date:** 2026-12-08 (rev 2, same day, after independent review)
**Revision 2 corrections log** (independent review by ChatGPT, evaluated in RLT-MARQOV-001A §1):
- C1: §3.1 numerical totals from the v1 harness are superseded by RLT-MARQOV-001A §3. The v1 comparator accepted non-unit vectors (H3), so v1 totals carry no weight on their own; v2, with norm checks and negative controls, reproduces 3 600/3 600 per seed.
- C2: §3.2 "Four paths" corrected to "Five paths"; each path now states whether it was executed or established from source and pinned tests.
- C3: §3.2 and §6 test claims now name the single environmental failure and show it passes with proxy variables cleared.
- C4: §6 PR body carries no harness statistic; the PR stands on its own reproduction.
- C5: §3.2 now separates zero width from positive width without gates, and refusal (API policy) from the empty bitstring (mathematical outcome).
**Scope:** Read-only assessment of the SDK's semantic kernel: the `Circuit` IR, `Circuit.simulate()` (QuantumFlow statevector), `LocalExecutor` sampling and counts keys, and every importer/exporter round trip. The candidate upstream fix lives on a separate local branch (`fix/local-zero-width`) and stays outside this assessment.
**Attribution:** Follows rlt-fro.now/attribution/. AI assistance: Claude (Anthropic, Opus 5.5) wrote and ran the harness and drafted this record and the patch, under Dan Hawkley's direction.

---

## 1. Specification under test

The SDK documents its own kernel contract in `Circuit`, `Circuit.num_qubits`, `Circuit.simulate()` and `tests/test_executor_result_conformance.py`:

| ID | Specified property | Source |
|---|---|---|
| S1 | Gates act with their textbook matrices (H, X, Y, Z, S, T, Rx/Ry/Rz(θ) = exp(−iθP/2), CNOT, CZ, SWAP, CCX, CSWAP) | `circuits.py` gate docstrings; `to_pennylane` ("identical matrices, including phase") |
| S2 | Qubit 0 is the most significant tensor axis and the leftmost counts character | `Circuit` class doc, `simulate()` doc |
| S3 | Width = max(largest touched index + 1, declared width); untouched indices below it are identity wires held at \|0⟩ | `Circuit.num_qubits` |
| S4 | LocalExecutor counts keys have exactly `num_qubits` characters | `Circuit.num_qubits` ("Counts keys from `LocalExecutor` have this many characters") |
| S5 | `sum(counts.values()) == shots` for every executor | conformance test module docstring |
| S6 | Counts are reported for real wires only ("Counts are not fabricated") | `_counts.refuse_identity_only` |

## 2. Method

1. **Environment.** Python 3.12, `uv sync --all-extras` (Qiskit, Cirq, PennyLane, pyQuil, Braket, pytket, Azure, IonQ, Rigetti extras). Baseline suite: **2530 passed, 21 skipped, 2 xfailed, 1 failed**. The single failure (`test_platform_transport.py::TestNetrc::test_environment_proxies_are_still_honoured`) comes from the assessment sandbox's own HTTPS proxy variables and is environmental.
2. **Independent specification.** `diff_fuzz.py` builds the S1–S3 statevector directly from textbook 2×2/4×4/8×8 matrices with `numpy.tensordot` (qubit 0 most significant). It shares no code with QuantumFlow.
3. **Differential comparison.** 300 random circuits (1–5 active qubits, depth 1–12, random or special angles {0, ±π, π/2, 2π, 4π, 1e−9, …}, label shifts and declared widths to create identity wires), each checked against 12 implementations (equality up to global phase, tolerance 1e−7):
   `simulate()`; round trips through `to_dict/from_dict`, OpenQASM 2, OpenQASM 3, Qiskit, Cirq, PennyLane, pyQuil, Braket; independent simulators Qiskit `Statevector`, Cirq `Simulator`, PennyLane `default.qubit` on the exported objects.
4. **Edge probes** (`edges.py`, `empty.py`, `empty2.py`): zero width, declared width without gates, invalid labels, repeated qubits, non-finite/complex/string angles, and a 10-qubit, 40 000-gate circuit for normalization drift in the sampler.

## 3. Results

### 3.1 Numerical evidence: gate semantics (S1–S3) hold — superseded by RLT-MARQOV-001A §3 (see C1)

| Implementation | Agreement with specification |
|---|---|
| `simulate()` (QuantumFlow kernel) | 300/300 |
| dict, QASM 2, QASM 3, Qiskit, Cirq, PennyLane round trips | 300/300 each |
| Qiskit / Cirq / PennyLane simulators on exports | 300/300 each |
| pyQuil, Braket round trips | 233/300 raw; **300/300 after restoring dropped identity wires** |

All 67 pyQuil/Braket differences are width-only: the exporters drop identity wires by design (documented in `to_braket`/`to_pyquil`; the executors restore the `'0'` characters through `widen_counts`). Every amplitude agrees once those wires are padded back at \|0⟩. Sampler normalization drift on the 40 000-gate circuit: Σp − 1 = 1.1 × 10⁻¹⁴, well inside `numpy.random.Generator.choice` tolerance.

Label validation (negative, bool and float labels; repeated qubits) refuses every malformed input with a clear `ValueError`.

### 3.2 Finding F1 — zero-width circuit: LocalExecutor reports a qubit the circuit lacks (S4, S6)

**Reproduction (pinned commit):**
```python
import asyncio
from marqov.circuits import Circuit
from marqov.executors import LocalExecutor
print(Circuit().num_qubits)                                       # 0
print(asyncio.run(LocalExecutor().execute(Circuit(), shots=10)).counts)  # {'0': 10}
```
**Mechanism.** `simulate()` returns a rank-0 state with one amplitude. `_sample_measurements` derives the width from the state, `int(log2(1)) = 0`, then formats with `format(outcome, "00b")`. Python writes zero with at least one digit, so the key is `'0'`: one character for a zero-qubit circuit. The same `'0'` lands in `counts_sha256` in the reproducibility record.

**Cross-path behaviour for the same zero-width circuit:**

| Path | Result | Established by |
|---|---|---|
| `LocalExecutor.execute` | `{'0': shots}` (1-character key, contradicts S4/S6) | executed |
| `MarqovDevice("local").run` | `ValueError: Circuit must have at least one non-zero-qubit gate …` | executed |
| `RigettiExecutor.execute` | `{}` with `shots=N` (sum 0, contradicts S5; see F2) | source + pinned test `test_execute_empty_circuit_returns_empty_counts` |
| `LightningExecutor.execute` | `ValueError: … no gates, so nothing to measure` | source (`lightning.py` `num_qubits == 0` check) + pinned test `test_empty_circuit_is_refused` |
| Azure (IonQ simulator) | `ValueError: … no qubits` | pinned test `test_a_circuit_without_qubits_is_refused_before_submission` |

Five paths, three behaviours. The majority convention is refusal.

**Distinctions (C5).** A zero-width circuit has exactly one outcome, the empty bitstring ε, so `{"": shots}` is its mathematically exact result. A positive-width circuit without gates (`Circuit(num_qubits=3)`) has the outcome `000…`; LocalExecutor reports `{'000': shots}` correctly, and the patch leaves that unchanged and pins it with a test. Refusal of the zero-width case is an API-policy choice; the empty bitstring is the mathematical alternative.

**Candidate fix** (branch `fix/local-zero-width`, commit `25fcac3`, patch `0001-fix-local-refuse-a-zero-width-circuit-instead-of-key.patch`): `LocalExecutor.execute` raises `ValueError("LocalExecutor: the circuit has no qubits, so nothing to measure.")` when `num_qubits == 0`, after the type and shots checks, matching Lightning and `MarqovDevice`. A declared width without gates (`Circuit(num_qubits=3)` → `{'000': shots}`) keeps its current, correct behaviour and gains a regression test.
- New tests fail on the pinned commit (2 failed) and pass with the fix.
- Full suite with the fix: **2533 passed** (baseline 2530 + 3 new tests). One test, `test_platform_transport.py::TestNetrc::test_environment_proxies_are_still_honoured`, fails identically on baseline and patch in the assessment sandbox and passes with the sandbox's proxy variables cleared. `ruff` and `mypy` clean. Re-verified in fresh frozen-lock worktrees (RLT-MARQOV-001A §3.4).

An alternative, mathematically exact repair returns `{"": shots}` (one outcome, the empty bitstring), which satisfies S4 and S5 together. The refusal is offered as the PR because it aligns LocalExecutor with the paths that already refuse; the maintainers can choose between the two.

### 3.3 Finding F2 — RigettiExecutor empty-circuit result breaks shot conservation (S5)

`tests/test_rigetti_executor.py::test_execute_empty_circuit_returns_empty_counts` pins `counts == {}` together with `shots == 100`, so `sum(counts.values()) = 0 ≠ shots`. This contradicts the conformance module's stated invariant. Recorded as a separate candidate (one finding per PR); it changes a pinned test, so it warrants a maintainer conversation before a patch.

### 3.4 Observations (below PR threshold)

- O1: `rx('0.5', 0)` accepts a string angle and simulates it as 0.5.
- O2: `rx(nan)` / `rx(inf)` reach the sampler and surface as numpy's `Probabilities contain NaN`, a late error message; an early finite-angle check would name the gate.

## 4. Evidence dimensions (kept separate)

| Dimension | Status |
|---|---|
| Mathematical identity | S1–S3 textbook matrices; F1 rests on `format(0, "00b") == "0"` and `log2(1) = 0` |
| Source correspondence | S1–S6 traced to docstrings and conformance tests at the pinned commit |
| Numerical evidence | See RLT-MARQOV-001A: 3 600/3 600 per seed under v2 (seeds 0–2), with negative controls; edge probes here |
| Kernel-checked results (RLT) | Pending; candidate statements: Rx/Ry/Rz matrix identities, width rule S3, key-length rule S4 |
| Reproduction | `replay.sh` (RLT-MARQOV-001A): pinned commit, `uv sync --frozen --python 3.12 --all-extras`, harness v2, pinned suite |
| Upstream acceptance | PR drafted locally; awaiting your approval to push and open |

## 5. Artifacts

- `RLT-MARQOV-001.md` — this record
- `diff_fuzz.py`, `check_rt.py`, `edges.py`, `empty.py`, `empty2.py` — harness and probes
- `0001-fix-local-refuse-a-zero-width-circuit-instead-of-key.patch` — candidate upstream fix

## 6. Draft PR (marqov-dev/marqov-sdk)

**Title:** fix(local): refuse a zero-width circuit instead of keying its shots as '0'

**Body:**
`Circuit().num_qubits` is 0, and `Circuit.num_qubits` documents that LocalExecutor counts keys have that many characters. `LocalExecutor().execute(Circuit(), shots=10)` returns `{'0': 10}`: the rank-0 state has one amplitude, and `format(0, "00b")` writes `'0'`. LightningExecutor, the Azure path and `MarqovDevice.run` already refuse a zero-width circuit; this makes LocalExecutor refuse it the same way. A positive-width circuit without gates keeps sampling its identity wires (`Circuit(num_qubits=3)` → `{'000': shots}`), now covered by a test.

Refusal follows the convention the other paths already use. If you prefer to keep zero-width runs valid, the mathematically exact result is `{"": shots}`: the empty bitstring is the single zero-qubit outcome, and it conserves shots. Happy to switch the patch to that.

Tests: the two new zero-width tests fail on `main` and pass with the change. Locally the full suite gives 2533 passed; one test, `TestNetrc::test_environment_proxies_are_still_honoured`, fails on both `main` and this branch in my environment because of my machine's proxy variables, and passes with them cleared. ruff and mypy are clean.

Found during an independent specification–implementation assessment (RLT-MARQOV-001, RLT FRO; attribution policy rlt-fro.now/attribution/).
