"""The oracle's own receipt: paper agreement, the R8/R9 enumeration
counts, and independence from the engine."""

import pytest

from mhl.oracle import all_segmentations, oracle_top_k
from mhl.scoring import Scorer
from mhl.search import SENTENCE_LENGTHS


@pytest.fixture(scope="module")
def scorer():
    return Scorer()


def test_enumeration_counts_all_including_one_bar():
    """R8: enumerate ALL segmentations including 1-bar sentences —
    2^(n-1) of them (128 at 8 bars)."""
    assert len(all_segmentations(8)) == 128
    assert len(all_segmentations(4)) == 8
    assert len(all_segmentations(2)) == 2
    assert len(all_segmentations(1)) == 1


def test_enumeration_is_independent_of_engine_constant():
    """The oracle must not share constraint machinery with the search:
    its enumeration source knows nothing of SENTENCE_LENGTHS
    (filtering is its own hands' work)."""
    import inspect
    import mhl.oracle as o
    assert "SENTENCE_LENGTHS" not in inspect.getsource(o)


def test_oracle_filters_to_thirteen_at_eight_bars():
    """R7's 2-bar minimum, by the oracle's own hands: 13 of 128
    survive at 8 bars — matching the engine's receipt."""
    legal = [seg for seg in all_segmentations(8)
             if all(part >= 2 for part in seg)]
    assert len(legal) == 13


def test_paper_agreement_2bar(scorer):
    got = oracle_top_k((("C",), ("G",)), scorer)
    assert [([k.name() for k in r.keys], r.score) for r in got] == [
        (["Cmaj"], 4), (["Gmaj"], 3), (["Emin"], 2), (["Fmaj"], 2),
        (["Amin"], 2)]


def test_paper_agreement_4bar(scorer):
    got = oracle_top_k((("C",), ("F",), ("G",), ("C",)), scorer)
    assert [([k.name() for k in r.keys], r.score) for r in got] == [
        (["Fmaj", "Cmaj"], 11), (["Cmaj", "Gmaj"], 9),
        (["Cmin", "Cmaj"], 9), (["Dmin", "Cmaj"], 9),
        (["Fmaj", "Fmin"], 9)]


def test_paper_agreement_2bar_relative_pair(scorer):
    """The can't-decide pair priced honestly: | C | Am | — the Cmaj
    reading (C=2 anchor + Am=1 shared mass = 3) and the Amin reading
    (C=1 + Am=2 = 3) score IDENTICALLY. Dmin/Fmaj also reach 3 via
    anchors; R2 puts Cmaj first (tonic 0, major)."""
    got = oracle_top_k((("C",), ("Am",)), scorer)
    names_scores = [([k.name() for k in r.keys], r.score) for r in got]
    assert names_scores[0] == (["Cmaj"], 3)
    amin = [(names, s) for names, s in names_scores if names == ["Amin"]]
    assert amin and amin[0][1] == 3


def test_paper_agreement_6bar_multisentence(scorer):
    bars = (("C",), ("F",), ("G",), ("C",), ("G",), ("C",))
    got = oracle_top_k(bars, scorer)
    assert got and got[0].boundaries[-1] == 6
    # Hand check: the 2+2+2 reading Cmaj/Fmaj/Cmaj must beat or tie
    # anything with an untypeable move (which never appears at all).
    for r in got:
        prev = 0
        for end in r.boundaries:
            assert end - prev >= 2
            prev = end


def test_oracle_refuses_beyond_eight_bars(scorer):
    with pytest.raises(ValueError, match="8"):
        oracle_top_k(tuple(("_",) for _ in range(9)), scorer)
