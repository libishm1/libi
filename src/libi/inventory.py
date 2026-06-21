from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Target:
    target_id: str
    number: int
    category: str
    tamil: str
    iso_formal: str
    ascii_strict: str
    tanglish_common: str


def load_inventory(path: Path) -> list[Target]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [
            Target(
                target_id=row["target_id"],
                number=int(row["no"]),
                category=row["category"],
                tamil=row["tamil"],
                iso_formal=row["iso_formal"],
                ascii_strict=row["ascii_strict"],
                tanglish_common=row["tanglish_common"],
            )
            for row in csv.DictReader(handle)
        ]


def validate_inventory(targets: list[Target]) -> list[str]:
    errors: list[str] = []
    if len(targets) != 247:
        errors.append(f"expected 247 targets, found {len(targets)}")
    for field in ("target_id", "number", "tamil", "ascii_strict"):
        values = [getattr(target, field) for target in targets]
        if len(values) != len(set(values)):
            errors.append(f"{field} is not unique (ASCII strict uniqueness is case-sensitive)")
    expected_categories = {
        "Uyir vowel": 12,
        "Mei consonant": 18,
        "Uyirmei CV": 216,
        "Aytham": 1,
    }
    counts = {category: sum(t.category == category for t in targets) for category in expected_categories}
    if counts != expected_categories:
        errors.append(f"category counts are {counts}, expected {expected_categories}")
    for index, target in enumerate(targets, start=1):
        expected = f"ta247-{index:03d}"
        if target.target_id != expected or target.number != index:
            errors.append(f"row {index} has unstable identity {target.target_id}/{target.number}")
    return errors


def index_inventory(targets: list[Target]) -> dict[str, Target]:
    return {target.target_id: target for target in targets}
