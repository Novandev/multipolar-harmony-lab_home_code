"""Chord/pitch primitives: exact integer arithmetic, exact tables."""

import pytest

from conftest import sym

from mhl.chords import (QUALITY_INTERVALS, Chord, interval_up, pitch_class,
                        pitch_name)


def test_pitch_class_exact():
    assert pitch_class("C") == 0
    assert pitch_class("C#") == 1
    assert pitch_class("Eb") == 3
    assert pitch_class("F#") == 6
    assert pitch_class("A") == 9
    assert pitch_class("B") == 11
    assert pitch_class("Cb") == 11
    assert pitch_class("B#") == 0


def test_pitch_class_rejects_garbage_loudly():
    with pytest.raises(ValueError):
        pitch_class("H")
    with pytest.raises(ValueError):
        pitch_class("C*x")
    with pytest.raises(ValueError):
        pitch_class("")


def test_pitch_name_round_trip_all_twelve():
    from mhl.chords import PITCH_NAMES
    for pc, name in enumerate(PITCH_NAMES):
        assert pitch_name(pc) == name
        assert pitch_class(name) == pc


def test_interval_up_wraps_mod_twelve():
    assert interval_up(0, 0) == 0
    assert interval_up(0, 11) == 11
    assert interval_up(11, 0) == 1
    assert interval_up(3, 2) == 11


def test_quality_interval_tables_are_exact():
    assert QUALITY_INTERVALS["maj"] == (0, 4, 7)
    assert QUALITY_INTERVALS["min"] == (0, 3, 7)
    assert QUALITY_INTERVALS["7"] == (0, 4, 7, 10)
    assert QUALITY_INTERVALS["m7"] == (0, 3, 7, 10)
    assert QUALITY_INTERVALS["maj7"] == (0, 4, 7, 11)
    assert QUALITY_INTERVALS["m7b5"] == (0, 3, 6, 10)
    assert QUALITY_INTERVALS["dim"] == (0, 3, 6)
    assert QUALITY_INTERVALS["dim7"] == (0, 3, 6, 9)
    assert QUALITY_INTERVALS["sus2"] == (0, 2, 7)
    assert QUALITY_INTERVALS["sus4"] == (0, 5, 7)
    assert QUALITY_INTERVALS["6"] == (0, 4, 7, 9)
    assert QUALITY_INTERVALS["m6"] == (0, 3, 7, 9)


def test_chord_symbol_round_trip():
    assert sym("C").symbol() == "C"
    assert sym("Am7").symbol() == "Am7"
    assert sym("F#maj7").symbol() == "F#maj7"
    assert sym("Bm7b5").symbol() == "Bm7b5"


def test_borrow_marker_round_trips_through_symbol():
    assert sym("F", borrow="◦").symbol() == "◦F"
    assert sym("G", borrow="+").symbol() == "+G"


def test_chord_rejects_unknown_quality():
    with pytest.raises(ValueError):
        Chord(0, "m9")


def test_chord_rejects_bad_borrow_marker():
    with pytest.raises(ValueError):
        Chord(0, "maj", "x")


def test_chord_is_frozen():
    c = sym("C")
    with pytest.raises(Exception):
        c.root = 5
