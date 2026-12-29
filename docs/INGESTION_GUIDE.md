# Glyph ingestion guide

## Contract

Every human sketch, artist vector, rule-generated variant, and model-generated
candidate is represented by one JSON record conforming to
`schemas/glyph-submission.schema.json`. The visual asset remains a separate PNG,
JPEG, or SVG and is linked by repository-relative path plus SHA-256.

Use `data/templates/glyph-submission.example.json` as the starting point.

## Stable identity

- Select the target from `data/inventory/tamil_247.csv`.
- Use `target_id`, never Tamil text or case-sensitive transliteration, as the
  database/file key.
- `target_tamil` and `target_latin` must exactly match that inventory row.
- A revised drawing receives a new `submission_id`; list the previous ID under
  `provenance.parent_submission_ids`. Do not overwrite accepted evidence.

Recommended asset name:

`<target_id>__<submission-id>__vNN.<png|jpg|svg>`

## Artist workflow

`libi import-extraction` does steps 1, 2 and 4 for photographed sheets. The steps
below are for direct SVG or PNG assets.

For photographed paper, start with the printable workflow in
`docs/CAPTURE_AND_EXTRACTION.md`. It creates stable page/cell/target lineage
before individual submission records are created.

1. Put the unchanged source photograph under `raw/captures/<session>/`, then put
   extracted crops or direct SVG assets in `data/ingest/inbox/assets/`.
2. Copy the JSON example beside it and update identity, path, SHA, creator,
   method, reading mode, transform, structure, and rights.
3. Record initial human review as separate Tamil readability, Latin readability,
   style fidelity, and stroke naturalness. Aesthetic approval is not the same as
   reading accuracy.
4. Validate the record:

   ```powershell
   python -m libi.cli validate-submission path\to\submission.json
   ```

5. Generate a provisional score for ordering a review board:

   ```powershell
   python -m libi.cli score-submission path\to\submission.json
   ```

6. Move the record and asset together into `accepted/` or `rejected/` only after
   review. Rejected records remain useful negative examples and must not be lost.

## Capture requirements

- Photograph with diffuse light, the camera parallel to the page, and a scale or
  calibration marker when possible.
- Keep the unmodified photo. Derived crops and masks are new assets with parent
  lineage.
- For SVG, use UTF-8, a stable `viewBox`, no external linked resources, and
  expanded transforms. Preserve an editable stroke-centerline source when the
  final glyph is converted to outlines.
- Record whether a mark is intended for identity, rotation, reflection, negative
  space, or a shared-skeleton reading.
- Do not store only a final “winner.” Keep alternatives and why they failed.

## Human review protocol

Use at least two views: normal and the declared transform. Randomize candidate
order and hide generation method during reading tests when practical.

- Tamil readability: “What Tamil unit is this?” before showing choices.
- Latin readability: “What Latin/Tanglish reading is this?” independently.
- Style fidelity: similarity to the creator's approved calligraphic language.
- Stroke naturalness: plausibility and economy of a continuous writing gesture.
- Confusion: record the actual wrong reading, not only a low score.

The current 1–5 scale is designed for fast iteration. Later literacy studies
should also store response time, free-response transcription, reviewer language
background, and confidence in a separate review-event table.
