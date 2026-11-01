"""Render player handouts (poems, letters, inscriptions) as aged parchment printouts.

A handout is one note in the vault's handouts folder (`handouts: dir:` in
campaign.yaml). Its `## Text` section is laid out as verse: line breaks are
kept, and blank lines separate stanzas. Frontmatter places drawings in the
margins beside chosen stanzas:

    ---
    title: An Old Rhyme              # optional heading above the text
    margins:
      - stanza: 1                    # stanzas count from 1
        left: dragon
        right: wizard
      - stanza: 2
        left: gem red                # a drawing, plus a pigment for any colored parts
        right: [gem black, gem white]   # several drawings, grouped
    ---
    ## Text
    The first line of the verse,
    and the second, kept as written.

The drawings are original line art in matreus/assets/glyphs/ (`--glyphs` lists
them). Each handout renders to a US Letter portrait PDF for printing and a PNG
for sharing online, with torn edges and stains that stay the same from one
render to the next. Like the other tools, it previews into a temp folder and
writes into the vault only with --write:

    matreus-handout "An Old Rhyme"            # preview + report
    matreus-handout "An Old Rhyme" --write    # save next to the note
"""

from __future__ import annotations

import argparse
import difflib
import json
import random
import re
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from matreus.chapters import COMMENT, slugify, split_front_matter
from matreus.config import CampaignConfig, load_campaign
from matreus.items import FONTS_DIR, PACKAGE_DIR, TEMPLATES_DIR, inline_markdown, split_sections
from matreus.render import render_png

GLYPHS_DIR = PACKAGE_DIR / "assets" / "glyphs"
PAGE_WIDTH, PAGE_HEIGHT = 816, 1056     # US Letter portrait: 8.5 x 11 in at 96 px/in
PAGE_SCALE = 2                          # PNG at twice that resolution, sharp enough to print
FONT_MAX_PX, FONT_MIN_PX = 26, 14       # verse starts at the max and shrinks to fit

# Faded pigments for the colored parts of drawings (like a gem's fill). Hex colors work too, but
# need quotes in the note's frontmatter ("gem #8b2a1f"), since YAML reads " #" as a comment.
PIGMENTS = {
    "black": "#2b2522", "red": "#8b2a1f", "white": "#f3eee0", "green": "#3f6b3a",
    "blue": "#2f4f7a", "gold": "#b08a2e", "purple": "#5a3a6e",
}
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class Glyph:
    name: str
    pigment: str | None = None     # CSS color for the drawing's colored parts


@dataclass
class Handout:
    name: str
    note: str
    title: str | None
    stanzas: list[list[str]]                       # each stanza is a list of lines, as HTML
    margins: dict[int, dict[str, list[Glyph]]]     # stanza number -> {"left": [...], "right": [...]}
    warnings: list[str] = field(default_factory=list)


@dataclass
class HandoutPlan:
    """What rendering a handout would do. Nothing in the vault is touched until apply_handout_plan."""
    name: str
    note: str
    preview_png: str
    preview_pdf: str
    output_png: str
    output_pdf: str
    output_exists: bool
    font_px: float
    overflow: bool
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def list_glyphs() -> list[str]:
    return sorted(path.stem for path in GLYPHS_DIR.glob("*.svg"))


def parse_glyph(spec: str) -> Glyph:
    """'gem red' -> Glyph('gem', '#8b2a1f'). The first word names the drawing; an optional second, its pigment.

    >>> parse_glyph("gem red")
    Glyph(name='gem', pigment='#8b2a1f')
    >>> parse_glyph("dragon")
    Glyph(name='dragon', pigment=None)
    """
    words = str(spec).split()
    if not words:
        raise ValueError("Empty margin drawing")
    name = words[0].lower()
    if not (GLYPHS_DIR / f"{name}.svg").exists():
        raise ValueError(f"Unknown drawing '{name}'. Choose one of: {', '.join(list_glyphs())}")
    if len(words) == 1:
        return Glyph(name)
    color = words[1].lower()
    if color in PIGMENTS:
        return Glyph(name, PIGMENTS[color])
    if HEX_COLOR.match(color):
        return Glyph(name, color)
    raise ValueError(f"Unknown pigment '{words[1]}' for '{name}'. Use one of {', '.join(PIGMENTS)}, or a quoted hex color like \"gem #8b2a1f\".")


