from __future__ import annotations

import math
from typing import Any


def _human(value: int) -> float:
    return value / 5.0


def harmonic(a: float, b: float) -> float:
    return 0.0 if a <= 0 or b <= 0 else 2.0 * a * b / (a + b)


def weighted_geometric(components: dict[str, tuple[float, float]]) -> float:
    available = {key: value for key, value in components.items() if value[0] is not None}
    total_weight = sum(weight for _, weight in available.values())
    if total_weight == 0:
        return 0.0
    epsilon = 1e-6
    return math.exp(
        sum((weight / total_weight) * math.log(max(epsilon, score)) for score, weight in available.values())
    )


def score_submission(record: dict[str, Any]) -> dict[str, Any]:
    review = record.get("human_review") or {}
    required = ("tamil_readability", "latin_readability", "style_fidelity", "stroke_naturalness")
    missing = [field for field in required if field not in review]
    if missing:
        return {"eligible": False, "missing_human_fields": missing}

    tamil = _human(review["tamil_readability"])
    latin = _human(review["latin_readability"])
    dual_human = harmonic(tamil, latin)
    machine = record.get("machine_scores") or {}
    tamil_machine = machine.get("tamil_exact", machine.get("tamil_script"))
    latin_machine = machine.get("latin_exact", machine.get("latin_script"))
    dual_machine = (
        harmonic(tamil_machine, latin_machine)
        if tamil_machine is not None and latin_machine is not None
        else None
    )
    continuity = machine.get("stroke_continuity")
    components = {
        "human_dual_readability": (dual_human, 0.50),
        "human_style_fidelity": (_human(review["style_fidelity"]), 0.25),
        "human_stroke_naturalness": (_human(review["stroke_naturalness"]), 0.15),
        "machine_dual_readability": (dual_machine, 0.07),
        "machine_stroke_continuity": (continuity, 0.03),
    }
    score = weighted_geometric(components)
    return {
        "eligible": min(tamil, latin) >= 0.4,
        "provisional": dual_machine is None or continuity is None,
        "score": round(score, 4),
        "minimum_human_readability": round(min(tamil, latin), 4),
        "components": {
            name: None if value is None else round(value, 4)
            for name, (value, _) in components.items()
        },
    }
