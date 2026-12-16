"""Sync a story chapter from the Obsidian vault to the local copy of the campaign site.

The vault is the source of truth. For one chapter, this module:

1. Parses the vault note into a title, summary, and sections (each with an
   optional image and caption), removing vault-only markup.
2. Applies the automated style rules (matreus/style.py).
3. Plans image conversions into the site's ch<N>/ folder (via matreus.images).
4. Renders the site's chapter markdown and diffs it against what's published.

`plan_chapter` never writes anything; `apply_plan` does. The CLI is a dry run
unless given --write:

    matreus-sync-chapter 5            # show what would change
    matreus-sync-chapter 5 --json     # same, machine-readable
    matreus-sync-chapter 5 --write    # convert images and write the page
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from matreus.config import CampaignConfig, load_campaign
from matreus.images import optimize_image, web_filename
from matreus.style import apply_style
# The visibility markers live in one shared module; they're imported here so
# the other sync modules can keep importing them from chapters.
from matreus.visibility import (  # noqa: F401
    COMMENT, DO_NOT_SYNC, HEADING_NUMBER, INLINE_TAG, TAG_LINE, VAULT_ONLY, cut_chapter,
)

PLACEHOLDER = "*Coming soon...*"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
VAULT_SKIP_DIRS = {".obsidian", ".trash"}

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
HEADING = re.compile(r"^#{1,2}\s+(.+?)\s*$")
EMBED = re.compile(r"^!\[\[([^\]]+)\]\]\s*$")
MARKDOWN_IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
ITALIC_LINE = re.compile(r"^(?:\*(?!\*)(.+?)\*|_(.+?)_)\s*$")
WIKILINK = re.compile(r"(?<!!)\[\[([^\]|#]*)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
EMBED_OPTION = re.compile(r"^(center|left|right|\d+(x\d+)?)$", re.IGNORECASE)
ROMAN_TITLE = re.compile(r"^([IVXLC]+)\.\s+(.+)$")
ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class SectionImage:
    name: str                   # file name (or vault-relative path) from the embed
    alt: str | None = None
    caption: str | None = None


@dataclass
class Section:
    title: str
    body: str
    image: SectionImage | None = None


@dataclass
class VaultChapter:
    number: int
    title: str
    summary: str
    sections: list[Section]
    tags: list[str]
    warnings: list[str] = field(default_factory=list)


@dataclass
class ImagePlan:
    section: str
    source: str | None          # resolved file in the vault, None if not found
    output: str | None          # destination in the site repo
    url: str | None             # front matter src
    action: str                 # "convert", "unchanged", or "missing"


@dataclass
class ChapterPlan:
    number: int
    title: str
    vault_file: str
    site_file: str
    is_new_page: bool
    changed: bool
    diff: str
    new_text: str
    images: list[ImagePlan]
    orphaned_images: list[str]  # files in the chapter's image folder nothing references
    warnings: list[str]
    linked_pages: list = field(default_factory=list)  # LinkedPagePlan for each [[link]] (matreus.linked)


# ---------------------------------------------------------------------------
# Vault parsing
# ---------------------------------------------------------------------------

def roman_to_int(numeral: str) -> int:
    total = 0
    for char, next_char in zip(numeral, numeral[1:] + " "):
        value = ROMAN_VALUES[char]
        total += -value if ROMAN_VALUES.get(next_char, 0) > value else value
    return total


def find_vault_chapter(story_dir: Path, number: int) -> Path:
    for path in sorted(story_dir.glob("*.md")):
        match = ROMAN_TITLE.match(path.stem)
        if match and roman_to_int(match.group(1)) == number:
            return path
    raise FileNotFoundError(f"No chapter {number} in {story_dir} (expected a file like 'V. Title.md')")


def split_front_matter(text: str) -> tuple[dict, str]:
    """(frontmatter, body). Frontmatter that isn't a mapping (empty, a bare string) counts as none.

    Raises ValueError if the frontmatter can't be parsed, so a caller holds the
    note back rather than guessing which part is public.
    """
    text = text.lstrip("\ufeff")   # a byte-order mark some Windows editors add
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    try:
        front = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        problem = str(error).splitlines()[0]
        raise ValueError(f"The note's frontmatter can't be read ({problem}). Fix it in Obsidian.") from None
    return (front if isinstance(front, dict) else {}), text[match.end():]


def strip_wikilinks(text: str) -> str:
    """[[Target]] -> Target, [[Folder/Target|Alias]] -> Alias."""
    def replace(match: re.Match) -> str:
        target, alias = match.group(1), match.group(2)
        return alias if alias else target.rsplit("/", 1)[-1]
    return WIKILINK.sub(replace, text)


def parse_vault_chapter(path: Path, keep_links: bool = False) -> VaultChapter:
    """Read a chapter note. With keep_links, [[wikilinks]] stay in the summary and text for the caller to resolve."""
    unlink = (lambda value: value) if keep_links else strip_wikilinks
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    front, body = split_front_matter(text)
    body = cut_chapter(body)   # Do-not-sync cut and comments (matreus.visibility)
    lines = [line for line in body.split("\n") if not TAG_LINE.match(line)]

    match = ROMAN_TITLE.match(path.stem)
    if not match:
        raise ValueError(f"Chapter file name should look like 'V. Title.md': {path.name}")

    chapter = VaultChapter(
        number=roman_to_int(match.group(1)),
        title=match.group(2).strip(),
        summary="",
        sections=[],
        tags=list(front.get("tags") or []),
    )

    # Everything before the first heading is the summary.
    preamble: list[str] = []
    section_lines: list[tuple[str, list[str]]] = []
    for line in lines:
        heading = HEADING.match(line)
        if heading:
            section_lines.append((strip_wikilinks(HEADING_NUMBER.sub("", heading.group(1))), []))
        elif section_lines:
            section_lines[-1][1].append(line)
        else:
            preamble.append(line)

    summary = "\n".join(preamble).strip()
    italic = ITALIC_LINE.match(summary)
    chapter.summary = unlink((italic.group(1) or italic.group(2)) if italic else summary)
    if not summary:
        chapter.warnings.append("No summary found: the note should start with an italic summary line.")

    for title, body_lines in section_lines:
        if title.strip().lower() == "dm notes":
            chapter.warnings.append("A 'DM Notes' section would be published: put '%% Do not sync anything below this line %%' above it.")
        chapter.sections.append(_parse_section(title, body_lines, chapter.warnings, unlink))
    if not chapter.sections:
        chapter.warnings.append("No sections found: use '## ' headings.")
    return chapter


def _parse_section(title: str, lines: list[str], warnings: list[str], unlink=strip_wikilinks) -> Section:
    while lines and not lines[0].strip():
        lines = lines[1:]

    image = None
    if lines and (EMBED.match(lines[0]) or MARKDOWN_IMAGE.match(lines[0])):
        image = parse_image(lines[0])
        lines = lines[1:]
        if lines and ITALIC_LINE.match(lines[0]):
            italic = ITALIC_LINE.match(lines[0])
            image.caption = strip_wikilinks(italic.group(1) or italic.group(2))
            lines = lines[1:]

    kept = []
    for line in lines:
        if EMBED.match(line) or MARKDOWN_IMAGE.match(line):
            warnings.append(f"'{title}': image found mid-section and skipped (only a section's first line can be an image): {line.strip()}")
            continue
        kept.append(line)

    body = unlink("\n".join(kept).strip())
    body = re.sub(r"\n{3,}", "\n\n", body)
    if body in ("", "...", "…"):
        body = PLACEHOLDER
    for tag in sorted(set(INLINE_TAG.findall(body))):
        warnings.append(f"'{title}': inline tag {tag} will be published as text.")
    return Section(title=title, body=body, image=image)


def parse_image(line: str) -> SectionImage:
    embed = EMBED.match(line)
    if embed:
        name, *options = [part.strip() for part in embed.group(1).split("|")]
        alt = next((opt for opt in options if opt and not EMBED_OPTION.match(opt)), None)
        return SectionImage(name=name, alt=alt)
    markdown = MARKDOWN_IMAGE.match(line)
    return SectionImage(name=markdown.group(2).strip(), alt=markdown.group(1).strip() or None)


# ---------------------------------------------------------------------------
# Planning and rendering
# ---------------------------------------------------------------------------

def find_vault_file(vault: Path, name: str) -> Path | None:
    """Resolve an embed the way Obsidian does: a vault-relative path, else a file name anywhere."""
    direct = vault / name
    if direct.is_file():
        return direct
    wanted = Path(name).name.lower()
    for path in vault.rglob("*"):
        if VAULT_SKIP_DIRS.intersection(path.relative_to(vault).parts):
            continue
        if path.name.lower() == wanted and path.is_file():
            return path
    return None


def find_site_chapter(chapters_dir: Path, number: int) -> Path | None:
    matches = sorted(chapters_dir.glob(f"{number:02d}-*.md"))
    return matches[0] if matches else None


def slugify(text: str) -> str:
    """A URL-safe name: "Élodie Brûlé" -> "elodie-brule".

    Accents are dropped rather than the whole letter. A name with no Latin
    letters or digits at all (東の塔) gets a short, stable code instead of an
    empty slug, so it still has a page of its own.

    >>> slugify("Salt & Smoke Inn"), slugify("Élodie Brûlé"), slugify("東の塔")
    ('salt-smoke-inn', 'elodie-brule', 'page-7914d7f1')
    """
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return slug or "page-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


class IndentedDumper(yaml.SafeDumper):
    """Indent list items under their key (`art:\\n  - src: ...`), matching hand-written front matter."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def render_site_chapter(
    chapter: VaultChapter, art: list[dict], existing_front: dict, linked_summary: str | None = None,
) -> str:
    """Build the site markdown. Title, summary, and art come from the vault; other front matter keys are kept.

    The front matter summary is plain text (it's shown on cards); `linked_summary`,
    if given, is the same summary with links, shown at the top of the page.
    """
    front = {"title": chapter.title, "chapter": chapter.number, "summary": chapter.summary}
    while art and not art[-1]:
        art = art[:-1]
    if art:
        front["art"] = art
    for key, value in existing_front.items():
        if key not in front and key != "art":
            front[key] = value

    front_text = yaml.dump(
        front, Dumper=IndentedDumper, sort_keys=False, allow_unicode=True, width=1000,
    ).strip()
    parts = [f"*{linked_summary or chapter.summary}*"]
    parts += [f"## {section.title}\n\n{section.body}" for section in chapter.sections]
    return f"---\n{front_text}\n---\n\n" + "\n\n".join(parts) + "\n"


