"""Check and publish the wiki pages a chapter links to.

A chapter in the vault links the first mention of each character, place, or
artifact: `[[Matreus]]`, `[[Helmmar]]`. When the chapter is synced, each link
is looked up here and sorted into one of these:

- **chapter** / **party:** a page the site already has. Linked if it's on the site.
- **publish:** a wiki note that passed its checks. It's published to the
  `linked_pages` collection (`/wiki/<name>/`) and linked.
- **blocked:** a wiki note that failed a check (no Vault-only line, still marked
  #placeholder, nothing public yet). Not published; the link is plain text.
- **wip:** the note is tagged `#wip`: the DM isn't ready to show it to players.
  The link stays in the vault (so it's flagged again next time) but is plain
  text on the site. This applies to party and other pages too.
- **excluded:** in a folder that's never published this way (e.g. regions).
- **missing:** no note by that name.

Everything that isn't linked becomes plain text, so a reader never meets a
broken link. Linked pages have no menu or landing page; following a link from
the story is the only way to reach them.

What a linked page publishes is everything above its Vault-only line: the
portrait, the italic infobox lines (as taglines), the intro, and its sections,
with the AI callout on Campaign Notes. A note with no Vault-only line is
never published, which keeps notes that are all DM material (a dungeon key,
say) off the site even if a chapter links to them.

Pages are checked, never edited. Warnings point out what the DM may want to
update, such as Campaign Notes with no bullet for the chapter being synced.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

from matreus.chapters import (
    HEADING_NUMBER, IMAGE_SUFFIXES, ROMAN_TITLE, ImagePlan, find_site_chapter,
    find_vault_file, roman_to_int, slugify, split_front_matter, strip_wikilinks,
)
from matreus.config import CampaignConfig, WikiCategory
from matreus.images import web_filename
from matreus.links import find_note, link_wikilinks
from matreus.pages import VaultPage, parse_vault_text, render_site_page
from matreus.style import apply_style
from matreus import visibility

# Template text that means a part of the note hasn't been written yet.
# (A placeholder portrait description has its own check, below.)
TEMPLATE_LEFTOVERS = ("Logline with", "*insert*")
PLACEHOLDER_ALT = {"description", "short description of the picture"}
SECTION_HEADINGS = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


@dataclass
class LinkedPagePlan:
    name: str                   # as linked in the chapter
    status: str                 # publish, blocked, wip, excluded, missing, chapter, party
    vault_file: str | None
    url: str | None             # where links to it point; None means plain text
    site_file: str | None = None
    is_new_page: bool = False
    changed: bool = False
    diff: str = ""
    new_text: str = ""
    images: list[ImagePlan] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)   # why it's blocked
    warnings: list[str] = field(default_factory=list)   # worth a look, but it still publishes
    held_back: list[str] = field(default_factory=list)


def plan_linked_pages(config: CampaignConfig, names: list[str], chapter_numeral: str) -> list[LinkedPagePlan]:
    """Sort each linked name, check the wiki notes, and render the ones that pass."""
    plans: list[LinkedPagePlan] = []
    pages: dict[str, VaultPage] = {}
    for name in names:
        plan, page = _sort_link(config, name, chapter_numeral)
        plans.append(plan)
        if page is not None:
            pages[name] = page

    # Pages link to each other only if both are on the site.
    urls = link_urls(plans)
    for plan in plans:
        if plan.status == "publish":
            _render(config, plan, pages[plan.name], urls)
    return plans


def link_urls(plans: list[LinkedPagePlan]) -> dict[str, str]:
    """Note name (lowercase) -> site URL, for every link that should be a real link."""
    return {plan.name.lower(): plan.url for plan in plans if plan.url}


# ---------------------------------------------------------------------------
# Sorting and checks
# ---------------------------------------------------------------------------

def is_wip(note: Path) -> bool:
    """True if the note is tagged #wip (outside %% comments): the DM isn't ready to show it."""
    return visibility.is_wip(note.read_text(encoding="utf-8"))


def _sort_link(config: CampaignConfig, name: str, numeral: str) -> tuple[LinkedPagePlan, VaultPage | None]:
    linked = config.linked_pages
    note = find_note(config.vault, name)
    if note is None:
        return LinkedPagePlan(name, "missing", None, None), None
    plan = LinkedPagePlan(name, "", str(note), None)

    # A note that can't be read (not UTF-8, broken frontmatter) is held back, never guessed at.
    try:
        text = note.read_text(encoding="utf-8")
        split_front_matter(text)
    except (UnicodeDecodeError, ValueError) as error:
        plan.status = "blocked"
        plan.problems.append(f"Can't read the note: {error}")
        return plan, None

    # A #wip note stays plain text wherever it lives, even if an older copy is on the site.
    if visibility.is_wip(text):
        plan.status = "wip"
        return plan, None

    if note.is_relative_to(config.story_dir):
        plan.status = "chapter"
        chapter = ROMAN_TITLE.match(note.stem)
        site_file = find_site_chapter(config.chapters_dir, roman_to_int(chapter.group(1))) if chapter else None
        if site_file:
            plan.url = f"/chapters/{site_file.stem}/"
        return plan, None

    for category in config.wiki.values():
        if note.is_relative_to(category.vault_dir):
            plan.status = "party" if category.name == "party" else category.name
            plan.url = _category_url(category, note)
            return plan, None

    relative = note.relative_to(config.vault).as_posix()
    if linked is None or visibility.is_excluded(relative, linked.exclude_dirs):
        plan.status = "excluded"
        return plan, None

    page = _check_note(config, note, numeral, plan)
    plan.status = "blocked" if plan.problems else "publish"
    if plan.status == "publish":
        plan.url = f"{linked.url}/{slugify(note.stem)}/"
    return plan, page


