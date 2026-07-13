import json
import re
import subprocess
import time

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


def _short(obj, n: int = 120) -> str:
    s = repr(obj)
    return s if len(s) <= n else s[:n] + "…"


def _valid_node(n: object) -> bool:
    """Return True iff n is a dict with id, type, and a 4-number bbox."""
    if not isinstance(n, dict):
        return False
    if "id" not in n or "type" not in n:
        return False
    bbox = n.get("bbox")
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return False
    return all(isinstance(c, (int, float)) for c in bbox)


def _valid_edge(e: object) -> bool:
    """Return True iff e is a dict with id, source, and target."""
    if not isinstance(e, dict):
        return False
    return "id" in e and "source" in e and "target" in e


def build_result(
    raw: dict, width: int, height: int, source_image: str, scale: float
) -> Result:
    warnings: list[str] = []
    nodes: list[Node] = []
    for n in raw.get("nodes", []):
        if not _valid_node(n):
            warnings.append(f"skipped malformed node: {_short(n)}")
            continue
        try:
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
        except (ValueError, KeyError, TypeError):
            warnings.append(f"skipped malformed node: {_short(n)}")
    edges: list[Edge] = []
    for e in raw.get("edges", []):
        if not _valid_edge(e):
            warnings.append(f"skipped malformed edge: {_short(e)}")
            continue
        try:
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
        except (ValueError, KeyError, TypeError):
            warnings.append(f"skipped malformed edge: {_short(e)}")
    canvas = Canvas(
        width=width,
        height=height,
        source_image=source_image,
        diagram_type=raw.get("diagram_type", "digital"),
    )
    return Result(canvas=canvas, nodes=nodes, edges=edges, warnings=warnings)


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


def _make_request_cli(image_b64: str, extra: str, model: str = "") -> dict:
    prompt = build_prompt()
    if extra:
        prompt = prompt + "\n\n" + extra
    message = json.dumps({
        "type": "user",
        "message": {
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
        },
    }) + "\n"
    cmd = [
        "powershell", "-NoProfile", "-Command",
        "claude", "-p", "--verbose",
        "--input-format", "stream-json",
        "--output-format", "stream-json",
    ]
    if model:
        cmd.extend(["--model", model])
    proc = subprocess.run(
        cmd,
        input=message,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"claude CLI failed (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    # stream-json output is NDJSON; collect all text deltas into one string
    text_parts: list[str] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        # final result event carries the full assistant text
        if event.get("type") == "result":
            result_text = event.get("result", "")
            if result_text:
                return parse_response(result_text)
        # assistant streaming deltas
        elif event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "text":
                    text_parts.append(block["text"])
    return parse_response("".join(text_parts))


def extract_cli(
    image_b64: str,
    client=None,
    model: str = "",
    max_retries: int = 3,
    sleep=time.sleep,
) -> dict:
    """Extract using the local ``claude`` CLI — no ANTHROPIC_API_KEY needed."""
    last_exc: Exception | None = None
    reprompted = False
    extra = ""
    attempt = 0
    while attempt < max_retries:
        attempt += 1
        try:
            return _make_request_cli(image_b64, extra, model=model)
        except VLMParseError as exc:
            last_exc = exc
            if reprompted:
                raise
            reprompted = True
            extra = (
                "Your previous reply was not valid JSON "
                f"({exc}). Reply with ONLY the JSON object."
            )
        except Exception as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise
            sleep(2 ** (attempt - 1))
    assert last_exc is not None
    raise last_exc


def extract(
    image_b64: str,
    client,
    model: str = "claude-sonnet-5",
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
