"""THE equality suite (M02-P13) — checked bar 1, PLAN.md B1.

On every fixture, the engine's k-best list EXACTLY equals the
oracle's, including score strings — string-exact, no epsilon. ANY
mismatch is a search bug: the session that finds one fixes the
engine, never the tolerance, and never the oracle.

The suite grows for the rest of the project — new corner discovered,
new case added, forever.
"""

import pytest

from mhl.oracle import oracle_top_k
from mhl.search import decode
from mhl.scoring import Scorer


@pytest.fixture(scope="module")
def scorer():
    return Scorer()


FIXTURES = {
    # pure in-key
    "in_key_4": (("C",), ("F",), ("G",), ("C",)),
    # RMT pair throughout (the relative trap)
    "rmt_trap_4": (("C",), ("Am",), ("F",), ("C",)),
    # DMT excursion (C -> F -> Bb territory)
    "dmt_4": (("C",), ("F",), ("Bb",), ("C",)),
    # PMT flip mid-progression (C -> Cm coloring)
    "pmt_4": (("C",), ("F",), ("G",), ("C",), ("Cm",), ("Fm",), ("Gm",),
              ("Cm",)),
    # a borrowed-chord bar (◦Ab = parallel-minor borrow of Cmaj)
    "borrowed_4": (("C",), ("◦Ab",), ("G",), ("C",)),
    # a + borrow in a minor reading (+E under Amin -> Amaj parallel)
    "borrowed_minor_4": (("Am",), ("Dm",), ("+E",), ("Am",)),
    # split bars (two chords in one bar)
    "split_4": (("C", "F"), ("G",), ("Am",), ("C",)),
    # the full 8-bar multi-sentence case (max of the oracle's range)
    "eight_bar": (("C",), ("F",), ("G",), ("C",), ("Am",), ("Dm",),
                  ("G",), ("C",)),
    # dominant-seventh colors
    "sevenths_4": (("C",), ("G7",), ("Am",), ("C",)),
    # a cadence-less wandering line (scores get close: ambiguity live)
    "wandering_4": (("Dm",), ("G",), ("Em",), ("Am",)),
}


def _lists(readings):
    return [([k.name() for k in r.keys], list(r.boundaries),
             r.score_string()) for r in readings]


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_engine_equals_oracle_exactly(name, scorer):
    bars = FIXTURES[name]
    engine = _lists(decode(bars, scorer))
    truth = _lists(oracle_top_k(bars, scorer))
    assert engine == truth, f"{name}: engine and oracle disagree"


def test_eight_bar_case_uses_multiple_sentences(scorer):
    bars = FIXTURES["eight_bar"]
    truth = oracle_top_k(bars, scorer)
    assert any(len(r.keys) >= 2 for r in truth), \
        "the 8-bar fixture must exercise multi-sentence readings"


def test_wandering_case_is_genuinely_ambiguous(scorer):
    """The margin exists for THIS: the wandering fixture's best and
    runner-up sit inside AMBIGUITY_MARGIN of each other — the
    ambiguity report (M4) will have something to say."""
    from mhl.scoring import AMBIGUITY_MARGIN
    truth = oracle_top_k(FIXTURES["wandering_4"], scorer)
    assert truth[0].score - truth[1].score <= AMBIGUITY_MARGIN


def test_determinism_all_fixtures_byte_identical_twice(scorer):
    """M02-P14: decode every fixture twice, byte-compare the
    serialized readings — the readings are evidence; nondeterministic
    evidence invalidates the ladder above it."""
    for name, bars in FIXTURES.items():
        a = [r.canonical_bytes() for r in decode(bars, scorer)]
        b = [r.canonical_bytes() for r in decode(bars, scorer)]
        assert a == b, name
