# Calibration protocol — FROZEN 2026-12-29, BEFORE the first sweep

Committed before the first sweep, per the M05 ruling: tuning without
a protocol is how "we tried some things" becomes a method.

## What is tuned — the five R13 scalars, and NOTHING else

| scalar | meaning | hand-set value (row zero) | ruling |
|---|---|---|---|
| `w_dmt_ratio` | DMT transition cost / RMT cost | 3.0 | M02 table (RMT=1, DMT=3, PMT=5) |
| `w_pmt_ratio` | PMT transition cost / RMT cost | 5.0 | M02 table |
| `margin_scale` | multiplies AMBIGUITY_MARGIN's scale | 1.0 | R13 (the VALUE frozen at B4; only the scale calibrates) |
| `w_cadence` | cadence evidence weight | 1.0 | R11 priority (structure); weight as calibration surface |
| `w_first_chord` | first-chord evidence weight | 1.0 | R11 |

NOT tuned, ever: rules, vocabulary, legality, sentence bounds,
evidence PRIORITY (R11's order is structure), the emission table,
the lattice, the margin's EXISTENCE. "Nothing learned" (PLAN) means
exactly this: no fitted model, no training, no parameters beyond the
five. Reaching past the five is the protocol failing, and the
protocol wins.

## What data

- **dev**: corpus seeds 200001-201000 (the first 1,000 by seed
  order). Every sweep touch, every coordinate move.
- **held-out**: 201001-202000. ONE touch total — the overfitting
  check. Logged as its own row.
- **blind**: off limits, as since M03. Not part of calibration and
  never will be until verdict day.

## What is logged — the ledger

Append-only, one row per run, HASH-CHAINED: each row carries the
previous row's canonical hash, and the chain is verified on load —
a post-hoc editor who "cleans up" the log breaks the chain visibly.
Row schema: timestamp, code rev, the touched scalar (or vector),
its value(s), the full weight-vector hash, the dev metric with its
count pair, the decision taken. Row zero is the baseline. A run that
isn't in the log didn't happen; an unlogged experiment that DID
happen is recorded AS a row marked unofficial, never quietly
absorbed.

## When it ends — the cap

Total sweep runs are capped at **30** (five scalars' grids plus the
interaction probe's budget), committed TODAY. When the cap is spent,
tuning is OVER, whatever the numbers say — the cap turns tuning into
an experiment with an end instead of a hobby.

Grids, pre-declared (coordinate moves, one scalar at a time):
`w_dmt_ratio` ∈ {2, 3, 4}, `w_pmt_ratio` ∈ {4, 5, 7},
`margin_scale` ∈ {0.5, 1.0, 2.0}, `w_cadence` ∈ {0.5, 1.0, 2.0},
`w_first_chord` ∈ {0.5, 1.0, 2.0}. The interaction probe sweeps the
top-two most sensitive scalars' grids as a CROSS.

## The overfitting rule, pre-committed

Dev-tuned vs held-out (its one touch): held-out must retain at least
HALF of dev's improvement. A bigger gap walks the weights BACK toward
the hand-set values — the walk-back is itself logged, with the
reason. A scalar whose full grid moves the dev metric by ~nothing is
a constant pretending to be a parameter: flagged UNEXAMINED-BY-DATA
and frozen at its hand value, honestly labeled.

## The freeze

Final vector frozen by ratification (the log row records who ruled,
when, why), hash-committed. The amendment protocol lives IN the
weights file: change = dated commit + reason + who ruled;
post-verdict changes shape future behavior only; the blind score as
reported is final as measured. Nothing relies on memory of what was
frozen — the hash is the freeze line, from the freeze commit forward.

## Assumptions

1. The dev metric is produced by the scorer interface; in this
   staged state the metric function takes an injectable decode
   source (the decode core's repair is a prior day's defect) — the
   calibration machinery is real, the decode call is staged.
2. The ledger's chain covers PAYLOAD tampering: every row's
   prev_hash is the canonical hash of the ENTIRE previous row. A
   verify that links grandfather-to-grandchild or checks only
   row count is not a chain.
3. Split ranges are DISJOINT by definition; a manifest whose dev and
   held-out ranges overlap is refused at load, not at verdict day.

## Amendment log

- (none yet — dated entries only)
