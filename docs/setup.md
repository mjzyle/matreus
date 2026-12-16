# Setting up a development machine

Matreus needs two runtimes: Python for the toolkit and the app's server, and
Node for building the UI. [mise](https://mise.jdx.dev) installs both at the
versions in `mise.toml` at the repo root, so every machine and CI use the same
ones. This guide is for Windows 11, where the app is developed and ships.

The dev container (`.devcontainer/`) brings its own Python and Node and doesn't
use mise.

## Versions

| Tool | Version | Why |
| --- | --- | --- |
| Python | 3.10 (latest patch) | The oldest version the toolkit supports. The Windows CI job uses it, so a dependency that drops 3.10 fails on your machine and in CI the same way. |
| Node | 22.24.0 | The version the dev container and CI build the UI with. |
| mise | 2026.6.4 or newer | Older releases have a trust bypass (below). `mise.toml` refuses to load in anything older. |

To change a version, edit `mise.toml`, the Windows job in
`.github/workflows/ci.yml`, and (for Node) `NODE_VERSION` in
`.devcontainer/Dockerfile` together. `tests/test_tool_versions.py` fails if
they drift apart.

mise installs these with its built-in Python and Node support. No mise plugins
are needed, and none should be added: plugins are third-party code that runs
on your machine.

## 1. Install mise

In PowerShell:

```powershell
winget install jdx.mise
```

Then open a new PowerShell window and check the version:

```powershell
mise --version
```

It must be **2026.6.4 or newer**. Releases from 2026.2.18 up to 2026.6.4 have
[CVE-2026-35533](https://github.com/advisories/GHSA-436v-8fw5-4mj8): a project's
own `mise.toml` could mark itself as trusted, and then run commands when you
entered its folder. That matters for any repo you clone, not just this one.

winget can trail mise's releases by a few days, and mise's `self-update` is
turned off for winget installs. Update with:

```powershell
winget upgrade jdx.mise
```

## 2. Turn on mise in PowerShell

This adds one line to your PowerShell profile, so the pinned `python`, `node`,
and `npm` are on `PATH` whenever you're inside the repo:

```powershell
if (-not (Test-Path $PROFILE)) {
    New-Item -ItemType File -Path $PROFILE -Force | Out-Null
}
$activation = '(&mise activate pwsh) | Out-String | Invoke-Expression'
if (-not (Select-String -Path $PROFILE -SimpleMatch $activation -Quiet)) {
    Add-Content $PROFILE $activation
}
```

Open a new window afterwards. PowerShell 7 switches versions as soon as you
`cd` into the repo. Windows PowerShell 5.1 does it at the next prompt and
prints a warning at startup; `$env:MISE_PWSH_CHPWD_WARNING=0` hides it.

## 3. Install the tools and the project

From the repo folder:

```powershell
mise install
python --version            # 3.10.x
node --version              # v22.24.0

python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m playwright install chromium
npm ci --prefix ui
```

The virtual environment remembers which Python made it, so
`.venv\Scripts\python` keeps working even in a window where mise isn't active.
If you change the Python version in `mise.toml`, delete `.venv` and make it
again.

`mise doctor` explains what's wrong if a version doesn't switch.

## How mise's trust works

A `mise.toml` can do more than pin versions: it can set environment variables,
source scripts, and define tasks that run commands. So mise won't load those
parts of a project's file until you **trust** it, the same way an editor asks
before running a workspace's code.

- **Matreus's `mise.toml` doesn't need trust.** It holds only `min_version` and
  plain version strings under `[tools]`, which mise loads without asking
  because they can't run anything. Keep it that way: adding `[env]`, tasks with
  credentials, or templates would make it ask for trust.
- **If mise does ask**, it's because the file gained something that can run
  code. Read the diff before saying yes. `mise trust --show` lists the configs
  in this folder and above and whether each is trusted.
- `mise trust` trusts the nearest config, `mise trust --untrust` takes it back,
  and `mise trust --ignore` refuses it for good.
- Some commands (`mise install`, `mise exec`, `mise run`) trust the active
  config on their own, because running them is already a decision to run the
  project's code.
- Trust is recorded on your machine, not in the repo, so nobody can commit
  "trusted" into a file. CVE-2026-35533 broke exactly that rule, which is why
  the minimum version matters.
- For a stricter setup, mise's
  [paranoid mode](https://mise.jdx.dev/paranoid.html) ties trust to each file's
  exact contents, so any change asks again.

Personal overrides go in `mise.local.toml`, which is git-ignored.
