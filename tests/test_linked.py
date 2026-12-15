import pytest
from PIL import Image

from matreus.chapters import apply_plan, plan_chapter
from matreus.config import CampaignConfig, LinkedPages, WikiCategory
from matreus.links import find_note, link_wikilinks, wikilink_names

VAULT_ONLY = """%% ------------------------------------------------------------------------
   Vault only: nothing below this line is published.
   ------------------------------------------------------------------------ %%
"""

CHAPTER = """*The party meets [[Old Sage|the sage]] and hears of [[Far Mountains]].*

## 1. On the Road

#2026-01-01
You met [[Old Sage]], who spoke of [[Dungeon Key]], [[Draft Person]], and [[Unready Friend]].
[[Hero]] asked about [[Nobody]] and [[Ancient Tower]].

%% Do not sync anything below this line %%

## DM Notes

[[Hidden Villain]] is watching.
"""

SAGE = """![[sage.png|An old man with a lantern|center|450]]
*Art credit: someone*

>*Old Sage of the Hills*
>*Human*

The sage lives alone in the hills, and knows the way to [[Ancient Tower]].

## Campaign Notes

%% AI-generated section %%

- **Chapter I, The First Chapter:** Met the party on the road near [[Ancient Tower]] and [[Far Mountains]].

""" + VAULT_ONLY + """
## True Backstory

The sage is secretly a dragon.
"""

TOWER = """>*A ruined tower*

The tower has stood empty for a century.

""" + VAULT_ONLY + """
## Areas

A trapdoor leads to the treasure.
"""

DUNGEON_KEY = """*Read aloud: the door creaks open.*

## Room 1

Three goblins and a chest of gold.
"""

DRAFT = """>*Someone* #placeholder

Not written yet.

""" + VAULT_ONLY

FRIEND = """>*A friend*

A friend of the party.

""" + VAULT_ONLY

# Not ready for players: tagged #wip at the top.
UNREADY_FRIEND = "#wip\n" + FRIEND


@pytest.fixture
def campaign(tmp_path) -> CampaignConfig:
    vault, site = tmp_path / "vault", tmp_path / "site"
    notes = {
        "Campaign Story/I. The First Chapter.md": CHAPTER,
        "Characters/Allies/Old Sage.md": SAGE,
        "Characters/Allies/Draft Person.md": DRAFT,
        "Characters/Allies/Unready Friend.md": UNREADY_FRIEND,
        "Places/Points of Interest/Ancient Tower.md": TOWER,
        "Places/Points of Interest/Dungeon Key.md": DUNGEON_KEY,
        "Places/Regions/Far Mountains.md": TOWER,
        "Characters/Antagonists/Hidden Villain.md": FRIEND,
        "Party/Hero.md": "A hero.\n",
        "zz_ToBeSorted/Nobody.md": "An old draft.\n",
    }
    for name, text in notes.items():
        path = vault / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    Image.new("RGB", (200, 200), "gray").save(vault / "Characters" / "sage.png")
    (site / "docs" / "_party").mkdir(parents=True)
    (site / "docs" / "_party" / "hero.md").write_text("---\ntitle: Hero\n---\n", encoding="utf-8")
    (site / "docs" / "_chapters").mkdir(parents=True)

    party = WikiCategory(
        name="party", vault_dir=vault / "Party", site_dir=site / "docs" / "_party",
        publish_details=[], publish_sections=[],
    )
    linked = LinkedPages(
        site_dir=site / "docs" / "_wiki", url="/wiki",
        exclude_dirs=["Places/Regions"],
        ai_sections=["Campaign Notes"], ai_note="Written by AI.",
    )
    return CampaignConfig(
        name="Test", slug="test", vault=vault, story_dir=vault / "Campaign Story",
        site_repo=site, chapters_dir=site / "docs" / "_chapters",
        images_dir=site / "docs" / "assets" / "images", images_url="/assets/images",
        style_guide=tmp_path / "style-guide.md", wiki={"party": party}, linked_pages=linked,
    )


def statuses(plan) -> dict[str, str]:
    return {linked.name: linked.status for linked in plan.linked_pages}


def test_wikilink_helpers():
    text = "See [[Folder/Old Sage|the sage]], [[Old Sage]], and ![[image.png]]."
    assert wikilink_names(text) == ["Old Sage"]
    assert link_wikilinks(text, {}) == "See the sage, Old Sage, and ![[image.png]]."


