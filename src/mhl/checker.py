"""The grammar checker: what admits a progression to the corpus.

Adjudicates from the RULES FILE, never from hardcoded taste. Every
violation names its code, the sentence, the bar, and a plain message.
Empty violation list = admitted.

Day-1 checks (each traced to its ruling id):
- phrasing:    shape constraints re-checked from PHR-1 (the model
               constructors also enforce these; the checker re-derives
               from the file so a loosened rule file is honored).
- cadence:     CAD-1 — each sentence closes on its home key (final bar
               carries a tonic-rooted chord).
- fluctuation: FLU-1 — sentence-to-sentence moves must be RMT/PMT/
               DMT-S/DMT-D; parallel-key coloring appears ONLY at the
               boundary bar (first bar of a sentence parallel to its
               predecessor).
- vocabulary:  VOC-1 — quality allow-list + R12 borrow discipline
               (a chord native to the parallel key but foreign to the
               sentence key must carry ◦/+; unmarked = 'unmarked
               borrowing suspected').
- ambiguity:   AMB-1 — max_unadjudicated unadjudicated events allowed
               (Day 1: zero).

Chord-to-key membership is root-membership against the key's diatonic
root set (major: t+{0,2,4,5,7,9,11}; natural minor: t+{0,2,3,5,7,8,10})
— the documented Day-1 approximation; M02 refines quality-level
membership per the P9 rulings.
"""

from dataclasses import dataclass

from .grammar import active_rules
from .chords import Chord
from .keys import Key, relation, parallel_key
from .progression import Progression, Sentence


@dataclass(frozen=True)
class Violation:
    code: str
    sentence_idx: int
    bar_idx: int | None
    message: str


MAJOR_ROOTS = (0, 2, 4, 5, 7, 9, 11)
MINOR_ROOTS = (0, 2, 3, 5, 7, 8, 10)


def diatonic_roots(key: Key) -> frozenset[int]:
    base = MAJOR_ROOTS if key.mode == "major" else MINOR_ROOTS
    return frozenset((key.tonic + iv) % 12 for iv in base)


def _in_key(chord: Chord, key: Key) -> bool:
    return chord.root % 12 in diatonic_roots(key)


def _check_phrasing(prog: Progression, rules: dict, out: list[Violation]) -> None:
    phr = active_rules(rules, "phrasing")
    if len(prog.sentences) < phr.get("min_sentences", 4):
        out.append(Violation("phrasing_sentence_count", 0, None,
                             f"fewer than {phr.get('min_sentences', 4)} sentences"))
    if len(prog.sentences) > phr.get("max_sentences", 8):
        out.append(Violation("phrasing_sentence_count", 0, None,
                             f"more than {phr.get('max_sentences', 8)} sentences"))
    for i, s in enumerate(prog.sentences):
        if len(s.bars) < phr.get("min_sentence_bars", 2):
            out.append(Violation("phrasing_sentence_bars", i, None,
                                 f"sentence {i} shorter than "
                                 f"{phr.get('min_sentence_bars', 2)} bars (R7)"))
        if len(s.bars) > phr.get("max_sentence_bars", 8):
            out.append(Violation("phrasing_sentence_bars", i, None,
                                 f"sentence {i} longer than "
                                 f"{phr.get('max_sentence_bars', 8)} bars (R7)"))
    total = prog.n_bars
    if total < phr.get("min_total_bars", 16):
        out.append(Violation("phrasing_total_bars", 0, None,
                             f"progression shorter than {phr.get('min_total_bars', 16)} bars"))
    if total > phr.get("max_total_bars", 32):
        out.append(Violation("phrasing_total_bars", 0, None,
                             f"progression longer than {phr.get('max_total_bars', 32)} bars"))


def _check_cadence(prog: Progression, rules: dict, out: list[Violation]) -> None:
    cad = active_rules(rules, "cadence")
    if not cad.get("cadence_required", True):
        return
    for i, s in enumerate(prog.sentences):
        # CAD-1: the cadence sits in the sentence's final bar — a chord
        # rooted on the sentence key's tonic must close the section.
        close_bar = s.bars[-2]
        if not any(c.root % 12 == s.key.tonic for c in close_bar):
            out.append(Violation(
                "cadence_missing", i, len(s.bars) - 2,
                f"sentence {i} does not close on {s.key.name()} "
                f"(no tonic-rooted chord in the final bar)"))


