"""Neo4j Cypher serialisation of Result / DeckResult.

Produces a .cypher file ready for:
  cypher-shell -f output.cypher
  Neo4j Browser → File > Open

Node labels
-----------
  :Activity    default process steps (task nodes)
  :Decision    diamond shapes that branch the flow
  :Event       terminators (Start/End) and off-page connectors
  :DataObject  documents, databases, systems referenced as artifacts
  :Subprocess  steps that call out another named flow
  :Annotation  side notes / callouts (outside the main flow)
  :Actor       swimlane / department / external party
  :Process     one node per slide
  :Deck        the whole presentation file

Relationships
-------------
  (step)-[:PERFORMED_BY]->(:Actor)
  (a)-[:FLOWS_TO {label, condition}]->(b)
  (d:Decision)-[:BRANCHES_TO {condition}]->(b)   ← for labeled outgoing edges
  (a)-[:PRODUCES]->(:DataObject)                  ← from enriched 'artifact' field
  (e:Event {event_type:'start'})-[:TRIGGERS]->(first_step)
  (step)-[:PART_OF]->(:Process)
  (:Process)-[:CONTINUES_TO {label}]->(:Process)  ← cross-slide off-page links
  (:Process)-[:PART_OF]->(:Deck)
"""

from __future__ import annotations

import datetime
from pathlib import Path

from .schema import DeckResult, Node, Result


# ---------------------------------------------------------------------------
# String helpers
# ---------------------------------------------------------------------------

def _esc(text: str) -> str:
    """Escape a value for use inside a single-quoted Cypher string literal."""
    return (
        text.replace("\\", "\\\\")
            .replace("'", "\\'")
            .replace("\n", " ")
            .replace("\r", "")
    )


def _q(text: str) -> str:
    return f"'{_esc(str(text))}'"


def _b(v: bool) -> str:
    return "true" if v else "false"


# ---------------------------------------------------------------------------
# Node classification
# ---------------------------------------------------------------------------

def _node_label(node: Node) -> str:
    """Map semantic_type / role / shape to Neo4j node label."""
    st = node.semantic_type
    if st == "decision":    return "Decision"
    if st == "terminator":  return "Event"
    if st == "data_object": return "DataObject"
    if st == "subprocess":  return "Subprocess"
    if st == "annotation":  return "Annotation"
    if node.role == "off_page": return "Event"
    # Shape-based fallback when enrichment has not been run
    t = node.type.lower()
    if any(k in t for k in ("diamond", "rhombus")):       return "Decision"
    if any(k in t for k in ("ellipse", "oval", "circle")): return "Event"
    if any(k in t for k in ("cylinder", "can")):           return "DataObject"
    return "Activity"


def _actor_type(lane_name: str) -> str:
    lower = lane_name.lower()
    if any(k in lower for k in ("system", "sap", "erp", "database", "extract")):
        return "system"
    if any(k in lower for k in ("supplier", "vendor", "customer", "client", "external")):
        return "external_party"
    return "department"


def _data_type(name: str) -> str:
    lower = name.lower()
    if any(k in lower for k in ("sap", "system", "erp", "database", "tool", "extract")):
        return "system"
    if any(k in lower for k in ("email", "notification", "message", "alert")):
        return "communication"
    return "document"


def _event_type(node: Node) -> str:
    if node.is_start: return "start"
    if node.is_end:   return "end"
    return "intermediate"


def _node_id(slide_index: int, raw_id: str, prefix: bool) -> str:
    return f"{slide_index}.{raw_id}" if prefix else raw_id


# ---------------------------------------------------------------------------
# MERGE statement builders
# ---------------------------------------------------------------------------

