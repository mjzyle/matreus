from pathlib import Path

import pytest
import yaml
from PIL import Image

from matreus.chapters import (
    PLACEHOLDER, apply_plan, find_vault_chapter, parse_vault_chapter, plan_chapter, roman_to_int,
    split_front_matter, strip_wikilinks,
)
from matreus.config import CampaignConfig

VAULT_NOTE = """---
tags:
  - in-progress
session-start: "29"
---
*The hunt leads to a [[Places/Helmmar|Dwarven city]]--at war.*

## 1. Into the Mountains
#canon

![[region_mountains.PNG|center|400]]
*The Mountains -- gateway to the Underdark*

A messenger from [[Pylossus]] arrived--with news.
%% DM note: the messenger is a spy %%

Second paragraph.

## 2. Helmmar

You arrived in Helmmar.

## 3. The Great Deceiver

...
"""

OLD_SITE_PAGE = """---

title: The Blood Crusade
chapter: 5
summary: Old summary.

art:
  - src: /assets/images/ch5/stoneshield-mountains.jpg
    alt: Old image
---

*Old summary.*

## The Stoneshield Mountains

Old text.
"""


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault, site = tmp_path / "vault", tmp_path / "site"
    (vault / "Campaign Story").mkdir(parents=True)
    (vault / "zz_Images").mkdir()
    (vault / "Campaign Story" / "V. The Blood Crusade.md").write_text(VAULT_NOTE, encoding="utf-8")
    (vault / "Campaign Story" / "IV. The Old Necromancer.md").write_text("*x*\n\n## A\n\nB\n", encoding="utf-8")
    Image.new("RGB", (3000, 2000), "gray").save(vault / "zz_Images" / "region_mountains.PNG")

    chapters, images = site / "docs" / "_chapters", site / "docs" / "assets" / "images"
    (images / "ch5").mkdir(parents=True)
    chapters.mkdir(parents=True)
    (chapters / "05-the-blood-crusade.md").write_text(OLD_SITE_PAGE, encoding="utf-8")
    Image.new("RGB", (10, 10)).save(images / "ch5" / "stoneshield-mountains.jpg")

    return CampaignConfig(
        name="Test", slug="test", vault=vault, story_dir=vault / "Campaign Story",
        site_repo=site, chapters_dir=chapters, images_dir=images, images_url="/assets/images",
        style_guide=tmp_path / "style-guide.md",
    )


def test_roman_numerals():
    assert [roman_to_int(n) for n in ["I", "IV", "V", "IX", "XIV", "XL"]] == [1, 4, 5, 9, 14, 40]


def test_strip_wikilinks():
    assert strip_wikilinks("[[Phandalin]] and [[People/Matreus|the wizard]] at [[Candlekeep#Library]]") == \
        "Phandalin and the wizard at Candlekeep"


def test_find_vault_chapter_by_number(campaign):
    assert find_vault_chapter(campaign.story_dir, 5).name == "V. The Blood Crusade.md"
    with pytest.raises(FileNotFoundError):
        find_vault_chapter(campaign.story_dir, 9)


def test_parse_vault_chapter(campaign):
    chapter = parse_vault_chapter(campaign.story_dir / "V. The Blood Crusade.md")

    assert (chapter.number, chapter.title) == (5, "The Blood Crusade")
    assert chapter.summary == "The hunt leads to a Dwarven city--at war."
    assert [s.title for s in chapter.sections] == ["Into the Mountains", "Helmmar", "The Great Deceiver"]

    first = chapter.sections[0]
    assert first.image.name == "region_mountains.PNG"
    assert first.image.alt is None                      # center|400 are layout options
    assert first.image.caption == "The Mountains -- gateway to the Underdark"
    assert first.body.startswith("A messenger from Pylossus arrived")
    assert "#canon" not in first.body and "DM note" not in first.body
    assert chapter.sections[2].body == PLACEHOLDER


def test_embed_alt_text_option(tmp_path):
    note = tmp_path / "I. Test.md"
    note.write_text("*s*\n\n## A\n![[pic.png|A dragon over the hills|300]]\n\nText.\n", encoding="utf-8")

    image = parse_vault_chapter(note).sections[0].image

    assert (image.name, image.alt, image.caption) == ("pic.png", "A dragon over the hills", None)


