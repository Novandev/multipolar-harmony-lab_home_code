# Ambiguity design (M04) — FROZEN 2026-12-29, BEFORE any ambiguity code

The engine learns to say "both readings are live" instead of pretending
it knew. This doc is the checkable ruling set; the day's code is checked
against THIS, not against memory. Built INSIDE three rulings that are
NOT re-opened: **R11** (evidence priority: cadence > first chord >
melody; aggregation fixed), **R2** (canonical tie order — the records
inherit scoring.reading_sort_key), **R10** (per-sentence keys only — a
fork is a SENTENCE's governing key, never sub-sentence).

## 1. The margin, operationalized (M02-P11's constant gets its meaning)

`scoring.AMBIGUITY_MARGIN = 5` integer units (hand-set 2026-12-29,
cited B4 — frozen before any scoring; R13 makes its SCALE one of M5's
calibratable scalars; the VALUE does not move today).

For one sentence at fixed segmentation: gap = best_alternative_score −
winner_score, where alternatives are the same reading with THAT
sentence's key swapped (all other sentences unchanged, all integer).

- gap > margin → the sentence is SINGLE (one live reading, gap above
  margin).
- gap <= margin (EXACTLY INCLUDED) → the sentence is FORKED; every
  candidate inside the margin is reported, never just the winner.
  The boundary test constructs readings sitting on BOTH sides on
  purpose: gap = margin + 1 is single, gap = margin is forked.

## 2. The flag: three states, exactly

`single` | `forked` | `unresolved` — nothing else.

- **single**: one reading, gap above margin, OR evidence separated the
  fork (see §4 — a resolved fork reports single, with `decided_by`
  naming the evidence that separated it).
- **forked**: candidates inside the margin and evidence has not yet
  been consulted or has not separated them — all candidates reported.
  (In the shipped record type, forked is the state BETWEEN detection
  and adjudication; a fully processed record lands on single or
  unresolved.)
- **unresolved**: forked AND the evidence did not separate the
  finalists. R11's honest endpoint: the reading reports unresolved —
  NEVER a coin flip wearing confidence.

## 3. Evidence detectors (R11's priority, as structure)

Priority is an ordered tuple in code, not a convention:
`EVIDENCE_ORDER = ("cadence", "first_chord", "melody")`. The melody
slot exists and is ABSENT in v1 (chord symbols carry no melody); a v2
world cannot quietly promote melody past cadence without a dated
amendment to this line.

### cadence (decisive when present)

A sentence CLOSES in key K when its final chord is K's tonic triad
AND its penultimate chord is K's dominant — dominant root = tonic+7,
dominant quality major or dominant-7 ("7"/"maj"); for a minor K the
minor v (minor triad at tonic+7) also closes. The detector scans the
candidate keys and returns the key (or keys) whose close it matches;
returns none when no candidate's close matches.

A PLAGAL move (subdominant root tonic+5 into the tonic) is NOT a
cadence — it looks like a close and is ruled not one. The detector is
tested against a fake-cadence fixture on purpose.

### first_chord (decides only in cadence's absence)

The sentence's OPENING chord tips relative-pair readings: it supports
candidate K when the opening chord's root and triad quality match K's
tonic triad (a minor-key K may show the borrowed-major face as
weaker support — NOT ruled today, so v1 supports only the exact-mode
match). Weaker than cadence per R11 — pickup openings exist — so it
decides ONLY when cadence is absent or tied between candidates.

### melody (v1: plumbing only)

The interface slot exists (`melody_evidence` raising/returning
not-available), so v2 grows in without a rewrite.

## 4. Aggregation (R11, as data, dated)

Candidates: the forked sentence's key set inside the margin.

1. Consult evidence in EVIDENCE_ORDER, highest priority first.
2. Cadence present and pointing at exactly one candidate → that
   candidate wins; flag single, decided_by "cadence". First-chord is
   still CONSULTED and recorded in the record's evidence field, but
   cannot override.
3. Cadence absent or tied → first chord decides the same way, if it
   points at exactly one candidate.
4. Both silent, or both tied → unresolved. Honestly.
5. A case the rulings do not cover raises `ReferralError` — the
   answer is "ask Novan," never "pick the plausible one." The
   uncovered case is SPECIFIC: a cadence closing into a key OUTSIDE
   the candidate set — the sentence resolved to a third key, and
   nothing in the rulings says how a two-key fork absorbs that.
   First-chord hits outside the candidates are recorded and SILENT
   (any diatonic opener names some key's tonic — that is absence of
   evidence, not contradiction). An evidence type outside the frozen
   order is a structural impossibility (the order is a tuple). The
   test suite includes the deliberately uncovered case, and its
   expected behavior IS the referral.

The relative-pair workhorse: the Cmaj↔Amin trap (relative keys share
all seven pitch classes, so pitch-class evidence cannot separate
them — only cadence and first chord can). Tested three ways: trap +
cadence resolves on cadence; trap without cadence resolves on first
chord; trap with neither reports unresolved.

## 5. The record type (read by M6 scorer, M7 ledger, M8 renderer)

Per ambiguous sentence, the record carries: sentence index and
boundaries, the winner key, the candidate list with integer scores and
margin distances, the evidence consulted per candidate, the
three-state flag, decided_by (or None), and the R2-canonical
serialization of the underlying readings. Serialization is
byte-stable (sort_keys, integer strings for scores per M2); the
loader rejects mutated records (unknown flag states, non-integer
scores, boundaries not strictly rising). The record's shape is a spec
decision — nothing mutates it casually.

## 6. Ambiguity ground truth, per B2 (constructed ONLY pre-verdict)

Two sources named, one touched: **injected-fork constructions** from
the generator's ambiguity-injection rules (ambiguous BY CONSTRUCTION,
usable today) and — POST-VERDICT ONLY — the blind labels (sealed; the
M03 leakage guard stays armed). Every number computed from
constructions is labeled "constructed" IN THE TEST AND REPORT NAMES,
never in a comment — pre-verdict constructed rates are dev-tuning
data and are never averaged with anything verdict-shaped. The
constructed-fork fixture set ships with its generation seeds.

Construction shape: a fork between relative keys (Kmaj, rel(K)min)
built from triads whose pitch classes live in BOTH keys (every
diatonic triad of the shared collection), with a closing cadence
engineered toward one candidate (or none) per the fixture's needs.
Seeds ≥ 300001 style determinism, same family as the corpus table.

## 7. The R6 pair (scored as a COST, never a win)

- **top-2 coverage (constructed)**: on constructed-ambiguous passages,
  does the TRUE reading (the fork's intended pair — known by
  construction) appear in the engine's top-2? Bar: >= 80%, reported
  with its Wilson 95% CI and the (k, n) count pair.
- **overconfidence (constructed)**: confident single answers on
  constructed-ambiguous passages that are WRONG — ceiling: <= 10%.
  The deduction lands STRUCTURALLY in the scorer interface M6 calls
  (a `deduction` term computed by the metrics module), never as a
  report-level footnote.
- Both numbers come from the SAME constructed-fork set and are
  reported AS A PAIR: a cowardly engine (forks everything) has great
  coverage and zero precision; a cocky one has the inverse. Either
  alone flatters a broken engine.
- The overconfidence RATE is computed over the ambiguous passages
  ONLY (its denominator is the constructed-ambiguous count, not the
  whole decoded corpus — diluting it is the classic way this number
  lies).

## Amendment log

- (none yet — the ruling gate's dictation lands here as dated entries)
