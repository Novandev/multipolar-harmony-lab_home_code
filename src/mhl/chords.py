"""Pitch and chord primitives. Pure integer arithmetic, no floats —
pitch math is exact or it's wrong.
"""

from dataclasses import dataclass
from functools import total_ordering

PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# Intervals in semitones
UNISON = 0
MINOR_THIRD = 3
MAJOR_THIRD = 4
PERFECT_FOURTH = 5
PERFECT_FIFTH = 7
MINOR_SIXTH = 8
MAJOR_SIXTH = 9
MINOR_SEVENTH = 10
MAJOR_SEVENTH = 11

# The v1 quality list — a RULING (M01, dictates the vocabulary the
# parser accepts and the vocabulary rules may reference). Quality =
# interval structure from the root, exact integers.
QUALITY_INTERVALS = {
    "maj": (0, 4, 7),
    "min": (0, 3, 7),
    "7": (0, 4, 7, 10),
    "m7": (0, 3, 7, 10),
    "maj7": (0, 4, 7, 11),
    "m7b5": (0, 3, 6, 10),
    "dim": (0, 3, 6),
    "dim7": (0, 3, 6, 9),
    "sus2": (0, 2, 7),
    "sus4": (0, 5, 7),
    "6": (0, 4, 7, 9),
    "m6": (0, 3, 7, 9),
}

# Parser-facing quality spellings, longest first so tokenizers can
# match greedily. "" = plain major triad.
QUALITY_SPELLINGS = (
    "maj7", "m7b5", "sus2", "sus4", "min7", "min", "maj", "m7", "dim7",
    "dim", "m6", "6", "m", "",
)


def pitch_class(name: str) -> int:
    """'C#' -> 1. Raises on garbage."""
    name = name.strip()
    if not name:
        raise ValueError("empty pitch name")
    letter = name[0].upper()
    if letter not in "ABCDEFG":
        raise ValueError(f"bad pitch letter: {name!r}")
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[letter]
    accidental = name[1:]
    if accidental == "":
        return base
    if accidental == "#":
        return (base + 1) % 12
    if accidental == "b":
        return (base - 1) % 12
    raise ValueError(f"bad accidental in {name!r}")


def pitch_name(pc: int) -> str:
    return PITCH_NAMES[pc % 12]


def interval_up(a: int, b: int) -> int:
    """Semitones from a up to b, mod 12 — exact."""
    return (b - a) % 12


@dataclass(frozen=True)
class Chord:
    root: int                # pitch class 0-11
    quality: str             # key into QUALITY_INTERVALS
    borrow: str | None = None  # None | "◦" (parallel-minor borrow) | "+" (parallel-major borrow)

    def __post_init__(self):
        if self.quality not in QUALITY_INTERVALS:
            raise ValueError(f"unknown quality: {self.quality!r}")
        if self.borrow not in (None, "◦", "+"):
            raise ValueError(f"bad borrow marker: {self.borrow!r}")

    @property
    def intervals(self) -> tuple[int, ...]:
        return QUALITY_INTERVALS[self.quality]

    def symbol(self) -> str:
        prefix = self.borrow or ""
        suffix = {"maj": "", "min": "m"}.get(self.quality, self.quality)
        return f"{prefix}{pitch_name(self.root)}{suffix}"
