import pytest

from matreus.style import RULES, apply_style, em_dashes, special_spellings


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("war--and peace", "war—and peace"),
        ("war -- and peace", "war—and peace"),
        ("a--b--c", "a—b—c"),
        ("---", "---"),                      # horizontal rule / front matter fence
        ("a---b", "a---b"),
        ("already—fine", "already—fine"),
        ("line one--\nline two", "line one—\nline two"),  # never joins lines
    ],
)
def test_em_dashes(text, expected):
    assert em_dashes(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("the goddess Selune", "the goddess Selûne"),
        ("Selune's temple", "Selûne's temple"),
        ("Selûne already", "Selûne already"),
        ("Selunes", "Selunes"),                # whole words only
        ("selune_shrine.PNG", "selune_shrine.PNG"),
    ],
)
def test_special_spellings(text, expected):
    assert special_spellings(text) == expected


def test_rules_are_registered_with_style_guide_ids():
    assert {"S-001", "S-003"} <= RULES.keys()
    assert apply_style("Selune--goddess") == "Selûne—goddess"
