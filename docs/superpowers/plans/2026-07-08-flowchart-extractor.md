# Flowchart Extractor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI that turns a flowchart image (hand-drawn or digital) into structured JSON — shapes as nodes, arrows as directed edges — using a Claude vision model for perception and a deterministic OpenCV layer to verify/repair arrow geometry.

**Architecture:** A linear pipeline: load → preprocess → VLM extract → geometry verify → reconcile → validate → write JSON + overlay. The VLM does detection/OCR/relationships in one call; OpenCV independently recomputes arrow endpoints (farthest-point contour analysis + gap-bridging) and reconciliation merges the two, flagging disagreements as `needs_review`.

**Tech Stack:** Python 3.11, `anthropic` (Claude vision), `opencv-python`, `numpy`, `pydantic` v2, `click`, `pytest`.

## Global Constraints

- Python **3.11** (use `str | None` unions, `list[...]` generics — no `typing.Optional`).
- Dependencies pinned in `pyproject.toml`: `anthropic>=0.40`, `opencv-python>=4.9`, `numpy>=1.26`, `pydantic>=2.6`, `click>=8.1`, `pytest>=8.0`.
- Default vision model string: `claude-opus-4-8`. API key read from env `ANTHROPIC_API_KEY`.
- Package importable as `flowchart_extractor` (source under `src/flowchart_extractor/`). CLI entry point `flowchart-extract`.
- **This directory is its own git repo** (`git init` in Task 1) so commits do NOT pollute the parent HOME repo. All `git` commands run from the project root `C:\Users\archish.more\Documents\FlowchartExtractor`.
- All filesystem code uses `pathlib.Path`; tests use pytest's `tmp_path` — never hardcode absolute paths.
- Coordinate convention: `bbox = [x, y, w, h]`; points are `[x, y]`. All coordinates in the final JSON are in **original image resolution**.
- No unit test may make a real network call. The `anthropic` client is always injected and mocked in tests. The one live test (Task 11) is skipped unless `RUN_LIVE=1`.

---

### Task 1: Project scaffold + schema models

**Files:**
- Create: `pyproject.toml`
- Create: `src/flowchart_extractor/__init__.py`
- Create: `src/flowchart_extractor/schema.py`
- Test: `tests/test_schema.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces:
  - `Endpoints(start: list[float], end: list[float])`
  - `Node(id: str, type: str, bbox: list[float], text: str = "", color: str = "", confidence: float = 0.0)`
  - `Edge(id: str, source: str, target: str, style: str = "solid", label: str = "", directed: bool = True, endpoints: Endpoints | None = None, confidence: float = 0.0, needs_review: bool = False, verification: str = "vlm_only")`
  - `Canvas(width: int, height: int, source_image: str, diagram_type: str = "digital")`
  - `Result(canvas: Canvas, nodes: list[Node] = [], edges: list[Edge] = [], warnings: list[str] = [])`
  - `style` ∈ {`solid`,`dashed`,`dotted`,`double`}; `verification` ∈ {`geometry_confirmed`,`vlm_only`,`geometry_conflict`}; `diagram_type` ∈ {`hand_drawn`,`digital`}.

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "flowchart-extractor"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "anthropic>=0.40",
    "opencv-python>=4.9",
    "numpy>=1.26",
    "pydantic>=2.6",
    "click>=8.1",
]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[project.scripts]
flowchart-extract = "flowchart_extractor.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 2: Create empty package marker**

Create `src/flowchart_extractor/__init__.py` with:

```python
__all__ = []
```

- [ ] **Step 3: Write the failing test**

Create `tests/test_schema.py`:

```python
import pytest
from pydantic import ValidationError
from flowchart_extractor.schema import Node, Edge, Canvas, Result, Endpoints


def test_node_defaults():
    n = Node(id="n1", type="rectangle", bbox=[1, 2, 3, 4])
    assert n.text == ""
    assert n.confidence == 0.0


def test_node_bbox_must_have_four_values():
    with pytest.raises(ValidationError):
        Node(id="n1", type="rectangle", bbox=[1, 2, 3])


def test_edge_defaults():
    e = Edge(id="e1", source="n1", target="n2")
    assert e.style == "solid"
    assert e.directed is True
    assert e.needs_review is False
    assert e.verification == "vlm_only"
    assert e.endpoints is None


def test_edge_rejects_unknown_style():
    with pytest.raises(ValidationError):
        Edge(id="e1", source="n1", target="n2", style="wiggly")


def test_endpoints_length():
    with pytest.raises(ValidationError):
        Endpoints(start=[1], end=[2, 3])


def test_result_roundtrip_json():
    r = Result(
        canvas=Canvas(width=100, height=50, source_image="a.png", diagram_type="digital"),
        nodes=[Node(id="n1", type="circle", bbox=[0, 0, 10, 10])],
        edges=[Edge(id="e1", source="n1", target="n1")],
    )
    dumped = r.model_dump_json()
    loaded = Result.model_validate_json(dumped)
    assert loaded.nodes[0].id == "n1"
    assert loaded.warnings == []
```

- [ ] **Step 4: Run test to verify it fails**

Run: `python -m pytest tests/test_schema.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.schema'`

- [ ] **Step 5: Write minimal implementation**

Create `src/flowchart_extractor/schema.py`:

