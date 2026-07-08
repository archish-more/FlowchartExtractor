import os
import numpy as np
import cv2
import pytest


@pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1",
                    reason="set RUN_LIVE=1 to hit the real API")
def test_live_extract_returns_nodes(tmp_path):
    from flowchart_extractor.cli import _make_client
    from flowchart_extractor.pipeline import process_image

    src = tmp_path / "flow.png"
    img = np.full((160, 320, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (20, 60), (90, 110), (0, 0, 0), 2)
    cv2.rectangle(img, (230, 60), (300, 110), (0, 0, 0), 2)
    cv2.arrowedLine(img, (92, 85), (228, 85), (0, 0, 0), 2, tipLength=0.2)
    cv2.imwrite(str(src), img)

    result = process_image(src, tmp_path / "out", client=_make_client())
    assert len(result.nodes) >= 2
