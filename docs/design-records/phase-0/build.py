"""Build the Phase 0 design record: python docs/design-records/phase-0/build.py

Writes design-record.html next to this file. The page is self-contained apart
from its Google Fonts. Copy this folder to start the next phase's record.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from diagram import SVG  # noqa: E402
from html import escape as e

COMPONENTS = [
 ("Shell", [
  ("pywebview window", "matreus/app/desktop.py",
   "The <code>matreus-app</code> entry point. It makes a fresh 32-byte token, binds a socket on 127.0.0.1 with a port the OS picks, starts uvicorn on a background thread, waits up to 15 seconds for it, then opens a 1280×840 window on <code>http://127.0.0.1:&lt;port&gt;/#token=…</code>. On Windows the window is Edge WebView2. It runs in private mode, so nothing is kept between launches. Closing the window stops the server.",
   "Starts the server. Hands the token to the UI in the URL fragment. Lends the server its native file dialog through NativeBridge.",
   "The window is only a viewer. The UI never uses pywebview's JavaScript bridge, so moving to Tauri later means swapping this file and the installer, not the UI or the server."),
 ]),
 ("Server", [
  ("FastAPI server", "matreus/app/server.py",
   "All app logic sits behind a small JSON API: list campaigns, read one campaign's settings, save folder locations, save rulebook choices, read and refresh the vault index, list notes that need attention, and open a folder picker. It also serves the built UI from <code>matreus/app/static</code>. <code>matreus-server</code> runs it without a window, for development (the Vite dev server proxies <code>/api</code> to port 8765) or as a future Tauri sidecar.",
   "Called only by the React UI. Calls config, settings, rulebooks and the vault index. Keeps one VaultIndex and one VaultWatcher per campaign, and replaces them when the vault folder changes.",
   "The interactive /docs page is off, because it would load scripts from a CDN that the page's security policy blocks."),
  ("Launch token and LocalOnlyGuard", "server.py · ui/src/token.ts",
   "One ASGI middleware wraps the whole app, so a route added later is covered by default. It checks three things: the Host header must be this server (stops DNS rebinding), any Origin must be this server's own page (stops other web pages; there is no CORS), and every <code>/api</code> request must carry <code>X-Matreus-Token</code>, compared in constant time. Every response gets a strict CSP, <code>nosniff</code>, <code>no-referrer</code> and <code>no-store</code>.",
   "token.ts reads the token from the fragment, keeps it in session storage so a reload works, and removes it from the address bar. api.ts adds it to every request.",
   "The token is never saved to disk and never accepted as a command-line argument, since other programs can read a process's command line. <code>MATREUS_SERVER_TOKEN</code> lets a parent process choose it."),
  ("NativeBridge", "server.py · ui/src/native.ts",
   "The one native feature so far: a folder picker. The UI posts to <code>/api/native/pick-folder</code>; the server asks the pywebview window for a folder dialog and returns the path. Headless, it answers 501 and the UI asks the DM to type the path.",
   "UI → server → window. native.ts is the only UI file that knows native features exist.",
   "This costs an HTTP round trip where a direct call would do, in exchange for a UI that doesn't care which window shell hosts it."),
 ]),
 ("UI", [
  ("React UI with Mantine", "ui/src/",
   "React 19 and TypeScript, built by Vite into the Python package. <code>App.tsx</code> picks a campaign (remembering the last one) and shows two tabs. <b>Campaign settings</b> (<code>SettingsPanel.tsx</code>) edits folder locations, with a Browse button and a note on where each value came from, and rulebook editions; it also lists the rest of the campaign's config read-only. <b>Vault index</b> (<code>IndexPanel.tsx</code>) shows note counts and lists notes tagged #wip, still #placeholder, or missing a Vault-only line. The tab stays disabled until the campaign's folders are set.",
   "Talks only to the local server, through api.ts. Types in api.ts mirror the server's JSON.",
   "npm packages are pinned to exact versions with a lock file. Vitest covers the API client and the theme."),
  ("Elder Sky theme", "ui/src/theme.ts · app.css · Ornaments.tsx",
   "Dark only: indigo sky, gilt frames, gold for actions, moon-teal for good news. Cinzel, Alegreya Sans and EB Garamond are bundled from @fontsource (SIL Open Font License), because the CSP loads fonts only from the app. Stars, corner scrolls and the crest are CSS and inline SVG drawn for the repo.",
   "Mantine's <code>theme.components</code> attaches the frame classes to every Card, Button, Tab, Input and table header, so the screens barely know the theme exists.",
   "A Vitest check computes WCAG contrast for every text color and fails below 4.5:1."),
 ]),
 ("Core library", [
  ("Campaign config", "matreus/config.py",
   "Reads <code>campaigns/&lt;slug&gt;/campaign.yaml</code> and resolves its <code>*_env</code> keys into a typed <code>CampaignConfig</code>: vault, story folder, site repo, wiki categories, linked pages, home page, mechanics folders, handouts, rulebooks. Values come from the app's settings first, then the environment and <code>.env</code>. Only the bundled sample may use <code>default_path</code>.",
   "Used by the server and by every CLI tool, so both read one config format.",
   "<code>campaign.yaml</code> is public and holds env var names, never paths."),
  ("Settings storage", "matreus/app/settings.py · app/paths.py",
   "<code>LocalSettings</code> keeps per-campaign folder paths and the last campaign in <code>settings.json</code> under <code>%APPDATA%\\Matreus</code>, keyed by the same env var names as <code>.env</code>. It's read on every call and saved atomically (temp file, then replace). <code>describe_locations</code> reports each location's value, source (app, .env, bundled sample, unset) and whether the folder exists. <code>paths.py</code> also places the index under <code>%LOCALAPPDATA%</code>; <code>MATREUS_HOME</code> moves both for tests and the dev container.",
   "The server writes it when the DM saves locations. config.py reads it through the server's <code>env_for(slug)</code>.",
   "A saved location must be one the campaign declares, and a folder must be an existing absolute path."),
  ("Rulebooks", "matreus/rulebooks.py",
   "A book and edition per kind of rule (items, spells, monsters), each with an optional page-lookup file. Shadow of Dragons cites DMG 2024 for items and PHB/MM 2014 for spells and monsters. The older three-label form still loads.",
   "The server's rulebook form saves through <code>save_rulebooks</code>, which writes <code>campaign.yaml</code> with ruamel.yaml so comments survive. config.py turns the choices into the labels and page lookups the card tools cite.",
   "Only known books and editions are accepted, and a page lookup must be a bare .yaml file name in the campaign folder, so the form can't point anywhere else."),
  ("Visibility rules and spoiler leak check", "matreus/visibility.py",
   "The single definition of what may reach players: <code>%% comments %%</code>, the Do-not-sync cut, the Vault-only split, <code>#wip</code> (inline or in frontmatter), <code>#placeholder</code>, excluded folders, and the per-category section allowlist. <code>spoiler_leak_check</code> breaks each source note's DM-only parts (<code>dm_only_parts</code>) into five-word phrases, within one sentence or line, and flags any that show up in the output without also being player-visible somewhere (<code>player_visible_text</code>). If it errors, its <code>SpoilerLeakReport</code> says ran=False and passed=False; <code>require_no_spoiler_leaks</code> raises <code>SpoilerLeakCheckFailed</code> in both cases.",
   "The chapter, page, linked-page and home syncs import their markers and rules from here. The vault index uses it to flag notes. The phase 0 gate test runs the spoiler leak check over every sync output.",
   "One-word DM-only details (a hidden name in an infobox field) are below the phrase size; the allowlist guards those. See Known limits for where the spoiler leak check is wired in today."),
  ("Vault index and watcher", "matreus/vault_index.py · vault_watch.py",
   "A SQLite file per campaign holding each note's path, name, folder, tags (including session-date tags), headings, outgoing links and visibility flags, plus a links table for backlinks. <code>refresh()</code> re-reads only notes whose mtime changed. Lookups use Python's <code>casefold()</code>, so accented names match. A schema version bump rebuilds the cache. While the app is open, a watchdog observer re-indexes a note on create, change, move or delete.",
   "The server's index routes call refresh, stats and the attention lists. Phase 1 agents will use search and backlinks.",
   "Stores structure, never note text. Lives outside the vault and the repo, and deleting it is always safe."),
 ]),
 ("Existing tools (CLI)", [
  ("Card, shop and handout renderers", "items.py · shops.py · handouts.py · render.py",
   "Jinja2 HTML templates and YAML themes, rendered to PNG and PDF by headless Chromium through Playwright. <code>matreus-item-card</code> makes 1920×1080 item cards, <code>matreus-shop</code> makes player and DM one-sheets plus cards, and <code>matreus-handout</code> makes aged-parchment printouts.",
   "Read item, shop and handout notes from the vault. Preview to a temp folder by default; <code>--write</code> saves into the vault next to the note. Cite rulebook pages through config.",
   "Not yet called from the app. They are driven by Claude Code skills today."),
  ("Chapter, wiki and home syncs", "chapters.py · pages.py · linked.py · home.py · links.py · style.py",
   "Turn vault notes into Jekyll pages: chapters (with images and style rules), wiki category pages such as the party, the notes a chapter links to (published at <code>/wiki/&lt;name&gt;/</code>), and the home page and footer. Each prints a plan or diff by default and writes only with <code>--write</code>.",
   "Read the vault, apply visibility.py, write into the local site repo clone. Publishing is a separate git push the DM approves.",
   "Phase 0 changed them only to share visibility.py and to fix bugs the messy-vault tests found."),
 ]),
 ("Dev and quality", [
  ("Sample campaign", "samples/sample-campaign/ · campaigns/sample-campaign/",
   "A small made-up campaign, The Lantern Road, with a vault and a site that follow the real conventions: numbered sections, date tags, a Do-not-sync cut, party notes with DM-only fields, a #wip note, a note with no Vault-only line, and excluded folders. Every piece of DM-only content contains the canary word, so a spoiler leak is easy to spot.",
   "Opens in the app on a fresh clone with no .env. The tests run the real sync tools over it.",
   "Its paths come from <code>default_path</code>, which is allowed only for this sample."),
  ("Tests", "tests/ · ui/src/*.test.ts",
   "About 140 pytest test functions (more once parametrized), plus doctests and 5 Vitest tests. Highlights: the phase 0 spoiler leak gate over the whole sample, API guard tests, messy-vault fixtures (broken frontmatter, BOM and CRLF, non-UTF-8, duplicate and accented names, a 3,000-note vault), Windows path tests (spaces, &amp;, long paths), and 6 Playwright end-to-end tests that start the real server and click through the built UI.",
   "Use <code>MATREUS_HOME</code> and a copy of the sample, so they never touch a real profile or vault.",
   "With <code>MATREUS_STRICT=1</code>, a test that would skip for a missing browser or UI build fails instead."),
  ("Dev container and CI", ".devcontainer/ · .github/workflows/ci.yml",
   "The dev container builds on Microsoft's Playwright image (Python 3.12 and Chromium) and adds Node from nodejs.org, checked against its SHA-256. <code>check.sh</code> runs the UI type check, Vitest, the UI build and all of pytest. CI runs that in the container on Linux, and the same suite on a Windows runner with Python 3.10, checked out into a folder with a space in its name. Both upload UI screenshots.",
   "The venv lives in /opt/venv and node_modules in a Docker volume, so a Windows checkout in the same folder isn't disturbed.",
   "Actions are pinned to commit SHAs. CI can't show the native window, the folder picker, or a vault that iCloud is syncing; those stay on an on-PC checklist before each phase gate."),
 ]),
]

FLOWS = [
 ("Launching the app", [
  "<code>matreus-app</code> makes a token and binds 127.0.0.1 on a free port.",
  "uvicorn starts on a background thread; desktop.py waits until it's up.",
  "The window opens <code>/#token=…</code>. The guard lets the page itself load without a token.",
  "token.ts moves the token into session storage and cleans the address bar.",
  "The UI asks <code>/api/campaigns</code> and opens the last campaign used.",
 ]),
 ("Saving a vault folder", [
  "The DM clicks Browse. native.ts posts to <code>/api/native/pick-folder</code>.",
  "The server asks the window for a folder dialog and returns the path.",
  "Save sends <code>PUT /api/campaigns/&lt;slug&gt;/locations</code>.",
  "The server checks the name is declared and the folder exists, then writes settings.json.",
  "It drops the cached index for that campaign and returns fresh settings, now marked ready.",
 ]),
 ("Refreshing the vault index", [
  "The Vault index tab posts to <code>/index/refresh</code>.",
  "The server builds the campaign's config and opens its VaultIndex, starting a watcher.",
  "refresh() walks the vault, skipping .obsidian, .trash and zz folders.",
  "Notes with a new mtime are parsed (tags, headings, links, visibility flags) and stored.",
  "The UI shows the counts and the lists of notes that need attention.",
 ]),
]

DATA = [
 ("matreus repo (public)", "Code, UI, templates, themes, tests, campaign.yaml (env var names only), the sample campaign", "Anyone"),
 (".env (repo folder, git-ignored)", "This PC's vault and site paths, for the CLI tools", "DM only"),
 ("%APPDATA%\\Matreus\\settings.json", "Folder paths per campaign, last campaign opened", "DM only"),
 ("%LOCALAPPDATA%\\Matreus\\index\\", "One SQLite index per campaign; a cache, safe to delete", "DM only"),
 ("Obsidian vault", "All notes, including DM-only content and mechanics. Read by the app; CLI tools write only cards, sheets and handouts", "DM only"),
 ("Site repo clone", "Pages the sync tools wrote, before they're published", "DM only until pushed"),
 ("GitHub Pages", "Only what the DM approved and pushed", "Anyone"),
]

DECISIONS = [
 ("A Python server with a web UI, in a native window", "All logic in FastAPI; React talks to it only over HTTP; pywebview just shows the page.", "A folder picker becomes an HTTP call. In return, a later move to Tauri touches only the shell."),
 ("A local server is still a server", "Loopback only, a per-launch token, Host and Origin checks, a strict CSP, all in one middleware.", "A little ceremony for headless dev: the Vite proxy has to present the server's own Origin."),
 ("One visibility module", "Every publishing rule defined once, plus a spoiler leak check that fails closed.", "The sync tools now depend on a shared module; their 119 existing tests passed unchanged."),
 ("The vault index is a cache outside the vault", "SQLite with structure only, refreshed by mtime and a file watcher.", "Another moving part, but agents won't have to read the whole vault, and deleting it is always safe."),
 ("Machine paths in the app's settings", "settings.json keyed by the same env var names as .env.", "Two places a path can come from, so the UI shows which one won."),
 ("Rulebooks chosen per kind of rule", "Book and edition for items, spells and monsters, edited with ruamel.yaml.", "A second YAML library, needed to keep the file's comments."),
 ("Dark-only Elder Sky look", "A different room from the parchment-colored public wiki.", "No light mode; a contrast test keeps text readable."),
 ("Dev container plus a Windows CI job", "One environment for VS Code, cloud sessions and CI; Windows checks where the app ships.", "Found five bugs on day one, and a sixth on CI's first run (dependency ranges that quietly needed Python 3.11)."),
]

LIMITS = [
 "The spoiler leak check isn't called by the sync tools or the app yet. Today it runs in the phase 0 gate tests over every sync output; staging writes through <code>require_no_spoiler_leaks</code> is meant to arrive with the agents.",
 "The app can't run any tool yet: cards, shops, handouts and syncs are still CLI and Claude Code skills.",
 "No chat, agents or WebSocket streaming. Those are phase 1.",
 "No installer. The app starts from a dev install with <code>matreus-app</code>.",
 "Python app dependencies are limited to their current major versions, not locked. A full lock file is in the backlog.",
 "CI can't exercise the native window, the folder picker, or iCloud syncing the real vault. Those need a check on the DM's PC before the phase gate.",
]

def comp_html():
    parts=[]
    for layer, items in COMPONENTS:
        parts.append(f'<h3 class="layer">{e(layer)}</h3><div class="grid">')
        for name, files, what, talks, note in items:
            parts.append(f'<article class="card"><h4>{e(name)}</h4><p class="files">{e(files)}</p><p>{what}</p>'
                         f'<p class="talk"><b>Interacts with.</b> {talks}</p><p class="note">{note}</p></article>')
        parts.append('</div>')
    return "\n".join(parts)

def flows_html():
    return "\n".join(f'<div class="flow"><h3>{e(t)}</h3><ol>' + "".join(f"<li>{s}</li>" for s in steps) + "</ol></div>" for t, steps in FLOWS)

def data_html():
    rows="".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td>{e(c)}</td></tr>" for a,b,c in DATA)
    return f'<div class="scroll"><table class="stack"><thead><tr><th>Where</th><th>What it holds</th><th>Who can see it</th></tr></thead><tbody>{rows}</tbody></table></div>'

def dec_html():
    return "\n".join(f'<div class="dec"><h4>{e(a)}</h4><p>{e(b)}</p><p class="cost"><b>Cost.</b> {e(c)}</p></div>' for a,b,c in DECISIONS)

HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Matreus design record: Phase 0</title>
<meta name="claude:search" content="A design record for phase 0 of the Matreus desktop app, a Dungeons and Dragons campaign toolkit. It shows an architecture diagram of the window, local API server, React UI, shared Python library, vault index and data stores, then describes each component and how they interact. Dark starlit styling with gold accents, like an engineering design doc or architecture decision record.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Alegreya+Sans:wght@400;500;700&family=Cinzel:wght@700&family=EB+Garamond:ital@1&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:dark;--bg:#121026;--panel:#201d3e;--card:#28244b;--ink:#ece6ff;--dim:#b8b0de;--head:#fff3d6;--line:#433d7c;--gilt:#d4a850;--gold:#f2c46d;--moon:#7fe3d2}}
:root[data-theme=light],:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
html{{scroll-padding-top:72px;background:var(--bg)}}
body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 "Alegreya Sans","Segoe UI",system-ui,sans-serif;overflow-x:clip}}
header.hero{{background:radial-gradient(1200px 400px at 80% -10%,#2f2a5c 0,transparent 60%),radial-gradient(1.5px 1.5px at 12% 30%,#fff8 50%,transparent 51%),radial-gradient(1px 1px at 40% 70%,#fff6 50%,transparent 51%),radial-gradient(1.5px 1.5px at 70% 20%,#fff7 50%,transparent 51%),radial-gradient(1px 1px at 88% 60%,#fff5 50%,transparent 51%),#0c0a1c;border-bottom:1px solid var(--gilt)}}
.band{{padding:clamp(28px,4vw,56px) max(5vw,16px)}}
.wrap{{max-width:1240px;margin:0 auto}}
h1,h2{{font-family:Cinzel,Georgia,serif;color:var(--head);line-height:1.1;font-weight:700;margin:0}}
h1{{font-size:clamp(32px,5vw,50px)}}
h2{{font-size:clamp(24px,3vw,32px);margin-bottom:6px}}
h3{{color:var(--gold);font-size:20px;margin:28px 0 10px}}
h4{{color:var(--head);font-size:18px;margin:0 0 2px}}
.flav{{font-family:"EB Garamond",Georgia,serif;font-style:italic;color:var(--dim);font-size:19px;margin:6px 0 0}}
.meta{{display:flex;flex-wrap:wrap;gap:8px 22px;margin:18px 0 0;padding:0;list-style:none;color:var(--dim);font-size:15px}}
.meta b{{color:var(--gold);font-weight:500}}
.lede{{max-width:72ch;font-size:18px;margin:20px 0 0}}
nav.scroll{{display:flex;gap:6px;position:sticky;top:0;z-index:5;background:#0c0a1cee;border-bottom:1px solid var(--line);padding:8px max(5vw,16px)}}
nav a{{flex:none;color:var(--ink);text-decoration:none;padding:10px 12px;border-radius:8px;font-size:15px;min-height:44px;display:flex;align-items:center}}
nav a:hover,nav a:focus-visible{{background:var(--card);color:var(--gold);outline:none}}
.scroll{{overflow-x:auto}}
section{{border-bottom:1px solid var(--line)}}
section:nth-of-type(even){{background:var(--panel)}}
.sub{{color:var(--dim);max-width:72ch;margin:0 0 18px}}
figure{{margin:0}}
.dia{{overflow-x:auto;border:1px solid var(--gilt);border-radius:14px;background:#151330;padding:12px;-webkit-overflow-scrolling:touch}}
.dia svg{{display:block;width:100%;min-width:860px;height:auto}}
figcaption{{color:var(--dim);font-size:15px;margin-top:10px;max-width:80ch}}
.key{{display:flex;flex-wrap:wrap;gap:6px 20px;font-size:15px;color:var(--dim);margin-top:8px}}
.key span::before{{content:"";display:inline-block;width:22px;height:0;border-top:2px solid var(--c);vertical-align:middle;margin-right:8px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:14px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;box-shadow:inset 0 0 0 1px #0004}}
.card p{{margin:8px 0 0}}
.files{{font-size:14px;color:var(--gilt);margin-top:2px!important;font-family:ui-monospace,Consolas,monospace;overflow-wrap:anywhere}}
.talk{{border-top:1px solid var(--line);padding-top:8px}}
.talk b,.cost b{{color:var(--moon);font-weight:500}}
.note{{color:var(--dim);font-size:15.5px}}
.layer{{font-family:Cinzel,Georgia,serif;font-size:19px;letter-spacing:.02em}}
code{{font-family:ui-monospace,Consolas,monospace;font-size:.88em;background:#0004;padding:1px 4px;border-radius:4px;overflow-wrap:anywhere}}
.flows{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:14px}}
.flow{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:4px 18px 14px}}
.flow h3{{margin-top:14px}}
.flow ol{{margin:0;padding-left:22px}}
.flow li{{margin:6px 0}}
.flow li::marker{{color:var(--gold);font-weight:700}}
table{{width:100%;border-collapse:collapse;font-size:16px}}
th{{text-align:left;color:var(--gold);font-weight:500;border-bottom:1px solid var(--gilt);padding:8px 10px}}
td{{border-bottom:1px solid var(--line);padding:9px 10px;vertical-align:top}}
td:first-child{{color:var(--head);overflow-wrap:anywhere}}
.decs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,360px),1fr));gap:12px}}
.dec{{border-left:2px solid var(--gilt);padding:4px 0 4px 14px}}
.dec p{{margin:4px 0 0}}
.cost{{color:var(--dim);font-size:15.5px}}
ul.lim{{padding-left:22px;max-width:80ch}}
ul.lim li{{margin:8px 0}}
ul.lim li::marker{{color:var(--gold)}}
.tmpl{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:10px;padding:0;list-style:none;counter-reset:s}}
.tmpl li{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}}
.tmpl b{{color:var(--head)}}
footer{{color:var(--dim);font-size:14px}}
@media(max-width:600px){{table{{font-size:14px}}.stack thead{{display:none}}.stack tr{{display:grid;padding-block:10px;border-bottom:1px solid var(--line)}}.stack td{{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start}}.stack td::before{{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;color:var(--gold)}}}}
@media(prefers-reduced-motion:reduce){{*{{scroll-behavior:auto}}}}
</style>
<script>new MutationObserver(()=>{{for(const c of document.querySelectorAll('.stack td:not([data-l])')){{let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}}}).observe(document,{{childList:true,subtree:true}})</script>
</head>
<body>
<header class="hero band"><div class="wrap">
<h1>Matreus design record: Phase 0</h1>
<p class="flav">Foundations: a window, a guarded local server, and one home for the rules about what players may see.</p>
<ul class="meta">
<li><b>Recorded</b> 15 Dec 2026</li>
<li><b>Code</b> PR 1, commit 8b39222</li>
<li><b>Status</b> in review, not merged</li>
<li><b>Previous record</b> none (baseline)</li>
</ul>
<p class="lede">Phase 0 adds a Windows desktop app on top of the existing CLI toolkit. A pywebview window shows a React UI, and the UI talks to a FastAPI server on 127.0.0.1 that only answers requests carrying a token made fresh at each launch. Today the app does two things: it sets up a campaign (folders and rulebook editions) and shows a live index of the Obsidian vault. The more important work sits underneath: a single <code>visibility.py</code> that defines what may reach players, a spoiler leak check that fails closed, a sample vault for testing, and CI on Linux and Windows. The app only reads the vault. Writing to the vault or the site is still done by the CLI tools.</p>
</div></header>
<nav class="scroll" aria-label="Sections">
<a href="#terms">Terms</a><a href="#architecture">Architecture</a><a href="#flows">Key flows</a><a href="#components">Components</a><a href="#data">Where data lives</a><a href="#decisions">Decisions</a><a href="#limits">Known limits</a><a href="#template">Next record</a>
</nav>

<section id="terms" class="band"><div class="wrap">
<h2>Terms</h2>
<p class="sub">Two kinds of sensitive information, with different risks and different guards. This record uses the words in <code>docs/glossary.md</code> and never a bare "secret".</p>
<div class="decs">
<div class="dec"><h4>DM-only content</h4><p>Story material the players mustn't see yet, marked in the vault by the Vault-only line, the Do-not-sync cut, comments, #wip, #placeholder, excluded folders and the section allowlist. When it reaches something players can read, that's a <b>spoiler leak</b>.</p><p class="cost"><b>Guards.</b> visibility.py, the spoiler leak check, and the DM's approval at sync, commit and publish.</p></div>
<div class="dec"><h4>Credentials</h4><p>Anything that grants access: API keys, tokens (including the app's per-launch token) and passwords. A leak has security and billing impact.</p><p class="cost"><b>Guards.</b> Never in code, config, logs or prompts; .env or Windows Credential Manager; secret scanning; constant-time comparison.</p></div>
</div>
</div></section>

<section id="architecture" class="band"><div class="wrap">
<h2>Architecture</h2>
<p class="sub">Everything runs on the DM's PC. The only thing that leaves it is a git push to the public site, which the DM approves. On a narrow screen, swipe the diagram sideways or pinch to zoom.</p>
<figure>
<div class="dia">{SVG}</div>
<figcaption>The UI reaches Python only through the guarded HTTP API. The app reads the vault and writes only its own settings, its index cache, and rulebook choices in campaign.yaml. The older CLI tools, which share the same library, are still the only things that write cards into the vault or pages into the site repo.</figcaption>
<div class="key"><span style="--c:var(--gold)">Crosses the security guard or goes public</span><span style="--c:var(--moon)">Uses the visibility rules</span><span style="--c:#8a82c0">Calls, reads or writes</span></div>
</figure>
</div></section>

<section id="flows" class="band"><div class="wrap">
<h2>Key flows</h2>
<p class="sub">How the parts work together on the three things the app does today.</p>
<div class="flows">{flows_html()}</div>
</div></section>

<section id="components" class="band"><div class="wrap">
<h2>Components</h2>
<p class="sub">Each part of the system, grouped from the window down to the tests. Every card says what the part does, what it talks to, and one thing worth knowing about it.</p>
{comp_html()}
</div></section>

<section id="data" class="band"><div class="wrap">
<h2>Where data lives</h2>
<p class="sub">Machine paths and credentials never go in the public repo. The app adds two new DM-only locations, both outside the vault.</p>
{data_html()}
</div></section>

<section id="decisions" class="band"><div class="wrap">
<h2>Decisions this phase</h2>
<p class="sub">The choices that shape later phases, and what each one cost. The full reasoning is in <code>docs/engineering-log.md</code> and <code>docs/security.md</code>.</p>
<div class="decs">{dec_html()}</div>
</div></section>

<section id="limits" class="band"><div class="wrap">
<h2>Known limits at the end of Phase 0</h2>
<ul class="lim">{"".join(f"<li>{x}</li>" for x in LIMITS)}</ul>
</div></section>

<section id="template" class="band"><div class="wrap">
<h2>For the next record</h2>
<p class="sub">Each phase gets one of these, with the same sections in the same order so the records can be compared side by side. From Phase 1 on, the summary also lists what changed since the last record, and the diagram marks new and changed parts.</p>
<ol class="tmpl">
<li><b>Header.</b> Phase, date, PR and commit, previous record.</li>
<li><b>Summary.</b> What the phase added and what changed.</li>
<li><b>Terms.</b> DM-only content and credentials, from the glossary.</li>
<li><b>Architecture.</b> One diagram of the whole system.</li>
<li><b>Key flows.</b> Step by step, for what the app does.</li>
<li><b>Components.</b> By layer: what, talks to, a note.</li>
<li><b>Where data lives.</b> Locations and who can see them.</li>
<li><b>Decisions.</b> The choice and its cost.</li>
<li><b>Known limits.</b> What isn't built or wired yet.</li>
</ol>
<footer><p>Written from the code on the PR 1 branch. If the code and this record disagree, the code wins. Source: <code>docs/design-records/phase-0/</code> in the matreus repo.</p></footer>
</div></section>
</body>
</html>"""

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "design-record.html"
    out.write_text(HTML, encoding="utf-8", newline="\n")
    print(f"Wrote {out}")