```python
from typing import Literal
from pydantic import BaseModel, Field, field_validator

Style = Literal["solid", "dashed", "dotted", "double"]
Verification = Literal["geometry_confirmed", "vlm_only", "geometry_conflict"]
DiagramType = Literal["hand_drawn", "digital"]


class Endpoints(BaseModel):
    start: list[float]
    end: list[float]

    @field_validator("start", "end")
    @classmethod
    def _len_two(cls, v: list[float]) -> list[float]:
        if len(v) != 2:
            raise ValueError("point must have exactly [x, y]")
        return v


class Node(BaseModel):
    id: str
    type: str
    bbox: list[float]
    text: str = ""
    color: str = ""
    confidence: float = 0.0

    @field_validator("bbox")
    @classmethod
    def _bbox_len(cls, v: list[float]) -> list[float]:
        if len(v) != 4:
            raise ValueError("bbox must be [x, y, w, h]")
        return v


class Edge(BaseModel):
    id: str
    source: str
    target: str
    style: Style = "solid"
    label: str = ""
    directed: bool = True
    endpoints: Endpoints | None = None
    confidence: float = 0.0
    needs_review: bool = False
    verification: Verification = "vlm_only"


class Canvas(BaseModel):
    width: int
    height: int
    source_image: str
    diagram_type: DiagramType = "digital"


class Result(BaseModel):
    canvas: Canvas
    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `python -m pytest tests/test_schema.py -v`
Expected: PASS (6 passed)

- [ ] **Step 7: Initialize repo and commit**

```bash
git init
printf '__pycache__/\n*.pyc\n.pytest_cache/\n*.egg-info/\nbuild/\n.env\n' > .gitignore
git add pyproject.toml .gitignore src/flowchart_extractor/__init__.py src/flowchart_extractor/schema.py tests/test_schema.py
git commit -m "feat: project scaffold and pydantic schema models"
```

---

### Task 2: I/O utilities (load, preprocess, encode, write)

**Files:**
- Create: `src/flowchart_extractor/io_utils.py`
- Test: `tests/test_io_utils.py`

**Interfaces:**
- Consumes: `Result` from `schema`.
- Produces:
  - `load_image(path: str | Path) -> np.ndarray` — BGR uint8; raises `FileNotFoundError` if unreadable.
  - `preprocess(image: np.ndarray, max_dim: int = 2000) -> tuple[np.ndarray, float]` — returns `(resized, scale)` where `scale` maps resized→original (`orig_coord = resized_coord * scale`). If image already within `max_dim`, returns it unchanged with `scale == 1.0`.
  - `image_to_base64_png(image: np.ndarray) -> str` — PNG bytes, base64-encoded ASCII string.
  - `write_json(result: Result, out_dir: str | Path, stem: str) -> Path` — writes `<stem>.json`, returns the path.

- [ ] **Step 1: Write the failing test**

Create `tests/test_io_utils.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_io_utils.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.io_utils'`

- [ ] **Step 3: Write minimal implementation**

Create `src/flowchart_extractor/io_utils.py`:

```python
import base64
from pathlib import Path

import cv2
import numpy as np

from .schema import Result


def load_image(path: str | Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Could not read image: {path}")
    return img


def preprocess(image: np.ndarray, max_dim: int = 2000) -> tuple[np.ndarray, float]:
    h, w = image.shape[:2]
    longest = max(h, w)
    if longest <= max_dim:
        return image, 1.0
    scale = longest / max_dim  # resized_coord * scale == original_coord
    new_size = (round(w / scale), round(h / scale))
    resized = cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)
    return resized, scale


def image_to_base64_png(image: np.ndarray) -> str:
    ok, buf = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("PNG encoding failed")
    return base64.b64encode(buf.tobytes()).decode("ascii")


def write_json(result: Result, out_dir: str | Path, stem: str) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{stem}.json"
    path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return path
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_io_utils.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/io_utils.py tests/test_io_utils.py
git commit -m "feat: image load/preprocess/encode/write utilities"
```

---

### Task 3: Geometry — binary mask + gap bridging

**Files:**
- Create: `src/flowchart_extractor/geometry.py`
- Test: `tests/test_geometry_mask.py`

**Interfaces:**
- Consumes: nothing outside stdlib/cv2/numpy.
- Produces:
  - `binary_mask(crop: np.ndarray) -> np.ndarray` — uint8 mask, foreground (ink) = 255, background = 0. Accepts BGR or grayscale.
  - `bridge_gaps(mask: np.ndarray, kernel_size: int = 5) -> np.ndarray` — morphological close then dilate; connects dashed/dotted segments.

- [ ] **Step 1: Write the failing test**

Create `tests/test_geometry_mask.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_geometry_mask.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.geometry'`

- [ ] **Step 3: Write minimal implementation**

Create `src/flowchart_extractor/geometry.py`:

```python
import cv2
import numpy as np


def binary_mask(crop: np.ndarray) -> np.ndarray:
    if crop.ndim == 3:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    else:
        gray = crop
    # Otsu with inversion: dark ink -> 255, light background -> 0
    _, mask = cv2.threshold(
        gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    return mask


def bridge_gaps(mask: np.ndarray, kernel_size: int = 5) -> np.ndarray:
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (kernel_size, kernel_size)
    )
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    dilated = cv2.dilate(closed, kernel, iterations=1)
    return dilated
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_geometry_mask.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/geometry.py tests/test_geometry_mask.py
git commit -m "feat: geometry binary mask and dashed-gap bridging"
```

