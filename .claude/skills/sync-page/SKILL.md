---
name: sync-page
description: Sync a Shadow of Dragons wiki page (e.g. a party member from the vault's Party folder) into the local GitHub Pages site repo. Publishes only the approved parts of the note (portrait, approved infobox details, intro, approved sections), applies the publishing style guide, and reviews the result with the user before writing. Can then commit, and publish (push) only on explicit request. Use when the user asks to sync, add, update, or publish a character or other wiki page on the site.
argument-hint: <category> <note name>, e.g. party Celeana
---

# Sync a wiki page to the campaign site

This works like the `sync-chapter` skill (`.claude/skills/sync-chapter/SKILL.md`). Read that skill's **Terms** table and follow the same rules: *sync*, *commit*, and *publish* each need their own approval, and the vault is never edited to fix problems.

The mechanical work is done by `matreus-sync-page` (`matreus/pages.py`), which is a dry run unless given `--write`. Wiki categories, and which parts of a note may be published, are configured under `wiki:` in `campaigns/shadow-of-dragons/campaign.yaml`. Each category is also a Jekyll collection on the site, with a dropdown menu from `docs/_data/navigation.yml`.

## What gets published

Vault notes in these folders mix player-facing and DM-only material, so the tool only publishes what's approved:

- **Portrait:** the first image embed before any `## ` heading.
- **Details:** infobox lines like `>Race: *Wood Elf*`, only for fields in `publish_details`.
- **Intro:** any other text before the first `## ` heading. This is published, so check it.
- **Sections:** `## ` sections listed in `publish_sections`. `### ` subheadings stay inside their section. A section with no text yet (only `%%` comments) is held back as `(empty)`.
- **AI-drafted sections:** those in `ai_sections` (Campaign Notes, written by the `post-session` skill) get the `ai_note` callout above their text. Only sync one the user has approved.

A category's **landing note** (`landing_note` in `campaign.yaml`, e.g. `Five Iron Legends` for the party) follows the same rules but is written to `landing_file` and served at `/<category>/`. The report shows `is_landing: true`. Sync it like any other note.

Draft text waiting for the user's rewrite is tagged `#placeholder`. A summary, intro, section, or details value that still contains the tag is held back automatically, so a page can publish its finished parts early. A `%% PLACEHOLDER … %%` comment (used where a tag can't go, like a portrait's alt text) only produces a warning: don't sync a page with that warning until the user has rewritten the text, or says to go ahead.

Everything else is listed in the report's `held_back` field. To publish more, the user adds the field or section to `campaign.yaml`. Never do that without asking.

## 1. Plan (dry run)

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-sync-page <category> <name> --json
```

The JSON report has: `vault_file`, `site_file`, `is_new_page`, `changed`, `diff`, `images` (the portrait, with `action`: `convert` / `unchanged` / `missing`), `held_back`, and `warnings`. If the command fails, report the error and stop.

## 2. Review

Read `campaigns/shadow-of-dragons/style-guide.md` (starting with the editor-not-writer notice) and the vault note, then check the **published** parts only:

- **Spoiler and privacy risk, first:** DM-only facts, real player names, or notes to self in the intro or an approved section. The site is public.
- **Style guide Review rules** and **proofreading**, quoted with suggested fixes.
- **Portrait:** missing, or alt text that doesn't describe the picture. Open the image, draft a description, and offer it for the vault embed, `![[file.png|description|450]]` (I-002).
- **Held back:** list it briefly so the user knows what was left out, and whether anything looks like it was meant to be published.

## 3. Report, sync, verify, commit, publish

Follow steps 3–7 of `sync-chapter`, with these differences:

- Sync command: `PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-sync-page <category> <name> --write`
- Verify the page at `http://localhost:4000/shadow-of-dragons/<category>/<slug>/` (a landing page is at `/<category>/`). Check that it appears in its header dropdown menu and as a card on the landing page.
- Commit only the page and its portrait (in `docs/assets/images/<category>/`), with a message like `Sync party page: Celeana`.
