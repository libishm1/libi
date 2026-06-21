---
type: Summary
description: Bilingual language-model experiment using Arabic-to-Hebrew transliteration to align both languages in one character space.
sources: [sources/2402.16065v1.md]
doc_type: short
full_text: sources/2402.16065v1.md
---

# Training a Bilingual Language Model by Mapping Tokens onto a Shared Character Space

Rom and Bar train comparable Arabic–Hebrew BERT models with and without a
deterministic Arabic-to-Hebrew transliteration step. Their reported translation
results favor the shared-script model, particularly for Arabic-to-Hebrew. The
paper supports a canonical shared representation as an alignment mechanism but
also reports that context-free transliteration creates unnatural spellings.

For Libi, the paper motivates stable shared target IDs and controlled mappings;
it does not validate visual dual-readability or glyph generation.

## Related concepts

- [[concepts/tanglish-canonical-representation]]
- [[concepts/hilt-glyph-development]]
