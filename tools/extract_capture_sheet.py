"""Rectify and split a photographed Libi capture sheet into traceable glyph assets."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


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
    width_mm: float,
    height_mm: float,
    pixels_per_mm: float,
    already_rectified: bool,
) -> np.ndarray:
    target_width = round(width_mm * pixels_per_mm)
    target_height = round(height_mm * pixels_per_mm)
    if already_rectified:
        return cv2.resize(image, (target_width, target_height), interpolation=cv2.INTER_AREA)
    source = find_page_quad(image)
    destination = np.array(
        [
            [0, 0],
            [target_width - 1, 0],
            [target_width - 1, target_height - 1],
            [0, target_height - 1],
        ],
        dtype=np.float32,
    )
    transform = cv2.getPerspectiveTransform(source, destination)
    return cv2.warpPerspective(
        image,
        transform,
        (target_width, target_height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )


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


def ink_mask(crop: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    background = cv2.GaussianBlur(gray, (0, 0), sigmaX=max(8, min(gray.shape) / 18))
    darkness = cv2.subtract(background, gray)
    darkness = cv2.normalize(darkness, None, 0, 255, cv2.NORM_MINMAX)
    otsu, _ = cv2.threshold(darkness, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    threshold = max(7, int(otsu * 0.72))
    mask = np.where(darkness >= threshold, 255, 0).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    cleaned = np.zeros_like(mask)
    minimum_area = max(10, round(mask.size * 0.00008))
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] >= minimum_area:
            cleaned[labels == label] = 255
    return cleaned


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
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    page = select_page(manifest, args.page_id)
    image = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if image is None:
        raise SystemExit(f"could not read image: {args.image}")
    page_width, page_height = page["page_size_mm"]
    rectified = rectify_page(
        image,
        width_mm=page_width,
        height_mm=page_height,
        pixels_per_mm=args.pixels_per_mm,
        already_rectified=args.already_rectified,
    )
    rectified = rotate_page(rectified, args.rotate)
    expected_size = (round(page_width * args.pixels_per_mm), round(page_height * args.pixels_per_mm))
    if (rectified.shape[1], rectified.shape[0]) != expected_size:
        rectified = cv2.resize(rectified, expected_size, interpolation=cv2.INTER_AREA)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rectified_path = args.output_dir / f'{page["page_id"].lower()}__rectified.png'
    cv2.imwrite(str(rectified_path), rectified)
    outputs = []
    for cell in page["cells"]:
        crop = crop_mm(rectified, cell["drawing_rect_mm"], args.pixels_per_mm)
        mask = ink_mask(crop)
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
            }
        )
    extraction = {
        "schema_version": "1.0",
        "source_image": str(args.image),
        "source_sha256": sha256(args.image),
        "template_manifest": str(args.manifest),
        "page_id": page["page_id"],
        "pixels_per_mm": args.pixels_per_mm,
        "rotation": args.rotate,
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
                "output_dir": str(args.output_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
