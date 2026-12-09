"""RLT-MARQOV-001A differential evidence harness (v3).

Specification: textbook gate matrices applied with numpy.tensordot to a
statevector whose qubit 0 is the most significant axis. Shares no code with
QuantumFlow or with any SDK under test.

Changes from v1 (RLT-MARQOV-001), answering the independent review:
  H1  circuits are regenerated until non-empty; every reported total is a count
      of comparisons actually executed.
  H2  every computed verdict is used and recorded.
  H3  both vectors must be unit-norm (|norm-1| < TOL) and the phase-aligned
      distance min_phi ||a - e^{i phi} b|| must be < TOL. Exact (phase-sensitive)
      agreement is recorded as a separate, informational column.
  H4  the process exits 1 on any unexplained mismatch or failed control.
  H5  identity-wire restoration is implemented here, at the qubit positions
      the round trip dropped, and the SDK's own widen_counts() is exercised
      against the specification's measurement distribution.

Changes from v2 (second independent review):
  FP1 non-finite components are rejected before any arithmetic. v2 accepted
      NaN vectors: abs(nan - 1) > TOL is False and max(0.0, nan) is 0.0.
  FP2 the phase-aligned distance is computed as ||a - e^{-i arg<a|b>} b||
      directly. v2's closed form sqrt(|a|^2 + |b|^2 - 2|<a|b>|) cancels
      catastrophically and reads 0 for every true distance below ~2e-8.
  FP3 negative controls for NaN, inf, and perturbations just above and just
      below TOL (the comparator's resolution at the decision boundary).

Usage: python -I diff_harness.py [--trials N] [--seed S] [--out evidence.json]
Run from the root of a marqov-sdk checkout synced with `uv sync --frozen --all-extras`.
"""
from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import platform
import random
import subprocess
import sys
import warnings
from importlib.metadata import version

import numpy as np

warnings.filterwarnings("ignore")
from marqov.circuits import Circuit  # noqa: E402
from marqov.executors._counts import widen_counts  # noqa: E402

TOL = 1e-7

# ---------------------------------------------------------------- specification
H = np.array([[1, 1], [1, -1]]) / math.sqrt(2)
X = np.array([[0, 1], [1, 0]])
Y = np.array([[0, -1j], [1j, 0]])
Z = np.diag([1, -1])
S = np.diag([1, 1j])
T = np.diag([1, cmath.exp(1j * math.pi / 4)])
SWAP = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])


def RX(a): return np.array([[math.cos(a / 2), -1j * math.sin(a / 2)], [-1j * math.sin(a / 2), math.cos(a / 2)]])
def RY(a): return np.array([[math.cos(a / 2), -math.sin(a / 2)], [math.sin(a / 2), math.cos(a / 2)]])
def RZ(a): return np.diag([cmath.exp(-1j * a / 2), cmath.exp(1j * a / 2)])


def controlled(u, nctrl):
    k = u.shape[0]
    m = np.eye(k * 2 ** nctrl, dtype=complex)
    m[-k:, -k:] = u
    return m


SPEC = {  # name: (qubits, params, matrix)
    "h": (1, 0, lambda: H), "x": (1, 0, lambda: X), "y": (1, 0, lambda: Y),
    "z": (1, 0, lambda: Z), "s": (1, 0, lambda: S), "t": (1, 0, lambda: T),
    "rx": (1, 1, RX), "ry": (1, 1, RY), "rz": (1, 1, RZ),
    "cnot": (2, 0, lambda: controlled(X, 1)), "cz": (2, 0, lambda: controlled(Z, 1)),
    "swap": (2, 0, lambda: SWAP), "ccx": (3, 0, lambda: controlled(X, 2)),
    "cswap": (3, 0, lambda: controlled(SWAP, 1)),
}
SPECIAL_ANGLES = [0.0, math.pi, -math.pi, math.pi / 2, 2 * math.pi, 4 * math.pi, 1e-9, 3.0, -0.5]


def apply(state, n, u, qubits):
    k = len(qubits)
    psi = np.tensordot(u.reshape([2] * (2 * k)), state.reshape([2] * n),
                       axes=(list(range(k, 2 * k)), qubits))
    return np.moveaxis(psi, list(range(k)), qubits).reshape(-1)


def spec_state(ops, n):
    st = np.zeros(2 ** n, dtype=complex)
    st[0] = 1
    for name, args, qs in ops:
        st = apply(st, n, np.asarray(SPEC[name][2](*args), dtype=complex), qs)
    return st


def spec_distribution(state, n):
    p = np.abs(state) ** 2
    return {format(i, f"0{n}b"): float(v) for i, v in enumerate(p) if v > 1e-15}


