from matreus import visibility
from matreus.visibility import (
    SpoilerLeakCheckFailed, SourceNote, spoiler_leak_check, cut_chapter, is_excluded, dm_only_parts, player_visible_text,
    require_no_spoiler_leaks, split_vault_only,
)

import pytest

NOTE = """*A ferryman.*

He runs the ferry. %% he can't swim %%

## Campaign Notes

- Took the party across the river.

## Story Notes

He smuggles letters for the thieves' guild.

%% Vault only: nothing below this line is published. %%

He is the guildmaster's brother in disguise.
"""


def test_chapter_cut_happens_before_comments_are_removed():
    body = "Public.\n%% a comment %%\nMore.\n%% Do not sync anything below this line %%\n## DM Notes\nDM-only text."
    assert cut_chapter(body) == "Public.\n\nMore.\n"


def test_split_vault_only():
    public, private = split_vault_only(NOTE)
    assert "He runs the ferry." in public
    assert private.startswith("%% Vault only")
    assert split_vault_only("No line here.") is None


def test_wip_and_placeholder_ignore_comments():
    assert visibility.is_wip("Text.\n#wip")
    assert not visibility.is_wip("Text. %% #wip later %%")
    assert visibility.has_placeholder("*Draft* #placeholder")
    assert not visibility.has_placeholder("%% #placeholder %% Done.")
    assert not visibility.has_placeholder("Issue&#placeholder")


def test_excluded_folders():
    assert is_excluded("Mechanics/Items/Ring.md", ["Mechanics"])
    assert is_excluded("Places\\Regions\\North.md", ["Places/Regions/"])
    assert not is_excluded("Mechanical Notes.md", ["Mechanics"])


def test_dm_only_parts_follow_the_allowlist():
    parts = "\n".join(dm_only_parts(NOTE, allowed_sections=["Campaign Notes"]))
    assert "can't swim" in parts
    assert "smuggles letters" in parts          # Story Notes isn't allowlisted
    assert "guildmaster's brother" in parts
    assert "Took the party across" not in parts
    public = player_visible_text(NOTE, allowed_sections=["Campaign Notes"])
    assert "Took the party across" in public and "smuggles" not in public and "swim" not in public


def test_a_wip_note_is_private_as_a_whole():
    note = "#wip\nThe ferryman is a retired pirate captain from the south."
    assert dm_only_parts(note) == [note]
    assert not spoiler_leak_check("The ferryman is a retired pirate captain.", [SourceNote(note)]).passed


def test_leak_check_finds_private_text():
    sources = [SourceNote(NOTE, allowed_sections=["Campaign Notes"])]
    clean = spoiler_leak_check("He runs the ferry.\n\n- Took the party across the river.", sources)
    assert clean.ran and clean.passed
    leaked = spoiler_leak_check("Rumor: he is the guildmaster's brother in disguise!", sources)
    assert leaked.ran and not leaked.passed
    assert "the guildmaster's brother in disguise" in leaked.leaks


def test_text_that_is_also_public_is_not_a_leak():
    shared = "The old ferryman of the river crossing"
    note = f"{shared} is friendly.\n%% Vault only %%\n{shared} is a spy."
    assert spoiler_leak_check(f"{shared} waved.", [SourceNote(note)]).passed


def test_leak_check_fails_closed():
    """A check that couldn't run must never look like a pass."""
    report = spoiler_leak_check("output", [SourceNote(None)])   # type: ignore[arg-type]
    assert report.ran is False and report.passed is False and report.error
    with pytest.raises(SpoilerLeakCheckFailed, match="could not run"):
        require_no_spoiler_leaks("output", [SourceNote(None)])        # type: ignore[arg-type]
    with pytest.raises(SpoilerLeakCheckFailed, match="DM-only text"):
        require_no_spoiler_leaks("he smuggles letters for the thieves' guild", [SourceNote(NOTE, ["Campaign Notes"])])
