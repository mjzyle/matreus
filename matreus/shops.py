"""Render shop one-sheets from shop notes in the Obsidian vault.

A shop is one note in the vault's Mechanics/Shops folder. Its frontmatter holds
the keeper, theme, price tier, and daily selling limits. Its sections hold the
player-facing intro and house rules, a `## Stock` table, and DM-only notes on
the shopkeeper and haggling:

    | Item | Qty | Price | Description | Hidden |
    | [[Potion of Healing]] | 6 | | Restores a few Hit Points. | |
    | Holy Water (flask) | 4 | 19 gp | Sears fiends and undead. | |

Magic items link to their note in Mechanics/Items. With no Price, they cost the
DMG 2024 price for their rarity (half for consumables), times the shop's tier:
cheap x0.75, normal x1, expensive x1.5. Mundane goods need a price.

Each shop renders to two US Letter landscape sheets, as PNG and PDF:

- player: stock (without hidden items), intro, house rules, and how much the
  shop will pay for the party's goods
- DM: everything, plus hidden stock, buyback prices, daily limits, the keeper's
  summary (pulled from their NPC note), and the haggling guide

and a set of item cards in the shop's theme. Like the card tool, it renders
previews into a temp folder and writes to the vault only with --write:

    matreus-shop "The Roost"                          # previews + report
    matreus-shop "The Roost" --write                  # save sheets and cards
    matreus-shop "The Roost" --sold "Potion of Healing=2"           # show the stock change
    matreus-shop "The Roost" --sold "Potion of Healing=2" --write   # update the note
"""

from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from matreus.chapters import COMMENT, INLINE_TAG, find_vault_file, slugify, split_front_matter, strip_wikilinks
from matreus.config import CampaignConfig, load_campaign
from matreus.items import (
    FONTS_DIR, TEMPLATES_DIR, CardPlan, apply_card_plan, find_item_note, load_theme,
    parse_item_note, plan_card, split_sections, text_blocks,
)
from matreus.render import render_png

SHEET_WIDTH, SHEET_HEIGHT = 1056, 816   # US Letter landscape: 11 x 8.5 in at 96 px/in
SHEET_SCALE = 2                         # PNGs at twice that resolution, sharp enough to print
FONT_MAX_PX, FONT_MIN_PX = 15, 9        # sheet text starts at the max and shrinks to fit
FRAME_UNIT = 0.5                        # the card frame, at half size

# DMG 2024 magic item prices by rarity. Consumables (potions, scrolls,
# ammunition) cost half.
RARITY_PRICES_GP = {"common": 100, "uncommon": 400, "rare": 4000, "very rare": 40000, "legendary": 200000}
CONSUMABLE_WORDS = ("potion", "scroll", "ammunition", "oil", "elixir")
TIER_MULTIPLIERS = {"cheap": 0.75, "normal": 1.0, "expensive": 1.5}
COIN_VALUES = {"pp": 1000, "gp": 100, "ep": 50, "sp": 10, "cp": 1}   # in copper pieces

TABLE_LINK = re.compile(r"\[\[([^\]|\\]+)(?:\\?\|[^\]]*)?\]\]")
MONEY = re.compile(r"^\s*([\d,]+(?:\.\d+)?)\s*(pp|gp|ep|sp|cp)\s*$", re.IGNORECASE)
VAULT_ONLY = re.compile(r"%%[^%]*Vault only.*", re.DOTALL)
TRUTHY = {"yes", "y", "x", "true", "hidden"}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class StockRow:
    """One line of a shop's stock. Plain data."""
    name: str
    qty: int | None
    price: str                  # as shown, e.g. "150 gp"
    rarity: str
    description: str
    hidden: bool
    item_note: str | None       # the item's vault note, for magic items
    price_is_override: bool     # True if the shop note set the price
    rule_price: str             # DMG price x tier, for magic items
    below_rule_price: bool      # sold for less than its rule price (e.g. a disguise); the DM sheet shows the real price
    buyback: str                # what the shop pays for one, e.g. "100 gp"


