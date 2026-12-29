"""The grammar loader: rules as DATA, not code.

The checker never hardcodes a rule — it loads a rules file (JSON)
validated against the schema below, and adjudicates from what the file
says. Rulings sessions (M01 P8-P10) land dated entries into this file;
the loader is their only door.

Rule families (five, fixed at M01):
- phrasing:       sentence/section shape constraints (R7's 2-8 bars).
- cadence:        where the cadence must sit inside a sentence (R11's
                  top evidence tier).
- fluctuation:    key-move legality (RMT inside a sentence; PMT only
                  at sentence boundaries; DMT mid-sentence allowed).
- vocabulary:     which chord qualities may appear, and borrow-marker
                  discipline (R12: ◦/+ must be EXPLICIT).
- ambiguity:      tolerated-ambiguity policy (how many unadjudicated
                  events a progression may carry and still be admitted).
"""

import json
from pathlib import Path

RULE_FAMILIES = ("phrasing", "cadence", "fluctuation", "vocabulary", "ambiguity")

BORROW_MARKS = (None, "◦", "+")


class GrammarError(ValueError):
    """Raised when a rules file violates the schema. The loader fails
    LOUDLY — a silently-partial grammar would let the checker admit
    garbage with a straight face."""


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise GrammarError(msg)


def validate_rules(payload: dict) -> dict:
    """Validate a rules payload against the schema. Returns it unchanged
    on success; raises GrammarError naming the family and problem."""
    _require(isinstance(payload, dict), "rules must be a JSON object")
    _require("version" in payload, "rules missing 'version'")
    _require(isinstance(payload.get("version"), int) and payload["version"] >= 1,
             "rules 'version' must be a positive int")
    _require("rulings" in payload, "rules missing 'rulings'")
    rulings = payload["rulings"]
    _require(isinstance(rulings, list), "'rulings' must be a list")

    seen_ids = set()
    for entry in rulings:
        _require(isinstance(entry, dict), "each ruling must be an object")
        for field in ("id", "family", "date", "rule"):
            _require(field in entry, f"ruling missing {field!r}: {entry}")
        _require(entry["family"] in RULE_FAMILIES,
                 f"ruling {entry['id']!r}: bad family {entry['family']!r} "
                 f"(families: {RULE_FAMILIES})")
        rid = entry["id"]
        _require(rid not in seen_ids, f"duplicate ruling id {rid!r}")
        seen_ids.add(rid)
        _require(isinstance(entry["rule"], dict),
                 f"ruling {rid!r}: 'rule' must be an object")
    return payload


def load_rules(path: str | Path) -> dict:
    """Load + validate a rules file. Returns the validated payload."""
    raw = Path(path).read_text(encoding="utf-8")
    return validate_rules(json.loads(raw))


def rules_by_family(rules: dict, family: str) -> list[dict]:
    """All rulings in a family, in file order (later = supersedes)."""
    if family not in RULE_FAMILIES:
        raise GrammarError(f"unknown family {family!r}")
    return [r for r in rules["rulings"] if r["family"] == family]


def active_rules(rules: dict, family: str) -> dict:
    """Fold a family's rulings in file order — later rulings overwrite
    earlier ones' parameters. Returns the effective parameter dict."""
    folded: dict = {}
    for r in rules_by_family(rules, family):
        folded.update(r["rule"])
    return folded
