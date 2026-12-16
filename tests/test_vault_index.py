import os
import time

from matreus.vault_index import VaultIndex, parse_note


def test_parse_note_records_structure_and_markers():
    text = "---\ntags: [canon]\n---\n*Summary.*\n\n## 1. Arrival\n#2026-01-10\nMet [[Brother Aldous|the monk]].\n%% [[Hidden]] %%\n#wip\n"
    entry = parse_note(text, "Campaign Story/I. Arrival.md", 1.0)
    assert entry.name == "I. Arrival" and entry.folder == "Campaign Story"
    assert entry.headings == ["1. Arrival"]
    assert entry.links == ["Brother Aldous"]          # links inside comments don't count
    assert entry.tags == ["canon", "2026-01-10", "wip"]
    assert entry.is_wip and not entry.has_vault_only


def test_index_the_sample_vault(sample_campaign, tmp_path):
    index = VaultIndex(sample_campaign.vault, tmp_path / "index.sqlite3")
    report = index.refresh()
    assert report.added == 18 and not report.errors       # zz_ drafts are skipped
    assert index.get("zz old idea") is None and index.get("Old Idea") is None

    aldous = index.get("brother aldous")
    assert aldous.folder == "Characters/Allies" and aldous.has_vault_only
    assert index.get("Abbess Morwen").is_wip
    assert not index.get("The Drowned Abbey").has_vault_only
    assert index.get("I. The Lantern Road").has_do_not_sync
    assert "Campaign Story/I. The Lantern Road.md" in index.backlinks("Brother Aldous")
    assert [note.name for note in index.search("lantern")][:2] == ["I. The Lantern Road", "Lantern of Revealing"]
    assert len(index.notes("Characters")) == 3

    stats = index.stats()
    assert stats.notes == 18 and stats.wip == 1 and stats.refreshed_at


def test_refresh_only_rereads_changed_notes(sample_campaign, tmp_path):
    index = VaultIndex(sample_campaign.vault, tmp_path / "index.sqlite3")
    index.refresh()
    assert index.refresh().unchanged == 18

    note = sample_campaign.vault / "Characters" / "Allies" / "Old Pell.md"
    note.write_text("Rewritten, and now linked to [[Millbrook]].\n", encoding="utf-8")
    later = time.time() + 5
    os.utime(note, (later, later))
    (sample_campaign.vault / "Backlog.md").unlink()
    (sample_campaign.vault / "New Note.md").write_text("Hello.\n", encoding="utf-8")

    report = index.refresh()
    assert (report.added, report.updated, report.removed) == (1, 1, 1)
    assert "Characters/Allies/Old Pell.md" in index.backlinks("millbrook")


def test_update_and_remove_one_file(sample_campaign, tmp_path):
    index = VaultIndex(sample_campaign.vault, tmp_path / "index.sqlite3")
    path = sample_campaign.vault / "Prep" / "Session 4 Prep.md"
    path.write_text("## Plan\n[[Old Pell]] returns.\n", encoding="utf-8")
    index.update_file(path)
    assert index.get("Session 4 Prep").headings == ["Plan"]
    index.remove_file(path)
    assert index.get("Session 4 Prep") is None


def test_watcher_picks_up_a_note_edited_outside_the_app(sample_campaign, tmp_path):
    from matreus.vault_watch import VaultWatcher

    index = VaultIndex(sample_campaign.vault, tmp_path / "index.sqlite3")
    index.refresh()
    watcher = VaultWatcher(index)
    watcher.start()
    try:
        (sample_campaign.vault / "Prep" / "From the iPad.md").write_text("## Ideas\n", encoding="utf-8")
        deadline = time.time() + 5
        while index.get("From the iPad") is None and time.time() < deadline:
            time.sleep(0.05)
    finally:
        watcher.stop()
    assert index.get("From the iPad").headings == ["Ideas"]
