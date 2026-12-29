"""Capture-sheet registration and ink extraction.

Registration uses the four printed corner markers. Their inner 3x3 patterns
stay distinct under rotation, so they fix page position and orientation.
Three visible markers are enough.
"""

from __future__ import annotations

from itertools import combinations

import cv2
import numpy as np

# Inner 3x3 of each 7x7 printed marker; 1 is black. Keep in step with
# MARKER_BITS in tools/generate_capture_templates.py (tested).
MARKER_CORES = {
    "top_left": ("000", "010", "000"),
    "top_right": ("010", "000", "010"),
    "bottom_left": ("000", "011", "000"),
    "bottom_right": ("010", "011", "000"),
}

# Relative darkness below which a mark is treated as paper texture.
MIN_CONTRAST = 0.10
# Largest accepted misfit at any marker corner.
MAX_RESIDUAL_MM = 1.0
# Less ink than this in total is dust, not a drawing.
MIN_INK_MM2 = 1.5


class RegistrationError(RuntimeError):
    """The sheet could not be located well enough to trust the target IDs."""


def _marker_templates() -> dict[str, np.ndarray]:
    result = {}
    for name, core in MARKER_CORES.items():
        grid = np.ones((7, 7), np.float32)
        grid[2:5, 2:5] = [[int(bit) for bit in row] for row in core]
        result[name] = grid
    return result


def _order_clockwise(points: np.ndarray) -> np.ndarray:
    points = points.reshape(4, 2).astype(np.float32)
    centre = points.mean(axis=0)
    angles = np.arctan2(points[:, 1] - centre[1], points[:, 0] - centre[0])
    return points[np.argsort(angles)]


def find_markers(gray: np.ndarray) -> dict[str, tuple[float, np.ndarray]]:
    """Return the best ``name -> (error, corners)`` match for each marker."""
    templates = _marker_templates()
    long_side = max(gray.shape)
    found: dict[str, tuple[float, np.ndarray]] = {}
    for divisor in (25, 60):
        block = max(31, (long_side // divisor) | 1)
        dark = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, block, 12
        )
        contours, _ = cv2.findContours(dark, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            area = cv2.contourArea(contour)
            if not (long_side * 0.008) ** 2 < area < (long_side * 0.06) ** 2:
                continue
            quad = cv2.approxPolyDP(contour, 0.06 * cv2.arcLength(contour, True), True)
            if len(quad) != 4 or not cv2.isContourConvex(quad):
                continue
            corners = _order_clockwise(quad)
            sides = np.linalg.norm(corners - np.roll(corners, -1, axis=0), axis=1)
            if sides.min() < 0.6 * sides.max():
                continue
            square = np.float32([[0, 0], [70, 0], [70, 70], [0, 70]])
            patch = cv2.warpPerspective(gray, cv2.getPerspectiveTransform(corners, square), (70, 70))
            cells = patch.reshape(7, 10, 7, 10)[:, 3:7, :, 3:7].mean(axis=(1, 3))
            low, high = float(cells.min()), float(cells.max())
            if high - low < 40:
                continue
            blackness = 1.0 - (cells - low) / (high - low)
            for name, template in templates.items():
                error = min(
                    float(np.abs(blackness - np.rot90(template, turn))[1:6, 1:6].mean())
                    for turn in range(4)
                )
                if error < 0.16 and error < found.get(name, (1.0,))[0]:
                    found[name] = (error, corners)
    return found


def _fit(found: dict, names: tuple[str, ...], rects_mm: dict, scale: float) -> tuple[np.ndarray, float]:
    """Fit image-to-page from every corner of the named markers. Error is in mm."""

    def rect_corners(name: str) -> np.ndarray:
        x, y, w, h = rects_mm[name]
        return np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]) * scale

    image_centres = np.float32([found[name][1].mean(axis=0) for name in names])
    page_centres = np.float32([rect_corners(name).mean(axis=0) for name in names])
    if len(names) == 4:
        rough = cv2.getPerspectiveTransform(page_centres, image_centres)
    else:
        rough = np.vstack([cv2.getAffineTransform(page_centres, image_centres), [0, 0, 1]])
    if np.linalg.det(rough[:2, :2]) <= 0:
        raise RegistrationError("corner markers are mirrored or misidentified")

    source, target = [], []
    for name in names:
        page, corners = rect_corners(name), found[name][1]
        guess = cv2.perspectiveTransform(page[None], rough.astype(np.float64))[0]
        # The rough centre can be off under perspective; compare shapes, not places.
        guess = guess - guess.mean(axis=0) + corners.mean(axis=0)
        order = np.linalg.norm(guess[:, None] - corners[None], axis=2).argmin(axis=1)
        if len(set(order.tolist())) != 4:
            raise RegistrationError(f"could not resolve the corners of marker {name}")
        source.append(corners[order])
        target.append(page)
    source_points, target_points = np.concatenate(source), np.concatenate(target)
    homography, _ = cv2.findHomography(source_points, target_points, 0)
    if homography is None:
        raise RegistrationError("corner markers do not define a page")
    projected = cv2.perspectiveTransform(source_points[None], homography)[0]
    return homography, float(np.linalg.norm(projected - target_points, axis=1).max() / scale)


