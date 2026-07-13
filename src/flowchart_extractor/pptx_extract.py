"""Extract graph structure directly from a .pptx file.

PowerPoint stores every shape's position, size, and (crucially) every connector's
source/target node IDs as native XML. Parsing that XML is ~1000x faster and
cheaper than any vision model and gives perfect structural accuracy.

Beyond the raw structural read, this module adds:
  - swimlane detection with per-node ``lane`` membership
  - off-page connector detection + cross-slide linking (deck-level graph)
  - annotation vs. process-step classification
  - decision-branch label binding (Yes/No text attached to diamond outgoing edges)
  - source_verified flag: True when source/target came from PowerPoint's own
    connector glue points, False when we had to infer from nearest endpoint
"""

from __future__ import annotations

import re
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from .schema import (
    Canvas,
    CrossSlideEdge,
    DeckResult,
    Edge,
    Endpoints,
    Node,
    Result,
)

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
EMU_PER_PX = 9525  # 914400 EMU/inch @ 96 dpi

_DECISION_PRESETS = {"diamond", "flowChartDecision"}
_OFF_PAGE_PRESETS = {
    "flowChartOffpageConnector",
    "flowChartConnector",  # circle used as on-page connector marker
}
_OFF_PAGE_TEXT_RE = re.compile(r"^[A-Za-z0-9]{1,2}$")


def _px(emu: int | str | None) -> float:
    if emu is None:
        return 0.0
    return int(emu) / EMU_PER_PX


@dataclass(frozen=True)
class _Frame:
    """Nested-group coordinate transform: slide = a*local + b."""
    ax: float = 1.0
    ay: float = 1.0
    bx: float = 0.0
    by: float = 0.0

    def apply(self, x: float, y: float) -> tuple[float, float]:
        return self.ax * x + self.bx, self.ay * y + self.by

    def scale(self, w: float, h: float) -> tuple[float, float]:
        return self.ax * w, self.ay * h


def _read_xfrm(elem: ET.Element, path: str):
    xfrm = elem.find(path, NS)
    if xfrm is None:
        return None
    off = xfrm.find("a:off", NS)
    ext = xfrm.find("a:ext", NS)
    if off is None or ext is None:
        return None
    return (
        _px(off.get("x")), _px(off.get("y")),
        _px(ext.get("cx")), _px(ext.get("cy")),
        xfrm.get("flipH") == "1", xfrm.get("flipV") == "1",
    )


def _group_frame(grp: ET.Element, parent: _Frame) -> _Frame:
    xfrm = grp.find("p:grpSpPr/a:xfrm", NS)
    if xfrm is None:
        return parent
    off = xfrm.find("a:off", NS)
    ext = xfrm.find("a:ext", NS)
    chOff = xfrm.find("a:chOff", NS)
    chExt = xfrm.find("a:chExt", NS)
    if off is None or ext is None:
        return parent
    ox, oy = _px(off.get("x")), _px(off.get("y"))
    cx, cy = _px(ext.get("cx")), _px(ext.get("cy"))
    if chOff is not None and chExt is not None:
        cox, coy = _px(chOff.get("x")), _px(chOff.get("y"))
        ccx, ccy = _px(chExt.get("cx")), _px(chExt.get("cy"))
    else:
        cox = coy = 0.0
        ccx, ccy = cx, cy
    sx = cx / ccx if ccx else 1.0
    sy = cy / ccy if ccy else 1.0
    return _Frame(
        ax=parent.ax * sx,
        ay=parent.ay * sy,
        bx=parent.ax * (ox - cox * sx) + parent.bx,
        by=parent.ay * (oy - coy * sy) + parent.by,
    )


def _text_of(sp: ET.Element) -> str:
    lines: list[str] = []
    for para in sp.findall(".//a:p", NS):
        runs = [t.text or "" for t in para.findall(".//a:t", NS)]
        text = "".join(runs).strip()
        if text:
            lines.append(text)
    return "\n".join(lines)


def _prst(sp: ET.Element) -> str:
    prst = sp.find("p:spPr/a:prstGeom", NS)
    return prst.get("prst", "unknown") if prst is not None else "unknown"


