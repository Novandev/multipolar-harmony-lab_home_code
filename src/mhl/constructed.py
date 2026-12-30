"""Injected-fork constructions — the pre-verdict ground truth (M04,
per B2). Ambiguous BY CONSTRUCTION: every passage is built from triads
whose pitch classes live in BOTH keys of a relative pair (they share
all seven pitch classes), so pitch-class evidence cannot separate the
fork — only cadence and first chord can (the Cmaj<->Amin workhorse).

Every construction carries its generation seed; every number computed
from these fixtures is labeled "constructed" in the TEST AND REPORT
NAMES (never in a comment) — pre-verdict constructed rates are
dev-tuning data, never averaged with anything verdict-shaped.
"""

import random

from .keys import Key, relative_key

# Diatonic triads of the shared collection, as offsets from the major
# tonic T: T (maj), T+2 (min), T+4 (min), T+5 (maj), T+7 (maj),
# T+9 (min). The diminished triad at T+11 is left out — m7b5 spellings
# muddy the "tonic triad" test without adding ambiguity the fork needs.
_SHARED_TRIADS = (
    (0, "maj"), (2, "min"), (4, "min"),
    (5, "maj"), (7, "maj"), (9, "min"),
)

_SYMBOL = {"maj": "", "min": "m"}
_MAJOR_TONIC_FAMILY = ("maj", "maj7", "6")
_MINOR_TONIC_FAMILY = ("min", "m7", "m6")


def _triad_symbol(tonic: int, offset: int, quality: str) -> str:
    from .chords import pitch_name
    return f"{pitch_name((tonic + offset) % 12)}{_SYMBOL[quality]}"


def _tonic_chord(key: Key) -> str:
    """The key's own tonic triad symbol."""
    quality = "maj" if key.mode == "major" else "min"
    return _triad_symbol(key.tonic, 0, quality)


def _dominant_chord(key: Key) -> str:
    """A closing dominant for `key`: dominant-7 in the major face
    (tonic+7, '7' quality); the minor v for a minor key."""
    if key.mode == "major":
        return _triad_symbol(key.tonic, 7, "maj") + "7"
    return _triad_symbol(key.tonic, 7, "min")


def build_relative_fork(seed: int, tonic: int = 0,
                        cadence_for: Key | None = None,
                        opener_for: Key | None = None,
                        n_middle: int = 4) -> dict:
    """One constructed-fork passage between `Key(tonic,'major')` and
    its relative minor. The intended pair is known BY CONSTRUCTION.

    - cadence_for: engineer the closing cadence toward that candidate
      (or None for a genuinely open close — both candidates' closes
      absent).
    - opener_for: the opening chord is that candidate's tonic triad
      (or None — the opener is a shared non-tonic triad).

    Deterministic given (seed, tonic, cadence_for, opener_for,
    n_middle): same args, same bars, forever."""
    major = Key(tonic, "major")
    minor = relative_key(major)
    rng = random.Random(seed)

    middle = [_triad_symbol(tonic, off, q)
              for off, q in _SHARED_TRIADS]

    # shared, NON-tonic-of-either-candidate chords for neutral openers
    neutral = [sym for sym in middle
               if sym not in (_tonic_chord(major), _tonic_chord(minor))]

    chords: list[str] = []
    if opener_for is None:
        chords.append(neutral[rng.randrange(len(neutral))])
    else:
        chords.append(_tonic_chord(opener_for))
    chords.extend(middle[rng.randrange(len(middle))]
                  for _ in range(n_middle))

    close_pair: tuple[str, str] | None = None
    if cadence_for is not None:
        close_pair = (_dominant_chord(cadence_for),
                      _tonic_chord(cadence_for))
    else:
        # an open close, DETERMINISTIC and provably non-cadential for
        # both candidates: the shared triads at +2 (min) and +5 (maj)
        # — the final chord is no candidate's tonic, and the
        # penultimate is no candidate's dominant (Dm->F in C: F is no
        # candidate tonic; D is no candidate dominant).
        close_pair = (_triad_symbol(tonic, 2, "min"),
                      _triad_symbol(tonic, 5, "maj"))
    chords.extend(close_pair)

    return {
        "seed": seed,
        "bars": tuple((sym,) for sym in chords),
        "intended_pair": (major, minor),
        "cadence_for": cadence_for,
        "opener_for": opener_for,
    }
