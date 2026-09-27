"""Prepare images for the campaign website.

Resizes an image to a web-friendly width, converts it to JPEG, and gives it a
URL-safe lowercase file name. Usable as a library (`optimize_image`) or from the
command line:

    matreus-image path/to/Some Picture.PNG --output-dir docs/assets/images/ch5
    matreus-image *.png --max-width 1200 --json

The source file is never modified or deleted.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageOps

DEFAULT_MAX_WIDTH = 1600
DEFAULT_QUALITY = 85
DEFAULT_BACKGROUND = "#ffffff"  # fills transparent areas, since JPEG has no alpha


@dataclass
class OptimizeResult:
    """What happened to one image. Plain data, so it serializes cleanly to JSON."""

    source: str
    output: str
    original_size: tuple[int, int]
    output_size: tuple[int, int]
    original_bytes: int
    output_bytes: int


def web_filename(name: str, extension: str = ".jpg") -> str:
    """Turn a file name into a lowercase, hyphenated, URL-safe one.

    >>> web_filename("Stoneshield Mountains (final).PNG")
    'stoneshield-mountains-final.jpg'
    """
    stem = Path(name).stem.lower()
    stem = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return (stem or "image") + extension


def optimize_image(
    source: str | Path,
    output_dir: str | Path | None = None,
    *,
    max_width: int = DEFAULT_MAX_WIDTH,
    quality: int = DEFAULT_QUALITY,
    background: str = DEFAULT_BACKGROUND,
    overwrite: bool = False,
) -> OptimizeResult:
    """Resize `source` to at most `max_width` pixels wide and save it as a JPEG.

    The output goes in `output_dir` (default: next to the source) under a
    web-safe name. Images narrower than `max_width` are re-encoded but never
    enlarged. Metadata such as EXIF (which can include GPS location) is
    dropped, after using it to apply the photo's rotation.

    Raises FileExistsError if the output exists and `overwrite` is False, and
    ValueError if the output path would be the source file itself.
    """
    source = Path(source)
    output_dir = Path(output_dir) if output_dir is not None else source.parent
    output = output_dir / web_filename(source.name)

    if output.resolve() == source.resolve():
        raise ValueError(f"Output would overwrite the source file: {source}")
    if output.exists() and not overwrite:
        raise FileExistsError(f"Output already exists (use overwrite to replace): {output}")

    with Image.open(source) as original:
        original_size = original.size
        image = ImageOps.exif_transpose(original)
        image = _flatten_to_rgb(image, background)

        if image.width > max_width:
            height = round(image.height * max_width / image.width)
            image = image.resize((max_width, height), Image.Resampling.LANCZOS)

        output_dir.mkdir(parents=True, exist_ok=True)
        image.save(output, "JPEG", quality=quality, optimize=True, progressive=True)

    return OptimizeResult(
        source=str(source),
        output=str(output),
        original_size=original_size,
        output_size=image.size,
        original_bytes=source.stat().st_size,
        output_bytes=output.stat().st_size,
    )


def _flatten_to_rgb(image: Image.Image, background: str) -> Image.Image:
    """Convert any image mode to RGB, painting transparent areas with `background`."""
    has_alpha = image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    )
    if not has_alpha:
        return image.convert("RGB")

    rgba = image.convert("RGBA")
    canvas = Image.new("RGB", rgba.size, background)
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    return canvas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-image",
        description="Resize images and convert them to web-ready JPEGs.",
    )
    parser.add_argument("images", nargs="+", type=Path, help="image files to convert")
    parser.add_argument("-o", "--output-dir", type=Path, help="where to write JPEGs (default: next to each source)")
    parser.add_argument("--max-width", type=int, default=DEFAULT_MAX_WIDTH, help=f"maximum width in pixels (default: {DEFAULT_MAX_WIDTH})")
    parser.add_argument("--quality", type=int, default=DEFAULT_QUALITY, help=f"JPEG quality 1-95 (default: {DEFAULT_QUALITY})")
    parser.add_argument("--background", default=DEFAULT_BACKGROUND, help=f"fill color for transparency (default: {DEFAULT_BACKGROUND})")
    parser.add_argument("--overwrite", action="store_true", help="replace existing output files")
    parser.add_argument("--json", action="store_true", help="print results as JSON (for scripts and agents)")
    args = parser.parse_args(argv)

    results, errors = [], []
    for path in args.images:
        try:
            results.append(optimize_image(
                path, args.output_dir,
                max_width=args.max_width, quality=args.quality,
                background=args.background, overwrite=args.overwrite,
            ))
        except (OSError, ValueError) as error:
            errors.append({"source": str(path), "error": str(error)})

    if args.json:
        print(json.dumps({"results": [asdict(r) for r in results], "errors": errors}, indent=2))
    else:
        for r in results:
            (w0, h0), (w1, h1) = r.original_size, r.output_size
            print(f"{r.source} -> {r.output}  {w0}x{h0} -> {w1}x{h1}  "
                  f"{r.original_bytes / 1024:,.0f} KB -> {r.output_bytes / 1024:,.0f} KB")
        for e in errors:
            print(f"error: {e['source']}: {e['error']}", file=sys.stderr)

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
