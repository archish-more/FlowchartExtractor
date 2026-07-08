import json
import numpy as np
import cv2
import pytest
from flowchart_extractor.io_utils import (
    load_image, preprocess, image_to_base64_png, write_json,
)
from flowchart_extractor.schema import Result, Canvas


def _write_png(path, w, h):
    img = np.full((h, w, 3), 255, dtype=np.uint8)
    cv2.imwrite(str(path), img)


def test_load_image_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_image(tmp_path / "nope.png")


def test_load_image_reads_shape(tmp_path):
    p = tmp_path / "x.png"
    _write_png(p, 40, 30)
    img = load_image(p)
    assert img.shape == (30, 40, 3)


def test_preprocess_no_resize_when_small():
    img = np.zeros((100, 200, 3), dtype=np.uint8)
    out, scale = preprocess(img, max_dim=2000)
    assert scale == 1.0
    assert out.shape == img.shape


def test_preprocess_downscales_and_reports_scale():
    img = np.zeros((1000, 4000, 3), dtype=np.uint8)
    out, scale = preprocess(img, max_dim=2000)
    assert max(out.shape[0], out.shape[1]) == 2000
    # width 4000 -> 2000 means scale factor 2.0 back to original
    assert scale == pytest.approx(2.0, rel=0.01)


def test_base64_png_roundtrips():
    import base64
    img = np.full((10, 10, 3), 128, dtype=np.uint8)
    s = image_to_base64_png(img)
    raw = base64.b64decode(s)
    decoded = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    assert decoded.shape == (10, 10, 3)


def test_write_json(tmp_path):
    r = Result(canvas=Canvas(width=10, height=10, source_image="a.png"))
    out = write_json(r, tmp_path, "a")
    assert out.name == "a.json"
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["canvas"]["source_image"] == "a.png"
