---
name: sync-chapter
description: Sync a Shadow of Dragons story chapter from the Obsidian vault into the local GitHub Pages site repo. Brings over title, summary, sections, text, and section images (converted to web JPEGs), applies the publishing style guide, and reviews the result with the user before writing. Can then commit, and publish (push) only on explicit request. Use when the user asks to sync, update, or publish a chapter on the site.
argument-hint: <chapter number>
---

# Sync a chapter to the campaign site

The vault is the source of truth; the site receives a transformed copy. The mechanical work is done by `matreus-sync-chapter` (`matreus/chapters.py`), which is a dry run unless given `--write`. Your job is to run it, review what it would do, get the user's approval, and verify the result.

## Terms: use these exactly

| Term | Means | Reaches the live site? |
| --- | --- | --- |
| **Sync** | Write the chapter page and images into the **local** site repo (`--write`). | No |
| **Commit** | A local git commit in the site repo. | No |
| **Publish** | `git push` to GitHub, from the branch GitHub Pages builds (`main`). | **Yes** |

Say "sync" when asking to write, "commit" when asking to commit, and "publish" only for pushing. Each step needs its own approval; approval for one never implies the next.

Paths come from `campaigns/shadow-of-dragons/campaign.yaml` + `.env`; never hardcode them. Run commands from the Matreus repo root with the project venv: `.venv/Scripts/matreus-sync-chapter` (set `PYTHONIOENCODING=utf-8` so em dashes print correctly on Windows).

## 1. Plan (dry run)

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-sync-chapter <N> --json
```

The JSON report has: `vault_file`, `site_file`, `is_new_page`, `changed`, `diff`, `images` (each with `action`: `convert` / `unchanged` / `missing`), `orphaned_images`, and `warnings`. If the command fails, report the error and stop.

If `changed` is false and no image has action `convert`, tell the user the local site is already in sync and skip to step 6.

## 2. Review

Read `campaigns/shadow-of-dragons/style-guide.md` first, starting with the editor-not-writer notice at the top: every content change is a suggestion for the user, never something you apply. Automated rules are already applied; you check the **Review** rules. Then read the vault note (`vault_file`) and the diff, and look for:

- **Style guide Review rules**, e.g. V-001: narration in second person, naming player characters where relevant. Quote any passages that slip into third person ("the heroes…").
- **Proofreading:** typos, missing or doubled words, wrong homophones (e.g. "guild" for "guilt"). Quote each with a suggested fix.
- **Spoiler risk:** anything that reads like DM-only material (plans the players haven't discovered, stat blocks, notes to self). The site is public.
- **Images:** missing images, `orphaned_images` (files in the chapter's image folder that nothing references any more), and captions that aren't citations (I-001). For alt text that's missing or doesn't match its picture, open the image, draft a description, and offer it for the vault embed, `![[file.png|description|400]]` (I-002).
- **Warnings** from the report, e.g. `in-progress` notes, title/file name mismatches, inline tags.

**Never edit the vault to fix these.** The vault is the user's writing space: list suggested fixes and let the user make them (or explicitly ask you to).

## 3. Report and ask to sync

Give the user a short summary:

- What changes on the page: title, summary, sections added, removed, or renamed, and how much text changed. Don't paste the whole diff unless asked.
- Images to convert (source → output).
- Review findings from step 2, most important first. If earlier suggestions still aren't fixed in the vault, say so.
- Orphaned images, with a question about whether to delete them.

Then ask whether to **sync** as-is, or wait while they fix things in the vault. If they fix the vault, go back to step 1.

## 4. Sync

Only after the user approves the sync:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-sync-chapter <N> --write
```

Delete orphaned images only if the user said yes to that specifically.

## 5. Verify

If the local preview server is running (`http://localhost:4000/shadow-of-dragons/`), open the chapter page and check that every section renders, images load on alternating sides with their captions, and there's no stray Obsidian markup (`[[`, `![[`, `#tags`, `%%`). If it isn't running, offer to start it (see the site repo's `docker-compose.yml`).

## 6. Commit (ask first)

The site repo is public. Show `git status` and the current branch for the site repo, and ask before committing. Commit only the chapter page and its images, with a message like `Sync chapter 5: The Blood Crusade`.

## 7. Publish (only on explicit request)

Never push as part of the default flow. Offer to publish only after a commit, and push only on a clear yes to publishing specifically. Before pushing, check the branch: GitHub Pages builds from `main`, so pushing any other branch does **not** make the chapter live. Say so, and ask how the user wants to proceed (e.g. merge first) rather than guessing.

## Extending

- New automated style rule: add a function to `matreus/style.py` with `@rule("S-00N")`, document it in the style guide, add a test in `tests/test_style.py`.
- New review-only rule: add it to the style guide table as **Review**; this skill picks it up in step 2.
