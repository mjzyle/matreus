# Matreus

A Dungeons & Dragons companion toolkit: tools and agent-driven applications that help plan, run, and publish tabletop campaigns. It is a personal project built for real use at the table, and also a public portfolio piece.

## What this repo is (and isn't)

- **Is:** the toolkit. Code, configuration, and the engineering history of how it was built.
- **Isn't:** the campaign itself. Lore, session notes, and the published campaign site live in other locations. This repo holds *pointers* to them (see `campaigns/`), not copies.

## Layout

| Path | Purpose |
| --- | --- |
| `CLAUDE.md` | Context for Claude: project purpose, working agreements, tone. |
| `mise.toml` | Python and Node versions for development, installed by mise. Setup in `docs/setup.md`. |
| `docs/setup.md` | Setting up a Windows dev machine: mise, the pinned versions, and how mise's trust works. |
| `docs/engineering-log.md` | Dated log of engineering, design, and development decisions. |
| `docs/design-records/` | One design record per app phase: architecture diagram, components, flows, decisions. See its README for the template. |
| `docs/backlog.md` | Open toolkit work (campaign-content items go in the vault's `Backlog.md`). |
| `campaigns/<campaign>/campaign.yaml` | Per-campaign config (committed). Names the env vars that hold local and account-specific values. |
| `.env.example` | Committed template listing every env var the toolkit expects. |
| `.env` | Git-ignored. Machine- and account-specific values (local paths, git remotes, future credentials). |
| `matreus/` | Python package: the toolkit's code. Each tool is a plain function plus a thin CLI. |
| `matreus/app/` | The desktop app's local server (`server.py`), window (`desktop.py`), and local settings. |
| `ui/` | The desktop app's React + TypeScript UI (Vite). Builds into `matreus/app/static/` (git-ignored). |
| `samples/sample-campaign/` | A made-up campaign (vault and bare site) for tests and demos. Config at `campaigns/sample-campaign/`. |
| `.devcontainer/` | Dev container (Linux, Python, Node, headless Chromium) for development and CI. `check.sh` runs every check. |
| `.github/workflows/ci.yml` | CI on every PR: the dev container, plus a Windows job. |
| `docs/glossary.md` | Terms: *DM-only content* and *spoilers* (story) vs *credentials* (keys, tokens). Don't write a bare "secret". |
| `docs/security.md` | Security reference: what lives where, threat model, controls, and a checklist for every change. |
| `tests/` | pytest suite. |

## Development

- **Python and Node versions come from `mise.toml`**, installed with [mise](https://mise.jdx.dev) (`winget install jdx.mise`, version 2026.6.4 or newer). Full steps in `docs/setup.md`. Use only mise's built-in Python and Node support, no plugins, and keep `mise.toml` to plain versions so it never needs trust. A version change goes in `mise.toml`, CI, and the dev container together (`tests/test_tool_versions.py` checks).
- Python 3.10+, in a project-local virtual environment at `.venv` (git-ignored).
  - Setup: `mise install`, then `python -m venv .venv` and `.venv\Scripts\python -m pip install -e ".[dev]"`
  - Tests: `.venv\Scripts\python -m pytest --doctest-modules matreus tests`
  - UI: `cd ui`, `npm install`, then `npm run build` (into `matreus/app/static/`), `npm test` (Vitest), `npm run typecheck`.
  - Everything at once, in the dev container: `bash .devcontainer/check.sh` (strict: a skipped test fails). UI screenshots go to `test-artifacts/screenshots/`.
  - Desktop app: `.venv\Scripts\matreus-app`. Headless server: `.venv\Scripts\matreus-server --port 8765` (prints the URL and token), then `npm run dev` in `ui/` and open `http://localhost:5173/#token=<token>`.
- **Design tools to be agent-friendly:** a typed library function that returns plain data, a CLI wrapper with a `--json` flag, non-zero exit codes on failure, and never destructive by default (no overwriting or deleting sources unless explicitly asked).

## Desktop app

A Windows desktop app over the same tools: FastAPI server on 127.0.0.1 (`matreus/app/server.py`), React UI (`ui/`), pywebview window (`matreus/app/desktop.py`). Phase 0 has campaign settings (locations, rulebooks) and the vault index. Rules that keep it safe and portable:

- **The UI talks to Python only over HTTP** (`ui/src/api.ts`), never through pywebview's JS bridge. Native features go through `ui/src/native.ts` and the server. This keeps a later move to Tauri cheap.
- **Every `/api` route is behind the per-launch token, Host, and Origin checks** (`LocalOnlyGuard`). Don't add routes outside `/api` that return data.
- **Say *DM-only content* for story material players mustn't see, and *credentials* for keys and tokens** (`docs/glossary.md`). They have different risks and different guards.
- **Visibility rules live in `matreus/visibility.py`.** New tools and agents use it, and anything published or staged goes through `require_no_spoiler_leaks`, which fails closed.
- **Every vault write is staged for the DM's approval**; the app's own files go in `%APPDATA%\Matreus` / `%LOCALAPPDATA%\Matreus` (`matreus/app/paths.py`), never in the vault or the repo.
- **Check changes against `docs/security.md`** and its checklist.
- **The look is "Elder Sky"** (dark only): palette and Mantine theme in `ui/src/theme.ts`, frames and stars in `ui/src/app.css`, ornaments in `ui/src/Ornaments.tsx`. Fonts are bundled `@fontsource` packages (OFL), because the CSP blocks outside fonts. Keep new art original CSS or SVG.

## Tools

- **`matreus-image`** (`matreus/images.py`): resize images to a max width (default 1600px), convert to JPEG (quality 85), rename to a lowercase URL-safe name, strip metadata (incl. GPS). Use it before adding any image to the site, e.g. `.venv\Scripts\matreus-image "Some Art.PNG" -o <site>\docs\assets\images\ch5`.
- **`matreus-sync-chapter`** (`matreus/chapters.py`): vault chapter → site chapter page, with images and automated style rules (`matreus/style.py`). It also checks and publishes the wiki notes the chapter links to (`matreus/linked.py`, at `/wiki/<name>/`, with no menus), and turns `[[wikilinks]]` into real links to pages on the site (`matreus/links.py`). A note tagged `#wip` isn't ready for players: links to it stay plain text, and the sync lists it without reviewing it. Dry run by default; `--write` to apply, `--json` for agents.
- **`matreus-sync-page`** (`matreus/pages.py`): vault wiki note (e.g. `Party/Celeana.md`) → site collection page, publishing only the details and sections approved under `wiki:` in `campaign.yaml`. Same flags as `matreus-sync-chapter`.
- **`matreus-sync-home`** (`matreus/home.py`): the vault's `Home.md` → the site's home page. Its `>Label: *value*` lines become the status table, and a `[[chapter]]` link becomes a link to that chapter's page. A `## Site Footer` section (above the Vault-only line) becomes the footer on every page, via `docs/_data/footer.yml`. Same dry-run/`--write`/`--json` flags.
- **`matreus-item-card`** (`matreus/items.py`): vault item note (`Mechanics/Items/<Name>.md`) → 1920×1080 fantasy-styled card PNG, with a placeholder symbol until art is added. HTML/CSS template (`matreus/templates/`) rendered by headless Chromium (`matreus/render.py`, Playwright); themes in `matreus/themes/`. Renders a preview to the temp folder by default; `--write` saves into the vault (`--force` to replace), `--theme`, `--list`, `--json`. Needs `.venv\Scripts\python -m playwright install chromium` once per machine.
- **`matreus-shop`** (`matreus/shops.py`): vault shop note (`Mechanics/Shops/<Name>.md`) → player and DM one-sheets (US Letter landscape, PNG + PDF) plus a set of item cards in the shop's theme, saved into `Mechanics/Shops/<Name>/`. Prices come from DMG rarity × the shop's tier, unless overridden. Same preview/`--write`/`--force`/`--json` flags as the card tool, plus `--no-cards`, `--list`, and `--sold "Item=N"` to lower stock after a purchase.
- **`matreus-handout`** (`matreus/handouts.py`): vault handout note (verse or prose, plus margin drawings chosen in frontmatter) → aged, torn parchment printout: US Letter portrait PDF and PNG, saved next to the note. The drawings are original line art in `matreus/assets/glyphs/`. Same preview/`--write`/`--force`/`--json` flags, plus `--list` and `--glyphs`.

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
- **To make a player handout (a poem, letter, or prophecy on parchment), use the `make-handout` skill** (`.claude/skills/make-handout/`). Handouts live in the folder named under `handouts:` in `campaign.yaml` (`Prep/` for now, while the DM decides how to organize them).
- **To build or update a shop, use the `make-shop` skill** (`.claude/skills/make-shop/`). It covers the whole DM workflow: concept from the story, stock and prices, daily selling limits, a haggling guide, rendering, and recording purchases.
- **To make or update a magic-item card, use the `make-item` skill** (`.claude/skills/make-item/`). Items and shops are game mechanics, not lore: they live in the vault under `Mechanics/` (DMG text and D&D Beyond art are fine there) and never go in this repo or on the public site. `Mechanics/Item Ledger.md` tracks offered / claimed / attuned items.
- **Rulebook editions are mixed:** Shadow of Dragons uses the **2024 (5.5e) DMG** but the **2014 (5e) PHB and Monster Manual**. Cards cite the item's DMG page (`page:` in the note) each spell's PHB 2014 page (from `campaigns/shadow-of-dragons/spell-pages.yaml`), and each stat block's MM 2014 page (from `creature-pages.yaml`). Don't assume 2024 rules for spells or monsters. The book and edition for each kind of rule are set under `rulebooks:` in `campaign.yaml` (`matreus/rulebooks.py`), editable in the app's settings screen.
- **After a session, use the `post-session` skill** (`.claude/skills/post-session/`). It follows the DM's `Post-Session Workflow.md` at the vault root, finds chapter sections tagged with the session date (`#YYYY-MM-DD` on its own line), and plans new pages, DM updates, and AI-drafted Campaign Notes (player-visible sources only, shown with an AI callout on the site). Nothing is written until the DM approves.
- **To update a wiki page (e.g. a party member), use the `sync-page` skill** (`.claude/skills/sync-page/`). Wiki categories each have a dropdown menu in the site header, defined in the site's `docs/_data/navigation.yml`.
- **Terms:** *sync* = write into the local site repo; *commit* = local git commit; *publish* = push to GitHub (the only step that goes live, and only from `main`). Each needs its own approval.
- **`Backlog.md` at the vault root tracks open items in the campaign notes** (writing, fixes, organizing, what's ready to publish). Toolkit and site-code work doesn't go there. Keep it current: add items as they come up, tick them off when done, and tell the user what changed.
- Preserve Obsidian-only structure when editing vault pages: frontmatter, numbered section headings, `#canon` / `#session-N` tags, and `[[wikilinks]]`.

## Tone and style for public-facing content

Applies to the README, engineering log, commit messages, PR descriptions, and anything that may be shared on LinkedIn or similar.

- **Professional but personable.** Write like an engineer explaining a side project to a colleague: clear, specific, and a little enthusiastic, never salesy.
- **Lead with the problem and the decision**, then the reasoning. Concrete details (what, why, what it cost) beat adjectives.
- **Honest about tradeoffs and dead ends.** What didn't work is often the most interesting part.
- **Light D&D flavor is welcome**, used sparingly. The audience includes people who have never played.
- **Plain language.** Short sentences, no buzzword stacking, no hype.
