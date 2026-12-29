"""Generate printable A4 glyph-capture sheets and extraction manifests.

Default output is the complete Tamil-247 inventory in 12 large cells per page.
The SVG and PDF use the same millimetre geometry recorded in manifest.json.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import fitz
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
A4_W_MM = 210.0
A4_H_MM = 297.0
MM_TO_PT = 72.0 / 25.4

MARKER_RECTS = {
    "top_left": [5.0, 5.0, 8.0, 8.0],
    "top_right": [197.0, 5.0, 8.0, 8.0],
    "bottom_left": [5.0, 284.0, 8.0, 8.0],
    "bottom_right": [197.0, 284.0, 8.0, 8.0],
}

# 5x5 orientation patterns. A black outer border is added separately.
MARKER_BITS = {
    "top_left": ("11111", "10001", "10101", "10001", "11111"),
    "top_right": ("11111", "10101", "10001", "10101", "11111"),
    "bottom_left": ("11111", "10001", "10111", "10001", "11111"),
    "bottom_right": ("11111", "10101", "10111", "10001", "11111"),
}


# Page-ID QR code. It sits between the title and the top-right marker.
CODE_RECT = [177.0, 4.0, 14.0, 14.0]


def code_modules(page_id: str) -> np.ndarray:
    """Return the QR module matrix; True is black."""
    image = cv2.QRCodeEncoder.create().encode(page_id)
    dark = image < 128
    rows, columns = np.flatnonzero(dark.any(axis=1)), np.flatnonzero(dark.any(axis=0))
    dark = dark[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    # The top-left finder pattern is seven modules wide.
    module = int(np.argmin(dark[0])) // 7
    return dark[module // 2 :: module, module // 2 :: module]


def code_rects(page_id: str) -> list[list[float]]:
    modules = code_modules(page_id)
    x, y, size, _ = CODE_RECT
    step = size / len(modules)
    return [
        [x + column * step, y + row * step, step, step]
        for row, column in zip(*np.nonzero(modules))
    ]


@dataclass(frozen=True)
class Target:
    target_id: str
    tamil: str
    latin: str
    category: str


def load_targets(path: Path) -> list[Target]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [
            Target(
                target_id=row["target_id"],
                tamil=row["tamil"],
                latin=row["ascii_strict"],
                category=row["category"],
            )
            for row in csv.DictReader(handle)
        ]


def batches(items: list[Target], size: int) -> Iterable[list[Target]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def cell_geometry(index: int) -> dict:
    grid_x, grid_y = 12.0, 31.0
    grid_w, grid_h = 186.0, 249.0
    columns, rows = 3, 4
    column = index % columns
    row = index // columns
    width = grid_w / columns
    height = grid_h / rows
    x = grid_x + column * width
    y = grid_y + row * height
    label_h = 10.0
    drawing = [x + 4.0, y + label_h + 3.0, width - 8.0, height - label_h - 7.0]
    return {
        "row": row + 1,
        "column": column + 1,
        "cell_rect_mm": [x, y, width, height],
        "label_rect_mm": [x, y, width, label_h],
        "drawing_rect_mm": drawing,
    }


def page_record(page_number: int, targets: list[Target], basename: str) -> dict:
    page_id = f"{basename.upper()}-P{page_number:03d}"
    cells = []
    for index, target in enumerate(targets):
        cells.append(
            {
                "cell_id": f"{page_id}-C{index + 1:02d}",
                "target_id": target.target_id,
                "target_tamil": target.tamil,
                "target_latin": target.latin,
                "category": target.category,
                **cell_geometry(index),
            }
        )
    return {
        "page_id": page_id,
        "page_number": page_number,
        "page_size_mm": [A4_W_MM, A4_H_MM],
        "marker_rects_mm": MARKER_RECTS,
        "cells": cells,
    }


def svg_marker(name: str) -> str:
    x, y, w, h = MARKER_RECTS[name]
    module = w / 7.0
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#000"/>']
    bits = MARKER_BITS[name]
    for row, line in enumerate(bits):
        for column, bit in enumerate(line):
            if bit == "0":
                parts.append(
                    f'<rect x="{x + (column + 1) * module:.3f}" '
                    f'y="{y + (row + 1) * module:.3f}" width="{module:.3f}" '
                    f'height="{module:.3f}" fill="#fff"/>'
                )
    return "".join(parts)


def render_svg(page: dict) -> str:
    body = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{A4_W_MM}mm" '
        f'height="{A4_H_MM}mm" viewBox="0 0 {A4_W_MM} {A4_H_MM}">',
        '<rect width="210" height="297" fill="#fff"/>',
        '<style>text{font-family:"Nirmala UI","Noto Sans Tamil","Arial Unicode MS",sans-serif}'
        '.meta{font-size:3px;fill:#333}.id{font-size:2.5px;font-weight:700;fill:#222}'
        '.ta{font-size:5.5px;font-weight:600;fill:#111}.latin{font-size:3.2px;fill:#222}'
        '.hint{font-size:2.3px;fill:#777}.line{stroke:#777;stroke-width:.25}'
        '.cell{fill:none;stroke:#777;stroke-width:.28}.draw{fill:none;stroke:#d5d5d5;stroke-width:.2}'
        '</style>',
    ]
    body.extend(svg_marker(name) for name in MARKER_RECTS)
    path = "".join(f"M{x:.3f} {y:.3f}h{w:.3f}v{h:.3f}h-{w:.3f}z" for x, y, w, h in code_rects(page["page_id"]))
    body.append(f'<path d="{path}" fill="#000"/>')
    body.extend(
        [
            '<text x="105" y="10" text-anchor="middle" font-size="5" font-weight="700">LIBI GLYPH CAPTURE</text>',
            f'<text x="105" y="15" text-anchor="middle" class="id">{html.escape(page["page_id"])}</text>',
            '<text x="15" y="22" class="meta">Artist:</text><line x1="29" y1="22.5" x2="82" y2="22.5" class="line"/>',
            '<text x="91" y="22" class="meta">Date:</text><line x1="102" y1="22.5" x2="135" y2="22.5" class="line"/>',
            '<text x="143" y="22" class="meta">Session:</text><line x1="160" y1="22.5" x2="195" y2="22.5" class="line"/>',
            '<text x="105" y="27" text-anchor="middle" class="hint">Draw only inside pale boxes · keep marks away from edges · photograph the complete page</text>',
        ]
    )
    for cell in page["cells"]:
        x, y, w, h = cell["cell_rect_mm"]
        dx, dy, dw, dh = cell["drawing_rect_mm"]
        body.extend(
            [
                f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" class="cell"/>',
                f'<rect x="{dx:.3f}" y="{dy:.3f}" width="{dw:.3f}" height="{dh:.3f}" rx="1" class="draw"/>',
                f'<text x="{x + 2:.3f}" y="{y + 4:.3f}" class="id">{html.escape(cell["target_id"])}</text>',
                f'<text x="{x + w / 2:.3f}" y="{y + 7.2:.3f}" text-anchor="middle" class="ta">{html.escape(cell["target_tamil"])}</text>',
                f'<text x="{x + w - 2:.3f}" y="{y + 4:.3f}" text-anchor="end" class="latin">{html.escape(cell["target_latin"])}</text>',
                f'<text x="{x + 2:.3f}" y="{y + h - 2:.3f}" class="hint">{html.escape(cell["cell_id"].rsplit("-", 1)[-1])}</text>',
            ]
        )
    body.append("</svg>")
    return "\n".join(body) + "\n"


def mm_rect(values: list[float]) -> fitz.Rect:
    x, y, w, h = values
    return fitz.Rect(x * MM_TO_PT, y * MM_TO_PT, (x + w) * MM_TO_PT, (y + h) * MM_TO_PT)


def draw_pdf_marker(page: fitz.Page, name: str) -> None:
    x, y, w, h = MARKER_RECTS[name]
    page.draw_rect(mm_rect([x, y, w, h]), color=(0, 0, 0), fill=(0, 0, 0))
    module = w / 7.0
    for row, line in enumerate(MARKER_BITS[name]):
        for column, bit in enumerate(line):
            if bit == "0":
                page.draw_rect(
                    mm_rect([x + (column + 1) * module, y + (row + 1) * module, module, module]),
                    color=(1, 1, 1),
                    fill=(1, 1, 1),
                )


def add_pdf_text(page: fitz.Page, rect_mm: list[float], markup: str, css: str) -> None:
    page.insert_htmlbox(mm_rect(rect_mm), markup, css=css, scale_low=0.5)


def render_pdf(pages: list[dict], destination: Path) -> None:
    document = fitz.open()
    page_rect = fitz.Rect(0, 0, A4_W_MM * MM_TO_PT, A4_H_MM * MM_TO_PT)
    css = "* { font-family: sans-serif; } body { margin: 0; }"
    for record in pages:
        page = document.new_page(width=page_rect.width, height=page_rect.height)
        for name in MARKER_RECTS:
            draw_pdf_marker(page, name)
        code = page.new_shape()
        for rect in code_rects(record["page_id"]):
            code.draw_rect(mm_rect(rect))
        code.finish(color=None, fill=(0, 0, 0), width=0)
        code.commit()
        add_pdf_text(
            page,
            [35, 6, 140, 12],
            f'<div style="text-align:center;font-size:14pt;font-weight:bold">LIBI GLYPH CAPTURE</div>'
            f'<div style="text-align:center;font-size:8pt;font-weight:bold">{html.escape(record["page_id"])}</div>',
            css,
        )
        page.insert_text((15 * MM_TO_PT, 22 * MM_TO_PT), "Artist: __________________________", fontsize=8)
        page.insert_text((91 * MM_TO_PT, 22 * MM_TO_PT), "Date: ______________", fontsize=8)
        page.insert_text((143 * MM_TO_PT, 22 * MM_TO_PT), "Session: ______________", fontsize=8)
        page.insert_text(
            (44 * MM_TO_PT, 27 * MM_TO_PT),
            "Draw only inside pale boxes - keep marks away from edges - photograph the complete page",
            fontsize=6.5,
            color=(0.45, 0.45, 0.45),
        )
        for cell in record["cells"]:
            page.draw_rect(mm_rect(cell["cell_rect_mm"]), color=(0.45, 0.45, 0.45), width=0.6)
            page.draw_rect(mm_rect(cell["drawing_rect_mm"]), color=(0.82, 0.82, 0.82), width=0.45)
            x, y, w, h = cell["cell_rect_mm"]
            page.insert_text((x * MM_TO_PT + 5, (y + 4) * MM_TO_PT), cell["target_id"], fontsize=6.5)
            page.insert_textbox(
                mm_rect([x + w - 22, y + 1, 20, 6]),
                cell["target_latin"],
                fontsize=8,
                align=fitz.TEXT_ALIGN_RIGHT,
            )
            add_pdf_text(
                page,
                [x + 18, y + 1, w - 36, 8],
                f'<div style="text-align:center;font-size:16pt;font-weight:bold">{html.escape(cell["target_tamil"])}</div>',
                css,
            )
            page.insert_text(
                ((x + 2) * MM_TO_PT, (y + h - 2) * MM_TO_PT),
                cell["cell_id"].rsplit("-", 1)[-1],
                fontsize=5.5,
                color=(0.45, 0.45, 0.45),
            )
    document.set_metadata(
        {
            "title": "Libi Tamil-247 Glyph Capture Templates",
            "author": "Libi Bisyllabary Lab",
            "subject": "Machine-extractable HILT glyph drawing sheets",
        }
    )
    document.save(destination, garbage=4, deflate=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--inventory",
        type=Path,
        default=ROOT / "data" / "inventory" / "tamil_247.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "data" / "templates" / "capture" / "tamil247-a4-12up",
    )
    parser.add_argument("--basename", default="libi-ta247")
    parser.add_argument("--targets", nargs="*", help="Optional target IDs in the desired order")
    parser.add_argument("--copies", type=int, default=1, help="Repeat each selected target")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.copies < 1:
        raise SystemExit("--copies must be at least 1")
    all_targets = load_targets(args.inventory)
    by_id = {target.target_id: target for target in all_targets}
    if args.targets:
        unknown = [target_id for target_id in args.targets if target_id not in by_id]
        if unknown:
            raise SystemExit(f"unknown target IDs: {', '.join(unknown)}")
        selected = [by_id[target_id] for target_id in args.targets]
    else:
        selected = all_targets
    selected = [target for target in selected for _ in range(args.copies)]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    pages = [
        page_record(page_number, page_targets, args.basename)
        for page_number, page_targets in enumerate(batches(selected, 12), start=1)
    ]
    svg_dir = args.output_dir / "pages-svg"
    svg_dir.mkdir(parents=True, exist_ok=True)
    for page in pages:
        (svg_dir / f'{page["page_id"].lower()}.svg').write_text(
            render_svg(page), encoding="utf-8"
        )
    render_pdf(pages, args.output_dir / f"{args.basename}-capture-book.pdf")
    manifest = {
        "schema_version": "1.0",
        "template_id": args.basename,
        "description": "A4 3x4 Libi glyph capture template with deterministic crop rectangles.",
        "page_size_mm": [A4_W_MM, A4_H_MM],
        "cells_per_page": 12,
        "target_count": len(selected),
        "page_count": len(pages),
        "pages": pages,
    }
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output_dir": str(args.output_dir),
                "targets": len(selected),
                "pages": len(pages),
                "pdf": str(args.output_dir / f"{args.basename}-capture-book.pdf"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
