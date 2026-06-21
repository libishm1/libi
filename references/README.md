# Third-party references

These repositories are evidence and implementation references, not Libi project
code. Exact remotes, commits, and license-file locations are recorded in
`manifest.json`. Preserve their Git history and do not copy code into `src/libi/`
without a license and design review.

The 2CAT repository includes vendored JavaScript libraries. The Tamil OCR sparse
checkout retains source/configuration but excludes `ocr_tamil/model_weights/`;
the runtime can download current weights when that validator is deliberately
enabled. Repository-wide code metrics should exclude `.git/`, vendored libraries,
weights, and generated files.
