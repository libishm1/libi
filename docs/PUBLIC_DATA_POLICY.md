# Public data policy

This repository publishes the reproducible software and project-owned artifacts
needed to develop and evaluate the Libi Tanglish bisyllabary.

## Included

- source code, tests, schemas, and command-line tools;
- the normalized Tamil-247 target inventory;
- generated blank capture sheets and their manifests;
- synthetic examples used by tests and documentation;
- curated project documentation, concepts, summaries, and research notes; and
- metadata that identifies pinned external research repositories.

The unit frequencies in `data/inventory/tamil_247_frequency.csv` and `pilot-01.json`
are derived from [wordfreq](https://github.com/rspeer/wordfreq) by Robyn Speer,
whose data is CC BY-SA 4.0. The derived tables carry the same license.

## Kept local

`data/ingest/` contents, including reader answers, are ignored by Git. Publish a
glyph on purpose with `git add -f`.

The following inputs are intentionally ignored by Git:

- artist captures, sketches, scans, and unpublished glyph submissions;
- personal notes, conversation exports, handover archives, and project memory;
- third-party PDFs, full-text conversions, extracted images, and OCR evidence;
- source workbook sheet extracts; and
- working checkouts of external repositories.

These files may be placed in `raw/`, `wiki/sources/`,
`data/inventory/source_sheets/`, and `references/<repository>/` for local
research. They are inputs to the local extraction workflow, not public project
assets. Publication of a human-authored glyph requires an explicit rights field
and an intentional addition outside the ignored private corpus.

The committed normalized inventory, schemas, capture templates, and synthetic
fixture are sufficient to run the public test suite without the local corpus.
