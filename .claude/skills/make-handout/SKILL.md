---
name: make-handout
description: Create or update a player handout for Shadow of Dragons, such as a poem, prophecy, letter, or inscription on aged, torn parchment, with hand-drawn glyphs in the margins that hint at the story. Writes the handout note in the vault's handouts folder (Prep/ for now), renders a US Letter portrait PDF for printing and a PNG for Discord, reviews it with the user, and saves next to the note only on approval. Use when the user asks for a handout, printout, prop document, or in-world text to give the players.
argument-hint: <handout name>
---

# Make a player handout

Handouts are rendered by `matreus-handout` (`matreus/handouts.py`) from one note per handout in the vault's handouts folder: `handouts: dir:` in `campaigns/shadow-of-dragons/campaign.yaml`, currently `Prep/`. The DM is still deciding where handouts should live, so read the folder from the config, never hardcode it.

The vault is the user's primary notes store. **Ask before every write to it**: the handout note, and saving the rendered files, each need their own yes.

Run commands from the Matreus repo root: `PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-handout`. `--list` shows existing handouts; `--glyphs` lists the margin drawings and pigments.

## 1. The text, and the clues

- **The text is the user's.** Lay it out exactly as written: keep every line break, and use blank lines between stanzas. Don't edit their wording. Suggest changes if asked, and quote them.
- **Ask what the drawings should hint at:** which story threads, which images, and what must stay subtle until a reveal. Handouts go to players, so nothing in the margins may give away more than the user intends. Check the vault for related notes (gods, places, artifacts) with the **Grep tool**, not `grep` in Bash.

## 2. The note

Draft `<handouts dir>/<Handout Name>.md`:

```markdown
---
title:                     # optional heading above the text
margins:                   # drawings beside each stanza; stanzas count from 1
  - stanza: 1
    left: dragon
    right: wizard
  - stanza: 2
    left: gem red          # a drawing, plus a pigment for its colored parts
  - stanza: 6
    left: [gem black, gem red, gem white, gem green]   # several drawings, grouped
---
## Text
(the text, as written)

## DM Notes
(what each drawing hints at; never rendered)
```

- **Drawings** live in `matreus/assets/glyphs/`. They're original line art, drawn for this project like crude petroglyphs. If a clue needs a drawing that doesn't exist, propose adding one: a small SVG, 100×100 viewBox, `stroke="currentColor"`, round caps, about 3px strokes. Colored parts use `fill="var(--pigment, none)"`. Show it on its own for approval before using it.
- **Pigments:** black, red, white, green, blue, gold, purple. A hex color works too, but needs quotes (`"gem #8b2a1f"`), because YAML reads ` #` as a comment.
- Record in **DM Notes** what each drawing means, so the user has the key at the table.

Show the draft and ask before writing it.

## 3. Preview, then save

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-handout "<Handout Name>" --json
```

This renders a preview PNG and PDF into the temp folder. **Look at the PNG** (Read `preview_png`) and check:
- the text is complete, with line breaks as written
- each drawing sits beside the right stanza and reads as what it's meant to be. In particular, make sure nothing could mislead the players: a gem shouldn't look like a leaf.
- `overflow` is false. If `font_px` is well below 26, the text is long; suggest a second handout rather than tiny text.

Show the preview, then ask before saving with `--write`. That puts the PDF and PNG in a folder named after the handout, next to its note. Ask before adding `--force` to replace earlier files.
