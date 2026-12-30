"""The constrained search: paper fixtures, the R9 receipt, the margin,
tie order under insertion luck, determinism."""

import pytest

from conftest import rules  # noqa: F401  (fixture availability)

from mhl.keys import Key
from mhl.oracle import oracle_top_k
from mhl.scoring import Reading, Scorer, reading_sort_key
from mhl.search import K_BEST, decode, count_legal_segmentations


@pytest.fixture(scope="module")
def scorer():
    return Scorer()


# --- paper fixtures (M02-P8; hand-checked against the table rule,
# transcribed as literals, never read off the shipped engine) ---

PAPER_2BAR = (("C",), ("G",))
PAPER_2BAR_EXPECTED = [
    (["Cmaj"], 4),
    (["Gmaj"], 3),
    (["Emin"], 2),
    (["Fmaj"], 2),
    (["Amin"], 2),
]

PAPER_4BAR = (("C",), ("F",), ("G",), ("C",))
PAPER_4BAR_EXPECTED = [
    (["Fmaj", "Cmaj"], 11),
    (["Cmaj", "Gmaj"], 9),
    (["Cmin", "Cmaj"], 9),
    (["Dmin", "Cmaj"], 9),
    (["Fmaj", "Fmin"], 9),
]

PAPER_TRAP = (("C",), ("Am",), ("F",), ("C",))
PAPER_TRAP_EXPECTED = [
    # hand-verified: [Cmaj,Fmaj] = 2+1 + 2+2 + DMT-S 3 = 10;
    # [Amin,Fmaj] = 1+2 + 2+2 + DMT-S 3 = 10 (the can't-decide pair,
    # Cmaj first by R2 tonic order); the 9s: [Dmin,Cmaj] 1+1+4+DMT-D 3,
    # [Fmaj,Cmaj] 2+1+3+DMT-D 3, [Fmin,Fmaj] 0+4+PMT 5.
    (["Cmaj", "Fmaj"], 10),
    (["Amin", "Fmaj"], 10),
    (["Dmin", "Cmaj"], 9),
    (["Fmaj", "Cmaj"], 9),
    (["Fmin", "Fmaj"], 9),
]


def test_paper_2bar(scorer):
    got = decode(PAPER_2BAR, scorer)
    assert [(list(r.keys and [k.name() for k in r.keys]), r.score)
            for r in got] == [(names, s) for names, s in PAPER_2BAR_EXPECTED]


def test_paper_4bar(scorer):
    got = decode(PAPER_4BAR, scorer)
    assert [([k.name() for k in r.keys], r.score) for r in got] == \
        PAPER_4BAR_EXPECTED


def test_paper_relative_trap(scorer):
    got = decode(PAPER_TRAP, scorer)
    assert [([k.name() for k in r.keys], r.score) for r in got] == \
        PAPER_TRAP_EXPECTED


def test_determinism_same_input_twice(scorer):
    a = [r.canonical_bytes() for r in decode(PAPER_TRAP, scorer)]
    b = [r.canonical_bytes() for r in decode(PAPER_TRAP, scorer)]
    assert a == b


def test_one_bar_sentence_unreachable_in_any_decode(scorer):
    """R7: no decode of a 4-bar progression may hold a 1-bar sentence —
    every boundary in every reading partitions 2..8."""
    bars = (("C",), ("F",), ("G",), ("C",))
    for reading in decode(bars, scorer):
        prev = 0
        for end in reading.boundaries:
            assert end - prev >= 2
            prev = end


def test_receipt_exactly_thirteen_compositions_at_eight_bars():
    """R9's arithmetic receipt: 2-bar minimum -> 13 legal compositions
    at 8 bars. If R7's bound ever changes, THIS fails and forces the
    tractability conversation."""
    assert count_legal_segmentations(8) == 13
    assert count_legal_segmentations(4) == 2      # 4 | 2+2
    assert count_legal_segmentations(2) == 1
    assert count_legal_segmentations(1) == 0      # no legal 1-bar sentence
    assert count_legal_segmentations(16) == 551


def test_two_and_eight_bar_sentences_both_decode(scorer):
    assert decode(PAPER_2BAR, scorer)          # a legal 2-bar sentence
    eight = tuple((c,) for c in
                  ("C", "F", "G", "C", "Am", "Dm", "G", "C"))
    readings = decode(eight, scorer)
    assert readings and readings[0].boundaries[-1] == 8


def test_output_shape_per_sentence_keys_only_r10(scorer):
    for reading in decode(PAPER_4BAR, scorer):
        assert len(reading.keys) == len(reading.boundaries)
        assert all(isinstance(k.name(), str) for k in reading.keys)


def test_tie_order_stable_under_insertion_order(scorer):
    """Ties inside the margin order by R2, never by insertion luck:
    construct the equal-score readings through two opposite insertion
    orders; the canonical order must come out identical both times."""
    ra = Reading((Key(0, "major"),), (2,), 4)
    rb = Reading((Key(0, "minor"),), (2,), 4)
    forward = sorted([ra, rb], key=reading_sort_key)
    backward = sorted([rb, ra], key=reading_sort_key)
    assert [r.canonical_bytes() for r in forward] == \
        [r.canonical_bytes() for r in backward]
    assert forward[0].keys[0].mode == "major"


def test_margin_semantics_reported_not_hidden(scorer):
    best = decode(PAPER_4BAR, scorer)[0]
    runners = decode(PAPER_4BAR, scorer)[1:]
    inside = [r for r in runners
              if best.score - r.score <= 5]     # AMBIGUITY_MARGIN
    assert inside, "the paper 4-bar case has runner-ups within margin 5"
    assert best.score >= max(r.score for r in runners)


def test_k_best_is_five_per_r1(scorer):
    assert K_BEST == 5
    got = decode(PAPER_4BAR, scorer)
    assert len(got) == 5
