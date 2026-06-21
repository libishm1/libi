# Technical audit

## Current state

The original workspace contained five files: two research notes, two ZIP
packages, and one seven-page paper. The packages expand to a Tamil-247 workbook,
a matrix image, a hand-sketch handover, two Python scripts, repeated generated
images, metadata, and OCR results. The OpenKB conversion now catalogs all raw and
reference content by hash in `wiki/sources/file-manifest.json`.

The repository contains one working first-party prototype: a deterministic
raster mutation generator for `லி / li`. It does not contain a trained generator,
an autoencoder, a vector VAE, a bilingual classifier, or an OpenType compiler.
Those items appear only as research proposals.

## Existing `லி` generator at code and math level

The legacy generator is retained verbatim under `raw/extracted/`.

1. It estimates the paper background as a Gaussian blur `B = Gσ=22(I)` and
   computes a darkness response `D = B - gray(I)`.
2. It thresholds `D`, labels connected components, removes border/size outliers,
   crops the surviving region, and normalizes it to a 256×256 alpha mask.
3. It mutates the mask with inverse affine resampling, sinusoidal coordinate
   warps, binary dilation/erosion, Gaussian smoothing, and hard-coded Bézier-like
   polylines for entry, exit, loop, and vowel-mark gestures.
4. It enumerates a fixed 5×6 grid: five body styles by six `ி`-mark behaviors.
5. Its `heuristic_style_score` is a lookup-like sum of constants based on the
   selected preset. It does not inspect the resulting pixels.

Consequences:

- The 30 variants are useful as a contact-sheet proof of concept, not as learned
  design exploration.
- Geometry is tied to fixed pixel coordinates and to one seed's placement.
- The script saves variants and CSV metadata, but the bundled matrix/top-board
  artifacts were produced by code not present in the handover.
- The “best” cells are predetermined by the scoring constants, so they are not
  experimental evidence.

## Existing OCR validation

The legacy OCR script binarizes a crop and runs Tesseract separately with Tamil
and English models. It defines:

`tamil_script_score = tamil_conf / (tamil_conf + english_conf)`

and awards a nonzero exact score only when the target is a substring of the Tamil
OCR text. This is a weak diagnostic because confidence scales are not calibrated
across language models, Unicode normalization is absent, and one fixed crop rule
removes the top 70 rows. Tesseract is not installed in the current environment,
so the preserved historical result has not been reproduced locally.

The cloned `gnana70/tamil_ocr` reference uses CRAFT for text-region detection and
PARSeq recognizers for Tamil and English. It can be evaluated later with detection
disabled for isolated glyph crops. Its model is heavier than needed for the first
HILT iteration and must remain optional.

## Referenced generators: transferable mechanisms

### TheDressedMoleRat ambigenerator

The browser generator has a positional fragment lookup (start/middle/end), takes
the Cartesian product of alternatives, keeps pairs with equal fragment/stroke
budgets, and overlays the second reading after a 180° canvas rotation. The useful
mechanism is the explicit fragment grammar and compatibility budget. Libi should
replace the fixed Latin lookup and forced rotation with Tamil morphology,
artist-authored fragments, and configurable reading modes.

### 2CAT 3D Ambigram Generator

Each Latin character has a profile-complexity budget. The program reduces the
more complex word until both readings have compatible numbers of parts, pairs the
parts, extrudes the two profiles on orthogonal axes, and intersects the solids.
For Libi, “match complexity before pairing” is relevant; its Three.js/CSG and STL
implementation is a later fabrication branch, not a 2D script-design foundation.

### Ambifusion and Ambifusion2

For a transform `T`, target conditions A and B, and denoising prediction `ε`, the
core idea is approximately:

`εdual(x_t) = 0.5 εA(x_t) + 0.5 T⁻¹(εB(T(x_t)))`

Both score/noise predictions are expressed in the same coordinate frame before
averaging. The first repository uses class-conditional diffusion and classifier-
free guidance; the second applies the same idea to two text-prompt conditions in
a DeepFloyd IF pipeline. Ambigramability is estimated by generating samples and
counting how often target-conditioned classifiers accept both views.

For Libi this becomes a general dual-constraint principle. `T` may be identity,
rotation, mirror, negative-space extraction, or a renderer from a shared stroke
graph. It should not imply that every Libi glyph must be a rotational ambigram.

### MarkMakies Glyph-Generator

The repository generates random 16×16 pixel clusters, trains a basic binary CNN
on manually sorted `good`/`bad` folders, and uses the classifier to filter a large
random set. It contributes the rapid generate–contact-sheet–label–retrain loop.
Its random pixels and binary quality label are too coarse for Tamil structure and
should not be copied into the Libi generator.

## Shared-character paper

The local paper `2402.16065v1.pdf` trains Arabic–Hebrew BERT models after mapping
Arabic characters into Hebrew with a deterministic lookup. Its transliterated
model outperformed the otherwise comparable no-transliteration model on the
reported machine-translation experiment, especially Arabic-to-Hebrew. The useful
lesson is that a canonical shared representation can align related forms. The
paper also documents failure modes from a context-free lookup; Libi must retain
phonological/contextual alternatives instead of treating informal Tanglish as a
one-to-one encoding.

## Data finding

The workbook correctly contains 247 distinct Tamil strings and the expected
12/18/216/1 category counts. `ASCII_Strict` is unique only under case-sensitive
comparison (`l/L`, `r/R`, and `n/N` are meaningful distinctions). Stable IDs such
as `ta247-177` are therefore mandatory for files, databases, and APIs.

## Main technical risk

The hardest problem is not generation. It is obtaining reliable, independently
reviewed evidence that a novel form is readable as the intended Tamil unit and
as its intended Latin/Tanglish reading without collapsing either side into a
conventional font. The project should optimize a Pareto front of readability,
style, confusability, and stroke quality; a single OCR-weighted score is unsafe.
