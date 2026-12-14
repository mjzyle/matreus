"""Sync the site's home page from a note in the Obsidian vault.

The home page is a short welcome plus the campaign's current status (next
session, where the story stands, the party's level, the current chapter). It
changes after every session, so it's written in the vault like everything else
(`home:` in campaign.yaml) instead of by hand in the site repo.

The note looks like this:

    Welcome to the campaign!

    >Next session: *November 16th on Discord*
    >Current chapter: *[[VI. The Pilgrims Path]]*

    Access the [virtual tabletop](https://example.com).

- **Status lines** (`>Label: *value*`) become a table, one row each.
- **Links to chapters** (`[[V. The Blood Crusade]]`) become links to that chapter's
  page, if it's on the site. A chapter that isn't on the site yet stays plain text.
  Other `[[wikilinks]]` become plain text, as on every other page.
- **Everything else** is published as written, after the style rules. `%%` comments
  are left out, and so is everything below a `Vault only` comment.
- A status line or paragraph still tagged `#placeholder` is held back.
- A `## Site Footer` section (above the Vault-only line) isn't shown on the home
  page. It becomes the footer on every page of the site, written to a data file
  (`footer_file`, e.g. docs/_data/footer.yml) that the site's footer reads.

The page's front matter (layout, title, permalink) is kept as it is on the site.

`plan_home` never writes anything; `apply_home_plan` does. The CLI is a dry run
unless given --write:

    matreus-sync-home            # show what would change
    matreus-sync-home --json     # same, machine-readable
    matreus-sync-home --write    # write the home page
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from matreus.chapters import (
    COMMENT, ROMAN_TITLE, TAG_LINE, VAULT_ONLY, WIKILINK, IndentedDumper, find_site_chapter,
    roman_to_int, split_front_matter, strip_wikilinks,
)
from matreus.config import CampaignConfig, load_campaign
from matreus.pages import DETAIL_LINE, PLACEHOLDER, WRAPPING_EMPHASIS
from matreus.style import apply_style

# `## Site Footer` and everything up to the next `## ` heading.
FOOTER_SECTION = re.compile(r"^##\s+Site Footer\s*$(.*?)(?=^##\s|\Z)", re.IGNORECASE | re.MULTILINE | re.DOTALL)


@dataclass
class HomePlan:
    vault_file: str
    site_file: str
    is_new_page: bool
    changed: bool
    diff: str
    new_text: str
    status: list[dict]          # [{"label": "Next session", "value": "..."}], as published
    held_back: list[str]
    warnings: list[str] = field(default_factory=list)
    footer_file: str | None = None   # None: no footer section to publish, so the file is left alone
    footer_changed: bool = False
    footer_diff: str = ""
    footer_text: str = ""            # the data file's new contents


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------

def link_chapters(text: str, chapters_dir: Path, warnings: list[str]) -> str:
    """[[V. The Blood Crusade]] -> a link to that chapter's site page; other wikilinks -> plain text.

    Chapters are matched by number, because a site file keeps its original name
    even if the chapter is renamed in the vault.
    """
    def replace(match: re.Match) -> str:
        target, alias = match.group(1).rsplit("/", 1)[-1], match.group(2)
        chapter = ROMAN_TITLE.match(target)
        if not chapter:
            return strip_wikilinks(match.group(0))
        label = alias or chapter.group(2)
        site_file = find_site_chapter(chapters_dir, roman_to_int(chapter.group(1)))
        if site_file is None:
            warnings.append(f"'{target}' isn't on the site yet, so it's published as plain text. Sync the chapter first to link it.")
            return label
        return f"[{label}]({{{{ '/chapters/{site_file.stem}/' | relative_url }}}})"
    return WIKILINK.sub(replace, text)


# ---------------------------------------------------------------------------
# Planning and rendering
# ---------------------------------------------------------------------------

def render_home(front: dict, blocks: list[str]) -> str:
    front_text = yaml.dump(
        front, Dumper=IndentedDumper, sort_keys=False, allow_unicode=True, width=1000,
    ).strip()
    return f"---\n{front_text}\n---\n\n" + "\n\n".join(blocks) + "\n"


def plan_home(config: CampaignConfig) -> HomePlan:
    """Work out what syncing the home page would change, without writing anything."""
    if config.home_note is None or config.home_file is None:
        raise ValueError("No home page configured: add `home:` to campaign.yaml.")
    if not config.home_note.exists():
        raise FileNotFoundError(f"No home note at {config.home_note}")

    text = config.home_note.read_text(encoding="utf-8").replace("\r\n", "\n")
    _, body = split_front_matter(text)
    cut = VAULT_ONLY.search(body)
    held_back: list[str] = []
    warnings: list[str] = []
    if cut and FOOTER_SECTION.search(body, cut.start()):
        warnings.append("The Site Footer section is below the Vault-only line, so it isn't published. Move it above the line to publish it.")
    body = COMMENT.sub("", body[:cut.start()] if cut else body)

    # The footer section is published on every page, not in the home page's text.
    footer = FOOTER_SECTION.search(body)
    footer_body = None
    if footer:
        body = body[:footer.start()] + body[footer.end():]
        footer_body = footer.group(1).strip()
        if PLACEHOLDER.search(footer_body):
            held_back.append("footer (still marked #placeholder)")
            footer_body = None
        elif not footer_body:
            held_back.append("footer (empty)")
            footer_body = None

    # Group lines into blocks: runs of status lines become one table, and the
    # rest are paragraphs separated by blank lines.
    blocks: list[str] = []
    status: list[dict] = []
    table: list[dict] = []
    paragraph: list[str] = []

    def flush() -> None:
        if table:
            blocks.append("\n".join(f"| **{row['label']}** | {row['value']} |" for row in table))
            table.clear()
        if paragraph:
            block = "\n".join(paragraph).strip()
            if PLACEHOLDER.search(block):
                held_back.append(f"paragraph (still marked #placeholder): {block[:40]}")
            elif block:
                blocks.append(link_chapters(apply_style(block), config.chapters_dir, warnings))
            paragraph.clear()

    for line in body.split("\n"):
        detail = DETAIL_LINE.match(line)
        if detail:
            if paragraph:
                flush()
            label, raw = detail.group(1).strip(), detail.group(2).strip()
            if PLACEHOLDER.search(raw):
                held_back.append(f"status: {label} (still marked #placeholder)")
                continue
            # Unwrap the italics before linking, so a link isn't left inside them.
            value = link_chapters(apply_style(_unwrap(raw)), config.chapters_dir, warnings)
            if value:
                row = {"label": apply_style(label), "value": value}
                table.append(row)
                status.append(row)
            else:
                held_back.append(f"status: {label} (empty)")
        elif not line.strip():
            flush()
        elif TAG_LINE.match(line):
            continue
        else:
            if table:
                flush()
            paragraph.append(line)
    flush()

    if not blocks:
        warnings.append("Nothing to publish: the home note has no text or status lines.")

    site_file = config.home_file
    is_new = not site_file.exists()
    if is_new:
        old_text = ""
        front = {"layout": "page", "title": config.name, "permalink": "/"}
    else:
        old_text = site_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        front, _ = split_front_matter(old_text)

    new_text = render_home(front, blocks)
    diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
        fromfile=f"site/{site_file.name}", tofile=f"vault/{config.home_note.name}",
    ))
    plan = HomePlan(
        vault_file=str(config.home_note), site_file=str(site_file), is_new_page=is_new,
        changed=old_text != new_text, diff=diff, new_text=new_text,
        status=status, held_back=held_back, warnings=warnings,
    )
    if footer_body is not None:
        if config.home_footer_file is None:
            warnings.append("The note has a Site Footer section, but no footer_file is configured under home: in campaign.yaml.")
        else:
            _plan_footer(plan, config.home_footer_file, apply_style(strip_wikilinks(footer_body)))
    return plan


def render_footer(text: str) -> str:
    """The footer data file: a note on where it comes from, then the Markdown text."""
    lines = "".join(f"  {line}\n" if line.strip() else "\n" for line in text.split("\n"))
    return (
        "# Written by matreus-sync-home from the vault's Home.md (## Site Footer). Edit it there.\n"
        "text: |\n" + lines
    )


def _plan_footer(plan: HomePlan, footer_file: Path, text: str) -> None:
    old_text = footer_file.read_text(encoding="utf-8").replace("\r\n", "\n") if footer_file.exists() else ""
    plan.footer_file = str(footer_file)
    plan.footer_text = render_footer(text)
    plan.footer_changed = old_text != plan.footer_text
    plan.footer_diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True), plan.footer_text.splitlines(keepends=True),
        fromfile=f"site/{footer_file.name}", tofile=f"vault/{Path(plan.vault_file).name} (Site Footer)",
    ))


def _unwrap(value: str) -> str:
    """'*[[V. The Blood Crusade]]*' -> '[[V. The Blood Crusade]]'. Wikilinks are kept for link_chapters."""
    match = WRAPPING_EMPHASIS.match(value)
    return match.group(2).strip() if match else value


def apply_home_plan(plan: HomePlan) -> list[str]:
    """Write the home page and the footer data file, if they changed. Returns the files written."""
    written = []
    for changed, path, text in [
        (plan.changed, plan.site_file, plan.new_text),
        (plan.footer_changed, plan.footer_file, plan.footer_text),
    ]:
        if changed:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(text, encoding="utf-8", newline="\n")
            written.append(path)
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-sync-home",
        description="Sync the site's home page from the vault's home note. Dry run unless --write. Never commits or pushes.",
    )
    parser.add_argument("--campaign", default="shadow-of-dragons", help="campaign slug under campaigns/")
    parser.add_argument("--write", action="store_true", help="write the home page into the site repo")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON (for scripts and agents)")
    args = parser.parse_args(argv)

    try:
        plan = plan_home(load_campaign(args.campaign))
        written = apply_home_plan(plan) if args.write else []
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.json:
        report = asdict(plan)
        report.pop("new_text")
        report.pop("footer_text")
        report["written"] = written
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    print("Home page")
    print(f"  vault: {plan.vault_file}")
    print(f"  site:  {plan.site_file}{' (new page)' if plan.is_new_page else ''}")
    print(f"  page:  {'changes' if plan.changed else 'no changes'}")
    if plan.footer_file:
        print(f"  footer: {plan.footer_file} ({'changes' if plan.footer_changed else 'no changes'})")
    for row in plan.status:
        print(f"  status: {row['label']}: {row['value']}")
    for item in plan.held_back:
        print(f"  held back (not published): {item}")
    for warning in plan.warnings:
        print(f"  warning: {warning}")
    if args.write:
        print("Wrote:" if written else "Nothing to write.")
        for path in written:
            print(f"  {path}")
    else:
        for diff in (plan.diff, plan.footer_diff):
            if diff:
                print()
                print(diff)
    return 0


if __name__ == "__main__":
    sys.exit(main())
