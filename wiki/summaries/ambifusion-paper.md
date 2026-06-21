---
type: Summary
description: Diffusion model that averages two orientation-conditioned denoising estimates and defines classifier-based ambigramability.
sources: [sources/2306.12049-ambifusion.md]
doc_type: short
full_text: sources/2306.12049-ambifusion.md
---

# Ambigram Generation by a Diffusion Model

Shirakawa and Uchida generate character-pair ambigrams without training on real
ambigrams. At each reverse-diffusion step, the model predicts noise for the first
class in the normal view and for the second class in a rotated view, maps both
predictions into one coordinate frame, and averages them. A conditional binary
classifier tests whether both views match their requested classes.

Ambigramability is the count of dual-classifier successes among `N` samples for
a class pair. It measures the generator-plus-classifier pipeline, not intrinsic
human readability. The paper identifies word-level generation and non-Latin
scripts as future work, so Tamil transfer remains an open research problem.

## Related concepts

- [[concepts/ambifusion-dual-conditioning]]
- [[concepts/dual-readability-evaluation]]
