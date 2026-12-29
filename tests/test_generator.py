"""Generator acceptance tests — the P12 assistant's acceptance criteria.

Red until generate() is implemented (NotImplementedError) — TODO reds,
not defect reds. The determinism contract is load-bearing: the replay
proof (M01-P14) hangs on byte-identical re-derivation from seed+path.
"""

import hashlib

import pytest

from mhl.checker import check
from mhl.generator import generate
from mhl.keys import relation


def test_generate_returns_admitted_progression_with_digest(rules):
    prog, digest = generate(20261229, "smoke", rules)
    assert check(prog, rules) == []
    assert digest == prog.digest()


def test_same_seed_same_path_is_byte_identical(rules):
    a_prog, a_digest = generate(7, "replay/a", rules)
    b_prog, b_digest = generate(7, "replay/a", rules)
    assert a_digest == b_digest
    assert a_prog.canonical_bytes() == b_prog.canonical_bytes()


def test_different_paths_diverge(rules):
    _, a = generate(7, "replay/a", rules)
    _, b = generate(7, "replay/b", rules)
    assert a != b


def test_generation_survives_subprocess_reseed(rules):
    """PYTHONHASHSEED-proof: the rng path material must come from
    blake2b, never the salted built-in hash()."""
    import subprocess
    import sys
    from pathlib import Path
    src = Path(__file__).resolve().parent.parent / "src"
    script = (
        "import sys; sys.path.insert(0, %r);"
        "from mhl.generator import generate;"
        "from mhl.grammar import load_rules;"
        "rules = load_rules(%r);"
        "prog, d = generate(7, 'sub', rules);"
        "print(d)" % (str(src), str(Path(__file__).resolve().parent.parent
                                    / "rules" / "rules.json"))
    )
    import os
    outs = set()
    for seed in ("0", "12345"):
        env = dict(os.environ)
        env["PYTHONHASHSEED"] = seed
        r = subprocess.run([sys.executable, "-c", script], capture_output=True,
                           text=True, env=env, check=True)
        outs.add(r.stdout.strip())
    assert len(outs) == 1


def test_every_generated_sentence_closes_on_its_tonic(rules):
    prog, _ = generate(42, "cadence", rules)
    for s in prog.sentences:
        assert any(c.root % 12 == s.key.tonic for c in s.bars[-1])


def test_generated_key_moves_are_all_named_relations(rules):
    prog, _ = generate(99, "moves", rules)
    for a, b in zip(prog.sentences, prog.sentences[1:]):
        assert relation(a.key, b.key) in ("RMT", "PMT", "DMT-S", "DMT-D")


def test_retry_derivation_never_hand_edits(rules):
    """generate() with a path that collides with retries still
    terminates and the result admits — documented via max_retries
    contract."""
    prog, _ = generate(5, "retry-prone", rules, max_retries=4)
    assert check(prog, rules) == []


def test_unadmitted_within_budget_raises_runtimeerror(rules):
    with pytest.raises(RuntimeError):
        generate(5, "impossible", rules, max_retries=-1)
