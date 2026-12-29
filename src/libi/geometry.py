"""Measured stroke geometry: skeleton graph, centreline paths and topology.

These are measurements of the drawing. They are not readability scores.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from skimage.morphology import skeletonize

_AROUND = [(-1, 0), (0, 1), (1, 0), (0, -1), (-1, -1), (-1, 1), (1, 1), (1, -1)]


def _neighbours(point, pixels):
    """8-neighbours, leaving out diagonals already joined through a side pixel."""
    y, x = point
    result = []
    for dy, dx in _AROUND:
        other = (y + dy, x + dx)
        if other not in pixels:
            continue
        if dy and dx and ((y + dy, x) in pixels or (y, x + dx) in pixels):
            continue
        result.append(other)
    return result


def _trace(pixels: set) -> tuple[list[list[tuple[int, int]]], dict]:
    """Split a skeleton into edges between nodes (degree != 2), plus closed rings."""
    links = {p: _neighbours(p, pixels) for p in sorted(pixels)}
    nodes = {p for p, near in links.items() if len(near) != 2}
    edges, seen = [], set()

    def walk(start, following):
        path = [start, following]
        seen.update({(start, following), (following, start)})
        while path[-1] not in nodes and path[-1] != start:
            onward = [n for n in links[path[-1]] if n != path[-2]]
            if not onward:
                break
            seen.update({(path[-1], onward[0]), (onward[0], path[-1])})
            path.append(onward[0])
        return path

    for node in sorted(nodes):
        for near in links[node]:
            if (node, near) not in seen:
                edges.append(walk(node, near))
    visited = {p for edge in edges for p in edge} | nodes
    for point in links:
        if point not in visited:
            ring = walk(point, links[point][0])
            edges.append(ring)
            visited.update(ring)
    return edges, links


def _length(path) -> float:
    points = np.asarray(path, float)
    return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())


def _prune(pixels: set, limit: float) -> set:
    """Remove skeleton spurs shorter than the pen is wide."""
    pixels = set(pixels)
    for _ in range(3):
        edges, links = _trace(pixels)
        removed = False
        for edge in edges:
            ends = len(links[edge[0]]), len(links[edge[-1]])
            if min(ends) == 1 and max(ends) >= 3 and _length(edge) < limit:
                tip_first = edge if ends[0] == 1 else edge[::-1]
                pixels -= set(tip_first[:-1])
                removed = True
        if not removed:
            break
    return pixels


def _svg_path(path) -> str:
    """Catmull-Rom curve through evenly spaced skeleton points."""
    closed = len(path) > 3 and path[0] == path[-1]
    points = np.asarray([(x, y) for y, x in path], float)
    if len(points) > 8:
        kernel = np.ones(5) / 5
        padded = np.pad(points, ((2, 2), (0, 0)), mode="wrap" if closed else "edge")
        smooth = np.column_stack([np.convolve(padded[:, i], kernel, "valid") for i in (0, 1)])
        smooth[0], smooth[-1] = points[0], points[-1]
        count = max(4, round(len(points) / 12) + 1)
        points = smooth[np.linspace(0, len(points) - 1, count).round().astype(int)]
    before = points[-2:-1] if closed else points[:1]
    after = points[1:2] if closed else points[-1:]
    p = np.vstack([before, points, after])
    parts = [f"M{p[1][0]:.1f} {p[1][1]:.1f}"]
    for i in range(1, len(p) - 2):
        a, b = p[i] + (p[i + 1] - p[i - 1]) / 6, p[i + 1] - (p[i + 2] - p[i]) / 6
        parts.append(f"C{a[0]:.1f} {a[1]:.1f} {b[0]:.1f} {b[1]:.1f} {p[i+1][0]:.1f} {p[i+1][1]:.1f}")
    return "".join(parts)


def measure(mask: np.ndarray) -> tuple[dict[str, Any], str]:
    """Measure a white-on-black mask. Returns the record and a centreline SVG."""
    ink = mask > 127
    height, width = ink.shape
    if not ink.any():
        raise ValueError("mask has no ink")
    components = cv2.connectedComponents(np.uint8(ink), connectivity=8)[0] - 1
    padded = np.pad(~ink, 1, constant_values=True)
    count, _, stats, _ = cv2.connectedComponentsWithStats(np.uint8(padded), connectivity=4)
    # The background is one region; pinholes from pen texture are not counters.
    counters = sum(stats[i, cv2.CC_STAT_AREA] >= 0.0003 * ink.size for i in range(1, count)) - 1

    distance = cv2.distanceTransform(np.uint8(ink), cv2.DIST_L2, 5)
    skeleton = skeletonize(ink)
    widths = 2 * distance[skeleton]
    pen = float(np.median(widths))
    pixels = _prune({(int(y), int(x)) for y, x in np.argwhere(skeleton)}, 1.2 * pen)
    edges, links = _trace(pixels)

    branch = np.zeros(ink.shape, np.uint8)
    for (y, x), near in links.items():
        if len(near) >= 3:
            branch[y, x] = 1
    # One crossing yields several branch pixels, so merge those within a pen width.
    reach = max(3, round(pen) | 1)
    junctions = cv2.connectedComponents(cv2.dilate(branch, np.ones((reach, reach), np.uint8)))[0] - 1

    ys, xs = np.nonzero(ink)
    left, top, right, bottom = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    record = {
        "schema_version": "1.0",
        "canvas": [width, height],
        "bbox": [left, top, right - left, bottom - top],
        "centroid": [round(float(xs.mean()), 1), round(float(ys.mean()), 1)],
        "components": int(components),
        "counters": int(max(0, counters)),
        "endpoints": sum(len(near) == 1 for near in links.values()),
        "junctions": int(junctions),
        "centreline_length": round(sum(_length(edge) for edge in edges), 1),
        "pen_width_median": round(pen, 2),
        "pen_width_variation": round(float(np.std(widths) / max(pen, 1e-6)), 3),
        "ink_fraction": round(float(ink.mean()), 5),
    }
    body = "".join(f'<path d="{_svg_path(edge)}"/>' for edge in edges if len(edge) > 1)
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="{pen / 2:.1f}" fill="#000" stroke="none"/>'
        for (y, x), near in links.items()
        if not near
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f'<g fill="none" stroke="#000" stroke-width="{pen:.1f}" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}{dots}</g></svg>\n'
    )
    return record, svg
