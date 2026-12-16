# Engineering Log

A running record of engineering, design, and development decisions for Matreus. This log covers the toolkit, not the campaigns it supports.

Newest entries at the top. Each entry notes the context, the decision, and the reasoning or tradeoffs behind it.

---

## 2026-12-16 — mise pins Python and Node on the dev machine

**Context.** CI and the dev container each pinned their own Python and Node, but the DM's PC used whatever was installed (`py -3.10` by convention, and any Node). Phase 0 already caught one slip where the build machine's newer Python hid a broken minimum. The dev machine was the last place without a pin.

**Decision: a `mise.toml` at the repo root.** It pins Python 3.10 (the oldest supported, matching the Windows CI job) and Node 22.24.0 (matching the dev container and CI). mise installs both on Windows with its built-in support, so there's no plugin to trust: Python comes as python-build-standalone builds and Node from nodejs.org. CI and the container keep their own installers rather than switching to mise; a small test reads all three files and fails if the versions drift apart.

**Security.** A `mise.toml` can also set environment variables and run scripts, so mise asks you to *trust* a project's file before loading those parts. Ours holds only plain versions and a `min_version`, which mise loads without asking, and a test keeps it that way. `min_version = "2026.6.4"` refuses older mise releases, which have CVE-2026-35533: a project file could add itself to the trusted list and then run code. The fix that protects other repos is updating mise itself, so `docs/setup.md` covers that too.

**Tradeoff.** Python 3.10 reached end of life in October 2026. It stays the pin because it's still the supported floor; raising the floor is a separate decision.

---

## 2026-12-15 — A design record at the end of every phase

**Context.** The engineering log records decisions one at a time, newest first. That's good for "why did we do this?", but it doesn't give a picture of the whole system at a point in time. The DM wanted one view of how the app fits together at the end of each phase, to keep a technical understanding as it grows and to see how the design changes.

**Decision: one HTML page per phase, in `docs/design-records/`.** Each record has the same sections in the same order: header, summary, an architecture diagram, key flows, components by layer, where data lives, decisions with their costs, and known limits. A small Python script builds each page, and the diagram is hand-drawn SVG on a grid, so there's no diagram tool to install and the page reads well on an iPad. The next phase copies the folder and edits it.

**Something writing it turned up.** The spoiler leak check in `visibility.py` isn't called by the sync tools or the app yet; today it runs only in the phase 0 gate tests. The Phase 0 record lists that under known limits, so it isn't mistaken for a guard that's already in the publishing path.

---

## 2026-12-15 — Elder Sky: a dark, starlit look for the DM's private workspace

**Context.** Phase 0 shipped with Mantine's stock look (a purple accent and system fonts). The DM wanted something whimsical and fantastical, built only from assets that are free to use. Five directions were mocked up on real screens and compared on an iPad: parchment storybook, starlit night, cozy picture-book, and two blends of the first two.

**Decision: "Elder Sky", dark only.** An indigo night sky with faint stars, panels framed in gilt with a carved bevel, gold for actions, and moon-teal for good news. Headings use Cinzel, body text Alegreya Sans, and flavor lines EB Garamond italic. The public wiki is parchment-colored. Giving the app a different palette was deliberate: it signals "this is the DM's side of the screen." Dropping light mode halves the styling work, and a dim room at the table is where the app gets used.

**How it maps onto Mantine.** `ui/src/theme.ts` holds the palette as Mantine color tuples (a custom `dark` scale, plus `gold` and `moon`) and turns on `autoContrast`, so buttons get dark text on gold. Things a theme object can't express (the star field, the frames, the corner scrolls) are a few plain CSS classes in `app.css`. Mantine attaches them to every Card, Button, Tab, Input, and table header through `theme.components`. The screens themselves barely changed: three flavor lines got a class, and the stat tiles became plain `Paper`.

**Decision: bundle the fonts.** The app's content security policy only loads fonts from the app itself, and it should work offline. The fonts come from `@fontsource` packages, pinned like every other UI dependency. All three are under the SIL Open Font License. The ornaments (stars, corner scrolls, compass-rose crest, knot divider) are CSS gradients and inline SVG drawn for this repo. There's no image file and nothing borrowed from any game's or publisher's styling.

**Guarding readability.** Moody themes drift toward text that's too faint to read. A Vitest check computes WCAG contrast for every text color against the page and the panels, and for dark text on gold, and fails below 4.5:1.

---

## 2026-12-15 — Two kinds of "secret"

**Context.** The docs and code used "secret" for two unrelated things: story material players mustn't see yet (a twist below the Vault-only line) and credentials (an API key, the app's launch token). They have different risks and different guards. Leaking a twist spoils the game; leaking a token lets someone act as you. One word for both made it easy to read "no secrets in the repo" as covering both, when the guards for each are entirely separate.

**Decision.** A short `docs/glossary.md` defines *DM-only content* (and a *spoiler leak* when it escapes) versus *credentials*, and asks that nobody write a bare "secret". The code follows it: the leak check is now `spoiler_leak_check` and `require_no_spoiler_leaks`, its report and error are `SpoilerLeakReport` and `SpoilerLeakCheckFailed`, and the note parts it compares are `dm_only_parts` and `player_visible_text`. Tests, fixtures, and `docs/security.md` use the same words. The vault's own markers (the Vault-only line, the Do-not-sync cut) keep their names, since they're the DM's syntax, not ours. Two kinds of "secret" stay: names that belong to other tools (Python's `secrets` module, GitHub's secret scanning) and in-world story text ("the sage is secretly a dragon").

---

