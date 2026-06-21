# Repository map

The layout follows OpenKB for evidence and a conventional Python project layout
for implementation. These zones have different provenance rules.

| Path | Role | Mutation policy |
|---|---|---|
| `raw/documents/` | Original PDF and Markdown research inputs | Immutable |
| `raw/archives/` | Original delivered ZIP packages | Immutable |
| `raw/extracted/` | Safe local extraction of the archives | Regenerated only |
| `wiki/sources/` | Deterministic source mirrors, PDF extraction, manifests | Regenerated only |
| `wiki/summaries/` | One evidence-grounded summary per source/bundle | Curated |
| `wiki/concepts/` | Cross-source technical synthesis and decisions | Curated |
| `wiki/entities/` | Named repositories, datasets, papers, and script systems | Curated |
| `wiki/explorations/` | Dated experiments and research questions | Append-oriented |
| `wiki/reports/` | Audits, extraction reports, and implementation plans | Regenerated/curated |
| `references/` | Pinned third-party repositories and license files | Do not modify |
| `data/inventory/` | Normalized Tamil-247 inventory and source sheets | Regenerated only |
| `data/ingest/` | Artist submissions moving through inbox/accepted/rejected | HILT state |
| `data/templates/capture/` | Printable PDF/SVG sheets and exact extraction manifests | Generated, versioned |
| `raw/captures/` | Unmodified photographs or scans from drawing sessions | Immutable |
| `schemas/` | Versioned machine-readable interchange contracts | Reviewed changes |
| `src/libi/` | Libi-specific implementation | Project code |
| `tools/` | Reproducible repository and data utilities | Project code |
| `tests/` | Validation of inventories, schemas, scoring, and transforms | Project code |
| `output/` | Generated candidates, review sheets, scores, checkpoints | Disposable runs |

`wiki/sources/file-manifest.json` catalogs every file in `raw/` and
`references/`, records SHA-256 hashes, and identifies content duplicates. The
external repository commits and license locations are pinned in
`references/manifest.json`.
