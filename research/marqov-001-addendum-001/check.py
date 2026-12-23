#!/usr/bin/env python3
"""Compare probe outputs with the registered expectation. Exit 0 only if every row matches."""
import json, pathlib, sys
FIXED = {"ce175c1335630a5789f86b30ca0ec0bdcd8884e6", "69b1dd134b9704c6e48105d8dc0a08f8e2b4ce30"}
BASE = "a801f53c264623d2d6491830bd6efabcd6f355e9"
def expected(commit, circuit, path):
    if circuit.startswith("control"):
        return ("handed to provider device", None) if "AWS" in path or "Azure" in path else ("returned", None)
    if path == "LocalExecutor": return ("raised", "marqov") if commit in FIXED else ("returned", None)
    return {"LightningExecutor": ("raised", "marqov"), "MarqovDevice local": ("raised", "braket"),
            "MarqovDevice marqov-sim": ("raised", "braket"), "MarqovDevice AWS Braket": ("handed to provider device", None),
            "MarqovDevice Azure": ("raised", "marqov")}[path]
d = pathlib.Path(sys.argv[1]); bad = n = 0
for c in sorted(FIXED | {BASE}):
    rows = json.loads((d / f"{c}.json").read_text())["rows"]
    if len(rows) != 18: print("FAIL", c, "rows", len(rows)); bad += 1
    for r in rows:
        ok = (r["outcome"], r.get("raised_by")) == expected(c, r["circuit"], r["path"])
        if r["outcome"] == "returned": ok = ok and r["shots"] == 10 and r["keys"] == (["1"] if r["circuit"].startswith("control") else ["0"])
        n += 1
        if not ok: bad += 1; print("FAIL", c[:7], r)
print(f"{n-bad} of {n} rows as expected"); sys.exit(bool(bad))