---

### Task 4: Geometry — contour extraction + farthest-point endpoints

**Files:**
- Modify: `src/flowchart_extractor/geometry.py`
- Test: `tests/test_geometry_endpoints.py`

**Interfaces:**
- Consumes: `binary_mask`, `bridge_gaps` from Task 3.
- Produces:
  - `largest_contour(mask: np.ndarray, min_area: float = 5.0) -> np.ndarray | None` — the largest contour as an `(N,1,2)` int array, or `None` if none passes `min_area`.
  - `farthest_points(contour: np.ndarray) -> tuple[tuple[float, float], tuple[float, float]]` — the two most-distant hull points, each `(x, y)`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_geometry_endpoints.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_geometry_endpoints.py -v`
Expected: FAIL — `ImportError: cannot import name 'largest_contour'`

- [ ] **Step 3: Write minimal implementation**

Append to `src/flowchart_extractor/geometry.py`:

```python
def largest_contour(mask: np.ndarray, min_area: float = 5.0) -> np.ndarray | None:
    contours, _ = cv2.findContours(
        mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
    )
    best = None
    best_area = min_area
    for c in contours:
        area = cv2.contourArea(c)
        # thin lines have ~0 filled area; fall back to bounding-box area
        if area < 1.0:
            x, y, w, h = cv2.boundingRect(c)
            area = float(w * h)
        if area >= best_area:
            best_area = area
            best = c
    return best


def farthest_points(
    contour: np.ndarray,
) -> tuple[tuple[float, float], tuple[float, float]]:
    hull = cv2.convexHull(contour).reshape(-1, 2).astype(float)
    max_d = -1.0
    pair = ((0.0, 0.0), (0.0, 0.0))
    for i in range(len(hull)):
        for j in range(i + 1, len(hull)):
            d = float(np.hypot(*(hull[i] - hull[j])))
            if d > max_d:
                max_d = d
                pair = (tuple(hull[i]), tuple(hull[j]))
    return pair
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_geometry_endpoints.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/geometry.py tests/test_geometry_endpoints.py
git commit -m "feat: contour extraction and farthest-point endpoint detection"
```

---

### Task 5: Geometry — straightness + arrow verification against node pair

**Files:**
- Modify: `src/flowchart_extractor/geometry.py`
- Test: `tests/test_geometry_verify.py`

**Interfaces:**
- Consumes: `binary_mask`, `bridge_gaps`, `largest_contour`, `farthest_points` (Tasks 3-4); `Node` from `schema`.
- Produces:
  - `@dataclass GeoResult` with fields `start: tuple[float, float]`, `end: tuple[float, float]`, `straightness: float` (0-1; higher = straighter, `euclidean(start,end)/contour_perimeter*2`).
  - `verify_arrow(image: np.ndarray, source: Node, target: Node, margin: int = 12) -> GeoResult | None` — crops the bounding region spanning both node bboxes (plus `margin`), runs the mask→bridge→contour→farthest-points chain, maps endpoints back to full-image coordinates, returns `GeoResult` (or `None` if no contour found).
  - `nearest_node(point: tuple[float, float], nodes: list[Node]) -> tuple[str, float]` — id and center-distance of the nearest node by bbox center.

- [ ] **Step 1: Write the failing test**

Create `tests/test_geometry_verify.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_geometry_verify.py -v`
Expected: FAIL — `ImportError: cannot import name 'verify_arrow'`

- [ ] **Step 3: Write minimal implementation**

Append to `src/flowchart_extractor/geometry.py` (add `from dataclasses import dataclass` and `from .schema import Node` to the imports at the top of the file):

```python
@dataclass
class GeoResult:
    start: tuple[float, float]
    end: tuple[float, float]
    straightness: float


def _center(bbox: list[float]) -> tuple[float, float]:
    x, y, w, h = bbox
    return (x + w / 2, y + h / 2)


def nearest_node(
    point: tuple[float, float], nodes: list[Node]
) -> tuple[str, float]:
    best_id = ""
    best_d = float("inf")
    for n in nodes:
        cx, cy = _center(n.bbox)
        d = float(np.hypot(point[0] - cx, point[1] - cy))
        if d < best_d:
            best_d = d
            best_id = n.id
    return best_id, best_d


def _union_region(
    a: list[float], b: list[float], margin: int, shape: tuple[int, int]
) -> tuple[int, int, int, int]:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x0 = max(0, int(min(ax, bx)) - margin)
    y0 = max(0, int(min(ay, by)) - margin)
    x1 = min(shape[1], int(max(ax + aw, bx + bw)) + margin)
    y1 = min(shape[0], int(max(ay + ah, by + bh)) + margin)
    return x0, y0, x1, y1