def test_find_note_skips_old_drafts(campaign):
    assert find_note(campaign.vault, "old sage").name == "Old Sage.md"
    assert find_note(campaign.vault, "Nobody") is None


def test_each_link_is_sorted(campaign):
    plan = plan_chapter(campaign, 1)
    assert statuses(plan) == {
        "Old Sage": "publish",
        "Far Mountains": "excluded",
        "Dungeon Key": "blocked",       # no Vault-only line
        "Draft Person": "blocked",      # still marked #placeholder
        "Unready Friend": "wip",
        "Hero": "party",
        "Nobody": "missing",
        "Ancient Tower": "publish",
    }
    # Links below the "Do not sync" marker are never looked at.
    assert "Hidden Villain" not in statuses(plan)


def test_chapter_links_only_to_pages_on_the_site(campaign):
    text = plan_chapter(campaign, 1).new_text
    assert "[Old Sage]({{ '/wiki/old-sage/' | relative_url }})" in text
    assert "[the sage]({{ '/wiki/old-sage/' | relative_url }})" in text   # summary keeps its alias
    assert "[Hero]({{ '/party/hero/' | relative_url }})" in text
    for plain in ("Dungeon Key", "Draft Person", "Unready Friend", "Nobody", "Far Mountains"):
        assert plain in text and f"[{plain}]" not in text
    assert "summary: The party meets the sage and hears of Far Mountains." in text   # front matter stays plain
    assert "[[" not in text


def test_linked_page_publishes_only_the_public_part(campaign):
    sage = next(page for page in plan_chapter(campaign, 1).linked_pages if page.name == "Old Sage")
    text = sage.new_text
    assert "taglines:\n  - Old Sage of the Hills\n  - Human" in text
    assert "caption: 'Art credit: someone'" in text
    assert "alt: An old man with a lantern" in text
    assert '<p class="ai-note">Written by AI.</p>' in text
    assert "[Ancient Tower]({{ '/wiki/ancient-tower/' | relative_url }})" in text   # published too
    assert "Far Mountains" in text and "[Far Mountains]" not in text
    for dm_only in ("dragon", "True Backstory", "AI-generated section", "Art credit: someone\n\nThe sage"):
        assert dm_only not in text


def test_blocked_pages_say_why(campaign):
    plan = {page.name: page for page in plan_chapter(campaign, 1).linked_pages}
    assert "No Vault-only line" in plan["Dungeon Key"].problems[0]
    assert "#placeholder" in plan["Draft Person"].problems[0]
    assert plan["Dungeon Key"].new_text == "" and plan["Dungeon Key"].url is None


def test_campaign_notes_are_checked_for_this_chapter(campaign):
    plan = {page.name: page for page in plan_chapter(campaign, 1).linked_pages}
    assert not any("Chapter I" in warning for warning in plan["Old Sage"].warnings)
    assert "No Campaign Notes yet." in plan["Ancient Tower"].warnings


def test_write_publishes_the_chapter_and_passing_pages_only(campaign):
    written = apply_plan(plan_chapter(campaign, 1))
    wiki = campaign.linked_pages.site_dir
    assert sorted(path.name for path in wiki.iterdir()) == ["ancient-tower.md", "old-sage.md"]
    assert str(wiki / "old-sage.md") in written
    assert (campaign.chapters_dir / "01-the-first-chapter.md").exists()
    assert not any(page.changed for page in plan_chapter(campaign, 1).linked_pages if page.status == "publish")


def test_without_linked_pages_config_links_fall_back_to_plain_text(campaign):
    campaign.linked_pages = None
    plan = plan_chapter(campaign, 1)
    assert statuses(plan)["Old Sage"] == "excluded"
    assert "[Old Sage]" not in plan.new_text


def test_wip_tag_keeps_even_a_published_party_page_plain(campaign):
    (campaign.vault / "Party" / "Hero.md").write_text("#wip\nA hero.\n", encoding="utf-8")
    plan = plan_chapter(campaign, 1)
    assert statuses(plan)["Hero"] == "wip"
    assert "[Hero]" not in plan.new_text


def test_wip_inside_a_comment_does_not_count(campaign):
    note = campaign.vault / "Characters" / "Allies" / "Unready Friend.md"
    note.write_text("%% remember to tag #wip if needed %%\n" + FRIEND, encoding="utf-8")
    assert statuses(plan_chapter(campaign, 1))["Unready Friend"] == "publish"
