# Toolkit Backlog

Open work on the Matreus toolkit itself. Campaign-content items (writing, fixes, what's ready to publish) live in the vault's `Backlog.md` instead.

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
- [ ] **Use the leak check in the sync tools' dry runs**, so the CLI reports it too, not just the app.
- [ ] **Confirm what usage info a Claude Pro sign-in reports** through the Agent SDK, since the 80% stop depends on it (start of phase 1).
- [ ] **On-PC check before each phase gate:** the native window, the folder picker, and the real vault with iCloud syncing it. The container can't cover these.
