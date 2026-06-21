---
type: Concept
description: Combining denoising predictions from two target conditions after mapping both into one coordinate frame.
sources: [sources/2306.12049-ambifusion.md, summaries/ambiglyph-workflow.md]
---

# Ambifusion dual conditioning

Ambifusion averages the denoising guidance for a normal target and the inverse-
transformed guidance for a second target. Libi can reuse this dual-constraint
logic after it has adequate data and recognizers. A grammar or stroke graph must
still constrain Tamil structure.

## Related documents

- [[summaries/ambiglyph-workflow]]