@dataclass
class Shop:
    name: str
    note: str
    location: str | None
    keeper: str | None
    keeper_note: str | None
    shop_type: str | None
    theme: str
    tier: str
    hard_sell: str | None
    selling_cap: str | None
    buyback_rate: float          # e.g. 0.5
    intro: list[dict] = field(default_factory=list)
    house_rules: list[dict] = field(default_factory=list)
    stock: list[StockRow] = field(default_factory=list)
    keeper_summary: list[dict] = field(default_factory=list)
    shopkeeper: list[dict] = field(default_factory=list)
    haggling: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class SheetPlan:
    audience: str          # "player" or "dm"
    preview_png: str
    preview_pdf: str
    output_png: str
    output_pdf: str
    output_exists: bool
    font_px: float
    overflow: bool


@dataclass
class ShopPlan:
    """What rendering a shop would do. Nothing in the vault is touched until apply_shop_plan."""
    name: str
    note: str
    theme: str
    output_dir: str
    stock: list[StockRow]
    sheets: list[SheetPlan]
    cards: list[CardPlan]
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------

def parse_money(text: str) -> int | None:
    """Price text -> copper pieces, or None if it isn't a price.

    >>> parse_money("15,000 gp"), parse_money("8 sp"), parse_money("free")
    (1500000, 80, None)
    """
    match = MONEY.match(text or "")
    if not match:
        return None
    return round(float(match.group(1).replace(",", "")) * COIN_VALUES[match.group(2).lower()])


def format_money(copper: int) -> str:
    """Copper pieces -> gold, silver, and copper, the way it's said at the table.

    >>> format_money(1500000), format_money(80), format_money(950), format_money(0)
    ('15,000 gp', '8 sp', '9 gp 5 sp', '0 cp')
    """
    gold, rest = divmod(copper, 100)
    silver, copper = divmod(rest, 10)
    parts = [f"{amount:,} {coin}" for amount, coin in ((gold, "gp"), (silver, "sp"), (copper, "cp")) if amount]
    return " ".join(parts) or "0 cp"


def round_half_up(value: float) -> int:
    return math.floor(value + 0.5)


def dmg_value_gp(rarity: str | None, item_type: str | None) -> int | None:
    """The DMG 2024 price for an item of this rarity; half for consumables.

    >>> dmg_value_gp("Uncommon", "Potion"), dmg_value_gp("Rare", "Wondrous Item"), dmg_value_gp("Artifact", None)
    (200, 4000, None)
    """
    base = RARITY_PRICES_GP.get((rarity or "").strip().lower())
    if base is None:
        return None
    consumable = any(word in (item_type or "").lower() for word in CONSUMABLE_WORDS)
    return base // 2 if consumable else base


def tier_price(value_gp: int, tier: str) -> str:
    """A shop's price for an item worth `value_gp`, rounded to whole gold.

    >>> tier_price(50, "cheap"), tier_price(40000, "expensive")
    ('38 gp', '60,000 gp')
    """
    return format_money(round_half_up(value_gp * TIER_MULTIPLIERS[tier]) * 100)


def parse_rate(value) -> float:
    """`buyback_rate:` as a fraction: "50%", 0.5, or 50 all mean half.

    >>> parse_rate("50%"), parse_rate(0.5), parse_rate(50)
    (0.5, 0.5, 0.5)
    """
    if value is None or value == "":
        return 0.5
    number = float(str(value).strip().rstrip("%"))
    return number / 100 if number > 1 else number


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def _plain(text: str | None) -> str | None:
    """Frontmatter or table text -> plain text: no wikilinks, no #tags."""
    if text is None:
        return None
    cleaned = INLINE_TAG.sub("", strip_wikilinks(str(text))).strip()
    return cleaned or None


def _blocks(markdown: str) -> list[dict]:
    """Section text -> paragraphs and lists, without comments, wikilinks, or #tags."""
    text = INLINE_TAG.sub("", strip_wikilinks(COMMENT.sub("", markdown)))
    return text_blocks(re.sub(r"[ \t]+\n", "\n", text))


