"""Self-contained HTML pages: a blind reading test, a rating board, a contact sheet."""

from __future__ import annotations

import base64
import hashlib
import html
import json
from pathlib import Path

from .drafts import iter_submissions


def _picture(mask_path: Path) -> str:
    import cv2

    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    data = cv2.imencode(".png", 255 - mask)[1].tobytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def _select(root: Path, targets: list[str] | None):
    chosen = [
        (folder, record)
        for folder, record in iter_submissions(root)
        if folder.parent.name != "rejected"
        and (folder / "mask.png").is_file()
        and (not targets or record["target_id"] in targets)
    ]
    if not chosen:
        raise ValueError("no matching glyphs; run import-extraction first")
    return chosen


def build_board(*, root: Path, targets: list[str] | None = None, rate: bool = False) -> str:
    """Build the test page. It carries asset hashes only, never the intended reading."""
    items = []
    for folder, record in _select(root, targets):
        item = {"a": record["asset"]["sha256"], "img": _picture(folder / "mask.png")}
        if record.get("reading_mode") == "transformed_latin":
            item["latin_view"] = record.get("transform", "identity")
        items.append(item)
    items.sort(key=lambda item: item["a"])
    identity = ("rate" if rate else "read") + "".join(item["a"] for item in items)
    board = {"board_id": hashlib.sha256(identity.encode()).hexdigest()[:12], "rate": rate, "items": items}
    template = Path(__file__).with_name("board.html").read_text(encoding="utf-8")
    return template.replace("__BOARD__", json.dumps(board).replace("</", "<\\/"))


def build_contact_sheet(*, root: Path, targets: list[str] | None = None) -> str:
    """Build a printable overview for the design team. This one shows the targets."""
    cards = "".join(
        f'<figure><img src="{_picture(folder / "mask.png")}" alt=""><figcaption>'
        f"<b>{html.escape(record['target_tamil'])} {html.escape(record['target_latin'])}</b>"
        f"<small>{html.escape(record['submission_id'])}</small></figcaption></figure>"
        for folder, record in _select(root, targets)
    )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Libi contact sheet</title><style>'
        'body{font:14px "Noto Sans Tamil","Nirmala UI",system-ui,sans-serif;margin:16px;background:#fff;color:#111}'
        "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}"
        "figure{margin:0;border:1px solid #bbb;padding:8px;break-inside:avoid}img{width:100%;display:block}"
        "b{font-size:18px;display:block}small{overflow-wrap:anywhere;color:#555}"
        f"</style><main>{cards}</main></html>\n"
    )
