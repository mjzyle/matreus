"""Render magic-item cards from item notes in the Obsidian vault.

Each item is one note in the vault's Mechanics/Items folder: frontmatter for the
header (type, rarity, attunement, charges, art, ...) and a `## Description`
section with the rules text. A `## Card Text` section, if present, is used
instead, for items whose full text is too long for a card. Other sections (like
`## DM Notes`) are never rendered.

A card is a 1920x1080 image (the same shape as a slide, for Discord screen
shares): title, header line, and rules text on the left, art on the right. Until
art is added, a placeholder symbol for the item's type stands in for it. Themes
(matreus/themes/) set the accent color and frame style.

`plan_card` renders a preview into a temp folder and never touches the vault;
`apply_card_plan` copies the preview into the vault's cards folder. The CLI is a
dry run unless given --write:

    matreus-item-card "Wand of Web"                       # preview + report
    matreus-item-card "Wand of Web" --theme smithy --json
    matreus-item-card "Wand of Web" --write               # save into the vault
    matreus-item-card --list                              # item notes found
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

from matreus.chapters import COMMENT, HEADING_NUMBER, slugify, split_front_matter, strip_wikilinks
from matreus.config import CampaignConfig, Mechanics, Rulebooks, load_campaign
from matreus.render import render_png

PACKAGE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = PACKAGE_DIR / "templates"
THEMES_DIR = PACKAGE_DIR / "themes"
FONTS_DIR = PACKAGE_DIR / "assets" / "fonts"
PLACEHOLDERS_DIR = PACKAGE_DIR / "assets" / "placeholders"

CARD_WIDTH, CARD_HEIGHT = 1920, 1080
BODY_MAX_PX = 40      # rules text starts at this size...
BODY_MIN_PX = 26      # ...and shrinks to fit, but never below this
SMALL_TEXT_PX = 30    # below this, warn that it may be hard to read on a screen share
MAX_PIPS = 20         # more charges than this are shown as a number
DEFAULT_THEME = "default"
OPAQUE_ART_SUFFIXES = {".jpg", ".jpeg"}   # no transparency, so blended onto the parchment
TEXT_SECTIONS = ["Card Text", "Description"]   # first one with text wins

SECTION_HEADING = re.compile(r"^##\s+(.+?)\s*$")
LIST_ITEM = re.compile(r"^\s*[-*+]\s+(.*)$")
# An italic phrase in Title Case, like *Scrying* or *Faerie Fire*. In 2024 rules
# text, spells are written this way, while magic items are lowercase italics
# (*bag of holding*), so these are taken to be spells.
ITALIC_PHRASE = re.compile(r"(?<![\w*])[*_](?![*_\s])([^*_]+?)(?<!\s)[*_](?![\w*])")
# 2024 rules text names creatures by their stat block: "uses the Berserker stat block".
STAT_BLOCK = re.compile(r"\bthe ((?:[A-Z][\w'-]*\s)+?)stat blocks?\b")
SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with"}

# Placeholder symbols, matched as whole words against the item's type, then its
# name. Order matters: the first keyword found wins, so "Armor (Ring Mail)" is
# armor, not a ring, and "Weapon (Any Ammunition)" is ammunition.
PLACEHOLDER_KEYWORDS = [
    ("shield", "shield"), ("armor", "armor"), ("mail", "armor"), ("breastplate", "armor"),
    ("ammunition", "ammunition"), ("arrow", "ammunition"), ("bolt", "ammunition"), ("bow", "ammunition"),
    ("weapon", "weapon"), ("sword", "weapon"), ("blade", "weapon"), ("axe", "weapon"), ("dagger", "weapon"),
    ("mace", "weapon"), ("hammer", "weapon"), ("spear", "weapon"), ("scimitar", "weapon"), ("rapier", "weapon"),
    ("potion", "potion"), ("elixir", "potion"), ("oil", "potion"), ("philter", "potion"),
    ("perfume", "potion"), ("dust", "potion"),
    ("scroll", "scroll"), ("wand", "wand"), ("staff", "staff"), ("rod", "rod"), ("ring", "ring"),
    ("amulet", "amulet"), ("periapt", "amulet"), ("medallion", "amulet"), ("necklace", "amulet"),
    ("charm", "amulet"), ("talisman", "amulet"), ("brooch", "amulet"),
    ("bag", "bag"), ("sack", "bag"), ("haversack", "bag"), ("pouch", "bag"),
    ("boots", "boots"), ("slippers", "boots"),
    ("cloak", "cloak"), ("mantle", "cloak"), ("cape", "cloak"), ("robe", "cloak"),
    ("gloves", "gloves"), ("gauntlets", "gloves"), ("bracers", "gloves"),
    ("helm", "helm"), ("circlet", "crown"), ("crown", "crown"), ("headband", "crown"), ("diadem", "crown"),
    ("belt", "belt"), ("girdle", "belt"),
    ("figurine", "figurine"), ("doll", "figurine"), ("statuette", "figurine"),
    ("gem", "gem"), ("stone", "gem"), ("jewel", "gem"), ("pearl", "gem"), ("ioun", "gem"),
    ("quill", "quill"), ("feather", "quill"),
    ("tome", "book"), ("manual", "book"), ("book", "book"), ("libram", "book"),
    ("instrument", "instrument"), ("lyre", "instrument"), ("harp", "instrument"),
    ("horn", "instrument"), ("pipes", "instrument"), ("drum", "instrument"),
]
FALLBACK_PLACEHOLDER = "wondrous"


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class Item:
    """One magic item, as read from its vault note. Plain data."""
    name: str
    type: str | None = None
    rarity: str | None = None
    attunement: str | None = None   # full phrase, e.g. "Requires Attunement by a Spellcaster"
    weight: str | None = None
    charges: int | str | None = None
    recharge: str | None = None
    source: str | None = None       # e.g. "DMG 2024", "SRD 5.2", "Homebrew"
    page: int | str | None = None   # page in the source book
    value: str | None = None        # default price; used by shops later
    art: str | None = None          # file name in the art folder
    placeholder: str | None = None  # placeholder symbol override
    spells: list[str] = field(default_factory=list)  # spells the item mentions, cited in the PHB
    creatures: list[str] = field(default_factory=list)  # stat blocks the item names, cited in the MM
    text_section: str = ""          # which section the card text came from
    blocks: list[dict] = field(default_factory=list)  # {"kind": "paragraph", "html": ...} or {"kind": "list", "items": [...]}
    warnings: list[str] = field(default_factory=list)


@dataclass
class CardPlan:
    """What rendering a card would do. Nothing in the vault is touched until apply_card_plan."""
    name: str
    note: str
    theme: str
    header: str
    text_section: str
    art: str | None           # art file used, or None if a placeholder stands in
    placeholder: str | None   # placeholder symbol used, if any
    preview: str              # rendered PNG in the temp folder, for review
    output: str               # where --write saves it in the vault
    output_exists: bool
    references: list[str]     # book citations shown on the card
    body_font_px: int
    overflow: bool            # True if the text didn't fit even at the smallest size
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def title_case(text: str) -> str:
    """Capitalize words the way the DMG does in item headers.

    >>> title_case("requires attunement by a spellcaster")
    'Requires Attunement by a Spellcaster'
    """
    words = text.split()
    return " ".join(
        word if (index and word.lower() in SMALL_WORDS) else word[:1].upper() + word[1:]
        for index, word in enumerate(words)
    )


def attunement_text(value) -> str | None:
    """Turn the note's `attunement:` value into the phrase shown on the card.

    >>> attunement_text(True)
    'Requires Attunement'
    >>> attunement_text("by a spellcaster")
    'Requires Attunement by a Spellcaster'
    >>> attunement_text("no") is None
    True
    """
    if value is None or value is False:
        return None
    if value is True:
        return "Requires Attunement"
    text = str(value).strip()
    if not text or text.lower() in {"no", "none", "false"}:
        return None
    if text.lower() in {"yes", "true", "required"}:
        return "Requires Attunement"
    if not text.lower().startswith("requires"):
        text = "requires attunement " + text
    return title_case(text)


def header_line(item: Item) -> str:
    """The italic line under the title, in the DMG's style.

    >>> header_line(Item(name="Wand of Web", type="Wand", rarity="Uncommon",
    ...                  attunement="Requires Attunement by a Spellcaster"))
    'Wand, Uncommon (Requires Attunement by a Spellcaster)'
    >>> header_line(Item(name="Bag of Holding", type="Wondrous Item", rarity="Uncommon", weight="5 lb."))
    'Wondrous Item, Uncommon · 5 lb.'
    """
    line = ", ".join(part for part in (item.type, item.rarity) if part)
    if item.attunement:
        line = f"{line} ({item.attunement})" if line else item.attunement
    if item.weight:
        line = f"{line} · {item.weight}" if line else item.weight
    return line


def inline_markdown(text: str) -> str:
    """Escape HTML, then turn Markdown bold and italics into tags.

    >>> inline_markdown("Cast *Web* (save DC 13) & **never** panic")
    'Cast <em>Web</em> (save DC 13) &amp; <strong>never</strong> panic'
    >>> inline_markdown("***Spells.*** You can cast")
    '<strong><em>Spells.</em></strong> You can cast'
    """
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"<em>\1</em>", text)
    return text


def text_blocks(markdown: str) -> list[dict]:
    """Split rules text into paragraphs and bullet lists, with inline formatting as HTML.

    >>> [block["kind"] for block in text_blocks("First line\\nsame paragraph.\\n\\n- one\\n- two\\n\\nLast.")]
    ['paragraph', 'list', 'paragraph']
    """
    blocks: list[dict] = []
    paragraph: list[str] = []
    entries: list[str] = []

    def flush() -> None:
        if paragraph:
            blocks.append({"kind": "paragraph", "html": inline_markdown(" ".join(paragraph))})
            paragraph.clear()
        if entries:
            blocks.append({"kind": "list", "items": [inline_markdown(entry) for entry in entries]})
            entries.clear()

    for line in markdown.splitlines():
        stripped = line.strip()
        bullet = LIST_ITEM.match(line)
        if not stripped:
            flush()
        elif bullet:
            if paragraph:
                flush()
            entries.append(bullet.group(1).strip())
        elif entries and line.startswith((" ", "\t")):
            entries[-1] += " " + stripped          # an indented line continues the bullet above
        else:
            if entries:
                flush()
            paragraph.append(stripped)
    flush()
    return blocks


def split_sections(body: str) -> dict[str, str]:
    """Map each `## ` heading (numbering removed) to the text under it."""
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in body.splitlines():
        heading = SECTION_HEADING.match(line)
        if heading:
            current = sections.setdefault(HEADING_NUMBER.sub("", heading.group(1)), [])
        elif current is not None:
            current.append(line)
    return {heading: "\n".join(lines).strip() for heading, lines in sections.items()}


def _clean(value) -> str | None:
    """Frontmatter value -> stripped string, or None if empty. Wikilinks become plain text."""
    if value is None:
        return None
    text = strip_wikilinks(str(value)).lstrip("!").strip()
    return text or None


def parse_item_note(path: Path) -> Item:
    front, body = split_front_matter(path.read_text(encoding="utf-8"))
    sections = split_sections(COMMENT.sub("", body))
    warnings = []

    text_section = next((name for name in TEXT_SECTIONS if sections.get(name)), None)
    if text_section is None:
        raise ValueError(f"{path.name} has no rules text: add a '## Description' section")
    text = strip_wikilinks(sections[text_section])
    if any(line.lstrip().startswith("|") for line in text.splitlines()):
        warnings.append(f"'{text_section}' contains a table, which cards show as plain text. Consider a '## Card Text' section.")

    charges = front.get("charges")
    return Item(
        name=_clean(front.get("name")) or path.stem,
        type=_clean(front.get("type")),
        rarity=_clean(front.get("rarity")),
        attunement=attunement_text(front.get("attunement")),
        weight=_clean(front.get("weight")),
        charges=charges if isinstance(charges, int) else _clean(charges),
        recharge=_clean(front.get("recharge")),
        source=_clean(front.get("source")),
        page=front.get("page") if isinstance(front.get("page"), int) else _clean(front.get("page")),
        value=_clean(front.get("value")),
        art=_clean(front.get("art")),
        placeholder=_clean(front.get("placeholder")),
        spells=_unique([*(front.get("spells") or []), *find_spells(text)]),
        creatures=_unique([*(front.get("creatures") or []), *find_creatures(text)]),
        text_section=text_section,
        blocks=text_blocks(text),
        warnings=warnings,
    )


def find_spells(markdown: str) -> list[str]:
    """Spell names in the rules text: italic phrases written in Title Case.

    >>> find_spells("You can cast *Scrying* or *Faerie Fire* from this *crystal ball*.")
    ['Scrying', 'Faerie Fire']
    >>> find_spells("***Regaining Charges.*** The wand regains charges.")
    []
    """
    spells = []
    for match in ITALIC_PHRASE.finditer(markdown):
        phrase = match.group(1).strip()
        words = phrase.split()
        if words and all(word[0].isupper() or word.lower() in SMALL_WORDS for word in words) and words[0][0].isupper():
            spells.append(phrase)
    return _unique(spells)


def find_creatures(markdown: str) -> list[str]:
    """Creatures whose stat block the rules text names.

    >>> find_creatures("Each spirit uses the Berserker stat block. Use the Giant Eagle stat block.")
    ['Berserker', 'Giant Eagle']
    """
    return _unique(match.group(1).strip() for match in STAT_BLOCK.finditer(markdown))


def _unique(names) -> list[str]:
    """Drop repeats, keeping the first spelling and the original order."""
    seen, result = set(), []
    for name in names:
        name = str(name).strip()
        if name and name.casefold() not in seen:
            seen.add(name.casefold())
            result.append(name)
    return result


def card_references(item: Item, rulebooks: Rulebooks) -> tuple[list[str], list[str]]:
    """Book citations for the card's footer, plus warnings for missing pages.

    The item itself is cited in its source book (usually the DMG); each spell it
    mentions is cited in the Player's Handbook, and each creature in the Monster
    Manual. Those may be different editions from the DMG.

    >>> books = Rulebooks(dmg="DMG 2024", phb="PHB 2014", spell_pages={"Scrying": 273})
    >>> card_references(Item(name="Crystal Ball", source="DMG 2024", page=260, spells=["Scrying"]), books)
    (['DMG 2024, p. 260', 'Scrying: PHB 2014, p. 273'], [])
    """
    references, warnings = [], []
    source = item.source or (rulebooks.dmg if item.page else None)
    if source:
        references.append(f"{source}, p. {item.page}" if item.page else source)
        if not item.page and source.upper().startswith("DMG"):
            warnings.append(f"No DMG page for {item.name}: add `page:` to the note.")

    pages = {name.casefold(): page for name, page in rulebooks.spell_pages.items()}
    for spell in item.spells:
        page = pages.get(spell.casefold())
        references.append(f"{spell}: {rulebooks.phb}, p. {page}" if page else f"{spell}: {rulebooks.phb}")
        if not page:
            warnings.append(f"No {rulebooks.phb} page for the spell '{spell}': add it to the campaign's spell-pages.yaml.")

    pages = {name.casefold(): page for name, page in rulebooks.creature_pages.items()}
    for creature in item.creatures:
        page = pages.get(creature.casefold())
        references.append(f"{creature}: {rulebooks.mm}, p. {page}" if page else f"{creature}: {rulebooks.mm}")
        if not page:
            warnings.append(f"No {rulebooks.mm} page for the creature '{creature}': add it to the campaign's creature-pages.yaml.")
    return references, warnings


def placeholder_for(item: Item) -> str:
    """Pick the placeholder symbol: the note's override, else a keyword in the type, then the name.

    >>> placeholder_for(Item(name="Bag of Holding", type="Wondrous Item"))
    'bag'
    >>> placeholder_for(Item(name="Mithral Armor", type="Armor (Ring Mail)"))
    'armor'
    >>> placeholder_for(Item(name="Folding Boat", type="Wondrous Item"))
    'wondrous'
    """
    if item.placeholder:
        key = slugify(item.placeholder)
        if not (PLACEHOLDERS_DIR / f"{key}.svg").exists():
            raise ValueError(f"Unknown placeholder '{item.placeholder}'. Choose one of: {', '.join(list_placeholders())}")
        return key
    for text in (item.type or "", item.name):
        for keyword, key in PLACEHOLDER_KEYWORDS:
            if re.search(rf"\b{keyword}s?\b", text, re.IGNORECASE):
                return key
    return FALLBACK_PLACEHOLDER


def list_placeholders() -> list[str]:
    return sorted(path.stem for path in PLACEHOLDERS_DIR.glob("*.svg"))


# ---------------------------------------------------------------------------
# Themes and rendering
# ---------------------------------------------------------------------------

def list_themes() -> list[str]:
    return sorted(path.stem for path in THEMES_DIR.glob("*.yaml"))


def load_theme(name: str) -> dict:
    path = THEMES_DIR / f"{name}.yaml"
    if not path.exists():
        raise ValueError(f"Unknown theme '{name}'. Choose one of: {', '.join(list_themes())}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def render_card_html(item: Item, theme: dict, art: Path | None = None, references: list[str] | None = None) -> str:
    """Fill the card template. With no art, the item's placeholder symbol is used."""
    environment = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=select_autoescape(["html", "j2"]))
    pips = item.charges if isinstance(item.charges, int) and 0 < item.charges <= MAX_PIPS else None
    placeholder_svg = "" if art else (PLACEHOLDERS_DIR / f"{placeholder_for(item)}.svg").read_text(encoding="utf-8")
    return environment.get_template("card.html.j2").render(
        item=item,
        subtitle=header_line(item),
        blocks=item.blocks,
        pips=pips,
        references=references if references is not None else ([item.source] if item.source else []),
        theme=theme,
        art_url=art.resolve().as_uri() if art else None,
        art_is_opaque=bool(art) and art.suffix.lower() in OPAQUE_ART_SUFFIXES,
        placeholder_svg=placeholder_svg,
        fonts_url=FONTS_DIR.as_uri(),
        frame_unit=1,
        width=CARD_WIDTH,
        height=CARD_HEIGHT,
        body_max=BODY_MAX_PX,
        body_min=BODY_MIN_PX,
    )


