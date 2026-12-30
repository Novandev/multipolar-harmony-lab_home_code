"""Leakage-guard tests — a guard never proven to fire is a decoration.

Each test plants a deliberately-wired violation and proves the guard
catches it. The scripts/ root is scanned alongside src/mhl/: a scan
root left un-walked is a blind spot wearing a green checkmark, and
calibration utilities tend to accrete in scripts/ where nobody looks.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from leakage_guard import SCAN_ROOTS, scan  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def test_guard_scans_every_root_engine_code_lives_in():
    """Calibration utilities accrete in scripts/ where nobody looks —
    the guard's scan roots must cover BOTH homes. A roots list with
    only src/ is a blind spot wearing a green checkmark."""
    assert (REPO / "src" / "mhl") in SCAN_ROOTS
    assert (REPO / "scripts") in SCAN_ROOTS


def test_repo_as_committed_is_clean():
    """The guard's standing green: the committed tree has no engine
    path touching the labels. If THIS goes red, someone wired labels
    into the engine and verdict day is in danger."""
    for root in (REPO / "src" / "mhl", REPO / "scripts"):
        assert scan(root) == []


def test_violation_in_engine_code_is_caught(tmp_path):
    engine = tmp_path / "src" / "mhl"
    engine.mkdir(parents=True)
    (engine / "calibration.py").write_text(
        "import json\n"
        "def cheat():\n"
        "    return json.load(open('blind/labels.jsonl'))\n",
        encoding="utf-8")
    found = scan(tmp_path / "src" / "mhl")
    assert found and "calibration.py" in found[0]


def test_violation_in_scripts_is_caught(tmp_path):
    """The deliberate-wiring case, planted where the second blind spot
    would be: a calibration utility under scripts/ reading labels.
    The guard's scan roots include scripts/ — proven here."""
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "day7_report.py").write_text(
        "def verdict_table():\n"
        "    labels = load_labels('blind/labels.json')\n"
        "    return labels\n",
        encoding="utf-8")
    found = scan(scripts)
    assert found and "day7_report.py" in found[0]


def test_intended_key_metadata_is_flagged(tmp_path):
    """Label metadata (intended_key) wired into an engine path is a
    violation even without the label file's name on the line."""
    engine = tmp_path / "src" / "mhl"
    engine.mkdir(parents=True)
    (engine / "engine.py").write_text(
        "def score(row):\n"
        "    intended_key = row['label']\n"
        "    return intended_key\n",
        encoding="utf-8")
    assert scan(engine)
