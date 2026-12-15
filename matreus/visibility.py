"""What in a vault note may reach players, in one place.

Every publishing tool and (from phase 1) every agent goes through this module,
so a new tool can't quietly skip a rule. The markers the DM writes in Obsidian:

- ``%% ... %%`` comments are never published.
- ``%% Do not sync anything below this line %%`` cuts a chapter: the rest is DM-only.
- ``%% Vault only ... %%`` splits a wiki note: above is public, below is private.
  A linked page without this line is never published.
- ``#wip`` on a note means it isn't ready for players. Links to it stay plain text.
- ``#placeholder`` holds back the line, section, or detail it's in.
- Whole folders (``exclude_dirs`` in campaign.yaml, e.g. Mechanics and Prep) never publish.
- Wiki categories publish only the details and sections listed in campaign.yaml.

The last line of defense is :func:`check_for_leaks`. It looks for text that
appears only in the private parts of the source notes, and it fails closed: if
it can't run, the result says so and counts as a failure.

    >>> split_vault_only("Public intro.\\n%% Vault only: nothing below. %%\\nThe sage is a dragon.")
    ('Public intro.\\n', '%% Vault only: nothing below. %%\\nThe sage is a dragon.')
    >>> is_wip("#wip\\nNot ready yet.")
    True
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# --- Markers ---------------------------------------------------------------

COMMENT = re.compile(r"%%.*?%%", re.DOTALL)
# `%% Do not sync anything below this line %%`: everything from the marker on is DM-only.
DO_NOT_SYNC = re.compile(r"%%\s*do not sync\b.*", re.IGNORECASE | re.DOTALL)
# `%% --- Vault only: nothing below this line is published. --- %%` in wiki notes and templates.
VAULT_ONLY = re.compile(r"%%[\s-]*Vault only\b.*", re.IGNORECASE | re.DOTALL)
# A line holding only tags (`#canon #session-3`), which is vault structure, not text.
TAG_LINE = re.compile(r"^\s*#[^\s#][^\s]*(\s+#[^\s#][^\s]*)*\s*$")
INLINE_TAG = re.compile(r"(?<![\w&/#])#[A-Za-z][\w/-]*")
# Draft text waiting for a rewrite is tagged #placeholder in the vault.
PLACEHOLDER = re.compile(r"(?<![\w&/#])#placeholder\b")
# The DM tags a note #wip when it's linked from the story but not ready for players.
WIP_TAG = re.compile(r"(?<![\w&/#])#wip\b", re.IGNORECASE)
SECTION_HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
HEADING_NUMBER = re.compile(r"^\d+\.\s+")


# --- Rules -----------------------------------------------------------------

def strip_comments(text: str) -> str:
    """Remove every ``%% ... %%`` comment."""
    return COMMENT.sub("", text)


def cut_chapter(body: str) -> str:
    """A chapter's public text: cut at the Do-not-sync marker, then drop comments.

    The cut comes first because the marker is a comment itself.
    """
    return strip_comments(DO_NOT_SYNC.sub("", body))


def split_vault_only(body: str) -> tuple[str, str] | None:
    """(public, private) split at the Vault-only line, or None if the note has no such line."""
    match = VAULT_ONLY.search(body)
    if match is None:
        return None
    return body[:match.start()], body[match.start():]


FRONT_MATTER_TAGS = re.compile(r"\A\ufeff?---\r?\n(.*?)\r?\n---", re.DOTALL)
TAGS_KEY = re.compile(r"^(?:tags|tag)\s*:(.*?)(?=^\S|\Z)", re.MULTILINE | re.DOTALL | re.IGNORECASE)


def is_wip(text: str) -> bool:
    """True if the note is tagged #wip, inline (outside a comment) or in its frontmatter tags.

    The frontmatter is read as plain text, not YAML, so a note whose YAML is
    broken still counts as not ready if it says wip.

    >>> is_wip("---\\ntags:\\n  - npc\\n  - wip\\n---\\nText.")
    True
    """
    if WIP_TAG.search(strip_comments(text)) is not None:
        return True
    front = FRONT_MATTER_TAGS.match(text)
    if front:
        tags = TAGS_KEY.search(front.group(1))
        if tags and re.search(r"(?<![\w-])#?wip(?![\w-])", tags.group(1), re.IGNORECASE):
            return True
    return False


def has_placeholder(text: str) -> bool:
    """True if the text still carries a #placeholder tag outside a comment."""
    return PLACEHOLDER.search(strip_comments(text)) is not None


def is_excluded(relative_path: str, exclude_dirs: list[str]) -> bool:
    """True if a vault-relative path (``Mechanics/Items/Ring.md``) is inside a folder that never publishes."""
    path = relative_path.replace("\\", "/")
    return any(path.startswith(folder.strip("/") + "/") for folder in exclude_dirs)


