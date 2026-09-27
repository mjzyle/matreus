# Matreus

A Dungeons & Dragons companion toolkit: tools and agent-driven applications that help plan, run, and publish tabletop campaigns. It is a personal project built for real use at the table, and also a public portfolio piece.

## What this repo is (and isn't)

- **Is:** the toolkit. Code, configuration, and the engineering history of how it was built.
- **Isn't:** the campaign itself. Lore, session notes, and the published campaign site live in other locations. This repo holds *pointers* to them (see `campaigns/`), not copies.

## Layout

| Path | Purpose |
| --- | --- |
| `CLAUDE.md` | Context for Claude: project purpose, working agreements, tone. |
| `docs/engineering-log.md` | Dated log of engineering, design, and development decisions. |
| `campaigns/<campaign>/campaign.yaml` | Per-campaign config (committed). Names the env vars that hold local and account-specific values. |
| `.env.example` | Committed template listing every env var the toolkit expects. |
| `.env` | Git-ignored. Machine- and account-specific values (local paths, git remotes, future secrets). |
| `matreus/` | Python package: the toolkit's code. Each tool is a plain function plus a thin CLI. |
| `tests/` | pytest suite. |

## Development

- Python 3.10+, in a project-local virtual environment at `.venv` (git-ignored).
  - Setup: `py -3.10 -m venv .venv` then `.venv\Scripts\python -m pip install -e ".[dev]"`
  - Tests: `.venv\Scripts\python -m pytest --doctest-modules matreus tests`
- **Design tools to be agent-friendly:** a typed library function that returns plain data, a CLI wrapper with a `--json` flag, non-zero exit codes on failure, and never destructive by default (no overwriting or deleting sources unless explicitly asked).

## Tools

- **`matreus-image`** (`matreus/images.py`): resize images to a max width (default 1600px), convert to JPEG (quality 85), rename to a lowercase URL-safe name, strip metadata (incl. GPS). Use it before adding any image to the site, e.g. `.venv\Scripts\matreus-image "Some Art.PNG" -o <site>\docs\assets\images\ch5`.
- **`matreus-sync-chapter`** (`matreus/chapters.py`): vault chapter → site chapter page, with images and automated style rules (`matreus/style.py`). Dry run by default; `--write` to apply, `--json` for agents.

## Campaigns

- **Shadow of Dragons** — config at `campaigns/shadow-of-dragons/campaign.yaml`.
  - *Obsidian vault* (source of truth for notes and lore): `SHADOW_OF_DRAGONS_VAULT_PATH`
  - *Publishing site* (Jekyll on GitHub Pages): `SHADOW_OF_DRAGONS_SITE_REPO_PATH`, remote in `SHADOW_OF_DRAGONS_SITE_REPO_REMOTE`

## Configuration and local paths

- Resolve locations from the campaign config's `*_env` keys plus `.env`; never hardcode them in code.
- **Never commit absolute paths, usernames, account handles, or other machine- or account-specific details.** They belong in `.env` only. That includes this file, docs, and commit messages.
- When adding a new env var, add it to both `.env` and `.env.example` (with a placeholder value).

## Working agreements

- **Treat external locations with care.** The Obsidian vault is the user's primary notes store. Read from it freely; do not modify, move, or delete anything in it without asking first. The publishing repo is public: confirm before committing or pushing there.
- **Keep spoilers out of public output.** Unpublished lore, DM-only notes, and future plot points must not leak into the public site, this repo's README, commit messages, or anything else a player could read.
- **Log engineering decisions.** When we make a notable technical choice (architecture, tooling, data format, a tradeoff we weighed, a problem we solved), add a dated entry to `docs/engineering-log.md`. Campaign content decisions don't go there.
- **Prefer simple, readable solutions.** This is a portfolio project: code should be easy for a stranger to follow. Avoid clever tricks and premature abstraction.
- **Platform:** Windows 11. Paths in config use Windows form; tools should handle spaces and `&` in paths (the vault path has both).

## Campaign content conventions

- **Sync direction is vault → site.** The Obsidian vault is the source of truth for story content; the site repo receives edited copies. (A one-time site → vault true-up was done in Sept 2026.)
- **Publishing style lives in `campaigns/shadow-of-dragons/style-guide.md`**: a running list of rules (e.g. second-person voice, `--` → em dash). When the user makes a new style decision, add it there.
- **To update a chapter on the site, use the `sync-chapter` skill** (`.claude/skills/sync-chapter/`). It plans, reviews, and asks before each step.
- **Terms:** *sync* = write into the local site repo; *commit* = local git commit; *publish* = push to GitHub (the only step that goes live, and only from `master`). Each needs its own approval.
- Preserve Obsidian-only structure when editing vault pages: frontmatter, numbered section headings, `#canon` / `#session-N` tags, and `[[wikilinks]]`.

## Tone and style for public-facing content

Applies to the README, engineering log, commit messages, PR descriptions, and anything that may be shared on LinkedIn or similar.

- **Professional but personable.** Write like an engineer explaining a side project to a colleague: clear, specific, and a little enthusiastic, never salesy.
- **Lead with the problem and the decision**, then the reasoning. Concrete details (what, why, what it cost) beat adjectives.
- **Honest about tradeoffs and dead ends.** What didn't work is often the most interesting part.
- **Light D&D flavor is welcome**, used sparingly. The audience includes people who have never played.
- **Plain language.** Short sentences, no buzzword stacking, no hype.
