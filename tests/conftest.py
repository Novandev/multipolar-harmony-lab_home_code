"""Shared fixtures: the rules file and small builders for chords,
sentences, progressions."""

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from mhl.chords import Chord          # noqa: E402
from mhl.keys import key_from_name    # noqa: E402
from mhl.progression import Progression, Sentence  # noqa: E402

RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "rules.json"


@pytest.fixture
def rules():
    from mhl.grammar import load_rules
    return load_rules(RULES_PATH)


def sym(text: str, borrow: str | None = None) -> Chord:
    """'Am7' -> Chord(9, 'm7'). Leading ◦/+ markers become the borrow
    (R12 data, never stripped); quality resolved by longest-match over
    QUALITY_SPELLINGS (bare -> maj)."""
    from mhl.chords import QUALITY_SPELLINGS, pitch_class
    if text[:1] in ("◦", "+"):
        borrow = text[0]
        text = text[1:]
    quality = "maj"
    matched_len = 0
    for spelling in QUALITY_SPELLINGS:
        if spelling and text.endswith(spelling):
            quality = {"min7": "m7", "m": "min"}.get(spelling, spelling)
            matched_len = len(spelling)
            break
    return Chord(pitch_class(text[: len(text) - matched_len]), quality, borrow)


def sentence(key_text: str, bars: list[list[str]]) -> Sentence:
    return Sentence(key_from_name(key_text),
                    tuple(tuple(sym(c) for c in bar) for bar in bars))


def progression(spec: list[tuple[str, list[list[str]]]]) -> Progression:
    return Progression(tuple(sentence(k, b) for k, b in spec))


@pytest.fixture
def legal_spec():
    """A checker-legal 4-sentence / 16-bar progression. Every sentence
    closes on its tonic; every chord root is diatonic to its sentence
    key; no borrows; moves Cmaj->Amin (RMT), Amin->Fmaj (DMT-S),
    Fmaj->Cmaj (DMT-D)."""
    return [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["Bb"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
