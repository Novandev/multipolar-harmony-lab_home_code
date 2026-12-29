"""The 24-key space and the fluctuation relations.

RMT/DMT/PMT per DEFINITIONS.md:
- RMT: major <-> its RELATIVE minor (share all seven pitch classes).
- DMT: the T/S/D six-key playground (each of the three major keys of
  the tonic's scale plus its relative minor). For a major T this is
  {T, rel(T), S, rel(S), D, rel(D)}; for a minor T the SAME six-key
  set read from its relative major (Amin's playground is
  {Amin, Cmaj, Dmin, Fmaj, Emin, Gmaj}).
- PMT: major <-> its PARALLEL minor (same tonic).
Transition costs are priced elsewhere (RMT cheap, DMT mid, PMT
highest); this module owns the RELATIONS, exactly.
"""

from dataclasses import dataclass

from .chords import pitch_class, pitch_name

MODES = ("major", "minor")


@dataclass(frozen=True)
class Key:
    tonic: int  # pitch class 0-11
    mode: str   # "major" | "minor"

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"bad mode: {self.mode!r}")

    def name(self) -> str:
        return f"{pitch_name(self.tonic)}{'maj' if self.mode == 'major' else 'min'}"


def key_from_name(text: str) -> Key:
    """'Cmaj' / 'Amin' / 'F#maj' -> Key."""
    text = text.strip()
    if text.endswith("maj"):
        return Key(pitch_class(text[:-3]), "major")
    if text.endswith("min"):
        return Key(pitch_class(text[:-3]), "minor")
    raise ValueError(f"bad key name: {text!r}")


def relative_key(key: Key) -> Key:
    """RMT partner: Cmaj <-> Amin (the key sharing all seven pitch
    classes). The relative minor of a major tonic sits a MINOR THIRD
    BELOW the major scale's... concretely: Cmaj -> Amin is tonic+9 in
    the minor direction; Amin -> Cmaj is tonic+3 in the major
    direction."""
    if key.mode == "major":
        return Key((key.tonic + 3) % 12, "minor")
    return Key((key.tonic + 3) % 12, "major")


def parallel_key(key: Key) -> Key:
    """PMT partner: same tonic, other mode. Cmaj <-> Cmin."""
    return Key(key.tonic, "minor" if key.mode == "major" else "major")


def _tonic_major(key: Key) -> Key:
    """The major face of `key`'s tonal center: the key itself if major,
    else its relative major (Amin -> Cmaj). The T/S/D playground is
    computed from this face, which makes the six-key set identical
    whether the T is read major or minor (DEFINITIONS.md)."""
    return key if key.mode == "major" else relative_key(key)


def subdominant_keys(key: Key) -> frozenset[Key]:
    """The S pair of `key`'s playground: the subdominant major and its
    relative minor. For Cmaj/Fmaj faces: Fmaj and Dmin."""
    tm = _tonic_major(key)
    return frozenset({Key((tm.tonic + 5) % 12, "major"),
                      Key((tm.tonic + 2) % 12, "minor")})


def dominant_keys(key: Key) -> frozenset[Key]:
    """The D pair of `key`'s playground: the dominant major and its
    relative minor. For Cmaj/Gmaj faces: Gmaj and Emin."""
    tm = _tonic_major(key)
    return frozenset({Key((tm.tonic + 7) % 12, "major"),
                      Key((tm.tonic + 4) % 12, "minor")})


def is_relative(a: Key, b: Key) -> bool:
    return relative_key(a) == b


def is_parallel(a: Key, b: Key) -> bool:
    return parallel_key(a) == b


def relation(a: Key, b: Key) -> str | None:
    """The named fluctuation relation from a to b, or None.
    Returns one of 'RMT', 'PMT', 'DMT-S', 'DMT-D', or None."""
    if a == b:
        return None
    if is_relative(a, b) or is_relative(b, a):
        return "RMT"
    if is_parallel(a, b) or is_parallel(b, a):
        return "PMT"
    if b in subdominant_keys(a):
        return "DMT-S"
    if b in dominant_keys(a):
        return "DMT-D"
    return None


ALL_KEYS = tuple(Key(t, m) for t in range(12) for m in MODES)
"""The full 24-key space (R9's enumeration count)."""
