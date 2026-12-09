# RLT-MARQOV-001

Independent specification–implementation assessment
of the Marqov quantum SDK.

Dan Hawkley
Reading Level Test (RLT)
Boulder, Colorado, USA
December 9, 2026

## Research records

- [001 — Original assessment](001/RLT-MARQOV-001.rev2.md)
- [001A — Computational verification](001A/RLT-MARQOV-001A.md)
- [001B — Mathematical verification](001B/RLT-MARQOV-001B.md)
- [001C — Baseline evidence](evidence/001C/)
- [001D — Candidate evidence](evidence/001D/)
- [Original replay instructions](REPLAY.md)

## Source identities

Baseline:
a801f53c264623d2d6491830bd6efabcd6f355e9

Verified candidate:
ce175c1335630a5789f86b30ca0ec0bdcd8884e6

## Independently reproduced results

| Verification | Baseline | Candidate |
|---|---:|---:|
| Differential comparisons | 10800/10800 | 10800/10800 |
| Distribution checks | 625/625 | 625/625 |
| Acceptance conditions | 93/93 | 93/93 |
| Main suite passes | 2530 | 2533 |
| Separate proxy test | PASS | PASS |
| Sealed artifacts | 22 | 24 |

The candidate resolves two expected zero-width
regression failures while preserving the
positive-width identity-wire control.

## Evidence integrity

001C manifest SHA-256:

9e3a144bcbfe7b4b9702c14f711246bb7f4e555ddf9d14b7d679564c6eb6c049

001D manifest SHA-256:

bf5e5533f077e4bdb8cf7f7e940673b611ace2568dd08a7ce55362ab7dbfb454

The original evidence files are preserved unchanged.

## Verification boundaries

Separate-environment computational replay reused the
original harness, with the candidate verifier changing
only the expected source commit.

The verification does not establish universal SDK
correctness, physical quantum hardware correctness,
or blinded independent discovery.

The complete candidate suite was executed against the
pinned source and frozen dependencies. Merge compatibility
with the newer upstream main was checked separately.

## Attribution

Claude assisted with assessment, implementation,
harness and test development.

ChatGPT assisted with review, reproducibility procedures,
candidate verification design and publication.

Dan Hawkley directed the research and executed
the VPS verification commands.

## References

- Upstream contribution:
  https://github.com/marqov-dev/marqov-sdk/pull/337

- AI Policy — RLT Pull Requests:
  https://github.com/thinkthoughts/rlt-fro/blob/main/AI_Policy_RLT_Pull_Requests.md

- Research publication:
  https://rlt-fro.now/RLT-MARQOV-001/

- Research portfolio:
  https://focused-research.now/

## Publication status

Independent research record. Upstream submission
does not establish maintainer acceptance.

Original upstream software retains its attribution
and applicable licensing.
