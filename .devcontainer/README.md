# Dev container

A Linux environment for building and testing Matreus without the DM's PC:
the back end, the UI build, a headless Chromium, and the sample campaign. It's
for development and CI only. The app itself ships as a Windows program with a
pywebview window.

## What's inside

- Microsoft's Playwright image (Ubuntu 24.04, Python 3.12, Chromium and its libraries).
- Node.js from nodejs.org, checked against its published SHA-256.
- A virtual environment at `/opt/venv` and `ui/node_modules` in a Docker volume,
  so neither collides with Windows copies when the repo folder is shared with a PC.
- `MATREUS_HOME=/tmp/matreus-home`, so app settings and the vault index never
  touch a real profile.

## Use it

- **VS Code:** "Dev Containers: Reopen in Container". Setup runs once (`setup.sh`).
- **Command line:** `devcontainer up --workspace-folder .`, then
  `devcontainer exec --workspace-folder . bash .devcontainer/check.sh`.
- **CI:** `.github/workflows/ci.yml` runs `check.sh` in this container on every
  pull request, plus the same tests on a Windows runner.

`check.sh` runs everything: UI type check, Vitest, the UI build, and pytest
(unit, leak, API, card/sheet render, Windows-path, messy-vault, and end-to-end
UI tests in headless Chromium). It sets `MATREUS_STRICT=1`, so a test that
would skip for a missing browser or UI build fails instead. Screenshots of the
key screens land in `test-artifacts/screenshots/`.

## What still needs the DM's PC

The native window and folder picker, the real vault with Obsidian and iCloud
syncing it, and (later) the installer. Batch those into a check before each
phase gate.
