"""Sync a wiki page (e.g. a party member) from the Obsidian vault to the local campaign site.

Wiki categories are listed under `wiki:` in campaign.yaml. Each one maps a vault
folder (Party/) to a Jekyll collection in the site repo (docs/_party/).

Notes in these folders mix player-facing material with DM-only material, so only
approved parts of a note are published:

- **Summary:** the note's first line, if it's in italics (`*A Wood Elf druid...*`).
  Shown under the page title.
- **Portrait:** an image embed before the first heading.
- **Details:** infobox lines (`>Race: *Wood Elf*`) whose field is in `publish_details`.
- **Intro:** any other text before the first heading.
- **Sections:** `## ` sections whose heading is in `publish_sections`. Those also in
  `player_sections` (written by players) are wrapped in a card labelled `player_label`.
  Those in `ai_sections` (drafted by AI, e.g. Campaign Notes) get the `ai_note`
  callout above their text. An approved section with no text yet is left out.

Everything else (other infobox fields, other sections) is left out and listed
in the plan so a reviewer can see what was held back. So is any summary, intro,
section, or detail value that still contains a `#placeholder` tag (draft text
not yet rewritten).

A category can also have a landing note (`landing_note`, e.g. "Five Iron Legends"
for the party). It follows the same rules but becomes the category's landing
page (`landing_file`, served at /<category>/), which the site layout fills with
a card for every page in the collection.

`plan_page` never writes anything; `apply_page_plan` does. The CLI is a dry run
unless given --write:

    matreus-sync-page party Celeana            # show what would change
    matreus-sync-page party Celeana --json     # same, machine-readable
    matreus-sync-page party Celeana --write    # convert the portrait and write the page
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from matreus.chapters import (
    COMMENT, EMBED, HEADING_NUMBER, IMAGE_SUFFIXES, INLINE_TAG, MARKDOWN_IMAGE, TAG_LINE,
    ImagePlan, IndentedDumper, find_vault_file, parse_image, slugify, split_front_matter,
    strip_wikilinks,
)
from matreus.config import CampaignConfig, WikiCategory, load_campaign
from matreus.images import optimize_image, web_filename
from matreus.style import apply_style
from matreus.visibility import PLACEHOLDER

SECTION_HEADING = re.compile(r"^##\s+(.+?)\s*$")       # only `## `; `### ` stays inside a section
DETAIL_LINE = re.compile(r"^>\s*([^:]+?)\s*:\s*(.*?)\s*$")
WRAPPING_EMPHASIS = re.compile(r"^([*_])(.+)\1$")
# An all-italic line, optionally followed by tags: `*A Wood Elf druid.* #placeholder`.
# Tags are kept so the usual "inline tag will be published" warning still fires.
# Draft text waiting for a rewrite is tagged #placeholder in the vault (matreus.visibility).
# A summary, intro, or section containing the tag is held back until the tag is gone.
SUMMARY_LINE = re.compile(r"^(?:\*(?!\*)(.+?)\*|_(.+?)_)((?:\s+#[A-Za-z][\w/-]*)*)\s*$")


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class VaultPage:
    title: str
    summary: str                # one or two italic sentences under the title; "" if none
    portrait: dict | None       # {"name": ..., "alt": ...} from the embed
    details: list[dict]         # [{"label": "Race", "value": "Wood Elf"}], approved fields only
    intro: str
    sections: list[tuple[str, str]]  # (heading, body), approved sections only
    held_back: list[str]        # what was left out, e.g. "detail: Player name"
    tags: list[str]
    warnings: list[str] = field(default_factory=list)
    taglines: list[str] = field(default_factory=list)  # unlabelled infobox lines, if the category publishes them


@dataclass
class PagePlan:
    category: str
    title: str
    is_landing: bool            # the category's landing page rather than a collection page
    vault_file: str
    site_file: str
    is_new_page: bool
    changed: bool
    diff: str
    new_text: str
    images: list[ImagePlan]
    held_back: list[str]
    warnings: list[str]


# ---------------------------------------------------------------------------
# Vault parsing
# ---------------------------------------------------------------------------

def find_vault_page(category: WikiCategory, name: str) -> Path:
    for path in sorted(category.vault_dir.glob("*.md")):
        if path.stem.lower() == name.lower():
            return path
    raise FileNotFoundError(f"No note named '{name}' in {category.vault_dir}")


def clean_value(text: str) -> str:
    """'*Half-[[Wood Elf]]*' -> 'Half-Wood Elf'."""
    text = strip_wikilinks(text).strip()
    match = WRAPPING_EMPHASIS.match(text)
    return match.group(2).strip() if match else text


def parse_vault_page(path: Path, category: WikiCategory, keep_links: bool = False) -> VaultPage:
    """Read a wiki note. With keep_links, [[wikilinks]] are left in the text for the caller to resolve."""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return parse_vault_text(text, path.stem, category, keep_links)


def parse_vault_text(text: str, title: str, category: WikiCategory, keep_links: bool = False) -> VaultPage:
    unlink = (lambda value: value) if keep_links else strip_wikilinks
    front, body = split_front_matter(text)
    # Comments are never published, but a "%% PLACEHOLDER ... %%" comment flags
    # draft text the tag can't mark, like a portrait's alt text.
    flagged_comments = [c for c in COMMENT.findall(body) if "PLACEHOLDER" in c]
    body = COMMENT.sub("", body)
    lines = [line for line in body.split("\n") if not TAG_LINE.match(line)]

    page = VaultPage(
        title=title, summary="", portrait=None, details=[], intro="", sections=[],
        held_back=[], tags=list(front.get("tags") or []),
    )
    for comment in flagged_comments:
        page.warnings.append(f"Placeholder comment still in the note: {comment.strip('% ').strip()}")
    allowed_details = {name.lower() for name in category.publish_details}
    allowed_sections = {name.lower() for name in category.publish_sections}

    # Split into the preamble (before the first `## `) and sections.
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    for line in lines:
        heading = SECTION_HEADING.match(line)
        if heading:
            sections.append((HEADING_NUMBER.sub("", heading.group(1)).strip(), []))
        elif sections:
            sections[-1][1].append(line)
        else:
            preamble.append(line)

    # The first line of text, if it's all italics, is the summary.
    first = next((i for i, line in enumerate(preamble) if line.strip()), None)
    summary = SUMMARY_LINE.match(preamble[first].strip()) if first is not None else None
    if summary:
        text = unlink((summary.group(1) or summary.group(2)) + summary.group(3))
        if PLACEHOLDER.search(text):
            page.held_back.append("summary (still marked #placeholder)")
        else:
            page.summary = text
            for tag in sorted(set(INLINE_TAG.findall(text))):
                page.warnings.append(f"'summary': inline tag {tag} will be published as text.")
        preamble = preamble[first + 1:]

    intro_lines = []
    previous = ""
    for line in preamble:
        detail = DETAIL_LINE.match(line)
        follows_portrait = page.portrait is not None and (EMBED.match(previous) or MARKDOWN_IMAGE.match(previous))
        previous = line
        if (EMBED.match(line) or MARKDOWN_IMAGE.match(line)) and page.portrait is None:
            image = parse_image(line)
            page.portrait = {"name": image.name, "alt": image.alt}
        elif follows_portrait and line.strip() and not line.startswith(">"):
            # A line directly under the portrait (no blank line between) is its caption, e.g. an art credit.
            # An all-italic caption is unwrapped, as in chapters; inline italics (a book title) stay.
            caption = strip_wikilinks(line.strip())
            wrapped = WRAPPING_EMPHASIS.match(caption)
            page.portrait["caption"] = wrapped.group(2).strip() if wrapped else caption
        elif category.publish_taglines and line.startswith(">"):
            _add_tagline(page, line[1:].strip())
        elif detail:
            label, value = detail.group(1).strip(), clean_value(detail.group(2))
            if PLACEHOLDER.search(value):
                page.held_back.append(f"detail: {label} (still marked #placeholder)")
            elif label.lower() in allowed_details and value:
                page.details.append({"label": label, "value": value})
            else:
                page.held_back.append(f"detail: {label}")
        elif line.startswith(">"):
            page.held_back.append(f"quote line: {line.strip()[:40]}")
        else:
            intro_lines.append(line)
    if any(PLACEHOLDER.search(line) for line in intro_lines):
        page.held_back.append("intro (still marked #placeholder)")
    else:
        page.intro = _clean_body(intro_lines, "intro", page.warnings, unlink)

    for heading, body_lines in sections:
        if heading.lower() not in allowed_sections:
            page.held_back.append(f"section: {heading}")
        elif any(PLACEHOLDER.search(line) for line in body_lines):
            page.held_back.append(f"section: {heading} (still marked #placeholder)")
        elif not "".join(body_lines).strip():
            page.held_back.append(f"section: {heading} (empty)")
        else:
            page.sections.append((strip_wikilinks(heading), _clean_body(body_lines, heading, page.warnings, unlink)))
    return page


def _add_tagline(page: VaultPage, raw: str) -> None:
    """`*Lady of [[Ashenford]]*` -> "Lady of Ashenford". Taglines are plain text, so emphasis is dropped."""
    if PLACEHOLDER.search(raw):
        page.held_back.append(f"tagline (still marked #placeholder): {raw[:40]}")
        return
    if raw.count("*") % 2:
        page.warnings.append(f"Unbalanced * in infobox line: >{raw}")
    text = strip_wikilinks(raw).replace("*", "").replace("_", " ").strip()
    text = re.sub(r"\s+", " ", text)
    if text:
        page.taglines.append(text)


def _clean_body(lines: list[str], where: str, warnings: list[str], unlink=strip_wikilinks) -> str:
    kept = []
    for line in lines:
        if EMBED.match(line) or MARKDOWN_IMAGE.match(line):
            warnings.append(f"'{where}': image skipped (only the portrait is published): {line.strip()}")
            continue
        kept.append(line)
    body = unlink("\n".join(kept).strip())
    body = re.sub(r"\n{3,}", "\n\n", body)
    for tag in sorted(set(INLINE_TAG.findall(body))):
        warnings.append(f"'{where}': inline tag {tag} will be published as text.")
    return body


# ---------------------------------------------------------------------------
# Planning and rendering
# ---------------------------------------------------------------------------

def render_section(
    heading: str, body: str, player_label: str | None = None, ai_note: str | None = None,
) -> str:
    """A `## ` section. A player-written section's text goes on a labelled card below its heading.

    The card is HTML with markdown="1", which tells kramdown (the site's
    Markdown engine) to keep parsing the Markdown inside it. An AI-drafted
    section gets a short callout between its heading and its text.
    """
    if ai_note:
        return (
            f"## {heading}\n\n"
            f'<p class="ai-note">{html.escape(ai_note, quote=False)}</p>\n\n'
            f"{body}"
        )
    if player_label is None:
        return f"## {heading}\n\n{body}"
    return (
        f"## {heading}\n\n"
        '<div class="player-card" markdown="1">\n\n'
        f'<p class="player-card-label">{html.escape(player_label, quote=False)}</p>\n\n'
        f"{body}\n\n"
        "</div>"
    )


def render_site_page(
    page: VaultPage, portrait: dict | None, existing_front: dict, extra_front: dict | None = None,
    player_sections: list[str] | None = None, player_label: str = "",
    ai_sections: list[str] | None = None, ai_note: str = "",
) -> str:
    """Build the site markdown. Title, portrait, and details come from the vault; other front matter keys are kept."""
    front: dict = {"title": page.title, **(extra_front or {})}
    if page.summary:
        front["summary"] = page.summary
    if portrait:
        front["portrait"] = portrait
    if page.details:
        front["details"] = page.details
    if page.taglines:
        front["taglines"] = page.taglines
    for key, value in existing_front.items():
        if key not in front and key not in ("summary", "portrait", "details", "taglines"):
            front[key] = value

    front_text = yaml.dump(
        front, Dumper=IndentedDumper, sort_keys=False, allow_unicode=True, width=1000,
    ).strip()
    parts = [page.intro] if page.intro else []
    player_written = {name.lower() for name in player_sections or []}
    ai_written = {name.lower() for name in ai_sections or []}
    for heading, body in page.sections:
        label = player_label if heading.lower() in player_written else None
        note = ai_note if heading.lower() in ai_written else None
        parts.append(render_section(heading, body, label, note))
    return f"---\n{front_text}\n---\n\n" + "\n\n".join(parts) + "\n"


def plan_page(config: CampaignConfig, category_name: str, name: str) -> PagePlan:
    """Work out everything a sync would change, without writing anything."""
    if category_name not in config.wiki:
        known = ", ".join(sorted(config.wiki)) or "none"
        raise ValueError(f"Unknown wiki category '{category_name}' (configured: {known})")
    category = config.wiki[category_name]

    vault_file = find_vault_page(category, name)
    page = parse_vault_page(vault_file, category)
    warnings = list(page.warnings)
    if "in-progress" in page.tags:
        warnings.append("The vault note is tagged in-progress.")
    if not page.intro and not page.sections and not page.details:
        warnings.append("Nothing to publish: no intro text, approved details, or approved sections.")

    # Style rules apply to everything that gets published.
    page.title = apply_style(page.title)
    page.summary = apply_style(page.summary)
    page.intro = apply_style(page.intro)
    page.sections = [(apply_style(h), apply_style(b)) for h, b in page.sections]
    for detail in page.details:
        detail["value"] = apply_style(detail["value"])

    images, portrait = [], None
    if page.portrait:
        source = find_vault_file(config.vault, page.portrait["name"])
        if source is None or source.suffix.lower() not in IMAGE_SUFFIXES:
            warnings.append(f"Portrait '{page.portrait['name']}' not found in the vault; publishing without one.")
            images.append(ImagePlan("portrait", None, None, None, "missing"))
        else:
            output = config.images_dir / category.name / web_filename(source.name)
            url = f"{config.images_url}/{category.name}/{output.name}"
            fresh = output.exists() and output.stat().st_mtime >= source.stat().st_mtime
            images.append(ImagePlan("portrait", str(source), str(output), url, "unchanged" if fresh else "convert"))
            alt = apply_style(page.portrait["alt"]) if page.portrait["alt"] else f"Portrait of {page.title}"
            portrait = {"src": url, "alt": alt}
            if page.portrait.get("caption"):
                portrait["caption"] = apply_style(page.portrait["caption"])

    # The landing note becomes a regular Jekyll page at /<category>/; every
    # other note becomes a page in the category's collection.
    is_landing = bool(category.landing_note) and vault_file.stem.lower() == category.landing_note.lower()
    extra_front = None
    if is_landing:
        if category.landing_file is None:
            raise ValueError(f"'{vault_file.stem}' is the landing note for '{category.name}', but no landing_file is configured")
        site_file = category.landing_file
        extra_front = {"layout": "landing", "lists": category.name, "permalink": f"/{category.name}/"}
    else:
        site_file = category.site_dir / f"{slugify(page.title)}.md"
    is_new = not site_file.exists()
    if is_new:
        old_text, existing_front = "", {}
    else:
        old_text = site_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        existing_front, _ = split_front_matter(old_text)

    new_text = render_site_page(
        page, portrait, existing_front, extra_front, category.player_sections, category.player_label,
        category.ai_sections, category.ai_note,
    )
    diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
        fromfile=f"site/{site_file.name}", tofile=f"vault/{vault_file.name}",
    ))
    return PagePlan(
        category=category.name, title=page.title, is_landing=is_landing,
        vault_file=str(vault_file), site_file=str(site_file),
        is_new_page=is_new, changed=old_text != new_text, diff=diff, new_text=new_text,
        images=images, held_back=page.held_back, warnings=warnings,
    )


def apply_page_plan(plan: PagePlan) -> list[str]:
    """Convert the portrait and write the page. Returns the files written."""
    written = []
    for image in plan.images:
        if image.action == "convert":
            output = Path(image.output)
            optimize_image(image.source, output.parent, overwrite=True)
            written.append(image.output)
    if plan.changed:
        site_file = Path(plan.site_file)
        site_file.parent.mkdir(parents=True, exist_ok=True)
        site_file.write_text(plan.new_text, encoding="utf-8", newline="\n")
        written.append(plan.site_file)
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-sync-page",
        description="Sync a wiki page (e.g. a party member) from the Obsidian vault into the local site repo. Dry run unless --write. Never commits or pushes.",
    )
    parser.add_argument("category", help="wiki category from campaign.yaml, e.g. party")
    parser.add_argument("name", help="note name without .md, e.g. Celeana")
    parser.add_argument("--campaign", default="shadow-of-dragons", help="campaign slug under campaigns/")
    parser.add_argument("--write", action="store_true", help="convert the portrait and write the site page")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON (for scripts and agents)")
    args = parser.parse_args(argv)

    try:
        plan = plan_page(load_campaign(args.campaign), args.category, args.name)
        written = apply_page_plan(plan) if args.write else []
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.json:
        report = asdict(plan)
        report.pop("new_text")
        report["written"] = written
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    print(f"{plan.category}: {plan.title}{' (landing page)' if plan.is_landing else ''}")
    print(f"  vault: {plan.vault_file}")
    print(f"  site:  {plan.site_file}{' (new page)' if plan.is_new_page else ''}")
    print(f"  page:  {'changes' if plan.changed else 'no changes'}")
    for image in plan.images:
        print(f"  image: [{image.action}] {image.section}: {image.source or '-'} -> {image.output or '-'}")
    for item in plan.held_back:
        print(f"  held back (not published): {item}")
    for warning in plan.warnings:
        print(f"  warning: {warning}")
    if args.write:
        print("Wrote:" if written else "Nothing to write.")
        for path in written:
            print(f"  {path}")
    elif plan.diff:
        print()
        print(plan.diff)
    return 0


if __name__ == "__main__":
    sys.exit(main())
