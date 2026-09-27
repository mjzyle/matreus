import pytest

from matreus.style import RULES, apply_style, em_dashes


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


def test_rules_are_registered_with_style_guide_ids():
    assert "S-001" in RULES
    assert apply_style("x--y") == "x—y"
