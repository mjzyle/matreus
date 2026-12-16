import pytest
import yaml

from matreus.config import CAMPAIGNS_DIR, _rulebooks
from matreus.rulebooks import RulebookChoice, parse_rulebooks, save_rulebooks, validate_choice

CAMPAIGN = """# A comment that must survive.
name: Test
rulebooks:
  # Old-style labels.
  dmg: DMG 2024
  phb: PHB 2014
  mm: MM 2014
  spell_pages: spell-pages.yaml
handouts:
  dir: Prep   # also kept
"""


def test_shadow_of_dragons_still_cites_the_same_books():
    data = yaml.safe_load((CAMPAIGNS_DIR / "shadow-of-dragons" / "campaign.yaml").read_text(encoding="utf-8"))
    books = _rulebooks(CAMPAIGNS_DIR / "shadow-of-dragons", data["rulebooks"])
    assert (books.dmg, books.phb, books.mm) == ("DMG 2024", "PHB 2014", "MM 2014")
    assert books.spell_pages["Web"] == 287


def test_new_and_legacy_forms_agree():
    legacy = parse_rulebooks({"dmg": "DMG 2024", "phb": "PHB 2014", "mm": "MM 2014", "creature_pages": "c.yaml"})
    new = parse_rulebooks({
        "items": {"book": "DMG", "edition": "2024"},
        "spells": {"book": "PHB", "edition": 2014},
        "monsters": {"book": "MM", "edition": "2014", "pages": "c.yaml"},
    })
    assert legacy == new
    assert parse_rulebooks(None)["spells"] == RulebookChoice(book="PHB")


@pytest.mark.parametrize("choice, problem", [
    (RulebookChoice("XGE", "2017"), "unknown book"),
    (RulebookChoice("MM", "2024"), "no '2024' edition"),
    (RulebookChoice("PHB", "2014", "../../.env"), "not a path"),
    (RulebookChoice("PHB", "2014", "C:\\elsewhere.yaml"), "not a path"),
    (RulebookChoice("PHB", "2014", "missing.yaml"), "no page lookup file"),
])
def test_invalid_choices_are_refused(tmp_path, choice, problem):
    assert any(problem in p for p in validate_choice("spells", choice, tmp_path))


def test_save_keeps_comments_and_retires_the_legacy_form(tmp_path):
    path = tmp_path / "campaign.yaml"
    path.write_text(CAMPAIGN, encoding="utf-8")
    (tmp_path / "spell-pages-2024.yaml").write_text("Web: 1\n", encoding="utf-8")
    choices = parse_rulebooks(yaml.safe_load(CAMPAIGN)["rulebooks"])
    choices["spells"] = RulebookChoice("PHB", "2024", "spell-pages-2024.yaml")
    save_rulebooks(path, choices)

    text = path.read_text(encoding="utf-8")
    assert "# A comment that must survive." in text and "# also kept" in text
    assert "phb:" not in text and "spell_pages" not in text
    saved = parse_rulebooks(yaml.safe_load(text)["rulebooks"])
    assert saved["spells"].label == "PHB 2024" and saved["spells"].pages == "spell-pages-2024.yaml"
    assert saved["items"].label == "DMG 2024"


def test_save_writes_nothing_if_a_choice_is_invalid(tmp_path):
    path = tmp_path / "campaign.yaml"
    path.write_text(CAMPAIGN, encoding="utf-8")
    with pytest.raises(ValueError, match="unknown book"):
        save_rulebooks(path, {"items": RulebookChoice("XYZ", "1")})
    assert path.read_text(encoding="utf-8") == CAMPAIGN
