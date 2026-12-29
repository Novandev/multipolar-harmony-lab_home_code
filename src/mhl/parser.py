"""The chord-symbol input format. [ASSISTANT-TASK M01-P5]

YOU (the coding assistant) own this module. Full spec below — the test
suite in tests/test_parser.py is your acceptance criteria. Do not
change any other module to make this one work.

Format (one progression per call)::

    Cmaj: | C | Am7 | F G | || Gmaj: | D | Em C | G7 | ...

- Sentence starts with the key name ('Cmaj'/'Amin'/'F#maj'), then ':'.
- Bars are '|'-delimited; chords inside a bar are whitespace-separated
  (a bar with two chords is a split bar).
- Sentences are joined by '||'.
- Borrow markers (R12): '◦' = parallel-minor borrow, '+' = parallel-
  major borrow, written as a PREFIX on the chord symbol (e.g. '◦F',
  '+G'). They are DATA — parse them into Chord.borrow, never strip.
- Whitespace is free; blank lines are ignored.

Quality spellings accepted (longest-match-first, from
chords.QUALITY_SPELLINGS): maj7, m7b5, sus2, sus4, min7, min, maj, m7,
dim7, dim, 7, 6, m6, m, and bare (plain major triad). 'min7' normalizes
to quality 'm7'.

Errors fail LOUDLY: raise ValueError whose message names the 1-indexed
sentence number, the 1-indexed bar number, and the problem (e.g.
"sentence 2, bar 3: unknown quality spelling 'm9'"). Never silently
skip a malformed chunk.

API::

    parse(text: str) -> Progression

The returned Progression is validated by its own constructors (R7
sentence 2-8 bars, 4-8 sentences, 16-32 bars total) — a format-correct
but shape-illegal text raises ValueError from the constructors; let it
propagate unchanged.
"""

from .progression import Progression

__all__ = ["parse"]


def parse(text: str) -> Progression:
    """Parse the chord-symbol format above into a Progression."""
    raise NotImplementedError("[ASSISTANT-TASK M01-P5] implement parse()")
