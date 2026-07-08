import numpy as np
from flowchart_extractor.visualize import render_overlay, write_overlay
from flowchart_extractor.schema import Result, Canvas, Node, Edge, Endpoints


def _result():
    return Result(
        canvas=Canvas(width=100, height=100, source_image="a.png"),
        nodes=[
            Node(id="a", type="rectangle", bbox=[10, 10, 20, 20]),
            Node(id="b", type="rectangle", bbox=[60, 60, 20, 20]),
        ],
        edges=[Edge(id="e1", source="a", target="b",
                    endpoints=Endpoints(start=[30, 20], end=[60, 70]))],
    )


def test_render_overlay_does_not_mutate_input():
    img = np.full((100, 100, 3), 255, dtype=np.uint8)
    before = img.copy()
    out = render_overlay(img, _result())
    assert np.array_equal(img, before)          # input untouched
    assert not np.array_equal(out, before)      # something was drawn
    assert out.shape == img.shape


def test_write_overlay_creates_file(tmp_path):
    img = np.full((100, 100, 3), 255, dtype=np.uint8)
    p = write_overlay(img, _result(), tmp_path, "a")
    assert p.name == "a.overlay.png"
    assert p.exists()
