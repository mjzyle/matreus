---
name: make-item
description: Create or update a magic-item card for Shadow of Dragons. Drafts the item's note in the vault's Mechanics/Items folder (from the 5.2 SRD, or from DMG text the user pastes), renders a fantasy-styled 1920x1080 card with a placeholder symbol until art is added, reviews it with the user, and saves it into the vault only on approval. Can also record the item in the item ledger. Use when the user asks to make, update, or re-render an item card, or to add a magic item.
argument-hint: <item name> [theme]
---

# Make an item card

Item cards are rendered by `matreus-item-card` (`matreus/items.py`) from one vault note per item. The vault is the user's primary notes store, so **ask before every write to it**: the note, the card, and the ledger row each need their own yes.

Paths come from the `mechanics:` block in `campaigns/shadow-of-dragons/campaign.yaml` plus `.env`. Run commands from the Matreus repo root with `PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-item-card`.

**Copyright:** item text often comes from the DMG, and art from D&D Beyond. Both are fine in the private vault, and neither may go in this repo, its tests, commit messages, or the public site. Never fetch anything from D&D Beyond yourself. The user downloads art by hand.

## 1. Find or draft the note

Run `matreus-item-card --list --json`. If the item already has a note, read it and go to step 3.

Otherwise, draft `Mechanics/Items/<Item Name>.md`:

```markdown
---
name: Wand of Web
type: Wand                        # as in the item's header: Wondrous Item, Armor (Any Medium), Potion, ...
rarity: Uncommon
attunement: by a spellcaster      # or yes, or leave out
weight:                           # optional, e.g. 5 lb.
charges: 7                        # optional; shown as tick-boxes on the card
recharge: 1d6 + 1 at dawn         # optional
source: DMG 2024                  # or SRD 5.2, or Homebrew
page: 260                         # page in the source book; cited on the card
spells: [Scrying]                 # optional; spells in the text are found automatically
creatures: [Berserker]            # optional; "the X stat block" in the text is found automatically
value: 500 gp                     # default price, for shops later
art:                              # file name in Mechanics/Items/art/, once the user adds it
placeholder:                      # optional override of the placeholder symbol
---
## Description
Full rules text, in full sentences, with *spell names* and *item names* in italics.

## DM Notes
Anything private. Never rendered.
```

- **Where the text comes from:** if the item is in the 5.2 SRD (CC-BY 4.0), use the SRD text and set `source: SRD 5.2`. If it's DMG-only, **ask the user to paste the DMG text**. Don't reproduce the book from memory. Homebrew: help the user write it, in their words.
- **Rulebook editions are mixed:** the campaign uses the **2024 DMG** but the **2014 PHB**. Cite the item's DMG 2024 page in `page:`; ask the user for it rather than guessing. Spells named in the text in Title Case italics (*Scrying*) are cited on the card with their PHB 2014 page from `campaigns/shadow-of-dragons/spell-pages.yaml`. If the tool warns that a spell has no page, ask the user for the PHB 2014 page, then add it to that file (it's in this repo, and page numbers aren't copyrighted text). Creatures named as "the Berserker stat block" are cited the same way, with MM 2014 pages from `creature-pages.yaml`.
- Keep the text as written. Don't summarize it into bullets; the cards use full sentences.
- Show the draft and ask before writing it to the vault. Never edit other vault notes.

## 2. Pick a theme

Themes set the accent color and frame motif: `default` (classic red), `arcane-emporium`, `alchemist`, `smithy`, `black-market`, `temple` (holy shop, gold). Use the shop's theme if the item is being offered at one. Otherwise use `default`.

## 3. Render a preview (dry run)

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-item-card "<Item Name>" --theme <theme> --json
```

This renders a PNG into the temp folder and never touches the vault. The report has `header`, `text_section`, `references`, `art`, `placeholder`, `preview`, `output`, `output_exists`, `body_font_px`, `overflow`, and `warnings`. If the command fails, report the error and stop.

**Look at the preview image** (Read the `preview` path) before reporting, and check:
- the header line reads like the book's (type, rarity, attunement)
- the footer cites the DMG page, each spell's PHB page, and each creature's MM page, and there are no "No ... page" warnings left
- italics are on spell and item names
- `overflow` is false. If it's true, or `body_font_px` is below 30, propose a shorter `## Card Text` section for the user to approve. The card uses that instead of `## Description`.
- the placeholder symbol fits the item. If not, suggest a `placeholder:` value (the list is in `matreus/assets/placeholders/`).

## 4. Save the card

Show the preview and ask: "Save this card to the vault?" On a yes, run the same command with `--write`. If `output_exists` is true, say so and only add `--force` if the user agrees to replace the old card.

Remind the user: to swap the placeholder for real art, drop the image into `Mechanics/Items/art/`, set `art:` in the note, and ask to re-render.

## 5. Ledger (optional)

Offer to add or update the item's row in `Mechanics/Item Ledger.md`. It's a Markdown table with Item (`[[wikilink]]`) | Status (offered / claimed / attuned) | Holder | Where & when | Notes. Ask before writing, and show the row you'll add.