# ---------------------------------------------------------------- comparison
def compare(ref, got):
    """Return (ok, exact, detail).

    ok: both vectors finite, unit norm within TOL, and phase-aligned distance
    ||ref - e^{-i phi} got|| < TOL with phi = arg<ref|got>, computed as a direct
    vector difference. exact: ||ref - got|| < TOL (phase-sensitive, informational).
    Every test is written so that NaN makes it fail.
    """
    if ref.shape != got.shape:
        return False, False, f"shape {got.shape} != {ref.shape}"
    if not (np.all(np.isfinite(ref)) and np.all(np.isfinite(got))):
        return False, False, "non-finite component"
    nr, ng = np.linalg.norm(ref), np.linalg.norm(got)
    if not (abs(nr - 1) < TOL and abs(ng - 1) < TOL):
        return False, False, f"norm ref={nr:.12f} got={ng:.12f}"
    overlap = np.vdot(ref, got)
    mag = abs(overlap)
    align = np.conj(overlap) / mag if mag > 0 else 1.0
    dist = float(np.linalg.norm(ref - align * got))
    exact = bool(np.linalg.norm(ref - got) < TOL)
    return bool(dist < TOL), exact, f"phase-aligned distance {dist:.3e}"


def restore_identity_wires(got, kept_width, width):
    """Tensor |0> onto wires kept_width..width-1 (the wires a round trip dropped)."""
    pad = np.zeros(2 ** (width - kept_width), dtype=complex)
    pad[0] = 1
    return np.kron(got, pad)


# ---------------------------------------------------------------- implementations
def build(ops, declared=None):
    c = Circuit(num_qubits=declared)
    for name, args, qs in ops:
        getattr(c, name)(*args, *qs)
    return c


def vec(c): return np.asarray(c.simulate().tensor, dtype=complex).reshape(-1)


def qiskit_sim(c):
    from qiskit.quantum_info import Statevector
    n = c.num_qubits
    sv = np.asarray(Statevector(c.to_qiskit()).data)
    return sv.reshape([2] * n).transpose(list(range(n))[::-1]).reshape(-1)


def cirq_sim(c):
    import cirq
    qs = [cirq.LineQubit(i) for i in range(c.num_qubits)]
    return cirq.Simulator(dtype=np.complex128).simulate(c.to_cirq(), qubit_order=qs).final_state_vector


def pennylane_sim(c):
    import pennylane as qml
    dev = qml.device("default.qubit", wires=list(range(c.num_qubits)))
    tape = qml.tape.QuantumScript(c.to_pennylane().operations, [qml.state()])
    return np.asarray(qml.execute([tape], dev)[0])


# Each returns (vector, reimported_width or None). Round trips that the SDK
# documents as dropping identity wires are restored by the harness.
IMPLS = {
    "simulate": lambda c: (vec(c), None),
    "dict": lambda c: (vec(Circuit.from_dict(c.to_dict())), None),
    "qasm2": lambda c: (vec(Circuit.from_openqasm(c.to_openqasm(2))), None),
    "qasm3": lambda c: (vec(Circuit.from_openqasm(c.to_openqasm(3))), None),
    "qiskit_rt": lambda c: (vec(Circuit.from_qiskit(c.to_qiskit())), None),
    "cirq_rt": lambda c: (vec(Circuit.from_cirq(c.to_cirq())), None),
    "pennylane_rt": lambda c: (vec(Circuit.from_pennylane(c.to_pennylane())), None),
    "pyquil_rt": lambda c: (lambda r: (vec(r), r.num_qubits))(Circuit.from_pyquil(c.to_pyquil())),
    "braket_rt": lambda c: (lambda r: (vec(r), r.num_qubits))(Circuit.from_braket(c.to_braket())),
    "qiskit_sim": lambda c: (qiskit_sim(c), None),
    "cirq_sim": lambda c: (cirq_sim(c), None),
    "pennylane_sim": lambda c: (pennylane_sim(c), None),
}
RESTORING = {"pyquil_rt", "braket_rt"}


def widen_check(c, ops, width):
    """Exercise the SDK's widen_counts on the exact distribution over touched qubits."""
    touched = sorted({q for _, _, qs in ops for q in qs})
    full = spec_distribution(spec_state(ops, width), width)
    marginal: dict[str, float] = {}
    for key, p in full.items():
        sub = "".join(key[q] for q in touched)
        marginal[sub] = marginal.get(sub, 0.0) + p
    # Integer counts at 1e12 resolution, as a provider would report touched-qubit counts.
    scale = 10 ** 12
    counts = {k: round(v * scale) for k, v in marginal.items()}
    widened = widen_counts(c, counts, None, "harness")
    expect = {k: round(v * scale) for k, v in full.items()}
    tot = sum(expect.values()) or 1
    diff = sum(abs(widened.get(k, 0) - expect.get(k, 0)) for k in set(widened) | set(expect)) / tot
    return diff < 1e-6, f"L1 distance {diff:.3e}"


