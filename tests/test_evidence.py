"""Evidence tests — R11's priority as behavior: cadence decides,
first chord decides only in cadence's absence, both silent is
unresolved, and the uncovered case is a referral."""

import pytest

from mhl.constructed import build_relative_fork
from mhl.evidence import (EVIDENCE_ORDER, ReferralError, aggregate,
                          cadence_evidence, first_chord_evidence,
                          melody_evidence)
from mhl.keys import key_from_name

CMAJ = key_from_name("Cmaj")
AMIN = key_from_name("Amin")
CANDIDATES = (CMAJ, AMIN)


def test_evidence_order_is_r11_verbatim():
    """R11 frozen: cadence > first chord > melody — as structure."""
    assert EVIDENCE_ORDER == ("cadence", "first_chord", "melody")


def test_clear_cadence_decides():
    """G7 -> C is Cmaj's functional close; cadence wins over anything
    else, per R11."""
    verdict = aggregate(("Dm", "G7", "C"), CANDIDATES)
    assert verdict.flag == "single"
    assert verdict.decided_by == "cadence"
    assert verdict.winner == CMAJ


def test_fake_cadence_is_not_a_cadence():
    """F -> C is PLAGAL — it looks like a close and is ruled not one.
    The detector must NOT see a cadence here."""
    assert cadence_evidence(("F", "C"), CANDIDATES) == ()
    # and with a C opener the sentence then resolves on the first
    # chord instead (the opener F case resolves NOTHING — that silence
    # is test_both_silent_is_unresolved's territory)
    verdict = aggregate(("C", "F", "C"), CANDIDATES)
    assert verdict.decided_by == "first_chord"
    assert verdict.winner == CMAJ


def test_minor_cadence_closes_the_relative():
    """Em -> Am is Amin's close (minor v into its tonic) — the Cmaj<->Amin
    trap resolving on cadence toward the MINOR face."""
    verdict = aggregate(("Dm", "Em", "Am"), CANDIDATES)
    assert verdict.flag == "single"
    assert verdict.decided_by == "cadence"
    assert verdict.winner == AMIN


def test_first_chord_decides_only_in_cadence_absence():
    """Opener tips the fork when the close is open — constructed
    fixture: opener C, non-cadential close Dm->F."""
    fixture = build_relative_fork(300002, cadence_for=None,
                                  opener_for=CMAJ)
    verdict = aggregate(fixture["bars"], CANDIDATES)
    assert verdict.decided_by == "first_chord"
    assert verdict.winner == CMAJ

    fixture = build_relative_fork(300003, cadence_for=None,
                                  opener_for=AMIN)
    verdict = aggregate(fixture["bars"], CANDIDATES)
    assert verdict.decided_by == "first_chord"
    assert verdict.winner == AMIN


def test_cadence_beats_an_opposing_opener():
    """THE priority fixture: opener points Cmaj, cadence points Amin —
    R11 says cadence wins. The opener is still CONSULTED (recorded)."""
    fixture = build_relative_fork(300004, cadence_for=AMIN,
                                  opener_for=CMAJ)
    verdict = aggregate(fixture["bars"], CANDIDATES)
    assert verdict.decided_by == "cadence"
    assert verdict.winner == AMIN
    consulted = [name for name, _key in verdict.evidence]
    assert "first_chord" in consulted


def test_both_silent_is_unresolved():
    """Opener a non-tonic shared triad, close Dm->F (no candidate
    closes): the honest endpoint is unresolved — never a coin flip
    wearing confidence."""
    fixture = build_relative_fork(300005, cadence_for=None,
                                  opener_for=None)
    verdict = aggregate(fixture["bars"], CANDIDATES)
    assert verdict.flag == "unresolved"
    assert verdict.decided_by is None


def test_cadence_into_a_third_key_refers():
    """C7 -> F CLOSES Fmaj — a third key, outside the fork's
    candidates. The rulings do not cover how a two-key fork absorbs
    that: ReferralError, the deliberately uncovered case."""
    with pytest.raises(ReferralError, match="third key"):
        aggregate(("C7", "F"), CANDIDATES)


def test_melody_plumbing_present_but_absent():
    """v1: the slot exists, the input doesn't. Recorded so v2 cannot
    quietly promote melody past cadence."""
    assert melody_evidence(("C",), CANDIDATES) is None


def test_constructed_fixtures_are_deterministic():
    """Same seed, same bars, forever — the fixture set ships with its
    generation seeds and that only means something if it's true."""
    a = build_relative_fork(300010, cadence_for=CMAJ, opener_for=AMIN)
    b = build_relative_fork(300010, cadence_for=CMAJ, opener_for=AMIN)
    assert a["bars"] == b["bars"]
    assert a["intended_pair"] == b["intended_pair"]


def test_constructed_fork_intends_what_it_claims():
    """The construction's own honesty check: cadence_for=Cmaj fixture
    REALLY closes Cmaj by the detector's reading; opener_for=AMIN
    REALLY opens Amin's tonic."""
    fixture = build_relative_fork(300011, cadence_for=CMAJ,
                                  opener_for=AMIN)
    assert cadence_evidence(fixture["bars"], CANDIDATES) == (CMAJ,)
    assert first_chord_evidence(fixture["bars"], CANDIDATES) == (AMIN,)
