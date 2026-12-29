"""The synthesizer: samples progressions from the rules, emits
checker-admitted output only. [ASSISTANT-TASK M01-P12]

YOU (the coding assistant) own this module. Full spec below — the test
suite in tests/test_generator.py is your acceptance criteria. Do not
change any other module to make this one work.

RNG contract (load-bearing for replay):
- All randomness flows from ONE master seed + a PATH string.
- Derive the per-call generator seed as: hashlib.blake2b(
  f"{master_seed}:{path}".encode("utf-8"), digest_size=8).digest() ->
  int.from_bytes(..., "big") -> random.Random(that int).
- NEVER use Python's built-in hash() for anything that touches output
  (it is salted per-process; two runs of the same seed must produce
  byte-identical progressions — the replay proof M01-P14 depends on
  it).

Sampling procedure (deterministic given seed+path):
1. Pick the first sentence key uniformly from keys.ALL_KEYS.
2. For each later sentence, pick a key related to the previous by
   RMT/PMT/DMT-S/DMT-D (uniform among the available relations' targets;
   re-pick if a sentence would break the 4-8 sentence / 16-32 bar
   budget and fall back to RMT, which always has a target).
3. Bars per sentence: uniform in 2-8 (R7), respecting the total budget.
4. Chords: pick roots from the sentence key's diatonic root set
   (checker.diatonic_roots), qualities from the VOC-1 allow-list
   (uniform). Split bars (two chords) allowed with p=0.2.
5. Cadence (CAD-1): the FINAL bar of every sentence carries a
   tonic-rooted chord (quality uniform among maj/7/m7).
6. Ambiguity (R12 flavor): with p=0.05 per bar, substitute a chord
   native to the PARALLEL key and mark it ('◦' if the sentence key is
   major, '+' if minor). Never in a final bar (keep the cadence).
7. Checker-gated: run checker.check(prog, rules). If violations,
   RE-DERIVE the whole progression from the same seed with path
   f"{path}#retry{n}" (n = 1, 2, ...) — never hand-edit a sampled
   progression to force it through.

API::

    generate(master_seed: int, path: str, rules: dict,
             *, max_retries: int = 32) -> tuple[Progression, str]

Returns (progression, digest) where digest is the blake2b replay
digest from progression.Progression.digest(). Raises RuntimeError
naming the seed, path, and last violations if not admitted within
max_retries.
"""

from .progression import Progression

__all__ = ["generate"]


def generate(master_seed: int, path: str, rules: dict,
             *, max_retries: int = 32) -> tuple[Progression, str]:
    """Sample a progression and admit it through the checker."""
    raise NotImplementedError("[ASSISTANT-TASK M01-P12] implement generate()")
