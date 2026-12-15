# Test handouts use made-up verse, so no campaign text lands in this public repo.

import random

import pytest
from PIL import Image

from matreus import handouts
from matreus.config import CampaignConfig
from matreus.handouts import (
    PIGMENTS, apply_handout_plan, list_glyphs, list_handouts, parse_glyph, parse_handout_note,
    plan_handout, render_handout_html, torn_edge,
)
from matreus.render import browser_available

NOTE = """---
title: A Rhyme for Testing
margins:
  - stanza: 1
    left: dragon
    right: gem red
  - stanza: 2
    left: ["gem black", "gem #123456"]   # hex colors need quotes: YAML reads " #" as a comment
  - stanza: 9
    left: wizard
---
## Text

Roses are *red*,
Dragons are too.

Here is a second stanza,
Short and true.

## DM Notes
DM only: the dragon is a duck.
"""


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault = tmp_path / "vault"
    (vault / "Prep").mkdir(parents=True)
    (vault / "Prep" / "Rhyme.md").write_text(NOTE, encoding="utf-8")
    (vault / "Prep" / "Session plan.md").write_text("## Ideas\nNot a handout.\n", encoding="utf-8")
    return CampaignConfig(
        name="Test", slug="test", vault=vault, story_dir=vault, site_repo=tmp_path / "site",
        chapters_dir=tmp_path, images_dir=tmp_path, images_url="", style_guide=tmp_path / "style.md",
        handouts_dir=vault / "Prep",
    )


def test_parse_keeps_lines_and_places_drawings(campaign):
    handout = parse_handout_note(campaign.handouts_dir / "Rhyme.md")
    assert handout.title == "A Rhyme for Testing"
    assert handout.stanzas == [["Roses are <em>red</em>,", "Dragons are too."], ["Here is a second stanza,", "Short and true."]]
    assert [glyph.name for glyph in handout.margins[1]["left"]] == ["dragon"]
    assert handout.margins[1]["right"][0].pigment == PIGMENTS["red"]
    assert [glyph.pigment for glyph in handout.margins[2]["left"]] == [PIGMENTS["black"], "#123456"]
    assert handout.warnings == ["Margin drawing for stanza 9, but the text has 2 stanzas; skipped."]


def test_unknown_drawings_and_pigments_are_errors():
    with pytest.raises(ValueError, match="Unknown drawing 'unicorn'"):
        parse_glyph("unicorn")
    with pytest.raises(ValueError, match="Unknown pigment 'plaid'"):
        parse_glyph("gem plaid")
    assert {"dragon", "wizard", "gem", "staff-broken"} <= set(list_glyphs())


def test_html_has_verse_and_drawings_but_not_dm_notes(campaign):
    page = render_handout_html(parse_handout_note(campaign.handouts_dir / "Rhyme.md"))
    assert "Dragons are too." in page and "A Rhyme for Testing" in page
    assert page.count('class="glyph"') == 4
    assert "duck" not in page


def test_torn_edge_is_repeatable_and_stays_on_the_sheet():
    edge = torn_edge(random.Random("same"))
    assert edge == torn_edge(random.Random("same"))
    numbers = [float(value) for value in edge.replace("polygon(", "").replace(")", "").replace("%", "").replace(",", " ").split()]
    assert all(0 <= number <= 100 for number in numbers)


def test_list_only_includes_notes_with_text(campaign):
    assert list_handouts(campaign) == ["Rhyme"]


needs_browser = pytest.mark.skipif(not browser_available(), reason="Chromium for Playwright isn't installed")


@needs_browser
def test_plan_renders_letter_portrait_and_writes_once(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(handouts.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    plan = plan_handout(campaign, "rhyme")
    assert not plan.overflow
    assert Image.open(plan.preview_png).size == (1632, 2112)        # 8.5 x 11 in at 96 px/in, 2x
    assert not (campaign.handouts_dir / "Rhyme").exists()           # dry run leaves the vault alone
    assert len(apply_handout_plan(plan)) == 2
    with pytest.raises(FileExistsError):
        apply_handout_plan(plan)
