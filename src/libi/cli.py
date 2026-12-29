from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ingest import load_json, validate_submission
from .inventory import load_inventory, validate_inventory
from .scoring import score_submission


def _emit(data) -> int:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def _write_new(path: Path, text: str) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return _emit({"written": str(path)})


def _run_loop(args, root: Path) -> int:
    """Artist-to-evidence commands. These need the ``image`` extra."""
    if args.command == "import-extraction":
        from .drafts import import_extraction

        return _emit(
            import_extraction(
                args.path,
                root=root,
                creator=args.creator,
                session=args.session,
                rights=args.rights,
                reading_mode=args.reading_mode,
                transform=args.transform,
                allow_unverified=args.allow_unverified,
            )
        )
    if args.command == "review-board":
        from .board import build_board

        return _write_new(args.output, build_board(root=root, targets=args.targets, rate=args.rate))
    if args.command == "contact-sheet":
        from .board import build_contact_sheet

        return _write_new(args.output, build_contact_sheet(root=root, targets=args.targets))
    from .reviews import append_events, rank, read_jsonl

    if args.command == "import-reviews":
        if not args.path.is_file():
            raise ValueError(f"no such file: {args.path}")
        return _emit(append_events(read_jsonl(args.path), root=root))
    return _emit(rank(root=root, min_readers=args.min_readers))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        # Tamil output fails on a default Windows console code page.
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(prog="libi")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate-inventory")
    submission = subparsers.add_parser("validate-submission")
    submission.add_argument("path", type=Path)
    score = subparsers.add_parser("score-submission")
    score.add_argument("path", type=Path)
    draft = subparsers.add_parser("import-extraction", help="create draft submissions from an extracted page")
    draft.add_argument("path", type=Path)
    draft.add_argument("--creator", required=True)
    draft.add_argument("--session", required=True)
    draft.add_argument("--rights")
    draft.add_argument(
        "--reading-mode",
        default="exploratory",
        choices=("simultaneous", "normal_tamil", "transformed_latin", "normal_latin", "exploratory"),
    )
    draft.add_argument(
        "--transform",
        default="identity",
        choices=("identity", "rotate_180", "mirror_x", "mirror_y", "negative_space", "shared_skeleton"),
    )
    draft.add_argument("--allow-unverified", action="store_true")
    board = subparsers.add_parser("review-board", help="write a blind reading test as one HTML file")
    board.add_argument("output", type=Path)
    board.add_argument("--targets", nargs="*")
    board.add_argument("--rate", action="store_true", help="style and stroke rating instead of reading")
    sheet = subparsers.add_parser("contact-sheet", help="write an overview page with targets shown")
    sheet.add_argument("output", type=Path)
    sheet.add_argument("--targets", nargs="*")
    reviews = subparsers.add_parser("import-reviews", help="append answers saved from a board")
    reviews.add_argument("path", type=Path)
    ranking = subparsers.add_parser("rank", help="summarise reading evidence and confusions")
    ranking.add_argument("--min-readers", type=int, default=5)
    args = parser.parse_args()

    if args.command in {"import-extraction", "review-board", "contact-sheet", "import-reviews", "rank"}:
        try:
            return _run_loop(args, root)
        except (ValueError, FileNotFoundError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1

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