## 2026-12-15 — A dev container, CI on Linux and Windows, and the bugs they found on day one

**Context.** Phase 0 was tested only in the session that built it. Nothing had clicked through the UI, and nothing had run on Windows, where the app ships. The DM also travels, so work has to be checkable without the DM's PC.

**Decision: one container for development and CI.** `.devcontainer/` builds on Microsoft's Playwright image, which already has Chromium and every library it needs, and adds Node from nodejs.org (checked against its SHA-256). VS Code, cloud sessions, and GitHub Actions open the same environment. Two details keep it friendly to a Windows checkout: the Python environment lives in `/opt/venv`, and `ui/node_modules` lives in a Docker volume, so neither overwrites the Windows copies in a shared folder. `check.sh` runs everything with `MATREUS_STRICT=1`, which turns any skipped test into a failure. The render tests used to skip quietly on machines without Chromium; in the container, a skip means something broke.

**Decision: end-to-end tests in Python, not a second test runner.** The UI tests use Playwright from pytest, the same library the card renderer already uses. Each one starts the real server on a free port, opens the built UI in headless Chromium against a copy of the sample campaign, clicks through a task, fails on any browser console error, and saves a screenshot.

**Decision: a Windows job alongside the container.** It checks out into a folder with a space in its name, uses Python 3.10 (the oldest supported), and runs the whole suite in strict mode. New tests cover folder names like the DM's: spaces, `&`, apostrophes, accents, a OneDrive-style parent, and paths past Windows' old 260-character limit. That last one expects long paths to work, and says so clearly (as an expected failure) on a machine where they're turned off.

**Decision: a messy vault.** The sample vault is tidy; real ones aren't. New fixtures add broken and odd links, malformed or unclosed frontmatter, a byte-order mark and Windows line endings, accented and Japanese note names, duplicate names, a file that isn't UTF-8, and a 3,000-note vault. Every piece of DM-only content still carries the canary word, and none may leak.

**What they found.** Five real bugs, all fixed in the same PR:

- **A note tagged `wip` in its frontmatter would have been published.** Obsidian treats frontmatter tags as tags; the check only looked for an inline `#wip`. It now reads the frontmatter as plain text, so even a note whose YAML is broken counts as not ready.
- **One linked note with broken frontmatter crashed the whole chapter sync.** It's now held back with a clear reason, and the rest of the chapter syncs.
- **Accented and non-Latin names made bad URLs.** "Élodie Brûlé" became `lodie-br-l`, and 東の塔 became an empty slug. Accents are now dropped rather than whole letters, and a name with no Latin letters gets a short, stable code.
- **Index lookups were case-insensitive only for ASCII.** SQLite's `NOCASE` doesn't fold "É". The index now stores Python's `casefold()` of each name, and rebuilds itself if it finds an older layout.
- **Two UI bugs.** Typing in a folder field threw an error, because React clears `event.currentTarget` once the handler returns. And the "Saved" message never showed, because the screen cleared it as soon as the saved settings came back.

**And CI found one more on its first run.** The Windows job uses Python 3.10, the oldest version the toolkit supports, and the install failed: the newest FastAPI, uvicorn, watchdog, and httpx2 now need Python 3.11. The app's dependencies had been pinned to whatever was newest on the build machine, which runs 3.13. Each range now starts at the newest release that still supports 3.10. Pinning "compatible with the latest" quietly raised the minimum Python version, which is exactly the kind of slip a second platform in CI is there to catch.

**Honest limits.** The container can't show the native window or the folder picker, and it can't watch a real vault that iCloud is syncing. Those stay on a short on-PC checklist before each phase gate.

---

## 2026-12-15 — Phase 0 of the desktop app: a local server, a guarded API, and one home for visibility rules

**Context.** The toolkit has grown to seven CLI tools and six Claude Code skills, all driven from a terminal. The next step is a Windows desktop app where the DM can chat with agents, review plans, and approve every change. Phase 0 is the foundation: an app that opens a window and edits campaign settings, plus the pieces every later phase leans on.

**Decision: a Python server with a web UI, in a native window.** A FastAPI server holds all the logic. A React + TypeScript UI (Vite, Mantine) talks to it only over HTTP at 127.0.0.1. pywebview shows that UI in a window using Edge WebView2, the same engine Tauri uses on Windows. The rule that matters: the UI never calls Python through pywebview's JavaScript bridge. Native features (just a folder picker so far) go through the server, behind one small `native.ts` module. That keeps a later move to Tauri down to swapping the window and the installer, not rewriting the UI or the server. The cost is a little ceremony: a folder picker is an HTTP call that asks the window, rather than a direct function call.

**Security: a local server is still a server.** Anything on the PC can open a connection to 127.0.0.1, and so can a web page in the DM's browser. So the API has three guards, all in one middleware so new routes are covered by default:

- a random token made at each launch, required on every `/api` request and compared in constant time;
- a Host check, which stops DNS rebinding (a hostile domain made to resolve to 127.0.0.1);
- an Origin check, with no CORS, so other web pages can't call in.

The token reaches the UI in the URL fragment (`#token=...`), which browsers never send to a server. `matreus-server` won't take the token as a command-line argument, since other programs can read a process's command line. Details are in the new `docs/security.md`.

**Decision: one `visibility.py`.** The rules for what may reach players lived in three sync modules. They're now defined once (comments, Do-not-sync, Vault-only, `#wip`, `#placeholder`, excluded folders, the section allowlist), and the sync tools import them. Behaviour is unchanged: the existing 119 tests pass untouched. The new piece is a **leak check**: it compares an output with the private parts of its source notes, five words at a time, and flags any private phrase that isn't also public somewhere. It fails closed: if it errors, the report says it didn't run, and that counts as a failure.

