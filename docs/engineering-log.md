# Engineering Log

A running record of engineering, design, and development decisions for Matreus. This log covers the toolkit, not the campaigns it supports.

Newest entries at the top. Each entry notes the context, the decision, and the reasoning or tradeoffs behind it.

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