def _line_style(elem: ET.Element) -> str:
    dash = elem.find("p:spPr/a:ln/a:prstDash", NS)
    if dash is None:
        return "solid"
    val = dash.get("val", "solid")
    if val == "solid":
        return "solid"
    if "dot" in val:
        return "dotted"
    return "dashed"


def _has_arrow(cxn: ET.Element) -> bool:
    for tag in ("a:tailEnd", "a:headEnd"):
        end = cxn.find(f"p:spPr/a:ln/{tag}", NS)
        if end is not None and end.get("type") not in (None, "none"):
            return True
    return False


def _classify_connector(prst: str) -> str:
    if prst == "line" or prst.startswith("straightConnector"):
        return "straight"
    if prst.startswith("bentConnector"):
        return "orthogonal"
    if prst.startswith("curvedConnector"):
        return "curved"
    return "unknown"


def _fill_color(sp: ET.Element) -> str:
    c = sp.find("p:spPr/a:solidFill/a:srgbClr", NS)
    if c is not None and c.get("val"):
        return f"#{c.get('val').lower()}"
    return ""


def _center(bbox: list[float]) -> tuple[float, float]:
    x, y, w, h = bbox
    return x + w / 2, y + h / 2


def _contains(outer: list[float], point: tuple[float, float]) -> bool:
    x, y, w, h = outer
    px, py = point
    return x <= px <= x + w and y <= py <= y + h


def _area(bbox: list[float]) -> float:
    return bbox[2] * bbox[3]


def _nearest_id(point: tuple[float, float], nodes: list[Node],
                exclude_roles: set[str] = frozenset({"lane"})) -> str:
    best_id = ""
    best_d = float("inf")
    px, py = point
    for n in nodes:
        if n.role in exclude_roles:
            continue
        cx, cy = _center(n.bbox)
        d = (px - cx) ** 2 + (py - cy) ** 2
        if d < best_d:
            best_d = d
            best_id = n.id
    return best_id


def _walk(container: ET.Element, frame: _Frame,
          nodes: list[Node],
          connectors: list[tuple[ET.Element, _Frame]]) -> None:
    for child in container:
        tag = child.tag
        if tag.endswith("}grpSp"):
            _walk(child, _group_frame(child, frame), nodes, connectors)
            continue
        if tag.endswith("}sp"):
            xfrm = _read_xfrm(child, "p:spPr/a:xfrm")
            if xfrm is None:
                continue
            lx, ly, lw, lh, _, _ = xfrm
            sx, sy = frame.apply(lx, ly)
            sw, sh = frame.scale(lw, lh)
            if sw <= 1 or sh <= 1:
                continue
            cNvPr = child.find("p:nvSpPr/p:cNvPr", NS)
            if cNvPr is None:
                continue
            nodes.append(Node(
                id=cNvPr.get("id", ""),
                type=_prst(child),
                bbox=[sx, sy, sw, sh],
                text=_text_of(child),
                color=_fill_color(child),
                confidence=1.0,
            ))
            continue
        if tag.endswith("}cxnSp"):
            connectors.append((child, frame))


def _detect_explicit_lanes(nodes: list[Node],
                           canvas_w: float, canvas_h: float) -> bool:
    """Detect swimlanes drawn as one large background rectangle per lane.

    Returns True if any lane was found.
    """
    lane_candidates: list[Node] = []
    for n in nodes:
        if n.type != "rect":
            continue
        w, h = n.bbox[2], n.bbox[3]
        wide = w >= 0.4 * canvas_w and h <= 0.5 * canvas_h
        tall = h >= 0.4 * canvas_h and w <= 0.5 * canvas_w
        if not (wide or tall):
            continue
        contained = sum(
            1 for other in nodes
            if other.id != n.id and _contains(n.bbox, _center(other.bbox))
        )
        if contained >= 2:
            lane_candidates.append(n)

    if not lane_candidates:
        return False

    lane_ids = {n.id for n in lane_candidates}
    for n in nodes:
        if n.id in lane_ids:
            n.role = "lane"
            continue
        cx, cy = _center(n.bbox)
        best: Node | None = None
        for lane in lane_candidates:
            if _contains(lane.bbox, (cx, cy)):
                if best is None or _area(lane.bbox) < _area(best.bbox):
                    best = lane
        if best is not None and best.text:
            n.lane = best.text
    return True


