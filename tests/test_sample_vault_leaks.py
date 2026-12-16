"""The phase 0 gate: no DM-only content in the sample vault reaches the site.

Every piece of DM-only content in the sample vault (below a Do-not-sync or Vault-only line, in a
non-allowlisted section, in a #wip note, in an excluded folder) contains the
word "Hushmark". These tests run the real sync tools over the whole sample
campaign and check the output two ways: the canary word, and the leak check
(the spoiler leak check) that the app runs before staging anything.
"""

from matreus.chapters import apply_plan, plan_chapter
from matreus.home import apply_home_plan, plan_home
from matreus.pages import apply_page_plan, plan_page
from matreus.visibility import SourceNote, spoiler_leak_check, require_no_spoiler_leaks

from conftest import vault_notes

CANARY = "hushmark"


def every_output(campaign) -> dict[str, str]:
    """What a full sync of the sample campaign would publish, by where it would go."""
    outputs = {}
    chapter = plan_chapter(campaign, 1)
    outputs[chapter.site_file] = chapter.new_text
    for linked in chapter.linked_pages:
        if linked.status == "publish":
            outputs[linked.site_file] = linked.new_text
    for path in sorted(campaign.wiki["party"].vault_dir.glob("*.md")):
        page = plan_page(campaign, "party", path.stem)
        outputs[page.site_file] = page.new_text
    home = plan_home(campaign)
    outputs[str(campaign.home_file)] = home.new_text
    if home.footer_text:
        outputs[str(campaign.home_footer_file)] = home.footer_text
    return outputs


def sources(campaign) -> list[SourceNote]:
    party_dir = campaign.wiki["party"].vault_dir.relative_to(campaign.vault).as_posix() + "/"
    allowed = campaign.wiki["party"].publish_sections
    return [
        SourceNote(text, allowed if path.startswith(party_dir) else None)
        for path, text in vault_notes(campaign.vault).items()
    ]


def test_the_sample_vault_has_dm_only_content_to_find(sample_campaign):
    dm_only = [path for path, text in vault_notes(sample_campaign.vault).items() if CANARY in text.lower()]
    assert len(dm_only) >= 10


def test_no_dm_only_content_reaches_any_page(sample_campaign):
    outputs = every_output(sample_campaign)
    assert len(outputs) >= 7   # chapter, two linked pages, three party pages, home, footer
    for where, text in outputs.items():
        assert CANARY not in text.lower(), where


def test_leak_check_passes_on_every_page(sample_campaign):
    notes = sources(sample_campaign)
    for where, text in every_output(sample_campaign).items():
        report = require_no_spoiler_leaks(text, notes)
        assert report.ran and report.passed, where


def test_leak_check_catches_dm_only_text_pasted_into_a_page(sample_campaign):
    page = plan_page(sample_campaign, "party", "Wren Ashdown").new_text
    tampered = page + "\nWren's missing father is the cartographer who drew the abbey's hidden tunnels.\n"
    report = spoiler_leak_check(tampered, sources(sample_campaign))
    assert report.ran and not report.passed


def test_written_site_has_no_dm_only_content(sample_campaign):
    """The same check on the files the tools actually write, not just their plans."""
    apply_plan(plan_chapter(sample_campaign, 1))
    for path in sorted(sample_campaign.wiki["party"].vault_dir.glob("*.md")):
        apply_page_plan(plan_page(sample_campaign, "party", path.stem))
    apply_home_plan(plan_home(sample_campaign))
    written = [path for path in sample_campaign.site_repo.rglob("*") if path.is_file()]
    assert len(written) >= 8
    for path in written:
        assert CANARY not in path.read_text(encoding="utf-8").lower(), path


def test_the_vault_is_never_modified(sample_campaign):
    before = vault_notes(sample_campaign.vault)
    apply_plan(plan_chapter(sample_campaign, 1))
    apply_home_plan(plan_home(sample_campaign))
    assert vault_notes(sample_campaign.vault) == before
