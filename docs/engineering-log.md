# Engineering Log

A running record of engineering, design, and development decisions for Matreus. This log covers the toolkit, not the campaigns it supports.

Newest entries at the top. Each entry notes the context, the decision, and the reasoning or tradeoffs behind it.

---

## 2026-09-26 — Separate committed config from local environment

**Context.** The first campaign config stored absolute paths from a personal machine. With the repo meant to be public, those paths would leak local details and wouldn't work on any other machine.

**Decision.** Split configuration into two layers:

- `campaigns/<slug>/campaign.yaml` (committed) describes the campaign's structure: what sources and publishing targets exist and how they behave. Instead of paths or account-specific values like the git remote, entries use `*_env` keys (`path_env`, `remote_env`) naming environment variables.
- `.env` (git-ignored) holds the machine-specific values. `.env.example` is committed as a template, so a fresh clone shows exactly which variables to set.

**Why this shape.** It's the familiar twelve-factor pattern, so anyone reading the repo will recognize it. The campaign config stays readable and portable, and the same `.env` will be the natural home for API keys once agent features arrive. Values are single-quoted in `.env` because the vault path contains spaces, backslashes, and an `&`, all of which some dotenv parsers treat specially.

**Resolves** the open question from the bootstrap entry below.

---

## 2026-09-26 — Project bootstrap

**Context.** Starting a D&D companion toolkit that will grow into a set of tools and agent-driven applications for campaign planning and play. Campaign material already lives in two places: an Obsidian vault (notes and lore, synced through iCloud) and a separate Jekyll repo that publishes player-facing notes to GitHub Pages.

**Decisions.**

- **Reference external data, don't copy it.** The toolkit points to the vault and the site repo through a per-campaign config file instead of pulling their contents in. Each location stays the single source of truth for its data, and this repo stays focused on code.
- **One config file per campaign** at `campaigns/<slug>/campaign.yaml`. This leaves room for more campaigns later without restructuring. YAML was chosen because it's easy to read and edit by hand and supports comments.
- **A `CLAUDE.md` context file** records the project's purpose, working agreements (e.g. the vault is read-only unless asked, no spoilers in public output), and the tone for public writing. This keeps AI-assisted sessions consistent from one to the next.
- **This log** tracks technical decisions separately from campaign content, so the project's engineering story can be shared on its own.

**Open questions.**

- The campaign config contains absolute paths to a personal machine. That's fine for now, but before the repo goes public it may be better to commit a template and keep machine-specific paths in a git-ignored local file.