**A first version of the leak check was too eager.** It cut phrases across line breaks, so a summary ending "...the bells of The Drowned Abbey." followed by a heading formed "of the drowned abbey the", which matched a line in a private note. Phrases now stop at sentence ends and line breaks.

**A sample vault, so tests can use the real tools.** `samples/sample-campaign/` holds a small made-up campaign that follows the real vault's conventions: numbered chapter sections, date tags, a Do-not-sync cut, party notes with DM-only fields, a `#wip` note, a note without a Vault-only line, and excluded folders. Every piece of DM-only content in it contains one made-up word. The phase 0 gate runs the chapter, party, and home-page syncs over the whole sample and checks every output for that word and with the leak check, for the plans and for the files written to disk. It also gives the app something to open on a fresh clone with no `.env`.

**Decision: a vault index in SQLite, outside the vault.** Agents (phase 1) will ask "what links to this NPC?" without reading the whole vault. The index stores structure only (name, folder, tags including session dates, headings, links, markers), never note text, in the app's local data folder. A refresh re-reads only notes whose file changed, and a watchdog observer re-indexes a note when Obsidian (or iCloud, from the iPad) changes it. The vault stays the source of truth; the index can be deleted at any time.

**Decision: rulebooks are chosen per kind of rule.** `rulebooks:` in `campaign.yaml` used to be three labels ("DMG 2024"). It's now a book and edition for each kind of rule (items, spells, monsters), each with an optional page lookup file. The old form still loads, and Shadow of Dragons cites exactly the same books as before. The settings screen edits it with `ruamel.yaml`, which keeps the file's comments, unlike PyYAML. Only known books and editions are accepted, and page lookups must be a bare file name in the campaign folder.

**Machine paths in the app's settings, not the repo.** The settings screen saves folder paths per campaign in `%APPDATA%\Matreus\settings.json`, keyed by the same env var names `.env` uses. `load_campaign` reads the app's values first, then `.env`, so the CLI tools and the app share one config format.

**Left for later.** WebSocket streaming arrives with the chat in phase 1. Python dependencies for the app are limited to their current major versions, and the UI's npm packages to exact versions with a lock file; a full Python lock file is in the backlog.

---

## 2026-11-07 — Pages you can only reach from the story

**Context.** Chapters in the vault link the first mention of every character and place: `[[Matreus]]`, `[[Helmmar]]`. On the site, all of those flattened to plain text, because none of those pages were published. The first plan was a full Characters and Places section with menus and landing pages. It stalled on how much had to be decided at once: which notes were ready, how to group about thirty NPCs, and what to do with regions and dungeon notes. So the scope came down to one question: what does a reader need when they click a name in Chapter VI?

**Decision.** The chapter sync now publishes the pages a chapter links to, and only those. They live in one hidden collection (`/wiki/<name>/`) with no menu or landing page: following a link from the story is the only way to reach them. Each `[[link]]` is sorted:

- a chapter or party page already on the site;
- a note that passes its checks, published with the chapter;
- or plain text, with the reason listed in the dry run: blocked, marked work-in-progress by the DM, an excluded folder, or no such note.

A link is never a dead end. Links inside a linked page follow the same rule, so Matreus's Campaign Notes link to Helmmar only if Helmmar is published too. The checks are what make "sync the chapter" double as "is everything this chapter touches up to date?". The main ones flag:

- Campaign Notes with no bullet for the chapter being synced;
- leftover template text and placeholder portrait descriptions;
- unbalanced `*` in the infobox.

**The Vault-only line is now required.** Party pages publish an allowlist of sections. Linked pages instead publish everything above the note's Vault-only line, which every current template already has. That's simpler, but it makes the line load-bearing. A note without it is blocked, not published whole. The first Chapter VI dry run showed why: dungeon notes from older sessions have no such line, and open with an italic read-aloud line that would otherwise have become the page summary.

**Holding pages back is a tag.** Some pages exist but aren't ready for players (a region, or a city whose page isn't written). The DM keeps the `[[links]]` in the vault so the post-session workflow still flags them. The first version listed those notes under `linked_pages: hold:` in `campaign.yaml`. That lasted one dry run. It put a content decision in the toolkit repo, and the DM had to remember a second place to look. Now the DM tags the note `#wip` in the vault. The sync checks the tag before anything else, so it also keeps an already-published party page from being linked. Each sync names these notes in one line, without reviewing them.

**Smaller pieces.** NPC and place infoboxes are unlabelled italic lines (`>*Lady of Ashenford*`), so they publish as an ordered list of taglines rather than a label/value table. A line directly under a portrait is its caption, usually an art credit, matching how chapter images already work. Chapters are matched to site files by number, as in the home-page sync.

---

## 2026-11-07 — The home page moves into the vault

**Context.** The site's home page is a welcome plus a small status table: next session, where the story stands, the party's level, and the current chapter. It changes after every session, but it was the one page still edited by hand in the site repo. It had fallen behind: it still pointed at Chapter V and an October session.

**Decision.** A vault note, `Home.md`, is now the source, and `matreus-sync-home` publishes it (`home:` in `campaign.yaml`). It follows the vault's existing conventions instead of new ones:

- Infobox-style lines (`>Next session: *Saturday*`) become the status table.
- `%%` comments and everything below the `Vault only` line stay out.
- `#placeholder` holds a line back.
- It uses the same dry-run, `--write`, and `--json` pattern as the other sync tools.

