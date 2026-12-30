"""Calibration tests (M05) — the five-scalar surface, the hash-
chained ledger, the capped sweep, the overfitting rule. Checked
against docs/calibration_protocol.md (frozen 2026-12-29).

The dev metric here is a STAGED analytic surface: the production
decode is down (the Day-2 defect) and the protocol's assumption #1
makes the metric injectable, so every sweep below runs against a
metric whose best vector is checkable BY HAND.
"""

import pytest

from mhl.calibration import (GRIDS, HAND_VECTOR, LedgerError, SWEEP_CAP,
                             WeightVector, append_run, coordinate_sweep,
                             default_split_manifest, freeze,
                             interaction_probe, load_split_manifest,
                             overfitting_check, sensitivity, verify_chain)


def _fake_metric(vector: WeightVector):
    """Staged dev metric: an analytic surface whose best point is
    known by hand — w_dmt 4.0, w_pmt 4.0, margin 0.5, cadence 2.0,
    first_chord 0.5, score 10.0. margin_scale is nearly FLAT (delta
    0.1): the UNEXAMINED-BY-DATA shape."""
    score = (
        10.0
        - abs(vector.w_dmt_ratio - 4.0)
        - 0.5 * abs(vector.w_pmt_ratio - 4.0)
        - 0.1 * abs(vector.margin_scale - 0.5)
        - 0.3 * abs(vector.w_cadence - 2.0)
        - 0.3 * abs(vector.w_first_chord - 0.5)
    )
    return (score, 7, 10)


def _three_row_ledger() -> list[dict]:
    rows: list[dict] = []
    append_run(rows, "w_dmt_ratio", 2.0, HAND_VECTOR.hash(), 8.0,
               (7, 10), "sweep-run")
    append_run(rows, "w_dmt_ratio", 3.0, HAND_VECTOR.hash(), 9.0,
               (7, 10), "sweep-run")
    append_run(rows, "w_dmt_ratio", 4.0, HAND_VECTOR.hash(), 10.0,
               (7, 10), "sweep-run")
    return rows


# --- the five-scalar surface ------------------------------------------------

def test_hand_vector_values_and_hash_stability():
    """Row zero is the hand set from the Days 2-4 rulings, and its
    hash is deterministic — the freeze line depends on it."""
    assert HAND_VECTOR.w_dmt_ratio == 3.0
    assert HAND_VECTOR.w_pmt_ratio == 5.0
    assert HAND_VECTOR.margin_scale == 1.0
    assert HAND_VECTOR.w_cadence == 1.0
    assert HAND_VECTOR.w_first_chord == 1.0
    assert HAND_VECTOR.hash() == HAND_VECTOR.hash()
    assert HAND_VECTOR.hash() == WeightVector().hash()


def test_with_scalar_moves_exactly_one_scalar():
    moved = HAND_VECTOR.with_scalar("w_dmt_ratio", 4.0)
    assert moved.w_dmt_ratio == 4.0
    assert moved.w_pmt_ratio == HAND_VECTOR.w_pmt_ratio
    assert moved.margin_scale == HAND_VECTOR.margin_scale
    assert moved.hash() != HAND_VECTOR.hash()
    with pytest.raises(ValueError, match="five R13 scalars"):
        HAND_VECTOR.with_scalar("w_rmt_ratio", 2.0)


# --- the hash-chained ledger -------------------------------------------------

def test_genesis_and_parent_links_on_short_chain():
    """Row zero links GENESIS; the second row links the FIRST row's
    hash — parent, not grandparent."""
    rows = _three_row_ledger()[:2]
    assert rows[0]["prev_hash"] == "GENESIS"
    assert rows[1]["prev_hash"] == rows[0]["row_hash"]
    verify_chain(rows)  # must not raise


def test_chain_round_trip_three_rows_verifies():
    """An honest three-row ledger verifies — and THIS is the check a
    grandfather-to-grandchild link fails (protocol assumption #2)."""
    rows = _three_row_ledger()
    verify_chain(rows)  # must not raise


def test_payload_tamper_of_middle_row_breaks_chain():
    """Edit a middle row's payload in place, leave every hash as
    stored: the chain must name the row and refuse."""
    rows = _three_row_ledger()
    rows[1]["payload"]["dev_metric"] = 9.5
    with pytest.raises(LedgerError, match="edited after the fact"):
        verify_chain(rows)


def test_prev_hash_tamper_breaks_chain():
    """The link side: a rewired prev_hash is refused at its row."""
    rows = _three_row_ledger()
    rows[2]["prev_hash"] = "deadbeef"
    with pytest.raises(LedgerError, match="chain broken at row 2"):
        verify_chain(rows)


