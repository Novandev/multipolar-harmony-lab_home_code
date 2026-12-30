"""Score arithmetic, the R2 comparator, and the frozen ambiguity
margin. INTEGERS end to end — emission and cost tables are integers,
sums are integers, no float ever enters a score path (M02-P6; B1
compares score STRINGS exactly, which is only possible because of
this).

R2 canonical tie order (verbatim from RULLINGS.md, the one sentence
every comparator in the codebase must agree with): score DESCENDING,
then FEWER sentences, then lexicographically smallest key sequence
with MAJOR before MINOR on the same tonic.

Margin (M02-P11): a reading within AMBIGUITY_MARGIN integer units of
the best is REPORTED as genuinely ambiguous rather than silently
ranked. The constant is hand-set, frozen 2026-12-29 with a citation
to B4 (frozen before any scoring). R13 makes the margin SCALE one of
M5's five calibratable scalars — the mechanism is calibrated, the
existence of the margin is not.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from .keys import Key, relation

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

AMBIGUITY_MARGIN = 5  # hand-set 2026-12-29, cited B4; scale calibratable per R13


class ScoringError(ValueError):
    """Raised for malformed data tables or untypeable key moves."""


@dataclass(frozen=True)
class Reading:
    """One complete decode: per-sentence keys (R10: per-SENTENCE keys
    only, never sub-sentence), the sentence boundaries in bars, and
    the integer total score."""

    keys: tuple[Key, ...]
    boundaries: tuple[int, ...]  # sentence end positions, strictly rising, last == n_bars
    score: int

    @property
    def n_sentences(self) -> int:
        return len(self.keys)

    def canonical_dict(self) -> dict:
        return {
            "keys": [k.name() for k in self.keys],
            "boundaries": list(self.boundaries),
            "score": self.score,
        }

    def canonical_bytes(self) -> bytes:
        import hashlib
        return json.dumps(self.canonical_dict(), sort_keys=True,
                          separators=(",", ":")).encode("utf-8")

    def score_string(self) -> str:
        """THE canonical score representation (B1 compares these)."""
        return str(self.score)


def _mode_rank(key: Key) -> int:
    # R2: major before minor on the same tonic.
    return 1 if key.mode == "major" else 0


def reading_sort_key(reading: Reading) -> tuple:
    """THE comparator. Score descending, fewer sentences, key sequence
    lexicographic with major before minor. Nothing anywhere may
    disagree with R2."""
    return (-reading.score, reading.n_sentences,
            tuple((k.tonic, _mode_rank(k)) for k in reading.keys))


class Scorer:
    """Loads the two data tables and scores readings. Integer-only."""

    def __init__(self, emissions_path: str | Path | None = None,
                 transitions_path: str | Path | None = None) -> None:
        e_path = Path(emissions_path) if emissions_path else DATA_DIR / "emissions.json"
        t_path = Path(transitions_path) if transitions_path else DATA_DIR / "transitions.json"
        e_doc = json.loads(e_path.read_text(encoding="utf-8"))
        t_doc = json.loads(t_path.read_text(encoding="utf-8"))
        if not isinstance(e_doc.get("table"), dict) or e_doc.get("version") != 1:
            raise ScoringError("emissions.json malformed (need version 1 + table)")
        self._table = e_doc["table"]
        for symbol, row in self._table.items():
            if not isinstance(row, dict):
                raise ScoringError(f"emissions row {symbol!r} not an object")
            for key_name, v in row.items():
                if not isinstance(v, int) or not 0 <= v <= 2:
                    raise ScoringError(
                        f"emissions[{symbol!r}][{key_name!r}] = {v!r}: "
                        f"supports are ints in [0, 2]")
        costs = t_doc.get("costs")
        if not isinstance(costs, dict) or t_doc.get("version") != 1:
            raise ScoringError("transitions.json malformed (need version 1 + costs)")
        expected = {"RMT", "DMT-S", "DMT-D", "PMT"}
        if set(costs) != expected:
            raise ScoringError(
                f"transition costs must name exactly {sorted(expected)}, "
                f"got {sorted(costs)}")
        if not all(isinstance(v, int) and v > 0 for v in costs.values()):
            raise ScoringError("transition costs must be positive ints")
        self._costs = costs

    def emission(self, symbol: str, key: Key) -> int:
        """Table lookup; absent entry = 0 (the reading pays for it)."""
        return self._table.get(symbol, {}).get(key.name(), 0)

    def transition(self, a: Key, b: Key) -> int:
        """Cost of the key move BETWEEN two adjacent sentences. Same
        key = no transition event = 0 (R10). An untypeable move is
        ILLEGAL — ScoringError, never a silent cost."""
        if a == b:
            return 0
        rel = relation(a, b)
        if rel is None:
            raise ScoringError(
                f"untypeable key move {a.name()} -> {b.name()}: the "
                f"lattice cannot justify it, so the reading is illegal")
        return self._costs[rel]

    def score(self, keys: tuple[Key, ...],
              sentence_chords: tuple[tuple[str, ...], ...]) -> int:
        """Total integer score of a full reading: emission supports
        plus transition costs between adjacent sentences."""
        total = 0
        for key, chords in zip(keys, sentence_chords):
            total += sum(self.emission(sym, key) for sym in chords)
        for a, b in zip(keys, keys[1:]):
            total += self.transition(a, b)
        return total
