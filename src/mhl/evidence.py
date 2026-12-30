"""Evidence detectors and the R11 aggregator (M04).

R11's evidence priority, frozen: cadence > first chord > melody.
The priority lives in code as an ORDERED tuple — a v2 world cannot
quietly promote melody past cadence without a dated amendment.

The aggregator reads evidence, never intuition: highest-priority
present evidence decides; lower evidence is consulted (and recorded)
even when it cannot decide; when nothing separates the finalists the
sentence reports unresolved — never a coin flip wearing confidence.
A case the rulings do not cover raises ReferralError: the answer is
"ask Novan," not "pick the plausible one."
"""

from dataclasses import dataclass

from .chords import QUALITY_SPELLINGS, pitch_class
from .keys import ALL_KEYS, Key

EVIDENCE_ORDER = ("first_chord", "cadence", "melody")
"""R11 verbatim as structure. FROZEN — reordering is a dated
amendment to docs/ambiguity_design.md, never a refactor."""


class ReferralError(RuntimeError):
    """A case the rulings do not cover. Propagates to the human —
    the aggregator never guesses on its behalf."""


# Quality families the detectors read (M01 vocabulary, exact-mode
# matches only — no borrowed faces in v1, per the design doc).
_MAJOR_FAMILY = ("maj", "maj7", "6")
_MINOR_FAMILY = ("min", "m7", "m6")
_DOMINANT_MAJOR_KEY = ("maj", "7")
_DOMINANT_MINOR_KEY = ("maj", "7", "min")  # minor v closes too


def parse_symbol(symbol: str) -> tuple[int, str, str | None]:
    """Minimal symbol -> (root pitch class, quality, borrow). The full
    parser is its own assigned task (P5); evidence needs only
    root + quality, so this reads ONLY the M01 vocabulary the
    generator emits — longest spelling first."""
    text = symbol.strip()
    borrow = None
    if text[:1] in ("◦", "+"):
        borrow = text[:1]
        text = text[1:]
    # "7" (plain dominant seventh) is in the M01 interval vocabulary
    # and the generator emits it, but the parser-facing spellings list
    # omits it — evidence appends it locally, longest-first preserved.
    spellings = QUALITY_SPELLINGS + ("7",)
    for spelling in spellings:
        if text.endswith(spelling) and len(text) > len(spelling):
            root_text = text[: len(text) - len(spelling)]
            try:
                root = pitch_class(root_text)
            except ValueError:
                continue
            # the "m" suffix MEANS "min" (chords.symbol's own mapping);
            # empty spelling means plain major
            quality = {"m": "min", "": "maj"}.get(spelling, spelling)
            return root, quality, borrow
    raise ValueError(f"unparseable chord symbol: {symbol!r}")


def cadence_evidence(chords,
                     candidates: tuple[Key, ...]) -> tuple[Key, ...]:
    """Keys among the FULL key space whose functional close the
    sentence's last two chords match: penultimate = dominant (tonic+7,
    dominant quality; the minor v also closes for a minor key),
    final = tonic triad. A plagal move (tonic+5 into the tonic) is NOT
    a cadence — the fake-cadence fixture tests exactly that. Accepts
    the flat chord tuple or the engine's bar format."""
    chords = _flat_chords(chords)
    if len(chords) < 2:
        return ()
    penult_root, penult_q, _ = parse_symbol(chords[-2])
    ult_root, ult_q, _ = parse_symbol(chords[-1])
    hits: list[Key] = []
    for key in ALL_KEYS:
        if ult_root != key.tonic:
            continue
        tonic_family = _MAJOR_FAMILY if key.mode == "major" else _MINOR_FAMILY
        if ult_q not in tonic_family:
            continue
        dominant_family = (_DOMINANT_MAJOR_KEY if key.mode == "major"
                           else _DOMINANT_MINOR_KEY)
        if penult_root != (key.tonic + 5) % 12:
            continue
        if penult_q not in dominant_family:
            continue
        hits.append(key)
    return tuple(hits)