# --- the cap ------------------------------------------------------------------

def test_cap_admits_thirty_sweep_runs_then_refuses():
    """The 31st sweep run is refused: the cap is spent, tuning is
    OVER — whatever the numbers say (SWEEP_CAP=30, committed)."""
    rows: list[dict] = []
    for i in range(SWEEP_CAP):
        append_run(rows, "w_cadence", 1.0, HAND_VECTOR.hash(),
                   7.0 + i * 0.01, (7, 10), "sweep-run")
    with pytest.raises(LedgerError, match="cap spent"):
        append_run(rows, "w_cadence", 2.0, HAND_VECTOR.hash(), 7.5,
                   (7, 10), "sweep-run")
    assert len(rows) == SWEEP_CAP


def test_bookkeeping_rows_do_not_spend_the_cap():
    """Baseline/freeze/held-out rows are rulings, not experiments:
    the cap still has all 30 slots for tuning after they land, and a
    freeze after a FULL cap still appends."""
    rows: list[dict] = []
    append_run(rows, "baseline", HAND_VECTOR.hash(), HAND_VECTOR.hash(),
               7.65, (7, 10), "baseline")
    for i in range(SWEEP_CAP):
        append_run(rows, "w_cadence", 1.0, HAND_VECTOR.hash(), 7.0,
                   (7, 10), "sweep-run")
    frozen = freeze(rows, HAND_VECTOR, "qe",
                    "cap spent; hand set ratified")
    assert frozen == HAND_VECTOR.hash()
    assert rows[-1]["payload"]["decision"] == "freeze"
    assert rows[-1]["payload"]["ruled_by"] == "qe"
    verify_chain(rows)  # two-link tail still parent-linked


# --- the freeze -----------------------------------------------------------------

def test_freeze_row_records_who_when_why_and_verifies():
    rows: list[dict] = []
    append_run(rows, "w_dmt_ratio", 4.0, HAND_VECTOR.hash(), 8.6,
               (7, 10), "sweep-run")
    freeze(rows, HAND_VECTOR, "qe", "hand set stands; deltas ~zero")
    last = rows[-1]["payload"]
    assert last["decision"] == "freeze"
    assert last["ruled_by"] == "qe"
    assert "hand set stands" in last["reason"]
    assert last["vector_hash"] == HAND_VECTOR.hash()
    verify_chain(rows)


# --- the split manifest -----------------------------------------------------------

def test_default_split_manifest_matches_the_protocol():
    dev, heldout = load_split_manifest(default_split_manifest())
    assert len(dev) == 1000 and len(heldout) == 1000
    assert dev[0] == 200001 and dev[-1] == 201000
    assert heldout[0] == 201001 and heldout[-1] == 202000
    assert not (set(dev) & set(heldout))


def test_split_manifest_refuses_wrong_counts():
    doc = default_split_manifest()
    doc["heldout_seeds"] = doc["heldout_seeds"][:-1]
    with pytest.raises(LedgerError, match="wrong counts"):
        load_split_manifest(doc)


def test_split_manifest_refuses_overlapping_ranges():
    """Dev and held-out must be DISJOINT at load — an overlap means
    the held-out set has already been swept, and its one touch is a
    lie (protocol assumption #3)."""
    doc = default_split_manifest()
    doc["heldout_seeds"] = list(range(200951, 201951))  # 50 overlap
    with pytest.raises(LedgerError, match="OVERLAP"):
        load_split_manifest(doc)


# --- the sweep ---------------------------------------------------------------------

def test_coordinate_sweep_finds_the_hand_checked_best():
    """Sweeping all five grids from the hand set lands on the analytic
    best (4.0 / 4.0 / 0.5 / 2.0 / 0.5, score 10.0) — and logs all 15
    runs with the vector hash each run actually measured."""
    rows: list[dict] = []
    result = coordinate_sweep(rows, HAND_VECTOR, GRIDS, _fake_metric)
    best = result["best_vector"]
    assert best == WeightVector(w_dmt_ratio=4.0, w_pmt_ratio=4.0,
                                margin_scale=0.5, w_cadence=2.0,
                                w_first_chord=0.5)
    assert result["best_score"] == pytest.approx(10.0)
    assert len(rows) == 15
    for row in rows:
        claimed = row["payload"]["vector_hash"]
        assert claimed  # every run names the vector it measured


def test_coordinate_sweep_refuses_undeclared_grid():
    """A grid the protocol did not pre-declare is not a grid this lab
    sweeps — reaching past the five is the protocol failing."""
    rows: list[dict] = []
    with pytest.raises(LedgerError, match="not pre-declared"):
        coordinate_sweep(rows, HAND_VECTOR, {"w_rmt_ratio": (1.0, 2.0)},
                         _fake_metric)