# ---------------------------------------------------------------- generation
def gen_case(rng, t):
    while True:  # H1: regenerate rather than skip
        n = rng.randint(1, 5)
        ops = []
        for _ in range(rng.randint(1, 12)):
            name = rng.choice(list(SPEC))
            nq, npar, _ = SPEC[name]
            if nq > n:
                continue
            qs = rng.sample(range(n), nq)
            pool = SPECIAL_ANGLES if t % 3 == 0 else None
            args = [rng.choice(pool) if pool else rng.uniform(-7, 7) for _ in range(npar)]
            ops.append((name, args, qs))
        if ops:
            break
    shift = rng.choice([0, 0, 1, 2])
    ops = [(nm, a, [q + shift for q in qs]) for nm, a, qs in ops]
    declared = rng.choice([None, None, n + shift + rng.randint(0, 2)])
    width = max(max(q for _, _, qs in ops for q in qs) + 1, declared or 0)
    return ops, declared, width


# ---------------------------------------------------------------- negative controls
def mutants(ops, width, ref):
    """Deliberately wrong implementations. Each must be rejected (except 'global_phase')."""
    yield "qubit_order_reversed", ref.reshape([2] * width).transpose(list(range(width))[::-1]).reshape(-1)
    flipped = [(nm, [-a for a in args], qs) for nm, args, qs in ops]
    yield "rotation_sign_flipped", spec_state(flipped, width)
    yield "last_gate_dropped", spec_state(ops[:-1], width)
    yield "extra_x_on_qubit0", apply(ref, width, np.asarray(X, complex), [0])
    orth = np.zeros_like(ref)
    j = int(np.argmin(np.abs(ref)))
    orth[j] = 1
    orth -= np.vdot(ref, orth) * ref
    if np.linalg.norm(orth) > 0.1:
        yield "unnormalized_plus_orthogonal", ref + orth / np.linalg.norm(orth)  # the H3 counterexample
    yield "scaled_by_2", 2 * ref
    nan = ref.copy(); nan[0] = complex(np.nan, 0)
    yield "nan_component", nan
    inf = ref.copy(); inf[0] = complex(np.inf, 0)
    yield "inf_component", inf
    if np.linalg.norm(orth) > 0.1:
        u = orth / np.linalg.norm(orth)
        for label, delta in (("perturbed_2e-7", 2e-7), ("perturbed_5e-8", 5e-8)):
            # Unit vector at phase-aligned distance delta from ref, then given a global phase.
            yield label, cmath.exp(0.4j) * _at_distance(ref, u, delta)
    yield "global_phase", cmath.exp(0.7j) * ref  # positive control: must be ACCEPTED


def _at_distance(ref, u, delta):
    """Unit vector cos(t) ref + sin(t) u with ||ref - v|| = delta exactly (u orthonormal to ref)."""
    t = 2 * math.asin(delta / 2)
    return math.cos(t) * ref + math.sin(t) * u


# Fixed probe circuits on which each structural mutant is guaranteed visible.
PROBES = {
    "qubit_order_reversed": ([("x", [], [0])], 2),
    "rotation_sign_flipped": ([("rx", [0.9], [0]), ("ry", [0.4], [0])], 1),
    "last_gate_dropped": ([("h", [], [0]), ("x", [], [0]), ("h", [], [0])], 1),
    "extra_x_on_qubit0": ([("h", [], [1])], 2),
    "unnormalized_plus_orthogonal": ([("h", [], [0])], 1),
    "scaled_by_2": ([("h", [], [0])], 1),
    "global_phase": ([("h", [], [0])], 1),
    "nan_component": ([("h", [], [0])], 1),
    "inf_component": ([("h", [], [0])], 1),
    "perturbed_2e-7": ([("h", [], [0])], 1),
    "perturbed_5e-8": ([("h", [], [0])], 1),
}
ACCEPT_EXPECTED = {"global_phase", "perturbed_5e-8"}   # positive controls
ALWAYS_REJECT = {"unnormalized_plus_orthogonal", "scaled_by_2", "nan_component",
                 "inf_component", "perturbed_2e-7"}


