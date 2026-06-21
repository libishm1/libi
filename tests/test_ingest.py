from pathlib import Path

from libi.ingest import load_json, validate_submission
from libi.inventory import load_inventory


ROOT = Path(__file__).resolve().parents[1]


def test_example_submission_validates():
    errors = validate_submission(
        load_json(ROOT / "data" / "templates" / "glyph-submission.example.json"),
        schema=load_json(ROOT / "schemas" / "glyph-submission.schema.json"),
        inventory=load_inventory(ROOT / "data" / "inventory" / "tamil_247.csv"),
        repository_root=ROOT,
    )
    assert errors == []