def verify_arrow(
    image: np.ndarray, source: Node, target: Node, margin: int = 12
) -> GeoResult | None:
    x0, y0, x1, y1 = _union_region(
        source.bbox, target.bbox, margin, image.shape[:2]
    )
    if x1 <= x0 or y1 <= y0:
        return None
    crop = image[y0:y1, x0:x1]
    mask = bridge_gaps(binary_mask(crop))
    # erase the two node interiors so the shapes' own borders don't dominate
    for node in (source, target):
        nx, ny, nw, nh = node.bbox
        rx0 = max(0, int(nx) - x0 + 2)
        ry0 = max(0, int(ny) - y0 + 2)
        rx1 = min(mask.shape[1], int(nx + nw) - x0 - 2)
        ry1 = min(mask.shape[0], int(ny + nh) - y0 - 2)
        if rx1 > rx0 and ry1 > ry0:
            mask[ry0:ry1, rx0:rx1] = 0
    contour = largest_contour(mask)
    if contour is None:
        return None
    (sx, sy), (ex, ey) = farthest_points(contour)
    start = (sx + x0, sy + y0)
    end = (ex + x0, ey + y0)
    euclid = float(np.hypot(end[0] - start[0], end[1] - start[1]))
    perim = float(cv2.arcLength(contour, closed=True))
    straightness = 0.0 if perim == 0 else min(1.0, (euclid * 2) / perim)
    return GeoResult(start=start, end=end, straightness=straightness)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_geometry_verify.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/geometry.py tests/test_geometry_verify.py
git commit -m "feat: arrow verification with straightness and nearest-node snapping"
```

---

### Task 6: VLM prompt building + response parsing/repair

**Files:**
- Create: `src/flowchart_extractor/vlm.py`
- Test: `tests/test_vlm_parse.py`

**Interfaces:**
- Consumes: `Result`, `Canvas`, `Node`, `Edge`, `Endpoints` from `schema`.
- Produces:
  - `VLMParseError(Exception)`.
  - `build_prompt() -> str` — instructs the model to return only JSON with the target schema keys.
  - `parse_response(text: str) -> dict` — strips ``` fences / prose, returns the parsed dict; raises `VLMParseError` if no valid JSON object is found.
  - `build_result(raw: dict, width: int, height: int, source_image: str, scale: float) -> Result` — converts a raw VLM dict into a validated `Result`, multiplying every coordinate (node `bbox`, edge `endpoints`) by `scale` to return to original resolution. Missing optional fields fall back to schema defaults.

- [ ] **Step 1: Write the failing test**

Create `tests/test_vlm_parse.py`:

