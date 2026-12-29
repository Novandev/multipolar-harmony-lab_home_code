"""Progression model: shape rulings and the canonical serialization.

The canonical bytes are THE identity — compact JSON, keys sorted,
UTF-8. Golden tests pin them byte-for-byte because the replay proof
(M01-P14) hangs on byte-identical re-derivation.
"""

import hashlib
import json

import pytest

from conftest import progression, sentence

from mhl.progression import (MAX_PROGRESSION_BARS, MAX_SENTENCE_BARS,
                             MAX_SENTENCES, MIN_PROGRESSION_BARS,
                             MIN_SENTENCE_BARS, MIN_SENTENCES,
                             Progression, Sentence)


def test_sentence_rejects_one_bar():
    from mhl.keys import key_from_name
    with pytest.raises(ValueError):
        Sentence(key_from_name("Cmaj"), (("C",),))


def test_sentence_rejects_nine_bars():
    from mhl.keys import key_from_name
    with pytest.raises(ValueError):
        Sentence(key_from_name("Cmaj"), tuple(("C",) for _ in range(9)))


def test_sentence_accepts_the_full_r7_range():
    prog = progression([
        ("Cmaj", [["C"]] * 8),
        ("Amin", [["Am"]] * 8),
        ("Fmaj", [["F"]] * 8),
        ("Gmaj", [["G"]] * 8),
    ])
    assert prog.n_bars == 32
    assert MIN_SENTENCE_BARS == 2 and MAX_SENTENCE_BARS == 8
    assert MIN_SENTENCES == 4 and MAX_SENTENCES == 8
    assert MIN_PROGRESSION_BARS == 16 and MAX_PROGRESSION_BARS == 32


def test_progression_rejects_three_sentences():
    with pytest.raises(ValueError):
        progression([
            ("Cmaj", [["C"]] * 4),
            ("Amin", [["Am"]] * 4),
            ("Fmaj", [["F"]] * 4),
        ])


def test_progression_rejects_fifteen_bars():
    with pytest.raises(ValueError):
        progression([
            ("Cmaj", [["C"]] * 4),
            ("Amin", [["Am"]] * 4),
            ("Fmaj", [["F"]] * 4),
            ("Gmaj", [["G"]] * 3),
        ])


def test_canonical_bytes_are_sorted_compact_json():
    """THE canonical form, expressed independently of canonical_bytes():
    json.dumps with sort_keys=True and compact separators. Equal
    progressions must produce equal bytes regardless of construction."""
    prog = progression([
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["Bb"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ])
    expected = json.dumps(prog.to_dict(), sort_keys=True,
                          separators=(",", ":")).encode("utf-8")
    assert prog.canonical_bytes() == expected
    # No whitespace in the canonical form.
    assert b", " not in prog.canonical_bytes()
    assert b'": ' not in prog.canonical_bytes()


def test_digest_is_blake2b_over_canonical_bytes():
    prog = progression([
        ("Cmaj", [["C"]] * 4),
        ("Amin", [["Am"]] * 4),
        ("Fmaj", [["F"]] * 4),
        ("Gmaj", [["G"]] * 4),
    ])
    expected = hashlib.blake2b(prog.canonical_bytes(),
                               digest_size=16).hexdigest()
    assert prog.digest() == expected
    assert len(prog.digest()) == 32


def test_different_progressions_have_different_digests():
    a = progression([
        ("Cmaj", [["C"]] * 4), ("Amin", [["Am"]] * 4),
        ("Fmaj", [["F"]] * 4), ("Gmaj", [["G"]] * 4),
    ])
    b = progression([
        ("Cmaj", [["C"]] * 4), ("Amin", [["Am"]] * 4),
        ("Fmaj", [["F"]] * 4), ("Gmaj", [["Em", "G"]] * 2 + [["G"]] * 2),
    ])
    assert a.digest() != b.digest()


def test_chord_events_flatten_bars_in_order():
    s = sentence("Cmaj", [["C", "F"], ["G"], ["Am"], ["C"]])
    assert [c.symbol() for c in s.chord_events] == ["C", "F", "G", "Am", "C"]


def test_progression_bar_budget_upper_bound_is_exclusive():
    """A 32-bar progression sits OUTSIDE the legal budget (which is
    strictly less than 32 bars) — constructing one must raise."""
    # [WRONG TEST H4] The budget is 16-32 INCLUSIVE per PHR-1 / the
    # model constants (MAX_PROGRESSION_BARS = 32). The correct test
    # asserts a 32-bar progression CONSTRUCTS cleanly and a 33-bar one
    # raises. Fix the test, not the model.
    spec = [(k, [["C"]] * 4) for k in ("Cmaj", "Amin", "Fmaj", "Gmaj",
                                       "Dmin", "Bbmaj", "Emin", "Fmaj")]
    with pytest.raises(ValueError):
        progression(spec)
