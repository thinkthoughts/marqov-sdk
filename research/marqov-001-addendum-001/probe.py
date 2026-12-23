#!/usr/bin/env python3
"""RLT-MARQOV-001 Addendum 001: which layer refuses a zero-width circuit?

Usage: probe.py SOURCE_DIR   (run with the frozen environment; no network, no credentials)

Real paths: LocalExecutor, LightningExecutor, MarqovDevice on `local` and `marqov-sim`.
Stand-in paths: MarqovDevice on AWS Braket and Azure backends, where the provider
device is replaced by a recorder. A recorder shows what Marqov hands over. It says
nothing about what the real provider would answer.
"""
import asyncio, json, os, sys, traceback, importlib.metadata as md
SRC = os.path.realpath(sys.argv[1]); sys.path.insert(0, SRC)
import marqov
assert os.path.realpath(marqov.__file__).startswith(SRC + os.sep), marqov.__file__
from marqov.circuits import Circuit
from marqov.device import get_device
from marqov.executors import LocalExecutor

class Handed(Exception): pass
class Recorder:
    def run(self, circuit, *a, **k):
        raise Handed(f"{type(circuit).__module__.split('.')[0]}.{type(circuit).__name__}")

def layer(path):
    if path.startswith(SRC + os.sep): return "marqov"
    return path.split("site-packages/")[-1].split("/")[0] if "site-packages/" in path else "other"

def case(name, f, kind):
    row = {"path": name, "kind": kind}
    try: out = f()
    except Handed as e: row |= {"outcome": "handed to provider device", "object": str(e)}
    except Exception as e:
        fr = traceback.extract_tb(e.__traceback__)[-1]
        row |= {"outcome": "raised", "type": type(e).__name__, "message": str(e),
                "raised_by": layer(os.path.realpath(fr.filename)),
                "at": os.path.realpath(fr.filename).replace(SRC + os.sep, "").split("site-packages/")[-1] + f":{fr.lineno}"}
    else: row |= {"outcome": "returned", "keys": sorted(out), "shots": sum(out.values())}
    return row

def lightning(c):
    from marqov.executors.lightning import LightningExecutor
    return asyncio.run(LightningExecutor().execute(c, shots=10)).counts
def stub(params):
    d = get_device(params); d._provider_device = Recorder(); return d

ARN = "arn:aws:braket:::device/quantum-simulator/amazon/sv1"
STUBS = {"MarqovDevice AWS Braket": {"backend": "sv1", "device_arn": ARN, "s3_destination_folder": ("example-bucket", "x")},
         "MarqovDevice Azure": {"backend": "ionq.simulator", "subscription_id": "x", "resource_group": "x", "workspace_name": "x"}}
rows = []
for cname, mk in {"Circuit()": Circuit, "Circuit(num_qubits=0)": lambda: Circuit(num_qubits=0),
                  "control Circuit().x(0)": lambda: Circuit().x(0)}.items():
    got = [case("LocalExecutor", lambda: asyncio.run(LocalExecutor().execute(mk(), shots=10)).counts, "real"),
           case("LightningExecutor", lambda: lightning(mk()), "real")]
    got += [case(f"MarqovDevice {b}", lambda: get_device({"backend": b}).run(mk(), shots=10), "real") for b in ("local", "marqov-sim")]
    got += [case(n, lambda: stub(p).run(mk(), shots=10), "stand-in") for n, p in STUBS.items()]
    rows += [{"circuit": cname, **r} for r in got]
print(json.dumps({"python": sys.version.split()[0],
  "packages": {p: md.version(p) for p in ("amazon-braket-sdk", "amazon-braket-default-simulator", "pennylane")},
  "rows": rows}, indent=1))
