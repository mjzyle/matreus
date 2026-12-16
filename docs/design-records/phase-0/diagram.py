"""The Phase 0 architecture diagram as static SVG markup, used by build.py.

Coordinates are laid out on a grid by hand: four columns (app process,
matreus package, local stores, vault) inside the private-PC boundary, with
the public site below it.
"""
from html import escape as e

INK="#ece6ff"; DIM="#b8b0de"; HEAD="#fff3d6"; LINE="#8a82c0"; BORDER="#433d7c"
PANEL="#28244b"; WELL="#151330"; GILT="#d4a850"; GOLD="#f2c46d"; MOON="#7fe3d2"

out=[]
def add(s): out.append(s)

def box(x,y,w,h,title,subs=(),fill=PANEL,stroke=BORDER,sw=1.5,tcol=HEAD,dash=None,rx=8):
    d=f' stroke-dasharray="{dash}"' if dash else ''
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
    ty=y+21
    add(f'<text x="{x+12}" y="{ty}" fill="{tcol}" font-size="14" font-weight="700">{e(title)}</text>')
    for i,s in enumerate(subs):
        add(f'<text x="{x+12}" y="{ty+17*(i+1)}" fill="{DIM}" font-size="12">{e(s)}</text>')

def group(x,y,w,h,label,stroke=GILT,dash="6 5"):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" stroke="{stroke}" stroke-width="1.2" stroke-dasharray="{dash}"/>')
    add(f'<text x="{x+12}" y="{y-7}" fill="{stroke}" font-size="12.5" font-weight="700">{e(label)}</text>')

def arrow(pts,label=None,lx=None,ly=None,col=LINE,anchor="middle",mk="a",dash=None):
    p=" ".join(f"{a},{b}" for a,b in pts)
    d=f' stroke-dasharray="{dash}"' if dash else ''
    add(f'<polyline points="{p}" fill="none" stroke="{col}" stroke-width="1.6" marker-end="url(#{mk})"{d}/>')
    if label:
        add(f'<text x="{lx}" y="{ly}" fill="{DIM}" font-size="11.5" text-anchor="{anchor}">{e(label)}</text>')

