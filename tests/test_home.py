import pytest

from matreus.config import CampaignConfig
from matreus.home import apply_home_plan, plan_home

HOME_NOTE = """%% The site's home page. Update the status after each session. %%

Welcome to the campaign--all are welcome!

>Next session: *Saturday on Discord*
>Current level: *3*
>Current chapter: *[[I. The First Chapter]]*
>Up next: *[[II. The Second Chapter|Chapter Two]]*
>Rumor: *A dragon stirs* #placeholder

Meet the [[Party/Heroes|heroes]] and visit the [tabletop](https://example.com).

%% ----------------------------------------
   Vault only: nothing below this line is published.
   ---------------------------------------- %%

DM-only text the players haven't learned.
"""

EXISTING_HOME = """---
layout: page
title: Test Campaign
permalink: /
---

Old text.
"""


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault, site = tmp_path / "vault", tmp_path / "site"
    vault.mkdir()
    (vault / "Home.md").write_text(HOME_NOTE, encoding="utf-8")
    chapters = site / "docs" / "_chapters"
    chapters.mkdir(parents=True)
    (chapters / "01-the-first-chapter.md").write_text("---\ntitle: The First Chapter\n---\n", encoding="utf-8")
    return CampaignConfig(
        name="Test Campaign", slug="test", vault=vault, story_dir=vault / "Campaign Story",
        site_repo=site, chapters_dir=chapters, images_dir=site / "docs" / "assets" / "images",
        images_url="/assets/images", style_guide=tmp_path / "style-guide.md",
        home_note=vault / "Home.md", home_file=site / "docs" / "index.markdown",
    )


def test_status_lines_become_a_table_with_chapter_links(campaign):
    plan = plan_home(campaign)
    assert plan.status == [
        {"label": "Next session", "value": "Saturday on Discord"},
        {"label": "Current level", "value": "3"},
        {"label": "Current chapter", "value": "[The First Chapter]({{ '/chapters/01-the-first-chapter/' | relative_url }})"},
        {"label": "Up next", "value": "Chapter Two"},   # not on the site yet: plain text
    ]
    assert "| **Current level** | 3 |" in plan.new_text
    assert any("II. The Second Chapter" in warning for warning in plan.warnings)


def test_vault_only_text_comments_and_placeholders_are_never_published(campaign):
    plan = plan_home(campaign)
    assert "DM-only" not in plan.new_text
    assert "Update the status" not in plan.new_text
    assert "dragon" not in plan.new_text
    assert plan.held_back == ["status: Rumor (still marked #placeholder)"]


def test_paragraphs_get_style_rules_and_plain_wikilinks(campaign):
    plan = plan_home(campaign)
    assert "Welcome to the campaign—all are welcome!" in plan.new_text
    assert "Meet the heroes and visit the [tabletop](https://example.com)." in plan.new_text


def test_new_page_gets_default_front_matter(campaign):
    plan = plan_home(campaign)
    assert plan.is_new_page and plan.changed
    assert plan.new_text.startswith("---\nlayout: page\ntitle: Test Campaign\npermalink: /\n---\n\nWelcome")


def test_existing_front_matter_is_kept(campaign):
    campaign.home_file.write_text(EXISTING_HOME.replace("Test Campaign", "Custom Title"), encoding="utf-8")
    plan = plan_home(campaign)
    assert not plan.is_new_page
    assert "title: Custom Title" in plan.new_text
    assert "-Old text." in plan.diff


def test_dry_run_writes_nothing_and_apply_writes_once(campaign):
    plan = plan_home(campaign)
    assert not campaign.home_file.exists()
    assert apply_home_plan(plan) == [str(campaign.home_file)]
    assert campaign.home_file.read_text(encoding="utf-8") == plan.new_text
    assert not plan_home(campaign).changed   # a second sync has nothing to do


FOOTER = """
## Site Footer

Unofficial Fan Content--not endorsed.
"""


def test_footer_section_goes_to_the_data_file_not_the_page(campaign):
    note = HOME_NOTE.replace("%% ----", FOOTER + "\n%% ----", 1)
    campaign.home_note.write_text(note, encoding="utf-8")
    campaign.home_footer_file = campaign.site_repo / "docs" / "_data" / "footer.yml"
    plan = plan_home(campaign)
    assert "Fan Content" not in plan.new_text and "Site Footer" not in plan.new_text
    assert plan.footer_text.endswith("text: |\n  Unofficial Fan Content—not endorsed.\n")
    assert apply_home_plan(plan) == [str(campaign.home_file), str(campaign.home_footer_file)]
    assert not plan_home(campaign).footer_changed


def test_footer_below_the_vault_only_line_is_not_published(campaign):
    campaign.home_note.write_text(HOME_NOTE + FOOTER, encoding="utf-8")
    campaign.home_footer_file = campaign.site_repo / "docs" / "_data" / "footer.yml"
    plan = plan_home(campaign)
    assert plan.footer_file is None and not plan.footer_changed
    assert any("below the Vault-only line" in warning for warning in plan.warnings)
    apply_home_plan(plan)
    assert not campaign.home_footer_file.exists()


def test_missing_config_or_note_is_an_error(campaign):
    campaign.home_note.unlink()
    with pytest.raises(FileNotFoundError):
        plan_home(campaign)
    campaign.home_note = None
    with pytest.raises(ValueError):
        plan_home(campaign)
