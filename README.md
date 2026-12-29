# Libi Tanglish Bisyllabary Lab

Human-in-the-loop tooling for designing a Tamil–English (Tanglish) script from
the canonical Tamil-247 inventory, artist-authored glyphs, controlled variation,
and dual-readability evaluation.

This repository uses an OpenKB-compatible knowledge layout:

- `raw/` is the ignored local zone for immutable source material and artist input.
- `wiki/` contains public summaries, concepts, entities, explorations, and reports;
  reproducible full-text source conversions remain local.
- `references/` records pinned third-party repositories while ignoring their local
  working checkouts; those repositories are not project code.
- `data/`, `schemas/`, and `src/libi/` contain the machine-readable HILT system.
- `output/` is reserved for generated runs and review boards.

Start with `wiki/index.md`, `docs/REPOSITORY_MAP.md`, and
`docs/IMPLEMENTATION_PLAN.md`. When the private source corpus and reference
checkouts are present, rebuild deterministic local extractions with:

```powershell
python .\tools\build_local_kb.py
```

See `docs/OPENKB_COMPATIBILITY.md` for the boundary between this offline layout
and OpenKB's optional LLM/PageIndex compiler. See
`docs/PUBLIC_DATA_POLICY.md` for the public/private data boundary.

## From drawing to evidence

Install with `pip install -e ".[image,dev]"`, then:

```powershell
# 1. Print data/templates/capture/pilot-01/libi-pilot-01-capture-book.pdf at 100%, draw, photograph
python .\tools\extract_capture_sheet.py photo.jpg .\data\templates\capture\pilot-01\manifest.json .\output\s01-p1
libi import-extraction .\output\s01-p1 --creator "Libish" --session s01
libi review-board .\output\read.html          # blind test, send to readers
libi review-board .\output\rate.html --rate   # style and stroke, for the design team
libi contact-sheet .\output\contact.html
libi import-reviews answers.jsonl
libi rank
```

For hand-drawn sheets, use the ready-to-print PDFs and extractor documented in
`docs/CAPTURE_AND_EXTRACTION.md`.
