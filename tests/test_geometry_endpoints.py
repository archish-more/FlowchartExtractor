import math
import numpy as np
import cv2
from flowchart_extractor.geometry import (
    binary_mask, largest_contour, farthest_points,
)


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def test_largest_contour_none_on_empty():
    mask = np.zeros((20, 20), dtype=np.uint8)
    assert largest_contour(mask) is None


def test_farthest_points_of_straight_line():
    crop = np.full((30, 60, 3), 255, dtype=np.uint8)
    cv2.line(crop, (5, 15), (54, 15), (0, 0, 0), 2)
    mask = binary_mask(crop)
    contour = largest_contour(mask)
    assert contour is not None
    a, b = farthest_points(contour)
    # endpoints should be near the two ends of the drawn line
    ends = sorted([a, b], key=lambda p: p[0])
    assert ends[0][0] < 12          # left end near x=5
    assert ends[1][0] > 47          # right end near x=54
    assert _dist(a, b) > 40


def test_farthest_points_of_diagonal_line():
    crop = np.full((60, 60, 3), 255, dtype=np.uint8)
    cv2.line(crop, (5, 5), (54, 54), (0, 0, 0), 2)
    mask = binary_mask(crop)
    contour = largest_contour(mask)
    a, b = farthest_points(contour)
    assert _dist(a, b) > 60
