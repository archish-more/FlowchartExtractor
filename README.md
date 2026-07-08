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