def private_parts(text: str, allowed_sections: list[str] | None = None) -> list[str]:
    """The pieces of a note that must never reach the site.

    Comments, everything after a Do-not-sync or Vault-only marker, and, for a
    wiki category note (``allowed_sections`` given), every ``## `` section not
    on the allowlist. A #wip note is private as a whole.
    """
    text = text.replace("\r\n", "\n")
    if is_wip(text):
        return [text]
    parts = [match.group(0) for match in COMMENT.finditer(text)]
    for marker in (DO_NOT_SYNC, VAULT_ONLY):
        match = marker.search(text)
        if match:
            parts.append(text[match.start():])
    if allowed_sections is not None:
        allowed = {name.lower() for name in allowed_sections}
        visible = strip_comments(text)
        for heading, body in _sections(visible):
            if heading.lower() not in allowed:
                parts.append(body)
    return parts


def public_text(text: str, allowed_sections: list[str] | None = None) -> str:
    """The parts of a note that :func:`private_parts` doesn't hold back (before the tools' finer rules)."""
    text = text.replace("\r\n", "\n")
    if is_wip(text):
        return ""
    for marker in (DO_NOT_SYNC, VAULT_ONLY):
        match = marker.search(text)
        if match:
            text = text[:match.start()]
    text = strip_comments(text)
    if allowed_sections is None:
        return text
    allowed = {name.lower() for name in allowed_sections}
    first = SECTION_HEADING.search(text)
    kept = [text[:first.start()] if first else text]
    kept += [body for heading, body in _sections(text) if heading.lower() in allowed]
    return "\n".join(kept)


def _sections(text: str) -> list[tuple[str, str]]:
    matches = list(SECTION_HEADING.finditer(text))
    sections = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        heading = HEADING_NUMBER.sub("", match.group(1)).strip()
        sections.append((heading, text[match.end():end]))
    return sections


# --- Leak check ------------------------------------------------------------

# Phrases are compared as runs of this many words. Long enough that common
# phrasing ("in the city of") doesn't trip it, short enough to catch a sentence.
PHRASE_WORDS = 5
WORD = re.compile(r"[a-z0-9']+")
SENTENCE_BREAK = re.compile(r"[.!?;\n]+")


@dataclass
class LeakReport:
    """The result of a leak check. ``passed`` is True only if the check ran and found nothing."""
    ran: bool
    passed: bool
    leaks: list[str] = field(default_factory=list)  # private phrases found in the output
    error: str | None = None                        # why the check couldn't run


@dataclass
class SourceNote:
    """A vault note that fed some output, with the allowlist it was published under (if any)."""
    text: str
    allowed_sections: list[str] | None = None


def check_for_leaks(output: str, sources: list[SourceNote]) -> LeakReport:
    """Look for phrases that appear only in private parts of ``sources`` and also in ``output``.

    A phrase that's in both a private and a public part of the notes (a name,
    say) isn't counted: it's already public. Text shorter than a phrase (a
    one-word detail value) isn't checked here; the allowlist is the guard for
    those.

    Fails closed: any error becomes ``ran=False, passed=False``.

    >>> note = SourceNote("The sage lives in the hills.\\n%% Vault only %%\\nThe sage is secretly an ancient dragon.")
    >>> check_for_leaks("The sage lives in the hills.", [note]).passed
    True
    >>> check_for_leaks("Rumor says the sage is secretly an ancient dragon.", [note]).leaks[0]
    'the sage is secretly an'
    """
    try:
        public_phrases: set[str] = set()
        private_phrases: dict[str, None] = {}   # ordered set
        for source in sources:
            public_phrases.update(_phrases(public_text(source.text, source.allowed_sections)))
            for part in private_parts(source.text, source.allowed_sections):
                for phrase in _phrases(part):
                    private_phrases[phrase] = None
        found = set(_phrases(output))
        leaks = [phrase for phrase in private_phrases if phrase in found and phrase not in public_phrases]
        return LeakReport(ran=True, passed=not leaks, leaks=leaks)
    except Exception as error:  # noqa: BLE001 - any failure must block, never pass
        return LeakReport(ran=False, passed=False, error=f"{type(error).__name__}: {error}")


def _phrases(text: str) -> list[str]:
    """Every run of PHRASE_WORDS words within one sentence or line, lowercased, in order.

    Phrases don't cross sentence ends or line breaks, so two unrelated lines
    that happen to sit next to each other can't form a "private" phrase.
    """
    phrases = []
    for sentence in SENTENCE_BREAK.split(text.lower()):
        words = WORD.findall(sentence)
        phrases += [" ".join(words[i:i + PHRASE_WORDS]) for i in range(len(words) - PHRASE_WORDS + 1)]
    return phrases


class LeakCheckFailed(RuntimeError):
    """Raised by :func:`require_no_leaks` when output can't be shown to be safe."""


def require_no_leaks(output: str, sources: list[SourceNote]) -> LeakReport:
    """Run the leak check and raise unless it ran and passed."""
    report = check_for_leaks(output, sources)
    if not report.ran:
        raise LeakCheckFailed(f"Leak check could not run, so nothing was staged: {report.error}")
    if not report.passed:
        raise LeakCheckFailed("Private text found in the output: " + "; ".join(report.leaks[:5]))
    return report
