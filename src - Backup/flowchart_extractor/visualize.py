from pathlib import Path

import cv2
import numpy as np

from .schema import Node, Result

_GREEN = (0, 180, 0)
_BLUE = (255, 0, 0)     # BGR
_ORANGE = (0, 140, 255)
_RED = (0, 0, 255)


def _center(bbox: list[float]) -> tuple[int, int]:
    x, y, w, h = bbox
    return (int(x + w / 2), int(y + h / 2))


def render_overlay(image: np.ndarray, result: Result) -> np.ndarray:
    canvas = image.copy()
    nmap: dict[str, Node] = {n.id: n for n in result.nodes}

    for n in result.nodes:
        x, y, w, h = (int(v) for v in n.bbox)
        cv2.rectangle(canvas, (x, y), (x + w, y + h), _GREEN, 2)
        cv2.putText(canvas, n.id, (x, max(0, y - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, _GREEN, 1, cv2.LINE_AA)

    for e in result.edges:
        color = _ORANGE if e.needs_review else _BLUE
        if e.endpoints is not None:
            start = (int(e.endpoints.start[0]), int(e.endpoints.start[1]))
            end = (int(e.endpoints.end[0]), int(e.endpoints.end[1]))
        else:
            src, tgt = nmap.get(e.source), nmap.get(e.target)
            if not src or not tgt:
                continue
            start, end = _center(src.bbox), _center(tgt.bbox)
        cv2.arrowedLine(canvas, start, end, color, 2, tipLength=0.05)
        cv2.circle(canvas, start, 4, _RED, -1)
        cv2.circle(canvas, end, 4, _RED, -1)

    return canvas


def write_overlay(image: np.ndarray, result: Result, out_dir, stem: str) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{stem}.overlay.png"
    cv2.imwrite(str(path), render_overlay(image, result))
    return path
