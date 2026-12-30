"""Corpus machinery tests — seed-table honesty, ledger honesty,
resumability, the distribution audit. The synthetic producer stands
in for generator.generate (M01 P12, assigned); these proofs never
depend on the sampler they index.
"""

import json
from pathlib import Path

import pytest

from mhl.corpus import (CorpusRow, LedgerMismatchError, SeedTableError,
                        audit, build_corpus, load_ledger, load_seed_table,
                        progression_file)


def synthetic_payload(seed: int) -> dict:
    """A valid-shaped payload (4 sentences of 2 bars, an ambiguity
    mark on sentence 0's first bar when seed is even) — shape is what
    this layer reads."""
    marks = ["C◦", "G"] if seed % 2 == 0 else ["C", "G"]
    return {"sentences": [
        {"key": "C-major", "bars": [marks, ["A m", "F"]]}
        for _ in range(4)
    ]}


def synthetic_producer(seed: int):
    """Writes the progression file itself? No — build_corpus writes
    the payload; the producer returns (json_bytes, row)."""
    verdict = "PASS" if seed % 2 == 0 else "FAIL"
    payload = synthetic_payload(seed)
    row = CorpusRow(seed=seed, digest=f"digest_{seed:06d}",
                    checker_verdict=verdict, ruleset_version="v1",
                    git_rev=None)
    return (json.dumps(payload, sort_keys=True).encode("utf-8"), row)


@pytest.fixture
def corpus(tmp_path):
    root = tmp_path / "corpus"
    ledger = root / "corpus_ledger.jsonl"
    stats = build_corpus(range(200001, 200011), root, synthetic_producer,
                         ledger_path=ledger, log=lambda *_: None)
    return root, ledger, stats


def test_seed_table_loads_and_carries_the_frozen_numbers():
    table = load_seed_table()
    assert table["corpus_first_seed"] == 200001
    assert table["corpus_last_seed"] == 205000
    assert table["blind_selection_seed"] == 300001
    assert table["replay_check_seed"] == 200001


def test_seed_table_refuses_missing_file(tmp_path):
    with pytest.raises(SeedTableError, match="missing"):
        load_seed_table(tmp_path / "nope.json")


def test_seed_table_refuses_malformed(tmp_path):
    """A malformed table refuses LOUDLY — silent defaults on
    preregistered numbers are how a benchmark quietly stops meaning
    anything."""
    bad = tmp_path / "seeds.json"
    bad.write_text('{"corpus_first_seed": 200001}', encoding="utf-8")
    with pytest.raises(SeedTableError, match="missing required field"):
        load_seed_table(bad)
    bad.write_text("{not json at all", encoding="utf-8")
    with pytest.raises(SeedTableError, match="not valid JSON"):
        load_seed_table(bad)


def test_ledger_rows_sorted_and_complete(corpus):
    root, ledger, _ = corpus
    rows = load_ledger(ledger, expect_dir=root)
    assert [r.seed for r in rows] == list(range(200001, 200011))
    assert rows[0].ruleset_version == "v1"


def test_ledger_refuses_count_disagreement(corpus):
    """The loader refuses a ledger whose count disagrees with the
    directory it describes — either side of that disagreement is a
    lie, and a lying manifest is worse than none."""
    root, ledger, _ = corpus
    (root / "generated" / "prog_200099.json").write_text(
        json.dumps(synthetic_payload(200099)), encoding="utf-8")
    with pytest.raises(LedgerMismatchError, match="disagrees|holds"):
        load_ledger(ledger, expect_dir=root)


def test_builder_is_resumable_and_idempotent(corpus):
    """Second run: everything verified-present is skipped, nothing is
    rewritten — the ledger and files byte-identical."""
    root, ledger, _ = corpus
    before = (ledger.read_bytes()
              + b"".join(p.read_bytes() for p in sorted(
                  (root / "generated").iterdir())))
    stats = build_corpus(range(200001, 200011), root, synthetic_producer,
                         ledger_path=ledger, log=lambda *_: None)
    after = (ledger.read_bytes()
             + b"".join(p.read_bytes() for p in sorted(
                 (root / "generated").iterdir())))
    assert stats == {"generated": 0, "rejected": 0, "skipped": 10}
    assert before == after


def test_replay_byte_identical_on_synthetic_slice(tmp_path):
    """The replay proof, wrapped so it can't rot: regenerate the slice
    from the ledger seeds and byte-compare every file."""
    root = tmp_path / "corpus"
    ledger = root / "corpus_ledger.jsonl"
    build_corpus(range(200001, 200006), root, synthetic_producer,
                 ledger_path=ledger, log=lambda *_: None)
    rows = load_ledger(ledger)
    replay = tmp_path / "replay"
    build_corpus(range(rows[0].seed, rows[-1].seed + 1), replay,
                 synthetic_producer,
                 ledger_path=replay / "corpus_ledger.jsonl",
                 log=lambda *_: None)
    for r in rows:
        assert (progression_file(root, r.seed).read_bytes()
                == progression_file(replay, r.seed).read_bytes())


def test_reject_rate_pins_at_zero():
    """A clean grammar admits every seed — rejects mean broken seeds,
    and a healthy corpus has none. The rate must pin at 0.0; anything
    above zero means the generator is fighting the rules and the
    corpus is quietly unrepresentative."""
    root, ledger, _ = _corpus_for_audit()
    summary = audit(load_ledger(ledger), root)
    assert summary["reject_rate"] == 0.0


def _corpus_for_audit(tmp_path=None):
    from mhl.corpus import build_corpus as _bc
    import tempfile
    root = Path(tempfile.mkdtemp()) / "corpus"
    ledger = root / "corpus_ledger.jsonl"
    _bc(range(200001, 200011), root, synthetic_producer,
        ledger_path=ledger, log=lambda *_: None)
    return root, ledger, None


def test_audit_tabulates_the_population(corpus):
    """5/5 seeds even = PASS, 5 odd = FAIL, marks on even seeds' first
    bars — the audit reads the files, not the ledger's word alone."""
    root, ledger, _ = corpus
    rows = load_ledger(ledger)
    summary = audit(rows, root)
    assert summary["n"] == 10
    assert summary["verdict_counts"] == {"PASS": 5, "FAIL": 5}
    assert summary["reject_rate"] == pytest.approx(0.5)
    assert summary["sentence_count_histogram"] == {4: 10}
    # 5 even seeds, each payload's 4 sentences carrying one marked bar
    assert summary["ambiguity_marks_total"] == 20
