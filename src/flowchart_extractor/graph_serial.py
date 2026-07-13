"""Nodes-and-edges serialisation of Result / DeckResult.

Produces a compact, graph-library-friendly JSON:

  {
    "nodes": [
      {
        "id":           "1.n1",        // "<slide>.<node_id>" for decks, "n1" for single slide
        "label":        "Send ASN",
        "shape":        "rect",        // raw DrawingML shape
        "semantic_type":"task",        // enriched type (empty if --enrich not used)
        "lane":         "Supplier",
        "slide":        1,
        "is_start":     false,
        "is_end":       false,
        "role":         "step"         // step | annotation | off_page | lane
      }
    ],
    "edges": [
      {
        "id":     "1.e1",
        "source": "1.n1",
        "target": "1.n2",
        "label":  "Yes",
        "style":  "solid",            // solid | dashed | dotted | double
        "slide":  1
      }
    ],
    "cross_slide_edges": [           // off-page connectors linking slides
      {
        "source": "1.off1",
        "target": "2.start1",
        "label":  "continues"
      }
    ],
    "meta": {
      "source_file": "Testing.pptx",
      "slides":      4,
      "legend":      {"ASN": "Advanced Shipping Notice"},
      "narrative":   "1. Process begins with ..."
    }
  }

Compatible with NetworkX (node_link_graph), Cytoscape.js, D3-force,
vis.js, and any tool expecting {nodes, edges} graph data.
"""

from __future__ import annotations

import json
from pathlib import Path

from .schema import DeckResult, Result


def _node_id(slide_index: int, raw_id: str, prefix_slide: bool) -> str:
    return f"{slide_index}.{raw_id}" if prefix_slide else raw_id


def _serialize_result(result: Result, prefix_slide: bool = False) -> dict:
    """Serialize one slide to a {nodes, edges} dict."""
    nodes = []
    for n in result.nodes:
        nodes.append({
            "id":            _node_id(result.slide_index, n.id, prefix_slide),
            "label":         n.text,
            "shape":         n.type,
            "semantic_type": n.semantic_type,
            "lane":          n.lane,
            "slide":         result.slide_index,
            "is_start":      n.is_start,
            "is_end":        n.is_end,
            "role":          n.role,
        })

    edges = []
    for e in result.edges:
        edges.append({
            "id":     _node_id(result.slide_index, e.id, prefix_slide),
            "source": _node_id(result.slide_index, e.source, prefix_slide),
            "target": _node_id(result.slide_index, e.target, prefix_slide),
            "label":  e.label,
            "style":  e.style,
            "slide":  result.slide_index,
        })

    return {"nodes": nodes, "edges": edges}


def result_to_graph(result: Result) -> dict:
    """Single-slide nodes-and-edges dict (no slide prefix on IDs)."""
    data = _serialize_result(result, prefix_slide=False)
    data["meta"] = {
        "source_file": result.canvas.source_image,
        "slides": 1,
        "legend": {},
        "narrative": "",
    }
    return data


def deck_to_graph(deck: DeckResult) -> dict:
    """Full deck nodes-and-edges dict.

    Node and edge IDs are prefixed with slide index (e.g. ``"2.n5"``)
    so they are unique across the combined graph.
    """
    all_nodes: list[dict] = []
    all_edges: list[dict] = []
    prefix = len(deck.slides) > 1  # only prefix when multi-slide

    for slide in deck.slides:
        chunk = _serialize_result(slide, prefix_slide=prefix)
        all_nodes.extend(chunk["nodes"])
        all_edges.extend(chunk["edges"])

    cross: list[dict] = []
    for ce in deck.cross_slide_edges:
        cross.append({
            "source": _node_id(ce.from_slide, ce.from_node, prefix),
            "target": _node_id(ce.to_slide,   ce.to_node,   prefix),
            "label":  ce.label,
        })

    return {
        "nodes": all_nodes,
        "edges": all_edges,
        "cross_slide_edges": cross,
        "meta": {
            "source_file": deck.source_file,
            "slides":      len(deck.slides),
            "legend":      dict(deck.legend),
            "narrative":   deck.narrative,
        },
    }


def write_slide_graph(result: Result, out_dir: Path, stem: str) -> Path:
    path = Path(out_dir) / f"{stem}.graph.json"
    path.write_text(
        json.dumps(result_to_graph(result), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return path


def write_deck_graph(deck: DeckResult, out_dir: Path, stem: str) -> Path:
    path = Path(out_dir) / f"{stem}_deck.graph.json"
    path.write_text(
        json.dumps(deck_to_graph(deck), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return path
