"""Reading-record tests — the margin boundary from BOTH sides, the
three flag states, and the loader's mutation rejections."""

import json

import pytest

from mhl.keys import key_from_name
from mhl.reading import RecordError, SentenceReading, forked_sentences, \
    load_record, swapped_scores
from mhl.scoring import AMBIGUITY_MARGIN, Reading

CMAJ = key_from_name("Cmaj")
AMIN = key_from_name("Amin")
GMAJ = key_from_name("Gmaj")


class FakeScorer:
    """Duck-typed scorer whose score depends ONLY on the sentence-0
    key — so the fork gap is controlled to the exact integer."""

    def __init__(self, table: dict[str, int]):
        self._table = table

    def score(self, keys, sentence_chords) -> int:
        return sum(self._table.get(k.name(), 10) for k in keys)


def _one_sentence(keys_score: dict[str, int]) -> tuple[Reading, tuple, FakeScorer]:
    chords = (("C",), ("G",))
    scorer = FakeScorer(keys_score)
    reading = Reading((CMAJ,), (2,), keys_score["Cmaj"])
    return reading, chords, scorer


def test_margin_boundary_from_both_sides():
    """Gap = margin (EXACTLY INCLUDED) is FORKED; gap = margin + 1 is
    SINGLE. The readings are constructed sitting on each side on
    purpose — the boundary is the whole point of this test."""
    reading, chords, scorer = _one_sentence(
        {"Cmaj": 100, "Amin": 100 - AMBIGUITY_MARGIN})
    (sentence,) = forked_sentences(reading, chords, scorer)
    assert sentence.flag == "forked"
    assert [k.name() for k, _ in sentence.candidates] == ["Amin"]

    reading, chords, scorer = _one_sentence(
        {"Cmaj": 100, "Amin": 100 - AMBIGUITY_MARGIN - 1})
    (sentence,) = forked_sentences(reading, chords, scorer)
    assert sentence.flag == "single"
    assert sentence.candidates == ((CMAJ, 100),)


def test_forked_reports_every_candidate_inside_margin():
    """All keys inside the margin are reported, not just the runner-up
    — R11's 'all reported' ruling at the record level."""
    reading, chords, scorer = _one_sentence(
        {"Cmaj": 100, "Amin": 96, "Gmaj": 97})
    (sentence,) = forked_sentences(reading, chords, scorer)
    assert sentence.flag == "forked"
    names = {k.name() for k, _ in sentence.candidates}
    assert names == {"Amin", "Gmaj"}


def test_swapped_scores_keeps_other_sentences_fixed():
    """The fork is at SENTENCE level (R10): swapping sentence 1's key
    leaves sentence 0's score component untouched."""
    chords = (("C",), ("G",))
    scorer = FakeScorer({"Cmaj": 100, "Amin": 90})
    reading = Reading((CMAJ, CMAJ), (1, 2), 200)
    alts = swapped_scores(reading, chords, 1, scorer)
    # score(key0=Cmaj fixed) + score(key1): Cmaj->200 tops; Amin->190
    by_name = {k.name(): s for k, s in alts}
    assert by_name["Cmaj"] == 200
    assert by_name["Amin"] == 190


def test_record_serializes_byte_stable_and_round_trips():
    record = SentenceReading(0, 0, 2, CMAJ, ((AMIN, 95),), "forked",
                             None, (("cadence", "Cmaj"),))
    assert record.canonical_bytes() == record.canonical_bytes()
    restored = load_record(json.loads(record.canonical_bytes().decode()))
    assert restored == record
    assert restored.canonical_bytes() == record.canonical_bytes()


def test_loader_rejects_mutations():
    good = SentenceReading(0, 0, 2, CMAJ, ((AMIN, 95),), "unresolved").canonical_bytes()
    doc = json.loads(good.decode())

    bad_flag = dict(doc, flag="committed")
    with pytest.raises(RecordError, match="flag"):
        load_record(bad_flag)

    bad_score = dict(doc, candidates=[["Amin", 95.5]])
    with pytest.raises(RecordError, match="integer"):
        load_record(bad_score)

    bool_score = dict(doc, candidates=[["Amin", True]])
    with pytest.raises(RecordError):
        load_record(bool_score)

    bad_bounds = dict(doc, start=2, end=2)
    with pytest.raises(RecordError, match="rise"):
        load_record(bad_bounds)

    missing = {k: v for k, v in doc.items() if k != "winner"}
    with pytest.raises(RecordError, match="winner"):
        load_record(missing)

    bad_key = dict(doc, winner="Notakey")
    with pytest.raises(RecordError):
        load_record(bad_key)


def test_single_with_several_candidates_requires_decided_by():
    """Several candidates + a single flag: the record must NAME the
    evidence that separated them — otherwise it's a coin flip wearing
    confidence."""
    with pytest.raises(RecordError, match="decided_by"):
        SentenceReading(0, 0, 2, CMAJ, ((AMIN, 95), (GMAJ, 94)), "single")


def test_forks_on_constructed_material_are_valid_records():
    """Integration over REAL emissions data, CONSTRUCTED fork: the
    fixture read as one 7-bar sentence under its intended major key,
    classified by the margin machinery. (The full decode is Day-2's
    territory; this stays day-local on purpose — the fork classifier
    must not depend on a decode that a Day-2 defect currently breaks.)
    Constructed: pre-verdict data, never averaged with anything
    verdict-shaped."""
    from mhl.constructed import build_relative_fork
    from mhl.scoring import Scorer

    fixture = build_relative_fork(300001)
    assert len(fixture["bars"]) == 7  # one legal 2-8 bar sentence
    scorer = Scorer()
    intended = fixture["intended_pair"][0]
    reading = Reading((intended,), (7,), scorer.score((intended,),
                                                      fixture["bars"]))
    (sentence,) = forked_sentences(reading, fixture["bars"], scorer)
    assert sentence.flag in ("single", "forked")
    if sentence.flag == "forked":
        assert sentence.candidates
