import cv2
import numpy as np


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
