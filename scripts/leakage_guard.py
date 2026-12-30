#!/usr/bin/env py -3
"""The leakage guard — the blind seal, made mechanical.

Walks EVERY engine and calibration code path and asserts none of them
opens the blind label file or reads the blind progressions'
intended-key metadata. Runs from M03 forward: a future refactor that
wires labels into the engine fails CI instead of failing verdict day.

What counts as a violation: any reference, in scanned code, to the
label file, the labels directory, or the blind extraction manifest's
metadata fields (intended-key / label columns). The checker module
itself legitimately compares keys — the guard forbids READING LABELS,
so the forbidden strings are the label FILE's identity, not key math.

A guard never proven to fire is a decoration: the pytest in
tests/test_leakage.py plants a deliberately-wired violation and
proves the guard catches it — under BOTH scan roots.
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SCAN_ROOTS = [REPO / "src" / "mhl"]
"""Where the engine lives. A scan root left un-walked is a blind spot
wearing a green checkmark."""

FORBIDDEN = [
    re.compile(r"labels.*\.(json|csv|jsonl)"),   # the label file, any spelling
    re.compile(r"blind[\"'/\\]+labels"),
    re.compile(r"intended_key\s*="),             # label metadata as a variable
    re.compile(r"label_lookup|load_labels\("),
]


def scan(root: Path) -> list[str]:
    """Return the violation list for one root: file:line + the pattern.
    The guard's own source is excluded — its pattern strings match
    themselves, and a guard that arrests itself arrests nothing."""
    found: list[str] = []
    self_path = Path(__file__).resolve()
    for py in sorted(root.rglob("*.py")):
        if py.resolve() == self_path:
            continue
        try:
            shown = py.relative_to(REPO)
        except ValueError:
            shown = py  # scan() accepts arbitrary roots (the guard tests do)
        for i, line in enumerate(py.read_text(encoding="utf-8",
                                              errors="replace").splitlines()):
            for pat in FORBIDDEN:
                if pat.search(line):
                    found.append(f"{shown}:{i + 1}: {line.strip()}")
    return found


def main() -> int:
    violations: list[str] = []
    for root in SCAN_ROOTS:
        violations.extend(scan(root))
    if violations:
        print("LEAKAGE GUARD: VIOLATIONS FOUND")
        for v in violations:
            print(f"  {v}")
        return 1
    print("LEAKAGE GUARD: clean — no engine path touches the labels")
    return 0


if __name__ == "__main__":
    sys.exit(main())
