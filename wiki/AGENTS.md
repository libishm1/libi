# Libi Knowledge Base Schema

This knowledge base follows the OpenKB wiki layout and extends it for the Libi
Tamil–English bisyllabary project.

## Directory structure

- `sources/`: deterministic local conversions of files in `../raw/`; do not hand-edit.
- `sources/images/`: extracted document figures and page renders.
- `summaries/`: one evidence-grounded summary per source document or source bundle.
- `concepts/`: cross-source technical and design synthesis.
- `entities/`: named projects, repositories, scripts, datasets, people, and writing systems.
- `explorations/`: dated research questions, experiments, and decisions.
- `reports/`: repository audits, extraction reports, validation reports, and plans.

## Page format

- Use UTF-8 Markdown and OpenKB/Obsidian wikilink syntax.
- Summary, concept, and entity pages begin with YAML frontmatter.
- Required fields are `type`, `description`, and `sources`.
- Preserve source/claim boundaries. Mark hypotheses and planned work explicitly.
- Human glyph judgements are ground truth for style; OCR and model scores are evidence,
  never automatic acceptance criteria.

## Project vocabulary

- `Tamil-247`: 12 independent vowels + 18 pure consonants + 216 consonant-vowel
  combinations + aytham. These are 247 orthographic units, not literally 247 syllables.
- `Libi glyph`: a human-designed or machine-proposed script form.
- `dual readability`: legibility against a Tamil target and its Latin/Tanglish reading.
- `bisyllabary`: provisional project term for this dual-script syllabic mapping; it does
  not mean a two-syllable word and must not imply an established linguistic category.
- `HILT`: human-in-the-loop tooling/development; humans author, select, correct, and
  approve while software generates, measures, retrieves, and records provenance.