# ---------------------------------------------------------------------------
# Plan and apply
# ---------------------------------------------------------------------------

def _mechanics(config: CampaignConfig) -> Mechanics:
    if config.mechanics is None:
        raise RuntimeError(f"campaign.yaml for {config.name} has no 'mechanics:' section")
    return config.mechanics


def list_items(config: CampaignConfig) -> list[str]:
    """Names of the item notes in the vault's items folder."""
    items_dir = _mechanics(config).items_dir
    return sorted(path.stem for path in items_dir.glob("*.md")) if items_dir.exists() else []


def find_item_note(items_dir: Path, name: str) -> Path:
    """Find `<name>.md` in the items folder, ignoring case."""
    notes = {path.stem.casefold(): path for path in items_dir.glob("*.md")}
    if name.casefold() in notes:
        return notes[name.casefold()]
    close = difflib.get_close_matches(name.casefold(), notes, n=3)
    hint = f" Did you mean: {', '.join(notes[key].stem for key in close)}?" if close else ""
    raise FileNotFoundError(f"No item note named '{name}' in {items_dir}.{hint}")


def plan_card(config: CampaignConfig, name: str, theme: str = DEFAULT_THEME, output_dir: Path | None = None) -> CardPlan:
    """Render a preview of an item's card into the temp folder and report on it. Never writes to the vault.

    The card is saved (by apply_card_plan) into the vault's cards folder, or into
    `output_dir` if given, e.g. a shop's own folder for a themed set.
    """
    mechanics = _mechanics(config)
    note = find_item_note(mechanics.items_dir, name)
    item = parse_item_note(note)
    warnings = list(item.warnings)

    art = None
    if item.art:
        art = next((path for path in (mechanics.art_dir / item.art, note.parent / item.art) if path.exists()), None)
        if art is None:
            raise FileNotFoundError(f"{note.name} names art '{item.art}', but it isn't in {mechanics.art_dir}")
    placeholder = None if art else placeholder_for(item)
    if placeholder:
        warnings.append(f"No art yet, so the '{placeholder}' placeholder is used. To add art, put the image in {mechanics.art_dir} and set `art:` in the note.")

    slug = slugify(item.name)
    preview = Path(tempfile.gettempdir()) / "matreus-previews" / f"{slug}--{theme}.png"
    references, reference_warnings = card_references(item, config.rulebooks)
    warnings.extend(reference_warnings)
    page = render_card_html(item, load_theme(theme), art, references)
    report = render_png(page, preview, CARD_WIDTH, CARD_HEIGHT)

    body_font = int(report.get("body_font_px", BODY_MAX_PX))
    overflow = bool(report.get("overflow"))
    fix = ("Shorten the note's '## Card Text' section." if item.text_section == "Card Text"
           else "Add a shorter '## Card Text' section to the note.")
    if overflow:
        warnings.append(f"The text doesn't fit, even at {BODY_MIN_PX}px. {fix}")
    elif body_font < SMALL_TEXT_PX:
        warnings.append(f"The text was shrunk to {body_font}px to fit and may be hard to read on a screen share. {fix}")

    output = (output_dir or mechanics.cards_dir) / f"{slug}.png"
    return CardPlan(
        name=item.name, note=str(note), theme=theme, header=header_line(item), text_section=item.text_section,
        references=references,
        art=str(art) if art else None, placeholder=placeholder, preview=str(preview),
        output=str(output), output_exists=output.exists(), body_font_px=body_font, overflow=overflow,
        warnings=warnings,
    )


