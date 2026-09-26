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

## Tone and style for public-facing content

Applies to the README, engineering log, commit messages, PR descriptions, and anything that may be shared on LinkedIn or similar.

- **Professional but personable.** Write like an engineer explaining a side project to a colleague: clear, specific, and a little enthusiastic, never salesy.
- **Lead with the problem and the decision**, then the reasoning. Concrete details (what, why, what it cost) beat adjectives.
- **Honest about tradeoffs and dead ends.** What didn't work is often the most interesting part.
- **Light D&D flavor is welcome**, used sparingly. The audience includes people who have never played.
- **Plain language.** Short sentences, no buzzword stacking, no hype.
