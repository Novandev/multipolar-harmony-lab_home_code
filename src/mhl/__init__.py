"""mhl — multipolar-harmony-lab core package.

Modules (fixed at M01):

- chords:   pitch and chord primitives (pure integer arithmetic).
- keys:     the 24-key space and the fluctuation relations
            (RMT/DMT/PMT predicates).
- parser:   the chord-symbol input format.
- grammar:  the rules file loader and schema (rules as DATA).
- checker:  the grammar checker — what admits a progression to the corpus.
- generator: the synthesizer — samples from the rules, checked output only.

Stdlib-only by design: no music21, no numpy unless a step proves it
needs it (PLAN.md says hand-rolled; keep it honest).
"""
