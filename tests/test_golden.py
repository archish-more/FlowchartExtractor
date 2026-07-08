"""Regression: a synthetic two-box flowchart runs end to end with a stubbed VLM.

The image is generated in-test (deterministic) so geometry actually runs on
real pixels, while the VLM is stubbed to keep the test offline.
"""
import json
import numpy as np
import cv2
from flowchart_extractor.pipeline import process_image


def _draw_flowchart(path):
    img = np.full((160, 320, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (20, 60), (90, 110), (0, 0, 0), 2)     # box A
    cv2.rectangle(img, (230, 60), (300, 110), (0, 0, 0), 2)   # box B
    cv2.line(img, (92, 85), (228, 85), (0, 0, 0), 2)          # shaft
    cv2.arrowedLine(img, (200, 85), (228, 85), (0, 0, 0), 2, tipLength=0.4)
    cv2.imwrite(str(path), img)


def _stub_extract(image_b64, client, **k):
    return {
        "diagram_type": "digital",
        "nodes": [
            {"id": "A", "type": "rectangle", "bbox": [20, 60, 70, 50], "text": "Start"},
            {"id": "B", "type": "rectangle", "bbox": [230, 60, 70, 50], "text": "End"},
        ],
        "edges": [
            {"id": "e1", "source": "A", "target": "B", "style": "solid",
             "confidence": 0.7,
             "endpoints": {"start": [92, 85], "end": [228, 85]}},
        ],
    }


def test_golden_end_to_end(tmp_path):
    src = tmp_path / "flow.png"
    _draw_flowchart(src)
    out = tmp_path / "out"

    result = process_image(src, out, client=None, extract_fn=_stub_extract)

    assert len(result.nodes) == 2
    assert len(result.edges) == 1
    edge = result.edges[0]
    # geometry ran on real pixels and should confirm the A->B connection
    assert edge.verification == "geometry_confirmed"
    assert edge.needs_review is False

    data = json.loads((out / "flow.json").read_text(encoding="utf-8"))
    assert data["canvas"]["source_image"] == "flow.png"
    assert (out / "flow.overlay.png").exists()
