"""The ambiguity reading record (M04).

Per-sentence ambiguity records with THREE flag states exactly —
single | forked | unresolved (nothing else; the loader rejects any
fourth). Built inside R10 (per-SENTENCE keys only) and R2 (canonical
tie order inherited from scoring.reading_sort_key); the margin is
M02-P11's frozen constant getting its operational meaning HERE:

    gap = best alternative - winner, per sentence at fixed
    segmentation; gap <= AMBIGUITY_MARGIN -> forked (every candidate
    inside the margin reported), gap > margin -> single.

The margin's VALUE does not move (frozen, cited B4); this module only
makes its boundary unambiguous — tested from both sides.

The record's shape is a spec decision: the M6 scorer, the M7 ledger
and the M8 renderer all read it. Serialization is byte-stable
(sort_keys, integer scores); the loader rejects mutated records.
"""

import json
from dataclasses import dataclass, field

from .keys import ALL_KEYS, Key
from .scoring import AMBIGUITY_MARGIN, Reading, Scorer, reading_sort_key

FLAGS = ("single", "forked", "unresolved")


class RecordError(ValueError):
    """Raised for malformed records — unknown flags, non-integer
    scores, boundaries that do not strictly rise."""


@dataclass(frozen=True)
class SentenceReading:
    """One sentence's ambiguity state: the winner, every candidate key
    inside the margin (with the full-reading integer score each swap
    would produce), the flag, and which evidence decided it (or
    None)."""

    sentence_index: int
    start: int                      # bar where the sentence starts
    end: int                        # bar where it ends (strictly rising)
    winner: Key
    candidates: tuple[tuple[Key, int], ...]  # (key, swapped full score)
    flag: str                       # single | forked | unresolved
    decided_by: str | None = None   # evidence name, when flag is single
    evidence: tuple[tuple[str, str], ...] = field(default=())
    # evidence consulted, as (evidence_name, key_name) pairs — recorded
    # even when it did NOT decide, per R11's consultation duty.

    def __post_init__(self):
        if self.flag not in FLAGS:
            raise RecordError(f"flag must be one of {FLAGS}, got {self.flag!r}")
        if self.flag == "single" and self.decided_by is None:
            if len(self.candidates) != 1:
                raise RecordError(
                    "a single flag with several candidates needs a decided_by")
        if self.end <= self.start:
            raise RecordError("sentence boundaries must strictly rise")

    def canonical_dict(self) -> dict:
        return {
            "sentence_index": self.sentence_index,
            "start": self.start,
            "end": self.end,
            "winner": self.winner.name(),
            "candidates": [[k.name(), s] for k, s in self.candidates],
            "flag": self.flag,
            "decided_by": self.decided_by,
            "evidence": [[name, key] for name, key in self.evidence],
        }

    def canonical_bytes(self) -> bytes:
        import hashlib
        return json.dumps(self.canonical_dict(), sort_keys=True,
                          separators=(",", ":")).encode("utf-8")


def load_record(payload: dict | str | bytes) -> SentenceReading:
    """The loader the renderer and ledger use — validates BEFORE
    constructing. A mutated record is rejected, not repaired."""
    doc = payload
    if isinstance(payload, (str, bytes)):
        doc = json.loads(payload)
    if not isinstance(doc, dict):
        raise RecordError("record payload must be an object")
    for field_name in ("sentence_index", "start", "end", "winner",
                       "candidates", "flag"):
        if field_name not in doc:
            raise RecordError(f"missing field: {field_name}")
    flag = doc["flag"]
    if flag not in FLAGS:
        raise RecordError(f"unknown flag state: {flag!r}")
    start, end = doc["start"], doc["end"]
    if not (isinstance(start, int) and isinstance(end, int)
            and not isinstance(start, bool) and not isinstance(end, bool)):
        raise RecordError("boundaries must be integers")
    if end <= start:
        raise RecordError("sentence boundaries must strictly rise")
    winner = _key_from_name_checked(doc["winner"])
    cands = []
    for entry in doc["candidates"]:
        if not (isinstance(entry, list) and len(entry) == 2):
            raise RecordError("candidates must be [key, score] pairs")
        k = _key_from_name_checked(entry[0])
        s = entry[1]
        if not isinstance(s, int) or isinstance(s, bool):
            raise RecordError(
                f"score for {k.name()} must be an integer, got {s!r}")
        cands.append((k, s))
    evidence = tuple((n, k) for n, k in doc.get("evidence", []))
    decided_by = doc.get("decided_by")
    return SentenceReading(doc["sentence_index"], start, end, winner,
                           tuple(cands), flag, decided_by, evidence)


def _key_from_name_checked(name) -> Key:
    from .keys import key_from_name
    if not isinstance(name, str):
        raise RecordError(f"key name must be a string, got {name!r}")
    try:
        return key_from_name(name)
    except ValueError as exc:
        raise RecordError(str(exc)) from exc


def swapped_scores(reading: Reading, sentence_chords: tuple[tuple[str, ...], ...],
                   sentence_index: int, scorer: Scorer) -> list[tuple[Key, int]]:
    """Every legal alternative: the SAME reading with sentence
    `sentence_index`'s key swapped (all other sentences untouched —
    R10 keeps the fork at sentence level). Returns (key, full score)
    pairs for all 24 keys whose surrounding transitions typeable,
    sorted by R2."""
    keys = list(reading.keys)
    out = []
    for alt in ALL_KEYS:
        keys[sentence_index] = alt
        try:
            score = scorer.score(tuple(keys), sentence_chords)
        except Exception:
            continue  # untypeable move: that alternative reading is illegal
        out.append((alt, score))
    keys[sentence_index] = reading.keys[sentence_index]
    out.sort(key=lambda kv: reading_sort_key(
        Reading((kv[0],), (reading.boundaries[sentence_index],), kv[1])))
    return out


def forked_sentences(reading: Reading,
                     sentence_chords: tuple[tuple[str, ...], ...],
                     scorer: Scorer,
                     margin: int = AMBIGUITY_MARGIN) -> list[SentenceReading]:
    """The ambiguity layer's front door: walk the reading's sentences
    and classify each against the frozen margin. gap > margin ->
    single; gap <= margin (EXACTLY INCLUDED) -> forked, all
    candidates inside reported."""
    out: list[SentenceReading] = []
    start = 0
    for i, key in enumerate(reading.keys):
        end = reading.boundaries[i]
        alternatives = swapped_scores(reading, sentence_chords, i, scorer)
        best_alt = max(s for k, s in alternatives if k != key)
        gap = reading.score - best_alt
        inside = [(k, s) for k, s in alternatives
                  if reading.score - s <= margin and k != key]
        if gap < margin:
            # genuinely ambiguous BEFORE adjudication: forked, all
            # candidates inside the margin reported
            out.append(SentenceReading(
                i, start, end, key, tuple(inside), "forked"))
        else:
            out.append(SentenceReading(
                i, start, end, key, ((key, reading.score),), "single"))
        start = end
    return out
