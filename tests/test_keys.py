"""The 24-key space and the fluctuation relations, exact."""

import pytest

from mhl.keys import (ALL_KEYS, Key, dominant_keys, is_parallel,
                      is_relative, key_from_name, parallel_key,
                      relative_key, relation, subdominant_keys)


def test_key_names_round_trip():
    assert key_from_name("Cmaj").name() == "Cmaj"
    assert key_from_name("Amin").name() == "Amin"
    assert key_from_name("F#maj").name() == "F#maj"
    with pytest.raises(ValueError):
        key_from_name("Cdorian")


def test_relative_key_is_the_relative_minor_third():
    """RMT per DEFINITIONS.md: Cmaj <-> Amin (+9 major->minor; the
    minor->major leg is +3). Every key's relative pair shares all
    seven pitch classes, so the round trip always closes."""
    assert relative_key(Key(0, "major")) == Key(9, "minor")
    assert relative_key(Key(9, "minor")) == Key(0, "major")
    for t in range(12):
        maj = Key(t, "major")
        rel = relative_key(maj)
        assert rel.mode == "minor"
        assert relative_key(rel) == maj


def test_relative_key_spots_across_all_twenty_four():
    for key in ALL_KEYS:
        rel = relative_key(key)
        assert rel != key
        assert rel.tonic != key.tonic or rel.mode == key.mode


def test_parallel_key_same_tonic():
    assert parallel_key(Key(0, "major")) == Key(0, "minor")
    assert parallel_key(Key(4, "minor")) == Key(4, "major")
    assert parallel_key(parallel_key(Key(2, "major"))) == Key(2, "major")


def test_is_parallel_predicate():
    assert is_parallel(Key(0, "major"), Key(0, "minor"))
    assert not is_parallel(Key(0, "major"), Key(9, "minor"))


def test_is_relative_predicate():
    assert is_relative(Key(0, "major"), Key(9, "minor"))
    assert is_relative(Key(9, "minor"), Key(0, "major"))
    assert not is_relative(Key(0, "major"), Key(0, "minor"))


def test_subdominant_pair_of_c_is_f_and_dmin():
    s = subdominant_keys(Key(0, "major"))
    assert Key(5, "major") in s
    assert Key(2, "minor") in s


def test_dominant_pair_of_c_is_g_and_emin():
    d = dominant_keys(Key(0, "major"))
    assert Key(7, "major") in d
    assert Key(4, "minor") in d


def test_minor_tonic_shares_the_six_key_playground():
    """DEFINITIONS.md: Amin's playground is the SAME six keys as Cmaj's
    (read from the relative major)."""
    s_min = subdominant_keys(Key(9, "minor"))
    d_min = dominant_keys(Key(9, "minor"))
    assert Key(5, "major") in s_min       # Fmaj
    assert Key(2, "minor") in s_min       # Dmin
    assert Key(7, "major") in d_min       # Gmaj
    assert Key(4, "minor") in d_min       # Emin


def test_relation_table_named_moves():
    assert relation(Key(0, "major"), Key(9, "minor")) == "RMT"
    assert relation(Key(9, "minor"), Key(0, "major")) == "RMT"
    assert relation(Key(0, "major"), Key(0, "minor")) == "PMT"
    assert relation(Key(0, "major"), Key(5, "major")) == "DMT-S"
    assert relation(Key(0, "major"), Key(2, "minor")) == "DMT-S"
    assert relation(Key(0, "major"), Key(7, "major")) == "DMT-D"
    assert relation(Key(0, "major"), Key(4, "minor")) == "DMT-D"


def test_relation_none_for_unrelated_and_self():
    assert relation(Key(0, "major"), Key(0, "major")) is None
    assert relation(Key(0, "major"), Key(1, "major")) is None
    assert relation(Key(0, "major"), Key(6, "major")) is None


def test_relation_is_total_over_dmt_targets():
    """Every DMT-S/DMT-D target the predicates name is also named by
    relation() — the two surfaces cannot drift apart."""
    for key in ALL_KEYS:
        for target in subdominant_keys(key):
            assert relation(key, target) == "DMT-S"
        for target in dominant_keys(key):
            assert relation(key, target) == "DMT-D"


def test_all_keys_is_the_full_twenty_four():
    assert len(ALL_KEYS) == 24
    assert len(set(ALL_KEYS)) == 24
