# Sample vault: The Lantern Road

A small, made-up campaign (`vault/`, with a bare stand-in site in `site/`) for trying Matreus and for its tests. Nothing here is
from a real campaign. It follows the same conventions as a real vault, so every
tool and every visibility rule has something to work on:

- `Campaign Story/`: chapters named `I. Title.md`, an italic summary, numbered
  `## ` sections, session date tags, and a `%% Do not sync %%` cut above DM notes.
- `Party/`: player characters with `>Field: *value*` infobox lines. Only the
  fields and sections allowlisted in campaign.yaml are published.
- `Characters/`, `Places/`: wiki notes with a Vault-only line. One is tagged
  `#wip`, one has no Vault-only line, and one is still a `#placeholder` draft.
- `Places/Regions/`, `Mechanics/`, `Prep/`: folders that are never published.
- `Home.md`: status lines and a `## Site Footer`.

Every piece of DM-only content (below a cut line, in a section that isn't
allowlisted, in a `#wip` note, or in a folder that's never published) contains
the word **Hushmark**, so a test can check that it never reaches the site.