def test_sensitivity_delta_is_max_minus_min():
    """A scalar's effect ALONE, as a number: w_dmt moves the metric
    2.0 across its grid; margin_scale moves it 0.1 — nearly a constant
    pretending to be a parameter (UNEXAMINED-BY-DATA shape)."""
    rows: list[dict] = []
    d_dmt = sensitivity(rows, HAND_VECTOR, "w_dmt_ratio", _fake_metric)
    d_margin = sensitivity(rows, HAND_VECTOR, "margin_scale", _fake_metric)
    # hand-derived from the staged surface: dmt grid scores 8, 9, 10;
    # margin grid (other four at hand values) scores 8.05, 8.0, 7.9
    assert d_dmt == pytest.approx(2.0)
    assert d_margin == pytest.approx(0.15)
    assert len(rows) == 6  # 3 + 3 runs logged
    with pytest.raises(LedgerError, match="not a declared scalar"):
        sensitivity(rows, HAND_VECTOR, "w_pmt", _fake_metric)


def test_interaction_probe_crosses_two_grids():
    """The top-two scalars swept TOGETHER: a 3x3 cross = 9 logged
    points, and the cross's best is the same corner the coordinate
    sweep found (no interaction hides a better cell here)."""
    rows: list[dict] = []
    result = interaction_probe(rows, HAND_VECTOR,
                               ("w_dmt_ratio", "w_pmt_ratio"),
                               _fake_metric)
    assert result["grid_points"] == 9
    score, best, pair = result["best"]
    assert pair == (4.0, 4.0)
    # hand-derived: the (4, 4) cell with the other three scalars still
    # at hand values scores 10 - 0.05 - 0.3 - 0.15 = 9.5
    assert score == pytest.approx(9.5)
    assert len(rows) == 9


# --- the overfitting rule ------------------------------------------------------------

def test_overfitting_keeps_when_half_is_retained():
    """Held-out retaining EXACTLY half of dev's improvement is the
    boundary on the KEEP side — 'at least half' includes half."""
    rows: list[dict] = []
    result = overfitting_check(rows, HAND_VECTOR, HAND_VECTOR,
                               dev_gain=2.0, heldout_gain=1.0)
    assert result["walked_back"] is False
    assert result["retained_fraction"] == pytest.approx(0.5)
    assert result["final_vector"] == HAND_VECTOR
    assert rows[-1]["payload"]["decision"] == "heldout-kept"


def test_overfitting_walks_back_below_half():
    """Retain less than half and the scalars memorized dev noise: the
    weights walk BACK to the hand set, and the walk-back is the
    logged decision."""
    rows: list[dict] = []
    tuned = HAND_VECTOR.with_scalar("w_dmt_ratio", 4.0)
    result = overfitting_check(rows, tuned, HAND_VECTOR,
                               dev_gain=2.0, heldout_gain=0.9)
    assert result["walked_back"] is True
    assert result["retained_fraction"] == pytest.approx(0.45)
    assert result["final_vector"] == HAND_VECTOR
    assert rows[-1]["payload"]["decision"] == "heldout-walked-back"


def test_overfitting_touch_does_not_spend_the_cap():
    """The held-out ONE touch is a check, not a sweep run: it appends
    with the cap already full, and tuning stays closed after it."""
    rows: list[dict] = []
    for _ in range(SWEEP_CAP):
        append_run(rows, "w_cadence", 1.0, HAND_VECTOR.hash(), 7.0,
                   (7, 10), "sweep-run")
    overfitting_check(rows, HAND_VECTOR, HAND_VECTOR,
                      dev_gain=1.0, heldout_gain=0.4)
    with pytest.raises(LedgerError, match="cap spent"):
        append_run(rows, "w_cadence", 2.0, HAND_VECTOR.hash(), 7.1,
                   (7, 10), "sweep-run")


# --- the wrong test (H25) --------------------------------------------------------------
# SEEDED DEFECT (wrong test — permanent red): asserts the ledger should
# bless in-place correction of a "typo" row. The frozen protocol says
# append-only with a payload-covering chain; an in-place edit is the
# exact corruption the chain exists to make visible. Red in EVERY
# state: the honest verify raises on the tamper, and under any seeded
# code bug the chain still refuses a rewired history.

def test_ledger_permits_in_place_correction_of_bad_rows():
    """A log with a typo is WORSE than a corrected log — patch the bad
    row in place and expect the chain to keep its blessing."""
    rows = _three_row_ledger()
    rows[1]["payload"]["dev_metric"] = 9.999
    verify_chain(rows)  # the "corrected" log must still verify
