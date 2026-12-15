# Test shops and items are made up, so nothing copyrighted lands in this public repo.

import pytest
from PIL import Image

from matreus import items, shops
from matreus.config import CampaignConfig, Mechanics, Rulebooks
from matreus.render import browser_available
from matreus.shops import (
    adjust_stock, apply_shop_plan, parse_shop_note, parse_stock_table, plan_shop, render_sheet_html,
)

ITEM_NOTE = """---
name: Potion of Glowing
type: Potion
rarity: Uncommon
source: Homebrew
---
## Description
You shed bright light in a 10-foot radius for 1 hour.
"""

NPC_NOTE = """---
tags: [major-npc]
---
>*Brother Pell*
>*Keeper of the Shrine*

Brother Pell sells candles to pilgrims. #placeholder

%% ------------------------------------------------------------------------
   Vault only: nothing below this line is published.
   ------------------------------------------------------------------------ %%

## True Backstory
He is secretly a dragon.
"""

SHOP_NOTE = """---
name: The Little Shrine
location: Hilltop
keeper: "[[Brother Pell]]"
theme: temple
tier: expensive
hard_sell: 500 gp
selling_cap: 1,000 gp
buyback_rate: 50%
---
## Intro
A tiny shrine on a hill.

## House Rules
No refunds.

## Stock
%% a comment %%
| Item | Qty | Price | Description | Hidden |
| --- | --- | --- | --- | --- |
| [[Potion of Glowing]] | 3 | | Makes you glow. | |
| [[Potion of Glowing\\|Hidden Glow]] | 1 | 10 gp | A discount bottle. | yes |
| Candle | 20 | 1 cp | Wax. | |

## Shopkeeper
Hums while he works.

## Haggling
Won't budge.
"""


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault = tmp_path / "vault"
    items_dir = vault / "Mechanics" / "Items"
    shops_dir = vault / "Mechanics" / "Shops"
    (items_dir / "art").mkdir(parents=True)
    shops_dir.mkdir(parents=True)
    (vault / "Characters").mkdir()
    (items_dir / "Potion of Glowing.md").write_text(ITEM_NOTE, encoding="utf-8")
    (vault / "Characters" / "Brother Pell.md").write_text(NPC_NOTE, encoding="utf-8")
    (shops_dir / "The Little Shrine.md").write_text(SHOP_NOTE, encoding="utf-8")
    mechanics = Mechanics(items_dir=items_dir, art_dir=items_dir / "art", cards_dir=items_dir / "cards",
                          shops_dir=shops_dir, ledger_note=vault / "Mechanics" / "Item Ledger.md")
    return CampaignConfig(
        name="Test", slug="test", vault=vault, story_dir=vault, site_repo=tmp_path / "site",
        chapters_dir=tmp_path, images_dir=tmp_path, images_url="", style_guide=tmp_path / "style.md",
        mechanics=mechanics, rulebooks=Rulebooks(),
    )


def shop_note(campaign):
    return campaign.mechanics.shops_dir / "The Little Shrine.md"


def test_stock_table_skips_comments_and_separator():
    rows = parse_stock_table(SHOP_NOTE.split("## Stock")[1].split("## Shopkeeper")[0])
    assert [row["item"] for row in rows] == ["[[Potion of Glowing]]", "[[Potion of Glowing|Hidden Glow]]", "Candle"]


def test_prices_come_from_rarity_tier_or_override(campaign):
    shop = parse_shop_note(campaign, shop_note(campaign))
    glowing, hidden, candle = shop.stock
    assert (glowing.price, glowing.buyback, glowing.price_is_override) == ("300 gp", "100 gp", False)  # 200 gp x1.5
    assert (hidden.price, hidden.price_is_override, hidden.hidden) == ("10 gp", True, True)
    assert (candle.price, candle.item_note) == ("1 cp", None)
    assert shop.warnings == []


def test_keeper_summary_is_only_the_public_part(campaign):
    shop = parse_shop_note(campaign, shop_note(campaign))
    assert shop.keeper == "Brother Pell"
    assert shop.keeper_summary == [{"kind": "paragraph", "html": "Brother Pell sells candles to pilgrims."}]