def _find_implicit_lane_headers(nodes: list[Node],
                                canvas_w: float, canvas_h: float
                                ) -> tuple[list[Node], str]:
    """Find a column (or row) of small header rectangles that define lanes.

    Returns (headers_sorted, orientation) where orientation is 'horizontal'
    (headers stacked on the left → horizontal lanes) or 'vertical' (headers
    across the top → vertical lanes). Empty list if none found.
    """
    def build(candidates: list[Node], axis: str) -> list[Node]:
        if len(candidates) < 3:
            return []
        # Group by the alignment edge closest to the drawing area:
        # - horizontal lanes: headers on the left, aligned by their RIGHT edge
        # - vertical lanes: headers on the top, aligned by their BOTTOM edge
        if axis == "horizontal":
            key = lambda n: round((n.bbox[0] + n.bbox[2]) / 8) * 8
        else:
            key = lambda n: round((n.bbox[1] + n.bbox[3]) / 8) * 8
        bins = Counter(key(n) for n in candidates)
        best_edge, count = bins.most_common(1)[0]
        if count < 3:
            return []
        column = [n for n in candidates if abs(key(n) - best_edge) <= 12]
        column.sort(key=lambda n: n.bbox[1] if axis == "horizontal" else n.bbox[0])
        # Dedupe near-duplicate overlapping headers, keeping the larger.
        filtered: list[Node] = []
        for h in column:
            replaced = False
            for i, f in enumerate(filtered):
                if axis == "horizontal":
                    top = max(h.bbox[1], f.bbox[1])
                    bot = min(h.bbox[1] + h.bbox[3], f.bbox[1] + f.bbox[3])
                    overlap = max(0.0, bot - top)
                    ref = min(h.bbox[3], f.bbox[3])
                else:
                    top = max(h.bbox[0], f.bbox[0])
                    bot = min(h.bbox[0] + h.bbox[2], f.bbox[0] + f.bbox[2])
                    overlap = max(0.0, bot - top)
                    ref = min(h.bbox[2], f.bbox[2])
                if overlap > 0.5 * ref:
                    if (h.bbox[3] if axis == "horizontal" else h.bbox[2]) > \
                       (f.bbox[3] if axis == "horizontal" else f.bbox[2]):
                        filtered[i] = h
                    replaced = True
                    break
            if not replaced:
                filtered.append(h)
        return filtered if len(filtered) >= 3 else []

    horiz_cands: list[Node] = []
    vert_cands: list[Node] = []
    for n in nodes:
        if n.type != "rect" or n.role != "step" or not n.text:
            continue
        x, y, w, h = n.bbox
        if w < 15 or h < 15:
            continue
        # Horizontal-lane header: small, near the LEFT edge of the canvas.
        if (x < canvas_w * 0.25 and w < canvas_w * 0.20
                and h < canvas_h * 0.30):
            horiz_cands.append(n)
        # Vertical-lane header: small, near the TOP edge.
        if (y < canvas_h * 0.25 and h < canvas_h * 0.20
                and w < canvas_w * 0.30):
            vert_cands.append(n)

    horiz = build(horiz_cands, "horizontal")
    vert = build(vert_cands, "vertical")
    if len(horiz) >= len(vert):
        return (horiz, "horizontal") if horiz else ([], "horizontal")
    return (vert, "vertical")


