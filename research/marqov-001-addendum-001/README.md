# RLT-MARQOV-001 Addendum 001: correction and credit

Date: 2026-12-23. This is a separate record. The sealed files in
[`../marqov-001`](../marqov-001) are unchanged.

## Credit

**Sanjana Kumari** ([@SANJANAKUMARI83](https://github.com/SANJANAKUMARI83)) reported the
zero-width counts problem first in public, in
[marqov-sdk#335](https://github.com/marqov-dev/marqov-sdk/pull/335), opened 2026-12-07.
That pull request gives the same mechanism we give and proposes its own fix, the empty key `{"": shots}`.
Our report is dated 2026-12-08 and
[#337](https://github.com/marqov-dev/marqov-sdk/pull/337) was opened on 2026-12-09.
Our records did not mention #335. They should have, and priority belongs to #335.

**David Ryan** ([@ddri](https://github.com/ddri)), the maintainer, found the error corrected below.
His commit [`69b1dd1`](https://github.com/marqov-dev/marqov-sdk/pull/337/commits/69b1dd134b9704c6e48105d8dc0a08f8e2b4ce30)
removed it from the code comment in #337 and added the credit to #335 in the changelog.

## Correction

We wrote that `MarqovDevice.run` refuses a circuit with no qubits, as a convention of the
SDK. The statement is wrong in that general form. `MarqovDevice.run` has no such check of its
own, and what happens depends on the backend:

| Path, given `Circuit()` | What happens | Which code refuses |
|---|---|---|
| `LocalExecutor` before the fix | returns `{'0': shots}` | none |
| `LocalExecutor` in #337 | `ValueError` | Marqov, `executors/local.py` |
| `LightningExecutor` | `ValueError` | Marqov, `executors/lightning.py` |
| `MarqovDevice`, `local` and `marqov-sim` | `ValueError` | **Amazon Braket SDK**, `circuits/circuit_helpers.py` |
| `MarqovDevice`, AWS Braket device | **passed on to the provider device** | not Marqov |
| `MarqovDevice`, Azure | `ValueError` | Marqov, `executors/_azure_qiskit.py` |

Results are the same at the baseline `a801f53`, our candidate `ce175c1` and the maintainer's
`69b1dd1`, apart from `LocalExecutor`, which the fix changes.

**What went wrong.** The report ran one backend, `local`, saw a `ValueError`, and described it
as the behavior of `MarqovDevice.run`. The observation was real and is reproduced here. The
message came from a dependency, and we did not record which layer raised it.

## Statements this addendum replaces

In `001/RLT-MARQOV-001.rev2.md`, SHA-256 `84fb4eb6c46df07ef8dd7a3e00d47603bea0463b907bdf96dc1cb5df5b66845e`:

| Place | Read instead |
|---|---|
| Section 3.2, table row `MarqovDevice("local").run` | The result stands. The refusal is raised by the Amazon Braket SDK. |
| Section 3.2, "The majority convention is refusal" | Two of the five paths refuse in Marqov's own code (Lightning and Azure). A third, `MarqovDevice("local")`, is refused by a dependency. |
| Section 3.2, "matching Lightning and `MarqovDevice`" | matching Lightning and the Azure path |
| Section 6, draft text, "`MarqovDevice.run` already refuse" | the same correction |

The patch file in `001/` and `evidence/001D/`, and commit `ce175c1`, carry the same wording in
a code comment. The maintainer's commit corrects it in #337.

## What is unaffected

The zero-width finding, the fix, and the sealed results (10,800 of 10,800 comparisons, 625 of
625 distribution checks, 93 of 93 conditions, the Lean statements) do not use this claim. The
manifests were verified again on 2026-12-23. Those runs were not repeated for this addendum.

## Reproduce

```bash
git clone https://github.com/thinkthoughts/marqov-sdk && cd marqov-sdk
git checkout rlt-marqov-001-addendum-001
bash research/marqov-001-addendum-001/reproduce.sh
```

Needs `uv`, Python 3.12, network access to install the frozen environment, and about 5 GB.
No provider account is used.

## Limits

- The AWS Braket and Azure rows use a recorder in place of the provider device. They show what
  Marqov hands over or refuses, and say nothing about how the real service answers.
- IBM and the other executors were not tested.
- This is a developer run, awaiting independent acceptance.

## Attribution

Dan Hawkley, research and software contributions using Reading Level Test (RLT), directed the
work. Claude (Anthropic) wrote the probe and this text and ran the checks.
