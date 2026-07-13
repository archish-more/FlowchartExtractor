import os
import sys
import time
from pathlib import Path

import click

from .graph_serial import write_deck_graph, write_slide_graph
from .neo4j_serial import write_deck_cypher
from .io_utils import write_json
from .mermaid import write_deck_mermaid, write_slide_mermaid
from .pipeline import iter_images, process_image
from .pptx_extract import extract_pptx
from .semantic_enrich import enrich_deck, enrich_deck_from_file, save_enrichment
from .vlm import extract, extract_cli


def _make_client():
    from anthropic import Anthropic

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise click.ClickException("ANTHROPIC_API_KEY is not set")
    return Anthropic(api_key=key)


def _make_async_client():
    from anthropic import AsyncAnthropic

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise click.ClickException("ANTHROPIC_API_KEY is not set")
    return AsyncAnthropic(api_key=key)


def _handle_pptx(
    target: Path,
    out_dir: Path,
    enrich: bool,
    use_api: bool,
    model: str,
    enrichment_file: Path | None = None,
    save_enrichment_path: Path | None = None,
    no_cache: bool = False,
    mermaid: bool = False,
    direction: str = "LR",
    graph: bool = False,
    neo4j: bool = False,
) -> tuple[bool, bool]:
    t_start = time.perf_counter()

    deck = extract_pptx(target)
    t_extract = time.perf_counter() - t_start
    click.echo(f"Structure extracted in {t_extract:.2f}s")

    had_empty = had_error = False

    # --- Phase 0: write structural graph immediately (before any LLM call) ---
    # Downstream consumers can start using the output while enrichment runs.
    for r in deck.slides:
        write_json(r, out_dir, r.canvas.source_image)
    deck_path = out_dir / f"{target.stem}_deck.json"
    deck_path.write_text(deck.model_dump_json(indent=2), encoding="utf-8")
    t_struct = time.perf_counter() - t_start
    click.echo(f"Structural graph ready in {t_struct:.2f}s -> {out_dir}")

    # --- Phase 1: enrichment (mutates deck.slides in place) ---
    if enrichment_file is not None:
        click.echo(f"Applying enrichment from {enrichment_file}...")
        try:
            enrich_deck_from_file(deck, enrichment_file)
        except Exception as exc:
            click.echo(f"  enrichment failed: {exc}", err=True)
            had_error = True

    elif enrich:
        # Auto-detect fast async path: use it when an API key is available,
        # unless the caller explicitly passed --use-api with a sync client intent.
        # --use-api now routes to the async path as well (same key, faster client).
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        use_async = bool(api_key or use_api)

        if use_async:
            click.echo(
                "Enriching semantic layer via async API "
                f"(concurrent, cache={'off' if no_cache else 'on'})..."
            )
            try:
                async_client = _make_async_client()
                enrich_deck(
                    deck,
                    use_cli=False,
                    client=async_client,
                    model=model,
                    progress=lambda m: click.echo(m),
                    use_cache=not no_cache,
                )
            except Exception as exc:
                click.echo(f"  enrichment failed: {exc}", err=True)
                had_error = True
        else:
            click.echo(
                "Enriching semantic layer via concurrent CLI subprocesses "
                f"(cache={'off' if no_cache else 'on'}; "
                "set ANTHROPIC_API_KEY for the even faster direct-API path)..."
            )
            try:
                enrich_deck(
                    deck,
                    use_cli=True,
                    client=None,
                    model=model,
                    progress=lambda m: click.echo(m),
                    use_cache=not no_cache,
                )
            except Exception as exc:
                click.echo(f"  enrichment failed: {exc}", err=True)
                had_error = True

    if enrich or enrichment_file is not None:
        click.echo(
            f"  legend: {len(deck.legend)} entries, "
            f"handoffs: {len(deck.handoffs)}, "
            f"cycles: {len(deck.cycles)}, "
            f"narrative: {len(deck.narrative.splitlines()) if deck.narrative else 0} lines"
        )

    # --- Phase 2: overwrite JSON with enriched data ---
    for r in deck.slides:
        write_json(r, out_dir, r.canvas.source_image)
        lanes = sum(1 for n in r.nodes if n.role == "lane")
        off_page = sum(1 for n in r.nodes if n.role == "off_page")
        annotations = sum(1 for n in r.nodes if n.role == "annotation")
        terms = sum(1 for n in r.nodes if n.semantic_type == "terminator")
        click.echo(
            f"{r.canvas.source_image}: {len(r.nodes)} nodes "
            f"({lanes} lanes, {off_page} off-page, {annotations} annotations, "
            f"{terms} terminators), {len(r.edges)} edges -> "
            f"{out_dir / (r.canvas.source_image + '.json')}"
        )
        for w in r.warnings:
            click.echo(f"  warning: {w}", err=True)
        if not r.nodes:
            had_empty = True

    deck_path.write_text(deck.model_dump_json(indent=2), encoding="utf-8")
    click.echo(
        f"{target.stem}_deck: {len(deck.slides)} slides, "
        f"{len(deck.cross_slide_edges)} cross-slide edges -> {deck_path}"
    )

    if mermaid:
        mmd_deck = write_deck_mermaid(deck, out_dir, target.stem, direction=direction)
        click.echo(f"Mermaid diagram -> {mmd_deck}")

    if graph:
        graph_path = write_deck_graph(deck, out_dir, target.stem)
        n_nodes = sum(len(s.nodes) for s in deck.slides)
        n_edges = sum(len(s.edges) for s in deck.slides)
        click.echo(f"Graph ({n_nodes} nodes, {n_edges} edges) -> {graph_path}")

    if neo4j:
        cypher_path = write_deck_cypher(deck, out_dir, target.stem)
        click.echo(f"Neo4j Cypher -> {cypher_path}")

    if save_enrichment_path is not None:
        save_enrichment(deck, save_enrichment_path)
        click.echo(f"saved reusable enrichment -> {save_enrichment_path}")

    t_total = time.perf_counter() - t_start
    click.echo(f"Done in {t_total:.1f}s")

    return had_empty, had_error


