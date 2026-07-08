import json
import numpy as np
import cv2
from flowchart_extractor.pipeline import process_image, iter_images
from flowchart_extractor.schema import Result


def _write_img(path, w=80, h=60):
    cv2.imwrite(str(path), np.full((h, w, 3), 255, dtype=np.uint8))


def test_iter_images_single_file(tmp_path):
    p = tmp_path / "a.png"; _write_img(p)
    assert iter_images(p) == [p]


def test_iter_images_folder_sorted(tmp_path):
    (tmp_path / "b.png"); _write_img(tmp_path / "b.png")
    _write_img(tmp_path / "a.png")
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    got = [p.name for p in iter_images(tmp_path)]
    assert got == ["a.png", "b.png"]


def test_process_image_writes_json_and_overlay(tmp_path):
    src = tmp_path / "in.png"; _write_img(src)
    out = tmp_path / "out"

    def fake_extract(image_b64, client, **k):
        return {"diagram_type": "digital",
                "nodes": [{"id": "n1", "type": "circle", "bbox": [1, 1, 10, 10]}],
                "edges": []}

    def fake_reconcile(image, result, **k):
        return result

    res = process_image(src, out, client=None,
                        extract_fn=fake_extract, reconcile_fn=fake_reconcile)
    assert isinstance(res, Result)
    assert (out / "in.json").exists()
    assert (out / "in.overlay.png").exists()
    data = json.loads((out / "in.json").read_text(encoding="utf-8"))
    assert data["nodes"][0]["id"] == "n1"


def test_process_image_warns_when_no_shapes(tmp_path):
    src = tmp_path / "in.png"; _write_img(src)
    out = tmp_path / "out"
    fake_extract = lambda image_b64, client, **k: {"nodes": [], "edges": []}
    res = process_image(src, out, client=None,
                        extract_fn=fake_extract, reconcile_fn=lambda i, r, **k: r)
    assert any("no shapes" in w.lower() for w in res.warnings)
