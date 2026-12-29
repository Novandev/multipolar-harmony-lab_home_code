"""Thin CLI: sample a batch of checker-admitted progressions into the
corpus. One JSONL file: one line per progression — digest, canonical
payload. corpus/generated/ is gitignored (regenerable by design).

Usage:
    py -3 scripts/generate_batch.py --seed 20261229 --n 500
        [--rules rules/rules.json] [--out corpus/generated/batch.jsonl]
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mhl.generator import generate           # noqa: E402
from mhl.grammar import load_rules           # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, required=True, help="master seed")
    ap.add_argument("--n", type=int, default=500, help="batch size")
    ap.add_argument("--rules", default="rules/rules.json")
    ap.add_argument("--out", default="corpus/generated/batch.jsonl")
    args = ap.parse_args()

    rules = load_rules(args.rules)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    written = 0
    with out.open("w", encoding="utf-8") as fh:
        for i in range(args.n):
            prog, digest = generate(args.seed, f"batch/{i}", rules)
            if digest in seen:
                continue  # dedup: identical canonical bytes
            seen.add(digest)
            fh.write(json.dumps({"digest": digest,
                                 "payload": prog.to_dict()},
                                sort_keys=True) + "\n")
            written += 1
    print(f"wrote {written} unique progressions ({len(seen)} digests) -> {out}")


if __name__ == "__main__":
    main()
