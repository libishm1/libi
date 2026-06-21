from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .inventory import Target, index_inventory


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_submission(
    record: dict[str, Any],
    *,
    schema: dict[str, Any],
    inventory: list[Target],
    repository_root: Path,
) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = [
        f"{'.'.join(str(item) for item in error.absolute_path) or '<root>'}: {error.message}"
        for error in sorted(validator.iter_errors(record), key=lambda error: list(error.path))
    ]
    if errors:
        return errors

    targets = index_inventory(inventory)
    target = targets.get(record["target_id"])
    if target is None:
        errors.append(f"unknown target_id {record['target_id']}")
    else:
        if record["target_tamil"] != target.tamil:
            errors.append(
                f"target_tamil {record['target_tamil']!r} does not match {target.target_id} ({target.tamil!r})"
            )
        if record["target_latin"] != target.ascii_strict:
            errors.append(
                f"target_latin {record['target_latin']!r} does not match ASCII_Strict "
                f"for {target.target_id} ({target.ascii_strict!r})"
            )

    asset = (repository_root / record["asset"]["path"]).resolve()
    try:
        asset.relative_to(repository_root.resolve())
    except ValueError:
        errors.append("asset.path escapes the repository")
        return errors
    if not asset.is_file():
        errors.append(f"asset does not exist: {record['asset']['path']}")
    elif sha256(asset) != record["asset"]["sha256"]:
        errors.append("asset.sha256 does not match the file")
    return errors