def test_nothing_below_the_do_not_sync_line_is_published(tmp_path):
    note = tmp_path / "VI. Test.md"
    note.write_text(
        "*s*\n\n## 1. Story\n#2026-11-02\nYou met a bard.\n\n"
        "%% Do not sync anything below this line — DM notes only %%\n\n"
        "## DM Notes\n\n### Twist\n\nA twist the players haven't found.\n",
        encoding="utf-8",
    )
    chapter = parse_vault_chapter(note)
    assert [section.title for section in chapter.sections] == ["Story"]
    assert chapter.sections[0].body == "You met a bard."
    assert not chapter.warnings


def test_dm_notes_without_the_marker_warn(tmp_path):
    note = tmp_path / "VI. Test.md"
    note.write_text("*s*\n\n## Story\nText.\n\n## DM Notes\nDM-only text.\n", encoding="utf-8")
    assert any("DM Notes" in warning for warning in parse_vault_chapter(note).warnings)


def test_plan_is_a_dry_run(campaign):
    page = campaign.chapters_dir / "05-the-blood-crusade.md"
    before = page.read_text(encoding="utf-8")

    plan = plan_chapter(campaign, 5)

    assert page.read_text(encoding="utf-8") == before
    assert not (campaign.images_dir / "ch5" / "region-mountains.jpg").exists()
    assert plan.changed and plan.diff
    assert [i.action for i in plan.images] == ["convert"]
    assert plan.orphaned_images == [str(campaign.images_dir / "ch5" / "stoneshield-mountains.jpg")]
    assert any("in-progress" in w for w in plan.warnings)


def test_rendered_page(campaign):
    plan = plan_chapter(campaign, 5)
    front, body = split_front_matter(plan.new_text)

    assert front["title"] == "The Blood Crusade"
    assert front["summary"] == "The hunt leads to a Dwarven city—at war."
    assert front["art"] == [{
        "src": "/assets/images/ch5/region-mountains.jpg",
        "alt": "The Mountains—gateway to the Underdark",
        "caption": "The Mountains—gateway to the Underdark",
    }]                                                   # trailing placeholders trimmed
    assert body.lstrip().startswith("*The hunt leads to a Dwarven city—at war.*")
    assert "## Into the Mountains\n\nA messenger from Pylossus arrived—with news." in body
    assert "## 1." not in body and "![[" not in body


def test_apply_plan_writes_page_and_converts_image(campaign):
    written = apply_plan(plan_chapter(campaign, 5))

    image = campaign.images_dir / "ch5" / "region-mountains.jpg"
    assert str(image) in written
    with Image.open(image) as out:
        assert out.size == (1600, 1067)
    assert (campaign.chapters_dir / "05-the-blood-crusade.md").read_bytes().count(b"\r\n") == 0

    # A second run has nothing left to do.
    again = plan_chapter(campaign, 5)
    assert not again.changed
    assert [i.action for i in again.images] == ["unchanged"]
    assert apply_plan(again) == []


def test_new_page_when_site_has_no_chapter(campaign):
    plan = plan_chapter(campaign, 4)

    assert plan.is_new_page
    assert Path(plan.site_file).name == "04-the-old-necromancer.md"


def test_missing_image_falls_back_to_placeholder(campaign):
    (campaign.vault / "zz_Images" / "region_mountains.PNG").unlink()

    plan = plan_chapter(campaign, 5)

    assert [i.action for i in plan.images] == ["missing"]
    assert "art" not in split_front_matter(plan.new_text)[0]
    assert any("not found" in w for w in plan.warnings)


def test_keeps_unknown_front_matter_keys(campaign):
    page = campaign.chapters_dir / "05-the-blood-crusade.md"
    page.write_text(OLD_SITE_PAGE.replace("chapter: 5", "chapter: 5\nredirect_from: /old/"), encoding="utf-8")

    front, _ = split_front_matter(plan_chapter(campaign, 5).new_text)

    assert front["redirect_from"] == "/old/"
