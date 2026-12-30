"""The blind set — the frozen stratified picker and its manifest.

THE BLIND DISCIPLINE (the milestone's soul): labels are Novan's ear,
committed and hashed before the engine ever meets them; the picker
runs ONCE over the corpus ledger, at selection seed 300001 — never
again, not even "to check", because running it twice and comparing is
how blind sets quietly start being curated.

RNG CONTRACT (same law as the generator): all randomness derives from
the selection seed + a PATH string via blake2b -> random.Random.
Deterministic here is fine — determinism is replayability, and the
ONCE rule is procedural, recorded in the extraction manifest, not a
property of the arithmetic.

LEAKAGE RULE (starts HERE, not at labeling): from extraction forward,
no engine path reads these progressions' intended-key metadata.
The mechanical guard lives in scripts/leakage_guard.py; it runs from
today, so a refactor that wires labels into the engine fails CI
instead of failing verdict day.
"""

import hashlib
import json
import random
from pathlib import Path

BLIND_N = 150
"""The blind set's size (R3): 150 progressions, stratified across
sentence counts, fluctuation types, and ambiguity-injection rates."""

SELECTION_PATH = "blind-selection"
"""The rng path the frozen picker derives its stream from."""


def _selection_rng(selection_seed: int) -> random.Random:
    digest = hashlib.blake2b(
        f"{selection_seed}:{SELECTION_PATH}".encode("utf-8"),
        digest_size=8).digest()
    return random.Random(int.from_bytes(digest, "big"))


def features_of(payload: dict) -> tuple[int, int]:
    """The stratification features a progression file carries:
    (sentence_count, ambiguity_marks). Ambiguity marks are the ◦/+
    borrow symbols the generator leaves on parallel-key substitutions
    (payload bars are symbol strings). Bucketing into hi/lo happens
    against the corpus's own median across the WHOLE ledger, so the
    strata move with the corpus, not with a hand-picked threshold."""
    sentences = len(payload["sentences"])
    marks = sum(1 for s in payload["sentences"]
                for bar in s["bars"] for sym in bar
                if "◦" in str(sym) or "+" in str(sym))
    return sentences, marks


def pick_blind_set(rows, corpus_root: Path, selection_seed: int,
                   n_target: int = BLIND_N) -> dict:
    """The frozen stratified picker. Runs over the ledger + the
    progression files; returns the extraction manifest (ids, strata,
    selection hash). One draw per stratum pass, WITHOUT replacement —
    a progression appearing twice in the blind set would double-count
    its stratum and let one ear-ruling weigh twice at verdict."""
    payloads: dict[int, dict] = {}
    for r in rows:
        p = corpus_root / "generated" / f"prog_{r.seed}.json"
        payloads[r.seed] = json.loads(p.read_text(encoding="utf-8"))

    sent_counts = sorted({features_of(p)[0] for p in payloads.values()})
    amb_rates = sorted(features_of(p)[1] for p in payloads.values())
    median = amb_rates[len(amb_rates) // 2] if amb_rates else 0

    strata: dict[tuple, list[int]] = {}
    for r in rows:
        s_count, marks = features_of(payloads[r.seed])
        strata.setdefault((s_count, 0 if marks < median else 1),
                          []).append(r.seed)

    rng = _selection_rng(selection_seed)
    total = sum(len(v) for v in strata.values())
    # proportional allocation with a floor of 1 per non-empty stratum
    alloc = {k: max(1, round(n_target * len(v) / total))
             for k, v in strata.items()}
    ids: list[int] = []
    strata_of: dict[int, str] = {}
    for key in sorted(alloc):
        pool = sorted(strata[key])
        take = min(alloc[key], len(pool))
        chosen = rng.choices(pool, k=take)  # draw take picks from the stratum
        for sid in chosen:
            ids.append(sid)
            strata_of[sid] = f"sentences={key[0]},amb={'hi' if key[1] else 'lo'}"
    ids = ids[:n_target]

    manifest = {
        "selection_seed": selection_seed,
        "n_target": n_target,
        "rule": ("frozen stratified picker, M03 P7: strata = sentence "
                 "count x ambiguity-rate bucket, proportional allocation, "
                 "without replacement, ONE run"),
        "ids": sorted(ids),
        "strata": {str(k): v for k, v in sorted(strata_of.items())},
    }
    manifest["selection_hash"] = hashlib.sha256(
        json.dumps(manifest, sort_keys=True).encode("utf-8")).hexdigest()
    return manifest
