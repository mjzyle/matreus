---
name: post-session
description: After a Shadow of Dragons session, work the DM's new story notes into the rest of the vault and the wiki site. Finds the chapter sections tagged with the session date, then plans new pages to create, existing pages the DM should update in their own words, and Campaign Notes sections to draft with AI from player-visible material only. Presents the plan in chat, writes nothing to the vault until the DM approves each item, then suggests the sync steps. Use when the user says they've finished a session, asks to run the post-session workflow, or asks what needs updating after new story notes.
argument-hint: [chapter number] [session date YYYY-MM-DD], both optional
---

# Post-session workflow

The DM's own description of this workflow is `Post-Session Workflow.md` at the vault root. **Read it first, every run.** It is the source of truth: if it disagrees with this skill, follow the note and tell the user what differed. Only the parts above its `%% This section is not yet implemented %%` comment are in scope (for now that means story notes only, not mechanics).

Find the vault with `SHADOW_OF_DRAGONS_VAULT_PATH` in `.env`. Folders: chapters in `Campaign Story/`, wiki notes in `Party/`, `Characters/`, `Places/`, `Factions/`, and `History/` (heroes, villains, artifacts, and events from the world's past), each with subfolders, and templates in `zz_Templates/`.

## Ground rules

- **The DM writes the story.** Chapters, summaries, infobox details, intros, and template sections like Backstory, History, and Key Places are the DM's. Never draft them. Point out what needs changing and quote the evidence.
- **AI drafts only Campaign Notes,** the section the templates mark as AI-generated. On the site it is shown with a callout that says so (`ai_note` in `campaign.yaml`).
- **Campaign Notes use player-visible material only.** Allowed sources: chapter text above the `%% Do not sync … %%` line, and the public parts of wiki notes (above the `Vault only` line, excluding `%%` comments and anything tagged `#placeholder`). Never use DM Notes, anything below a `Vault only` line, `zz_ToBeSorted/`, `Prep/`, `Mechanics/`, `%%` comments, or files whose names start with `zz`. Write nothing a player at the table wouldn't already know. If something is only implied, leave it out.
- **Nothing is written without approval.** The plan is a proposal. Vault edits happen only for the items the DM approves, and each edit shows its text first. Sync, commit, and publish follow their own skills and need their own approval.
- Preserve Obsidian structure when editing: frontmatter, headings, tags, `[[wikilinks]]`, and `%%` comments.

## 1. Find what's new

1. **Chapter:** the one the user names, or else the latest in `Campaign Story/` (highest Roman numeral).
2. **Session date:** the DM tags each chapter section they add or revise with the session date on its own line, e.g. `#2026-11-02` under the `## 1. …` heading. A section can have more than one date tag. Use the date the user gives, or else the newest date tag in the chapter. Confirm the chapter and date with the user in one line.
3. **New material:** every section tagged with that date, above the `%% Do not sync %%` line.
4. If no section has that tag, or the chapter's newest tag is older than the session the user means, **stop.** Ask the DM to add their story notes in their own words (and to tag what they write) before going further. Don't summarize the session for them.

## 2. Find who and what is involved

Read the new sections closely. List every character, place, and faction they mention, by `[[wikilink]]` or by name. For each one, look for a note across the wiki folders by file name (ignore `zz`-prefixed files and `zz_ToBeSorted/`, which are old drafts). Notes don't use `aliases`, so also try the full name: "Anzad" is `Anzad the Reckless`. Also read the rest of the chapter, and the chapters before it where needed, so the Campaign Notes reflect the whole story so far.

Then sort them into the three groups below. Only consider what the **current chapter** calls for.

## 3. Build the plan

### A. New pages

People, places, and factions that matter to the story and have no note yet. For each, suggest:

- a template from `zz_Templates/` (`Major NPC` for named NPCs who matter, `Character` for party members and minor characters, `City` / `Village` for settlements, `Point of Interest` for dungeons and other places with something to discover on a first visit, `Deity` for gods) and a subfolder (e.g. `Characters/Allies`, `Places/Villages`);
- a one-line reason, quoting the chapter.

Factions have no template: suggest a bare stub (title and an empty intro) for now. On approval, create notes from the template with its `%%` prompts in place and nothing else filled in, except an infobox line the chapter states outright (e.g. `First seen at`). The DM writes the rest.

### B. Pages the DM should update

Existing notes whose **DM-written public parts** are now out of date or contradicted by the new material: the summary line, infobox details (e.g. `Last seen`), the intro, or a section like History or Key Places. For each, quote the stale text and the new chapter text, and say in one line what seems to need changing. Don't write the change.

### C. Campaign Notes to draft

Existing notes involved in the new material whose Campaign Notes should be updated. Draft the full new section for each and show it in the plan. A Campaign Notes section is a quick reference for a player who clicks through from the story: everything this person, place, or faction has done in the campaign so far, in one place.

- Only a bullet per chapter, with no introduction (the DM's intro above already covers who or what this is): `- **Chapter VI, The Pilgrims Path:** …`. Write about "the party", use chapters rather than session numbers, and keep each bullet to a sentence or two.
- Link other wiki pages with `[[wikilinks]]` the first time they come up. Where a note's name is also used by an old draft in `zz_ToBeSorted/`, link by path so Obsidian can't pick the wrong one: `[[Characters/Allies/Matreus|Matreus]]`.
- Follow the publishing style guide (`campaigns/shadow-of-dragons/style-guide.md`).
- Keep the section's `%%` comment from the template above the text.

For a Point of Interest, Campaign Notes cover only what the story says the party has found there. The dungeon's own notes (The Truth, Areas, Treasure, Mysteries and Clues) are DM-only and never a source, even after the party has been through it.

Flag, rather than fix, any note whose Campaign Notes sits **below** its `Vault only` line, or whose current Campaign Notes includes something not in the allowed sources. (Older Major NPC notes keep their earlier hidden log as `## Notes` below the line. It's DM-only, so it's never a source.) Moving a section above the line makes it publishable, so the DM decides.

### D. Links in the chapter

Scan the chapter's public text (summary line included) for the **first reference** to anything that has a note in the vault, and list each one that isn't already a `[[wikilink]]`. Suggest the exact link, with an alias when the text differs from the note name: `[[Anzad the Reckless|Anzad]]` (and by path when the name is ambiguous, as above). Link to the current wiki notes, never to `zz`-prefixed files or `zz_ToBeSorted/`, and flag any existing link that points at one. Names with no note yet go under A, not here.

Adding link brackets doesn't change the wording (the sync tool turns them back into plain text), so on approval these can be applied as written. Any other wording change in the chapter stays with the DM.

### Present it

Show the plan in chat, in this order:

1. The chapter, the session date, and the sections that are new.
2. **A. New pages:** a table (name, template, folder, reason).
3. **B. For you to update:** a table (note, what's stale, what the chapter now says).
4. **C. Campaign Notes (AI-drafted):** for each note, the draft text, and whether it replaces or extends the current section.
5. **D. Chapter links:** a table (first reference, suggested link).
6. Anything flagged under C, and anything you weren't sure how to sort.

Make the split between "you write this" (A's content, B) and "AI drafts this" (C) obvious. Then ask which items to go ahead with. The DM may approve some, edit drafts, or skip the rest.

## 4. Apply what's approved

- Create approved new notes (A) and write approved Campaign Notes (C) into the vault, one note at a time, showing the final text before each write. Replace only the body of the Campaign Notes section.
- Add approved chapter links (D), changing only the brackets around the approved words.
- Never touch B items. They're the DM's.
- Offer to add the DM's open items (B, and new pages waiting for their writing) to the vault's `Backlog.md`, as the repo's conventions ask.
- Report what was written, as a list of notes.

## 5. Suggest the sync steps

List, but don't run, what would bring the site up to date:

- `sync-chapter <N>` for the chapter, if its new sections are ready to publish.
- `sync-page <category> <name>` for each changed note whose folder is a `wiki:` category in `campaign.yaml` (today only `party`).
- `matreus-sync-home` for the home page, once the DM has updated the status in the vault's `Home.md` (next session, status, level, current chapter). Remind them if it's out of date. The DM writes it; don't draft it.
- Notes in folders with no `wiki:` category (Characters, Places, Factions for now) can't be published yet. Say so, so the DM knows the Campaign Notes are waiting in the vault.

Each sync is its own skill run with its own review and approval.
