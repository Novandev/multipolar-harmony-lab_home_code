"""Blind-set tests — the frozen picker and its manifest.

The picker is deterministic (the ONCE rule is procedural, recorded in
the manifest — determinism is replayability, not re-run permission).
These tests prove: allocation across strata, NO duplicate
progressions, manifest hash integrity.
"""

import hashlib
import json

import pytest

from mhl.blind import BLIND_N, features_of, pick_blind_set
from mhl.corpus import CorpusRow


def make_corpus(tmp_path, n: int):
    """n synthetic progressions: sentence counts cycle 4..7, ambiguity
    marks on even seeds — enough shape for real strata."""
    root = tmp_path / "corpus"
    rows = []
    for i in range(n):
        seed = 200001 + i
        n_sent = 4 + (i % 4)
        marks = ["C◦"] if seed % 2 == 0 else ["C"]
        payload = {"sentences": [
            {"key": "C-major", "bars": [marks, ["G"]]}
            for _ in range(n_sent)]}
        (root / "generated").mkdir(parents=True, exist_ok=True)
        (root / "generated" / f"prog_{seed}.json").write_text(
            json.dumps(payload, sort_keys=True), encoding="utf-8")
        rows.append(CorpusRow(seed=seed, digest=f"d{seed}",
                              checker_verdict="PASS", ruleset_version="v1",
                              git_rev=None))
    return root, rows


def test_features_read_marks_from_symbols(tmp_path):
    payload = {"sentences": [{"key": "C-major",
                              "bars": [["C◦"], ["G", "B+"]]}]}
    assert features_of(payload) == (1, 2)
    plain = {"sentences": [{"key": "C-major", "bars": [["C"], ["G"]]}]}
    assert features_of(plain) == (1, 0)


def test_picker_allocates_across_strata_and_caps_at_target(tmp_path):
    root, rows = make_corpus(tmp_path, 80)
    manifest = pick_blind_set(rows, root, selection_seed=300001,
                              n_target=30)
    assert len(manifest["ids"]) == 30
    strata_used = {manifest["strata"][str(i)] for i in manifest["ids"]}
    assert len(strata_used) > 1  # the strata actually stratisfy


def test_picker_never_duplicates_a_progression(tmp_path):
    """One draw per stratum, WITHOUT replacement: a progression
    appearing twice would double-count its stratum and let one
    ear-ruling weigh twice at verdict."""
    root, rows = make_corpus(tmp_path, 120)
    manifest = pick_blind_set(rows, root, selection_seed=300001,
                              n_target=BLIND_N)
    assert len(manifest["ids"]) == len(set(manifest["ids"]))
    assert all(str(i) in manifest["strata"] for i in manifest["ids"])


def test_picker_is_deterministic_given_the_seed(tmp_path):
    """Same selection seed -> identical manifest. Determinism is
    replayability; the ONCE rule is procedure, recorded in the
    manifest, not a property of the arithmetic."""
    root, rows = make_corpus(tmp_path, 60)
    a = pick_blind_set(rows, root, 300001, n_target=25)
    b = pick_blind_set(rows, root, 300001, n_target=25)
    assert a["ids"] == b["ids"]
    assert a["selection_hash"] == b["selection_hash"]


def test_manifest_hash_covers_its_own_contents(tmp_path):
    """The selection hash pins the manifest: strip it, re-hash, and it
    must reproduce — a tampered manifest is detectable, which is the
    whole point of hashing a blind extraction."""
    root, rows = make_corpus(tmp_path, 40)
    manifest = pick_blind_set(rows, root, 300001, n_target=20)
    body = {k: v for k, v in manifest.items() if k != "selection_hash"}
    assert hashlib.sha256(
        json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest() \
        == manifest["selection_hash"]
