# Test items are made up (or from the CC-BY SRD), never copied from the DMG,
# and art is generated here, so nothing copyrighted lands in this public repo.

import json

import pytest
from PIL import Image

from matreus import items
from matreus.config import CampaignConfig, Mechanics, Rulebooks
from matreus.items import (
    Item, apply_card_plan, card_references, find_item_note, header_line, list_themes, load_theme,
    parse_item_note, placeholder_for, plan_card, render_card_html, text_blocks,
)
from matreus.render import browser_available

WAND_NOTE = """---
name: Wand of Glitter
type: Wand
rarity: Uncommon
attunement: by a spellcaster
charges: 7
recharge: 1d6 + 1 at dawn
source: Homebrew
value: 400 gp
---
## Description
This wand has 7 charges. While holding it, you can expend 1 charge to cast *Faerie Fire* (save DC 13).

***Regaining Charges.*** The wand regains 1d6 + 1 expended charges daily at dawn.

## DM Notes
%% DM note %%
Made by [[Faustus]].
"""

LONG_NOTE = """---
name: Tome of Endless Footnotes
type: Wondrous Item
rarity: Rare
source: Homebrew
---
## Description
{long}

## Card Text
Reading it for an hour grants advantage on one History check.
"""

needs_browser = pytest.mark.skipif(not browser_available(), reason="Chromium for Playwright isn't installed")


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault = tmp_path / "vault"
    items_dir = vault / "Mechanics" / "Items"
    (items_dir / "art").mkdir(parents=True)
    (items_dir / "Wand of Glitter.md").write_text(WAND_NOTE, encoding="utf-8")
    mechanics = Mechanics(
        items_dir=items_dir, art_dir=items_dir / "art", cards_dir=items_dir / "cards",
        shops_dir=vault / "Mechanics" / "Shops", ledger_note=vault / "Mechanics" / "Item Ledger.md",
    )
    return CampaignConfig(
        name="Test", slug="test", vault=vault, story_dir=vault, site_repo=tmp_path / "site",
        chapters_dir=tmp_path, images_dir=tmp_path, images_url="", style_guide=tmp_path / "style.md",
        mechanics=mechanics,
        rulebooks=Rulebooks(dmg="DMG 2024", phb="PHB 2014", spell_pages={"Faerie Fire": 239}),
    )


def test_parse_item_note(campaign):
    item = parse_item_note(campaign.mechanics.items_dir / "Wand of Glitter.md")
    assert item.name == "Wand of Glitter"
    assert item.attunement == "Requires Attunement by a Spellcaster"
    assert item.charges == 7
    assert item.text_section == "Description"
    assert item.blocks[0]["html"].endswith("cast <em>Faerie Fire</em> (save DC 13).")
    assert item.blocks[1]["html"].startswith("<strong><em>Regaining Charges.</em></strong>")
    assert "Faustus" not in json.dumps(item.blocks)   # DM Notes are never part of the card


def test_card_text_section_wins_over_description(tmp_path):
    note = tmp_path / "Tome.md"
    note.write_text(LONG_NOTE.format(long="Very long text. " * 50), encoding="utf-8")
    item = parse_item_note(note)
    assert item.text_section == "Card Text"
    assert item.blocks == [{"kind": "paragraph", "html": "Reading it for an hour grants advantage on one History check."}]


def test_note_without_rules_text_is_an_error(tmp_path):
    note = tmp_path / "Empty.md"
    note.write_text("---\nname: Empty\n---\n## DM Notes\nnothing\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Description"):
        parse_item_note(note)


def test_spells_are_found_in_text_and_frontmatter(campaign):
    item = parse_item_note(campaign.mechanics.items_dir / "Wand of Glitter.md")
    assert item.spells == ["Faerie Fire"]      # not "Regaining Charges.", a bold-italic heading
    note = campaign.mechanics.items_dir / "Wand of Glitter.md"
    note.write_text(WAND_NOTE.replace("value: 400 gp", "spells: [Light, faerie fire]"), encoding="utf-8")
    assert parse_item_note(note).spells == ["Light", "faerie fire"]   # no duplicate from the text


def test_card_references_cite_dmg_page_and_phb_spells():
    books = Rulebooks(dmg="DMG 2024", phb="PHB 2014", spell_pages={"Web": 287})
    item = Item(name="Wand of Web", source="DMG 2024", page=211, spells=["Web", "Darkness"])
    references, warnings = card_references(item, books)
    assert references == ["DMG 2024, p. 211", "Web: PHB 2014, p. 287", "Darkness: PHB 2014"]
    assert warnings == ["No PHB 2014 page for the spell 'Darkness': add it to the campaign's spell-pages.yaml."]


def test_creatures_are_cited_in_the_monster_manual():
    books = Rulebooks(dmg="DMG 2024", mm="MM 2014", creature_pages={"Berserker": 344})
    item = Item(name="Horn", source="DMG 2024", page=270, creatures=["Berserker", "Griffon"])
    references, warnings = card_references(item, books)
    assert references == ["DMG 2024, p. 270", "Berserker: MM 2014, p. 344", "Griffon: MM 2014"]
    assert warnings == ["No MM 2014 page for the creature 'Griffon': add it to the campaign's creature-pages.yaml."]