def plan_chapter(config: CampaignConfig, number: int) -> ChapterPlan:
    """Work out everything a sync would change, without writing anything."""
    from matreus.linked import link_urls, plan_linked_pages   # imported here: it builds on this module
    from matreus.links import link_wikilinks, wikilink_names

    vault_file = find_vault_chapter(config.story_dir, number)
    chapter = parse_vault_chapter(vault_file, keep_links=True)
    warnings = list(chapter.warnings)
    if "in-progress" in chapter.tags:
        warnings.append("The vault note is tagged in-progress.")

    # Style rules apply to everything that gets published.
    chapter.title = apply_style(chapter.title)
    chapter.summary = apply_style(chapter.summary)
    for section in chapter.sections:
        section.title = apply_style(section.title)
        section.body = apply_style(section.body)
        if section.image:
            section.image.caption = apply_style(section.image.caption) if section.image.caption else None
            section.image.alt = apply_style(section.image.alt) if section.image.alt else None

    # Each [[link]] becomes a real link if its page is on the site (or passes its
    # checks and is published with this chapter), and plain text otherwise.
    texts = [chapter.summary] + [section.body for section in chapter.sections]
    numeral = ROMAN_TITLE.match(vault_file.stem).group(1)
    linked_pages = plan_linked_pages(config, wikilink_names("\n".join(texts)), numeral)
    urls = link_urls(linked_pages)
    linked_summary = link_wikilinks(chapter.summary, urls)
    chapter.summary = strip_wikilinks(chapter.summary)
    for section in chapter.sections:
        section.body = link_wikilinks(section.body, urls)

    image_dir = config.images_dir / f"ch{number}"
    images, art, referenced = [], [], set()
    for section in chapter.sections:
        if not section.image:
            art.append({})
            continue
        source = find_vault_file(config.vault, section.image.name)
        if source is None or source.suffix.lower() not in IMAGE_SUFFIXES:
            warnings.append(f"'{section.title}': image '{section.image.name}' not found in the vault; using the placeholder.")
            images.append(ImagePlan(section.title, None, None, None, "missing"))
            art.append({})
            continue
        output = image_dir / web_filename(source.name)
        url = f"{config.images_url}/ch{number}/{output.name}"
        fresh = output.exists() and output.stat().st_mtime >= source.stat().st_mtime
        images.append(ImagePlan(section.title, str(source), str(output), url, "unchanged" if fresh else "convert"))
        referenced.add(output.name.lower())
        entry = {"src": url, "alt": section.image.alt or section.image.caption or ""}
        if section.image.caption:
            entry["caption"] = section.image.caption
        art.append(entry)

    site_file = find_site_chapter(config.chapters_dir, number)
    is_new = site_file is None
    if is_new:
        site_file = config.chapters_dir / f"{number:02d}-{slugify(chapter.title)}.md"
        old_text, existing_front = "", {}
    else:
        old_text = site_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        existing_front, _ = split_front_matter(old_text)
        if slugify(chapter.title) != site_file.stem[3:]:
            warnings.append(f"Title differs from the site file name; keeping {site_file.name} so the page URL doesn't change.")

    new_text = render_site_chapter(chapter, art, existing_front, linked_summary)
    diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
        fromfile=f"site/{site_file.name}", tofile=f"vault/{vault_file.name}",
    ))
    orphans = sorted(
        str(path) for path in image_dir.glob("*")
        if path.is_file() and path.name.lower() not in referenced
    ) if image_dir.exists() else []

    return ChapterPlan(
        number=number, title=chapter.title, vault_file=str(vault_file), site_file=str(site_file),
        is_new_page=is_new, changed=old_text != new_text, diff=diff, new_text=new_text,
        images=images, orphaned_images=orphans, warnings=warnings, linked_pages=linked_pages,
    )