def split_table_row(line: str) -> list[str]:
    """`| a | [[b\\|c]] |` -> ['a', '[[b|c]]']. Obsidian escapes the alias pipe inside tables."""
    cells = line.strip().strip("|").replace("\\|", "\0").split("|")
    return [cell.replace("\0", "|").strip() for cell in cells]


def parse_stock_table(markdown: str) -> list[dict]:
    """The `## Stock` table as a list of {column name (lowercase): cell text}."""
    lines = [line for line in COMMENT.sub("", markdown).splitlines() if line.strip().startswith("|")]
    if not lines:
        return []
    header = [cell.lower() for cell in split_table_row(lines[0])]
    rows = []
    for line in lines[1:]:
        cells = split_table_row(line)
        if all(re.fullmatch(r":?-+:?", cell) for cell in cells if cell):
            continue                     # the |---|---| separator
        rows.append(dict(zip(header, cells + [""] * (len(header) - len(cells)))))
    return rows


def keeper_summary(note: Path) -> list[dict]:
    """The part of an NPC note the party knows: text above the 'Vault only' line, minus the infobox."""
    _, body = split_front_matter(note.read_text(encoding="utf-8"))
    public = VAULT_ONLY.sub("", body)
    lines = [line for line in public.splitlines() if not line.lstrip().startswith((">", "![["))]
    return _blocks("\n".join(lines))


def parse_shop_note(config: CampaignConfig, path: Path) -> Shop:
    front, body = split_front_matter(path.read_text(encoding="utf-8"))
    sections = split_sections(body)
    mechanics = config.mechanics
    warnings: list[str] = []

    tier = str(front.get("tier") or "normal").strip().lower()
    if tier not in TIER_MULTIPLIERS:
        raise ValueError(f"{path.name}: tier must be one of {', '.join(TIER_MULTIPLIERS)}, not '{tier}'")
    rate = parse_rate(front.get("buyback_rate"))

    keeper = _plain(front.get("keeper"))
    keeper_note = find_vault_file(config.vault, f"{keeper}.md") if keeper else None
    if keeper and keeper_note is None:
        warnings.append(f"No NPC note named '{keeper}' in the vault, so the DM sheet has no keeper summary.")

    stock = []
    for cells in parse_stock_table(sections.get("Stock", "")):
        stock.append(_stock_row(cells, mechanics.items_dir, tier, rate, warnings))
    if not stock:
        warnings.append(f"{path.name} has no stock: add a table under '## Stock'.")

    return Shop(
        name=_plain(front.get("name")) or path.stem,
        note=str(path),
        location=_plain(front.get("location")),
        keeper=keeper,
        keeper_note=str(keeper_note) if keeper_note else None,
        shop_type=_plain(front.get("shop_type")),
        theme=_plain(front.get("theme")) or "default",
        tier=tier,
        hard_sell=_plain(front.get("hard_sell")),
        selling_cap=_plain(front.get("selling_cap")),
        buyback_rate=rate,
        intro=_blocks(sections.get("Intro", "")),
        house_rules=_blocks(sections.get("House Rules", "")),
        stock=stock,
        keeper_summary=keeper_summary(keeper_note) if keeper_note else [],
        shopkeeper=_blocks(sections.get("Shopkeeper", "")),
        haggling=_blocks(sections.get("Haggling", "")),
        warnings=warnings,
    )


