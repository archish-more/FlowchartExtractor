import numpy as np
import cv2
from flowchart_extractor.geometry import verify_arrow, nearest_node, GeoResult
from flowchart_extractor.schema import Node


def test_nearest_node_picks_closest_center():
    a = Node(id="a", type="rectangle", bbox=[0, 0, 10, 10])     # center (5,5)
    b = Node(id="b", type="rectangle", bbox=[100, 100, 10, 10]) # center (105,105)
    nid, dist = nearest_node((6, 6), [a, b])
    assert nid == "a"
    assert dist < 5


def test_verify_arrow_finds_endpoints_between_two_boxes():
    img = np.full((120, 200, 3), 255, dtype=np.uint8)
    src = Node(id="s", type="rectangle", bbox=[10, 50, 30, 20])   # right edge ~x40
    dst = Node(id="d", type="rectangle", bbox=[160, 50, 30, 20])  # left edge ~x160
    # draw an arrow shaft between the two boxes
    cv2.line(img, (42, 60), (158, 60), (0, 0, 0), 2)
    res = verify_arrow(img, src, dst, margin=6)
    assert isinstance(res, GeoResult)
    xs = sorted([res.start[0], res.end[0]])
    assert xs[0] < 80        # one endpoint near the source side
    assert xs[1] > 120       # other endpoint near the target side
    assert res.straightness > 0.5


def test_verify_arrow_returns_none_when_blank():
    img = np.full((120, 200, 3), 255, dtype=np.uint8)
    src = Node(id="s", type="rectangle", bbox=[10, 50, 30, 20])
    dst = Node(id="d", type="rectangle", bbox=[160, 50, 30, 20])
    res = verify_arrow(img, src, dst, margin=6)
    assert res is None