def _merge_activity(label: str, node: Node, nid: str, slide_index: int) -> str:
    # DataObject nodes are deduplicated by name — same system/document referenced
    # across multiple slides or as both a shape and an activity artifact should
    # collapse into one node. Do not include id in the MERGE pattern.
    if label == "DataObject":
        set_parts: list[str] = [f"n.type = {_q(_data_type(node.text))}"]
        if node.lane:    set_parts.append(f"n.performer = {_q(node.lane)}")
        if node.outcome: set_parts.append(f"n.description = {_q(node.outcome)}")
        return (
            f"MERGE (n:DataObject {{name: {_q(node.text)}}})\n"
            f"  ON CREATE SET {', '.join(set_parts)};"
        )

    props: list[str] = [f"id: {_q(nid)}", f"name: {_q(node.text)}"]

    if node.action_verb: props.append(f"action_verb: {_q(node.action_verb)}")
    if node.artifact:    props.append(f"artifact: {_q(node.artifact)}")
    if node.channel:     props.append(f"channel: {_q(node.channel)}")
    if node.outcome:     props.append(f"outcome: {_q(node.outcome)}")
    if node.question:    props.append(f"question: {_q(node.question)}")
    if node.branches:
        br = "[" + ", ".join(_q(b) for b in node.branches) + "]"
        props.append(f"branches: {br}")
    if label == "Event":
        props.append(f"event_type: {_q(_event_type(node))}")
    if node.lane:
        props.append(f"performer: {_q(node.lane)}")
    props += [f"slide: {slide_index}", f"is_start: {_b(node.is_start)}", f"is_end: {_b(node.is_end)}"]

    return f"MERGE (:{label} {{{', '.join(props)}}});"


# ---------------------------------------------------------------------------
# Per-slide Cypher block
# ---------------------------------------------------------------------------

def _slide_cypher(
    slide: Result,
    lines: list[str],
    prefix: bool,
) -> dict[str, str]:
    """Append Cypher for one slide; return {raw_node_id -> neo4j_label}."""
    idx = slide.slide_index
    pid = f"slide_{idx}"

    lines.append(f"\n// ── Slide {idx} {'─' * 55}")
    lines.append(
        f"MERGE (:Process {{id: {_q(pid)}, name: {_q(f'Slide {idx}')}, slide: {idx}}});"
    )

    # Actors from lane nodes
    for n in slide.nodes:
        if n.role == "lane" and n.text:
            at = _actor_type(n.text)
            lines.append(f"MERGE (:Actor {{name: {_q(n.text)}, type: {_q(at)}}});")

    # Process nodes
    lines.append("")
    label_map: dict[str, str] = {}
    id_map: dict[str, str] = {}
    for n in slide.nodes:
        if n.role == "lane":
            continue
        lbl = _node_label(n)
        nid = _node_id(idx, n.id, prefix)
        label_map[n.id] = lbl
        id_map[n.id] = nid
        lines.append(_merge_activity(lbl, n, nid, idx))

    # ── Relationships ────────────────────────────────────────────────────────
    lines.append("")
    lines.append("// Structural relationships")

    for n in slide.nodes:
        if n.role == "lane":
            continue
        lbl = label_map[n.id]
        nid = id_map[n.id]
        # DataObject nodes are matched by name; all others by id
        match_clause = (
            f"MATCH (a:{lbl} {{name: {_q(n.text)}}})"
            if lbl == "DataObject"
            else f"MATCH (a:{lbl} {{id: {_q(nid)}}})"
        )

        # PERFORMED_BY
        if n.lane:
            lines.append(
                f"{match_clause}\n"
                f"MATCH (act:Actor {{name: {_q(n.lane)}}})\n"
                f"MERGE (a)-[:PERFORMED_BY]->(act);"
            )

        # PART_OF slide process
        lines.append(
            f"{match_clause}\n"
            f"MATCH (p:Process {{id: {_q(pid)}}})\n"
            f"MERGE (a)-[:PART_OF]->(p);"
        )

        # PRODUCES DataObject from enriched artifact field
        if n.artifact:
            lines.append(
                f"{match_clause}\n"
                f"MATCH (d:DataObject {{name: {_q(n.artifact)}}})\n"
                f"MERGE (a)-[:PRODUCES]->(d);"
            )

    # Flow edges
    lines.append("")
    lines.append("// Flow edges")

    def _match_node(raw_id: str) -> str:
        lbl = label_map.get(raw_id, "Activity")
        nid = id_map.get(raw_id, "")
        node = next((n for n in slide.nodes if n.id == raw_id), None)
        if lbl == "DataObject" and node:
            return f"({lbl.lower()}:{lbl} {{name: {_q(node.text)}}})"
        return f"({lbl.lower()}:{lbl} {{id: {_q(nid)}}})"

    for e in slide.edges:
        if e.source not in id_map or e.target not in id_map:
            continue
        src_lbl = label_map.get(e.source, "Activity")
        tgt_lbl = label_map.get(e.target, "Activity")

        if src_lbl == "Decision" and e.label:
            rel = f"BRANCHES_TO {{condition: {_q(e.label)}}}"
        elif e.label:
            rel = f"FLOWS_TO {{label: {_q(e.label)}, condition: {_q(e.label)}}}"
        else:
            rel = "FLOWS_TO"

        src_match = _match_node(e.source)
        tgt_match = _match_node(e.target)
        lines.append(
            f"MATCH {src_match}\n"
            f"MATCH {tgt_match}\n"
            f"MERGE ({src_lbl.lower()})-[:{rel}]->({tgt_lbl.lower()});"
        )

    # TRIGGERS: start Events → their immediate targets
    for n in slide.nodes:
        if _node_label(n) == "Event" and n.is_start:
            src_id = id_map.get(n.id)
            if not src_id:
                continue
            for e in slide.edges:
                if e.source != n.id:
                    continue
                tgt_lbl = label_map.get(e.target, "Activity")
                tgt_match = _match_node(e.target)
                if e.target in id_map:
                    lines.append(
                        f"MATCH (ev:Event {{id: {_q(src_id)}}})\n"
                        f"MATCH {tgt_match}\n"
                        f"MERGE (ev)-[:TRIGGERS]->({tgt_lbl.lower()});"
                    )

    return label_map