@click.command()
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--out", "out_dir", type=click.Path(path_type=Path),
              default=Path("."), help="Output directory.")
@click.option("--no-overlay", is_flag=True, help="Skip the annotated overlay.")
@click.option("--model", default="claude-sonnet-5",
              help="Model id for VLM extraction or semantic enrichment.")
@click.option("--use-api", is_flag=True,
              help="Force direct Anthropic API usage (requires ANTHROPIC_API_KEY). "
                   "For PPTX enrichment this is now the default when the key is set.")
@click.option("--enrich", is_flag=True,
              help="Add LLM semantic annotations (PPTX only): "
                   "legend, handoffs, cycles, node semantic_type, narrative. "
                   "Uses async concurrent API when ANTHROPIC_API_KEY is set.")
@click.option("--no-cache", is_flag=True,
              help="Disable fingerprint cache; force fresh LLM calls on every slide.")
@click.option("--enrichment-file", type=click.Path(exists=True, path_type=Path),
              default=None,
              help="Apply a pre-generated enrichment JSON (skips the LLM call).")
@click.option("--save-enrichment", "save_enrichment_path", type=click.Path(path_type=Path),
              default=None,
              help="After enrichment, write the semantic layer to this file so "
                   "future runs can reuse it with --enrichment-file.")
@click.option("--mermaid", is_flag=True,
              help="Also write a Mermaid flowchart (.mmd) alongside the JSON output.")
@click.option("--direction", default="LR",
              type=click.Choice(["LR", "TD", "RL", "BT"], case_sensitive=False),
              help="Mermaid layout direction: LR (left→right, default), TD (top→down).")
@click.option("--graph", is_flag=True,
              help="Also write a compact nodes-and-edges JSON (.graph.json) — "
                   "compatible with NetworkX, Cytoscape.js, D3-force, vis.js.")
@click.option("--neo4j", is_flag=True,
              help="Also write a Neo4j Cypher script (.cypher) with rich semantic nodes "
                   "and typed relationships (PERFORMED_BY, FLOWS_TO, BRANCHES_TO, "
                   "PRODUCES, TRIGGERS, PART_OF). Use with --enrich for full decomposition.")
def main(target: Path, out_dir: Path, no_overlay: bool, model: str,
         use_api: bool, enrich: bool, no_cache: bool,
         enrichment_file: Path | None,
         save_enrichment_path: Path | None,
         mermaid: bool, direction: str, graph: bool, neo4j: bool) -> None:
    """Extract structured graph from flowchart images or .pptx decks.

    .pptx: parse the file directly (fast, free, exact structure).
           Add --enrich for LLM semantic annotation (concurrent when
           ANTHROPIC_API_KEY is set; unchanged slides served from cache).
           Add --mermaid to also emit a Mermaid flowchart (.mmd file).
           Add --neo4j to emit a Cypher script for Neo4j import.

    images: use the Claude CLI (default) or --use-api for direct API.
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    if target.suffix.lower() == ".pptx":
        had_empty, had_error = _handle_pptx(
            target, out_dir, enrich, use_api, model,
            enrichment_file, save_enrichment_path,
            no_cache=no_cache,
            mermaid=mermaid,
            direction=direction.upper(),
            graph=graph,
            neo4j=neo4j,
        )
        if had_empty or had_error:
            sys.exit(2)
        return

    images = iter_images(target)
    if not images:
        raise click.ClickException(f"No images or .pptx found at {target}")

    if use_api:
        client = _make_client()
        extract_fn = extract
    else:
        client = None
        extract_fn = extract_cli

    had_empty = False
    had_error = False
    for img in images:
        try:
            result = process_image(img, out_dir, client=client, model=model,
                                   overlay=not no_overlay, extract_fn=extract_fn)
            n_nodes, n_edges = len(result.nodes), len(result.edges)
            click.echo(f"{img.name}: {n_nodes} nodes, {n_edges} edges "
                       f"-> {out_dir / (img.stem + '.json')}")
            for w in result.warnings:
                click.echo(f"  warning: {w}", err=True)
            if not result.nodes:
                had_empty = True
        except Exception as exc:
            click.echo(f"{img.name}: failed - {exc}", err=True)
            had_error = True

    if had_empty or had_error:
        sys.exit(2)