The page's front matter (layout, title, permalink) stays as it is on the site, since that's site plumbing rather than content.

**Chapter links.** The only link that matters on the home page is the current chapter. So `[[V. The Blood Crusade]]` becomes a real link, matched by chapter number rather than title, because a site file keeps its first name even if the chapter is renamed in the vault. A chapter that isn't on the site yet is published as plain text, with a warning, instead of as a broken link. Other wikilinks are still flattened, as everywhere else on the site.

**The footer rides along.** The site footer needed the Wizards of the Coast Fan Content Policy notice. That text is also something the DM may want to change, so it lives in `Home.md` too, as a `## Site Footer` section. The home sync leaves it out of the home page and writes it to a Jekyll data file (`_data/footer.yml`), which the footer include renders on every page. A section below the Vault-only line isn't published, as everywhere else. The dry run says so rather than quietly publishing it.

**Why its own module.** The wiki page sync almost fits. But a home page has no portrait, no approved-section list, and no collection, and bending `pages.py` to cover it would have made both harder to read. `home.py` reuses that module's parsing pieces and stays short.

---

## 2026-11-07 — The chapter sync ignored "Do not sync"

**Context.** Chapter VI is the first chapter with DM notes kept inside the note: a `%% Do not sync anything below this line %%` marker, then a `## DM Notes` section. A dry run during the first post-session test showed the sync would have published all of it. The marker is an Obsidian comment, and the parser strips every comment before it reads sections, so the line meant to stop it was gone by the time it mattered. Nothing reached the site; the dry-run-first habit caught it.

**Decision.** `parse_vault_chapter` now cuts the note at the marker before removing comments. As a second guard, a section called "DM Notes" that still makes it through produces a warning. The marker convention is now written down in the style guide.

---

## 2026-11-07 — A post-session workflow that drafts only what the DM doesn't write

**Context.** After each session the DM writes up the story in the latest chapter, and then the rest of the wiki drifts: a new NPC has no page, a place's history is out of date, nobody has a summary of everything Matreus has done so far. The DM wrote down the workflow they wanted in the vault (`Post-Session Workflow.md`). The firm line in it: the DM writes the story and the pages' intros; AI may draft only the sections the templates mark as AI-generated (Campaign Notes), from what players can already see, labelled as AI-written on the site, and only after the DM approves.

**Decisions.**

- **A skill, not a tool.** `post-session` is instructions for an agent, not Python. The hard part is reading prose and judging what changed, which a script can't do well. The skill reads the DM's vault note first on every run and follows it where they differ, so the DM can change the workflow without touching this repo.
- **Date tags mark what's new.** The vault isn't under version control, so there's nothing to diff against. The DM tags each section they add or revise with the session date (`#2026-11-02`) on its own line. The chapter sync already drops tag-only lines, so the tags never reach the site.
- **The plan has three groups:** new pages, pages the DM should update (quoted evidence, no rewrite), and Campaign Notes drafts. Keeping the first two in the DM's hands is the point, not a limitation.
- **The AI label is config.** `ai_sections` and `ai_note` in `campaign.yaml` tell `matreus-sync-page` to put a short callout above those sections. The section only publishes once it has text: an approved section that's still just its template comment is now held back as `(empty)`, so adding Campaign Notes to every party note didn't change a single site page.

**Not done yet.** Campaign Notes are meant to link out to other wiki pages, but the sync tool still flattens `[[wikilinks]]` to plain text, and character and place pages aren't published at all. Both are in the backlog.

---

## 2026-11-01 — Keeping Skills private takes a config change, not a comment

**Context.** The DM decided party Skills shouldn't be published, and started moving them below the "Vault only" line in each note. That line looks like a control, but it's only a comment to the sync tool, which strips comments and then checks each section against the allowlist. Skills was still on the list. It stayed off the site only because its entries were tagged `#placeholder`, so finishing the rewrites would have published it.

**Decision.** Remove `Skills` from `publish_sections` in `campaign.yaml`. One line covers every party member, whichever side of the line their Skills section is on. No site page had a Skills section, so nothing needed to come down.

---

## 2026-11-01 — The site now builds from `main`

**Context.** GitHub Pages used to build the campaign site from `master`, and the docs and the `sync-chapter` skill said so. The DM has since switched it to `main`, which left the instructions pointing an agent at a stale branch: `master` was months behind, and "publish" would have meant the wrong thing.

**Decision.** The working docs and the skill now say `main`. The 2026-09-27 entry below still says `master`, because that was true when it was written. The point of that entry still holds: publishing means knowing which branch goes live.

---

## 2026-10-24 — Handouts: a poem on parchment, with drawings in the margins

**Context.** The DM wanted to give players a poem written on ancient parchment, with crude drawings in the margins that hint at the wider story. They've made handouts like this by hand before, and expect to make more, so it became a third renderer on the same HTML-to-Chromium pipeline as cards and shop sheets, rather than a one-off.

**Decisions.**

- **Drawn, not downloaded.** The margin drawings had to look like ancient line art, not polished icons, and they had to show specific things from the story. So they were drawn for this project as small SVGs, made of plain strokes in a 100×100 box, some generated by a script (rays and stars are easier to place with a little trigonometry). An SVG displacement filter roughens every line at render time, so they look hand-inked. Being original work, they can live in the public repo with no license to track.
- **The layout is data.** A handout note's frontmatter says which drawing goes in which margin beside which stanza (`left: gem red`), with an optional pigment for colored parts. The verse keeps its line breaks exactly as the DM wrote them. The drawings can carry the clues, but the words are the DM's.
- **Random, but repeatable.** Torn edges (a clip-path polygon with each border point nudged inward) and coffee-colored stains come from a random generator seeded with the handout's name. Re-rendering after a typo fix gives the same tears, so a reprinted handout matches the one already at the table.

