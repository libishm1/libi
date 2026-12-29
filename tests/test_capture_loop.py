"""Photo to ranking, on a synthetic sheet, in a throwaway workspace."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")
pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("skimage")

from libi.board import build_board, build_contact_sheet  # noqa: E402
from libi.capture import MARKER_CORES, ink_mask  # noqa: E402
from libi.drafts import import_extraction, iter_submissions  # noqa: E402
from libi.geometry import measure  # noqa: E402
from libi.reviews import append_events, rank  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "templates" / "capture" / "pilot-01"
DRAWN = {0: "circle", 1: "line", 5: "circle"}


def photograph(turns=0, hide_corner=False, seed=1):
    """Fill page 2 of the pilot sheet, then warp, shade and add noise."""
    page = pymupdf.open(PILOT / "libi-pilot-01-capture-book.pdf")[1]
    pixels = page.get_pixmap(matrix=pymupdf.Matrix(720 / 72 * 25.4 / 72, 720 / 72 * 25.4 / 72))
    sheet = np.frombuffer(pixels.samples, np.uint8).reshape(pixels.h, pixels.w, pixels.n)[:, :, :3].copy()
    sheet = cv2.resize(sheet, (2100, 2970))
    cells = json.loads((PILOT / "manifest.json").read_text(encoding="utf-8"))["pages"][1]["cells"]
    for index, shape in DRAWN.items():
        x, y, w, h = (10 * value for value in cells[index]["drawing_rect_mm"])
        centre = (round(x + w / 2), round(y + h / 2))
        if shape == "circle":
            cv2.circle(sheet, centre, 110, (110, 110, 110), 10, cv2.LINE_AA)  # soft pencil
        else:
            cv2.line(sheet, (centre[0] - 130, centre[1]), (centre[0] + 130, centre[1]), (40, 40, 40), 14, cv2.LINE_AA)
    if hide_corner:
        cv2.circle(sheet, (90, 2880), 130, (120, 150, 200), -1)  # a thumb
    sheet = np.rot90(sheet, turns).copy()
    height, width = sheet.shape[:2]
    rng = np.random.default_rng(seed)
    corners = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
    placed = corners + 300 + rng.uniform(-80, 80, (4, 2)).astype(np.float32)
    photo = cv2.warpPerspective(
        sheet, cv2.getPerspectiveTransform(corners, placed), (width + 600, height + 600), borderValue=(80, 70, 60)
    ).astype(float)
    photo = photo * np.linspace(1, 0.65, photo.shape[1])[None, :, None] + rng.normal(0, 5, photo.shape)
    return np.clip(photo, 0, 255).astype(np.uint8)


def extract(tmp_path, photo, *extra):
    source = tmp_path / "photo.jpg"
    cv2.imwrite(str(source), photo)
    out = tmp_path / "extracted"
    run = subprocess.run(
        [sys.executable, str(ROOT / "tools/extract_capture_sheet.py"), str(source), str(PILOT / "manifest.json"), str(out), *extra],
        capture_output=True, text=True, encoding="utf-8",
    )
    return run, out


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace"
    for name in ("schemas", "data/inventory"):
        shutil.copytree(ROOT / name, root / name)
    return root


@pytest.mark.parametrize("turns", [0, 1, 2, 3])
def test_photo_orientation_never_changes_targets(tmp_path, turns):
    run, out = extract(tmp_path, photograph(turns, seed=turns))
    assert run.returncode == 0, run.stderr
    result = json.loads((out / "extraction-manifest.json").read_text(encoding="utf-8"))
    assert result["page_id"] == "LIBI-PILOT-01-P002"  # read from the printed code
    assert result["registration"]["page_id_source"] == "printed_code"
    assert {i for i, cell in enumerate(result["candidates"]) if not cell["blank"]} == set(DRAWN)


def test_three_markers_are_enough(tmp_path):
    run, out = extract(tmp_path, photograph(hide_corner=True))
    assert run.returncode == 0, run.stderr
    result = json.loads((out / "extraction-manifest.json").read_text(encoding="utf-8"))
    assert "bottom_left" not in result["registration"]["markers_found"]
    assert {i for i, cell in enumerate(result["candidates"]) if not cell["blank"]} == set(DRAWN)


def test_wrong_page_id_and_unregistered_photo_are_refused(tmp_path):
    run, _ = extract(tmp_path, photograph(), "--page-id", "LIBI-PILOT-01-P001")
    assert run.returncode != 0 and "does not match" in run.stderr
    run, _ = extract(tmp_path, np.full((1500, 1100, 3), 230, np.uint8))
    assert run.returncode != 0 and "registration failed" in run.stderr


def test_blank_paper_has_no_ink():
    noise = np.random.default_rng(0).normal(215, 6, (460, 540, 3))
    assert not ink_mask(np.clip(noise, 0, 255).astype(np.uint8)).any()


def test_marker_patterns_match_the_generator():
    spec = importlib.util.spec_from_file_location("templates", ROOT / "tools/generate_capture_templates.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["templates"] = module
    spec.loader.exec_module(module)
    printed = {name: tuple(row[1:4] for row in bits[1:4]) for name, bits in module.MARKER_BITS.items()}
    assert printed == MARKER_CORES


def test_geometry_of_known_shapes():
    canvas = np.zeros((512, 512), np.uint8)
    ring, bar, cross = canvas.copy(), canvas.copy(), canvas.copy()
    cv2.circle(ring, (256, 256), 120, 255, 14)
    cv2.line(bar, (100, 256), (400, 256), 255, 14)
    cv2.line(cross, (100, 256), (400, 256), 255, 14)
    cv2.line(cross, (250, 100), (250, 400), 255, 14)
    facts = {name: measure(image)[0] for name, image in (("ring", ring), ("bar", bar), ("cross", cross))}
    keys = ("components", "counters", "endpoints", "junctions")
    assert [facts["ring"][k] for k in keys] == [1, 1, 0, 0]
    assert [facts["bar"][k] for k in keys] == [1, 0, 2, 0]
    assert [facts["cross"][k] for k in keys] == [1, 0, 4, 1]
    assert facts["ring"]["centreline_length"] == pytest.approx(2 * np.pi * 120, rel=0.08)
    assert facts["bar"]["pen_width_median"] == pytest.approx(14, abs=2)


def reading(asset, reader, script, response, number):
    return {
        "schema_version": "1.0",
        "event_id": f"event-{number:04d}",
        "kind": "reading",
        "asset_sha256": asset,
        "reviewer": {"id": reader, "reads_tamil": True, "reads_latin": True},
        "script": script,
        "response": response,
        "created_at": f"2027-01-01T00:00:{number:02d}+00:00",
    }


def test_drafts_reviews_and_ranking(tmp_path, workspace):
    _, out = extract(tmp_path, photograph(2))
    first = import_extraction(out, root=workspace, creator="Libish", session="S 01")
    assert len(first["created"]) == 3 and first["blank_cells"] == 9
    again = import_extraction(out, root=workspace, creator="Libish", session="S 01")
    assert again["created"] == [] and len(again["already_imported"]) == 3

    folder, record = next(iter_submissions(workspace))
    asset = record["asset"]["sha256"]
    page = build_board(root=workspace)
    data = json.loads(re.search(r'id="board">(.*?)</script>', page, re.S).group(1))
    assert len(data["items"]) == 3 and "ta247-" not in page
    assert record["target_id"] in build_contact_sheet(root=workspace)

    events = [
        reading(asset, "A", "tamil", record["target_tamil"], 1),
        reading(asset, "A", "tamil", "wrong later", 2),  # second look: not a cold read
        reading(asset, "B", "tamil", "", 3),
        reading(asset, "A", "latin", record["target_latin"].upper(), 4),
        reading(asset, "B", "latin", record["target_latin"], 5),
        reading(asset, "libish", "tamil", record["target_tamil"], 6),  # the creator knows the answer
    ]
    assert append_events(events, root=workspace) == {"added": 6, "already_logged": 0}
    assert append_events(events, root=workspace) == {"added": 0, "already_logged": 6}
    with pytest.raises(ValueError, match="different content"):
        append_events([{**events[0], "response": "x"}], root=workspace)

    row = next(r for r in rank(root=workspace, min_readers=2)["glyphs"] if r["submission_id"] == record["submission_id"])
    assert (row["tamil"]["correct"], row["tamil"]["readers"]) == (1, 2)
    assert (row["latin"]["correct"], row["latin"]["readers"]) == (2, 2)
    assert row["rankable"] and row["pareto"]
    assert not any(r["rankable"] for r in rank(root=workspace)["glyphs"])


def test_changed_crop_is_refused(tmp_path, workspace):
    _, out = extract(tmp_path, photograph())
    mask = next(out.glob("*c01__mask.png"))
    mask.write_bytes(mask.read_bytes() + b"x")
    with pytest.raises(ValueError, match="changed after extraction"):
        import_extraction(out, root=workspace, creator="Libish", session="s1")