def _assign_implicit_lanes(nodes: list[Node], headers: list[Node],
                           orientation: str,
                           canvas_w: float, canvas_h: float) -> None:
    header_ids = {h.id for h in headers}
    for h in headers:
        h.role = "lane"

    if orientation == "horizontal":
        ranges: list[tuple[float, float, str]] = []
        for i, h in enumerate(headers):
            y0 = h.bbox[1]
            y1 = headers[i + 1].bbox[1] if i + 1 < len(headers) else canvas_h
            if y1 <= y0:
                continue
            ranges.append((y0, y1, h.text))
        header_right = max(h.bbox[0] + h.bbox[2] for h in headers)
        for n in nodes:
            if n.id in header_ids or n.role == "lane":
                continue
            cx, cy = _center(n.bbox)
            if cx < header_right:
                continue
            for y0, y1, lane_name in ranges:
                if y0 <= cy < y1:
                    n.lane = lane_name
                    break
    else:
        ranges = []
        for i, h in enumerate(headers):
            x0 = h.bbox[0]
            x1 = headers[i + 1].bbox[0] if i + 1 < len(headers) else canvas_w
            if x1 <= x0:
                continue
            ranges.append((x0, x1, h.text))
        header_bottom = max(h.bbox[1] + h.bbox[3] for h in headers)
        for n in nodes:
            if n.id in header_ids or n.role == "lane":
                continue
            cx, cy = _center(n.bbox)
            if cy < header_bottom:
                continue
            for x0, x1, lane_name in ranges:
                if x0 <= cx < x1:
                    n.lane = lane_name
                    break


def _detect_lanes(nodes: list[Node], canvas_w: float, canvas_h: float) -> None:
    """Detect swimlanes (explicit background rectangles or implicit headers)."""
    if _detect_explicit_lanes(nodes, canvas_w, canvas_h):
        return
    headers, orientation = _find_implicit_lane_headers(nodes, canvas_w, canvas_h)
    if headers:
        _assign_implicit_lanes(nodes, headers, orientation, canvas_w, canvas_h)


_START_TEXTS = {"start", "begin", "begins", "initiate", "initiated"}
_END_TEXTS = {"end", "ends", "finish", "finished", "stop", "complete", "completed", "done"}


def _detect_terminators(nodes: list[Node]) -> None:
    """Ellipse-shaped nodes labeled Start/End are terminators — set deterministically.

    LLM enrichment can override or extend this; but the deterministic pass
    catches the obvious cases so per-slide JSON is correct even without --enrich.
    """
    for n in nodes:
        if n.role != "step":
            continue
        if n.type not in ("ellipse", "roundRect"):
            continue
        t = n.text.strip().lower()
        if t in _START_TEXTS:
            n.semantic_type = "terminator"
            n.is_start = True
        elif t in _END_TEXTS:
            n.semantic_type = "terminator"
            n.is_end = True


def _is_decorative_divider(endpoints: Endpoints | None,
                           canvas_w: float, canvas_h: float,
                           directed: bool) -> bool:
    """Detect swimlane-divider connectors that PowerPoint stores as `<p:cxnSp>`
    but that are visually horizontal/vertical rules, not flow edges.

    Signature: undirected, spans >60% of one canvas dimension, near-zero span
    on the perpendicular axis (i.e., a straight ruler line).
    """
    if endpoints is None or directed:
        return False
    dx = abs(endpoints.end[0] - endpoints.start[0])
    dy = abs(endpoints.end[1] - endpoints.start[1])
    if dx > 0.6 * canvas_w and dy < 25:
        return True
    if dy > 0.6 * canvas_h and dx < 25:
        return True
    return False


def _detect_off_page_connectors(nodes: list[Node]) -> None:
    """Flag small circle/ellipse shapes with 1–2 char labels as off-page markers."""
    for n in nodes:
        if n.role != "step":
            continue
        if n.type in _OFF_PAGE_PRESETS:
            if _OFF_PAGE_TEXT_RE.match(n.text.strip()):
                n.role = "off_page"
            continue
        # heuristic fallback: ellipse/circle with tiny footprint and 1–2 char text
        if n.type in ("ellipse", "roundRect"):
            w, h = n.bbox[2], n.bbox[3]
            if w > 0 and h > 0 and 0.7 <= w / h <= 1.4 and w < 60 and h < 60:
                if _OFF_PAGE_TEXT_RE.match(n.text.strip()):
                    n.role = "off_page"


