"""Fingerprint cache for per-slide semantic annotations.

Maps SHA-256(compact_slide_json) → annotation dict, stored in
~/.cache/flowchart_extractor/fingerprints/ as individual JSON files.

A cache hit skips the LLM call entirely for unchanged slides —
re-running on an unmodified deck is near-instant.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _cache_dir() -> Path:
    d = Path.home() / ".cache" / "flowchart_extractor" / "fingerprints"
    d.mkdir(parents=True, exist_ok=True)
    return d


def slide_key(compact_slide: dict) -> str:
    """Stable SHA-256 key for a compact slide dict."""
    payload = json.dumps(compact_slide, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def load(fp_key: str) -> dict | None:
    """Return cached annotations for fp_key, or None on miss/corruption."""
    path = _cache_dir() / f"{fp_key}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def save(fp_key: str, annotations: dict) -> None:
    """Persist annotations for fp_key. Non-fatal on write failure."""
    try:
        (_cache_dir() / f"{fp_key}.json").write_text(
            json.dumps(annotations, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        pass
