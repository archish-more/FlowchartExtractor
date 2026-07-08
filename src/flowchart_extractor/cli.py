import os
import sys
from pathlib import Path

import click

from .pipeline import iter_images, process_image


def _make_client():
    from anthropic import Anthropic

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise click.ClickException("ANTHROPIC_API_KEY is not set")
    return Anthropic(api_key=key)


@click.command()
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--out", "out_dir", type=click.Path(path_type=Path),
              default=Path("."), help="Output directory.")
@click.option("--no-overlay", is_flag=True, help="Skip the annotated overlay.")
@click.option("--model", default="claude-opus-4-8", help="Vision model id.")
def main(target: Path, out_dir: Path, no_overlay: bool, model: str) -> None:
    """Extract structured JSON from flowchart image(s)."""
    images = iter_images(target)
    if not images:
        raise click.ClickException(f"No images found at {target}")
    client = _make_client()

    had_empty = False
    had_error = False
    for img in images:
        try:
            result = process_image(img, out_dir, client=client, model=model,
                                   overlay=not no_overlay)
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