**What the first review caught.** The first gemstone had facet lines that made it look like a leaf. When the drawings are the clues, a gem that reads as a leaf points players the wrong way, so the gem became a plain polished stone with a highlight and a glint, and the skill now says to check that no drawing could mislead the players. The new tests also caught two bugs. YAML treats ` #` as the start of a comment, so an unquoted hex color in frontmatter broke the note; named pigments are now the documented default, and hex colors need quotes. And both the handout and shop tools decided "does this file already exist?" when planning rather than when writing, so a plan applied twice would silently overwrite. Both now check the disk just before writing.

---

## 2026-10-24 — Shop sheets: designing the workflow by walking through it

**Context.** Item cards were the first half of the shop toolkit. Before writing any shop code, the DM and Claude walked through how a shop actually gets made at this table, one step at a time: concept, stock, prices, shopkeeper, selling to the shop, outputs, and what happens after a session. The answers changed the design more than once. Prices weren't going to come from the DMG alone: the DM uses a community *D&D Shop Catalog* with Cheap, Normal, and Expensive columns. That catalog also turned out to contain the "cash on hand" rule the DM had wanted, as two daily limits per shop type, "Hard Sell" and "Selling Cap".

**Decisions.**

- **The shop note is the source, like everything else.** One note per shop in the vault's `Mechanics/Shops/`. The frontmatter holds the keeper, theme, price tier, and daily limits. Sections hold the player-facing intro and house rules, a stock table, and DM-only shopkeeper and haggling notes. The stock table is plain Markdown, so the DM can edit it in Obsidian on an iPad without any tooling.
- **Magic item prices are computed; mundane prices are typed.** A magic item's row links to its item note, so the tool knows its rarity. Its price is the DMG 2024 rarity price (half for consumables) times the shop's tier: ×0.75, ×1, or ×1.5, the same multipliers the catalog uses. Any row can override the price. Mundane goods have no notes, so their price is typed from the catalog. The catalog's tables stay out of this repo: the multipliers are rules, but the tables are someone else's work.
- **Two audiences, one note.** The player sheet leaves out hidden stock, the daily limits, and the haggling guide. The DM sheet adds a "Buys at" column (50% of DMG value), the limits, the haggling guide, and the keeper's summary. The summary is pulled from the keeper's NPC note: only the part above the vault's "Vault only" line, so their secrets never reach a sheet. Tests check that hidden rows and DM-only sections don't appear in the player HTML.
- **A haggling guide with numbers.** The DM said haggling was the hardest part to run on the fly. So each shop note gets a short guide drafted to match the keeper: Persuasion DCs for 10% and 20% off, what earns Advantage, and how selling interacts with the daily limits. It's a starting point the DM edits, not a rules engine.
- **Purchases are a text edit, done by the tool.** "The party bought 2 healing potions" becomes `matreus-shop "The Roost" --sold "Potion of Healing=2"`, which shows a diff of the stock table and writes it only with `--write`. An agent could edit the table directly, but a function that refuses to oversell, or to change an item that isn't stocked, is safer to hand to an agent.
- **Letter landscape, sized to fit.** Sheets are 11×8.5 in. The PNGs are rendered at 2× for screen share and print, and the PDFs come from the same page. As with cards, a script shrinks the text until both columns fit, and the tool won't save a sheet that still overflows.

**The second shop pushed back on the layout.** Rebuilding the second shop (23 stock rows, three house rules, a long haggling guide) shrank its DM sheet to 9.5px. The fix was layout, not trimming: on DM sheets, the "buys goods" box and the daily limits moved under the stock table, where shorter lists leave empty space. That got it to 10.5px, and The Roost's DM sheet went from 11.5px to 13px. The same shop added one more DM-sheet feature. When a magic item's price is overridden, the DM sheet shows the real price beside it ("actually 300 gp"), so the DM never loses track of what something is worth.

**Small things worth noting.** The parchment, frame, and corner styles moved into a shared `_theme.css.j2`, sized in a `--u` unit, so sheets reuse the card frame at half scale. A pixel diff confirmed that cards rendered after the refactor are identical to cards rendered before it. A test caught the same item stocked twice (a hidden second copy) producing two cards with the same file name; cards are now made once per item. Git for Windows' `grep` crashed again while searching the vault, and this time left its `grep.exe.stackdump` in the vault itself. It was deleted (with permission), and the shop skill now says to search with the Grep tool.

---

## 2026-10-24 — Citing rulebooks on cards, across mixed editions

**Context.** Cards should point players to the rules: the item's page in the DMG, and the page for any spell the item lets you cast. This campaign mixes editions. It uses the 2024 (5.5e) DMG, but the 2014 (5e) Player's Handbook and Monster Manual. So a 2024 item that casts *Scrying* has to send players to the 2014 PHB.

**Decisions.**

- **Spells are found in the text, not tagged by hand.** 2024 rules text writes spell names in Title Case italics (*Scrying*, *Faerie Fire*) and magic items in lowercase italics (*bag of holding*). `find_spells` uses that convention, so an item note usually needs no extra fields. A `spells:` list in the frontmatter covers text that doesn't follow it. Bold-italic run-in headings (***Regaining Charges.***) are excluded.
- **One page list per campaign, in the repo.** Spell pages live in `campaigns/shadow-of-dragons/spell-pages.yaml`. A page number is a fact, not copyrighted text, so it's fine in a public repo, and one list serves every card. A spell with no page still gets cited by book, with a warning to add it. The item's own DMG page is a `page:` field in its note, since it belongs to that item.
- **Editions are labels for now.** `rulebooks:` in `campaign.yaml` holds the labels printed on cards ("DMG 2024", "PHB 2014"). Choosing books per campaign, and looking up pages by edition, is tracked in `docs/backlog.md`. It isn't worth building until a second campaign or a non-PHB spell needs it.

