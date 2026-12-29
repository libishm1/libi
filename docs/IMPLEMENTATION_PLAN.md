# Libi HILT implementation plan

## Goal and working definition

Build a human-in-the-loop design system in which each canonical Tamil target has
a stable Tamil reading, a strict Latin/Tanglish reading, one or more creator-led
Libi glyph proposals, reproducible variations, and independent evidence for both
readings. “Bisyllabary” is the project's provisional term for this dual-script
syllabic mapping; it does not mean two-syllable words.

Tamil-247 is phase zero, not the final English inventory. It contains 12 vowels,
18 pure consonants, 216 CV combinations, and aytham; pure consonants and aytham
are not syllables in the narrow linguistic sense.

## Phase 0 — Evidence and repository foundation (implemented)

- OpenKB-compatible `raw/` and `wiki/` zones.
- Local extraction of the paper, Unicode charts, Ambifusion paper, and 225-page
  CMCH handbook.
- Content-hash manifest and duplicate mapping for every raw/reference file.
- Eight pinned third-party repositories with licenses kept separate.
- Normalized, validated 247-row inventory with stable IDs.
- Versioned JSON Schema, example submission, validation CLI, provisional scoring,
  and tests.

Exit gate: `python -m pytest -q`, inventory validation, and example submission
validation all pass.

## Phase 1 — Complete artist-ingestion loop

Status: photographed sheets run from photo to ranked evidence. Open: item 3 for
artist-supplied SVG files, and the lineage, fragment and generator-run schemas
from item 1.

1. Add event schemas for review, lineage, fragments, and generator runs rather
   than expanding one submission object indefinitely.
2. Add a CLI command that imports an asset, calculates hash/dimensions, creates a
   draft JSON record, and never overwrites an existing submission.
3. Add SVG sanitation and structural extraction: paths, subpaths, bounding box,
   endpoints, approximate length, and control points.
4. Generate normal/transformed thumbnails and contact sheets with QR/short IDs.
5. Store reviewer events append-only so multiple people and repeated sessions are
   not collapsed into one mutable score.

Exit gate: the creator can add, validate, review, revise, and trace a glyph without
manually editing CSV files or losing the original image.

## Phase 2 — Prioritize the 247 rather than designing in table order

Status: `tools/build_pilot.py` publishes `data/inventory/tamil_247_frequency.csv`
and `pilot-01.json`. The 36 pilot targets cover 55% of the Tamil-247 units in
running text; the 36 most frequent would cover 67% but miss coverage rules. The
source is written Tamil (Wikipedia, web, Twitter), not Tanglish chat. Open: a
Tanglish corpus, morphological segmentation, and 5–10 proposals per target.

Build a Tanglish/Tamil corpus and estimate target frequency after Unicode
normalization and morphological segmentation. Select a balanced starter set by:

- high corpus frequency;
- coverage of every vowel sign and consonant family;
- likely fragment reuse;
- expected Tamil/Latin visual compatibility;
- known confusion pairs (`ல/ள`, `ர/ற`, `ந/ன/ண`, short/long vowels);
- artist interest and calligraphic leverage.

The Cherokee lesson is inventory discipline and learnability, not visual copying:
design and test reusable syllabic series, teach high-value forms first, and measure
confusions. The current repository contains no Cherokee ML generator to reuse; the
local Unicode chart is a character-system reference, and deeper Cherokee research
must be source-verified before it shapes the model.

Suggested pilot: 24–36 targets covering all 12 vowel behaviors across a carefully
chosen subset of consonant bodies, plus pure consonants. Do not train a neural
generator from the single `லி` seed.

Exit gate: a published priority list with corpus counts, coverage rationale, and
at least 5–10 human proposals per pilot target.

## Phase 3 — Machine-readable design grammar

Represent each accepted artist glyph at three synchronized levels:

- semantic: target ID, Tamil decomposition, Latin/Tanglish alternatives;
- structural: stroke graph, fragments, anchors, entry/exit, topology;
- geometric: SVG paths/centerlines, normalized metrics, raster previews.

Create a fragment vocabulary such as body, loop, stem, vowel mark, pulli, entry,
exit, bridge, and negative-space pocket. Each fragment stores compatible targets,
anchors, transform permissions, complexity cost, and parent artist assets.

Adapt the ambigenerator's Cartesian search and 2CAT's complexity balancing into a
constraint solver over fragment graphs. Keep transformations configurable; most
Libi forms may use identity/shared-skeleton constraints rather than rotation.

