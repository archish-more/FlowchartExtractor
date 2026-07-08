# Flowchart Extractor — Design Spec

**Date:** 2026-07-08
**Status:** Approved (design), pending implementation plan
**Approach:** B — Vision-Language Model extraction + deterministic geometric verification

---

## 1. Purpose

Turn a flowchart image — hand-drawn/whiteboard photo **or** clean digital export (Visio,
draw.io, Lucidchart, PowerPoint) — into structured, machine-readable JSON:

- **Nodes** = shapes (rectangle, diamond, circle, pentagon, …) with position, text, color, confidence
- **Edges** = arrows as directed connections with style, label, endpoints, confidence
- **Canvas** = global metadata

Primary success criterion: **accuracy**. The tool must be honest about uncertainty rather than
silently guessing.

## 2. Why this approach (context)

The reference article (Wasif Ullah, "How I Built a Computer Vision Pipeline…") builds four
subsystems: RF-DETR object detector (17 classes), PaddleOCR, a geometric spatial-mapping engine,
and a ResNet orientation fallback. That stack was chosen for a *fully offline* deployment and as a
CV-engineering exercise.

Our constraints differ:
- **No labeled training dataset** (RF-DETR to 0.82 mAP needs thousands of annotated diagrams).
- **Cloud API is allowed.**
- **Accuracy is the top priority.**

Under these constraints, a vision-language model going image → structured JSON directly is the
higher-accuracy path with no training. But the article's genuinely valuable insight — its
**deterministic geometric reasoning** for arrow endpoints and connection pairing — needs no data and
covers the VLM's weakest area (arrow endpoints in dense/overlapping diagrams). So we keep that layer
and drop the parts that require a dataset.

### Article subsystem → our design

| Article subsystem | Our design |
|---|---|
| RF-DETR detector (needs dataset) | **VLM** detects shapes/arrows/arrowheads — no training |
| PaddleOCR + overlap flagging | **VLM** reads labels in the same pass |
| Geometric spatial mapping | **Kept, deterministic OpenCV** — the article's real insight |
| ResNet orientation fallback | **VLM arrowhead reasoning** + geometry direction check |

## 3. Stack

- Python 3.11
- `anthropic` — Claude vision (`claude-opus-4-8`), API key via `ANTHROPIC_API_KEY`
- `opencv-python`, `numpy` — geometric verification
- `pydantic` — schema definition + validation
- `click` — CLI
- `pytest` — tests
- Location: `C:\Users\archish.more\Documents\FlowchartExtractor` (standalone, outside existing project dirs)

## 4. Interface

CLI, single image or batch folder:

```
flowchart-extract IMAGE_OR_FOLDER [--out DIR] [--no-overlay] [--model MODEL]
```

- Single image → `<name>.json` + `<name>.overlay.png`
- Folder → same pair per image in the folder
- Always emits an **annotated debug overlay** (boxes, endpoints, edges drawn on the image) unless
  `--no-overlay`.

## 5. Modules

Each module is small, single-purpose, and independently testable.

- `cli.py` — argument parsing, single/batch orchestration
- `vlm.py` — build prompt + JSON schema instructions, call Claude vision, parse & repair the JSON
  response
- `geometry.py` — the article's core, deterministic:
  - crop each arrow by bbox → adaptive binary mask
  - morphological closing + dilation to bridge gaps in dashed/dotted arrows
  - contour extraction with area / perimeter-to-area filtering
  - **farthest-point contour analysis** → two most-distant points = endpoints
  - **straightness score** (Euclidean distance ÷ skeleton path length) to disambiguate overlapping
    arrows and pick the correct shape pairing
  - snap endpoints to nearest shape bbox
- `reconcile.py` — merge VLM edges with geometry findings; set confidence and `needs_review`
- `schema.py` — pydantic models (Node, Edge, Canvas, Result) + validation
- `visualize.py` — render the annotated overlay
- `io.py` — load images, write JSON + overlay, coordinate rescaling

## 6. Data flow

```
image → preprocess (downscale if huge, record scale factor)
      → VLM extract (nodes + edges + labels + styles + colors + bboxes + confidence)
      → geometry verify each arrow (endpoints, which shapes it touches)
      → reconcile (agree → boost confidence; disagree → geometry repairs endpoint + flag needs_review)
      → schema validate
      → write <name>.json + <name>.overlay.png
```

## 7. Output JSON schema

```json
{
  "canvas": {
    "width": 0, "height": 0,
    "source_image": "x.png",
    "diagram_type": "hand_drawn | digital"
  },
  "nodes": [
    {
      "id": "n1",
      "type": "rectangle | diamond | circle | pentagon | ...",
      "bbox": [0, 0, 0, 0],
      "text": "Start",
      "color": "#1f77b4",
      "confidence": 0.0
    }
  ],
  "edges": [
    {
      "id": "e1",
      "source": "n1",
      "target": "n2",
      "style": "solid | dashed | dotted | double",
      "label": "yes",
      "directed": true,
      "endpoints": { "start": [0, 0], "end": [0, 0] },
      "confidence": 0.0,
      "needs_review": false,
      "verification": "geometry_confirmed | vlm_only | geometry_conflict"
    }
  ],
  "warnings": []
}
```

## 8. Uncertainty handling

Low-confidence extractions are **flagged, not dropped**. Every node and edge carries a `confidence`
score; edges carry `needs_review` and a `verification` field recording whether geometry confirmed,
conflicted with, or was absent for the VLM's answer. The tool always produces output and keeps going.

## 9. Error handling

- API failure → exponential-backoff retry (3×)
- Malformed VLM JSON → one re-prompt including the parse error; then fail with a clear message
- Geometry fails on an arrow → keep VLM endpoints, mark `needs_review`, `verification: "vlm_only"`
- No shapes detected → emit empty result + warning, exit non-zero
- Oversized image → downscale, record scale factor so coordinates map back to original resolution

## 10. Testing

- **Geometry unit tests** — synthetic arrows (straight, curved, dashed, overlapping) with known
  endpoints; no API required
- **Schema tests** — valid/invalid payload validation
- **VLM / reconcile tests** — mocked API responses drive reconcile logic; one optional live
  integration test behind a flag
- **Golden set** — 3–5 sample images (mix of hand-drawn + digital) with expected JSON committed as
  regression fixtures

## 11. Explicitly out of scope (v1)

- Training any model (RF-DETR, ResNet) — deferred; only revisit if fully-offline operation becomes a
  hard requirement
- Web UI — CLI only for v1
- PaddleOCR / local OCR — the VLM handles text
- Color K-Means clustering as a separate stage — VLM reports color; revisit only if disambiguation
  needs it
