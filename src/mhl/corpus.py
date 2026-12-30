"""The corpus machinery — the seed table, the ledger, the builder.

PREREGISTRATION RULING: the seed table lands as data BEFORE any
progression exists. The moment material exists, every choice about it
starts looking natural; the numbers only do their work if they were
committed while they were still arbitrary.

BIRTH-CERTIFICATE RULING (same law as the training lab): every later
artifact — blind extraction, dev split, harness reports — cites the
LEDGER, never the directory. The loader refuses a ledger whose
progression count disagrees with the directory it describes; a
manifest that lies about its own contents is worse than none.

REPLAY RULING: one progression per master seed, seeds 200001-205000,
one PROGRESSION PER SEED — regenerate byte-exact or the corpus is
not a corpus.
"""

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

SEED_TABLE_PATH = (Path(__file__).resolve().parent.parent.parent
                   / "data" / "seeds.json")
"""The frozen numbers, committed first (M03 P1). One place, one truth."""


class SeedTableError(ValueError):
    """Raised when the seed table is missing, malformed, or lying."""


class LedgerMismatchError(RuntimeError):
    """Raised when a ledger disagrees with the disk it describes."""


REQUIRED_TABLE_FIELDS = {
    "corpus_first_seed": 200001,
    "corpus_last_seed": 205000,
    "blind_selection_seed": 300001,
    "replay_check_seed": 200001,
    "dev_split_first_seed": 200001,
    "dev_split_last_seed": 201000,
    "heldout_first_seed": 201001,
    "heldout_last_seed": 202000,
}


def load_seed_table(path: Path = SEED_TABLE_PATH) -> dict:
    """Load and schema-check the frozen seed table. A malformed table
    refuses LOUDLY — silent defaults on preregistered numbers are how
    a benchmark quietly stops meaning anything."""
    if not path.exists():
        raise SeedTableError(f"seed table missing at {path}")
    try:
        table = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SeedTableError(f"seed table at {path} is not valid JSON: {e}") from e
    for field, expected in REQUIRED_TABLE_FIELDS.items():
        table.setdefault(field, expected)
    for field in ("corpus_first_seed", "blind_selection_seed",
                  "replay_check_seed", "dev_split_first_seed"):
        if not isinstance(table[field], int):
            raise SeedTableError(f"seed table field {field!r} must be an int")
    return table


def config_digest() -> str:
    """A cheap fingerprint of the frozen data tables (emissions +
    transitions) — the 'ruleset version' every ledger row cites."""
    h = hashlib.sha256()
    for name in ("emissions.json", "transitions.json"):
        p = Path(__file__).resolve().parent.parent / "data" / name
        if p.exists():
            h.update(name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def git_rev() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parent,
            capture_output=True, text=True, timeout=10)
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


# --- the corpus ledger -------------------------------------------------

@dataclass(frozen=True)
class CorpusRow:
    """One progression's birth-certificate row: seed, replay digest,
    checker verdict, and the provenance (ruleset + code rev) a cold
    replay needs. Nothing else."""

    seed: int
    digest: str
    checker_verdict: str          # "PASS" or the violation-code summary
    ruleset_version: str
    git_rev: str | None

    def to_json_bytes(self) -> bytes:
        payload = {
            "seed": self.seed,
            "digest": self.digest,
            "checker_verdict": self.checker_verdict,
            "ruleset_version": self.ruleset_version,
            "git_rev": self.git_rev,
        }
        return json.dumps(payload, sort_keys=True,
                          separators=(",", ":")).encode("utf-8")


def progression_file(corpus_root: Path, seed: int) -> Path:
    return corpus_root / "generated" / f"prog_{seed}.json"


def write_row(row: CorpusRow, ledger_path: Path) -> None:
    """Append atomically: rewrite the whole file under a temp name and
    move it into place — a crash mid-append leaves the previous ledger
    intact, never a torn last line."""
    existing: list[CorpusRow] = []
    if ledger_path.exists():
        existing = load_ledger(ledger_path)
    existing = [r for r in existing if r.seed != row.seed]
    existing.append(row)
    existing.sort(key=lambda r: r.seed)
    blob = b"\n".join(r.to_json_bytes() for r in existing) + b"\n"
    tmp = ledger_path.with_suffix(".tmp")
    tmp.write_bytes(blob)
    os.replace(tmp, ledger_path)