def _stock_row(cells: dict, items_dir: Path, tier: str, rate: float, warnings: list[str]) -> StockRow:
    raw_item = cells.get("item", "")
    link = TABLE_LINK.search(raw_item)
    name = _plain(raw_item) or "?"
    qty_text = cells.get("qty", "").strip()
    qty = int(qty_text) if qty_text.isdigit() else None
    price = cells.get("price", "").strip()
    rarity = cells.get("rarity", "").strip()
    value_copper = parse_money(price) if price else None
    item_note = None
    rule_price = ""

    if link:
        try:
            note = find_item_note(items_dir, link.group(1).strip())
            item = parse_item_note(note)
            has_alias = "|" in link.group(0)               # [[Item|Shown name]] keeps the shown name
            item_note, rarity = str(note), rarity or (item.rarity or "")
            name = name if has_alias else item.name
            value_gp = dmg_value_gp(item.rarity, item.type)
            if value_gp is not None:
                value_copper = value_gp * 100           # buyback is based on DMG value, not the shop's price
                rule_price = tier_price(value_gp, tier)
                if not price:
                    price = rule_price
            elif not price:
                warnings.append(f"{name}: rarity '{item.rarity}' has no DMG price; set a Price in the stock table.")
        except FileNotFoundError as error:
            warnings.append(f"Stock row '{name}': {error}")
    if not price:
        warnings.append(f"Stock row '{name}' has no price.")
    if qty_text and qty is None:
        warnings.append(f"Stock row '{name}': Qty '{qty_text}' isn't a whole number.")

    return StockRow(
        name=name, qty=qty, price=price or "?", rarity=rarity, description=_plain(cells.get("description")) or "",
        hidden=cells.get("hidden", "").strip().lower() in TRUTHY, item_note=item_note,
        price_is_override=bool(cells.get("price", "").strip()) and bool(link),
        rule_price=rule_price,
        below_rule_price=bool(rule_price) and (parse_money(price) or 0) < (parse_money(rule_price) or 0),
        buyback=format_money(round_half_up(value_copper * rate)) if value_copper else "",
    )


# ---------------------------------------------------------------------------
# Stock changes
# ---------------------------------------------------------------------------

def adjust_stock(text: str, sold: dict[str, int]) -> str:
    """Lower the Qty of sold items in a shop note's stock table. Returns the new note text.

    >>> note = "## Stock\\n| Item | Qty |\\n| --- | --- |\\n| [[Potion of Healing]] | 6 |\\n"
    >>> adjust_stock(note, {"potion of healing": 2}).splitlines()[-1]
    '| [[Potion of Healing]] | 4 |'
    """
    remaining = {name.casefold(): count for name, count in sold.items()}
    lines = text.split("\n")
    header = None
    for index, line in enumerate(lines):
        if not line.strip().startswith("|"):
            header = None                # tables are contiguous; the next one starts with its own header
            continue
        cells = split_table_row(line)
        if header is None:
            header = [cell.lower() for cell in cells]
            continue
        if "item" not in header or "qty" not in header:
            continue
        name = (_plain(cells[header.index("item")]) or "").casefold()
        if name not in remaining:
            continue
        qty_cell = cells[header.index("qty")]
        if not qty_cell.isdigit():
            raise ValueError(f"'{cells[header.index('item')]}' has no quantity to lower.")
        new_qty = int(qty_cell) - remaining.pop(name)
        if new_qty < 0:
            raise ValueError(f"Only {qty_cell} of '{_plain(cells[header.index('item')])}' in stock.")
        cells[header.index("qty")] = str(new_qty)
        escaped = [cell.replace("|", "\\|") for cell in cells]
        lines[index] = "|" + "|".join(f" {cell} " if cell else " " for cell in escaped) + "|"
    if remaining:
        raise ValueError(f"Not in the stock table: {', '.join(remaining)}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_sheet_html(shop: Shop, audience: str) -> str:
    dm = audience == "dm"
    rows = [row for row in shop.stock if dm or not row.hidden]
    magic = [row for row in rows if row.item_note]
    goods = [row for row in rows if not row.item_note]
    groups = [group for group in ({"label": "Magic Items", "rows": magic}, {"label": "Goods", "rows": goods}) if group["rows"]]

    keeper_first = (shop.keeper or "The shopkeeper").split()[0]
    selling_line = None
    if shop.selling_cap:
        selling_line = f"{keeper_first} buys goods at {round(shop.buyback_rate * 100)}% of their value, up to {shop.selling_cap} a day."
    subtitle = " · ".join(part for part in (shop.keeper, shop.location) if part)

    environment = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=select_autoescape(["html", "j2"]))
    return environment.get_template("shop.html.j2").render(
        shop=shop, dm=dm, groups=groups, subtitle=subtitle, selling_line=selling_line,
        theme=load_theme(shop.theme), fonts_url=FONTS_DIR.as_uri(), frame_unit=FRAME_UNIT,
        width=SHEET_WIDTH, height=SHEET_HEIGHT, font_max=FONT_MAX_PX, font_min=FONT_MIN_PX,
    )


