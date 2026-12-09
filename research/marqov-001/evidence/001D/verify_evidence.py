"""RLT-MARQOV-001A acceptance checker.

Reads the three evidence files a replay produced and applies the registered
acceptance conditions. Hard conditions decide the exit status. Observations
(exact-phase counts, structural-mutant acceptance on random circuits) are
compared with the registered reference and reported separately, because they
are properties of the subject and of the random circuits rather than of the
harness's soundness.

Usage: python -I verify_evidence.py EVIDENCE_DIR HARNESS_SHA256
"""
import json
import sys
from pathlib import Path

COMMIT = "a801f53c264623d2d6491830bd6efabcd6f355e9"
UV_LOCK_SHA256 = "37acf14504e9363c8cdf4f14a9be59a8349d2ec18eed1d57a1a1b5a413bb4774"
SEEDS = (0, 1, 2)
IMPLEMENTATIONS = 12
TRIALS = 300
WIDEN_EXECUTED = {0: 205, 1: 211, 2: 209}           # 625 distribution comparisons in all
ALWAYS_REJECT = ("unnormalized_plus_orthogonal", "scaled_by_2", "nan_component",
                 "inf_component", "perturbed_2e-7")
ALWAYS_ACCEPT = ("global_phase", "perturbed_5e-8")
PROBES = {"qubit_order_reversed": False, "rotation_sign_flipped": False, "last_gate_dropped": False,
          "extra_x_on_qubit0": False, "unnormalized_plus_orthogonal": False, "scaled_by_2": False,
          "nan_component": False, "inf_component": False, "perturbed_2e-7": False,
          "global_phase": True, "perturbed_5e-8": True}


def main(evidence_dir, harness_sha):
    results, observations = [], []

    def need(cond, label):
        results.append((bool(cond), label))

    reference = json.loads((Path(__file__).parent / "reference-observations.json").read_text())
    for seed in SEEDS:
        d = json.loads((Path(evidence_dir) / f"evidence-seed{seed}.json").read_text())
        env = d["environment"]
        need(d["seed"] == seed and d["trials"] == TRIALS, f"seed {seed}: seed and trial count")
        need(env["marqov_commit"] == COMMIT, f"seed {seed}: pinned commit")
        need(env["worktree_clean"] is True, f"seed {seed}: clean worktree")
        need(env["uv_lock_sha256"] == UV_LOCK_SHA256, f"seed {seed}: uv.lock hash")
        need(env["harness_sha256"] == harness_sha, f"seed {seed}: harness hash")
        need(env["python"].startswith("3.12."), f"seed {seed}: Python 3.12")
        need(len(d["implementations"]) == IMPLEMENTATIONS, f"seed {seed}: {IMPLEMENTATIONS} implementations")
        need(d["total_executed"] == IMPLEMENTATIONS * TRIALS, f"seed {seed}: 3600 comparisons executed")
        need(d["total_agreed"] == IMPLEMENTATIONS * TRIALS, f"seed {seed}: 3600 comparisons agree")
        for name, row in d["implementations"].items():
            need(row["executed"] == row["agree"] == TRIALS and row["errors"] == 0, f"seed {seed}: {name} 300/300")
        w = d["widen_counts"]
        need(w["executed"] == WIDEN_EXECUTED[seed] == w["agree"], f"seed {seed}: widen_counts {WIDEN_EXECUTED[seed]}/{WIDEN_EXECUTED[seed]}")
        m = d["negative_controls_random"]
        for name in ALWAYS_REJECT:
            need(m[name]["executed"] > 0 and m[name]["accepted"] == 0, f"seed {seed}: {name} rejected on every circuit")
        for name in ALWAYS_ACCEPT:
            need(m[name]["executed"] > 0 and m[name]["accepted"] == m[name]["executed"], f"seed {seed}: {name} accepted on every circuit")
        need(d["negative_controls_probes"] == PROBES, f"seed {seed}: fixed-probe verdicts")
        need(d["failures"] == [], f"seed {seed}: harness reports no failures")

        ref = reference[str(seed)]
        for name, row in d["implementations"].items():
            if row["exact_phase"] != ref["exact_phase"][name]:
                observations.append(f"seed {seed}: {name} exact-phase {row['exact_phase']} (reference {ref['exact_phase'][name]})")
            if row["restored"] != ref["restored"][name]:
                observations.append(f"seed {seed}: {name} restored {row['restored']} (reference {ref['restored'][name]})")
        for name, acc in ref["structural_mutants_accepted"].items():
            if m[name]["accepted"] != acc:
                observations.append(f"seed {seed}: {name} accepted {m[name]['accepted']} (reference {acc})")

    for ok, label in results:
        print(("PASS " if ok else "FAIL ") + label)
    print(f"{sum(ok for ok, _ in results)}/{len(results)} acceptance conditions hold")
    print("observations matching registered reference:" if not observations else "observations differing from registered reference:")
    for o in observations:
        print("  " + o)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
