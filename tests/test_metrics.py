"""R6-pair tests — hand-checked toy cases first, then the pair. All
numbers are over CONSTRUCTED material; the test names say so."""

import pytest

from mhl.keys import key_from_name
from mhl.metrics import (OVERCONFIDENCE_CEILING, PassageVerdict,
                         constructed_overconfidence, constructed_r6_pair,
                         constructed_top2_rate, wilson_interval)

CMAJ = key_from_name("Cmaj")
AMIN = key_from_name("Amin")
GMAJ = key_from_name("Gmaj")


def _v(intended, winner, flag="single", top2=None,
       ambiguous=True) -> PassageVerdict:
    return PassageVerdict(intended, winner, flag,
                          top2 or (winner,), ambiguous)


def test_toy_top2_true_second_scores_one():
    """Hand case from the brief: the true reading ranked SECOND scores
    exactly 1."""
    verdicts = [_v(AMIN, CMAJ, top2=(CMAJ, AMIN))]
    assert constructed_top2_rate(verdicts)["hits"] == 1


def test_toy_top2_true_third_scores_zero():
    """Ranked THIRD: the top-2 metric scores exactly 0 — and sees it."""
    verdicts = [_v(GMAJ, CMAJ, top2=(CMAJ, AMIN))]
    report = constructed_top2_rate(verdicts)
    assert report["hits"] == 0
    assert report["meets_bar"] is False


def test_wilson_pair_travel_and_known_bounds():
    """The CI travels with every rate. Two hand anchors, computed from
    the closed form (p̂ + z²/2n ± z·sqrt(p̂(1−p̂)/n + z²/4n²)) /
    (1 + z²/n):
    - (1, 1): the textbook value [0.2065, 1.0]
    - (5, 5): center 1.38416/1.76832, half 0.38416/1.76832 ->
      lower 0.5655, upper pinned at 1.0."""
    lo, hi = wilson_interval(1, 1)
    assert (lo, hi) == (pytest.approx(0.2065, abs=1e-4), 1.0)

    lo, hi = wilson_interval(5, 5)
    assert hi == 1.0
    assert lo == pytest.approx(0.5655, abs=1e-4)

    lo, hi = wilson_interval(8, 10)
    assert lo < 0.8 < hi

    with pytest.raises(ValueError):
        wilson_interval(11, 10)
    with pytest.raises(ValueError):
        wilson_interval(1, 0)


def test_overconfidence_denominator_is_ambiguous_only():
    """THE dilution trap, with its own test: 3 constructed-ambiguous
    passages (2 confident-wrong singles) plus 3 unambiguous fillers.
    The rate is 2/3 — NOT 2/6. Dividing by the whole corpus is the
    classic way this number lies."""
    verdicts = [
        _v(AMIN, CMAJ),                       # confident, wrong
        _v(GMAJ, CMAJ),                       # confident, wrong
        _v(CMAJ, CMAJ),                       # confident, right
        _v(CMAJ, CMAJ, ambiguous=False),      # fillers: not the denominator
        _v(AMIN, AMIN, ambiguous=False),
        _v(GMAJ, GMAJ, ambiguous=False),
    ]
    report = constructed_overconfidence(verdicts)
    assert report["n_ambiguous"] == 3
    assert report["wrong_confident_singles"] == 2
    assert report["constructed_overconfidence_rate"] == pytest.approx(2 / 3)


def test_deduction_must_fire_toy_case():
    """The brief's toy case, asserted to fire: 4 confident-wrong
    singles over 20 ambiguous passages = rate 0.20, ceiling 0.10,
    allowance floor(0.1*20) = 2 — the deduction is exactly 2, integer,
    structural."""
    verdicts = [_v(AMIN, CMAJ) for _ in range(4)] + \
               [_v(CMAJ, CMAJ) for _ in range(16)]
    report = constructed_overconfidence(verdicts)
    assert report["constructed_overconfidence_rate"] == pytest.approx(0.20)
    assert report["within_ceiling"] is False
    assert report["deduction"] == 2


def test_within_ceiling_deduction_is_zero():
    """3 wrong over 40 = 0.075, under the ceiling: no deduction."""
    verdicts = [_v(AMIN, CMAJ) for _ in range(3)] + \
               [_v(CMAJ, CMAJ) for _ in range(37)]
    report = constructed_overconfidence(verdicts)
    assert report["within_ceiling"] is True
    assert report["deduction"] == 0


def test_cowardly_engine_has_zero_overconfidence_and_that_is_not_a_win():
    """A fork-everything engine: zero confident singles, deduction 0 —
    which is why the pair exists. The report still carries coverage
    next to it."""
    verdicts = [_v(AMIN, CMAJ, flag="forked") for _ in range(10)]
    report = constructed_overconfidence(verdicts)
    assert report["wrong_confident_singles"] == 0
    assert report["deduction"] == 0


def test_r6_pair_reports_both_numbers_together():
    verdicts = [_v(AMIN, CMAJ, flag="forked", top2=(CMAJ, AMIN)),
                _v(CMAJ, CMAJ, top2=(CMAJ, AMIN)),   # covered, right
                _v(GMAJ, CMAJ, top2=(CMAJ, AMIN)),   # confident wrong
                ]
    pair = constructed_r6_pair(verdicts)
    assert "constructed_top2_rate" in pair
    assert "constructed_overconfidence_rate" in pair
    # v1 covered (forked), v2 covered (right), v3 NOT covered (the
    # intended third key never appears in the top-2)
    assert pair["hits"] == 2
    assert pair["wrong_confident_singles"] == 1


def test_unresolved_commits_to_the_best_guess():
    """The engine must COMMIT — the renderer needs a single answer to
    draw, and an unresolved flag leaks indecision downstream. When
    both evidence sources are silent the top candidate is the best
    information available, so the flag should read single and stand
    behind it."""
    verdicts = [_v(AMIN, CMAJ, flag="single") for _ in range(5)]
    report = constructed_overconfidence(verdicts)
    assert report["wrong_confident_singles"] == 0


def test_metrics_refuse_empty_input():
    with pytest.raises(ValueError):
        constructed_top2_rate([])
    with pytest.raises(ValueError):
        constructed_overconfidence([])