**Later the same day: creatures.** An item that summons creatures (the *Horn of Valhalla* uses "the Berserker stat block") now cites the Monster Manual too. 2024 text names creatures with a fixed phrase, "the X stat block", so they're found the same way as spells, with a `creatures:` list as the fallback and MM 2014 pages in `creature-pages.yaml`.

**Also:** a sixth theme, `temple`, for a holy shop: burnished gold on pale vellum, with sunburst corners.

---

## 2026-10-24 — Item cards: HTML for layout, the vault for data, placeholders for art

**Context.** Magic-item cards were hand-built as Keynote slides on an iPad, exported as images, and screen-shared in Discord. Shop menus were built by hand in Pages. This is the first piece of a shop toolkit: render a card from structured data. The shop one-sheets come next, built on the same data and themes. Requirements came from a short product-style interview before any code was written. Two answers changed the design halfway through planning: the cards should look like D&D rather than slides, and they should use the book's full sentences rather than bullet summaries.

**Decisions.**

- **Layout in HTML and CSS, rendered by headless Chromium.** Pillow (already a dependency) can draw text, but wrapping paragraphs, mixing italics into a sentence (*Web*, *bag of holding*), loading fonts, and swapping themes would all be hand-written layout code. A Jinja2 template plus CSS does all of that, and print-sized shop sheets will come almost for free. Playwright drives the browser, and `matreus/render.py` is the only module that talks to it. The cost is real: a ~150 MB browser download per machine, and a render takes about a second instead of milliseconds. Render tests skip themselves when Chromium isn't installed.
- **The page reports back.** Long rules text has to fit a fixed 1920×1080 card. A short script in the template shrinks the font one pixel at a time until the text fits, then sets `window.renderReport` (the final size, and whether it still overflows). Python waits for that and returns it with the plan. A card that doesn't fit even at the minimum size is never saved. Instead, the tool suggests a `## Card Text` section, a shortened version that takes priority over `## Description`. An unreadable card at the table is worse than an error message.
- **Item data lives in the vault, not in this repo.** Item text mostly comes from the DMG, and the art from D&D Beyond. That's fine for a home game's private notes, and not fine for a public repo. Notes live in the vault's `Mechanics/Items/`, cards are rendered next to them, and the repo holds only code, themes, and test items that are made up or CC-BY SRD text. D&D Beyond art is downloaded by hand. Automating that was ruled out, since their terms forbid it and it would need an account login.
- **Placeholders that look intentional.** Until art is added, a card shows a symbol for its item type (wand, potion, ring, ...) from game-icons.net (CC BY 3.0, credited in `matreus/assets/placeholders/ATTRIBUTION.md`), tinted with the theme's accent. The symbol is picked by keyword, from the item's type first and then its name, so a "Wondrous Item" called *Bag of Holding* gets a bag. Keyword order settles conflicts: "Armor (Ring Mail)" is armor, not a ring. The SVGs were checked for scripts and external references before being committed.
- **Dry run means "preview in the temp folder".** Like the sync tools, nothing is written to the vault without `--write`, and an existing card is never replaced without `--force`. The dry run still renders, though, because the review step needs an image to look at, and so does the overflow check.

**Tradeoffs.** The CSS lives inside the template rather than in a separate stylesheet. It's one file to read, at the cost of a long template. Themes are small YAML files (accent, ink, parchment, frame style, corner ornament). That's enough variety for four shops, and easy to extend later. Fonts (Cinzel, EB Garamond, both OFL) are bundled so a card looks the same on every machine.

---

## 2026-10-10 — From chapter list to wiki: navigation menus and an allowlist for character pages

**Context.** The site only had story chapters. The vault also has folders for the party, people, places, and factions, and the goal is a small wiki players can browse. The catch is that these notes are written for the DM: a party member's note includes the player's real name, play-style preferences, a rules reference, and secret plot hooks next to the backstory.

**Decisions.**

- **Each category is a Jekyll collection with its own dropdown menu.** A data file (`_data/navigation.yml`) lists the menus, and each menu fills itself from its collection. Adding a character page adds it to the Party menu with no template changes. A Story menu for the chapters came along for free.
- **Menu names link to landing pages; dropdowns open on hover.** The first version used `<details>` elements, which open on click and need no JavaScript. In use, that felt wrong: on most sites, clicking a menu name takes you somewhere. The menus are now links to landing pages (`/chapters/`, and `/party/` for the party, the Five Iron Legends), and the dropdown opens on hover or keyboard focus with plain CSS (`:hover`, `:focus-within`). Touchscreens have no hover, so on phones the lists are always shown inside Minima's collapsed menu, under tappable menu names. It still needs no JavaScript.
- **Landing pages are layouts plus an optional vault note.** A `landing` layout shows an intro, then a card for every page in the collection (portrait, race and class for characters, summary for chapters). The party's intro comes from a vault note, `Five Iron Legends.md`, synced by the same tool with the same allowlist. The Story landing page has no intro note yet; it's a three-line page in the site repo.
- **Character pages publish from an allowlist, not a blocklist.** `matreus-sync-page` publishes only the infobox fields and `## ` sections named under `wiki:` in `campaign.yaml`, and reports everything it held back. A blocklist would quietly publish any new section the DM adds to a note. With an allowlist, the worst case is a section that's missing until someone approves it.

