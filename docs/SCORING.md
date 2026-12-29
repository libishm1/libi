# Evaluation and scoring

## Principle

Scoring ranks candidates for human attention. It does not decide the script.
Human reading evidence is primary; OCR, geometry, and learned models are weak or
supporting signals.

## Current provisional score

Human 1–5 ratings are divided by 5, so the range is `[0.2, 1]`. Tamil and Latin readability are
combined with the harmonic mean:

`Rhuman = 2 RT RL / (RT + RL)`

This penalizes a candidate that is excellent in one reading and poor in the
other. The implementation then uses a weighted geometric mean of available
components:

- human dual readability: 0.50
- human style fidelity: 0.25
- human stroke naturalness: 0.15
- machine dual readability: 0.07
- machine stroke continuity: 0.03

Missing machine measures are omitted and the remaining weights are normalized;
the result is marked provisional. Both human readings must be at least 2/5 for a
candidate to be rankable. “Rankable” is not “accepted.”

## Evidence from the reading test

`libi rank` works from the append-only log `data/ingest/reviews/events.jsonl`,
separately from the provisional score above. A reading counts only if:

- the reader typed it freely; the test page never contains the target;
- it is that reader's first look at that glyph in that script;
- the reader is not the glyph's creator, and reads the script.

Tamil must match exactly. Latin accepts `ascii_strict` or a listed Tanglish alias,
ignoring case. Readers do not type `l/L` or `n/N`, so the Latin test cannot
separate `ல/ள`; only the Tamil test does.

Each script reports correct answers, readers, and the lower end of the 95% Wilson
interval. The dual figure is the harmonic mean of the two lower ends. Glyphs under
five readers per script are listed but not rankable. `pareto` marks glyphs that no
other proposal for the same target beats on Tamil, Latin and style together.

Known limit: a reader who takes both tests sees each glyph twice. Script order is
random per reader, which balances this effect but does not remove it.

## Next evaluation layers

1. Free-response human recognition per language.
2. Pairwise confusion matrices across the 247 inventory.
3. Reviewer-normalized readability and response-time distributions.
4. Stroke geometry: component count, endpoints, junctions, curvature variation,
   self-intersection, pen lifts, and tangent continuity.
5. Style distance to a frozen set of creator-approved examples.
6. Calibrated Tamil and Latin recognizers trained on held-out writers and render
   conditions.
7. Robustness under scale, blur, print, phone photography, and handwriting speed.

Candidate selection should use Pareto fronts and explicit minimum constraints
before a scalar score. Otherwise a high style score can hide a failed reading.