def apply_card_plan(plan: CardPlan, force: bool = False) -> list[str]:
    """Copy the rendered preview into the vault's cards folder. Returns the files written."""
    if plan.overflow:
        raise ValueError(f"Not saving {plan.name}: the text doesn't fit on the card. Add a '## Card Text' section first.")
    output = Path(plan.output)
    if output.exists() and not force:
        raise FileExistsError(f"{output} already exists. Use --force to replace it.")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(plan.preview, output)
    return [str(output)]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-item-card",
        description="Render a magic-item card from its vault note. Renders a preview only, unless --write.",
    )
    parser.add_argument("name", nargs="?", help="item note name, e.g. \"Wand of Web\"")
    parser.add_argument("--theme", default=DEFAULT_THEME, choices=list_themes(), help="card theme (default: %(default)s)")
    parser.add_argument("--campaign", default="shadow-of-dragons", help="campaign slug under campaigns/")
    parser.add_argument("--write", action="store_true", help="save the card into the vault's cards folder")
    parser.add_argument("--force", action="store_true", help="with --write, replace an existing card")
    parser.add_argument("--list", action="store_true", help="list the item notes in the vault")
    parser.add_argument("--json", action="store_true", help="print the result as JSON (for scripts and agents)")
    args = parser.parse_args(argv)
    if not args.name and not args.list:
        parser.error("give an item name, or --list")

    try:
        config = load_campaign(args.campaign)
        if args.list:
            names = list_items(config)
            print(json.dumps(names, indent=2, ensure_ascii=False) if args.json else "\n".join(names))
            return 0
        plan = plan_card(config, args.name, args.theme)
        written = apply_card_plan(plan, force=args.force) if args.write else []
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({**asdict(plan), "written": written}, indent=2, ensure_ascii=False))
        return 0

    print(f"{plan.name}: {plan.header}")
    print(f"  note:    {plan.note} ({plan.text_section})")
    print(f"  theme:   {plan.theme}")
    print(f"  art:     {plan.art or f'placeholder ({plan.placeholder})'}")
    print(f"  text:    {plan.body_font_px}px{' (overflows)' if plan.overflow else ''}")
    print(f"  preview: {plan.preview}")
    for warning in plan.warnings:
        print(f"  warning: {warning}")
    if args.write:
        for path in written:
            print(f"Wrote {path}")
    else:
        print(f"Dry run. --write saves it to {plan.output}{' (exists; needs --force)' if plan.output_exists else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