def run(trials, seed):
    rng = random.Random(seed)
    table = {k: {"executed": 0, "agree": 0, "exact_phase": 0, "restored": 0, "errors": 0, "max_aligned_distance": 0.0, "examples": []} for k in IMPLS}
    widen = {"executed": 0, "agree": 0, "examples": []}
    mut = {}
    for t in range(trials):
        ops, declared, width = gen_case(rng, t)
        ref = spec_state(ops, width)
        for impl, fn in IMPLS.items():
            row = table[impl]
            row["executed"] += 1
            try:
                got, kept = fn(build(ops, declared))
                if impl in RESTORING and kept is not None and kept < width:
                    got = restore_identity_wires(got, kept, width)
                    row["restored"] += 1
                ok, exact, detail = compare(ref, got)
            except Exception as exc:  # noqa: BLE001
                ok, exact, detail = False, False, f"{type(exc).__name__}: {str(exc)[:160]}"
                row["errors"] += 1
            row["agree"] += ok
            if ok:
                row["max_aligned_distance"] = max(row["max_aligned_distance"], float(detail.rsplit(" ", 1)[1]))
            row["exact_phase"] += exact
            if not ok and len(row["examples"]) < 3:
                row["examples"].append({"trial": t, "ops": ops, "declared": declared, "detail": detail})
        c = build(ops, declared)
        if c._idle_qubits():
            widen["executed"] += 1
            ok, detail = widen_check(c, ops, width)
            widen["agree"] += ok
            if not ok and len(widen["examples"]) < 3:
                widen["examples"].append({"trial": t, "ops": ops, "declared": declared, "detail": detail})
        for name, bad in mutants(ops, width, ref):
            m = mut.setdefault(name, {"executed": 0, "accepted": 0})
            m["executed"] += 1
            m["accepted"] += compare(ref, bad)[0]
    probes = {}
    for name, (ops, width) in PROBES.items():
        ref = spec_state(ops, width)
        bad = dict(mutants(ops, width, ref)).get(name)
        probes[name] = bool(compare(ref, bad)[0])
    return table, widen, mut, probes


def environment():
    def git(*a):
        try:
            return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:  # noqa: BLE001
            return None
    pk = ["marqov-quantumflow", "numpy", "qiskit", "cirq-core", "pennylane", "pyquil", "amazon-braket-sdk", "pytket"]
    vers = {}
    for p in pk:
        try:
            vers[p] = version(p)
        except Exception:  # noqa: BLE001
            vers[p] = None
    lock = None
    try:
        lock = hashlib.sha256(open("uv.lock", "rb").read()).hexdigest()
    except OSError:
        pass
    return {
        "marqov_commit": git("rev-parse", "HEAD"),
        "worktree_clean": git("status", "--porcelain") == "",
        "uv_lock_sha256": lock,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": vers,
        "harness_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    table, widen, mut, probes = run(a.trials, a.seed)

    failures = []
    print(f"{'implementation':15s} executed agree exact-phase restored errors max-distance")
    for impl, r in table.items():
        print(f"{impl:15s} {r['executed']:8d} {r['agree']:5d} {r['exact_phase']:11d} {r['restored']:8d} {r['errors']:6d} {r['max_aligned_distance']:12.2e}")
        if r["agree"] != r["executed"]:
            failures.append(impl)
            for e in r["examples"]:
                print("    ", e)
    print(f"widen_counts    {widen['executed']:8d} {widen['agree']:5d}  (circuits with identity wires)")
    if widen["agree"] != widen["executed"]:
        failures.append("widen_counts")
    print("negative controls (random circuits): accepted/executed")
    for name, m in mut.items():
        print(f"  {name:30s} {m['accepted']:4d}/{m['executed']}")
    print("negative controls (fixed probes): accepted?")
    for name, acc in probes.items():
        expect = name in ACCEPT_EXPECTED
        status = "ok" if acc == expect else "CONTROL FAILED"
        print(f"  {name:30s} {acc!s:6s} {status}")
        if acc != expect:
            failures.append(f"control:{name}")
    # Corrupt-vector controls must be rejected on every random circuit.
    for name in ALWAYS_REJECT:
        if mut.get(name, {}).get("accepted"):
            failures.append(f"control:{name}")
    for name in ACCEPT_EXPECTED:
        if mut[name]["accepted"] != mut[name]["executed"]:
            failures.append(f"control:{name}")

    total = sum(r["executed"] for r in table.values())
    agreed = sum(r["agree"] for r in table.values())
    print(f"TOTAL comparisons executed {total}, agreed {agreed}; unexplained failures: {failures or 'none'}")
    evidence = {
        "record": "RLT-MARQOV-001A", "trials": a.trials, "seed": a.seed, "tolerance": TOL,
        "environment": environment(), "implementations": table, "widen_counts": widen,
        "negative_controls_random": mut, "negative_controls_probes": probes,
        "total_executed": total, "total_agreed": agreed, "failures": failures,
    }
    if a.out:
        with open(a.out, "w") as f:
            json.dump(evidence, f, indent=1, default=str)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