def apply_plan(plan: ChapterPlan) -> list[str]:
    """Convert planned images, write the chapter page, and write each linked page that passed its checks.

    Returns the files written. Blocked, held, and other linked pages are never written.
    """
    written = []
    pages = [(plan.images, plan.changed, plan.site_file, plan.new_text)]
    pages += [
        (linked.images, linked.changed, linked.site_file, linked.new_text)
        for linked in plan.linked_pages if linked.status == "publish"
    ]
    for images, changed, site_file, new_text in pages:
        for image in images:
            if image.action == "convert":
                output = Path(image.output)
                optimize_image(image.source, output.parent, overwrite=True)
                written.append(image.output)
        if changed:
            Path(site_file).parent.mkdir(parents=True, exist_ok=True)
            Path(site_file).write_text(new_text, encoding="utf-8", newline="\n")
            written.append(site_file)
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-sync-chapter",
        description="Sync a story chapter from the Obsidian vault into the local site repo. Dry run unless --write. Never commits or pushes.",
    )
    parser.add_argument("chapter", type=int, help="chapter number, e.g. 5")
    parser.add_argument("--campaign", default="shadow-of-dragons", help="campaign slug under campaigns/")
    parser.add_argument("--write", action="store_true", help="convert images and write the site page")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON (for scripts and agents)")
    args = parser.parse_args(argv)

    try:
        plan = plan_chapter(load_campaign(args.campaign), args.chapter)
        written = apply_plan(plan) if args.write else []
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.json:
        report = asdict(plan)
        report.pop("new_text")
        for linked in report["linked_pages"]:
            linked.pop("new_text")
        report["written"] = written
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    print(f"Chapter {plan.number}: {plan.title}")
    print(f"  vault: {plan.vault_file}")
    print(f"  site:  {plan.site_file}{' (new page)' if plan.is_new_page else ''}")
    print(f"  page:  {'changes' if plan.changed else 'no changes'}")
    for image in plan.images:
        print(f"  image: [{image.action}] {image.section}: {image.source or '-'} -> {image.output or '-'}")
    for orphan in plan.orphaned_images:
        print(f"  orphaned image (not referenced; not deleted): {orphan}")
    for warning in plan.warnings:
        print(f"  warning: {warning}")
    if plan.linked_pages:
        print("  linked pages:")
    for linked in plan.linked_pages:
        where = linked.url or "plain text"
        extra = " (new page)" if linked.is_new_page else (" (changes)" if linked.changed else "")
        print(f"    [{linked.status}] {linked.name} -> {where}{extra}")
        for problem in linked.problems:
            print(f"        blocked: {problem}")
        for warning in linked.warnings:
            print(f"        warning: {warning}")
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