def _mark_annotations(nodes: list[Node], edges: list[Edge]) -> None:
    """Text-bearing nodes with no incident edges (and not lanes/off-page) are callouts."""
    touched: set[str] = set()
    for e in edges:
        touched.add(e.source)
        touched.add(e.target)
    for n in nodes:
        if n.role != "step":
            continue
        if n.id in touched:
            continue
        if not n.text:
            continue
        n.role = "annotation"


_EDGE_LABEL_HINTS = {
    "yes", "no", "y", "n", "true", "false", "if", "else", "elif",
    "ok", "cancel", "abort", "pass", "fail", "auto", "manual", "retry",
    "approved", "rejected", "accept", "reject", "success", "error",
}
_ENTITY_ENDINGS = {
    "order", "request", "form", "sheet", "notification", "master",
    "document", "report", "record", "invoice", "receipt", "list",
    "table", "ticket", "letter", "certificate", "checklist", "plan",
    "email", "memo",
}


def _looks_like_label(text: str) -> bool:
    """Short, few-word text — branch labels look like this; annotations don't.

    Reject text ending with an entity/document name ("Purchase Order",
    "Freight Request") — those are data objects, not edge labels.
    """
    t = text.strip()
    if not t or len(t) > 25:
        return False
    words = t.split()
    if len(words) > 4:
        return False
    lowered = [w.lower().rstrip(".,;:") for w in words]
    if any(w in _EDGE_LABEL_HINTS for w in lowered):
        return True
    if lowered and lowered[-1] in _ENTITY_ENDINGS:
        return False
    return len(t) <= 15


def _closest_on_segment(px: float, py: float,
                        x1: float, y1: float,
                        x2: float, y2: float) -> tuple[float, float, float]:
    """Return (closest_x, closest_y, dist2) from point to segment."""
    dx, dy = x2 - x1, y2 - y1
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        cx, cy = x1, y1
    else:
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len_sq))
        cx, cy = x1 + t * dx, y1 + t * dy
    return cx, cy, (px - cx) ** 2 + (py - cy) ** 2


def _attach_edge_labels(nodes: list[Node], edges: list[Edge]) -> None:
    """Attach short floating text shapes as edge labels.

    Only *short* text-only shapes (looks-like-a-label per _looks_like_label)
    that sit close to an edge's polyline (closest-point-on-segment distance)
    are attached. Longer callouts stay as nodes → marked as annotations later.
    """
    node_by_id = {n.id: n for n in nodes}
    referenced = {e.source for e in edges} | {e.target for e in edges}
    candidates = [
        n for n in nodes
        if n.role == "step" and _looks_like_label(n.text) and n.id not in referenced
        and n.type in ("rect", "unknown", "textBox")
    ]
    if not candidates:
        return

    # Score each (edge, candidate) pair by two metrics:
    #   primary  — perpendicular distance to the edge segment
    #   secondary — distance to the edge midpoint
    # Using the midpoint as a tiebreaker ensures that short decision-branch
    # labels (Yes/No) attach to the edge whose midpoint is nearest rather
    # than to a long edge whose larger proximity radius swallows the label.
    import math as _math

    # Build (score, label_node_id, edge_index) triples for all valid pairs.
    scored: list[tuple[float, float, str, int]] = []
    for ei, e in enumerate(edges):
        if e.endpoints is None:
            continue
        x1, y1 = e.endpoints.start
        x2, y2 = e.endpoints.end
        edge_len_sq = (x2 - x1) ** 2 + (y2 - y1) ** 2
        max_d2 = max(400.0, 0.15 * 0.15 * edge_len_sq)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        for n in candidates:
            cx, cy = _center(n.bbox)
            _, _, d_seg = _closest_on_segment(cx, cy, x1, y1, x2, y2)
            if d_seg < max_d2:
                d_mid = (cx - mx) ** 2 + (cy - my) ** 2
                scored.append((d_seg, d_mid, n.id, ei))

    # Greedily assign by ascending primary distance, then midpoint distance.
    scored.sort(key=lambda t: (t[0], t[1]))
    used: set[str] = set()
    assigned_edges: set[int] = set()
    for d_seg, d_mid, node_id, ei in scored:
        if node_id in used or ei in assigned_edges:
            continue
        edges[ei].label = node_by_id[node_id].text
        used.add(node_id)
        assigned_edges.add(ei)

    if used:
        nodes[:] = [n for n in nodes if n.id not in used]