def register_by_markers(
    image: np.ndarray, marker_rects_mm: dict[str, list[float]], pixels_per_mm: float
) -> tuple[np.ndarray, dict]:
    """Return an image-to-page homography and its quality report."""
    found = find_markers(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    if len(found) < 3:
        raise RegistrationError(
            f"found {len(found)} of 4 corner markers ({', '.join(sorted(found)) or 'none'}). "
            "Retake with the whole page in frame, sharp, and without fingers on the corners."
        )
    # Use all markers if they agree. Otherwise one is a lookalike: drop it.
    problem = "corner markers disagree"
    for size in range(len(found), 2, -1):
        fits = []
        for names in combinations(sorted(found), size):
            try:
                homography, residual = _fit(found, names, marker_rects_mm, pixels_per_mm)
            except RegistrationError as error:
                problem = str(error)
                continue
            if residual <= MAX_RESIDUAL_MM:
                fits.append((residual, names, homography))
            else:
                problem = f"marker fit is off by {residual:.1f} mm"
        if fits:
            residual, names, homography = min(fits, key=lambda fit: fit[0])
            return homography, {
                "method": "markers",
                "markers_found": list(names),
                "max_residual_mm": round(residual, 3),
            }
    raise RegistrationError(f"{problem}. Flatten the page and retake.")


def ink_mask(crop: np.ndarray, pixels_per_mm: float = 10.0) -> np.ndarray:
    """Binary ink mask. Contrast is absolute, so blank paper gives an empty mask."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    gray = cv2.GaussianBlur(gray, (0, 0), max(0.6, 0.12 * pixels_per_mm)).astype(np.float32)
    # Closing removes strokes up to 7 mm wide and leaves paper plus lighting.
    size = max(3, round(7 * pixels_per_mm) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    paper = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel, borderType=cv2.BORDER_REPLICATE)
    paper = cv2.GaussianBlur(paper, (0, 0), 2 * pixels_per_mm)
    contrast = np.clip(1.0 - gray / np.maximum(paper, 1.0), 0, 1)
    median = float(np.median(contrast))
    spread = 1.4826 * float(np.median(np.abs(contrast - median)))
    floor = max(MIN_CONTRAST, median + 6 * spread)
    if float(contrast.max()) <= floor:
        return np.zeros(gray.shape, np.uint8)
    otsu, _ = cv2.threshold(
        np.uint8(np.round(contrast * 255)), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    mask = np.uint8(contrast >= max(floor, 0.72 * otsu / 255)) * 255
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    # A pulli drawn with a fine pen is about 0.5 mm2; keep it, drop specks.
    minimum = 0.2 * pixels_per_mm**2
    keep = np.array([False] + [stats[i, cv2.CC_STAT_AREA] >= minimum for i in range(1, count)])
    return np.uint8(keep[labels]) * 255


def describe_ink(mask: np.ndarray, pixels_per_mm: float) -> dict:
    area_mm2 = np.count_nonzero(mask) / pixels_per_mm**2
    border = np.concatenate([mask[:2].ravel(), mask[-2:].ravel(), mask[:, :2].ravel(), mask[:, -2:].ravel()])
    return {
        "ink_area_mm2": round(float(area_mm2), 2),
        "blank": bool(area_mm2 < MIN_INK_MM2),
        "touches_edge": bool(border.any()),
    }


def read_page_code(rectified: np.ndarray) -> str | None:
    """Read the page-ID QR code printed on newer sheets, if there is one."""
    top = rectified[: round(rectified.shape[0] * 0.08), rectified.shape[1] // 2 :]
    detector = cv2.QRCodeDetector()
    for scale in (1, 2, 3):
        view = cv2.resize(top, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        try:
            text, _, _ = detector.detectAndDecode(view)
        except cv2.error:
            continue
        if text:
            return text
    return None
