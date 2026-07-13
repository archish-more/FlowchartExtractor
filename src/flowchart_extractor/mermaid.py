"""Convert Result / DeckResult to Mermaid flowchart markup.

Shape mapping (semantic_type → Mermaid bracket):
  task        →  ["text"]      rectangle (default)
  decision    →  {"text"}      rhombus
  terminator  →  (["text"])    stadium
  data_object →  [("text")]    cylinder
  subprocess  →  [["text"]]    subroutine
  annotation  →  ["text"]      rectangle (annotations styled separately)
  off_page    →  (["text"])    stadium (same as terminator connectors)

Edge styles:
  solid       →  -->
  dashed/dot  →  -.->
  with label  →  -->|"label"|

Swimlanes become Mermaid subgraphs. Multi-slide deck uses nested subgraphs.
"""

from __future__ import annotations

import re
from pathlib import Path

from .schema import DeckResult, Result


# ---------------------------------------------------------------------------
# Shape brackets
# ---------------------------------------------------------------------------

_SHAPES: dict[str, tuple[str, str]] = {
    "decision":    ("{",   "}"),
    "terminator":  ("([",  "])"),
    "off_page":    ("([",  "])"),
    "data_object": ("[(", ")]"),
    "subprocess":  ("[[", "]]"),
}
_DEFAULT_SHAPE = ("[", "]")