```python
import pytest
from flowchart_extractor.vlm import (
    build_prompt, parse_response, build_result, VLMParseError,
)


def test_build_prompt_mentions_schema_keys():
    p = build_prompt()
    for key in ("nodes", "edges", "bbox", "diagram_type", "style"):
        assert key in p


def test_parse_response_plain_json():
    assert parse_response('{"nodes": [], "edges": []}') == {"nodes": [], "edges": []}


def test_parse_response_strips_code_fence():
    text = "Here you go:\n```json\n{\"nodes\": [], \"edges\": []}\n```\n"
    assert parse_response(text) == {"nodes": [], "edges": []}


def test_parse_response_raises_on_garbage():
    with pytest.raises(VLMParseError):
        parse_response("sorry, I cannot help with that")


def test_build_result_scales_coordinates():
    raw = {
        "diagram_type": "digital",
        "nodes": [{"id": "n1", "type": "rectangle", "bbox": [1, 2, 3, 4]}],
        "edges": [{
            "id": "e1", "source": "n1", "target": "n1",
            "endpoints": {"start": [1, 1], "end": [2, 2]},
        }],
    }
    r = build_result(raw, width=100, height=50, source_image="a.png", scale=2.0)
    assert r.canvas.width == 100
    assert r.nodes[0].bbox == [2, 4, 6, 8]
    assert r.edges[0].endpoints.start == [2, 2]
    assert r.edges[0].verification == "vlm_only"


def test_build_result_tolerates_missing_optional_fields():
    raw = {"nodes": [{"id": "n1", "type": "circle", "bbox": [0, 0, 5, 5]}], "edges": []}
    r = build_result(raw, width=10, height=10, source_image="a.png", scale=1.0)
    assert r.canvas.diagram_type == "digital"
    assert r.nodes[0].text == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_vlm_parse.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.vlm'`

- [ ] **Step 3: Write minimal implementation**

Create `src/flowchart_extractor/vlm.py`:

```python
import json
import re

from .schema import Canvas, Edge, Endpoints, Node, Result


class VLMParseError(Exception):
    pass


def build_prompt() -> str:
    return (
        "You are a flowchart parser. Look at the image and extract its "
        "structure. Respond with ONLY a JSON object, no prose, no markdown.\n\n"
        "Schema:\n"
        "{\n"
        '  "diagram_type": "hand_drawn" | "digital",\n'
        '  "nodes": [\n'
        '    {"id": "n1", "type": "rectangle|diamond|circle|pentagon|...",\n'
        '     "bbox": [x, y, w, h], "text": "label", "color": "#rrggbb",\n'
        '     "confidence": 0.0-1.0}\n'
        "  ],\n"
        '  "edges": [\n'
        '    {"id": "e1", "source": "<node id>", "target": "<node id>",\n'
        '     "style": "solid|dashed|dotted|double", "label": "text",\n'
        '     "directed": true,\n'
        '     "endpoints": {"start": [x, y], "end": [x, y]},\n'
        '     "confidence": 0.0-1.0}\n'
        "  ]\n"
        "}\n\n"
        "Rules: bbox is [x, y, width, height] in pixels. Every edge source and "
        "target MUST reference a node id you listed. start is the tail, end is "
        "the arrowhead. Report confidence honestly."
    )


def parse_response(text: str) -> dict:
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise VLMParseError(f"No JSON object found in response: {text[:200]!r}")
    try:
        return json.loads(candidate[start : end + 1])
    except json.JSONDecodeError as exc:
        raise VLMParseError(f"Invalid JSON: {exc}") from exc


def _scale_point(p: list[float], s: float) -> list[float]:
    return [p[0] * s, p[1] * s]


def build_result(
    raw: dict, width: int, height: int, source_image: str, scale: float
) -> Result:
    nodes: list[Node] = []
    for n in raw.get("nodes", []):
        bbox = [c * scale for c in n["bbox"]]
        nodes.append(
            Node(
                id=str(n["id"]),
                type=str(n.get("type", "unknown")),
                bbox=bbox,
                text=str(n.get("text", "")),
                color=str(n.get("color", "")),
                confidence=float(n.get("confidence", 0.0)),
            )
        )
    edges: list[Edge] = []
    for e in raw.get("edges", []):
        endpoints = None
        ep = e.get("endpoints")
        if ep and "start" in ep and "end" in ep:
            endpoints = Endpoints(
                start=_scale_point(ep["start"], scale),
                end=_scale_point(ep["end"], scale),
            )
        edges.append(
            Edge(
                id=str(e["id"]),
                source=str(e["source"]),
                target=str(e["target"]),
                style=e.get("style", "solid"),
                label=str(e.get("label", "")),
                directed=bool(e.get("directed", True)),
                endpoints=endpoints,
                confidence=float(e.get("confidence", 0.0)),
            )
        )
    canvas = Canvas(
        width=width,
        height=height,
        source_image=source_image,
        diagram_type=raw.get("diagram_type", "digital"),
    )
    return Result(canvas=canvas, nodes=nodes, edges=edges)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_vlm_parse.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/vlm.py tests/test_vlm_parse.py
git commit -m "feat: VLM prompt, response parsing, and result construction"
```

---

### Task 7: VLM API call with retry + re-prompt on malformed JSON

**Files:**
- Modify: `src/flowchart_extractor/vlm.py`
- Test: `tests/test_vlm_call.py`

**Interfaces:**
- Consumes: `build_prompt`, `parse_response`, `VLMParseError` (Task 6).
- Produces:
  - `extract(image_b64: str, client, model: str = "claude-opus-4-8", max_retries: int = 3, sleep=time.sleep) -> dict` — sends the prompt + image to `client.messages.create`, parses the text; on `VLMParseError` re-prompts once with the parse error appended; on API exception retries up to `max_retries` with exponential backoff via injectable `sleep`. Raises the last exception if all attempts fail. `client` and `sleep` are injected for testability.
  - Helper `_message_text(response) -> str` — pulls `response.content[0].text`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_vlm_call.py`:

```python
import pytest
from flowchart_extractor.vlm import extract, VLMParseError


class _Block:
    def __init__(self, text): self.text = text


class _Resp:
    def __init__(self, text): self.content = [_Block(text)]


class FakeClient:
    """Returns queued responses; raises queued exceptions."""
    def __init__(self, script):
        self._script = list(script)
        self.calls = 0
        self.messages = self

    def create(self, **kwargs):
        self.calls += 1
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return _Resp(item)


def test_extract_happy_path():
    client = FakeClient(['{"nodes": [], "edges": []}'])
    out = extract("BASE64", client, sleep=lambda s: None)
    assert out == {"nodes": [], "edges": []}
    assert client.calls == 1


def test_extract_retries_on_api_error_then_succeeds():
    client = FakeClient([RuntimeError("503"), '{"nodes": [], "edges": []}'])
    out = extract("BASE64", client, sleep=lambda s: None)
    assert out == {"nodes": [], "edges": []}
    assert client.calls == 2


def test_extract_reprompts_once_on_bad_json_then_succeeds():
    client = FakeClient(["not json", '{"nodes": [], "edges": []}'])
    out = extract("BASE64", client, sleep=lambda s: None)
    assert out == {"nodes": [], "edges": []}
    assert client.calls == 2


def test_extract_gives_up_and_raises():
    client = FakeClient([RuntimeError("x"), RuntimeError("y"), RuntimeError("z")])
    with pytest.raises(RuntimeError):
        extract("BASE64", client, max_retries=3, sleep=lambda s: None)
    assert client.calls == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_vlm_call.py -v`
Expected: FAIL — `ImportError: cannot import name 'extract'`

- [ ] **Step 3: Write minimal implementation**

Add to the top imports of `src/flowchart_extractor/vlm.py`: `import time`. Then append:

```python
def _message_text(response) -> str:
    return response.content[0].text


def _make_request(client, model: str, image_b64: str, extra: str) -> dict:
    prompt = build_prompt()
    if extra:
        prompt = prompt + "\n\n" + extra
    response = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": image_b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
    )
    return parse_response(_message_text(response))


