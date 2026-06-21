# OpenKB compatibility

This repository adopts OpenKB's knowledge layout and page conventions but uses a
deterministic local extractor for the initial organization.

Implemented locally:

- `raw/`, `.openkb/`, and `wiki/` directory structure;
- `wiki/AGENTS.md`, `index.md`, and `log.md`;
- source, summary, concept, entity, exploration, and report zones;
- YAML `type`, `description`, and `sources` metadata;
- Obsidian-style wikilinks;
- short-PDF Markdown and long-PDF per-page JSON sources;
- hash manifests and pinned external repositories.

Not run:

- OpenKB's LLM compilation pipeline;
- PageIndex tree generation;
- OpenKB query/chat/skill generation;
- updates to OpenKB's internal document hash registry.

Therefore `.openkb/hashes.json` is intentionally empty and the official
`openkb list` command would not treat the manually compiled pages as ingested
documents yet. Running `tools/build_local_kb.py` is offline and safe for the
deterministic source layer. It consumes private/local inputs when present and
skips missing inputs in a clean public clone. Its generated full-text source layer
is ignored by Git according to `PUBLIC_DATA_POLICY.md`. Running `openkb add` is a
separate, model-backed write operation that requires configuration/API access and
should first be tested on a copy because it can rewrite compiled wiki pages.
