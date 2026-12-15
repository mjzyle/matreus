---
name: make-shop
description: Build or update a shop for Shadow of Dragons. Drafts a shop note in the vault's Mechanics/Shops folder from the story (location, keeper NPC, stock, prices, daily selling limits, haggling guide), renders player and DM one-sheets (US Letter landscape, PNG + PDF) and a set of item cards in the shop's theme, reviews them with the user, and saves into the vault only on approval. Also records what the party bought by lowering stock quantities. Use when the user asks to make, update, restock, or re-render a shop, or says the party bought something at one.
argument-hint: <shop name>
---

# Build a shop

Shops are rendered by `matreus-shop` (`matreus/shops.py`) from one note per shop in the vault's `Mechanics/Shops/`. Item cards come from `matreus-item-card`, so read the `make-item` skill too: its rules on copyright, rulebook editions, and drafting item notes all apply here.

The vault is the user's primary notes store. **Ask before every write to it**: the shop note, a new NPC note, new item notes, and saving the sheets each need their own yes. Don't touch the Item Ledger unless the user asks.

Run commands from the Matreus repo root: `PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-shop`. `--list --json` shows the existing shops.

## 1. Concept: start from the story

Ask where the shop is, who runs it, and what it sells. Look for what the vault already has. Use the **Grep tool** (not `grep` in Bash, which crashes on the vault and leaves a `grep.exe.stackdump` behind):

- **Location:** a Places note, or a chapter section.
- **Keeper:** an NPC note in `Characters/`. The DM sheet pulls the keeper's summary (the part above the "Vault only" line) from it. If there's no note yet, offer to draft one from the `zz_Templates/Major NPC.md` template, tagging anything you wrote `#placeholder`.

## 2. Shop note

Draft `Mechanics/Shops/<Shop Name>.md`:

```markdown
---
name: The Roost
location: Griffonwatch, Stoneshield Mountains
keeper: "[[Astrid Whisperwind]]"
shop_type: Temple / Faith Supplies   # catalog type the daily limits come from
theme: temple                        # a theme from matreus/themes/
tier: cheap                          # cheap (x0.75) | normal | expensive (x1.5)
hard_sell: 281 gp                    # daily: above this, the keeper offers less or wants Persuasion
selling_cap: 562 gp                  # daily: the most the shop pays the party
buyback_rate: 50%                    # of the item's DMG value
---
## Intro            (player sheet: a few sentences of flavor)
## House Rules      (player sheet: e.g. the potion Bonus Action rule)
## Stock            (the table below)
## Shopkeeper       (DM sheet: shop-specific notes; the keeper's summary is pulled automatically)
## Haggling         (DM sheet: the haggling guide)
## DM Notes         (never rendered)
```

**Stock** is a table: `| Item | Qty | Price | Description | Hidden |`.
- **Magic items** link to their item note: `[[Potion of Healing]]`, or `[[Item\|Shown name]]` to show a different name. Leave Price blank and the tool uses the DMG 2024 price for the item's rarity (consumables half), times the shop's tier. A Price overrides it. Each magic item needs an item note, so draft any missing ones with the `make-item` workflow first.
- **Mundane goods** are plain rows and need a Price. Use the user's price reference: the *D&D Shop Catalog* PDF (ask where it is, and read it with `pdftotext`). Take the column for the shop's tier (Normal, Cheap, or Expensive). The catalog is a community document: use it in the vault, but never copy its tables into this repo.
- **Qty** is a whole number, shown on both sheets. **Hidden** (`yes`) rows appear only on the DM sheet.
- **Description:** one short line, in your own words, never the book's text.

**Daily limits:** take Hard Sell and Selling Cap from the catalog's matching shop type, using the tier's column.

**Haggling:** the user finds haggling hard to run on the fly, so draft a short guide with numbers: the keeper's attitude, a Persuasion DC for 10% off and a higher one for 20%, what gives Advantage, harder DCs for Rare and rarer items, and how selling to the keeper works against the daily limits. Tie it to the keeper's personality.

Show the draft and ask before writing it.

## 3. Render previews (dry run)

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-shop "<Shop Name>" --json
```

This renders both sheets and a card for each magic item (in the shop's theme) into the temp folder. The vault isn't touched. The report has `stock` (each row's `price`, `price_is_override`, `buyback`, `hidden`), `sheets` (with `preview_png`, `font_px`, `overflow`, `output_exists`), `cards`, and `warnings`. Add `--no-cards` to skip the cards.

**Look at both sheet previews** (Read the `preview_png` paths) and check:
- the player sheet has no hidden items, and nothing DM-only (haggling, daily limits, the keeper's DM notes)
- prices make sense for the tier, and every row has one (no `?`)
- `overflow` is false. If `font_px` is below 11, suggest trimming descriptions or notes.
- there are no warnings

## 4. Save

Show the sheets, then ask: "Save The Roost's sheets and cards to the vault?" On a yes, run the same command with `--write`. They go to `Mechanics/Shops/<Shop Name>/`, with the cards in `cards/`. If files already exist, ask before adding `--force`.

## 5. After play: the party bought something

When the user says what sold (e.g. "they bought 2 Healing potions at the Roost"), preview the stock change:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/matreus-shop "<Shop Name>" --sold "Potion of Healing=2" --json
```

Show the diff and ask before writing it with `--write`. Then offer to re-render the sheets (`--write --force`, after a yes).