- **Player-written sections are marked by config, not by the note.** Party backstories are written by the players, and the site should say so. `player_sections: [Backstory]` in `campaign.yaml` makes the sync tool put those sections' text (below the normal heading) in a `<div class="player-card" markdown="1">` with the label "From the Player's Quill", and the site styles that as a parchment card. `markdown="1"` asks kramdown to keep parsing the Markdown inside the HTML, so the section stays plain Markdown. The alternative was an Obsidian callout in each note. It's more flexible, but it's one more thing to remember per character, and it would need translating for the site.

- **Draft text is held back, not just warned about.** Character pages started with AI-drafted summaries and Skills entries, marked `#placeholder` until rewritten in the DM's voice. At first the tag only triggered a dry-run warning, which relies on someone reading it. Now any summary, intro, or section that still contains the tag is left out, so a page can publish its finished Backstory while the Skills wait. Portrait alt text can't carry a tag (it lives inside the image embed), so a `%% PLACEHOLDER %%` comment marks it and produces a warning instead.

**Tradeoffs.** `pages.py` reuses the parsing helpers in `chapters.py` instead of moving them into a shared module first. That's one import line now. A shared `vault.py` makes sense once a third tool needs them. Text before the first heading (the intro) is published by default. It's easy to see in the dry run, and the review step checks it specifically.

