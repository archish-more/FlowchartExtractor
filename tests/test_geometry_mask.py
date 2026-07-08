import numpy as np
import cv2
from flowchart_extractor.geometry import binary_mask, bridge_gaps


def test_binary_mask_marks_dark_ink_as_foreground():
    crop = np.full((20, 20, 3), 255, dtype=np.uint8)  # white bg
    cv2.line(crop, (2, 10), (17, 10), (0, 0, 0), 1)   # black line
    mask = binary_mask(crop)
    assert mask.dtype == np.uint8
    assert set(np.unique(mask)).issubset({0, 255})
    assert mask[10, 9] == 255           # on the line
    assert mask[0, 0] == 0              # background corner


def test_bridge_gaps_connects_dashed_line():
    mask = np.zeros((20, 40), dtype=np.uint8)
    # three dashes with gaps between them along row 10
    for x0 in (2, 14, 26):
        mask[9:12, x0:x0 + 6] = 255
    bridged = bridge_gaps(mask, kernel_size=7)
    # the previously-empty gap at x=11 should now be filled
    assert bridged[10, 11] == 255
    assert bridged[10, 23] == 255
