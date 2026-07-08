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
    fenced = re.search(r"```[^\n]*\n(.*?)```", text, re.DOTALL)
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
                verification="vlm_only",
            )
        )
    canvas = Canvas(
        width=width,
        height=height,
        source_image=source_image,
        diagram_type=raw.get("diagram_type", "digital"),
    )
    return Result(canvas=canvas, nodes=nodes, edges=edges)