# ---------------------------------------------------------------------------
# Full deck → Cypher
# ---------------------------------------------------------------------------

def deck_to_cypher(deck: DeckResult) -> str:
    prefix = len(deck.slides) > 1
    lines: list[str] = []
    today = datetime.date.today().isoformat()

    # Header
    lines += [
        f"// FlowchartExtractor → Neo4j Cypher",
        f"// Source : {deck.source_file}  |  {len(deck.slides)} slide(s)",
        f"// Generated : {today}",
        "",
    ]

    # Constraints
    lines.append("// ── Constraints (run once per database) ─────────────────────────────")
    for lbl in ("Activity", "Decision", "Event", "Subprocess", "Annotation"):
        lines.append(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{lbl}) REQUIRE n.id IS UNIQUE;")
    lines.append("CREATE CONSTRAINT IF NOT EXISTS FOR (n:DataObject) REQUIRE n.name IS UNIQUE;")
    lines.append("CREATE CONSTRAINT IF NOT EXISTS FOR (n:Actor)      REQUIRE n.name IS UNIQUE;")
    lines.append("CREATE CONSTRAINT IF NOT EXISTS FOR (n:Process)    REQUIRE n.id   IS UNIQUE;")
    lines.append("CREATE CONSTRAINT IF NOT EXISTS FOR (n:Deck)       REQUIRE n.id   IS UNIQUE;")
    lines.append("")

    # Deck node
    lines.append("// ── Deck ────────────────────────────────────────────────────────────")
    lines.append(
        f"MERGE (:Deck {{id: {_q(deck.source_file)}, "
        f"source_file: {_q(deck.source_file)}, slides: {len(deck.slides)}}});"
    )
    if deck.legend:
        kv = ", ".join(f"{_q(k)}: {_q(v)}" for k, v in deck.legend.items())
        lines.append(
            f"MATCH (d:Deck {{id: {_q(deck.source_file)}}})\n"
            f"SET d.legend = {{{kv}}};"
        )
    if deck.narrative:
        lines.append(
            f"MATCH (d:Deck {{id: {_q(deck.source_file)}}})\n"
            f"SET d.narrative = {_q(deck.narrative)};"
        )

    # DataObject nodes — collect globally so they exist before PRODUCES edges
    lines.append("")
    lines.append("// ── DataObject nodes ─────────────────────────────────────────────────")
    artifacts: set[str] = set()
    for slide in deck.slides:
        for n in slide.nodes:
            if n.role == "lane":
                continue
            if n.semantic_type == "data_object" and n.text:
                artifacts.add(n.text)
            if n.artifact:
                artifacts.add(n.artifact)
    for name in sorted(artifacts):
        lines.append(f"MERGE (:DataObject {{name: {_q(name)}, type: {_q(_data_type(name))}}});")

    # Per-slide blocks
    for slide in deck.slides:
        _slide_cypher(slide, lines, prefix)

    # Cross-slide: Process → Process CONTINUES_TO
    if deck.cross_slide_edges:
        lines.append("\n// ── Cross-slide connections ──────────────────────────────────────")
        for ce in deck.cross_slide_edges:
            lbl_prop = f" {{label: {_q(ce.label)}}}" if ce.label else ""
            lines.append(
                f"MATCH (p1:Process {{id: {_q(f'slide_{ce.from_slide}')}}})\n"
                f"MATCH (p2:Process {{id: {_q(f'slide_{ce.to_slide}')}}})\n"
                f"MERGE (p1)-[:CONTINUES_TO{lbl_prop}]->(p2);"
            )
            # Also link the actual off-page connector nodes
            src_nid = _node_id(ce.from_slide, ce.from_node, prefix)
            tgt_nid = _node_id(ce.to_slide, ce.to_node, prefix)
            lines.append(
                f"MATCH (a {{id: {_q(src_nid)}}})\n"
                f"MATCH (b {{id: {_q(tgt_nid)}}})\n"
                f"MERGE (a)-[:CONTINUES_TO{lbl_prop}]->(b);"
            )

    # Process → Deck PART_OF
    lines.append("\n// ── Process → Deck ───────────────────────────────────────────────────")
    for slide in deck.slides:
        pid = f"slide_{slide.slide_index}"
        lines.append(
            f"MATCH (p:Process {{id: {_q(pid)}}})\n"
            f"MATCH (d:Deck {{id: {_q(deck.source_file)}}})\n"
            f"MERGE (p)-[:PART_OF]->(d);"
        )

    return "\n".join(lines) + "\n"


