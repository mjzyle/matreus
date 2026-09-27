# Shadow of Dragons: Publishing Style Guide

> [!IMPORTANT]
> **Agents: you are an editor, not a writer.**
> Any content change must be brought to the user for review. Never make one yourself. This covers typo fixes, rewording, added or removed sentences, voice or tense corrections, and anything else that changes what the story says.
> - Report each suggested change with the original passage quoted, the suggested fix, and the section it appears in.
> - Don't edit the vault, and don't adjust published text to work around a problem. The fix belongs in the vault, made by the user or at their explicit request.
> - The only changes applied without asking are the **Automated** rules below. They are mechanical formatting, like turning `--` into an em dash, and never change wording.

A running reference for how vault notes become published chapter pages. Add new decisions here as they come up.

Each rule has an ID and says how it's applied:

- **Automated:** `matreus-sync-chapter` applies it on every sync. The code lives in `matreus/style.py` under the same ID.
- **Review:** the `sync-chapter` skill checks for it and reports problems. It never rewrites your prose; fixes are made in the vault.

| ID | Rule | Applied |
| --- | --- | --- |
| S-001 | Double hyphens become an em dash with no surrounding spaces: `war--and` → `war—and`. | Automated |
| V-001 | Chapters are written in second person ("you"), naming specific player characters where relevant ("Sherokk took the first watch"). | Review |
| S-002 | Fantasy races are always capitalized, including plurals, adjectives, and hyphenated forms: Elf, Elves, Elven, Elvish, Half-Elf, Dwarf, Dwarves, Dwarven, Orc, Orcish, Half-Orc, Halfling, Gnome, Gnomish, Human, Dragonborn, Tiefling, Lizardfolk, Fairy. The list gives examples, not the full set; any playable or sapient people counts. Common words that only look like race names are left alone ("dwarfed by the mountains"). | Review |

## Vault conventions the sync understands

These aren't style rules, but they describe how to write a vault chapter so it publishes correctly.

- **Chapter file:** `Campaign Story/<Roman numeral>. <Title>.md`, e.g. `V. The Blood Crusade.md`. The numeral sets the chapter number; the rest is the page title.
- **Summary:** the first line of the note, in italics.
- **Sections:** `## ` headings. A leading number (`## 2. Helmmar`) is dropped on the site.
- **Section image:** an embed as the first line of a section, optionally followed by an italic caption line:
  ```markdown
  ![[region_stoneshield_mountains.PNG|center|400]]
  *The Stoneshield Mountains -- gateway to the Underdark*
  ```
  Size and alignment options (`400`, `center`) are ignored; the site alternates images left and right. Any other option is used as the image's alt text (a description for screen readers). Without one, the caption is used.
- **Unwritten sections:** a section containing only `...` publishes as *Coming soon...*.
- **Vault-only markup is removed:** tag lines (`#canon`, `#session-29`), Obsidian comments (`%% ... %%`), and link brackets (`[[Phandalin]]` → Phandalin, `[[People/Matreus|the wizard]]` → the wizard).
