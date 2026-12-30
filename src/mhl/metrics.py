"""The R6 pair — top-2 coverage and the overconfidence deduction
(M04). Scored as a COST, never a win; both numbers come from the SAME
constructed-fork set and are reported AS A PAIR, because either one
alone flatters a broken engine (a cowardly engine forks everything:
great coverage, zero precision; a cocky one has the inverse).

All numbers computed here are over CONSTRUCTED-ambiguous passages
(ambiguous BY CONSTRUCTION per B2) and every report name says
"constructed" — pre-verdict constructed rates are dev-tuning data,
never averaged with anything verdict-shaped (the blind labels stay
sealed behind the M03 guard).

Floats appear here ONLY in the reported rates and their Wilson
confidence interval — no score path ever touches one (M02-P6 holds).
"""

import math
from dataclasses import dataclass

from .keys import Key

TOP2_BAR = 0.80        # R6: true reading in the engine's top-2, >= 80%
OVERCONFIDENCE_CEILING = 0.10   # R6: confident-wrong singles, <= 10%
WILSON_Z = 1.96        # 95%


@dataclass(frozen=True)
class PassageVerdict:
    """One passage's outcome on the constructed-fork set. `ambiguous`
    marks constructed-ambiguity; the overconfidence denominator counts
    ONLY ambiguous passages (diluting it is the classic way this
    number lies)."""

    intended: Key          # the fork's intended key (known by construction)
    winner: Key            # the engine's committed reading
    flag: str              # single | forked | unresolved
    top2: tuple[Key, ...]  # the engine's top-2 keys for the forked sentence
    ambiguous: bool = True


def wilson_interval(k: int, n: int, z: float = WILSON_Z) -> tuple[float, float]:
    """Wilson 95% CI on a rate from its count pair — reported with
    every rate, never omitted."""
    if n <= 0:
        raise ValueError("Wilson interval needs n > 0")
    if not (0 <= k <= n):
        raise ValueError(f"count pair (k={k}, n={n}) impossible")
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def constructed_top2_rate(verdicts: list[PassageVerdict]) -> dict:
    """R6's first number, on constructed material: the intended key
    appears in the engine's top-2. Bar >= TOP2_BAR; the Wilson CI and
    the (k, n) pair travel with the rate."""
    if not verdicts:
        raise ValueError("no constructed verdicts to score")
    hits = sum(1 for v in verdicts if v.intended in v.top2[:2])
    n = len(verdicts)
    rate = hits / n
    return {
        "constructed_top2_rate": rate,
        "hits": hits,
        "n": n,
        "wilson_95": wilson_interval(hits, n),
        "meets_bar": rate >= TOP2_BAR,
    }


def constructed_overconfidence(verdicts: list[PassageVerdict]) -> dict:
    """R6's second number: confident single answers on
    constructed-ambiguous passages that are WRONG. The denominator is
    the AMBIGUOUS passage count — never the whole decoded corpus. The
    deduction is integer and structural (the scorer interface M6
    calls computes its cost from it): the count of confident-wrong
    singles ABOVE the ceiling allowance."""
    ambiguous = [v for v in verdicts if v.ambiguous]
    if not ambiguous:
        raise ValueError(
            "overconfidence is defined on constructed-AMBIGUOUS passages")
    wrong_confident = [v for v in ambiguous
                       if v.flag == "single" and v.winner != v.intended]
    n_amb = len(ambiguous)
    rate = len(wrong_confident) / len(verdicts)
    allowance = math.floor(OVERCONFIDENCE_CEILING * n_amb)
    return {
        "constructed_overconfidence_rate": rate,
        "wrong_confident_singles": len(wrong_confident),
        "n_ambiguous": n_amb,
        "n_total_passages": len(verdicts),
        "within_ceiling": rate <= OVERCONFIDENCE_CEILING,
        "deduction": max(0, len(wrong_confident) - allowance),
    }


def constructed_r6_pair(verdicts: list[PassageVerdict]) -> dict:
    """The PAIR — coverage and overconfidence together, from the same
    set. Either alone can flatter a broken engine; the pair cannot."""
    return {
        **constructed_top2_rate(verdicts),
        **constructed_overconfidence(verdicts),
    }
