# Evaluation and scoring

## Principle

Scoring ranks candidates for human attention. It does not decide the script.
Human reading evidence is primary; OCR, geometry, and learned models are weak or
supporting signals.

## Current provisional score

Human 1–5 ratings are normalized to `[0, 1]`. Tamil and Latin readability are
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
