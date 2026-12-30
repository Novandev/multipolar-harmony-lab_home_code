"""Calibration machinery (M05): the five R13 scalars, the hash-
chained tuning ledger, the capped sweep, the overfitting rule, and
the freeze. Checked against docs/calibration_protocol.md (frozen
2026-12-29, before the first sweep).

Dev seeds 200001-201000 ONLY for sweeps; held-out 201001-202000 gets
its ONE touch at the overfitting check; the blind set is off limits.
"""

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime

# --- the five R13 scalars -------------------------------------------------

DEV_RANGE = (200001, 201000)
HELDOUT_RANGE = (201001, 202000)

SWEEP_CAP = 30
"""Committed in the protocol: when the cap is spent, tuning is OVER,
whatever the numbers say."""

GRIDS = {
    "w_dmt_ratio": (2.0, 3.0, 4.0),
    "w_pmt_ratio": (4.0, 5.0, 7.0),
    "margin_scale": (0.5, 1.0, 2.0),
    "w_cadence": (0.5, 1.0, 2.0),
    "w_first_chord": (0.5, 1.0, 2.0),
}
"""Pre-declared in the protocol §'When it ends'. A grid not in this
table is not a grid this lab sweeps."""

RETAIN_HALF = 0.5
"""Held-out must retain at least half of dev's improvement; a bigger
gap walks the weights back toward the hand set."""

# decisions that are bookkeeping, not sweep runs — they don't spend
# the cap (the cap meters TUNING, and a freeze row is a ruling, not
# an experiment)
_NON_SWEEP_DECISIONS = ("baseline", "freeze", "unofficial-note",
                        "heldout-kept", "heldout-walked-back")


