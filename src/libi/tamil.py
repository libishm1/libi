"""Tamil text segmentation into Tamil-247 units."""

from __future__ import annotations

import re
import unicodedata

PULLI = "\u0bcd"
VOWELS = "அஆஇஈஉஊஎஏஐஒஓஔ"
SIGNS = ("", "ா", "ி", "ீ", "ு", "ூ", "ெ", "ே", "ை", "ொ", "ோ", "ௌ")
AYTHAM = "ஃ"

_UNIT = re.compile(rf"[\u0b95-\u0bb9](?:[\u0bbe-\u0bcc]|{PULLI})?|[\u0b85-\u0b94]|{AYTHAM}")


def normalize(text: str) -> str:
    """NFC, so two-part vowel signs compare equal however they were typed."""
    return unicodedata.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "").strip()


def split_units(text: str) -> list[str]:
    """Split text into orthographic units. Grantha letters come out as units too."""
    return _UNIT.findall(normalize(text))


def decompose(unit: str) -> dict[str, str | None]:
    """Return the base consonant, vowel and written mark of one unit."""
    unit = normalize(unit)
    if unit == AYTHAM:
        return {"base_consonant": None, "vowel": None, "vowel_mark": None}
    if unit in VOWELS:
        return {"base_consonant": None, "vowel": unit, "vowel_mark": None}
    base, mark = unit[0], unit[1:]
    if mark == PULLI:
        return {"base_consonant": base, "vowel": None, "vowel_mark": PULLI}
    return {"base_consonant": base, "vowel": VOWELS[SIGNS.index(mark)], "vowel_mark": mark or None}
