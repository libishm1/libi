"""Turn an extraction run into draft glyph submissions. Never overwrites."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .ingest import load_json, sha256, validate_submission
from .inventory import index_inventory, load_inventory
from .tamil import decompose

INBOX = Path("data/ingest/inbox")


def iter_submissions(root: Path):
    """Yield ``(folder, record)`` for every stored submission, whatever its state."""
    for state in ("inbox", "accepted", "rejected"):
        for path in sorted((root / "data" / "ingest" / state).glob("*/submission.json")):
            yield path.parent, load_json(path)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def import_extraction(
    extraction_dir: Path,
    *,
    root: Path,
    creator: str,
    session: str,
    rights: str | None = None,
    reading_mode: str = "exploratory",
    transform: str = "identity",
    allow_unverified: bool = False,
) -> dict[str, Any]:
    import cv2

    from .geometry import measure

    if not _slug(session):
        raise ValueError("session needs at least one letter or digit")
    extraction = load_json(extraction_dir / "extraction-manifest.json")
    registration = extraction.get("registration", {})
    if not registration.get("orientation_verified") and not allow_unverified:
        raise ValueError(
            "page orientation was not verified by the corner markers, so target IDs may be wrong. "
            "Check the rectified page, then pass --allow-unverified."
        )
    inventory = load_inventory(root / "data" / "inventory" / "tamil_247.csv")
    targets = index_inventory(inventory)
    schema = load_json(root / "schemas" / "glyph-submission.schema.json")
    known = {record["asset"]["sha256"]: record["submission_id"] for _, record in iter_submissions(root)}

    created, skipped, blank, clipped = [], [], [], []
    for cell in extraction["candidates"]:
        if cell.get("blank", cell["ink_fraction"] < 0.001):
            blank.append(cell["cell_id"])
            continue
        raw = extraction_dir / cell["raw_asset"]["path"]
        mask_path = extraction_dir / cell["mask_asset"]["path"]
        for path, digest in ((raw, cell["raw_asset"]["sha256"]), (mask_path, cell["mask_asset"]["sha256"])):
            if sha256(path) != digest:
                raise ValueError(f"{path.name} changed after extraction; extract the page again")
        digest = cell["raw_asset"]["sha256"]
        if digest in known:
            skipped.append(known[digest])
            continue
        target = targets[cell["target_id"]]
        identity = f"{target.target_id}--{_slug(session)}--{_slug(cell['cell_id'])}--{digest[:8]}"
        geometry, centreline = measure(cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE))
        folder = root / INBOX / identity
        relative = (INBOX / identity / "raw.png").as_posix()
        record = {
            "schema_version": "1.0",
            "submission_id": identity,
            "target_id": target.target_id,
            "target_tamil": target.tamil,
            "target_latin": target.ascii_strict,
            "reading_mode": reading_mode,
            "transform": transform,
            "asset": {
                "path": relative,
                "media_type": "image/png",
                "sha256": digest,
                "canvas_width": geometry["canvas"][0],
                "canvas_height": geometry["canvas"][1],
            },
            "structure": decompose(target.tamil),
            "provenance": {
                "creator": creator,
                "method": "hand_drawn",
                "parent_submission_ids": [],
                "generator": None,
                "generator_parameters": {
                    "session": session,
                    "cell_id": cell["cell_id"],
                    "source_sha256": extraction["source_sha256"],
                },
                "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "rights": rights,
            },
            "tags": ["clipped"] if cell.get("touches_edge") else [],
        }
        folder.mkdir(parents=True, exist_ok=False)
        try:
            shutil.copyfile(raw, folder / "raw.png")
            shutil.copyfile(mask_path, folder / "mask.png")
            (folder / "centreline.svg").write_text(centreline, encoding="utf-8")
            for name, data in (("geometry.json", geometry), ("submission.json", record)):
                (folder / name).write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            errors = validate_submission(record, schema=schema, inventory=inventory, repository_root=root)
            if errors:
                raise ValueError(f"{identity}: {'; '.join(errors)}")
        except Exception:
            shutil.rmtree(folder)
            raise
        known[digest] = identity
        created.append(identity)
        if cell.get("touches_edge"):
            clipped.append(identity)
    return {"created": created, "already_imported": skipped, "blank_cells": len(blank), "clipped": clipped}
