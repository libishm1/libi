from pathlib import Path

from libi.inventory import load_inventory, validate_inventory


ROOT = Path(__file__).resolve().parents[1]


def test_tamil_247_inventory_is_complete_and_unique():
    targets = load_inventory(ROOT / "data" / "inventory" / "tamil_247.csv")
    assert validate_inventory(targets) == []


def test_li_has_stable_target_id():
    targets = load_inventory(ROOT / "data" / "inventory" / "tamil_247.csv")
    li = next(target for target in targets if target.tamil == "லி")
    assert li.target_id == "ta247-177"
    assert li.ascii_strict == "li"
