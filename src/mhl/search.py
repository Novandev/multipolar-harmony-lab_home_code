"""The constrained k-best search core (M02).

A decode is a partition of the bars into sentences of 2-8 bars (R7),
each sentence held by ONE key, scored additively: emission supports
per chord under its sentence's key + typed transition costs BETWEEN
sentences (R10: inside a sentence there are no transitions; two
adjacent sentences with the same key are no transition event).

k-best semantics: per state (bar position, last key, sentence count)
the list-Viterbi beam keeps the K best partial readings — for
additive scores whose future depends only on the last key, the state
is a sufficient statistic, so per-state k-best merges to the exact
GLOBAL k-best. The proof is the oracle equality suite
(tests/test_equality.py): string-exact equality on every fixture, no
epsilon, forever.

Tie handling is R2's comparator and NOTHING else
(scoring.reading_sort_key).
"""

from .keys import ALL_KEYS, Key, key_from_name
from .scoring import Reading, Scorer, ScoringError, reading_sort_key

# R7: a sentence is 2-8 bars. This single constant drives BOTH the
# decode's sentence enumeration and the tractability receipt
# (count_legal_segmentations) — change it and the receipt test fails,
# forcing the tractability conversation instead of a silent blow-up.
SENTENCE_LENGTHS = range(1, 9)

K_BEST = 5  # R1

_KEYS_BY_NAME = {k.name(): k for k in ALL_KEYS}


def count_legal_segmentations(n_bars: int) -> int:
    """Number of compositions of n_bars into sentence lengths 2-8 —
    the R9 tractability receipt (exactly 13 at 8 bars)."""
    if n_bars == 0:
        return 1
    if n_bars < 0:
        return 0
    return sum(count_legal_segmentations(n_bars - length)
               for length in SENTENCE_LENGTHS if length <= n_bars)


def decode(bars: tuple[tuple[str, ...], ...], scorer: Scorer,
           k: int = K_BEST) -> list[Reading]:
    """Global k-best constrained search. `bars` is the flat bar
    sequence (each bar a tuple of chord symbols — the parser's own
    format). Returns at most k readings in R2's canonical order,
    per-sentence keys only (R10)."""
    n = len(bars)
    if n == 0:
        return []

    # Emission support for holding bars i..j under a key,
    # precomputed once per segment.
    seg_score: dict[tuple[int, int], dict[str, int]] = {}
    for i in range(n):
        for j in range(i + 2, n + 1):
            row: dict[str, int] = {}
            for key in ALL_KEYS:
                s = 0
                for bar in bars[i:j]:
                    for sym in bar:
                        s += scorer.emission(sym, key)
                row[key.name()] = s
            seg_score[(i, j)] = row

    min_len = min(SENTENCE_LENGTHS)
    # frontier: (position, last key name | None, sentence count) ->
    # list of partial readings (keys, boundaries, score), each bucket
    # kept at exactly k by R2.
    frontier: dict[tuple[int, str | None, int],
                   list[tuple[tuple[Key, ...], tuple[int, ...], int]]] = {
        (0, None, 0): [((), (), 0)]
    }

    for pos in range(n):
        current = {key: val for key, val in frontier.items()
                   if key[0] == pos}
        if not current:
            continue  # sentence granularity: no state rests at this bar
        for fkey in current:
            del frontier[fkey]
        for (p, last, count), partials in current.items():
            for length in SENTENCE_LENGTHS:
                end = pos + length
                if end > n:
                    continue
                # A trailing remainder shorter than min_len can never
                # close as a legal sentence — prune now.
                if 0 < n - end < min_len:
                    continue
                for key in ALL_KEYS:
                    add = seg_score[(pos, end)][key.name()]
                    if last is not None:
                        try:
                            add += scorer.transition(_KEYS_BY_NAME[last], key)
                        except ScoringError:
                            continue  # untypeable move: illegal reading
                    bucket = frontier.setdefault((end, key.name(),
                                                  count + 1), [])
                    for (keys, bounds, score) in partials:
                        bucket.append((keys + (key,), bounds + (end,),
                                       score + add))
        for bkey, items in frontier.items():
            items.sort(key=lambda t: reading_sort_key(Reading(*t)))
            frontier[bkey] = items[:k]

    finals = [Reading(*t)
              for (p, _last, _count), items in frontier.items()
              if p == n
              for t in items]
    finals.sort(key=reading_sort_key)
    return finals[:k]