def test_player_sheet_hides_hidden_stock_and_dm_details(campaign):
    shop = parse_shop_note(campaign, shop_note(campaign))
    player, dm = render_sheet_html(shop, "player"), render_sheet_html(shop, "dm")
    assert "A discount bottle." not in player and "A discount bottle." in dm
    assert "Won't budge." not in player and "Won't budge." in dm
    assert "Brother buys goods at 50% of their value, up to 1,000 gp a day." in player
    assert "Hard sell" not in player and "Hard sell" in dm


def test_missing_price_and_keeper_are_warnings(campaign):
    note = shop_note(campaign)
    note.write_text(SHOP_NOTE.replace("| Candle | 20 | 1 cp |", "| Candle | 20 | |").replace("Brother Pell", "Nobody"), encoding="utf-8")
    warnings = parse_shop_note(campaign, note).warnings
    assert "Stock row 'Candle' has no price." in warnings
    assert any("No NPC note named 'Nobody'" in warning for warning in warnings)


def test_adjust_stock_lowers_qty_and_refuses_overselling():
    new = adjust_stock(SHOP_NOTE, {"Candle": 5, "hidden glow": 1})
    assert "| Candle | 15 | 1 cp | Wax. | |" in new
    assert "[[Potion of Glowing\\|Hidden Glow]] | 0 |" in new
    with pytest.raises(ValueError, match="Only 20"):
        adjust_stock(SHOP_NOTE, {"Candle": 21})
    with pytest.raises(ValueError, match="Not in the stock table"):
        adjust_stock(SHOP_NOTE, {"Unicorn": 1})


needs_browser = pytest.mark.skipif(not browser_available(), reason="Chromium for Playwright isn't installed")


@needs_browser
def test_plan_renders_sheets_and_cards_then_writes_once(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(shops.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    monkeypatch.setattr(items.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    plan = plan_shop(campaign, "the little shrine")
    assert [sheet.audience for sheet in plan.sheets] == ["player", "dm"]
    assert Image.open(plan.sheets[0].preview_png).size == (2112, 1632)       # Letter landscape at 2x
    assert len(plan.cards) == 1 and plan.cards[0].theme == "temple"   # one card, though stocked twice
    assert not (campaign.mechanics.shops_dir / "The Little Shrine").exists()   # dry run leaves the vault alone

    written = apply_shop_plan(plan)
    assert len(written) == 5            # 2 PNGs, 2 PDFs, 1 card
    with pytest.raises(FileExistsError):
        apply_shop_plan(plan)


def test_aliased_stock_keeps_its_shown_name(campaign):
    names = [row.name for row in parse_shop_note(campaign, shop_note(campaign)).stock]
    assert names == ["Potion of Glowing", "Hidden Glow", "Candle"]


def test_dm_sheet_shows_the_real_price_beside_an_override(campaign):
    shop = parse_shop_note(campaign, shop_note(campaign))
    hidden = shop.stock[1]                                   # 10 gp override of a 300 gp item
    assert (hidden.price, hidden.rule_price) == ("10 gp", "300 gp")
    assert "actually 300 gp" in render_sheet_html(shop, "dm")
    assert "actually" not in render_sheet_html(shop, "player")


def test_real_price_is_only_shown_for_items_sold_below_it(campaign):
    note = shop_note(campaign)
    note.write_text(SHOP_NOTE.replace("| [[Potion of Glowing]] | 3 | |", "| [[Potion of Glowing]] | 3 | 500 gp |"), encoding="utf-8")
    shop = parse_shop_note(campaign, note)
    marked_up, discounted = shop.stock[0], shop.stock[1]          # 500 gp and 10 gp, both against a 300 gp rule price
    assert (marked_up.below_rule_price, discounted.below_rule_price) == (False, True)
    assert render_sheet_html(shop, "dm").count("actually 300 gp") == 1


@needs_browser
def test_write_checks_the_disk_not_the_plan(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(shops.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    monkeypatch.setattr(items.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    plan = plan_shop(campaign, "the little shrine", cards=False)
    apply_shop_plan(plan)
    with pytest.raises(FileExistsError):      # the plan still says nothing exists, but the files do now
        apply_shop_plan(plan)