W,H=1160,780
add(f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Phase 0 architecture: a pywebview window shows the React UI, which calls the local FastAPI server over HTTP with a per-launch token. The server uses the shared matreus package for config, settings, rulebooks and the vault index. The vault is only read by the app; the existing CLI tools write cards into the vault and pages into the site repo, which is published to GitHub Pages by hand." font-family="Alegreya Sans, Segoe UI, sans-serif">')
add(f'<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>'
    f'<marker id="g" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{GOLD}"/></marker>'
    f'<marker id="m" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{MOON}"/></marker></defs>')

# Private boundary
add(f'<rect x="12" y="14" width="1136" height="668" rx="16" fill="{WELL}" fill-opacity=".55" stroke="{BORDER}" stroke-width="1.5"/>')
add(f'<text x="28" y="38" fill="{HEAD}" font-size="13" font-weight="700">The DM\'s Windows PC (private)</text>')

# Column A: app process
group(30,70,330,385,"matreus-app: one Python process")
box(48,86,294,128,"pywebview window",["Edge WebView2 · opens /#token=… (fragment)"])
box(62,138,266,64,"React UI  ·  Mantine  ·  Elder Sky",["api.ts · native.ts · token.ts"],fill="#322d63",stroke=BORDER)
box(48,288,294,152,"FastAPI server (uvicorn)",[],fill=PANEL)
add(f'<rect x="48" y="318" width="294" height="32" fill="#3a2f1a" stroke="{GOLD}" stroke-width="1.2"/>')
add(f'<text x="60" y="339" fill="{GOLD}" font-size="12.5" font-weight="700">LocalOnlyGuard: Host · Origin · token · CSP</text>')
for i,s in enumerate(["127.0.0.1, random port, fresh token each launch","/api/campaigns · /locations · /rulebooks","/api/campaigns/…/index · /native/pick-folder","also serves the built UI (app/static)"]):
    add(f'<text x="60" y="{368+17*i}" fill="{DIM}" font-size="12">{e(s)}</text>')
# UI <-> server
arrow([(110,202),(110,286)],"HTTP /api + token",118,236,col=GOLD,anchor="start",mk="g")
arrow([(290,286),(290,216)],"folder dialog",282,266,anchor="end")

# Column B: matreus package
group(392,70,280,592,"matreus package (app and CLI share it)")
B=[("config.py",["campaign.yaml + env → CampaignConfig"],86),
   ("rulebooks.py",["book + edition per kind of rule"],150),
   ("app/settings.py",["LocalSettings · where paths come from"],214),
   ("vault_index.py",["SQLite: names, tags, links, markers","never note text"],278),
   ("vault_watch.py",["watchdog: re-index a changed note"],364)]
for t,s,y in B:
    h=70 if len(s)>1 else 54
    box(410,y,246,h,t,s)
box(410,436,246,62,"visibility.py",["publish rules + spoiler leak","check (fails closed)"],fill="#183a37",stroke=MOON,sw=1.8,tcol=MOON)
box(410,514,246,54,"item-card · shop · handout",["→ render.py (headless Chromium)"])
box(410,584,246,62,"sync-chapter · sync-page · sync-home",["plans by default, --write to apply"])
# bus from server
add(f'<polyline points="342,400 376,400 376,113" fill="none" stroke="{LINE}" stroke-width="1.6"/>')
for y in (113,177,241,305):
    arrow([(376,y),(408,y)])
# watch -> index
arrow([(530,364),(530,350)])
add(f'<text x="540" y="360" fill="{DIM}" font-size="11">updates</text>')
# sync uses visibility
arrow([(410,615),(400,615),(400,467),(408,467)],col=MOON,mk="m")

# Column C: local stores
box(722,86,226,104,"campaign.yaml + .env",["repo: campaigns/<slug>/","yaml holds env var names only",".env holds this PC's paths"],fill="#241f45")
box(722,214,226,54,"settings.json",["%APPDATA%\\Matreus · paths per campaign"],fill="#241f45")
box(722,280,226,44,"<slug>.sqlite3",[],fill="#241f45")
add(f'<text x="830" y="301" fill="{DIM}" font-size="12">%LOCALAPPDATA%</text>')
add(f'<text x="830" y="316" fill="{DIM}" font-size="12">cache, safe to delete</text>')
box(722,602,226,58,"Site repo clone (Jekyll)",["docs/_chapters · _party · _wiki"],fill="#241f45")

arrow([(656,113),(720,113)],"reads",688,107)
arrow([(656,177),(720,177)],"writes",688,171)
arrow([(656,241),(720,241)],"saves",688,235)
arrow([(656,296),(720,296)])

# Column D: vault
box(986,280,150,350,"Obsidian vault",["source of truth","synced by iCloud","with the DM's iPad"],fill="#2b2140",stroke=GILT,sw=1.8)
add(f'<text x="998" y="380" fill="{DIM}" font-size="12">The app only</text>')
add(f'<text x="998" y="396" fill="{DIM}" font-size="12">reads it.</text>')
add(f'<text x="998" y="420" fill="{DIM}" font-size="12">CLI tools write</text>')
add(f'<text x="998" y="436" fill="{DIM}" font-size="12">to Mechanics/</text>')
add(f'<text x="998" y="452" fill="{DIM}" font-size="12">and Prep/ only</text>')
add(f'<text x="998" y="468" fill="{DIM}" font-size="12">with --write.</text>')
arrow([(984,340),(658,340)],"reads notes (by mtime)",850,336)
arrow([(984,391),(658,391)],"file events",850,386)
arrow([(656,541),(984,541)],"--write cards, sheets, PDFs",850,535)
arrow([(984,596),(658,596)],"reads chapters + notes",850,591)
arrow([(656,640),(720,640)])
add(f'<text x="688" y="634" fill="{DIM}" font-size="11" text-anchor="middle">--write</text>')

# Dev/quality
box(30,480,330,180,"Dev and quality (not shipped)",["samples/sample-campaign: a made-up vault + site","pytest: unit, leak gate, API, render, e2e","Playwright drives the real UI in Chromium","dev container = the CI Linux job","Windows CI job: Python 3.10, spaces in path"],fill="#1c1a38",stroke=BORDER,dash="5 4")

# Public
box(722,712,414,52,"GitHub Pages wiki (public)",["publish = git push from main, only with the DM's approval"],fill="#1c1a38",stroke=GOLD,sw=1.6)
arrow([(835,662),(835,710)],col=GOLD,mk="g")
add('</svg>')
SVG="\n".join(out)
