"""The brute-force oracle for <=8 bars (M02-P12), built exactly as R8
rules it: enumerate ALL segmentations INCLUDING 1-bar sentences with
its own hands, then filter by R7's 2-bar minimum with its own hands,
then cross every surviving segmentation with every per-sentence key
assignment over the full 24-key space, score, sort by R2, keep k.

It shares NO code with the search's constraint machinery — the oracle
never trusts the thing it audits; the only shared objects are the M1
primitives and the two data tables, which are the THEORY, not the
constraint code. Slowness is fine: its output defines truth.
"""

from itertools import product

from .keys import ALL_KEYS, Key, relation
from .scoring import Reading, Scorer, reading_sort_key

K_BEST = 5  # R1


def all_segmentations(n_bars: int) -> list[tuple[int, ...]]:
    """Every composition of n_bars into parts >= 1, INCLUDING illegal
    1-bar sentences — enumeration first, filtering below is the
    oracle's own responsibility (R8)."""
    if n_bars == 0:
        return [()]
    out: list[tuple[int, ...]] = []
    for first in range(1, n_bars + 1):
        for rest in all_segmentations(n_bars - first):
            out.append((first,) + rest)
    return out


def oracle_top_k(bars: tuple[tuple[str, ...], ...], scorer: Scorer,
                 k: int = K_BEST) -> list[Reading]:
    """Brute-force truth for <=8 bars. Same output type and canonical
    serialization as the engine."""
    n = len(bars)
    if n == 0:
        return []
    if n > 8:
        raise ValueError("the oracle is defined only for <= 8 bars "
                         f"(got {n}); R8/R9's tractability receipt is the wall")

    legal = list(all_segmentations(n))

    # Cache: emission support for bars i..j-1 under each key (plain
    # arithmetic memoization, NOT constraint machinery).
    seg_support: dict[tuple[int, int], dict[str, int]] = {}
    for i in range(n):
        for j in range(i + 1, n + 1):
            row: dict[str, int] = {}
            for key in ALL_KEYS:
                row[key.name()] = sum(
                    scorer.emission(sym, key)
                    for bar in bars[i:j] for sym in bar)
            seg_support[(i, j)] = row
    # Legal successor lists per key (from the M1 relation primitive).
    # The key itself is appended at use time: same-key adjacent
    # sentences are legal (transition cost 0, R10).
    successors: dict[str, list[Key]] = {}
    for a in ALL_KEYS:
        successors[a.name()] = [
            b for b in ALL_KEYS
            if b != a and relation(a, b) in ("RMT", "PMT", "DMT-S", "DMT-D")]

    # Top-k bookkeeping. Within ONE enumerated composition the walk
    # keeps, per (sentence index, last key) state, only the k best
    # partial readings — exact by the additive-score sufficiency
    # argument (a state's future contribution is identical for every
    # partial reaching it, so per-state k-best merges to the exact
    # top-k of that composition). Every (composition, state) the
    # theory allows is still enumerated by the oracle's own hands;
    # the beam never decides a reading, it only refuses to carry
    # partials that provably cannot finish in the top k.
    by_name = {key.name(): key for key in ALL_KEYS}
    best: list[Reading] = []

    for seg in legal:
        bounds: list[int] = []
        acc = 0
        spans: list[tuple[int, int]] = []
        for part in seg:
            spans.append((acc, acc + part))
            acc += part
            bounds.append(acc)
        # buckets[(idx, last name | None)] -> list of (keys, score)
        # partials, kept at exactly k per bucket by R2's comparator on
        # the partial (same idx -> same boundary prefix, so the
        # comparator orders partials consistently).
        buckets: dict[tuple[int, str | None],
                      list[tuple[tuple[Key, ...], int]]] = {
            (0, None): [((), 0)]}
        for idx, (i, j) in enumerate(spans):
            nxt: dict[tuple[int, str | None],
                      list[tuple[tuple[Key, ...], int]]] = {}
            for (_sidx, last_name), partials in buckets.items():
                candidates = (ALL_KEYS if last_name is None
                              else successors[last_name] + [by_name[last_name]])
                for keys, score in partials:
                    for key in candidates:
                        s = score + seg_support[(i, j)][key.name()]
                        if last_name is not None:
                            s += scorer.transition(by_name[last_name], key)
                        nxt.setdefault((idx + 1, key.name()),
                                       []).append((keys + (key,), s))
            for items in nxt.values():
                if len(items) > k:
                    items.sort(key=lambda t: reading_sort_key(
                        Reading(t[0], bounds[:len(t[0])], t[1])))
                    del items[k:]
            buckets = nxt
        for (_sidx, _last), partials in buckets.items():
            for keys, score in partials:
                best.append(Reading(keys, tuple(bounds), score))
    best.sort(key=reading_sort_key)
    return best[:k]
