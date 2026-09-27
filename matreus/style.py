"""Automated publishing style rules.

Each rule is a small text -> text function registered under the ID it has in
the campaign style guide (campaigns/<slug>/style-guide.md). To add a rule:
write the function, decorate it with @rule("S-00N"), document it in the style
guide, and add a test.
"""

from __future__ import annotations

import re
from typing import Callable

RULES: dict[str, Callable[[str], str]] = {}


def rule(rule_id: str):
    def register(fn: Callable[[str], str]) -> Callable[[str], str]:
        RULES[rule_id] = fn
        return fn
    return register


@rule("S-001")
def em_dashes(text: str) -> str:
    """Double hyphens become a closed-up em dash: "war--and" and "war -- and" -> "war—and".

    Three or more hyphens (horizontal rules, front matter fences) are left alone.
    """
    return re.sub(r"[ \t]*(?<!-)--(?!-)[ \t]*", "—", text)


def apply_style(text: str) -> str:
    """Run every automated rule, in ID order."""
    for rule_id in sorted(RULES):
        text = RULES[rule_id](text)
    return text
