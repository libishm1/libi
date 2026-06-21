from __future__ import annotations

import argparse
import json
from pathlib import Path

from .ingest import load_json, validate_submission
from .inventory import load_inventory, validate_inventory
from .scoring import score_submission


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(prog="libi")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate-inventory")
    submission = subparsers.add_parser("validate-submission")
    submission.add_argument("path", type=Path)
    score = subparsers.add_parser("score-submission")
    score.add_argument("path", type=Path)
    args = parser.parse_args()

    inventory = load_inventory(root / "data" / "inventory" / "tamil_247.csv")
    if args.command == "validate-inventory":
        errors = validate_inventory(inventory)
        print(json.dumps({"valid": not errors, "records": len(inventory), "errors": errors}, indent=2))
        return int(bool(errors))

    record = load_json(args.path)
    if args.command == "validate-submission":
        errors = validate_submission(
            record,
            schema=load_json(root / "schemas" / "glyph-submission.schema.json"),
            inventory=inventory,
            repository_root=root,
        )
        print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False, indent=2))
        return int(bool(errors))

    print(json.dumps(score_submission(record), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
