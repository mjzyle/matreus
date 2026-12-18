# Toolkit Backlog

Open work on the Matreus toolkit itself. Campaign-content items (writing, fixes, what's ready to publish) live in the vault's `Backlog.md` instead.

## Feature backlog

Ideas for the desktop app while its design stays locked. Logging an idea here doesn't change the design or its phases; it just keeps the idea, and a note on where it could land, until we choose to pick it up.

Each entry has four short parts:

- **What:** the feature, in a sentence or two.
- **Why:** the problem it solves.
- **Fit:** where it lands on the roadmap in the app's design doc (0 Foundations, 1 Chat and agents, 2 Publish flow, 3 New prep tools, 4 Editor and polish, 5 Tauri shell). Either *Phase N*, with why it's cheap to do there, or *Future phase*, with why it doesn't fit any planned one.
- **Status:** *blue sky* (worth writing down, not yet weighed up), *idea*, *committed to Phase N* (agreed as part of that phase's work), or *done*, with the date.

Newest entries go at the bottom.

### Wire the spoiler leak check into the sync tools and the app

- **What:** Run `spoiler_leak_check` on every sync tool's dry-run plan, so the CLI and `--json` output report it, and stage every agent write through `require_no_spoiler_leaks`, which fails closed.
- **Why:** The check exists and is tested, but at the end of Phase 0 only the gate tests call it (the Phase 0 design record lists this under Known limits). A leak today is caught by the tests on the sample vault, not on the DM's real notes at the moment something is staged.
- **Fit:** Phase 1 (Chat and agents). Phase 1 wraps the existing sync tools as agent tools, so every call already passes through one new layer, and the check goes in that layer once rather than tool by tool. Wiring it into the CLI dry runs at the same time means the app and the CLI report the same result.
- **Status:** committed to Phase 1 (2026-12-16).

### Suggest licensed artwork for wiki pages

- **What:** As new NPCs, places, and chapter scenes appear, search royalty-free sources (and art allowed under Wizards of the Coast's Fan Content Policy) and suggest a few images for each page, each with its source, license, and the credit line it needs. The DM picks one; it then goes through `matreus-image` and the existing alt-text review like any other image.
- **Why:** The site leans on AI-generated art today, and the DM wants to replace it with art that's free to use. Finding images that fit, and keeping track of where each came from, is slow by hand.
- **Fit:** Phase 2 (Publish flow), as a tool for the Publishing agent rather than a new agent. The design adds an agent only when an existing one passes 10 to 15 tools, and the Publishing agent already owns `matreus-image` and alt text. Phase 2's review screen already lists the pages about to go live, so "this page has no art yet" plus a row of suggestions fits on it without a new screen. Suggesting art the moment a note is created in the vault, rather than at publish time, would need the in-app editor (Phase 4) or a vault watcher that acts on its own, so that part is a *Future phase*.
- **Open questions:** Which sources to search, and whether their terms allow automated search; D&D Beyond art was ruled out for automation because its terms forbid it. Where each image's source and license are recorded (likely the note's frontmatter, so it stays in the vault). How the Fan Content Policy's limits sit with the current rule that D&D Beyond art never goes on the public site. Art for a character can give away who they are, so suggestions follow the same "don't reveal what the page hasn't" rule as alt text.
- **Status:** idea (2026-12-16).

### Show which agents are working on a request

- **What:** A live view in the app of what happens after the DM sends a prompt: the coordinator, the agents it calls, what each one is doing, which agents call each other, and when each finishes. Animated while running, and replayable afterwards from the run log.
- **Why:** One place to see, at a glance, who's working on a request and how they're handing work around. It also helps when a request goes wrong, and it's a good portfolio demo.
- **Fit:** Phase 1 (Chat and agents) for the data, Phase 4 (Editor and polish) for the animation. Phase 1 already streams agent progress over WebSocket and logs every run with its tool calls and tokens. If each event also records which job started it (a parent job id), the call tree comes for free, and a plain tree in the Runs panel is a small addition. That id is cheap to add while the events are being designed and awkward to add later. Phase 1 has only the coordinator and the Lore agent, though, so the picture gets interesting in Phase 3, when Session Prep calls Characters, Combat, and Items. The animated view is UI polish, which is Phase 4's work.
- **Status:** split. The call tree (a parent job id on every streamed event and run-log entry, plus a plain tree in the Runs panel) is committed to Phase 1 (2026-12-16). The animated view is still an idea.


### A standalone Windows installer

- **What:** One installer (or one folder to unzip) that runs the app on a Windows PC with no Python or Node installed. It carries its own Python, the app's packages, the pre-built UI, and a browser for rendering cards and sheets.
- **Why:** Today the app starts from a dev install: a virtual environment, `pip install`, and an `npm` build. That's fine for developing it, but it's a barrier for the DM on a new PC and a dead end for anyone trying the portfolio release.
- **Fit:** Phase 4 (Editor and polish), which already lists the installer, using PyInstaller as the design doc describes. This entry pins down what "installer" has to mean. Two things make it cheaper than it sounds:
  - **Node isn't needed at run time.** Vite builds the UI into plain files in `matreus/app/static/`, and the Python server serves them, so only the build machine needs Node.
  - **The Windows CI job can build it.** It already runs the app on Windows with Python 3.10 in a folder with a space in its name, so building and smoke-testing the installer there is a small step.
  
  Phase 5 (Tauri) would replace this installer with Tauri's bundler, and reuse the PyInstaller-built server inside it.
- **Open questions:** Card and sheet rendering uses Playwright's Chromium, which is a separate download of about 150 MB. The installer could ship it, or Playwright could use Microsoft Edge, which every Windows 11 PC already has. Edge would keep the installer small, but renders would depend on the Edge version installed. An unsigned exe may also be flagged by Windows Defender, so code signing needs a decision before a public release.
- **Status:** idea (2026-12-16).

### An animated figure for the coordinator

- **What:** A small animated character in the chat panel that stands for the coordinator, the agent the DM talks to. It could react to what's happening: listening, thinking, handing work to other agents, finished.
- **Why:** It gives the app a face and some personality, and it's a quick way to show at a glance that the app is busy.
- **Fit:** Phase 4 (Editor and polish), next to the theme work and the animated agent view, which it could share states with. Phase 1's streamed agent events would already say when the coordinator is thinking or waiting on an agent, so the figure only has to listen to them. The art has to be original CSS or SVG, like the rest of the Elder Sky look.
- **Status:** blue sky (2026-12-18).

### More models and billing options for agents

- **What:** Let agents run on other models, and on an API key with a spending limit the DM sets, as well as on the Claude Pro sign-in.
- **Why:** It gives the DM a choice of cost and capability per agent, and it's what anyone else installing the app from the portfolio would need, since a Claude plan can't be shared.
- **Fit:** Future phase. The design already keeps the AI layer behind one interface so an API-key mode can be added later, and Phase 1's run log records each run's tokens and estimated cost, so a spending limit has its numbers. Running agents on models from other providers would mean leaving the Agent SDK, which is a bigger change. Choosing between Claude models per agent is already in the design.
- **Status:** blue sky (2026-12-18).

## Wiki: characters, lookup, and links

Planned on 2026-11-01 and deferred. Notes from reading the tools and the vault:

- [x] **Linked pages (first step, 2026-11-07).** The chapter sync now publishes the characters, places, and history notes a chapter links to, at `/wiki/<name>/`, with no menus. It checks each one first, and links between published pages are real links. That covers subfolders, unlabelled infobox lines, placeholder alt text, and links in Campaign Notes for pages reached from the story. The items below are the fuller version: menus, landing pages, and pages not linked from any chapter.
- [ ] **Publish character pages.** Needs a `characters` wiki category (with `publish_sections: []`) and a site collection, menu entry, and layout support. `find_vault_page` has to search subfolders (`Characters/Allies/`, `Deities/`, and so on), and NPC infobox lines have no labels (`>*Archsage Matreus`, some missing the closing `*`), so today they'd all be held back.
- [ ] **Hold back template text.** The sync tool would publish the note template's "One paragraph synopsis" text and its default portrait alt text ("description", "Short description of the picture") as written.
- [ ] **Character lookup.** A `/characters/` landing page with cards grouped by type and a small filter box. All cards still show without JavaScript.
- [ ] **Publish place pages** the same way (`Places/Cities/`, `Villages/`, …), so their Campaign Notes can go live.
- [ ] **Keep links in Campaign Notes.** The `post-session` skill writes them with `[[wikilinks]]` so a player can click through, but the sync tool flattens every wikilink to text. Turn a link into a site link when its target is published, and plain text otherwise.
- [ ] **Link character names across the site.** Read the names from pages already in the site repo, so an unpublished character never gets a link. Link the first mention per section. Use explicit names rather than note aliases, since some aliases would give away who a character is.

## Handouts

- [ ] **Where handouts live:** they're in `Prep/` for now; move the `handouts: dir:` setting once the DM settles on an organization.
- [ ] **More page styles:** only aged parchment so far. A sealed letter, a wanted poster, and a carved tablet would cover most props.

## Item cards and shops

- [x] **Choose source books per campaign (first step, 2026-12-15).** `rulebooks:` in `campaign.yaml` now picks a book and edition for each kind of rule (items, spells, monsters), each with its own page lookup file, and the app's settings screen edits it. The old label form still loads.
- [ ] **Cite the book a spell actually comes from.** One book per kind of rule still assumes every spell is in the PHB. Let a lookup name the book per spell (e.g. Xanathar's for spells that aren't in the PHB), and add non-core books to the catalog in `matreus/rulebooks.py`.
- [x] **Shop one-sheets:** player and DM versions on US Letter landscape, built from shop notes in `Mechanics/Shops/` (`matreus-shop`, `make-shop` skill).
- [ ] **Mundane prices by tier:** mundane stock needs a hand-typed price today. Store Normal prices once, as a price list in the vault, so the tool can apply the shop's tier the way it does for magic items. Buyback for mundane goods is currently 50% of the shop's price rather than of the item's normal value.
- [ ] **Stock that doesn't fit:** sheets shrink their text to fit one page and refuse to save if it still doesn't. A long stock list should flow onto a second page instead.
- [ ] **Read-only ledger parser** (`--json`), so agents can answer questions like "what does the party have attuned?"
- [ ] **Print layout:** nine poker-size cards per US Letter page.

## Desktop app

Phases and scope are in the app's design doc. Phase 0 (skeleton, settings, vault index, shared visibility rules, dev container and CI) is done.

- [ ] **Python lock file** for the app's dependencies (pip-tools or uv), to go with the npm `package-lock.json`.
- [ ] **WebSocket streaming** for agent progress, with the token checked on connect (phase 1, with the chat).
- [ ] **Use the leak check in the sync tools and the app** (phase 1): see the feature backlog above.
- [ ] **Confirm what usage info a Claude Pro sign-in reports** through the Agent SDK, since the 80% stop depends on it (start of phase 1).
- [ ] **On-PC check before each phase gate:** the native window, the folder picker, and the real vault with iCloud syncing it. The container can't cover these.