def extract(
    image_b64: str,
    client,
    model: str = "claude-opus-4-8",
    max_retries: int = 3,
    sleep=time.sleep,
) -> dict:
    last_exc: Exception | None = None
    reprompted = False
    extra = ""
    attempt = 0
    while attempt < max_retries:
        attempt += 1
        try:
            return _make_request(client, model, image_b64, extra)
        except VLMParseError as exc:
            last_exc = exc
            if reprompted:
                raise
            reprompted = True
            extra = (
                "Your previous reply was not valid JSON "
                f"({exc}). Reply with ONLY the JSON object."
            )
            # re-prompt does not count against backoff sleep
        except Exception as exc:  # API/transport error
            last_exc = exc
            if attempt >= max_retries:
                raise
            sleep(2 ** (attempt - 1))
    assert last_exc is not None
    raise last_exc
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_vlm_call.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/vlm.py tests/test_vlm_call.py
git commit -m "feat: VLM API call with retry and JSON re-prompt"
```

---

### Task 8: Reconciliation — merge VLM edges with geometry

**Files:**
- Create: `src/flowchart_extractor/reconcile.py`
- Test: `tests/test_reconcile.py`

**Interfaces:**
- Consumes: `verify_arrow`, `nearest_node`, `GeoResult` (Task 5); `Result`, `Node`, `Edge`, `Endpoints` (schema).
- Produces:
  - `reconcile(image, result: Result, verify=verify_arrow, near_threshold: float = 40.0) -> Result` — returns a new `Result`. For each edge whose `source`/`target` resolve to known nodes, runs `verify`. Behavior:
    - geometry endpoints snap to the same source & target nodes → `verification="geometry_confirmed"`, `endpoints` set from geometry, `confidence = max(vlm, 0.9)`, `needs_review=False`.
    - geometry endpoints snap to a different node pair → `verification="geometry_conflict"`, `needs_review=True`, `confidence = min(vlm, 0.4)`, keep VLM endpoints.
    - geometry returns `None` (or node missing) → `verification="vlm_only"`, `needs_review = confidence < 0.5`.
  - `verify` is injected so reconciliation is testable without OpenCV.

- [ ] **Step 1: Write the failing test**

Create `tests/test_reconcile.py`:

```python
import numpy as np
from flowchart_extractor.reconcile import reconcile
from flowchart_extractor.schema import Result, Canvas, Node, Edge
from flowchart_extractor.geometry import GeoResult


def _base_result(edge_conf=0.8):
    return Result(
        canvas=Canvas(width=200, height=100, source_image="a.png"),
        nodes=[
            Node(id="a", type="rectangle", bbox=[0, 40, 20, 20]),     # center (10,50)
            Node(id="b", type="rectangle", bbox=[180, 40, 20, 20]),   # center (190,50)
        ],
        edges=[Edge(id="e1", source="a", target="b", confidence=edge_conf)],
    )


def _img():
    return np.zeros((100, 200, 3), dtype=np.uint8)


def test_geometry_confirmed_boosts_confidence():
    # endpoints land inside/near a and b centers
    fake = lambda img, s, t, **k: GeoResult(start=(11, 50), end=(189, 50), straightness=0.95)
    out = reconcile(_img(), _base_result(0.6), verify=fake)
    e = out.edges[0]
    assert e.verification == "geometry_confirmed"
    assert e.confidence >= 0.9
    assert e.needs_review is False
    assert e.endpoints.start == [11, 50]


def test_geometry_conflict_flags_review():
    # both endpoints near node 'a' -> pair != (a,b)
    fake = lambda img, s, t, **k: GeoResult(start=(9, 50), end=(12, 50), straightness=0.9)
    out = reconcile(_img(), _base_result(0.8), verify=fake)
    e = out.edges[0]
    assert e.verification == "geometry_conflict"
    assert e.needs_review is True
    assert e.confidence <= 0.4


def test_vlm_only_when_geometry_none():
    fake = lambda img, s, t, **k: None
    out = reconcile(_img(), _base_result(0.3), verify=fake)
    e = out.edges[0]
    assert e.verification == "vlm_only"
    assert e.needs_review is True   # 0.3 < 0.5


def test_vlm_only_high_confidence_no_review():
    fake = lambda img, s, t, **k: None
    out = reconcile(_img(), _base_result(0.9), verify=fake)
    assert out.edges[0].needs_review is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_reconcile.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.reconcile'`

- [ ] **Step 3: Write minimal implementation**

Create `src/flowchart_extractor/reconcile.py`:

```python
import numpy as np

from .geometry import nearest_node, verify_arrow
from .schema import Edge, Endpoints, Node, Result


def _node_map(nodes: list[Node]) -> dict[str, Node]:
    return {n.id: n for n in nodes}


def reconcile(
    image: np.ndarray,
    result: Result,
    verify=verify_arrow,
    near_threshold: float = 40.0,
) -> Result:
    nodes = result.nodes
    nmap = _node_map(nodes)
    new_edges: list[Edge] = []

    for edge in result.edges:
        e = edge.model_copy(deep=True)
        src = nmap.get(e.source)
        tgt = nmap.get(e.target)

        geo = verify(image, src, tgt) if (src and tgt) else None

        if geo is None:
            e.verification = "vlm_only"
            e.needs_review = e.confidence < 0.5
            new_edges.append(e)
            continue

        near_start, _ = nearest_node(geo.start, nodes)
        near_end, _ = nearest_node(geo.end, nodes)
        matched = {near_start, near_end} == {e.source, e.target}

        if matched:
            e.verification = "geometry_confirmed"
            e.endpoints = Endpoints(
                start=[geo.start[0], geo.start[1]],
                end=[geo.end[0], geo.end[1]],
            )
            e.confidence = max(e.confidence, 0.9)
            e.needs_review = False
        else:
            e.verification = "geometry_conflict"
            e.confidence = min(e.confidence, 0.4)
            e.needs_review = True
        new_edges.append(e)

    return Result(
        canvas=result.canvas,
        nodes=nodes,
        edges=new_edges,
        warnings=list(result.warnings),
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_reconcile.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/reconcile.py tests/test_reconcile.py
git commit -m "feat: reconcile VLM edges with geometry verification"
```