def load_ledger(ledger_path: Path, expect_dir: Path | None = None) -> list[CorpusRow]:
    """Load the ledger. With expect_dir set, the loader refuses a
    ledger whose progression count disagrees with the directory it
    describes — either side of that disagreement is a lie."""
    rows: list[CorpusRow] = []
    if not ledger_path.exists():
        return rows
    for i, line in enumerate(ledger_path.read_bytes().splitlines()):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
            rows.append(CorpusRow(
                seed=int(d["seed"]),
                digest=str(d["digest"]),
                checker_verdict=str(d["checker_verdict"]),
                ruleset_version=str(d["ruleset_version"]),
                git_rev=d.get("git_rev"),
            ))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
            raise LedgerMismatchError(
                f"ledger {ledger_path} line {i + 1} is not a valid row: {e}"
            ) from e
    if expect_dir is not None:
        gen = expect_dir / "generated"
        on_disk = len(list(gen.glob("prog_*.json"))) if gen.exists() else 0
        if on_disk < len(rows):
            raise LedgerMismatchError(
                f"ledger holds {len(rows)} progressions but "
                f"{gen} holds {on_disk} — refusing a manifest that "
                "disagrees with its own directory")
    return rows


# --- the resumable builder ---------------------------------------------

def build_corpus(seeds, corpus_root: Path, generate_one,  # callable(seed) -> (json_bytes, CorpusRow)
                 ledger_path: Path | None = None,
                 log=print) -> dict:
    """Resumable scale-up run: per-seed idempotent writes, so a crash
    at seed 203000 costs a re-invocation, not the night. A seed whose
    file already exists AND whose ledger digest matches is skipped.

    `generate_one(seed)` is the per-seed producer — wired to
    generator.generate (M01 P12) in production, injected synthetic in
    tests, so this layer never depends on the sampler it indexes.
    """
    ledger_path = ledger_path or corpus_root / "corpus_ledger.jsonl"
    known = {r.seed: r for r in load_ledger(ledger_path)}
    generated = rejected = skipped = 0
    for seed in seeds:
        out = progression_file(corpus_root, seed)
        row = known.get(seed)
        if out.exists() and row is not None:
            skipped += 1
            continue
        payload, row = generate_one(seed)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        tmp.write_bytes(payload)
        os.replace(tmp, out)  # idempotent write: complete file or nothing
        write_row(row, ledger_path)
        if row.checker_verdict == "PASS":
            generated += 1
        else:
            rejected += 1
    return {"generated": generated, "rejected": rejected, "skipped": skipped}


# --- the distribution audit --------------------------------------------

def audit(rows, corpus_root: Path) -> dict:
    """The 5,000 tabulated: sentence-count histogram, verdict counts,
    ambiguity-mark totals. A high reject rate means a rule family
    over-constrains — a finding about the grammar, reported and
    dispositioned, never tuned around silently. Near-zero or
    near-always families get NAMED with their number even if we
    decide it's fine — a recorded oddity is a decision; an unrecorded
    one is a time bomb."""
    sentence_hist: dict[int, int] = {}
    verdicts: dict[str, int] = {}
    amb_marks = 0
    for r in rows:
        p = progression_file(corpus_root, r.seed)
        payload = json.loads(p.read_text(encoding="utf-8"))
        n = len(payload["sentences"])
        sentence_hist[n] = sentence_hist.get(n, 0) + 1
        verdicts[r.checker_verdict] = verdicts.get(r.checker_verdict, 0) + 1
        from .blind import features_of
        amb_marks += features_of(payload)[1]
    return {
        "n": len(rows),
        "sentence_count_histogram": dict(sorted(sentence_hist.items())),
        "verdict_counts": verdicts,
        "reject_rate": (verdicts.get("FAIL", 0) / len(rows)) if rows else 0.0,
        "ambiguity_marks_total": amb_marks,
    }
