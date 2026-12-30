"""Provenance script for data/emissions.json — the emission table is
COMMITTED DATA (M02-P4); this script is how it was generated, kept so
a value change is a dated amendment diffed against a regenerable base.

Rule (hand-set, cited in the M02 ladder):
  - unmarked chord with pitch classes ⊆ the key's scale:
      root is the key's tonic or dominant anchor (tonic+7) -> 2
      anything else -> 1 (the shared diatonic mass — the Cmaj<->Amin
        ambiguity priced honestly: it can't decide, so it doesn't;
        relative pairs share all seven scale pcs, so scale-fit alone
        can never distinguish a reading — the functional anchors do)
      (chords not ⊆ the key's scale -> 0)
  - ◦/+-marked chord (R12 dual-key emission): 2 if it fits the
    PARALLEL key's scale, else 1 if it fits the reading key's scale,
    else 0.
Scales: major = tonic+{0,2,4,5,7,9,11}; minor = natural minor
tonic+{0,2,3,5,7,8,10}.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mhl.chords import QUALITY_INTERVALS, PITCH_NAMES  # noqa: E402
from mhl.keys import ALL_KEYS, MODES                   # noqa: E402

MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)


def scale_pcs(tonic: int, mode: str) -> frozenset[int]:
    base = MAJOR_SCALE if mode == "major" else MINOR_SCALE
    return frozenset((tonic + o) % 12 for o in base)


def key_name(t: int, m: str) -> str:
    return f"{PITCH_NAMES[t]}{'maj' if m == 'major' else 'min'}"


def main() -> None:
    relative_of = {}
    for t in range(12):
        relative_of[key_name(t, "major")] = scale_pcs((t + 9) % 12, "minor")
        relative_of[key_name(t, "minor")] = scale_pcs((t + 3) % 12, "major")

    chords = []  # (symbol, pcs, borrow, root)
    for r in range(12):
        for q in QUALITY_INTERVALS:
            pcs = frozenset((r + iv) % 12 for iv in QUALITY_INTERVALS[q])
            suffix = {"maj": "", "min": "m"}.get(q, q)
            chords.append((f"{PITCH_NAMES[r]}{suffix}", pcs, None, r))
    for r in range(12):
        for q in ("maj", "min", "7", "m7"):
            pcs = frozenset((r + iv) % 12 for iv in QUALITY_INTERVALS[q])
            suffix = {"maj": "", "min": "m"}.get(q, q)
            for mark in ("◦", "+"):
                chords.append((f"{mark}{PITCH_NAMES[r]}{suffix}", pcs, mark, r))

    table: dict[str, dict[str, int]] = {}
    for symbol, pcs, borrow, root in chords:
        row: dict[str, int] = {}
        for t in range(12):
            for m in MODES:
                kn = key_name(t, m)
                own = scale_pcs(t, m)
                if borrow:
                    par_t, par_m = t, ("minor" if m == "major" else "major")
                    if pcs <= scale_pcs(par_t, par_m):
                        v = 2
                    elif pcs <= own:
                        v = 1
                    else:
                        v = 0
                else:
                    if pcs <= own:
                        v = 2 if root in (t, (t + 7) % 12) else 1
                    else:
                        v = 0
                if v:
                    row[kn] = v
        table[symbol] = row

    out = Path(__file__).resolve().parent.parent / "data" / "emissions.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(
        {"version": 1, "rule": "M02-P4 hand-set; see scripts/gen_emissions.py",
         "table": table}, indent=1, sort_keys=True), encoding="utf-8")
    n = sum(len(r) for r in table.values())
    print(f"wrote {out}: {len(table)} chord rows, {n} nonzero supports")


if __name__ == "__main__":
    main()
