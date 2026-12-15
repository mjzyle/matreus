import pytest
import yaml
from PIL import Image

from matreus.chapters import split_front_matter
from matreus.config import CampaignConfig, WikiCategory
from matreus.pages import apply_page_plan, clean_value, parse_vault_page, plan_page

VAULT_NOTE = """![[player_celeana.jpg|center|450]]
>Player name: *Robin*
>Race: *[[Wood Elves|Wood Elf]]*
>Class: *Druid*
>Home: *The Mossy Glen, [[Testwood]]*

## Player Preferences

- Exploring

## Gameplay Details

### Level 1

- **Druidic**

## Backstory

Celeana grew up in the forest--alone.
%% DM note: she keeps a hidden journal %%

### Later years

She prayed to Selune.

## Story Notes

- A hidden tie to [[Thalorian]].
"""


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault, site = tmp_path / "vault", tmp_path / "site"
    (vault / "Party").mkdir(parents=True)
    (vault / "zz_Images").mkdir()
    (vault / "Party" / "Celeana.md").write_text(VAULT_NOTE, encoding="utf-8")
    Image.new("RGB", (2000, 2000), "gray").save(vault / "zz_Images" / "player_celeana.jpg")
    images = site / "docs" / "assets" / "images"
    images.mkdir(parents=True)

    party = WikiCategory(
        name="party", vault_dir=vault / "Party", site_dir=site / "docs" / "_party",
        publish_details=["Race", "Class", "Home"], publish_sections=["Backstory"],
        landing_note="Five Iron Legends", landing_file=site / "docs" / "party.md",
        player_sections=["Backstory"], player_label="From the Player's Quill",
    )
    return CampaignConfig(
        name="Test", slug="test", vault=vault, story_dir=vault / "Campaign Story",
        site_repo=site, chapters_dir=site / "docs" / "_chapters", images_dir=images,
        images_url="/assets/images", style_guide=tmp_path / "style-guide.md", wiki={"party": party},
    )


def test_clean_value():
    assert clean_value("*Half-[[Wood Elf]]*") == "Half-Wood Elf"
    assert clean_value("_Female_") == "Female"
    assert clean_value("*Morgan") == "*Morgan"   # unbalanced emphasis is left alone


def test_only_approved_details_and_sections_are_kept(campaign):
    page = parse_vault_page(campaign.vault / "Party" / "Celeana.md", campaign.wiki["party"])
    assert page.portrait == {"name": "player_celeana.jpg", "alt": None}
    assert page.details == [
        {"label": "Race", "value": "Wood Elf"},
        {"label": "Class", "value": "Druid"},
        {"label": "Home", "value": "The Mossy Glen, Testwood"},
    ]
    assert [heading for heading, _ in page.sections] == ["Backstory"]
    assert page.held_back == [
        "detail: Player name",
        "section: Player Preferences",
        "section: Gameplay Details",
        "section: Story Notes",
    ]


def test_plan_renders_page_and_never_leaks_held_back_content(campaign):
    plan = plan_page(campaign, "party", "celeana")    # name match ignores case
    assert plan.is_new_page and plan.changed
    assert plan.images[0].action == "convert"

    front, body = split_front_matter(plan.new_text)
    assert front["title"] == "Celeana"
    assert front["portrait"] == {"src": "/assets/images/party/player-celeana.jpg", "alt": "Portrait of Celeana"}
    assert "grew up in the forest—alone." in body                  # S-001
    assert "### Later years\n\nShe prayed to Selûne." in body       # S-003; ### stays in the section
    for dm_only in ("Robin", "Druidic", "Exploring", "Thalorian", "DM note"):
        assert dm_only not in plan.new_text


def test_italic_first_line_is_the_summary(campaign):
    note = campaign.vault / "Party" / "Celeana.md"
    note.write_text("*A [[Wood Elves|Wood Elf]] druid--far from home.*\n" + VAULT_NOTE, encoding="utf-8")
    plan = plan_page(campaign, "party", "Celeana")
    front, body = split_front_matter(plan.new_text)
    assert front["summary"] == "A Wood Elf druid—far from home."
    assert "far from home" not in body             # not repeated as intro text
    assert front["portrait"]["src"].endswith("player-celeana.jpg")

    # A draft summary still marked #placeholder is held back, not published.
    note.write_text("*==A druid.==* #placeholder\n" + VAULT_NOTE, encoding="utf-8")
    plan = plan_page(campaign, "party", "Celeana")
    assert "summary" not in split_front_matter(plan.new_text)[0]
    assert "summary (still marked #placeholder)" in plan.held_back


