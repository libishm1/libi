---
type: Summary
description: Preserved hand-sketch, deterministic mutation generator, generated variants, and weak OCR validation for லி / li.
sources: [raw/archives/tamil_cursive_glyph_codex_handover.zip, sources/bundles/extracted/cursive_handover/tamil_cursive_glyph_codex_handover/README.md]
---

# Legacy `லி / li` handover

The bundle contains three uploaded images, a 30-cell raster mutation experiment,
repeated output archives, metadata, and two Python scripts. The generator uses
image processing and hard-coded drawing gestures; the OCR script compares
Tesseract language confidences. The preserved seed was historically more
Tamil-like than English-like but failed exact `லி` recognition.

The bundle is valuable as provenance and a first HILT artifact. Its scores are
not a learned measure and its code should be refactored only after the ingestion
and review contracts are stable.

## Related concepts

- [[concepts/hilt-glyph-development]]
- [[concepts/dual-readability-evaluation]]
- [[concepts/fragment-grammar]]
