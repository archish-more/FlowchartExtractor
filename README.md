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

# choose a vision model (default: claude-opus-4-8)
flowchart-extract diagram.png --model claude-sonnet-4-5 --out results/
```

Each image produces `<name>.json` and `<name>.overlay.png`. Edges carry a
`confidence`, a `needs_review` flag, and a `verification` field
(`geometry_confirmed` / `vlm_only` / `geometry_conflict`).

## Test

```bash
# bash
python -m pytest              # offline suite
RUN_LIVE=1 python -m pytest   # includes one real API call

# PowerShell
python -m pytest
$env:RUN_LIVE="1"; python -m pytest
```

## Known limitations (v1)

- **Real-image regression fixtures**: accuracy on real hand-drawn photos is
  currently validated only via the optional live test (`RUN_LIVE=1`) and manual
  inspection. There are no committed real-image regression fixtures yet because
  there is no labeled dataset. Add one or more representative images as fixtures
  when a labeled dataset becomes available.

- **Straightness gate**: the geometry layer uses a basic straightness ratio to
  decide whether an arrow shaft is clean enough to confirm a connection. The
  `near_threshold` distance gate is reserved (not yet applied) because a naive
  center-distance gate mishandles large nodes — confirmed-arrow endpoints sit at
  node borders, not centers.


## how to run 

# Live LLM (per-slide passes, ~9 min for 4 slides, $0 via CLI)
flowchart-extract Testing.pptx --out results/testing_live/ --enrich

# Offline (~30 ms, deterministic)
flowchart-extract Testing.pptx --out results/testing_offline/ --enrichment-file enrichment.json


The answer, plainly

The enrichment JSON is produced by the LLM during a live --enrich run. Now that --save-enrichment exists, the full lifecycle is:

Generate it once (LLM does the semantic reasoning)

flowchart-extract Testing.pptx --out results/live/ --enrich --save-enrichment enrichment.json
Takes ~9 min on a 4-slide deck. Runs 4 per-slide LLM calls + 1 narrative call through your claude CLI (no API key). Produces:
- results/live/Testing_deck.json — full enriched deck
- results/live/Testing_slide{1..4}.json — per-slide enriched
- enrichment.json — reusable semantic layer

mermaid generation
flowchart-extract Testing.pptx --out results/live/ --enrich --save-enrichment enrichment.json --mermaid