# ---------------------------------------------------------------------------
# Plan and apply
# ---------------------------------------------------------------------------

def list_shops(config: CampaignConfig) -> list[str]:
    shops_dir = config.mechanics.shops_dir
    return sorted(path.stem for path in shops_dir.glob("*.md")) if shops_dir.exists() else []


def find_shop_note(config: CampaignConfig, name: str) -> Path:
    notes = {path.stem.casefold(): path for path in config.mechanics.shops_dir.glob("*.md")}
    if name.casefold() in notes:
        return notes[name.casefold()]
    close = difflib.get_close_matches(name.casefold(), notes, n=3)
    hint = f" Did you mean: {', '.join(notes[key].stem for key in close)}?" if close else ""
    raise FileNotFoundError(f"No shop note named '{name}' in {config.mechanics.shops_dir}.{hint}")


def plan_shop(config: CampaignConfig, name: str, cards: bool = True) -> ShopPlan:
    """Render previews of a shop's sheets (and its themed cards) into the temp folder. Never writes to the vault."""
    if config.mechanics is None:
        raise RuntimeError(f"campaign.yaml for {config.name} has no 'mechanics:' section")
    note = find_shop_note(config, name)
    shop = parse_shop_note(config, note)
    warnings = list(shop.warnings)
    slug = slugify(shop.name)
    output_dir = config.mechanics.shops_dir / shop.name
    preview_dir = Path(tempfile.gettempdir()) / "matreus-previews" / slug

    sheets = []
    for audience in ("player", "dm"):
        preview_png, preview_pdf = preview_dir / f"{slug}-{audience}.png", preview_dir / f"{slug}-{audience}.pdf"
        report = render_png(render_sheet_html(shop, audience), preview_png, SHEET_WIDTH, SHEET_HEIGHT,
                            scale=SHEET_SCALE, pdf=preview_pdf)
        output_png, output_pdf = output_dir / preview_png.name, output_dir / preview_pdf.name
        sheet = SheetPlan(
            audience=audience, preview_png=str(preview_png), preview_pdf=str(preview_pdf),
            output_png=str(output_png), output_pdf=str(output_pdf),
            output_exists=output_png.exists() or output_pdf.exists(),
            font_px=float(report.get("font_px", FONT_MAX_PX)), overflow=bool(report.get("overflow")),
        )
        if sheet.overflow:
            warnings.append(f"The {audience} sheet doesn't fit on one page, even at {FONT_MIN_PX}px. Trim the stock or notes.")
        sheets.append(sheet)

    card_plans = []
    if cards:
        # One card per item, even if it's stocked twice (e.g. a hidden second copy).
        item_names = list(dict.fromkeys(Path(row.item_note).stem for row in shop.stock if row.item_note))
        for item_name in item_names:
            card = plan_card(config, item_name, shop.theme, output_dir=output_dir / "cards")
            card_plans.append(card)
            warnings.extend(f"{card.name} card: {warning}" for warning in card.warnings if "placeholder" not in warning)

    return ShopPlan(name=shop.name, note=str(note), theme=shop.theme, output_dir=str(output_dir),
                    stock=shop.stock, sheets=sheets, cards=card_plans, warnings=warnings)