def test_sections_with_placeholders_are_held_back(campaign):
    note = campaign.vault / "Party" / "Celeana.md"
    campaign.wiki["party"].publish_sections.append("Skills")
    note.write_text(VAULT_NOTE + "\n## Skills\n\n### Wild Shape\n\n==A draft.== #placeholder\n", encoding="utf-8")
    plan = plan_page(campaign, "party", "Celeana")
    assert "section: Skills (still marked #placeholder)" in plan.held_back
    assert "## Skills" not in plan.new_text and "A draft" not in plan.new_text
    assert "## Backstory" in plan.new_text               # finished sections still publish
    assert not any("#placeholder" in w for w in plan.warnings)

    note.write_text(VAULT_NOTE + "\n## Skills\n\n### Wild Shape\n\nRewritten.\n", encoding="utf-8")
    assert "## Skills" in plan_page(campaign, "party", "Celeana").new_text


def test_detail_values_with_placeholders_are_held_back(campaign):
    note = campaign.vault / "Party" / "Celeana.md"
    note.write_text(VAULT_NOTE.replace(">Home: *The Mossy Glen, [[Testwood]]*",
                                       ">Home: ==*The Mossy Glen*== #placeholder"), encoding="utf-8")
    plan = plan_page(campaign, "party", "Celeana")
    assert "detail: Home (still marked #placeholder)" in plan.held_back
    assert "Mossy Glen" not in plan.new_text


def test_placeholder_comment_warns(campaign):
    note = campaign.vault / "Party" / "Celeana.md"
    note.write_text("%% PLACEHOLDER: alt text below was drafted. %%\n" + VAULT_NOTE, encoding="utf-8")
    plan = plan_page(campaign, "party", "Celeana")
    assert any("Placeholder comment still in the note" in w for w in plan.warnings)


def test_player_written_sections_go_on_a_labelled_card(campaign):
    _, body = split_front_matter(plan_page(campaign, "party", "Celeana").new_text)
    assert body.lstrip().startswith(
        "## Backstory\n\n"
        '<div class="player-card" markdown="1">\n\n'
        "<p class=\"player-card-label\">From the Player's Quill</p>\n\n"
        "Celeana grew up"
    )
    assert body.rstrip().endswith("She prayed to Selûne.\n\n</div>")


def test_ai_sections_get_a_callout_and_empty_sections_are_held_back(campaign):
    party = campaign.wiki["party"]
    party.publish_sections.append("Campaign Notes")
    party.ai_sections, party.ai_note = ["Campaign Notes"], "An AI-written summary."
    note = campaign.vault / "Party" / "Celeana.md"
    note.write_text(VAULT_NOTE + "\n## Campaign Notes\n\n%% Drafted by AI. %%\n", encoding="utf-8")
    plan = plan_page(campaign, "party", "Celeana")
    assert "section: Campaign Notes (empty)" in plan.held_back
    assert "## Campaign Notes" not in plan.new_text

    note.write_text(VAULT_NOTE + "\n## Campaign Notes\n\nShe met [[Matreus]] at Candlekeep.\n", encoding="utf-8")
    body = split_front_matter(plan_page(campaign, "party", "Celeana").new_text)[1]
    assert body.rstrip().endswith(
        "## Campaign Notes\n\n"
        '<p class="ai-note">An AI-written summary.</p>\n\n'
        "She met Matreus at Candlekeep."
    )


def test_write_then_resync_is_a_no_op(campaign):
    plan = plan_page(campaign, "party", "Celeana")
    written = apply_page_plan(plan)
    assert len(written) == 2
    assert (campaign.images_dir / "party" / "player-celeana.jpg").exists()

    again = plan_page(campaign, "party", "Celeana")
    assert not again.changed
    assert again.images[0].action == "unchanged"


def test_unknown_category_and_missing_note(campaign):
    with pytest.raises(ValueError, match="configured: party"):
        plan_page(campaign, "places", "Helmmar")
    with pytest.raises(FileNotFoundError):
        plan_page(campaign, "party", "Nobody")


def test_landing_note_becomes_the_category_page(campaign):
    (campaign.vault / "Party" / "Five Iron Legends.md").write_text(
        "Five heroes--bound by fate.\n\n## Story Notes\n\nDM-only text.\n", encoding="utf-8",
    )
    plan = plan_page(campaign, "party", "five iron legends")
    assert plan.is_landing
    assert plan.site_file == str(campaign.site_repo / "docs" / "party.md")

    front, body = split_front_matter(plan.new_text)
    assert front == {"title": "Five Iron Legends", "layout": "landing", "lists": "party", "permalink": "/party/"}
    assert body.strip() == "Five heroes—bound by fate."
    assert plan.held_back == ["section: Story Notes"]

    # Ordinary notes still go to the collection.
    assert not plan_page(campaign, "party", "Celeana").is_landing


def test_note_with_nothing_publishable_warns(campaign):
    (campaign.vault / "Party" / "Naya.md").write_text("## Story Notes\n\nDM-only text.\n", encoding="utf-8")
    plan = plan_page(campaign, "party", "Naya")
    assert any("Nothing to publish" in w for w in plan.warnings)
    assert "DM-only" not in plan.new_text