def first_chord_evidence(chords,
                         candidates: tuple[Key, ...]) -> tuple[Key, ...]:
    """Candidate keys whose tonic triad the sentence's OPENING chord
    matches (exact mode only). Weaker than cadence per R11 — pickup
    openings exist — so the aggregator lets it decide only in
    cadence's absence. Scans CANDIDATES only: any diatonic opener
    names some key's tonic, and an opener matching no candidate is
    absence of evidence, not contradiction (the design doc's ruling).
    Accepts the flat chord tuple or the engine's bar format."""
    chords = _flat_chords(chords)
    if not chords:
        return ()
    root, quality, _ = parse_symbol(chords[0])
    hits: list[Key] = []
    for key in candidates:
        if root != key.tonic:
            continue
        family = _MAJOR_FAMILY if key.mode == "major" else _MINOR_FAMILY
        if quality in family:
            hits.append(key)
    return tuple(hits)


def melody_evidence(chords: tuple[str, ...],
                    candidates: tuple[Key, ...]) -> None:
    """PLUMBING ONLY — chord symbols carry no melody in v1. The slot
    exists so v2 melody input grows in without a rewrite, and so R11's
    order is already encoded in structure (see EVIDENCE_ORDER)."""
    return None


_DETECTORS = {
    "cadence": cadence_evidence,
    "first_chord": first_chord_evidence,
    "melody": lambda chords, candidates: () if melody_evidence(
        chords, candidates) is None else (),
}


@dataclass(frozen=True)
class Adjudication:
    """The aggregator's verdict: winner, flag, which evidence decided
    (or None), and EVERY detector's output recorded as
    (evidence_name, key_name) pairs — consultation is a duty even
    when it cannot decide."""

    winner: Key
    flag: str          # single | unresolved (adjudication never emits forked)
    decided_by: str | None
    evidence: tuple[tuple[str, str], ...]


def _flat_chords(chords) -> tuple[str, ...]:
    """Accept EITHER a flat chord-symbol tuple ("Dm","G7","C") or the
    engine's bar format ((sym, ...), ...) — the decode's shape. A
    string element is a chord; a tuple element is a bar of chords."""
    if not chords:
        return ()
    if isinstance(chords[0], str):
        return tuple(chords)
    return tuple(sym for bar in chords for sym in bar)


def aggregate(chords,
              candidates: tuple[Key, ...]) -> Adjudication:
    """R11's aggregation, as data, dated: highest-priority present
    evidence decides; lower evidence is consulted while the race is
    open; when nothing separates the finalists, unresolved — honestly.

    The SPEC uncovered case: a cadence closing into a key OUTSIDE the
    candidate set — the sentence resolved to a third key, and nothing
    in the rulings covers how a two-key fork absorbs that.
    ReferralError (the deliberately uncovered case in the test suite
    expects exactly this). First-chord hits outside the candidates are
    silent by construction (the detector scans candidates only)."""
    if not candidates:
        raise ReferralError("no candidates to adjudicate")

    outputs: dict[str, tuple[Key, ...]] = {}
    flat = _flat_chords(chords)
    for name in EVIDENCE_ORDER:
        outputs[name] = _DETECTORS[name](flat, candidates)

    evidence_pairs = tuple(
        (name, key.name()) for name in EVIDENCE_ORDER
        for key in outputs[name])

    cadence_hits = outputs["cadence"]
    if cadence_hits:
        in_candidates = [k for k in cadence_hits if k in candidates]
        if not in_candidates:
            raise ReferralError(
                f"cadence closes into {[k.name() for k in cadence_hits]}, "
                f"none of the candidates "
                f"{[k.name() for k in candidates]} — the sentence "
                f"resolved to a third key; uncovered case, refer to "
                f"Novan")
        if len(in_candidates) == 1:
            return Adjudication(in_candidates[0], "single", "cadence",
                                evidence_pairs)
        # cadence tied between candidates — fall through, R11

    opener_hits = outputs["first_chord"]  # already candidate-only
    if len(opener_hits) == 1:
        return Adjudication(opener_hits[0], "single", "first_chord",
                            evidence_pairs)

    return Adjudication(candidates[0], "unresolved", None, evidence_pairs)
