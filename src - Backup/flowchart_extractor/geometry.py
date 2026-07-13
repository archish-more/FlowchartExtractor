import cv2
import numpy as np
from dataclasses import dataclass
from .schema import Node


def binary_mask(crop: np.ndarray) -> np.ndarray:
    if crop.ndim == 3:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    else:
        gray = crop
    # Otsu with inversion: dark ink -> 255, light background -> 0
    _, mask = cv2.threshold(
        gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    return mask


def bridge_gaps(mask: np.ndarray, kernel_size: int = 5) -> np.ndarray:
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (kernel_size, kernel_size)
    )
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    dilated = cv2.dilate(closed, kernel, iterations=1)
    return dilated


def largest_contour(mask: np.ndarray, min_area: float = 5.0) -> np.ndarray | None:
    contours, _ = cv2.findContours(
        mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
    )
    best = None
    best_area = min_area
    for c in contours:
        area = cv2.contourArea(c)
        # thin lines have ~0 filled area; fall back to bounding-box area
        if area < 1.0:
            x, y, w, h = cv2.boundingRect(c)
            area = float(w * h)
        if area >= best_area:
            best_area = area
            best = c
    return best


def farthest_points(
    contour: np.ndarray,
) -> tuple[tuple[float, float], tuple[float, float]]:
    hull = cv2.convexHull(contour).reshape(-1, 2).astype(float)
    max_d = -1.0
    pair = ((0.0, 0.0), (0.0, 0.0))
    for i in range(len(hull)):
        for j in range(i + 1, len(hull)):
            d = float(np.hypot(*(hull[i] - hull[j])))
            if d > max_d:
                max_d = d
                pair = (tuple(hull[i]), tuple(hull[j]))
    return pair


@dataclass
class GeoResult:
    start: tuple[float, float]
    end: tuple[float, float]
    straightness: float


def _center(bbox: list[float]) -> tuple[float, float]:
    x, y, w, h = bbox
    return (x + w / 2, y + h / 2)


def nearest_node(
    point: tuple[float, float], nodes: list[Node]
) -> tuple[str, float]:
    best_id = ""
    best_d = float("inf")
    for n in nodes:
        cx, cy = _center(n.bbox)
        d = float(np.hypot(point[0] - cx, point[1] - cy))
        if d < best_d:
            best_d = d
            best_id = n.id
    return best_id, best_d


def _union_region(
    a: list[float], b: list[float], margin: int, shape: tuple[int, int]
) -> tuple[int, int, int, int]:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x0 = max(0, int(min(ax, bx)) - margin)
    y0 = max(0, int(min(ay, by)) - margin)
    x1 = min(shape[1], int(max(ax + aw, bx + bw)) + margin)
    y1 = min(shape[0], int(max(ay + ah, by + bh)) + margin)
    return x0, y0, x1, y1


def verify_arrow(
    image: np.ndarray, source: Node, target: Node, margin: int = 12
) -> GeoResult | None:
    x0, y0, x1, y1 = _union_region(
        source.bbox, target.bbox, margin, image.shape[:2]
    )
    if x1 <= x0 or y1 <= y0:
        return None
    crop = image[y0:y1, x0:x1]
    mask = bridge_gaps(binary_mask(crop))
    # erase the two node interiors so the shapes' own borders don't dominate
    for node in (source, target):
        nx, ny, nw, nh = node.bbox
        rx0 = max(0, int(nx) - x0 + 2)
        ry0 = max(0, int(ny) - y0 + 2)
        rx1 = min(mask.shape[1], int(nx + nw) - x0 - 2)
        ry1 = min(mask.shape[0], int(ny + nh) - y0 - 2)
        if rx1 > rx0 and ry1 > ry0:
            mask[ry0:ry1, rx0:rx1] = 0
    contour = largest_contour(mask)
    if contour is None:
        return None
    (sx, sy), (ex, ey) = farthest_points(contour)
    start = (sx + x0, sy + y0)
    end = (ex + x0, ey + y0)
    euclid = float(np.hypot(end[0] - start[0], end[1] - start[1]))
    perim = float(cv2.arcLength(contour, closed=True))
    straightness = 0.0 if perim == 0 else min(1.0, (euclid * 2) / perim)
    return GeoResult(start=start, end=end, straightness=straightness)
