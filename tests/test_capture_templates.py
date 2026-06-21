import json
from pathlib import Path

import fitz


ROOT = Path(__file__).resolve().parents[1]


def load_manifest(name: str):
    path = ROOT / "data" / "templates" / "capture" / name / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_complete_capture_book_covers_tamil_247_once():
    manifest = load_manifest("tamil247-a4-12up")
    targets = [cell["target_id"] for page in manifest["pages"] for cell in page["cells"]]
    assert manifest["target_count"] == 247
    assert manifest["page_count"] == 21
    assert targets == [f"ta247-{index:03d}" for index in range(1, 248)]
    pdf = fitz.open(
        ROOT
        / "data"
        / "templates"
        / "capture"
        / "tamil247-a4-12up"
        / "libi-ta247-capture-book.pdf"
    )
    assert pdf.page_count == 21


def test_capture_rectangles_are_inside_their_cells_and_page():
    manifest = load_manifest("tamil247-a4-12up")
    page_width, page_height = manifest["page_size_mm"]
    for page in manifest["pages"]:
        for cell in page["cells"]:
            cx, cy, cw, ch = cell["cell_rect_mm"]
            dx, dy, dw, dh = cell["drawing_rect_mm"]
            assert 0 <= cx < cx + cw <= page_width
            assert 0 <= cy < cy + ch <= page_height
            assert cx < dx < dx + dw < cx + cw
            assert cy < dy < dy + dh < cy + ch


def test_li_variation_sheet_has_twelve_traceable_candidates():
    manifest = load_manifest("li-variations-a4-12up")
    cells = manifest["pages"][0]["cells"]
    assert len(cells) == 12
    assert {cell["target_id"] for cell in cells} == {"ta247-177"}
    assert len({cell["cell_id"] for cell in cells}) == 12
