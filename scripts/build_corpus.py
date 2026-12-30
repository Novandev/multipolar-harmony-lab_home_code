#!/usr/bin/env py -3
"""The corpus scale-up CLI — seeds 200001-205000, resumable.

Per-seed idempotent writes (complete file or nothing); the ledger
appends atomically; a mid-run crash costs a re-invocation, not the
night. The per-seed producer is generator.generate (M01 P12, an
assigned task): until it lands, this CLI refuses to run in production
mode and the machinery is proven by the synthetic-producer tests.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mhl import corpus  # noqa: E402


def main() -> None:
    table = corpus.load_seed_table()
    corpus_root = Path("data/corpus")
    try:
        from mhl.generator import generate
    except ImportError:
        print("generator (M01 P12) not yet implemented — corpus "
              "production run is staged until the assigned task lands")
        return

    from mhl.grammar import load_rules  # noqa: F401

    def generate_one(seed: int):
        raise NotImplementedError(
            "wire generate_one to generate() + checker verdict when P12 lands")

    stats = corpus.build_corpus(
        range(table["corpus_first_seed"], table["corpus_last_seed"] + 1),
        corpus_root, generate_one)
    print(f"corpus run: {stats}")


if __name__ == "__main__":
    main()