def verse_stanzas(text: str) -> list[list[str]]:
    """Split verse into stanzas (at blank lines) and lines, keeping each line as written.

    >>> verse_stanzas("One line,\\n*two* lines.\\n\\nA new stanza.")
    [['One line,', '<em>two</em> lines.'], ['A new stanza.']]
    """
    stanzas = []
    for chunk in re.split(r"\n\s*\n", text.strip()):
        lines = [inline_markdown(line.strip()) for line in chunk.splitlines() if line.strip()]
        if lines:
            stanzas.append(lines)
    return stanzas


def parse_handout_note(path: Path) -> Handout:
    front, body = split_front_matter(path.read_text(encoding="utf-8"))
    sections = split_sections(COMMENT.sub("", body))
    text = sections.get("Text", "")
    if not text.strip():
        raise ValueError(f"{path.name} has no text: add a '## Text' section")
    stanzas = verse_stanzas(text)
    warnings = []

    margins: dict[int, dict[str, list[Glyph]]] = {}
    for entry in front.get("margins") or []:
        number = int(entry.get("stanza", 0))
        if not 1 <= number <= len(stanzas):
            warnings.append(f"Margin drawing for stanza {number}, but the text has {len(stanzas)} stanzas; skipped.")
            continue
        sides = margins.setdefault(number, {"left": [], "right": []})
        for side in ("left", "right"):
            value = entry.get(side)
            specs = value if isinstance(value, list) else [value] if value else []
            sides[side].extend(parse_glyph(spec) for spec in specs)

    return Handout(
        name=path.stem, note=str(path), title=(str(front["title"]).strip() if front.get("title") else None),
        stanzas=stanzas, margins=margins, warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def torn_edge(rng: random.Random, points_per_side: int = 40, depth: float = 0.9) -> str:
    """A CSS clip-path polygon for a sheet with ragged edges.

    Walks clockwise around the sheet's border (in percentages), nudging each
    point inward by a random amount up to `depth`.
    """
    def jag() -> float:
        return rng.uniform(0, depth)

    steps = [100 * i / points_per_side for i in range(points_per_side)]
    points = (
        [(x, jag()) for x in steps]                     # top, left to right
        + [(100 - jag(), y) for y in steps]             # right, top to bottom
        + [(100 - x, 100 - jag()) for x in steps]       # bottom, right to left
        + [(jag(), 100 - y) for y in steps]             # left, bottom to top
    )
    return "polygon(" + ", ".join(f"{x:.2f}% {y:.2f}%" for x, y in points) + ")"


def stains(rng: random.Random, count: int = 6) -> str:
    """A few soft brown blotches, as CSS radial gradients."""
    layers = []
    for _ in range(count):
        x, y, size, alpha = rng.uniform(5, 95), rng.uniform(5, 95), rng.uniform(8, 22), rng.uniform(0.06, 0.14)
        layers.append(f"radial-gradient(circle at {x:.0f}% {y:.0f}%, rgba(110, 70, 25, {alpha:.2f}) 0, transparent {size:.0f}%)")
    return ", ".join(layers)


def render_handout_html(handout: Handout) -> str:
    rng = random.Random(handout.name)              # the same handout always tears the same way
    glyph_svgs = {name: (GLYPHS_DIR / f"{name}.svg").read_text(encoding="utf-8") for name in list_glyphs()}
    tilts = [round(rng.uniform(-8, 8), 1) for _ in range(64)]
    environment = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=select_autoescape(["html", "j2"]))
    return environment.get_template("handout.html.j2").render(
        handout=handout, glyph_svgs=glyph_svgs, tilts=tilts,
        clip_path=torn_edge(rng), stains=stains(rng),
        fonts_url=FONTS_DIR.as_uri(), width=PAGE_WIDTH, height=PAGE_HEIGHT,
        font_max=FONT_MAX_PX, font_min=FONT_MIN_PX,
    )


# ---------------------------------------------------------------------------
# Plan and apply
# ---------------------------------------------------------------------------

def _handouts_dir(config: CampaignConfig) -> Path:
    if config.handouts_dir is None:
        raise RuntimeError(f"campaign.yaml for {config.name} has no 'handouts:' section")
    return config.handouts_dir


def list_handouts(config: CampaignConfig) -> list[str]:
    """Notes in the handouts folder that have a '## Text' section (the folder may hold other prep notes)."""
    folder = _handouts_dir(config)
    return sorted(path.stem for path in folder.glob("*.md")
                  if re.search(r"^##\s+Text\s*$", path.read_text(encoding="utf-8"), re.MULTILINE))