---

### Task 9: Visualization overlay

**Files:**
- Create: `src/flowchart_extractor/visualize.py`
- Test: `tests/test_visualize.py`

**Interfaces:**
- Consumes: `Result` from schema.
- Produces:
  - `render_overlay(image: np.ndarray, result: Result) -> np.ndarray` — returns a copy of `image` with: node bboxes in green with the node id, edge lines (from `endpoints.start` to `.end`) in blue (or orange if `needs_review`), and endpoint dots in red. Edges without endpoints are drawn between node bbox centers. Never mutates the input image.
  - `write_overlay(image: np.ndarray, result: Result, out_dir, stem) -> Path` — writes `<stem>.overlay.png`, returns path.

- [ ] **Step 1: Write the failing test**

Create `tests/test_visualize.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_visualize.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.visualize'`

- [ ] **Step 3: Write minimal implementation**

Create `src/flowchart_extractor/visualize.py`:

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_visualize.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add src/flowchart_extractor/visualize.py tests/test_visualize.py
git commit -m "feat: annotated debug overlay renderer"
```

---

### Task 10: Pipeline + CLI (single + batch)

**Files:**
- Create: `src/flowchart_extractor/pipeline.py`
- Create: `src/flowchart_extractor/cli.py`
- Test: `tests/test_pipeline.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: everything above — `load_image`, `preprocess`, `image_to_base64_png`, `write_json` (io_utils); `extract`, `build_result` (vlm); `reconcile` (reconcile); `write_overlay` (visualize); `Result` (schema).
- Produces:
  - `process_image(path, out_dir, client, model="claude-opus-4-8", overlay=True, extract_fn=extract, reconcile_fn=reconcile) -> Result` — full pipeline for one image; writes JSON (+ overlay unless disabled); appends a warning `"no shapes detected"` when nodes are empty. `extract_fn`/`reconcile_fn` injected for tests.
  - `iter_images(path) -> list[Path]` — one file → `[file]`; a directory → sorted image files (`.png .jpg .jpeg .bmp .webp`).
  - `main()` — the `click` command bound to `flowchart-extract`. Exits non-zero if any processed image produced zero nodes.

- [ ] **Step 1: Write the failing pipeline test**

Create `tests/test_pipeline.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_pipeline.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.pipeline'`

- [ ] **Step 3: Write pipeline implementation**

Create `src/flowchart_extractor/pipeline.py`:

```python
from pathlib import Path

from .io_utils import image_to_base64_png, load_image, preprocess, write_json
from .reconcile import reconcile
from .schema import Result
from .visualize import write_overlay
from .vlm import build_result, extract

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def iter_images(path: str | Path) -> list[Path]:
    path = Path(path)
    if path.is_dir():
        return sorted(p for p in path.iterdir()
                      if p.suffix.lower() in _IMAGE_EXTS)
    return [path]


def process_image(
    path: str | Path,
    out_dir: str | Path,
    client,
    model: str = "claude-opus-4-8",
    overlay: bool = True,
    extract_fn=extract,
    reconcile_fn=reconcile,
) -> Result:
    path = Path(path)
    original = load_image(path)
    h, w = original.shape[:2]
    resized, scale = preprocess(original)
    b64 = image_to_base64_png(resized)

    raw = extract_fn(b64, client, model=model)
    result = build_result(raw, width=w, height=h,
                          source_image=path.name, scale=scale)
    result = reconcile_fn(original, result)

    if not result.nodes:
        result.warnings.append("no shapes detected")

    write_json(result, out_dir, path.stem)
    if overlay:
        write_overlay(original, result, out_dir, path.stem)
    return result
```

- [ ] **Step 4: Run pipeline test to verify it passes**

Run: `python -m pytest tests/test_pipeline.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Write the failing CLI test**

Create `tests/test_cli.py`:

```python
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
```

- [ ] **Step 6: Run CLI test to verify it fails**

Run: `python -m pytest tests/test_cli.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'flowchart_extractor.cli'`

- [ ] **Step 7: Write CLI implementation**

Create `src/flowchart_extractor/cli.py`:

```python
import os
import sys
from pathlib import Path

import click

from .pipeline import iter_images, process_image


def _make_client():
    from anthropic import Anthropic

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise click.ClickException("ANTHROPIC_API_KEY is not set")
    return Anthropic(api_key=key)


@click.command()
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--out", "out_dir", type=click.Path(path_type=Path),
              default=Path("."), help="Output directory.")
