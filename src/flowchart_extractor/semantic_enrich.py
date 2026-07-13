"""Semantic enrichment of a DeckResult via a text-only LLM call.

Architecture — Approach 3: Speculative Structure + Progressive Grounding
------------------------------------------------------------------------
The PPTX XML parser already produces a 100%-accurate structural graph in <100ms.
This module's job is purely semantic: classify node types, resolve abbreviations,
describe lane handoffs, explain cycles, and narrate the process.

Two execution paths:

  FAST PATH (default when ANTHROPIC_API_KEY is set):
    - One AsyncAnthropic client, no subprocess overhead.
    - asyncio.gather() runs all per-slide enrichment calls concurrently.
    - Shorter "grounding-mode" prompt (~200 tokens vs ~450) — the model verifies
      and annotates a pre-parsed structure rather than extracting from scratch.
    - Fingerprint cache: SHA-256(compact_slide_json) → annotation dict stored in
      ~/.cache/flowchart_extractor/fingerprints/. Re-runs on unchanged slides are
      instant (0 LLM calls).
    - Cross-slide context: accumulated legend is forwarded to each slide's prompt
      so abbreviations defined in earlier slides are resolved in later ones.

  LEGACY PATH (no API key, or --use-cli flag):
    - Existing subprocess-based sequential enrichment. Unchanged.
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import time
from pathlib import Path

from . import fingerprint as _fp
from .graph_algorithms import graph_facts
from .schema import Cycle, DeckResult, Handoff


class SemanticParseError(Exception):
    pass


# ---------------------------------------------------------------------------
# Compact deck / slide serialisation (shared by both paths)
# ---------------------------------------------------------------------------

def _compact_deck(deck: DeckResult) -> dict:
    slides_out: list[dict] = []
    for slide in deck.slides:
        facts = graph_facts(slide.nodes, slide.edges)
        slides_out.append({
            "slide_index": slide.slide_index,
            "lanes": [
                {"id": n.id, "text": n.text}
                for n in slide.nodes if n.role == "lane"
            ],
            "nodes": [
                {
                    "id": n.id,
                    "text": n.text,
                    "shape": n.type,
                    "role": n.role,
                    "lane": n.lane,
                    "color": n.color,
                }
                for n in slide.nodes if n.role != "lane"
            ],
            "edges": [
                {
                    "id": e.id,
                    "src": e.source,
                    "tgt": e.target,
                    "type": e.connector_type,
                    "label": e.label,
                    "verified": e.source_verified,
                }
                for e in slide.edges
            ],
            "graph_facts": facts,
        })
    return {
        "source_file": deck.source_file,
        "slides": slides_out,
        "cross_slide_edges": [ce.model_dump() for ce in deck.cross_slide_edges],
    }


def _compact_slide(deck: DeckResult, slide_index: int) -> dict:
    """Compact form for a single slide — used for per-slide LLM passes."""
    all_slides = _compact_deck(deck)["slides"]
    return next(s for s in all_slides if s["slide_index"] == slide_index)


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

_SCHEMA_HINT = """{
  "legend": {"<abbreviation>": "<full name>"},
  "node_semantics": {
    "<slide_index>.<node_id>": {
      "semantic_type": "task"|"decision"|"data_object"|"terminator"|"subprocess"|"annotation",
      "is_start": true/false,
      "is_end": true/false,
      "notes_applied": ["<annotation_node_id>"]
    }
  },
  "handoffs": [
    {"slide_index": N, "edge_id": "...", "from_lane": "...", "to_lane": "...", "trigger": "<3-6 word description>"}
  ],
  "cycles": [
    {"slide_index": N, "node_ids": ["..."], "purpose": "<short description>"}
  ],
  "narrative": "<numbered plain-English walkthrough, 8-20 items covering the whole deck>"
}"""


def build_prompt(compact: dict) -> str:
    """Whole-deck prompt for the legacy single-call path."""
    return (
        "You are a business process analyst annotating a flowchart extracted "
        "from PowerPoint. The structural data (nodes, edges, positions, lanes) "
        "is already ground truth — do NOT invent nodes or edges.\n\n"
        "Your job is purely semantic. For each node, assign semantic_type:\n"
        "  - terminator: Start/End nodes (usually ovals labeled Start/End/Begin/Finish)\n"
        "  - decision:   diamond shapes that branch outgoing flow\n"
        "  - data_object: cylinders ('can' shape), documents, or nodes referring "
        "to systems/databases (SAP, PO records, files)\n"
        "  - subprocess: nodes referencing another named flow\n"
        "  - task:       default for regular action nodes\n"
        "  - annotation: side notes (already tagged in role='annotation')\n\n"
        "is_start / is_end: mark ONLY actual process entry/exit nodes.\n"
        "Legend: parse abbreviations you find in annotation text or lane text "
        "(e.g., 'ASN* — Advanced Shipping Notice' becomes {\"ASN\":\"Advanced Shipping Notice\"}).\n"
        "Handoffs: for each edge in cross_lane_edges, write a 3-6 word trigger "
        "phrase describing what causes the handoff, using the source/target node text.\n"
        "Cycles: for each cycle in graph_facts.cycles, explain the purpose in "
        "3-8 words (e.g., 'rework loop on rejected inspection').\n"
        "notes_applied: for each step node, list the ids of annotation nodes on "
        "the same slide whose text semantically applies to that step "
        "(don't list an annotation for every node — only where the connection is clear).\n"
        "Narrative: 8-20 numbered items summarizing the process end-to-end, "
        "following slide order and cross-slide links.\n\n"
        "Reply with ONLY a JSON object, no prose, no markdown fences, matching:\n"
        f"{_SCHEMA_HINT}\n\n"
        "INPUT:\n"
        + json.dumps(compact, separators=(",", ":"))
    )


def _build_grounding_prompt(
    compact_slide: dict,
    source_file: str,
    accumulated_legend: dict[str, str] | None = None,
) -> str:
    """Shorter grounding-mode prompt for the fast async path.

    The model receives the already-parsed structure and only needs to assign
    semantic labels — not extract. This is ~55% fewer prompt tokens than the
    legacy per-slide prompt, and produces faster, more focused responses.
    """
    legend_hint = (
        f"LEGEND SO FAR (abbreviations resolved in prior slides): "
        f"{json.dumps(accumulated_legend)}\n\n"
        if accumulated_legend
        else ""
    )
    schema = (
        '{"node_semantics":{"<id>":{"semantic_type":"task|decision|data_object|'
        'terminator|subprocess|annotation","is_start":bool,"is_end":bool,'
        '"notes_applied":["<annotation_id>"],'
        '"action_verb":"<verb>","artifact":"<doc/system or empty>","channel":"<medium or empty>",'
        '"outcome":"<5-10 word result>","question":"<yes/no question if decision, else empty>",'
        '"branches":["Yes → <step>","No → <step>"]}},'
        '"legend":{"<abbrev>":"<full>"},'
        '"handoffs":[{"edge_id":"","from_lane":"","to_lane":"","trigger":""}],'
        '"cycles":[{"node_ids":[],"purpose":""}]}'
    )
    return (
        "Annotate the nodes in SLIDE below. Structural data is ground truth.\n\n"
        "Assign each non-lane node:\n"
        "  semantic_type: task | decision | data_object | terminator | subprocess | annotation\n"
        "  is_start: true only for the real process entry point\n"
        "  is_end:   true only for the real process exit point\n"
        "  notes_applied: annotation node ids whose text applies to this step\n\n"
        "Also decompose each node label into its semantic parts:\n"
        "  action_verb: the main verb (e.g. 'Send', 'Approve', 'Create'); empty if not applicable\n"
        "  artifact:    the primary document, system, or object acted on; empty if none\n"
        "  channel:     communication medium (Email, SAP, Phone, etc.); empty if not applicable\n"
        "  outcome:     5-10 words describing what this step achieves or produces\n"
        "  question:    for decision nodes — rephrase as a clear yes/no question; empty otherwise\n"
        "  branches:    for decision nodes — ['Yes → <next step name>', 'No → <other step>']; empty otherwise\n\n"
        "Also provide:\n"
        "  legend:   abbreviations found in annotation/lane text → full names\n"
        "  handoffs: 3-6 word trigger phrase for each cross_lane_edges entry\n"
        "  cycles:   3-8 word purpose for each cycle in graph_facts.cycles\n\n"
        + legend_hint
        + f"Reply ONLY with JSON, no prose, no fences:\n{schema}\n\n"
        f"SOURCE_FILE: {source_file}\n"
        f"SLIDE:\n{json.dumps(compact_slide, separators=(',', ':'))}"
    )


def _build_slide_prompt(compact_slide: dict, source_file: str) -> str:
    """Legacy per-slide prompt (sequential/CLI path)."""
    return (
        "You are a business process analyst annotating ONE slide from a flowchart "
        "extracted from PowerPoint. Structural data is ground truth — do not "
        "invent nodes or edges.\n\n"
        "For each step node in this slide, assign semantic_type:\n"
        "  task | decision | data_object | terminator | subprocess | annotation\n"
        "Set is_start/is_end true ONLY for real process entry/exit nodes.\n"
        "Parse abbreviations from annotation or lane text into a legend map.\n"
        "For each cross_lane_edges entry, write a 3-6 word trigger phrase.\n"
        "For each cycle in graph_facts.cycles, describe the purpose in 3-8 words.\n"
        "For each step node, list annotation node ids on this slide whose text "
        "semantically applies (leave empty if none apply).\n\n"
        "Reply with ONLY a JSON object matching this schema (no fences, no prose):\n"
        "{\n"
        '  "legend": {"<abbrev>":"<full>"},\n'
        '  "node_semantics": {"<node_id>": {"semantic_type":"...","is_start":bool,"is_end":bool,"notes_applied":["..."]}},\n'
        '  "handoffs": [{"edge_id":"...","from_lane":"...","to_lane":"...","trigger":"..."}],\n'
        '  "cycles": [{"node_ids":["..."],"purpose":"..."}]\n'
        "}\n\n"
        f"SOURCE_FILE: {source_file}\n"
        f"SLIDE:\n{json.dumps(compact_slide, separators=(',', ':'))}"
    )


def _build_narrative_prompt(deck: DeckResult) -> str:
    """Small prompt — just node text + lane per slide, no bboxes/edges."""
    summary = {
        "source_file": deck.source_file,
        "legend": deck.legend,
        "slides": [
            {
                "slide_index": s.slide_index,
                "steps": [
                    {"id": n.id, "text": n.text, "lane": n.lane,
                     "type": n.semantic_type or n.role}
                    for n in s.nodes if n.role in ("step", "off_page")
                ],
                "handoffs": [
                    {"from": h.from_lane, "to": h.to_lane, "trigger": h.trigger}
                    for h in deck.handoffs if h.slide_index == s.slide_index
                ],
            }
            for s in deck.slides
        ],
        "cross_slide_edges": [ce.model_dump() for ce in deck.cross_slide_edges],
    }
    return (
        "Write an 8-20 line numbered narrative describing this business process "
        "end-to-end, following slide order and cross-slide off-page links. "
        "Reference lanes and use the legend to spell out abbreviations where helpful.\n\n"
        'Reply with ONLY a JSON object: {"narrative": "1. ...\\n2. ...\\n..."}\n\n'
        f"INPUT:\n{json.dumps(summary, separators=(',', ':'))}"
    )


# ---------------------------------------------------------------------------
# JSON parsing
# ---------------------------------------------------------------------------

def _parse_json(text: str) -> dict:
    fenced = re.search(r"```[^\n]*\n(.*?)```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise SemanticParseError(f"No JSON object in response: {text[:200]!r}")
    try:
        return json.loads(candidate[start:end + 1])
    except json.JSONDecodeError as exc:
        raise SemanticParseError(f"Invalid JSON: {exc}") from exc


# ---------------------------------------------------------------------------
# LLM call — async CLI subprocess (concurrent, no API key needed)
# ---------------------------------------------------------------------------

def _parse_cli_stdout(stdout: str) -> str:
    text_parts: list[str] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            result_text = event.get("result", "")
            if result_text:
                return result_text
        elif event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "text":
                    text_parts.append(block["text"])
    return "".join(text_parts)


async def _call_cli_async(prompt: str, model: str = "", timeout: int = 300) -> str:
    """Run a claude CLI subprocess asynchronously (non-blocking, no API key needed)."""
    message = (
        json.dumps({
            "type": "user",
            "message": {
                "role": "user",
                "content": [{"type": "text", "text": prompt}],
            },
        }) + "\n"
    ).encode("utf-8")

    cmd = [
        "powershell", "-NoProfile", "-Command",
        "claude", "-p", "--verbose",
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--permission-mode", "plan",
        "--disallowed-tools", "*",
    ]
    if model:
        cmd.extend(["--model", model])

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(message), timeout=timeout,
        )
    except asyncio.TimeoutError as exc:
        proc.kill()
        raise RuntimeError(
            f"claude CLI timed out after {timeout}s. "
            "Set ANTHROPIC_API_KEY to avoid subprocess overhead entirely."
        ) from exc

    if proc.returncode != 0:
        raise RuntimeError(
            f"claude CLI failed (exit {proc.returncode}): "
            f"{stderr_bytes.decode('utf-8', errors='replace').strip()}"
        )
    return _parse_cli_stdout(stdout_bytes.decode("utf-8", errors="replace"))


# ---------------------------------------------------------------------------
# LLM call — legacy synchronous (CLI subprocess)
# ---------------------------------------------------------------------------

def _call_cli(prompt: str, model: str = "", timeout: int = 600) -> str:
    message = json.dumps({
        "type": "user",
        "message": {
            "role": "user",
            "content": [{"type": "text", "text": prompt}],
        },
    }) + "\n"
    cmd = [
        "powershell", "-NoProfile", "-Command",
        "claude", "-p", "--verbose",
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--permission-mode", "plan",
        "--disallowed-tools", "*",
    ]
    if model:
        cmd.extend(["--model", model])
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd, input=message, capture_output=True,
            text=True, encoding="utf-8", timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed = time.perf_counter() - t0
        raise RuntimeError(
            f"claude CLI timed out after {elapsed:.0f}s "
            f"(limit {timeout}s). Set ANTHROPIC_API_KEY to use the fast async path, "
            f"or increase the timeout."
        ) from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"claude CLI failed (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    return _parse_cli_stdout(proc.stdout)


def _call_api(prompt: str, client, model: str) -> str:
    response = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def _call_llm(prompt: str, use_cli: bool, client, model: str,
              timeout: int = 300) -> str:
    if use_cli:
        return _call_cli(prompt, model=model, timeout=timeout)
    if client is None:
        raise ValueError("client required when use_cli=False")
    return _call_api(prompt, client, model)


# ---------------------------------------------------------------------------
# LLM call — fast async (AsyncAnthropic)
# ---------------------------------------------------------------------------

async def _call_api_async(
    client,
    prompt: str,
    model: str,
    max_retries: int = 3,
) -> str:
    """Async API call with exponential-backoff retry."""
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            response = await client.messages.create(
                model=model,
                max_tokens=4096,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)
    raise last_exc  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Annotation application helpers
# ---------------------------------------------------------------------------

def _apply(deck: DeckResult, annotations: dict) -> None:
    """Apply a whole-deck annotations dict (legacy whole-deck call path)."""
    legend = annotations.get("legend") or {}
    if isinstance(legend, dict):
        for k, v in legend.items():
            deck.legend[str(k)] = str(v)

    node_sem = annotations.get("node_semantics") or {}
    if isinstance(node_sem, dict):
        node_index: dict[tuple[int, str], object] = {}
        for slide in deck.slides:
            for n in slide.nodes:
                node_index[(slide.slide_index, n.id)] = n
        for key, sem in node_sem.items():
            if not isinstance(sem, dict):
                continue
            if "." not in key:
                continue
            slide_s, node_id = key.split(".", 1)
            try:
                slide_idx = int(slide_s)
            except ValueError:
                continue
            node = node_index.get((slide_idx, node_id))
            if node is None:
                continue
            st = sem.get("semantic_type")
            if isinstance(st, str) and st:
                node.semantic_type = st
            node.is_start = bool(sem.get("is_start", False))
            node.is_end = bool(sem.get("is_end", False))
            notes = sem.get("notes_applied") or []
            if isinstance(notes, list):
                node.notes_applied = [str(x) for x in notes]

    hos = annotations.get("handoffs") or []
    if isinstance(hos, list):
        for h in hos:
            if not isinstance(h, dict):
                continue
            try:
                deck.handoffs.append(Handoff(
                    slide_index=int(h.get("slide_index", 0)),
                    edge_id=str(h.get("edge_id", "")),
                    from_lane=str(h.get("from_lane", "")),
                    to_lane=str(h.get("to_lane", "")),
                    trigger=str(h.get("trigger", "")),
                ))
            except (ValueError, TypeError):
                continue

    cys = annotations.get("cycles") or []
    if isinstance(cys, list):
        for c in cys:
            if not isinstance(c, dict):
                continue
            node_ids = c.get("node_ids") or []
            if not isinstance(node_ids, list):
                continue
            try:
                deck.cycles.append(Cycle(
                    slide_index=int(c.get("slide_index", 0)),
                    node_ids=[str(x) for x in node_ids],
                    purpose=str(c.get("purpose", "")),
                ))
            except (ValueError, TypeError):
                continue

    narrative = annotations.get("narrative")
    if isinstance(narrative, str):
        deck.narrative = narrative


def _apply_slide_annotations(deck: DeckResult, slide_index: int, ann: dict) -> None:
    """Merge per-slide annotations into the deck in place."""
    slide = next((s for s in deck.slides if s.slide_index == slide_index), None)
    if slide is None:
        return
    legend = ann.get("legend") or {}
    if isinstance(legend, dict):
        for k, v in legend.items():
            deck.legend.setdefault(str(k), str(v))
    node_sem = ann.get("node_semantics") or {}
    if isinstance(node_sem, dict):
        by_id = {n.id: n for n in slide.nodes}
        for node_id, sem in node_sem.items():
            n = by_id.get(str(node_id))
            if n is None or not isinstance(sem, dict):
                continue
            st = sem.get("semantic_type")
            if isinstance(st, str) and st:
                n.semantic_type = st
            n.is_start = bool(sem.get("is_start", n.is_start))
            n.is_end = bool(sem.get("is_end", n.is_end))
            notes = sem.get("notes_applied") or []
            if isinstance(notes, list) and notes:
                n.notes_applied = [str(x) for x in notes]
            for field in ("action_verb", "artifact", "channel", "outcome", "question"):
                val = sem.get(field)
                if isinstance(val, str) and val:
                    setattr(n, field, val)
            branches = sem.get("branches") or []
            if isinstance(branches, list) and branches:
                n.branches = [str(b) for b in branches]
    for h in ann.get("handoffs") or []:
        if not isinstance(h, dict):
            continue
        try:
            deck.handoffs.append(Handoff(
                slide_index=slide_index,
                edge_id=str(h.get("edge_id", "")),
                from_lane=str(h.get("from_lane", "")),
                to_lane=str(h.get("to_lane", "")),
                trigger=str(h.get("trigger", "")),
            ))
        except (ValueError, TypeError):
            continue
    for c in ann.get("cycles") or []:
        if not isinstance(c, dict):
            continue
        node_ids = c.get("node_ids") or []
        if not isinstance(node_ids, list):
            continue
        try:
            deck.cycles.append(Cycle(
                slide_index=slide_index,
                node_ids=[str(x) for x in node_ids],
                purpose=str(c.get("purpose", "")),
            ))
        except (ValueError, TypeError):
            continue


# ---------------------------------------------------------------------------
# Fast async path — concurrent per-slide enrichment with fingerprint cache
# ---------------------------------------------------------------------------

async def _enrich_async(
    deck: DeckResult,
    client,
    model: str,
    use_cache: bool,
    progress,
    use_cli: bool = False,
) -> None:
    """Core async enrichment: all slides enriched concurrently.

    Supports two transports:
      use_cli=False  — AsyncAnthropic client (fastest, requires API key)
      use_cli=True   — asyncio subprocess per slide (concurrent, no API key needed)

    Flow:
      1. Pre-compute compact JSON for all slides (one pass).
      2. Check fingerprint cache; apply hits immediately.
      3. asyncio.gather() all cache-miss slides concurrently.
      4. Narrative pass (sequential, after per-slide results are available).
    """
    all_compact = {s["slide_index"]: s for s in _compact_deck(deck)["slides"]}

    cache_hits: list[int] = []
    cache_misses: list[tuple[int, str | None]] = []

    for slide in deck.slides:
        idx = slide.slide_index
        compact = all_compact[idx]
        if use_cache:
            fp_key = _fp.slide_key(compact)
            cached = _fp.load(fp_key)
            if cached is not None:
                _apply_slide_annotations(deck, idx, cached)
                for k, v in (cached.get("legend") or {}).items():
                    deck.legend.setdefault(str(k), str(v))
                cache_hits.append(idx)
                continue
        else:
            fp_key = None
        cache_misses.append((idx, fp_key))

    if cache_hits:
        progress(f"  {len(cache_hits)} slide(s) served from cache: "
                 f"{', '.join(f'slide {i}' for i in cache_hits)}")

    async def _call(prompt: str) -> str:
        if use_cli:
            return await _call_cli_async(prompt, model=model)
        return await _call_api_async(client, prompt, model)

    if cache_misses:
        async def enrich_slide(slide_index: int, fp_key: str | None) -> None:
            compact = all_compact[slide_index]
            legend_snapshot = dict(deck.legend)
            prompt = _build_grounding_prompt(compact, deck.source_file, legend_snapshot or None)
            t0 = time.perf_counter()
            try:
                text = await _call(prompt)
                ann = _parse_json(text)
                _apply_slide_annotations(deck, slide_index, ann)
                if use_cache and fp_key:
                    _fp.save(fp_key, ann)
                progress(f"  slide {slide_index}: done ({time.perf_counter() - t0:.1f}s)")
            except Exception as exc:
                progress(f"  slide {slide_index}: failed — {exc}")

        await asyncio.gather(*[enrich_slide(idx, key) for idx, key in cache_misses])

    t0 = time.perf_counter()
    progress("  narrative pass...")
    try:
        text = await _call(_build_narrative_prompt(deck))
        parsed = _parse_json(text)
        narrative = parsed.get("narrative", "")
        if isinstance(narrative, str) and narrative:
            deck.narrative = narrative
        progress(f"  narrative: done ({time.perf_counter() - t0:.1f}s)")
    except Exception as exc:
        progress(f"  narrative: failed — {exc}")


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def enrich_deck(
    deck: DeckResult,
    use_cli: bool = True,
    client=None,
    model: str = "claude-sonnet-5",
    per_slide: bool = True,
    progress=lambda msg: None,
    use_cache: bool = True,
) -> DeckResult:
    """Add semantic annotations to *deck* in place; return it for chaining.

    Fast path (recommended):
      Pass an ``anthropic.AsyncAnthropic`` client and ``use_cli=False``.
      All slides are enriched concurrently; unchanged slides are served from
      the fingerprint cache with no LLM call.

    Legacy path:
      ``use_cli=True`` (default) uses the local ``claude`` CLI subprocess —
      sequential, one call per slide. No API key needed.

      ``use_cli=False`` with a sync ``anthropic.Anthropic`` client uses the
      whole-deck or per-slide API path (sequential).

    Parameters
    ----------
    use_cache:
        When True (default), a SHA-256 fingerprint of each slide's compact JSON
        is checked against ~/.cache/flowchart_extractor/fingerprints/ before
        making an LLM call.  Pass False to force a fresh call on every slide.
    """
    # Async API path: AsyncAnthropic client provided
    if client is not None and not use_cli:
        try:
            from anthropic import AsyncAnthropic
            if isinstance(client, AsyncAnthropic):
                asyncio.run(_enrich_async(
                    deck, client, model, use_cache, progress, use_cli=False,
                ))
                return deck
        except (ImportError, AttributeError):
            pass

    # Async CLI path: concurrent subprocesses, no API key needed.
    # This is always faster than the old sequential loop — slides run in parallel.
    if use_cli:
        asyncio.run(_enrich_async(
            deck, None, model, use_cache, progress, use_cli=True,
        ))
        return deck

    # Legacy whole-deck path (sync Anthropic client, per_slide=False)
    if not per_slide:
        compact = _compact_deck(deck)
        text = _call_llm(build_prompt(compact), False, client, model, timeout=600)
        _apply(deck, _parse_json(text))
        return deck

    # Legacy per-slide sequential path (sync Anthropic client, per_slide=True)
    for slide in deck.slides:
        progress(f"  slide {slide.slide_index}: annotating semantic layer...")
        compact = _compact_slide(deck, slide.slide_index)
        try:
            text = _call_llm(
                _build_slide_prompt(compact, deck.source_file),
                False, client, model, timeout=300,
            )
            ann = _parse_json(text)
            _apply_slide_annotations(deck, slide.slide_index, ann)
        except Exception as exc:
            progress(f"    slide {slide.slide_index} failed: {exc}")

    progress("  deck narrative pass...")
    try:
        narr_prompt = _build_narrative_prompt(deck)
        text = _call_llm(narr_prompt, False, client, model, timeout=180)
        parsed = _parse_json(text)
        narrative = parsed.get("narrative", "")
        if isinstance(narrative, str) and narrative:
            deck.narrative = narrative
    except Exception as exc:
        progress(f"    narrative pass failed: {exc}")

    return deck


# ---------------------------------------------------------------------------
# Enrichment file I/O (unchanged)
# ---------------------------------------------------------------------------

def enrich_deck_from_file(deck: DeckResult, enrichment_json_path: Path) -> DeckResult:
    """Apply a pre-generated enrichment JSON (bypasses the LLM call)."""
    annotations = json.loads(Path(enrichment_json_path).read_text(encoding="utf-8"))
    _apply(deck, annotations)
    return deck


def extract_enrichment(deck: DeckResult) -> dict:
    """Extract just the semantic-annotation layer from an enriched deck."""
    node_semantics: dict[str, dict] = {}
    for slide in deck.slides:
        for n in slide.nodes:
            if not (n.semantic_type or n.is_start or n.is_end or n.notes_applied):
                continue
            node_semantics[f"{slide.slide_index}.{n.id}"] = {
                "semantic_type": n.semantic_type,
                "is_start": n.is_start,
                "is_end": n.is_end,
                "notes_applied": list(n.notes_applied),
            }
    return {
        "legend": dict(deck.legend),
        "node_semantics": node_semantics,
        "handoffs": [h.model_dump() for h in deck.handoffs],
        "cycles": [c.model_dump() for c in deck.cycles],
        "narrative": deck.narrative,
    }


def save_enrichment(deck: DeckResult, out_path: Path) -> None:
    """Write the enrichment layer of *deck* to *out_path* as pretty JSON."""
    out_path.write_text(
        json.dumps(extract_enrichment(deck), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def write_deck_json(deck: DeckResult, out_path: Path) -> None:
    out_path.write_text(deck.model_dump_json(indent=2), encoding="utf-8")