def _category_url(category: WikiCategory, note: Path) -> str | None:
    """The URL of a page in a wiki category, if it's already on the site."""
    if category.landing_note and note.stem.lower() == category.landing_note.lower():
        return f"/{category.name}/" if category.landing_file and category.landing_file.exists() else None
    slug = slugify(note.stem)
    return f"/{category.name}/{slug}/" if (category.site_dir / f"{slug}.md").exists() else None


def _check_note(config: CampaignConfig, note: Path, numeral: str, plan: LinkedPagePlan) -> VaultPage | None:
    """Parse the public part of a note and record anything that blocks it or needs a look."""
    text = note.read_text(encoding="utf-8").replace("\r\n", "\n")
    _, body = split_front_matter(text)
    split = visibility.split_vault_only(body)
    if split is None:
        plan.problems.append("No Vault-only line, so there's no telling which part is public. Add the line from the template.")
        return None
    public, _private = split
    visible = visibility.strip_comments(public)
    if visibility.has_placeholder(visible):
        plan.problems.append("Still marked #placeholder above the Vault-only line.")

    linked = config.linked_pages
    # Every section above the Vault-only line is public.
    headings = [HEADING_NUMBER.sub("", match.group(1)).strip() for match in SECTION_HEADINGS.finditer(visible)]
    category = WikiCategory(
        name="wiki", vault_dir=note.parent, site_dir=linked.site_dir,
        publish_details=[], publish_sections=headings,
        ai_sections=linked.ai_sections, ai_note=linked.ai_note, publish_taglines=True,
    )
    page = parse_vault_text(public, note.stem, category, keep_links=True)
    if not page.intro and not page.sections and not page.taglines:
        plan.problems.append("Nothing public to show yet: no intro, infobox lines, or sections with text.")

    notes = next((body for heading, body in page.sections if heading.lower() == "campaign notes"), "")
    if not notes:
        plan.warnings.append("No Campaign Notes yet.")
    elif f"Chapter {numeral}" not in notes:
        plan.warnings.append(f"Campaign Notes has no bullet for Chapter {numeral}: is it up to date?")
    for leftover in TEMPLATE_LEFTOVERS:
        if leftover in visible:
            plan.warnings.append(f"Template text still in the note: '{leftover}'")
    if page.portrait and (page.portrait["alt"] or "").strip().lower() in PLACEHOLDER_ALT:
        plan.warnings.append("The portrait's alt text is still a placeholder; publishing a generic description instead.")
        page.portrait["alt"] = None
    plan.warnings += page.warnings
    plan.held_back = page.held_back
    return page


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def _render(config: CampaignConfig, plan: LinkedPagePlan, page: VaultPage, urls: dict[str, str]) -> None:
    linked = config.linked_pages
    page.title = apply_style(page.title)
    page.summary = apply_style(strip_wikilinks(page.summary))   # front matter is plain text
    page.taglines = [apply_style(line) for line in page.taglines]
    page.intro = link_wikilinks(apply_style(page.intro), urls)
    page.sections = [(apply_style(h), link_wikilinks(apply_style(b), urls)) for h, b in page.sections]

    portrait = None
    if page.portrait:
        source = find_vault_file(config.vault, page.portrait["name"])
        if source is None or source.suffix.lower() not in IMAGE_SUFFIXES:
            plan.warnings.append(f"Portrait '{page.portrait['name']}' not found in the vault; publishing without one.")
            plan.images.append(ImagePlan("portrait", None, None, None, "missing"))
        else:
            output = config.images_dir / "wiki" / web_filename(source.name)
            url = f"{config.images_url}/wiki/{output.name}"
            fresh = output.exists() and output.stat().st_mtime >= source.stat().st_mtime
            plan.images.append(ImagePlan("portrait", str(source), str(output), url, "unchanged" if fresh else "convert"))
            alt = apply_style(page.portrait["alt"]) if page.portrait["alt"] else f"Picture of {page.title}"
            portrait = {"src": url, "alt": alt}
            if page.portrait.get("caption"):
                portrait["caption"] = apply_style(page.portrait["caption"])

    site_file = linked.site_dir / f"{slugify(page.title)}.md"
    plan.site_file = str(site_file)
    plan.is_new_page = not site_file.exists()
    old_text = "" if plan.is_new_page else site_file.read_text(encoding="utf-8").replace("\r\n", "\n")
    existing_front = split_front_matter(old_text)[0] if old_text else {}
    plan.new_text = render_site_page(
        page, portrait, existing_front, ai_sections=linked.ai_sections, ai_note=linked.ai_note,
    )
    plan.changed = old_text != plan.new_text
    plan.diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True), plan.new_text.splitlines(keepends=True),
        fromfile=f"site/{site_file.name}", tofile=f"vault/{Path(plan.vault_file).name}",
    ))
