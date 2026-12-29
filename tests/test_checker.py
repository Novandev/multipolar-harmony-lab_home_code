"""The checker: admits what the rules admit, names what it refuses.

Defect-catcher note: the LEGAL fixture admitting EMPTY is itself a
catcher — any checker drift that over-refuses shows up there; the
targeted violations tests catch under-refusal.
"""

import pytest

from conftest import progression, sentence, sym

from mhl.checker import Violation, check, diatonic_roots
from mhl.keys import Key


def codes(violations):
    return {v.code for v in violations}


def test_legal_fixture_admits_empty(rules, legal_spec):
    prog = progression(legal_spec)
    assert check(prog, rules) == []


def test_cadence_missing_when_final_bar_is_off_tonic(rules):
    """CAD-1: each sentence must CLOSE on its home key."""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["Bb"], ["Dm"]]),   # closes on Dm, not F
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    cadence = [v for v in vs if v.code == "cadence_missing"]
    assert len(cadence) == 1
    assert cadence[0].sentence_idx == 2


def test_cadence_satisfied_by_split_final_bar_containing_tonic(rules):
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["Bb"], ["Bb", "F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    assert check(progression(spec), rules) == []


def test_unrelated_key_move_is_flagged(rules):
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("F#maj", [["F#"], ["B"], ["C#"], ["F#"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    assert "fluctuation_unrelated" in codes(vs)


def test_pmt_at_sentence_boundary_is_legal(rules):
    """PMT is allowed AT a boundary: Cmaj -> Cmin between sentences.
    Full 8-sentence chain, every move a named relation:
    Cmaj -PMT-> Cmin -DMT-D-> Gmin -DMT-D-> Dmin -DMT-D-> Cmaj
    -RMT-> Amin -RMT-> Cmaj -PMT-> Cmin."""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Cmin", [["Cm"], ["Fm"], ["Gm"], ["Cm"]]),
        ("Gmin", [["Gm"], ["Cm"], ["Dm"], ["Gm"]]),
        ("Dmin", [["Dm"], ["Gm"], ["Am"], ["Dm"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Cmin", [["Cm"], ["Fm"], ["Gm"], ["Cm"]]),
    ]
    assert check(progression(spec), rules) == []


def test_unmarked_parallel_borrow_is_flagged_r12(rules):
    """A chord native to the parallel key but foreign to the sentence
    key, UNMARKED -> 'unmarked borrowing suspected' (R12)."""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["Ab"], ["F"]]),   # Ab native to Fmin, unmarked
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    assert "unmarked_borrowing" in codes(vs)


def test_marked_parallel_borrow_mid_sentence_is_refused_flu1(rules):
    """FLU-1: parallel-key coloring is boundary-ONLY. A marked ◦/+
    chord mid-sentence (no PMT move into this sentence) is refused."""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["◦Ab"], ["F"]]),  # marked but NOT at a boundary
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    assert "pmt_off_boundary" in codes(vs)


def test_marked_parallel_borrow_at_boundary_bar_is_legal(rules):
    """The boundary BAR (first bar of a PMT-entered sentence) may carry
    parallel coloring."""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Cmin", [["◦Ebmaj7", "Cm"], ["Fm"], ["Gm"], ["Cm"]]),
    ]
    # Moves: Cmaj->Amin RMT, Amin->Cmaj RMT, Cmaj->Cmin PMT. The first
    # bar of the Cmin sentence carries ◦Ebmaj7 — boundary bar, MARKED:
    # legal.
    vs = check(progression(spec), rules)
    assert "pmt_off_boundary" not in codes(vs)
    assert "unmarked_borrowing" not in codes(vs)


def test_stray_borrow_marker_on_playground_native_chord_is_flagged(rules):
    """◦/+ are reserved for PARALLEL borrows (R12); a DMT-native chord
    wearing one is misuse, not coloring. (Bb is native to Fmaj — a DMT
    playground key of Amin — but foreign to Amin and to its parallel
    Amaj.)"""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["◦Bb"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["Bb"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    assert "stray_borrow_marker" in codes(vs)


def test_rmt_inside_is_legal_mid_sentence(rules):
    """FLU-1: rmt_inside_ok — relative-key chords may sit mid-sentence
    unmarked."""
    spec = [
        ("Cmaj", [["C"], ["Am"], ["F"], ["C"]]),   # Am is RMT-native
        ("Amin", [["Am"], ["Cmaj7"], ["Em"], ["Am"]]),  # Cmaj7 RMT-native
        ("Fmaj", [["F"], ["Dm"], ["Bb"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    assert check(progression(spec), rules) == []


def test_foreign_chord_is_flagged(rules):
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        # F# is native to no playground key of Fmaj (note: Db is NOT a
        # pick — it's the b6 of F natural minor, hence parallel-native).
        ("Fmaj", [["F"], ["Dm"], ["F#maj"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    assert "foreign_chord" in codes(vs)


def test_violations_carry_location_and_message(rules):
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["F#maj"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    foreign = [v for v in vs if v.code == "foreign_chord"]
    assert foreign and foreign[0].sentence_idx == 2
    assert foreign[0].bar_idx == 2
    assert "F#" in foreign[0].message


def test_ambiguity_budget_zero_admits_no_foreign_chords(rules):
    """AMB-1 Day 1: zero unadjudicated events — a foreign chord must
    fail, never ride the ambiguity budget."""
    spec = [
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
        ("Amin", [["Am"], ["Dm"], ["Em"], ["Am"]]),
        ("Fmaj", [["F"], ["Dm"], ["F#maj"], ["F"]]),
        ("Cmaj", [["C"], ["F"], ["G"], ["C"]]),
    ]
    vs = check(progression(spec), rules)
    assert "foreign_chord" in codes(vs)
    assert "ambiguity_budget" in codes(vs)


def test_diatonic_roots_sets():
    assert 0 in diatonic_roots(Key(0, "major"))
    assert 1 not in diatonic_roots(Key(0, "major"))
    assert 8 not in diatonic_roots(Key(0, "major"))
    assert 8 in diatonic_roots(Key(0, "minor"))
    assert 3 in diatonic_roots(Key(0, "minor"))
    assert 1 not in diatonic_roots(Key(0, "minor"))


def test_violation_is_a_plain_dataclass():
    v = Violation("code", 0, 1, "msg")
    assert (v.code, v.sentence_idx, v.bar_idx, v.message) == ("code", 0, 1, "msg")
