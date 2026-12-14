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

The JSON report has: `vault_file`, `site_file`, `is_new_page`, `changed`, `diff`, `images` (each with `action`: `convert` / `unchanged` / `missing`), `orphaned_images`, `warnings`, and `linked_pages`. If the command fails, report the error and stop.

`linked_pages` has one entry per `[[wikilink]]` in the chapter's public text, in order of first appearance. Each entry has a `status`:

| Status | Meaning | On the site |
| --- | --- | --- |
| `publish` | A wiki note that passed its checks. Written with the chapter, at `/wiki/<name>/`. | Link |
| `chapter` / `party` | A page the site has its own way of publishing. | Link if `url` is set (it's on the site), else plain text |
| `blocked` | Failed a check: see `problems` (no Vault-only line, still `#placeholder`, nothing public). | Plain text |
| `wip` | The note is tagged `#wip`: the DM isn't ready to show it. Checked first, so it applies to party pages too. | Plain text |
| `excluded` | In a folder never published this way (e.g. regions). | Plain text |
| `missing` | No note by that name. | Plain text |

A `publish` entry also has its own `diff`, `images`, `warnings`, and `held_back`. A linked page publishes everything above its Vault-only line. Links between linked pages work the same way: real links only to pages that are on the site.

If `changed` is false, no image has action `convert`, and no `publish` entry has changes or images to convert, tell the user the local site is already in sync and skip to step 6.

## 2. Review

Read `campaigns/shadow-of-dragons/style-guide.md` first, starting with the editor-not-writer notice at the top: every content change is a suggestion for the user, never something you apply. Automated rules are already applied; you check the **Review** rules. Then read the vault note (`vault_file`) and the diff, and look for:

- **Style guide Review rules**, e.g. V-001: narration in second person, naming player characters where relevant. Quote any passages that slip into third person ("the heroes…").
- **Proofreading:** typos, missing or doubled words, wrong homophones (e.g. "guild" for "guilt"). Quote each with a suggested fix.
- **Spoiler risk:** anything that reads like DM-only material (plans the players haven't discovered, stat blocks, notes to self). The site is public.
- **Images:** missing images, `orphaned_images` (files in the chapter's image folder that nothing references any more), and captions that aren't citations (I-001). For alt text that's missing or doesn't match its picture, open the image, draft a description, and offer it for the vault embed, `![[file.png|description|400]]` (I-002).
- **Warnings** from the report, e.g. `in-progress` notes, title/file name mismatches, inline tags.
- **Linked pages.** Is everything the chapter references up to date? For each `publish` page, read its rendered text (`new_text` isn't in the JSON; plan it in Python, or read the vault note above its Vault-only line) and check:
  - spoilers (the site is public);
  - the warnings, especially Campaign Notes with no bullet for this chapter, placeholder alt text, and unbalanced `*` in the infobox;
  - an infobox, intro, or summary the chapter has made stale (e.g. a "Last seen" line). Quote the stale text and the chapter text, as the `post-session` skill does.

  Also list each `blocked` page with its problem, so the DM sees what readers will get as plain text. **Don't review `wip` pages:** the DM has said they aren't ready. Just name them in one line so they aren't forgotten.
- **Image rights.** A portrait caption that credits a publisher (e.g. "Copyright Wizards of the Coast") is fine in the vault but worth a question before it goes on the public site.

**Never edit the vault to fix these.** The vault is the user's writing space: list suggested fixes and let the user make them (or explicitly ask you to).

## 3. Report and ask to sync

Give the user a short summary:

- What changes on the page: title, summary, sections added, removed, or renamed, and how much text changed. Don't paste the whole diff unless asked.
- Images to convert (source → output).
- Linked pages: a table (name, status, new or changed, findings). Pages to be published come first, then blocked, then the rest. Put `wip` pages in a single line under the table, not in it.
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

If the local preview server is running (`http://localhost:4000/shadow-of-dragons/`), open the chapter page and check that every section renders, images load on alternating sides with their captions, and there's no stray Obsidian markup (`[[`, `![[`, `#tags`, `%%`). Follow each link to a linked page and check it renders: portrait, taglines, intro, the AI callout on Campaign Notes. If it isn't running, offer to start it (see the site repo's `docker-compose.yml`).

## 6. Commit (ask first)

The site repo is public. Show `git status` and the current branch for the site repo, and ask before committing. Commit only the chapter page, its images, and the linked pages and portraits it wrote (`docs/_wiki/`, `docs/assets/images/wiki/`), with a message like `Sync chapter 5: The Blood Crusade`.

## 7. Publish (only on explicit request)

Never push as part of the default flow. Offer to publish only after a commit, and push only on a clear yes to publishing specifically. Before pushing, check the branch: GitHub Pages builds from `main`, so pushing any other branch does **not** make the chapter live. Say so, and ask how the user wants to proceed (e.g. merge first) rather than guessing.

## Extending

- New automated style rule: add a function to `matreus/style.py` with `@rule("S-00N")`, document it in the style guide, add a test in `tests/test_style.py`.
- New review-only rule: add it to the style guide table as **Review**; this skill picks it up in step 2.
