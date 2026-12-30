# The blind set — seal discipline

This directory holds the blind material. THE SEAL: labels commit to
the repo, the engine never reads them until Day 7's runbook says so.
The mechanical guard (`scripts/leakage_guard.py`) enforces the engine
side from today; the human side is procedure:

1. The extraction manifest (`extraction_manifest.json`) is committed
   BEFORE any label exists. The picker never runs again — not even
   "to check". Re-running a picker and comparing outputs is how
   blind sets quietly start being curated.
2. Labels go in `labels.jsonl`, one row per progression per section
   (per R4 a section IS a sentence), in the sheet schema below, in
   three sittings of fifty. The sitting ledger records counts, elapsed
   time, confidence distribution, and the genuinely-ambiguous count.
3. While labels are being made, the session NEVER suggests what a
   key "should" be. A hinted label is Novan's voice wearing the
   scribe's handwriting; the whole blind protocol exists to prevent
   exactly that. The scribe transcribes EXACTLY — free text,
   hesitations, everything.
4. The stopping rule (written before it was needed): if confidence
   visibly degrades mid-sitting, the sitting STOPS and resumes fresh.
   A tired ruling is a wrong ruling wearing authority.

## Label sheet schema (frozen before the first label — M03 P8)

Per row, JSON:

- `seed` — the corpus seed this progression carries
- `sentence_index` — 0-based, the section (R4: section = sentence)
- `governing_key` — the ruling: `{"letter": "D", "mode": "major"}`
- `confidence` — "high" | "medium" | "low"
- `genuinely_ambiguous` — true where BOTH readings are live; this
  column is the ambiguity machinery's ground truth (M04), so a rushed
  certainty is a corrupted instrument. FIRST-CLASS answer.
- `borrowing_marks` — per bar, which chords carry ◦ / + coloration
- `why` — free text, transcribed exactly, including hesitations

## EXAMPLE row — pending sitting #0

The example row is ruled BY NOVAN, out loud, transcribed exactly —
the format is proven on real use, never on an invented example. The
toy progression for sitting #0 is staged; the row lands here when the
sitting happens. Until then this file carries the schema and the
placeholder, and that placeholder is honest: no label exists yet.

## Hash chain

extraction_manifest.json (selection_hash) -> labels.jsonl (committed
with its own sha256 in the manifest) -> sitting_ledger.md. Every hop
is checkable by a cold reader; a blind protocol whose papers can't be
walked by a stranger is a claim, not a protocol.