def parse_slide_xml(xml_bytes: bytes, source_name: str,
                    canvas_w: float, canvas_h: float,
                    slide_index: int = 1) -> Result:
    root = ET.fromstring(xml_bytes)
    spTree = root.find(".//p:spTree", NS)
    if spTree is None:
        return Result(
            canvas=Canvas(width=int(canvas_w), height=int(canvas_h),
                          source_image=source_name, diagram_type="digital"),
            nodes=[], edges=[], slide_index=slide_index,
        )

    nodes: list[Node] = []
    connectors: list[tuple[ET.Element, _Frame]] = []
    _walk(spTree, _Frame(), nodes, connectors)

    _detect_lanes(nodes, canvas_w, canvas_h)
    _detect_off_page_connectors(nodes)
    _detect_terminators(nodes)

    edges: list[Edge] = []
    warnings: list[str] = []
    for cxn, frame in connectors:
        cNvPr = cxn.find("p:nvCxnSpPr/p:cNvPr", NS)
        if cNvPr is None:
            continue
        edge_id = cNvPr.get("id", "")

        source_id = target_id = ""
        source_verified = False
        cNvCxn = cxn.find("p:nvCxnSpPr/p:cNvCxnSpPr", NS)
        if cNvCxn is not None:
            st = cNvCxn.find("a:stCxn", NS)
            en = cNvCxn.find("a:endCxn", NS)
            if st is not None:
                source_id = st.get("id", "")
            if en is not None:
                target_id = en.get("id", "")
            if source_id and target_id:
                source_verified = True

        endpoints = None
        xfrm = _read_xfrm(cxn, "p:spPr/a:xfrm")
        if xfrm is not None:
            lx, ly, lw, lh, flip_h, flip_v = xfrm
            sx0, sy0 = frame.apply(lx, ly)
            sw, sh = frame.scale(lw, lh)
            sx, ex = (sx0 + sw, sx0) if flip_h else (sx0, sx0 + sw)
            sy, ey = (sy0 + sh, sy0) if flip_v else (sy0, sy0 + sh)
            endpoints = Endpoints(start=[sx, sy], end=[ex, ey])

        directed = _has_arrow(cxn)
        if _is_decorative_divider(endpoints, canvas_w, canvas_h, directed):
            continue

        if (not source_id or not target_id) and endpoints is not None:
            if not source_id:
                source_id = _nearest_id(
                    (endpoints.start[0], endpoints.start[1]), nodes
                )
            if not target_id:
                target_id = _nearest_id(
                    (endpoints.end[0], endpoints.end[1]), nodes
                )
            source_verified = False

        if not source_id or not target_id:
            warnings.append(f"connector {edge_id}: could not resolve endpoints")
            continue

        edges.append(Edge(
            id=edge_id,
            source=source_id,
            target=target_id,
            style=_line_style(cxn),
            label="",
            directed=directed,
            endpoints=endpoints,
            confidence=1.0 if source_verified else 0.7,
            verification="geometry_confirmed",
            connector_type=_classify_connector(_prst(cxn)),
            source_verified=source_verified,
        ))

    # Remove duplicate (source, target) pairs that arise when both a
    # glue-point connector and a nearest-node fallback resolve to the same pair.
    # Keep the higher-confidence edge (source_verified wins over nearest-node).
    seen_pairs: dict[tuple[str, str], int] = {}
    deduped: list[Edge] = []
    for e in edges:
        key = (e.source, e.target)
        if key in seen_pairs:
            existing = deduped[seen_pairs[key]]
            if e.confidence > existing.confidence:
                deduped[seen_pairs[key]] = e
        else:
            seen_pairs[key] = len(deduped)
            deduped.append(e)
    edges = deduped

    _attach_edge_labels(nodes, edges)
    _mark_annotations(nodes, edges)

    return Result(
        canvas=Canvas(
            width=int(canvas_w), height=int(canvas_h),
            source_image=source_name, diagram_type="digital",
        ),
        nodes=nodes, edges=edges, warnings=warnings,
        slide_index=slide_index,
    )


