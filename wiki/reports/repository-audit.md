---
type: Report
description: Concise repository inventory, extraction, reference, and verification status.
sources: [sources/file-manifest.json]
---

# Repository audit

- Raw and reference counts and unique content hashes are recorded in
  `reports/local-extraction.json` and `sources/file-manifest.json`.
- Tamil workbook: 247 records with expected category counts and stable IDs.
- PDF extraction: five local PDFs, including one 225-page per-page JSON source.
- External code: eight repositories pinned in `references/manifest.json`.
- First-party tests: inventory, `லி` identity, submission validation, and
  non-compensating readability gate.
- OCR runtime: Tesseract unavailable locally; historical OCR results preserved but
  not reproduced.
- Current generator: deterministic raster mutation only; no trained generator or
  autoencoder exists yet.

See `docs/TECHNICAL_AUDIT.md` for the code/math review.
