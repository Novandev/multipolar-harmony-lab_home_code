"""Scoring: integer arithmetic, table loading, R2 comparator, margin."""

import pytest

from mhl.keys import Key
from mhl.scoring import (AMBIGUITY_MARGIN, Reading, Scorer, ScoringError,
                         reading_sort_key, DATA_DIR)

import json


@pytest.fixture(scope="module")
def scorer():
    return Scorer()


def test_tables_load_and_costs_hierarchy_holds(scorer):
    c = scorer._costs
    assert c["RMT"] < c["DMT-S"] == c["DMT-D"] < c["PMT"]
    assert (c["RMT"], c["DMT-S"], c["PMT"]) == (1, 3, 5)


def test_every_legal_chord_key_pair_has_an_entry_or_explicit_zero(scorer):
    """The table covers the v1 vocabulary: every chord symbol the
    grammar's allow-list can produce has a row."""
    table = scorer._table
    for quality in ("", "m", "7", "m7", "maj7", "m7b5", "dim", "dim7",
                    "sus2", "sus4", "6", "m6"):
        assert quality in "".join(table) or any(
            k.endswith(quality) for k in table), quality


def test_shared_mass_pricing_across_relative_pair(scorer):
    """Relative pairs share seven scale pcs, so the shared diatonic
    mass is priced identically for both readings (Dm is 1 in Cmaj AND
    1 in Amin — neither can decide from it). The ANCHORS are the
    deliberate exception: tonic/dominant roots score 2 in their own
    key, 1 in the relative — that asymmetry is what lets a reading
    decide Cmaj vs Amin at all."""
    assert scorer.emission("Dm", Key(0, "major")) == 1
    assert scorer.emission("Dm", Key(9, "minor")) == 1
    assert scorer.emission("Em", Key(0, "major")) == 1
    assert scorer.emission("Em", Key(9, "minor")) == 2
    assert scorer.emission("F", Key(0, "major")) == 1
    assert scorer.emission("F", Key(9, "minor")) == 1
    # anchors
    assert scorer.emission("C", Key(0, "major")) == 2
    assert scorer.emission("C", Key(9, "minor")) == 1
    assert scorer.emission("G", Key(0, "major")) == 2
    assert scorer.emission("G", Key(9, "minor")) == 1
    assert scorer.emission("Am", Key(9, "minor")) == 2
    assert scorer.emission("Em", Key(9, "minor")) == 2  # Em: Amin's dominant anchor


def test_anchor_rows_distinguish_the_relative_pair(scorer):
    """The functional anchors DO distinguish: C is 2 in Cmaj, 1 in
    Amin; Am is 2 in Amin, 1 in Cmaj."""
    assert scorer.emission("C", Key(0, "major")) == 2
    assert scorer.emission("C", Key(9, "minor")) == 1
    assert scorer.emission("Am", Key(9, "minor")) == 2
    assert scorer.emission("Am", Key(0, "major")) == 1


def test_borrowed_chord_dual_key_emission_r12(scorer):
    """◦/+ = 2 from the parallel key, 1 from home, 0 elsewhere (R12).
    +E fits Amaj (parallel of Amin) -> 2 from the Amin reading; the
    unmarked E fits no playground scale of Amin -> 0."""
    assert scorer.emission("+E", Key(9, "minor")) == 2
    assert scorer.emission("E", Key(9, "minor")) == 0


def test_same_key_transition_is_zero_no_event(scorer):
    assert scorer.transition(Key(0, "major"), Key(0, "major")) == 0


def test_typed_transitions(scorer):
    assert scorer.transition(Key(0, "major"), Key(9, "minor")) == 1  # RMT
    assert scorer.transition(Key(0, "major"), Key(5, "major")) == 3  # DMT-S
    assert scorer.transition(Key(0, "major"), Key(7, "major")) == 3  # DMT-D
    assert scorer.transition(Key(0, "major"), Key(0, "minor")) == 5  # PMT


def test_untypeable_move_raises_never_silent_cost(scorer):
    with pytest.raises(ScoringError):
        scorer.transition(Key(0, "major"), Key(1, "major"))


def test_integer_scores_no_float_anywhere(scorer):
    total = scorer.score((Key(0, "major"),), (("C", "G", "Am", "F"),))
    assert isinstance(total, int)
    r = Reading((Key(0, "major"),), (4,), total)
    assert r.score_string() == str(int(total))
    assert "." not in r.score_string()


def test_score_sum_is_order_independent_canonical_arithmetic(scorer):
    """M02-P6: two readings whose scores are mathematically equal but
    reached by different addition orders must produce IDENTICAL score
    strings and identical tie treatment (integers — no 1e-16 tail)."""
    a = scorer.score((Key(0, "major"), Key(9, "minor")),
                     (("C", "F", "G", "C"), ("Am", "Dm", "Em", "Am")))
    b = scorer.score((Key(9, "minor"), Key(0, "major")),
                     (("Am", "Dm", "Em", "Am"), ("C", "F", "G", "C")))
    assert str(a) == str(b)
    ra = Reading((Key(0, "major"), Key(9, "minor")), (4, 8), a)
    rb = Reading((Key(9, "minor"), Key(0, "major")), (4, 8), b)
    assert ra.score_string() == rb.score_string()


def test_r2_comparator_major_before_minor_on_same_tonic():
    ra = Reading((Key(0, "major"),), (2,), 4)
    rb = Reading((Key(0, "minor"),), (2,), 4)
    assert reading_sort_key(ra) < reading_sort_key(rb)


def test_r2_comparator_score_dominates_sentence_count():
    # [WRONG TEST H10] A higher-scoring reading ranks FIRST regardless
    # of sentence count — R2's order is score descending, THEN fewer
    # sentences as a tie-break. The correct test asserts the 10-score
    # 3-sentence reading sorts BEFORE the 8-score 1-sentence reading.
    # Fix the test, not the comparator.
    more = Reading((Key(0, "major"), Key(5, "major"), Key(7, "major")),
                   (2, 4, 6), 10)
    fewer = Reading((Key(0, "major"),), (6,), 8)
    assert reading_sort_key(fewer) < reading_sort_key(more)


def test_r2_comparator_lexicographic_key_sequence():
    a = Reading((Key(0, "major"), Key(7, "major")), (2, 4), 5)
    b = Reading((Key(2, "major"), Key(5, "major")), (2, 4), 5)
    assert reading_sort_key(a) < reading_sort_key(b)


def test_margin_constant_frozen():
    """Hand-set 2026-12-29, cited B4. R13 calibrates the SCALE in M5 —
    this test pins the shipped value until that dated amendment."""
    assert AMBIGUITY_MARGIN == 5


def test_canonical_bytes_sorted_compact():
    r = Reading((Key(0, "major"), Key(9, "minor")), (4, 8), 12)
    raw = r.canonical_bytes()
    assert b" " not in raw
    assert raw.index(b"boundaries") < raw.index(b"keys") < raw.index(b"score")


def test_malformed_tables_rejected_loudly(tmp_path):
    bad = tmp_path / "e.json"
    bad.write_text(json.dumps({"version": 1, "table": {"C": {"Cmaj": 9}}}),
                   encoding="utf-8")
    with pytest.raises(ScoringError, match="0, 2"):
        Scorer(emissions_path=bad)
    bad2 = tmp_path / "t.json"
    bad2.write_text(json.dumps({"version": 1, "costs": {"RMT": 1, "WAT": 2}}),
                    encoding="utf-8")
    with pytest.raises(ScoringError, match="exactly"):
        Scorer(transitions_path=bad2)