def test_missing_dmg_page_is_a_warning():
    _, warnings = card_references(Item(name="Crystal Ball", source="DMG 2024"), Rulebooks(dmg="DMG 2024"))
    assert warnings == ["No DMG page for Crystal Ball: add `page:` to the note."]
    assert card_references(Item(name="x", source="Homebrew"), Rulebooks()) == (["Homebrew"], [])


def test_header_line_skips_missing_parts():
    assert header_line(Item(name="x", type="Potion", rarity="Common")) == "Potion, Common"
    assert header_line(Item(name="x", rarity="Rare", attunement="Requires Attunement")) == "Rare (Requires Attunement)"
    assert header_line(Item(name="x")) == ""


def test_text_blocks_handles_bullets_and_escaping():
    blocks = text_blocks("Intro <b>.\n- first\n  continued\n- second")
    assert blocks[0] == {"kind": "paragraph", "html": "Intro &lt;b&gt;."}
    assert blocks[1] == {"kind": "list", "items": ["first continued", "second"]}


def test_placeholder_override_and_unknown(tmp_path):
    assert placeholder_for(Item(name="Odd Thing", placeholder="Potion")) == "potion"
    with pytest.raises(ValueError, match="Unknown placeholder"):
        placeholder_for(Item(name="Odd Thing", placeholder="spaceship"))


def test_every_theme_loads_with_required_keys():
    assert {"default", "arcane-emporium", "alchemist", "smithy", "black-market", "temple"} <= set(list_themes())
    for name in list_themes():
        assert {"accent", "ink", "parchment", "frame", "corners"} <= set(load_theme(name))


def test_render_card_html_uses_placeholder_without_art(campaign):
    item = parse_item_note(campaign.mechanics.items_dir / "Wand of Glitter.md")
    page = render_card_html(item, load_theme("default"))
    assert "Wand of Glitter" in page
    assert '<div class="placeholder"><svg' in page
    assert page.count('class="pip"') == 7


def test_find_item_note_ignores_case_and_suggests(campaign):
    folder = campaign.mechanics.items_dir
    assert find_item_note(folder, "wand of glitter").name == "Wand of Glitter.md"
    with pytest.raises(FileNotFoundError, match="Did you mean: Wand of Glitter"):
        find_item_note(folder, "Wand of Gliter")


def test_missing_art_file_is_an_error(campaign):
    note = campaign.mechanics.items_dir / "Wand of Glitter.md"
    note.write_text(WAND_NOTE.replace("value: 400 gp", "art: nope.png"), encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="nope.png"):
        plan_card(campaign, "Wand of Glitter")


@needs_browser
def test_plan_renders_preview_and_write_never_overwrites(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(items.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    plan = plan_card(campaign, "Wand of Glitter", theme="arcane-emporium")
    assert plan.placeholder == "wand" and not plan.overflow
    assert plan.references == ["Homebrew", "Faerie Fire: PHB 2014, p. 239"]
    assert Image.open(plan.preview).size == (1920, 1080)
    assert not (campaign.mechanics.cards_dir).exists()     # the dry run leaves the vault alone

    assert apply_card_plan(plan) == [plan.output]
    with pytest.raises(FileExistsError):
        apply_card_plan(plan)
    assert apply_card_plan(plan, force=True) == [plan.output]


@needs_browser
def test_art_replaces_placeholder(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(items.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    Image.new("RGBA", (400, 400), (200, 150, 50, 255)).save(campaign.mechanics.art_dir / "glitter.png")
    note = campaign.mechanics.items_dir / "Wand of Glitter.md"
    note.write_text(WAND_NOTE.replace("value: 400 gp", "art: glitter.png"), encoding="utf-8")
    plan = plan_card(campaign, "Wand of Glitter")
    assert plan.art.endswith("glitter.png") and plan.placeholder is None


@needs_browser
def test_overflowing_text_is_reported_and_not_saved(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(items.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    long_note = LONG_NOTE.format(long="An endless footnote about a minor duke. " * 200).split("## Card Text")[0]
    (campaign.mechanics.items_dir / "Tome of Endless Footnotes.md").write_text(long_note, encoding="utf-8")
    plan = plan_card(campaign, "Tome of Endless Footnotes")
    assert plan.overflow
    assert any("Card Text" in warning for warning in plan.warnings)
    with pytest.raises(ValueError, match="doesn't fit"):
        apply_card_plan(plan)


def test_jpeg_art_is_blended_onto_the_parchment(tmp_path):
    item = Item(name="Cape", blocks=[{"kind": "paragraph", "html": "Text."}])
    (tmp_path / "cape.jpeg").write_bytes(b"")
    (tmp_path / "cape.png").write_bytes(b"")
    assert 'class="opaque"' in render_card_html(item, load_theme("default"), tmp_path / "cape.jpeg")
    assert 'class="opaque"' not in render_card_html(item, load_theme("default"), tmp_path / "cape.png")