# classDef styles applied to node types
_CLASS_DEFS = """\
    classDef decision    fill:#fff3cd,stroke:#856404,color:#212529
    classDef terminator  fill:#d1ecf1,stroke:#0c5460,color:#212529
    classDef data_object fill:#d4edda,stroke:#155724,color:#212529
    classDef subprocess  fill:#e2d9f3,stroke:#6f42c1,color:#212529
    classDef annotation  fill:#f8f9fa,stroke:#adb5bd,color:#6c757d,font-style:italic"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_id(raw: str, prefix: str = "") -> str:
    """Produce a valid Mermaid node identifier (alphanumeric + underscore)."""
    s = re.sub(r"[^A-Za-z0-9]", "_", str(raw))
    if s and s[0].isdigit():
        s = f"n{s}"
    s = s or "node"
    return f"{prefix}{s}"


def _label(text: str, max_len: int = 0) -> str:
    """Sanitize text for a Mermaid node/edge label.

    max_len=0 (default) means no truncation — node labels are never clipped
    because truncation causes distinct nodes to collide on their shared prefix
    (e.g. two 'PO Created…' boxes that differ only at the tail).
    Pass an explicit max_len for edge labels where brevity matters.
    """
    text = text.replace('"', "'").replace("\n", " ").replace("\r", "").strip()
    if max_len and len(text) > max_len:
        text = text[: max_len - 1] + "…"
    return text


def _infer_semantic(shape_type: str) -> str:
    """Guess semantic type from raw DrawingML shape name when unannotated."""
    t = shape_type.lower()
    if any(k in t for k in ("diamond", "rhombus")):
        return "decision"
    if any(k in t for k in ("ellipse", "oval", "circle")):
        return "terminator"
    if any(k in t for k in ("cylinder", "can")):
        return "data_object"
    return ""


def _node_def(mid: str, text: str, semantic_type: str, shape_type: str) -> str:
    """Return the Mermaid node definition (no indentation)."""
    st = semantic_type or _infer_semantic(shape_type)
    open_b, close_b = _SHAPES.get(st, _DEFAULT_SHAPE)
    return f'{mid}{open_b}"{_label(text)}"{close_b}'


def _edge_line(src: str, tgt: str, style: str, label: str, indent: str = "    ") -> str:
    arrow = "-.->" if style in ("dashed", "dotted") else "-->"
    lpart = f'|"{_label(label, 30)}"|' if label else ""
    return f"{indent}{src} {arrow}{lpart} {tgt}"


def _class_assignments(nodes, node_id_map: dict[str, str], indent: str = "    ") -> list[str]:
    """Return `class nodeId semantic_type` lines for styled nodes."""
    lines: list[str] = []
    for n in nodes:
        if n.role == "lane":
            continue
        st = n.semantic_type or _infer_semantic(n.type)
        if st and st != "task":
            mid = node_id_map.get(n.id)
            if mid:
                lines.append(f"{indent}class {mid} {st}")
    return lines


# ---------------------------------------------------------------------------
# Single slide → Mermaid
# ---------------------------------------------------------------------------

def result_to_mermaid(result: Result, direction: str = "LR",
                      id_prefix: str = "") -> str:
    lines: list[str] = [f"flowchart {direction}"]

    node_id_map: dict[str, str] = {
        n.id: _safe_id(n.id, prefix=id_prefix)
        for n in result.nodes if n.role != "lane"
    }

    # Split nodes: flow nodes go into swimlanes; annotations are side-notes.
    by_lane: dict[str, list] = {}
    no_lane: list = []
    annotation_nodes: list = []
    for n in result.nodes:
        if n.role == "lane":
            continue
        if n.role == "annotation":
            annotation_nodes.append(n)
            continue
        if n.lane:
            by_lane.setdefault(n.lane, []).append(n)
        else:
            no_lane.append(n)

    if by_lane:
        for lane_name, nodes in by_lane.items():
            safe_lane = _label(lane_name, 60)
            lines.append(f'    subgraph "{safe_lane}"')
            for n in nodes:
                lines.append(f"        {_node_def(node_id_map[n.id], n.text, n.semantic_type, n.type)}")
            lines.append("    end")
    for n in no_lane:
        lines.append(f"    {_node_def(node_id_map[n.id], n.text, n.semantic_type, n.type)}")

    if result.edges:
        lines.append("")
    for e in result.edges:
        src = node_id_map.get(e.source)
        tgt = node_id_map.get(e.target)
        if src and tgt:
            lines.append(_edge_line(src, tgt, e.style, e.label))

    # Render annotation callouts as isolated nodes (outside lanes) with
    # italic style so they read as side-notes, not process steps.
    if annotation_nodes:
        lines.append("")
        lines.append("    %% annotations / callouts")
        for n in annotation_nodes:
            lines.append(f"    {_node_def(node_id_map[n.id], n.text, 'annotation', n.type)}")
            lines.append(f"    class {node_id_map[n.id]} annotation")

    class_lines = _class_assignments(result.nodes, node_id_map)
    if class_lines:
        lines.append("")
        lines.extend(class_lines)
    lines.append("")
    lines.append(_CLASS_DEFS)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Full deck → single Mermaid (multi-slide with nested subgraphs)
# ---------------------------------------------------------------------------

def deck_to_mermaid(deck: DeckResult, direction: str = "LR") -> str:
    if len(deck.slides) == 1:
        return result_to_mermaid(deck.slides[0], direction=direction)

    lines: list[str] = [f"flowchart {direction}"]

    # Build global node id map: (slide_index, node_id) → mermaid_id
    all_id_map: dict[tuple[int, str], str] = {}
    for slide in deck.slides:
        prefix = f"s{slide.slide_index}_"
        for n in slide.nodes:
            if n.role != "lane":
                all_id_map[(slide.slide_index, n.id)] = _safe_id(n.id, prefix=prefix)

    for slide in deck.slides:
        lines.append(f'    subgraph "Slide {slide.slide_index}"')

        by_lane: dict[str, list] = {}
        no_lane: list = []
        for n in slide.nodes:
            if n.role == "lane":
                continue
            mid = all_id_map[(slide.slide_index, n.id)]
            if n.lane:
                by_lane.setdefault(n.lane, []).append((n, mid))
            else:
                no_lane.append((n, mid))

        if by_lane:
            for lane_name, pairs in by_lane.items():
                safe_lane = _label(lane_name, 60)
                lines.append(f'        subgraph "{safe_lane}"')
                for n, mid in pairs:
                    lines.append(f"            {_node_def(mid, n.text, n.semantic_type, n.type)}")
                lines.append("        end")
        for n, mid in no_lane:
            lines.append(f"        {_node_def(mid, n.text, n.semantic_type, n.type)}")

        lines.append("    end")
        lines.append("")

        # Intra-slide edges (outside the subgraph so cross-lane arrows render)
        for e in slide.edges:
            src = all_id_map.get((slide.slide_index, e.source))
            tgt = all_id_map.get((slide.slide_index, e.target))
            if src and tgt:
                lines.append(_edge_line(src, tgt, e.style, e.label))
        lines.append("")

    # Cross-slide off-page edges
    if deck.cross_slide_edges:
        lines.append("    %% cross-slide connections")
        for ce in deck.cross_slide_edges:
            src = all_id_map.get((ce.from_slide, ce.from_node))
            tgt = all_id_map.get((ce.to_slide, ce.to_node))
            if src and tgt:
                label = ce.label or "continues"
                lines.append(f'    {src} -.->|"{_label(label, 30)}"| {tgt}')
        lines.append("")

    # Class assignments
    all_nodes = [n for slide in deck.slides for n in slide.nodes]
    flat_map = {n.id: all_id_map.get((slide.slide_index, n.id), "")
                for slide in deck.slides for n in slide.nodes}
    class_lines = _class_assignments(all_nodes, flat_map)
    if class_lines:
        lines.extend(class_lines)
        lines.append("")
    lines.append(_CLASS_DEFS)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# File writers
# ---------------------------------------------------------------------------

def write_slide_mermaid(result: Result, out_dir: Path, stem: str,
                        direction: str = "LR") -> Path:
    path = Path(out_dir) / f"{stem}.mmd"
    path.write_text(result_to_mermaid(result, direction=direction), encoding="utf-8")
    return path


def write_deck_mermaid(deck: DeckResult, out_dir: Path, stem: str,
                       direction: str = "LR") -> Path:
    path = Path(out_dir) / f"{stem}_deck.mmd"
    path.write_text(deck_to_mermaid(deck, direction=direction), encoding="utf-8")
    return path