@click.option("--no-overlay", is_flag=True, help="Skip the annotated overlay.")
@click.option("--model", default="claude-opus-4-8", help="Vision model id.")
def main(target: Path, out_dir: Path, no_overlay: bool, model: str) -> None:
    """Extract structured JSON from flowchart image(s)."""
    client = _make_client()
    images = iter_images(target)
    if not images:
        raise click.ClickException(f"No images found at {target}")

    had_empty = False
    for img in images:
        result = process_image(img, out_dir, client=client, model=model,
                               overlay=not no_overlay)
        n_nodes, n_edges = len(result.nodes), len(result.edges)
        click.echo(f"{img.name}: {n_nodes} nodes, {n_edges} edges "
                   f"-> {out_dir / (img.stem + '.json')}")
        for w in result.warnings:
            click.echo(f"  warning: {w}", err=True)
        if not result.nodes:
            had_empty = True

    if had_empty:
        sys.exit(2)
```

- [ ] **Step 8: Run CLI test to verify it passes**

Run: `python -m pytest tests/test_cli.py -v`
Expected: PASS (2 passed)

- [ ] **Step 9: Commit**

```bash
git add src/flowchart_extractor/pipeline.py src/flowchart_extractor/cli.py tests/test_pipeline.py tests/test_cli.py
git commit -m "feat: end-to-end pipeline and CLI with single/batch support"
```

---

### Task 11: Golden-set regression test, README, live smoke test

**Files:**
- Create: `tests/golden/synthetic_flowchart.png` (generated by the test setup, not committed as a binary blob — see step 1)
- Create: `tests/test_golden.py`
- Create: `tests/test_live_smoke.py`
- Create: `README.md`

**Interfaces:**
- Consumes: `render_overlay` inputs indirectly; `process_image`, `binary_mask`, full public API.
- Produces: regression coverage + user docs. No new library code.

- [ ] **Step 1: Write the golden regression test (self-generating fixture)**

Create `tests/test_golden.py`:

```python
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
```

- [ ] **Step 2: Run the golden test**

Run: `python -m pytest tests/test_golden.py -v`
Expected: PASS (1 passed). If `verification` is `geometry_conflict`, widen the boxes/shaft gap in `_draw_flowchart` until the shaft endpoints snap to A and B — do not weaken the assertion.

- [ ] **Step 3: Write the live smoke test (skipped by default)**

Create `tests/test_live_smoke.py`:

```python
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
```

- [ ] **Step 4: Run the full suite offline**

Run: `python -m pytest -v`
Expected: all tests PASS; `test_live_extract_returns_nodes` shows SKIPPED.

- [ ] **Step 5: Write the README**

Create `README.md`:

````markdown
# Flowchart Extractor

Turn a flowchart image (hand-drawn photo or digital export) into structured JSON:
shapes as nodes, arrows as directed edges. A Claude vision model does the
perception; a deterministic OpenCV layer verifies and repairs arrow geometry and
flags anything uncertain for review.

## Install

```bash
pip install -e .
```

## Configure

```bash
export ANTHROPIC_API_KEY=sk-...     # PowerShell: $env:ANTHROPIC_API_KEY="sk-..."
```

## Usage

```bash
# single image
flowchart-extract diagram.png --out results/

# a whole folder
flowchart-extract ./diagrams/ --out results/

# skip the annotated overlay
flowchart-extract diagram.png --no-overlay
```

Each image produces `<name>.json` and `<name>.overlay.png`. Edges carry a
`confidence`, a `needs_review` flag, and a `verification` field
(`geometry_confirmed` / `vlm_only` / `geometry_conflict`).

## Test

```bash
python -m pytest              # offline suite
RUN_LIVE=1 python -m pytest   # includes one real API call
```
````

- [ ] **Step 6: Commit**

```bash
git add tests/test_golden.py tests/test_live_smoke.py README.md
git commit -m "test: golden regression + live smoke test; add README"
```

---

## Self-Review (completed during authoring)

- **Spec coverage:** §3 stack → Task 1 pyproject. §4 CLI single/batch/--no-overlay/--model → Task 10. §5 modules: schema→T1, io→T2, geometry→T3-5, vlm→T6-7, reconcile→T8, visualize→T9, cli→T10. §6 data flow → Task 10 `process_image`. §7 JSON schema → Task 1 + Task 6 `build_result`. §8 uncertainty flags → Task 8 reconcile. §9 error handling: API retry/re-prompt→T7, geometry-none→vlm_only→T8, no-shapes warning+non-zero exit→T10, oversized downscale→T2. §10 testing: geometry units→T3-5, schema→T1, vlm/reconcile mocked→T6-8, golden set→T11. All covered.
- **Placeholder scan:** no TBD/TODO; every code step shows full code.
- **Type consistency:** `GeoResult(start,end,straightness)` defined T5, consumed T8; `verify_arrow(image, source, target, margin)` signature consistent T5↔T8 (reconcile calls `verify(image, src, tgt)`); `build_result(raw, width, height, source_image, scale)` defined T6, called T10; `extract(image_b64, client, model=..., max_retries=..., sleep=...)` defined T7, called via `extract_fn(b64, client, model=model)` T10; `process_image(...extract_fn, reconcile_fn)` defined T10, stubbed in T10/T11 tests with matching kwargs.
