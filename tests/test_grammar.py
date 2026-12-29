"""Rules-as-data: the loader, the schema, the fold order."""

import json

import pytest

from mhl.grammar import (GrammarError, RULE_FAMILIES, active_rules,
                         load_rules, rules_by_family, validate_rules)


def test_shipped_rules_file_loads(rules):
    assert rules["version"] >= 1
    assert len(rules["rulings"]) >= 5


def test_all_five_families_are_covered_by_shipped_rules(rules):
    seen = {r["family"] for r in rules["rulings"]}
    assert seen == set(RULE_FAMILIES)


def test_every_ruling_is_dated_and_sourced(rules):
    for r in rules["rulings"]:
        assert len(r["date"]) == 10 and r["date"][4] == "-"
        assert r.get("session", "").startswith("M01-")


def test_rules_by_family_filters_in_file_order(rules):
    phr = rules_by_family(rules, "phrasing")
    assert all(r["family"] == "phrasing" for r in phr)
    with pytest.raises(GrammarError):
        rules_by_family(rules, "nope")


def test_active_rules_folds_later_over_earlier():
    payload = {
        "version": 1,
        "rulings": [
            {"id": "A", "family": "phrasing", "date": "2026-12-29",
             "rule": {"max_sentence_bars": 4}},
            {"id": "B", "family": "phrasing", "date": "2026-12-30",
             "rule": {"max_sentence_bars": 8}},
        ],
    }
    folded = active_rules(payload, "phrasing")
    assert folded["max_sentence_bars"] == 8


def test_schema_rejects_missing_version():
    with pytest.raises(GrammarError):
        validate_rules({"rulings": []})


def test_schema_rejects_unknown_family():
    payload = {"version": 1, "rulings": [
        {"id": "X", "family": "vibes", "date": "2026-12-29", "rule": {}}]}
    with pytest.raises(GrammarError, match="bad family"):
        validate_rules(payload)


def test_schema_rejects_duplicate_ids():
    payload = {"version": 1, "rulings": [
        {"id": "X", "family": "phrasing", "date": "2026-12-29", "rule": {}},
        {"id": "X", "family": "cadence", "date": "2026-12-29", "rule": {}}]}
    with pytest.raises(GrammarError, match="duplicate"):
        validate_rules(payload)


def test_schema_rejects_missing_rule_body():
    payload = {"version": 1, "rulings": [
        {"id": "X", "family": "phrasing", "date": "2026-12-29"}]}
    with pytest.raises(GrammarError):
        validate_rules(payload)


def test_shipped_rules_json_is_valid_utf8_json_on_disk():
    from pathlib import Path
    import sys
    path = Path(__file__).resolve().parent.parent / "rules" / "rules.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_rules(payload)


def test_flu1_pmt_boundary_only_is_ruled(rules):
    flu = active_rules(rules, "fluctuation")
    assert flu["pmt_boundary_only"] is True
    assert flu["rmt_inside_ok"] is True
    assert flu["dmt_mid_ok"] is True


def test_voc1_borrow_markers_required(rules):
    voc = active_rules(rules, "vocabulary")
    assert voc["borrow_markers_required"] is True
    assert set(voc["borrow_marks"]) == {"◦", "+"}
    assert "maj" in voc["allowed_qualities"]


def test_amb1_day_one_budget_is_zero(rules):
    amb = active_rules(rules, "ambiguity")
    assert amb["max_unadjudicated"] == 0
    assert amb["inject_ambiguity"] is False
