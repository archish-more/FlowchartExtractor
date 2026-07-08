import numpy as np
import cv2
from click.testing import CliRunner
from flowchart_extractor import cli


def _write_img(path):
    cv2.imwrite(str(path), np.full((60, 80, 3), 255, dtype=np.uint8))


def test_cli_processes_single_image(tmp_path, monkeypatch):
    src = tmp_path / "a.png"; _write_img(src)
    out = tmp_path / "out"

    def fake_process(path, out_dir, client, model, overlay, **k):
        from flowchart_extractor.schema import Result, Canvas, Node
        (out_dir).mkdir(parents=True, exist_ok=True)
        return Result(canvas=Canvas(width=1, height=1, source_image="a.png"),
                      nodes=[Node(id="n1", type="circle", bbox=[0, 0, 1, 1])])

    monkeypatch.setattr(cli, "process_image", fake_process)
    monkeypatch.setattr(cli, "_make_client", lambda: object())
    result = CliRunner().invoke(cli.main, [str(src), "--out", str(out)])
    assert result.exit_code == 0


def test_cli_exits_nonzero_when_no_shapes(tmp_path, monkeypatch):
    src = tmp_path / "a.png"; _write_img(src)

    def fake_process(path, out_dir, client, model, overlay, **k):
        from flowchart_extractor.schema import Result, Canvas
        return Result(canvas=Canvas(width=1, height=1, source_image="a.png"),
                      warnings=["no shapes detected"])

    monkeypatch.setattr(cli, "process_image", fake_process)
    monkeypatch.setattr(cli, "_make_client", lambda: object())
    result = CliRunner().invoke(cli.main, [str(src), "--out", str(tmp_path / "o")])
    assert result.exit_code != 0


def test_cli_batch_continues_after_one_image_fails(tmp_path, monkeypatch):
    img_a = tmp_path / "a.png"; _write_img(img_a)
    img_b = tmp_path / "b.png"; _write_img(img_b)
    out = tmp_path / "out"

    calls = []

    def fake_process(path, out_dir, client, model, overlay, **k):
        calls.append(path.name)
        if path.name.startswith("a"):
            raise RuntimeError("simulated failure")
        from flowchart_extractor.schema import Result, Canvas, Node
        return Result(canvas=Canvas(width=1, height=1, source_image=str(path)),
                      nodes=[Node(id="n1", type="circle", bbox=[0, 0, 1, 1])])

    monkeypatch.setattr(cli, "process_image", fake_process)
    monkeypatch.setattr(cli, "_make_client", lambda: object())
    result = CliRunner().invoke(cli.main, [str(tmp_path), "--out", str(out)])
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert result.exit_code != 0
    assert set(calls) == {"a.png", "b.png"}