def apply_shop_plan(plan: ShopPlan, force: bool = False) -> list[str]:
    """Copy the rendered sheets and cards into the shop's folder in the vault. Returns the files written."""
    overflowing = [sheet.audience for sheet in plan.sheets if sheet.overflow]
    if overflowing:
        raise ValueError(f"Not saving {plan.name}: the {' and '.join(overflowing)} sheet doesn't fit on one page.")
    # Check the disk now, not the plan's snapshot: files may have been written since it was made.
    outputs = [output for sheet in plan.sheets for output in (sheet.output_png, sheet.output_pdf)]
    outputs += [card.output for card in plan.cards]
    existing = [output for output in outputs if Path(output).exists()]
    if existing and not force:
        raise FileExistsError(f"{len(existing)} file(s) already exist in {plan.output_dir}. Use --force to replace them.")

    written = []
    for sheet in plan.sheets:
        for preview, output in ((sheet.preview_png, sheet.output_png), (sheet.preview_pdf, sheet.output_pdf)):
            Path(output).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(preview, output)
            written.append(output)
    for card in plan.cards:
        written += apply_card_plan(card, force=force)
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_sold(values: list[str]) -> dict[str, int]:
    sold = {}
    for value in values:
        name, _, count = value.rpartition("=")
        if not name or not count.strip().isdigit():
            raise ValueError(f"--sold takes ITEM=COUNT, e.g. \"Potion of Healing=2\", not '{value}'")
        sold[name.strip()] = sold.get(name.strip(), 0) + int(count)
    return sold


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="matreus-shop",
        description="Render a shop's player and DM sheets (and themed item cards) from its vault note. Renders previews only, unless --write.",
    )
    parser.add_argument("name", nargs="?", help="shop note name, e.g. \"The Roost\"")
    parser.add_argument("--campaign", default="shadow-of-dragons", help="campaign slug under campaigns/")
    parser.add_argument("--write", action="store_true", help="save into the vault (sheets and cards, or the stock change with --sold)")
    parser.add_argument("--force", action="store_true", help="with --write, replace existing sheets and cards")
    parser.add_argument("--no-cards", action="store_true", help="render only the sheets")
    parser.add_argument("--sold", action="append", default=[], metavar="ITEM=COUNT",
                        help="lower an item's Qty in the shop note instead of rendering (repeatable)")
    parser.add_argument("--list", action="store_true", help="list the shop notes in the vault")
    parser.add_argument("--json", action="store_true", help="print the result as JSON (for scripts and agents)")
    args = parser.parse_args(argv)
    if not args.name and not args.list:
        parser.error("give a shop name, or --list")

    try:
        config = load_campaign(args.campaign)
        if args.list:
            names = list_shops(config)
            print(json.dumps(names, indent=2, ensure_ascii=False) if args.json else "\n".join(names))
            return 0
        if args.sold:
            return _sold(config, args)
        plan = plan_shop(config, args.name, cards=not args.no_cards)
        written = apply_shop_plan(plan, force=args.force) if args.write else []
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({**asdict(plan), "written": written}, indent=2, ensure_ascii=False))
        return 0

    print(f"{plan.name} ({plan.theme})")
    for row in plan.stock:
        hidden = " [hidden]" if row.hidden else ""
        print(f"  {row.name}{hidden}: x{row.qty if row.qty is not None else '?'} at {row.price}"
              f"{' (override)' if row.price_is_override else ''}; buys at {row.buyback or '-'}")
    for sheet in plan.sheets:
        print(f"  {sheet.audience} sheet: {sheet.font_px}px{' (overflows)' if sheet.overflow else ''} -> {sheet.preview_png}")
    print(f"  cards: {len(plan.cards)}")
    for warning in plan.warnings:
        print(f"  warning: {warning}")
    if args.write:
        print(f"Wrote {len(written)} files to {plan.output_dir}")
    else:
        print(f"Dry run. --write saves to {plan.output_dir}")
    return 0


def _sold(config: CampaignConfig, args) -> int:
    note = find_shop_note(config, args.name)
    old = note.read_text(encoding="utf-8")
    new = adjust_stock(old, _parse_sold(args.sold))
    diff = "\n".join(difflib.unified_diff(old.splitlines(), new.splitlines(), str(note), str(note), lineterm=""))
    if args.write:
        note.write_text(new, encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps({"note": str(note), "diff": diff, "written": [str(note)] if args.write else []}, indent=2, ensure_ascii=False))
    else:
        print(diff)
        print(f"Wrote {note}" if args.write else "Dry run. --write updates the shop note.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