def find_handout_note(config: CampaignConfig, name: str) -> Path:
    folder = _handouts_dir(config)
    notes = {path.stem.casefold(): path for path in folder.glob("*.md")}
    if name.casefold() in notes:
        return notes[name.casefold()]
    close = difflib.get_close_matches(name.casefold(), notes, n=3)
    hint = f" Did you mean: {', '.join(notes[key].stem for key in close)}?" if close else ""
    raise FileNotFoundError(f"No handout note named '{name}' in {folder}.{hint}")


def plan_handout(config: CampaignConfig, name: str) -> HandoutPlan:
    """Render a preview of a handout into the temp folder and report on it. Never writes to the vault."""
    note = find_handout_note(config, name)
    handout = parse_handout_note(note)
    warnings = list(handout.warnings)
    slug = slugify(handout.name)
    preview_png = Path(tempfile.gettempdir()) / "matreus-previews" / f"{slug}.png"
    preview_pdf = preview_png.with_suffix(".pdf")
    report = render_png(render_handout_html(handout), preview_png, PAGE_WIDTH, PAGE_HEIGHT,
                        scale=PAGE_SCALE, pdf=preview_pdf)

    overflow = bool(report.get("overflow"))
    if overflow:
        warnings.append(f"The text doesn't fit on the page, even at {FONT_MIN_PX}px. Shorten it, or split it into two handouts.")
    output_dir = note.parent / handout.name
    output_png, output_pdf = output_dir / preview_png.name, output_dir / preview_pdf.name
    return HandoutPlan(
        name=handout.name, note=str(note), preview_png=str(preview_png), preview_pdf=str(preview_pdf),
        output_png=str(output_png), output_pdf=str(output_pdf),
        output_exists=output_png.exists() or output_pdf.exists(),
        font_px=float(report.get("font_px", FONT_MAX_PX)), overflow=overflow, warnings=warnings,
    )


def apply_handout_plan(plan: HandoutPlan, force: bool = False) -> list[str]:
    """Copy the rendered PNG and PDF into a folder next to the handout note. Returns the files written."""
    if plan.overflow:
        raise ValueError(f"Not saving {plan.name}: the text doesn't fit on the page.")
    # Check the disk now, not the plan's snapshot: files may have been written since it was made.
    if (Path(plan.output_png).exists() or Path(plan.output_pdf).exists()) and not force:
        raise FileExistsError(f"{plan.output_png} already exists. Use --force to replace it.")
    written = []
    for preview, output in ((plan.preview_png, plan.output_png), (plan.preview_pdf, plan.output_pdf)):
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(preview, output)
        written.append(output)
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-handout",
        description="Render a player handout from its vault note as aged parchment (PDF + PNG). Renders a preview only, unless --write.",
    )
    parser.add_argument("name", nargs="?", help="handout note name")
    parser.add_argument("--campaign", default="shadow-of-dragons", help="campaign slug under campaigns/")
    parser.add_argument("--write", action="store_true", help="save the PDF and PNG next to the note")
    parser.add_argument("--force", action="store_true", help="with --write, replace existing files")
    parser.add_argument("--list", action="store_true", help="list the handout notes in the vault")
    parser.add_argument("--glyphs", action="store_true", help="list the margin drawings and pigments")
    parser.add_argument("--json", action="store_true", help="print the result as JSON (for scripts and agents)")
    args = parser.parse_args(argv)
    if not (args.name or args.list or args.glyphs):
        parser.error("give a handout name, or --list, or --glyphs")

    if args.glyphs:
        data = {"glyphs": list_glyphs(), "pigments": PIGMENTS}
        print(json.dumps(data, indent=2) if args.json else
              f"Drawings: {', '.join(data['glyphs'])}\nPigments: {', '.join(PIGMENTS)} (or a hex color)")
        return 0

    try:
        config = load_campaign(args.campaign)
        if args.list:
            names = list_handouts(config)
            print(json.dumps(names, indent=2, ensure_ascii=False) if args.json else "\n".join(names))
            return 0
        plan = plan_handout(config, args.name)
        written = apply_handout_plan(plan, force=args.force) if args.write else []
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({**asdict(plan), "written": written}, indent=2, ensure_ascii=False))
        return 0
    print(f"{plan.name}: {plan.font_px}px{' (overflows)' if plan.overflow else ''}")
    print(f"  preview: {plan.preview_png}")
    for warning in plan.warnings:
        print(f"  warning: {warning}")
    if args.write:
        for path in written:
            print(f"Wrote {path}")
    else:
        print(f"Dry run. --write saves to {Path(plan.output_png).parent}{' (exists; needs --force)' if plan.output_exists else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
