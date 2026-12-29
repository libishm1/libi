"""Rectify and split a photographed Libi capture sheet into traceable glyph assets."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from libi.capture import (  # noqa: E402
    RegistrationError,
    describe_ink,
    ink_mask,
    read_page_code,
    register_by_markers,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def order_quad(points: np.ndarray) -> np.ndarray:
    points = points.reshape(4, 2).astype(np.float32)
    result = np.zeros((4, 2), dtype=np.float32)
    sums = points.sum(axis=1)
    diffs = np.diff(points, axis=1).ravel()
    result[0] = points[np.argmin(sums)]  # top-left
    result[2] = points[np.argmax(sums)]  # bottom-right
    result[1] = points[np.argmin(diffs)]  # top-right
    result[3] = points[np.argmax(diffs)]  # bottom-left
    return result


def find_page_quad(image: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    scale = min(1.0, 1800.0 / max(height, width))
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 35, 130)
    edges = cv2.morphologyEx(
        edges, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    )
    minimum_area = small.shape[0] * small.shape[1] * 0.18
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        if cv2.contourArea(contour) < minimum_area:
            break
        perimeter = cv2.arcLength(contour, True)
        approximation = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
        if len(approximation) == 4 and cv2.isContourConvex(approximation):
            return order_quad(approximation / scale)
    raise RuntimeError(
        "Could not find the paper boundary. Retake with the complete page visible "
        "against a contrasting background, or pass --already-rectified."
    )


def rectify_page(
    image: np.ndarray,
    *,
    page: dict,
    pixels_per_mm: float,
    already_rectified: bool,
    page_edge_fallback: bool = False,
) -> tuple[np.ndarray, dict]:
    width_mm, height_mm = page["page_size_mm"]
    size = (round(width_mm * pixels_per_mm), round(height_mm * pixels_per_mm))
    try:
        transform, report = register_by_markers(image, page["marker_rects_mm"], pixels_per_mm)
    except RegistrationError as error:
        if already_rectified:
            resized = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
            return resized, {"method": "already_rectified", "orientation_verified": False}
        if not page_edge_fallback:
            raise
        print(f"warning: {error} Using the paper edge; check orientation by eye.", file=sys.stderr)
        width, height = size
        destination = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
        transform = cv2.getPerspectiveTransform(find_page_quad(image), destination)
        report = {"method": "page_edge", "orientation_verified": False}
    else:
        report["orientation_verified"] = True
    rectified = cv2.warpPerspective(
        image,
        transform,
        size,
        flags=cv2.INTER_AREA if max(image.shape) > max(size) else cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )
    return rectified, report


def rotate_page(image: np.ndarray, degrees: int) -> np.ndarray:
    if degrees == 0:
        return image
    rotations = {
        90: cv2.ROTATE_90_CLOCKWISE,
        180: cv2.ROTATE_180,
        270: cv2.ROTATE_90_COUNTERCLOCKWISE,
    }
    return cv2.rotate(image, rotations[degrees])


def crop_mm(image: np.ndarray, rect: list[float], pixels_per_mm: float, inset_mm=0.8) -> np.ndarray:
    x, y, width, height = rect
    x += inset_mm
    y += inset_mm
    width -= 2 * inset_mm
    height -= 2 * inset_mm
    x0, y0 = round(x * pixels_per_mm), round(y * pixels_per_mm)
    x1, y1 = round((x + width) * pixels_per_mm), round((y + height) * pixels_per_mm)
    return image[max(0, y0) : y1, max(0, x0) : x1].copy()


def fit_square(image: np.ndarray, size: int, *, binary: bool = False) -> np.ndarray:
    height, width = image.shape[:2]
    scale = min((size * 0.88) / max(width, 1), (size * 0.88) / max(height, 1))
    resized = cv2.resize(
        image,
        (max(1, round(width * scale)), max(1, round(height * scale))),
        interpolation=cv2.INTER_NEAREST if binary else cv2.INTER_AREA,
    )
    if image.ndim == 2:
        canvas = np.zeros((size, size), dtype=np.uint8) if binary else np.full((size, size), 255, np.uint8)
    else:
        canvas = np.full((size, size, image.shape[2]), 255, np.uint8)
    y = (size - resized.shape[0]) // 2
    x = (size - resized.shape[1]) // 2
    canvas[y : y + resized.shape[0], x : x + resized.shape[1]] = resized
    return canvas


def select_page(manifest: dict, page_id: str | None) -> dict:
    pages = manifest["pages"]
    if page_id is None:
        if len(pages) != 1:
            raise RuntimeError("--page-id is required for a multi-page template manifest")
        return pages[0]
    for page in pages:
        if page["page_id"].lower() == page_id.lower():
            return page
    raise RuntimeError(f"page ID {page_id!r} is not present in the manifest")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--page-id")
    parser.add_argument("--pixels-per-mm", type=float, default=10.0)
    parser.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0)
    parser.add_argument("--already-rectified", action="store_true")
    parser.add_argument(
        "--page-edge-fallback",
        action="store_true",
        help="If the corner markers are unreadable, use the paper edge (orientation unverified)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    image = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if image is None:
        raise SystemExit(f"could not read image: {args.image}")
    # Marker positions are shared by every page of a template.
    try:
        rectified, registration = rectify_page(
            image,
            page=manifest["pages"][0],
            pixels_per_mm=args.pixels_per_mm,
            already_rectified=args.already_rectified,
            page_edge_fallback=args.page_edge_fallback,
        )
    except RuntimeError as error:
        raise SystemExit(f"registration failed: {error}") from error
    if registration["orientation_verified"]:
        if args.rotate:
            print("note: --rotate ignored; the corner markers fixed the orientation", file=sys.stderr)
        rotation = 0
    else:
        rotation = args.rotate
        rectified = rotate_page(rectified, rotation)

    printed_id = read_page_code(rectified)
    if printed_id and args.page_id and printed_id.lower() != args.page_id.lower():
        raise SystemExit(f"--page-id {args.page_id} does not match the printed code {printed_id}")
    try:
        page = select_page(manifest, printed_id or args.page_id)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
    registration["page_id_source"] = "printed_code" if printed_id else "argument_or_single_page"
    expected_size = tuple(round(v * args.pixels_per_mm) for v in page["page_size_mm"])
    if (rectified.shape[1], rectified.shape[0]) != expected_size:
        rectified = cv2.resize(rectified, expected_size, interpolation=cv2.INTER_AREA)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rectified_path = args.output_dir / f'{page["page_id"].lower()}__rectified.png'
    cv2.imwrite(str(rectified_path), rectified)
    outputs = []
    for cell in page["cells"]:
        crop = crop_mm(rectified, cell["drawing_rect_mm"], args.pixels_per_mm)
        mask = ink_mask(crop, args.pixels_per_mm)
        raw_square = fit_square(crop, 512)
        mask_square = fit_square(mask, 512, binary=True)
        stem = f'{cell["target_id"]}__{page["page_id"].lower()}__{cell["cell_id"].rsplit("-", 1)[-1].lower()}'
        raw_path = args.output_dir / f"{stem}__raw.png"
        mask_path = args.output_dir / f"{stem}__mask.png"
        cv2.imwrite(str(raw_path), raw_square)
        cv2.imwrite(str(mask_path), mask_square)
        outputs.append(
            {
                "cell_id": cell["cell_id"],
                "target_id": cell["target_id"],
                "target_tamil": cell["target_tamil"],
                "target_latin": cell["target_latin"],
                "drawing_rect_mm": cell["drawing_rect_mm"],
                "raw_asset": {"path": raw_path.name, "sha256": sha256(raw_path)},
                "mask_asset": {"path": mask_path.name, "sha256": sha256(mask_path)},
                "ink_fraction": round(float(np.count_nonzero(mask_square)) / mask_square.size, 6),
                **describe_ink(mask, args.pixels_per_mm),
            }
        )
    extraction = {
        "schema_version": "1.0",
        "source_image": str(args.image),
        "source_sha256": sha256(args.image),
        "template_manifest": str(args.manifest),
        "page_id": page["page_id"],
        "pixels_per_mm": args.pixels_per_mm,
        "rotation": rotation,
        "registration": registration,
        "rectified_page": {"path": rectified_path.name, "sha256": sha256(rectified_path)},
        "candidates": outputs,
    }
    (args.output_dir / "extraction-manifest.json").write_text(
        json.dumps(extraction, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "page_id": page["page_id"],
                "candidates": len(outputs),
                "drawn": sum(not item["blank"] for item in outputs),
                "clipped_cells": [
                    item["cell_id"] for item in outputs if item["touches_edge"] and not item["blank"]
                ],
                "registration": registration,
                "output_dir": str(args.output_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