Exit gate: deterministic generation can reproduce every candidate from a run
manifest and can reject structurally illegal Tamil compositions before rendering.

## Phase 4 — Dual-readability baseline and HILT ranking

1. Build separate Tamil and Latin free-response review tasks.
2. Create confusion matrices and response-time baselines for artist originals,
   conventional fonts, and generated variants.
3. Train small recognizers only after enough human labels exist. Split by writer,
   target, and acquisition session to prevent leakage.
4. Use active learning: show humans candidates with high uncertainty, model
   disagreement, or Pareto novelty rather than simply the top score.
5. Preserve rejected and borderline samples as hard negatives.

Exit gate: ranking improves held-out human recognition yield compared with random
selection and does not reduce minority/rare-target coverage.

## Phase 5 — Controlled variation engine

Implement geometry-aware, seed-preserving operators before autoencoders:

- anchor-aware affine and elastic deformation;
- stroke-width and nib-angle variation;
- loop aperture and counter-size controls;
- entry/exit/bridge alternatives;
- vowel-mark attachment families;
- continuity-preserving Bézier edits;
- perturbations sampled from measured variation in the artist dataset.

Every output records seed IDs, operator versions, parameters, random seed, code
commit, and environment. Separate structural variation from texture rendering.

Exit gate: an artist can identify the parent style and edit selected SVG outputs
without repairing broken topology.

## Phase 6 — Representation learning

Begin only after the pilot has hundreds to low thousands of curated examples and
meaningful per-target coverage.

Model progression:

1. Metric/style encoder for retrieval and near-duplicate detection.
2. Conditional raster autoencoder as an exploratory baseline.
3. Stroke-graph or SVG sequence autoencoder with explicit target/content and
   creator-style conditioning.
4. Conditional VAE using reconstruction, KL regularization, topology, continuity,
   recognizer, and contrastive style losses.
5. Diffusion only when data and compute justify it; adapt Ambifusion's dual score
   combination while keeping a grammar/structure condition.

For a VAE, track the actual objective rather than saying “latent interpolation”:

`L = Lrecon + β KL(qφ(z|x) || N(0,I)) + λtopo Ltopo + λread Lread + λstyle Lstyle`

Latent interpolations are ideation proposals, not automatically valid phonetic
compositions. A blend between `ka` and `ta` has no inherent linguistic meaning.

Exit gate: held-out structural validity and human-selection yield beat the
deterministic variation baseline.

## Phase 7 — Tanglish and English extension

Do not enumerate all theoretical English syllables. Build a corpus-derived
phonological inventory with frequencies and explicit fallback composition.

1. Normalize Tamil transliteration and retain context-dependent alternatives.
2. Define an English phoneme inventory and syllabification policy.
3. Map shared CV nuclei to the Tamil-247 core.
4. Represent codas and consonant clusters through compositional marks/fragments,
   not thousands of untested precomposed glyphs.
5. Add Grantha/loan sounds only with their own target IDs and review evidence.
6. Version every mapping decision; never silently rewrite the Tamil-247 base.

Exit gate: a held-out Tanglish corpus round-trips through parser → Libi glyph
sequence → target readings with documented ambiguity and fallbacks.

## Phase 8 — Font and writing-system engineering

- Compile accepted vector assets into a development font.
- Use GSUB/GPOS only for documented shaping requirements.
- Test Unicode input, normalization, ligatures, marks, line breaking, and HarfBuzz
  output with golden fixtures.
- Test handwriting separately from font rendering; they are related datasets but
  not interchangeable.
- Conduct recognition studies at text, word, and sentence level.

Exit gate: deterministic shaping tests, no unresolved target collisions, and
human-readable pilot texts in both intended readings.

## Phase 9 — Fabrication and dissemination

After the 2D grammar is stable, reuse 2CAT's dual-profile concept for Rhino,
Grasshopper, 3D printing, CNC, and robotic drawing. Keep fabrication geometry in a
separate output adapter so manufacturing constraints never redefine linguistic
identity.

## Immediate next work session

1. Confirm the working definition of simultaneous versus transformed dual reading.
2. Draw the three pilot pages, ideally several rounds, and import them.
3. Run the blind reading test with at least five readers who are not the creator.
4. Use the measured pen width and geometry of those drawings to set the ranges for
   the Phase 5 variation operators.
5. Replace the hard-coded `லி` score with measured geometry plus human review.
6. Reproduce OCR only after installing/calibrating models; keep it optional.
