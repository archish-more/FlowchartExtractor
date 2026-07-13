from pathlib import Path

from .io_utils import image_to_base64_png, load_image, preprocess, write_json
from .reconcile import reconcile
from .schema import Result
from .visualize import write_overlay
from .vlm import build_result, extract

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def iter_images(path: str | Path) -> list[Path]:
    path = Path(path)
    if path.is_dir():
        return sorted(p for p in path.iterdir()
                      if p.suffix.lower() in _IMAGE_EXTS)
    return [path]


def process_image(
    path: str | Path,
    out_dir: str | Path,
    client,
    model: str = "claude-sonnet-5",
    overlay: bool = True,
    extract_fn=extract,
    reconcile_fn=reconcile,
) -> Result:
    path = Path(path)
    original = load_image(path)
    h, w = original.shape[:2]
    resized, scale = preprocess(original)
    b64 = image_to_base64_png(resized)

    raw = extract_fn(b64, client, model=model)
    result = build_result(raw, width=w, height=h,
                          source_image=path.name, scale=scale)
    result = reconcile_fn(original, result)

    if not result.nodes:
        result.warnings.append("no shapes detected")

    write_json(result, out_dir, path.stem)
    if overlay:
        write_overlay(original, result, out_dir, path.stem)
    return result