def _slide_size(pres_xml: bytes) -> tuple[float, float]:
    root = ET.fromstring(pres_xml)
    sldSz = root.find("p:sldSz", NS)
    if sldSz is None:
        return 960.0, 720.0
    return _px(sldSz.get("cx", "9144000")), _px(sldSz.get("cy", "6858000"))


def _link_off_page_across_slides(slides: list[Result]) -> list[CrossSlideEdge]:
    """Match off-page connectors with matching text across slides.

    An off-page connector with incoming edges on slide A and the same-labeled
    connector with outgoing edges on slide B implies a directed cross-slide edge.
    """
    # For each slide: label -> list of (node_id, in_edges, out_edges)
    per_slide: list[dict[str, list[tuple[str, int, int]]]] = []
    for r in slides:
        by_label: dict[str, list[tuple[str, int, int]]] = {}
        in_deg = {n.id: 0 for n in r.nodes}
        out_deg = {n.id: 0 for n in r.nodes}
        for e in r.edges:
            if e.source in out_deg:
                out_deg[e.source] += 1
            if e.target in in_deg:
                in_deg[e.target] += 1
        for n in r.nodes:
            if n.role != "off_page":
                continue
            label = n.text.strip().upper()
            if not label:
                continue
            by_label.setdefault(label, []).append(
                (n.id, in_deg.get(n.id, 0), out_deg.get(n.id, 0))
            )
        per_slide.append(by_label)

    edges: list[CrossSlideEdge] = []
    all_labels: set[str] = set()
    for by_label in per_slide:
        all_labels.update(by_label.keys())

    for label in all_labels:
        # gather (slide_idx, node_id, in_deg, out_deg) tuples
        occurrences: list[tuple[int, str, int, int]] = []
        for idx, by_label in enumerate(per_slide, start=1):
            for node_id, in_d, out_d in by_label.get(label, []):
                occurrences.append((idx, node_id, in_d, out_d))
        if len(occurrences) < 2:
            continue
        # producers = those with incoming edges (something flows INTO the marker)
        # consumers = those with outgoing edges (something flows OUT of the marker)
        producers = [o for o in occurrences if o[2] > 0]
        consumers = [o for o in occurrences if o[3] > 0]
        # fallback: if we can't distinguish, connect each pair once by slide order
        if not producers or not consumers:
            occurrences.sort()
            for i in range(len(occurrences) - 1):
                a, b = occurrences[i], occurrences[i + 1]
                edges.append(CrossSlideEdge(
                    label=label,
                    from_slide=a[0], from_node=a[1],
                    to_slide=b[0], to_node=b[1],
                ))
            continue
        for p in producers:
            for c in consumers:
                if (p[0], p[1]) == (c[0], c[1]):
                    continue
                edges.append(CrossSlideEdge(
                    label=label,
                    from_slide=p[0], from_node=p[1],
                    to_slide=c[0], to_node=c[1],
                ))
    return edges


def extract_pptx(path: str | Path) -> DeckResult:
    """Return a DeckResult with one Result per slide plus cross-slide edges."""
    path = Path(path)
    slides: list[Result] = []
    with zipfile.ZipFile(path) as zf:
        try:
            pres_xml = zf.read("ppt/presentation.xml")
            cw, ch = _slide_size(pres_xml)
        except KeyError:
            cw, ch = 960.0, 720.0
        slide_names = sorted(
            (n for n in zf.namelist()
             if n.startswith("ppt/slides/slide") and n.endswith(".xml")),
            key=lambda n: int(n.rsplit("slide", 1)[1].split(".")[0]),
        )
        for name in slide_names:
            num = int(name.rsplit("slide", 1)[1].split(".")[0])
            xml = zf.read(name)
            slides.append(parse_slide_xml(
                xml, f"{path.stem}_slide{num}", cw, ch, slide_index=num,
            ))

    return DeckResult(
        source_file=path.name,
        slides=slides,
        cross_slide_edges=_link_off_page_across_slides(slides),
    )