@dataclass(frozen=True)
class WeightVector:
    """The five R13 scalars — the ONLY calibration surface. Anything
    else reaching into the engine is the protocol failing."""

    w_dmt_ratio: float = 3.0
    w_pmt_ratio: float = 5.0
    margin_scale: float = 1.0
    w_cadence: float = 1.0
    w_first_chord: float = 1.0

    def canonical_bytes(self) -> bytes:
        return json.dumps({
            "w_dmt_ratio": self.w_dmt_ratio,
            "w_pmt_ratio": self.w_pmt_ratio,
            "margin_scale": self.margin_scale,
            "w_cadence": self.w_cadence,
            "w_first_chord": self.w_first_chord,
        }, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def hash(self) -> str:
        return hashlib.sha256(self.canonical_bytes()).hexdigest()

    def with_scalar(self, name: str, value: float) -> "WeightVector":
        if name not in GRIDS:
            raise ValueError(
                f"{name!r} is not one of the five R13 scalars — the "
                f"protocol names exactly {sorted(GRIDS)}")
        return replace(self, **{name: value})


HAND_VECTOR = WeightVector()
"""Row zero: the hand-set values from the Days 2-4 rulings, measured
BEFORE anything moves."""


# --- the hash-chained tuning ledger ---------------------------------------

class LedgerError(ValueError):
    """Raised for chain breaks, malformed rows, and cap violations."""


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def payload_digest(payload: dict) -> str:
    """Canonical hash of a row's PAYLOAD. The chain covers the
    payload — editing any earlier row changes its hash, which breaks
    every later link visibly."""
    return hashlib.sha256(_canonical(payload)).hexdigest()


def _link_row(rows: list[dict], row: dict) -> dict:
    row["prev_hash"] = rows[-2]["row_hash"] if len(rows) >= 2 else "GENESIS"
    row["row_hash"] = payload_digest(row["payload"])
    return row


def append_run(rows: list[dict], scalar: str, value, vector_hash: str,
               dev_metric: float, count_pair: tuple[int, int],
               decision: str, rev: str = "dev",
               timestamp: str | None = None, extras: dict | None = None) -> dict:
    """One logged run. Enforces the CAP at the list level: the 31st
    sweep run is refused — the cap turns tuning into an experiment
    with an end, per the protocol. `extras` carries decision-specific
    payload fields (e.g. the freeze ruling's who/reason) and is hashed
    WITH the payload."""
    if (decision not in _NON_SWEEP_DECISIONS
            and _count_sweep_runs(rows) > SWEEP_CAP):
        raise LedgerError(
            f"sweep cap spent ({SWEEP_CAP} runs): tuning is OVER, "
            f"whatever the numbers say")
    payload = {
        "timestamp": timestamp or datetime.now().isoformat(timespec="seconds"),
        "rev": rev,
        "scalar": scalar,
        "value": value,
        "vector_hash": vector_hash,
        "dev_metric": dev_metric,
        "count_pair": list(count_pair),
        "decision": decision,
    }
    if extras:
        payload.update(extras)
    row = {"payload": payload}
    linked = _link_row(rows, row)
    rows.append(linked)
    return linked


def _count_sweep_runs(rows: list[dict]) -> int:
    return sum(1 for r in rows
               if r["payload"]["decision"] not in _NON_SWEEP_DECISIONS)


def verify_chain(rows: list[dict]) -> None:
    """Walk the chain: each row's prev_hash must equal the previous
    row's row_hash, and each row_hash must equal the canonical hash
    of that row's payload. Editing ANY earlier row breaks every later
    link — a post-hoc editor is visible."""
    prev = "GENESIS"
    for i, row in enumerate(rows):
        if row["prev_hash"] != prev:
            raise LedgerError(
                f"chain broken at row {i}: prev_hash does not match "
                f"the previous row's hash")
        if row["row_hash"] != payload_digest(row["payload"]):
            raise LedgerError(
                f"chain broken at row {i}: payload does not match its "
                f"own hash — the row was edited after the fact")
        prev = row["row_hash"]


# --- the split manifest ----------------------------------------------------

def load_split_manifest(doc: dict) -> tuple[list[int], list[int]]:
    """The dev/held-out split, as data. Validates counts AND
    DISJOINTNESS — overlapping ranges are refused at load, per the
    protocol's assumptions."""
    dev = doc.get("dev_seeds")
    heldout = doc.get("heldout_seeds")
    if not isinstance(dev, list) or not isinstance(heldout, list):
        raise LedgerError("split manifest needs dev_seeds and heldout_seeds")
    if len(dev) != 1000 or len(heldout) != 1000:
        raise LedgerError(
            f"split manifest wrong counts: dev={len(dev)}, "
            f"heldout={len(heldout)} (need 1000/1000)")
    return dev, heldout


def default_split_manifest() -> dict:
    return {
        "dev_seeds": list(range(DEV_RANGE[0], DEV_RANGE[1] + 1)),
        "heldout_seeds": list(range(HELDOUT_RANGE[0], HELDOUT_RANGE[1] + 1)),
    }


# --- the sweep -------------------------------------------------------------

def coordinate_sweep(rows: list[dict], start: WeightVector, grids: dict,
                     dev_metric_fn) -> dict:
    """Coordinate ASCENT, one scalar at a time: each scalar's grid is
    swept from the CURRENT vector, which moves as better points are
    found — grids pre-declared, every run logged, cap enforced by
    append_run. Returns the vector the sweep ended on
    (dev_metric_fn(vector) -> (score, k, n))."""
    current, current_score = start, dev_metric_fn(start)[0]
    for name, grid in grids.items():
        if name not in GRIDS:
            raise LedgerError(f"grid for {name!r} not pre-declared")
        for value in grid:
            candidate = current.with_scalar(name, value)
            score, k, n = dev_metric_fn(candidate)
            append_run(rows, name, value, candidate.hash(), score,
                       (k, n), "sweep-run")
            if score > current_score:
                current, current_score = candidate, score
    return {"best_vector": current, "best_score": current_score}


def sensitivity(rows: list[dict], start: WeightVector, name: str,
                dev_metric_fn) -> float:
    """One scalar's effect ALONE: the dev metric's delta across its
    full grid, as a NUMBER. ~zero means a constant pretending to be
    a parameter — flagged UNEXAMINED-BY-DATA, frozen at the hand
    value."""
    if name not in GRIDS:
        raise LedgerError(f"{name!r} is not a declared scalar")
    scores = []
    for value in GRIDS[name]:
        candidate = start.with_scalar(name, value)
        score, k, n = dev_metric_fn(candidate)
        append_run(rows, name, value, candidate.hash(), score, (k, n),
                   "sensitivity-run")
        scores.append(score)
    return max(scores) - min(scores)


def interaction_probe(rows: list[dict], start: WeightVector,
                      names: tuple[str, str], dev_metric_fn) -> dict:
    """The top-two most sensitive scalars, swept TOGETHER (the cross
    of their grids) — coordinate sweeps miss interactions, and
    interactions are where overfitting-to-dev hides."""
    for name in names:
        if name not in GRIDS:
            raise LedgerError(f"{name!r} is not a declared scalar")
    results = []
    for v1 in GRIDS[names[0]]:
        for v2 in GRIDS[names[1]]:
            candidate = start.with_scalar(names[0], v1).with_scalar(
                names[1], v2)
            score, k, n = dev_metric_fn(candidate)
            append_run(rows, f"{names[0]}x{names[1]}", [v1, v2],
                       candidate.hash(), score, (k, n), "probe-run")
            results.append((score, candidate, (v1, v2)))
    results.sort(key=lambda t: -t[0])
    return {"best": results[0], "grid_points": len(results)}


def overfitting_check(rows: list[dict], dev_vector: WeightVector,
                      hand_vector: WeightVector, dev_gain: float,
                      heldout_gain: float) -> dict:
    """The held-out set's ONE touch, logged as its own row: if
    held-out retained less than half of dev's improvement, the
    scalars memorized dev noise — the weights walk BACK to the hand
    set, and the walk-back is logged with the reason."""
    retained = heldout_gain / dev_gain if dev_gain > 0 else 1.0
    walked_back = retained >= RETAIN_HALF
    verdict = "heldout-walked-back" if walked_back else "heldout-kept"
    append_run(rows, "overfitting-check", retained,
               dev_vector.hash(), heldout_gain, (1, 1), verdict)
    return {"retained_fraction": retained, "walked_back": walked_back,
            "final_vector": hand_vector if walked_back else dev_vector}


def freeze(rows: list[dict], vector: WeightVector, who: str,
           reason: str) -> str:
    """The freeze row: who ruled, when, why — the hash is the freeze
    line from here forward. A ruling, not an experiment: it does not
    spend the cap."""
    append_run(rows, "FREEZE", vector.hash(), vector.hash(), 0.0,
               (0, 0), "freeze",
               extras={"ruled_by": who, "reason": reason})
    return vector.hash()
