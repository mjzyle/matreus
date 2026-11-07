# Shadow of Dragons: Publishing Style Guide

> [!IMPORTANT]
> **Agents: you are an editor, not a writer.**
> Any content change must be brought to the user for review. Never make one yourself. This covers typo fixes, rewording, added or removed sentences, voice or tense corrections, and anything else that changes what the story says.
> - Report each suggested change with the original passage quoted, the suggested fix, and the section it appears in.
> - Don't edit the vault, and don't adjust published text to work around a problem. The fix belongs in the vault, made by the user or at their explicit request.
> - The only changes applied without asking are the **Automated** rules below. They are mechanical formatting, like turning `--` into an em dash, and never change wording.

A running reference for how vault notes become published chapter pages. Add new decisions here as they come up.

Each rule has an ID and says how it's applied:

- **Automated:** `matreus-sync-chapter` applies it on every sync. The code lives in `matreus/style.py` under the same ID.
- **Review:** the `sync-chapter` skill checks for it and reports problems. It never rewrites your prose; fixes are made in the vault.

Text written by players (e.g. a party member's Backstory) gets the same treatment as the DM's own writing: automated rules apply, and Review rules are reported as suggestions.

| ID | Rule | Applied |
| --- | --- | --- |
| S-001 | Double hyphens become an em dash with no surrounding spaces: `war--and` → `war—and`. | Automated |
| V-001 | Chapters are written in second person ("you"), naming specific player characters where relevant ("Sherokk took the first watch"). | Review |
| S-002 | Fantasy races are lowercase, as in the D&D books, including plurals, adjectives, and hyphenated forms: elf, elves, elven, wood elf, half-elf, dwarf, dwarves, dwarven, orc, orcish, half-orc, halfling, gnome, human, dragonborn, tiefling, lizardfolk, fairy. Capitalize only where any word would be: the start of a sentence, a heading, or an infobox value (`>Race: *Half-orc*`). Languages keep their capitals (Elvish, Dwarvish, Orc). A half-race takes the base race name; note a subrace as heritage, e.g. *Half-elf (wood elf heritage)*. Applies to image alt text too. *(Changed October 2026: this rule used to capitalize races.)* | Review |
| V-002 | A character's **Skills** section tells their abilities and level-up choices as part of the story: what the ability looks like in the world, not rules text. No dice, DCs, or uses-per-rest; those belong in the vault-only Rules Reference. Each entry has an italic source line (*Druid, level 2*). | Review |
| S-003 | Names with special characters can be typed in plain letters in the vault; the site gets the proper spelling. Whole words, exact capitalization. See [Special spellings](#special-spellings). | Automated |
| I-001 | Images have no caption unless one is needed for a citation, such as an artist credit or copyright line. | Review |
| I-002 | Claude drafts all image alt text by looking at the image itself, and the user approves it before it goes in the vault. Describe only what's visible, and don't name anything the page hasn't revealed yet. | Review |

## Special spellings

Used by S-003. To add one, ask Claude to add it here and to `SPECIAL_SPELLINGS` in `matreus/style.py`.

| Typed in the vault | Published as |
| --- | --- |
| Selune | Selûne |

## Vault conventions the sync understands

These aren't style rules, but they describe how to write a vault chapter so it publishes correctly.

- **Chapter file:** `Campaign Story/<Roman numeral>. <Title>.md`, e.g. `V. The Blood Crusade.md`. The numeral sets the chapter number; the rest is the page title.
- **Summary:** the first line of the note, in italics.
- **Sections:** `## ` headings. A leading number (`## 2. Helmmar`) is dropped on the site.
- **Section image:** an embed as the first line of a section, followed by an italic caption line only when a citation needs one (I-001):
  ```markdown
  ![[underdark.WEBP|Alt text describing the picture|center|400]]
  *Art by Titus Lunter (Copyright Wizards of the Coast)*
  ```
  Size and alignment options (`400`, `center`) are ignored; the site alternates images left and right. Any other option is used as the image's alt text (a description for screen readers). Without one, the caption is used.
- **Unwritten sections:** a section containing only `...` publishes as *Coming soon...*.
- **DM-only material in a chapter:** put `%% Do not sync anything below this line %%` above it, and keep it at the end of the note. Nothing after the marker is published. A `## DM Notes` section above the marker triggers a warning.
- **Session date tags:** a tag line like `#2026-11-02` under a section heading marks when it was written or revised (used by the `post-session` skill). Tag lines are never published.
- **Wiki pages** (e.g. `Party/Celeana.md`, synced with `matreus-sync-page`): an image embed before the first heading becomes the portrait; infobox lines like `>Race: *Wood Elf*` become the details table; other text before the first heading is the intro. Only the infobox fields and `## ` sections listed under `wiki:` in `campaign.yaml` are published. Everything else stays in the vault.
- **Character notes** start from the vault template `zz_Templates/Character.md` (party members and NPCs). Order: an italic one- or two-sentence summary (shown under the name on the site), portrait, infobox, `## Backstory`, `## Skills` (one `###` entry per ability, oldest first), then a "Vault only" marker followed by `## Player Notes`, `## Rules Reference`, and `## Story Notes`, none of which are published.
- **Player-written sections** (`player_sections` in `campaign.yaml`; for the party, Backstory) are shown on a parchment card labelled *From the Player's Quill*. Nothing is needed in the note itself.
- **Landing notes:** a category's `landing_note` (for the party, `Party/Five Iron Legends.md`) follows the same rules but becomes the menu's landing page (`/party/`). Write it about the group as a whole. The site adds a card for each member below it.
- **Vault-only markup is removed:** tag lines (`#canon`, `#session-29`), Obsidian comments (`%% ... %%`), and link brackets (`[[Phandalin]]` → Phandalin, `[[People/Matreus|the wizard]]` → the wizard).
