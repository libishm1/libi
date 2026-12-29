import json
from pathlib import Path

from libi.inventory import load_inventory
from libi.reviews import is_correct, wilson_lower
from libi.tamil import decompose, normalize, split_units

ROOT = Path(__file__).resolve().parents[1]
TARGETS = load_inventory(ROOT / "data" / "inventory" / "tamil_247.csv")


def test_every_target_is_one_unit_and_decomposes():
    for target in TARGETS:
        assert split_units(target.tamil) == [normalize(target.tamil)]
        parts = decompose(target.tamil)
        assert (parts["base_consonant"] is not None) == (target.category in {"Mei consonant", "Uyirmei CV"})
        assert (parts["vowel"] is not None) == (target.category in {"Uyir vowel", "Uyirmei CV"})


def test_word_segmentation_and_two_part_vowel_signs():
    assert split_units("தமிழ்") == ["த", "மி", "ழ்"]
    assert split_units("போ") == split_units("ப\u0bc7\u0bbe") == ["போ"]


def test_answer_matching():
    li = next(t for t in TARGETS if t.tamil == "லி")
    assert is_correct(li, "tamil", " லி ") and not is_correct(li, "tamil", "ளி")
    assert is_correct(li, "latin", "Li") and not is_correct(li, "latin", "le")


def test_small_samples_do_not_outrank_larger_ones():
    assert wilson_lower(1, 1) < wilson_lower(9, 10)


def test_pilot_meets_its_coverage_rules():
    pilot = json.loads((ROOT / "data" / "inventory" / "pilot-01.json").read_text(encoding="utf-8"))
    units = [normalize(item["tamil"]) for item in pilot["targets"]]
    parts = [decompose(unit) for unit in units]
    assert len(set(units)) == pilot["size"] == 36
    assert len({p["vowel"] for p in parts if p["vowel"] and p["base_consonant"]}) == 12
    assert len({p["base_consonant"] for p in parts if p["base_consonant"]}) == 18
    assert "லி" in units
    sheets = json.loads(
        (ROOT / "data/templates/capture/pilot-01/manifest.json").read_text(encoding="utf-8")
    )
    printed = {cell["target_id"] for page in sheets["pages"] for cell in page["cells"]}
    assert printed == {item["target_id"] for item in pilot["targets"]}
