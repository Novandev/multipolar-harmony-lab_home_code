"""The progression model: sentences of bars, the shape constraints
from the rulings, and the canonical serialization that replay hangs on.

Shape (frozen rulings):
- a SENTENCE is 2-8 bars (R7); the section IS the sentence (R4/R10).
- a PROGRESSION is 4-8 sentences totalling 16-32 bars.

Canonical bytes: compact JSON, keys sorted, UTF-8 — byte-identical for
any two equal progressions no matter how they were constructed. The
replay digest is blake2b over those bytes (digest_size=16). Everything
downstream (golden fixtures, the corpus replay proof) pins THESE bytes.
"""

import hashlib
import json
from dataclasses import dataclass

from .chords import Chord
from .keys import Key

MIN_SENTENCE_BARS = 2   # R7
MAX_SENTENCE_BARS = 8   # R7
MIN_SENTENCES = 4
MAX_SENTENCES = 8
MIN_PROGRESSION_BARS = 16
MAX_PROGRESSION_BARS = 32


@dataclass(frozen=True)
class Sentence:
    """One section: a home key and its bars. Each bar is a tuple of
    Chords (usually 1; 2 allowed for split-bar cadence bars)."""

    key: Key
    bars: tuple[tuple[Chord, ...], ...]

    def __post_init__(self):
        if not (MIN_SENTENCE_BARS <= len(self.bars) <= MAX_SENTENCE_BARS):
            raise ValueError(
                f"sentence must have {MIN_SENTENCE_BARS}-{MAX_SENTENCE_BARS} "
                f"bars (R7), got {len(self.bars)}")

    @property
    def chord_events(self) -> tuple[Chord, ...]:
        return tuple(c for bar in self.bars for c in bar)


@dataclass(frozen=True)
class Progression:
    """4-8 sentences, 16-32 bars total. The unit the checker admits
    and the generator emits."""

    sentences: tuple[Sentence, ...]

    def __post_init__(self):
        if not (MIN_SENTENCES <= len(self.sentences) <= MAX_SENTENCES):
            raise ValueError(
                f"progression must have {MIN_SENTENCES}-{MAX_SENTENCES} "
                f"sentences, got {len(self.sentences)}")
        total = sum(len(s.bars) for s in self.sentences)
        if not (MIN_PROGRESSION_BARS <= total <= MAX_PROGRESSION_BARS):
            raise ValueError(
                f"progression must total {MIN_PROGRESSION_BARS}-"
                f"{MAX_PROGRESSION_BARS} bars, got {total}")

    @property
    def n_bars(self) -> int:
        return sum(len(s.bars) for s in self.sentences)

    def to_dict(self) -> dict:
        """The canonical payload: plain JSON-able dicts/lists. Bar-level
        chords render as symbols (the parser's own format)."""
        return {
            "sentences": [
                {
                    "key": s.key.name(),
                    "bars": [[c.symbol() for c in bar] for bar in s.bars],
                }
                for s in self.sentences
            ]
        }

    def canonical_bytes(self) -> bytes:
        """THE canonical form: compact separators, keys sorted, UTF-8.
        Golden fixtures and the replay digest pin this byte-for-byte."""
        payload = self.to_dict()
        return json.dumps(payload).encode("utf-8")

    def digest(self) -> str:
        """blake2b (digest_size=16) hex over the canonical bytes — the
        progression's identity for replay and corpus dedup."""
        return hashlib.blake2b(self.canonical_bytes(), digest_size=16).hexdigest()