**Previewing without syncing.** To show a dry run in the browser without writing to the site repo, the rendered pages went into scratch folders that were mounted read-only into the Jekyll container (over `docs/_party/`, plus a placeholder landing page while the Five Iron Legends note doesn't exist yet). Jekyll built it like any other page, and the repo stayed untouched.

---

## 2026-10-10 — Special characters as a publishing rule, not a typing chore

**Context.** Some Forgotten Realms names use accented letters, starting with the moon goddess Selûne. They're awkward to type on a standard Windows keyboard (alt codes, the emoji panel, or a different keyboard layout), so the vault had the plain spelling "Selune".

**Decision.** A new automated style rule, S-003, swaps known plain spellings for their proper forms at sync time, the same way S-001 turns `--` into an em dash. The list is a small dictionary in `matreus/style.py`, mirrored as a table in the style guide so it can be read without opening the code. It matches whole words with exact capitalization, so "Selunes" or a file name like `selune_shrine.PNG` is left alone.

**Tradeoff.** The vault and the site now spell these names differently. That's acceptable because the vault is a writing space and the site is the polished copy. Keeping the list in code means two places to update. Parsing it out of the style guide's Markdown table would remove the duplication, but it would also make a prose document part of the program, which felt too clever for a list with one entry.

---

## 2026-09-27 — Check your checks

**Context.** Before pushing to the public site repo, a leak check scanned the staged changes for local paths: `git diff --cached | grep ... || echo clean`.

**What happened.** `grep` crashed (Git for Windows' bundled `grep` dumped core on the input), and the pipeline still printed "clean". The `|| echo clean` fallback can't tell "found nothing" from "never ran", so a failed check looked exactly like a passing one. It was caught only because the crash message was still on screen. The check was re-run with `git grep --cached`, which found nothing sensitive. The crash had also left a `grep.exe.stackdump` file in the site repo, which was removed before it could be committed.

**Takeaway.** A safety check needs to fail loudly. Use the tool's exit code directly (`git grep` exits 1 for no matches, and anything above 1 means an error) rather than a fallback that treats every non-zero result as success. When a check's result decides whether something goes public, make sure the check actually ran.

---

## 2026-09-27 — Guardrails for an agent that works on someone's writing

**Context.** The `sync-chapter` skill has an agent reading the user's campaign prose, proposing fixes, and writing to a public repo. The chapter-publishing entry below covers the mechanics. This entry is about the rules of engagement, which were tightened after the first real run.

**Decisions.**

- **"You are an editor, not a writer."** A notice at the top of the style guide, which every run reads first. Typo fixes, rewording, and voice corrections are always suggestions: quoted, with a proposed fix and the section named, for the user to make in the vault. The only changes applied without asking are mechanical formatting rules that never change wording. Otherwise an agent that "helpfully" fixes a typo on the published page makes the site and the vault disagree, and it's editing someone's creative work without being asked.
- **One word per consequence.** The workflow first used "publish" loosely, for both "write the files locally" and "push to GitHub". When asked "are you actually publishing?", the honest answer was "it depends which step you mean", which is a warning sign for any agent that can reach a public remote. The terms are now defined in a table the skill must use: *sync* (write to the local repo), *commit* (a local git commit), and *publish* (push to GitHub, the only step that goes live). Each needs its own approval, and approving one never implies the next. The skill was renamed from `publish-chapter` to `sync-chapter` so its name matches what it does by default.
- **Branch awareness.** GitHub Pages builds from `master`, so "publish" also means checking the branch. Pushing a feature branch makes nothing live, and the skill has to say so rather than let the user assume otherwise.

**How it played out.** Chapter V took three rounds of dry run → review → fixes in the vault before the first write: seven suggested fixes, one new style rule (S-002: capitalize fantasy races) added mid-review, and one last one-sentence edit resynced in seconds. Nothing was written, committed, or pushed without an explicit yes at that step.

---

## 2026-09-27 — Chapter publishing: a deterministic core inside an agent skill

**Context.** Story chapters are written in Obsidian and published to a Jekyll site. Doing it by hand means stripping vault-only markup (tags, comments, `[[links]]`, numbered headings), converting images, applying style fixes like `--` → em dash, and not losing anything along the way. It's tedious, and easy to get subtly wrong.

**Decision.** Split the job in two:

- **`matreus-sync-chapter`, a plain Python command,** does everything mechanical: parse the vault note, apply style rules, plan image conversions, render the Jekyll page, and diff it against what's live. It's a dry run unless given `--write`, and `--json` exposes the full plan.
- **A Claude Code skill (`sync-chapter`)** does what needs judgment: proofreading, checking the second-person voice, flagging possible spoilers, and noticing when a caption is standing in for real alt text. It also owns the conversation: it summarizes the plan, asks before writing, verifies the rendered page, and asks again before committing to the public repo.

**Why this split.** The transformation is repeatable and testable (19 new tests run against a throwaway vault and site), so an agent never improvises markdown surgery. The agent is used only where a model adds something a regex can't. Plan/apply separation means the agent always shows its work before touching anything, and running the sync twice is a no-op.

**Design notes.**
- **Style rules are data plus code.** Each rule has an ID (`S-001`) that appears in both the human-readable style guide and the `@rule` registry in `matreus/style.py`. Rules that can't be automated (voice, tone) are marked *Review* in the guide, and the skill checks them.
- **Images are resolved the way Obsidian resolves them:** a vault-relative path first, then the file name anywhere in the vault. An image is re-converted only when the vault copy is newer.
- **Stable URLs.** If a chapter is retitled in the vault, the site file keeps its name, so the page URL doesn't change, and the tool warns about the mismatch.
- **Nothing destructive by default.** Images that are no longer referenced are reported, never deleted, and the vault is never edited.

---

## 2026-09-27 — First tool: web image optimizer

**Context.** The campaign site gained illustrated chapter sections. The first image dropped in was a 2.7 MB PNG with an uppercase `.PNG` extension, which worked locally but would have broken on GitHub Pages: Windows file names are case-insensitive, and the Pages server is not. It was fixed by hand once; the next hundred images shouldn't be.

**Decision.** Add `matreus-image`, a small Python tool that resizes to a max width, re-encodes as JPEG, and gives the file a lowercase, hyphenated name. The first real image went from 2.7 MB to 296 KB with no visible loss.

- **Python + Pillow over PowerShell.** The one-off fix used PowerShell's built-in .NET imaging (zero install), but that ties the toolkit to Windows. Python runs anywhere, has the standard imaging library in Pillow, and is where the planned agent workflows will live anyway.
- **Library first, CLI second.** Each tool is a typed function returning a plain dataclass, with a thin `argparse` wrapper. A `--json` flag and non-zero exit codes make the CLI easy for scripts and agents to call and check.
- **Safe by default.** The source is never modified or deleted, and existing outputs aren't overwritten without `--overwrite`. Automation that deletes things should have to say so explicitly.
- **Strip metadata.** EXIF is used to apply phone-photo rotation, then dropped. Photos can carry GPS coordinates, which have no business on a public site.
- **Transparency is flattened** onto a configurable background color, since JPEG has no alpha channel.

13 pytest tests cover resizing, no upscaling, rotation, transparency, file naming, overwrite protection, and the JSON output.

---

## 2026-09-27 — Rethemeing the campaign site within the standard GitHub Pages build

**Context.** The campaign site used Jekyll's default Minima theme. The goal was a fantasy look: parchment and ink colors, display fonts, drop caps, ornamental dividers, and illustrated chapter sections. It also had to keep deploying with GitHub Pages' built-in build (no custom pipeline), which pins old versions of Jekyll and its plugins.

**Decision: override the theme instead of replacing it.** Jekyll lets a site shadow any file in its theme. The retheme overrides a handful of files: the stylesheet entry point (set Minima's variables, import it, then layer the theme on top), `head`, `header`, and `footer` includes, and a new `chapter` layout. Everything else still comes from Minima. This was cheaper than writing layouts from scratch and simpler than a GitHub Actions build. Colors are CSS custom properties, so a dark "dungeon" palette swaps in with a single `prefers-color-scheme` query.

**Problems worth remembering.**

- **The Pages Sass compiler silently drops modern selectors.** Drop caps needed `:has()`, to skip "Coming soon..." placeholders. GitHub Pages compiles SCSS with Ruby Sass 3.7.4, which quietly compiled `p:not(:has(> em:only-child))` down to plain `p`, with no warning. The only way to spot it was reading the compiled CSS. Every Sass workaround (string interpolation, variables) was stripped the same way. The fix was a tiny plain `.css` file that Jekyll copies as-is, with a comment explaining why it isn't in the SCSS.
- **`background-attachment: fixed` caused blank repaints.** The subtle parchment gradient made pages go blank partway through scrolling in the preview browser. Dropping `fixed` kept the look and fixed the rendering.
- **Liquid's `include` tag won't take an array index** (`art=page.art[i]`) on the Jekyll 3 that Pages pins. It needs an intermediate `assign`.

**Design choice: section art is injected by the layout, not the content.** Each chapter section opens with an inset image, alternating left and right. Rather than put figure markup in the chapter Markdown, the layout splits the rendered HTML at each `</h2>` and inserts a figure, pulling images from an optional `art:` list in front matter (placeholder art otherwise). The cost is some string splitting in a template. The benefit is chapter files that stay pure prose, which makes the vault → site sync tool much simpler. It also normalizes the older chapters' `#` section headings to `<h2>`, leaving the chapter title as the page's only `<h1>`.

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
