# Printable capture and extraction workflow

The informal sketch page is useful for thinking, but automated extraction needs
three things that it lacks: stable page orientation, fixed crop rectangles, and a
target ID attached to every drawing. The capture sheets provide these while
leaving a large blank area for freehand work.

## Ready-to-print templates

- Pilot set, start here: 3 A4 pages, 36 targets, page code printed.
  `data/templates/capture/pilot-01/libi-pilot-01-capture-book.pdf`
- Complete Tamil-247 book: 21 A4 pages, 12 targets per page.
  `data/templates/capture/tamil247-a4-12up/libi-ta247-capture-book.pdf`
- `லி / li` exploration sheet: one A4 page with 12 independent proposals.
  `data/templates/capture/li-variations-a4-12up/libi-li-variations-capture-book.pdf`

Print at **actual size / 100%** on A4. Do not use “fit to page.” Each page has:

- four orientation markers for registration;
- a visible page ID such as `LIBI-TA247-P015`;
- 12 stable cell IDs;
- Tamil, strict Latin/Tanglish, and `ta247-NNN` labels outside the crop;
- pale drawing rectangles whose millimetre coordinates are stored in
  `manifest.json`.

## Drawing and photography

1. Draw only inside the pale rectangle. One rectangle is one candidate.
2. Keep strokes about 3–5 mm away from its border.
3. Use a dark pencil, pen, or marker. Very light construction lines may also be
   extracted, but create more paper-texture noise.
4. Fill in artist, date, and session at the top.
5. Photograph the complete page, including all four black markers and paper
   edges. Keep the camera parallel and use diffuse light without hand shadows.
6. Keep the original photograph unchanged as provenance.

## Extraction command

For a page from the full Tamil-247 book:

```powershell
python .\tools\extract_capture_sheet.py `
  .\raw\captures\session-001\page-015.jpg `
  .\data\templates\capture\tamil247-a4-12up\manifest.json `
  .\data\ingest\inbox\session-001-page-015 `
  --page-id LIBI-TA247-P015
```

For the single-page `லி` variation sheet, `--page-id` is optional:

```powershell
python .\tools\extract_capture_sheet.py `
  .\raw\captures\li-session\sheet.jpg `
  .\data\templates\capture\li-variations-a4-12up\manifest.json `
  .\data\ingest\inbox\li-session
```

The four corner markers fix position and orientation, so a photo can be taken
sideways or upside down. Three visible markers are enough. If fewer are readable
the command stops, because a page placed wrongly would file every drawing under
the wrong target. Two escape hatches exist, and both leave the orientation
unverified: `--page-edge-fallback` uses the paper outline, and
`--already-rectified` accepts an aligned scan. `--rotate` applies only to these.

Sheets generated from now on carry a page-ID code. `--page-id` is then optional,
and a mismatch is refused. The two older books have no code: keep passing
`--page-id` for the 21-page book, or regenerate it (the geometry is unchanged).

The extractor writes:

- a perspective-corrected page;
- one 512×512 grayscale/raw crop per cell;
- one 512×512 binary ink mask per cell;
- `extraction-manifest.json` with page/cell/target IDs, SHA-256 hashes, source
  image hash, crop geometry, and ink fraction.

Ink is detected by contrast against the surrounding paper, not by stretching each
crop to full range, so blank paper yields an empty mask. Each cell also records
`blank`, `ink_area_mm2` and `touches_edge` (the drawing may be cut off).

Blank cells are intentionally retained; this preserves the distinction between “not drawn” and “missing from extraction.”

## Create draft submissions

```powershell
libi import-extraction .\output\s01-p1 --creator "Libish" --session s01
```

Each drawn cell becomes `data/ingest/inbox/<submission-id>/` with the crop, mask,
centreline SVG, measured geometry and a validated `submission.json`. Running it
twice adds nothing. Nothing is overwritten.

## Generate a custom session

Generate selected targets in any order:

```powershell
python .\tools\generate_capture_templates.py `
  --output-dir .\data\templates\capture\pilot-01 `
  --basename libi-pilot-01 `
  --targets ta247-032 ta247-177 ta247-189
```

Generate 12 proposals for one target:

```powershell
python .\tools\generate_capture_templates.py `
  --output-dir .\data\templates\capture\ka-variations `
  --basename libi-ka-variations `
  --targets ta247-032 `
  --copies 12
```

Always keep the generated PDF, SVG pages, and manifest together. The extractor
uses the manifest that belongs to that exact template.