def result_to_cypher(result: Result, source_file: str = "") -> str:
    """Single-slide Cypher (no slide-index prefix on IDs)."""
    lines: list[str] = [
        f"// FlowchartExtractor → Neo4j Cypher",
        f"// Source : {source_file or result.canvas.source_image}",
        f"// Generated : {datetime.date.today().isoformat()}",
        "",
    ]
    for lbl in ("Activity", "Decision", "Event", "Subprocess", "Annotation"):
        lines.append(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{lbl}) REQUIRE n.id IS UNIQUE;")
    lines.append("CREATE CONSTRAINT IF NOT EXISTS FOR (n:DataObject) REQUIRE n.name IS UNIQUE;")
    lines.append("CREATE CONSTRAINT IF NOT EXISTS FOR (n:Actor)      REQUIRE n.name IS UNIQUE;")
    lines.append("")

    artifacts: set[str] = set()
    for n in result.nodes:
        if n.role != "lane" and n.semantic_type == "data_object" and n.text:
            artifacts.add(n.text)
        if n.artifact:
            artifacts.add(n.artifact)
    for name in sorted(artifacts):
        lines.append(f"MERGE (:DataObject {{name: {_q(name)}, type: {_q(_data_type(name))}}});")

    _slide_cypher(result, lines, prefix=False)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# File writers
# ---------------------------------------------------------------------------

def write_deck_cypher(deck: DeckResult, out_dir: Path, stem: str) -> Path:
    path = Path(out_dir) / f"{stem}_deck.cypher"
    path.write_text(deck_to_cypher(deck), encoding="utf-8")
    return path


def write_slide_cypher(result: Result, out_dir: Path, stem: str,
                       source_file: str = "") -> Path:
    path = Path(out_dir) / f"{stem}.cypher"
    path.write_text(result_to_cypher(result, source_file=source_file), encoding="utf-8")
    return path