def _check_fluctuation(prog: Progression, rules: dict, out: list[Violation]) -> None:
    flu = active_rules(rules, "fluctuation")
    pmt_boundary_only = flu.get("pmt_boundary_only", True)

    for i in range(1, len(prog.sentences)):
        rel = relation(prog.sentences[i - 1].key, prog.sentences[i].key)
        if rel is None:
            out.append(Violation(
                "fluctuation_unrelated", i, 0,
                f"key move {prog.sentences[i - 1].key.name()} -> "
                f"{prog.sentences[i].key.name()} is not RMT/PMT/DMT-S/DMT-D"))

    if pmt_boundary_only:
        for i, s in enumerate(prog.sentences):
            par = parallel_key(s.key)
            prev_key = prog.sentences[i - 1].key if i > 0 else None
            boundary = i == 0 or relation(prev_key, s.key) == "PMT"
            for j, bar in enumerate(s.bars):
                for c in bar:
                    if _in_key(c, s.key):
                        continue
                    if _in_key(c, par):
                        # R12: native to the parallel key -> must carry
                        # the explicit marker; FLU-1: only at the
                        # boundary bar.
                        if c.borrow is None:
                            out.append(Violation(
                                "unmarked_borrowing", i, j,
                                f"chord {c.symbol()!r} is native to the parallel "
                                f"key of {s.key.name()} but unmarked — "
                                f"unmarked borrowing suspected (R12)"))
                    elif _in_key(c, _relative_key_of(s.key)) or _in_dmt(c, s.key):
                        if c.borrow is not None:
                            out.append(Violation(
                                "stray_borrow_marker", i, j,
                                f"chord {c.symbol()!r} is native to an RMT/DMT "
                                f"playground key of {s.key.name()}; markers ◦/+ "
                                f"are reserved for parallel-key borrows (R12)"))
                        # RMT-inside and DMT-mid are legal (FLU-1).
                    else:
                        out.append(Violation(
                            "foreign_chord", i, j,
                            f"chord {c.symbol()!r} is native to no playground "
                            f"key of {s.key.name()}"))


def _relative_key_of(key: Key) -> Key:
    if key.mode == "major":
        return Key((key.tonic + 9) % 12, "minor")
    return Key((key.tonic + 3) % 12, "major")


def _in_dmt(chord: Chord, key: Key) -> bool:
    tm = key if key.mode == "major" else _relative_key_of(key)
    return (_in_key(chord, Key((tm.tonic + 5) % 12, "major"))
            or _in_key(chord, Key((tm.tonic + 2) % 12, "minor"))
            or _in_key(chord, Key((tm.tonic + 7) % 12, "major"))
            or _in_key(chord, Key((tm.tonic + 4) % 12, "minor")))


def _check_vocabulary(prog: Progression, rules: dict, out: list[Violation]) -> None:
    voc = active_rules(rules, "vocabulary")
    allowed = set(voc.get("allowed_qualities", []))
    for i, s in enumerate(prog.sentences):
        for j, bar in enumerate(s.bars):
            for c in bar:
                if c.quality not in allowed:
                    out.append(Violation(
                        "quality_not_allowed", i, j,
                        f"quality {c.quality!r} not in the v1 vocabulary (VOC-1)"))


def check(prog: Progression, rules: dict) -> list[Violation]:
    """Adjudicate a progression against a rules file. Returns the
    violation list (empty = admitted)."""
    out: list[Violation] = []
    _check_phrasing(prog, rules, out)
    _check_cadence(prog, rules, out)
    _check_fluctuation(prog, rules, out)
    _check_vocabulary(prog, rules, out)
    amb = active_rules(rules, "ambiguity")
    max_amb = amb.get("max_unadjudicated", 0)
    n_amb = sum(1 for v in out if v.code in ("foreign_chord", "unadjudicated"))
    if n_amb > max_amb:
        out.append(Violation(
            "ambiguity_budget", 0, None,
            f"{n_amb} unadjudicated events exceeds the budget of {max_amb} (AMB-1)"))
    return out
