# Glossary

Matreus guards two very different kinds of sensitive information. One wrong
word blurs them, so the project uses these terms in docs, code, tests, and
commit messages.

## DM-only content

Campaign material the players mustn't see yet: twists, true identities, a
dungeon key, a note tagged `#wip`. It lives in the DM's Obsidian vault, marked
by the vault's own syntax: the Vault-only line, the Do-not-sync cut, `%%`
comments, `#wip` and `#placeholder` tags, folders that never publish, and the
section allowlist in `campaign.yaml`.

- **Risk:** a spoiler. Leaking DM-only content hurts the game, not anyone's
  accounts or money.
- **Guards:** the rules in `matreus/visibility.py`, the **spoiler leak check**
  (`spoiler_leak_check`, `require_no_spoiler_leaks`) before anything is
  published or staged, and the DM's approval at sync, commit, and publish.
- **Opposite:** *player-visible* content, the parts players can already read
  (`player_visible_text`).
- In code and tests: `dm_only`, `dm_only_parts`, "DM-only text".

## Story spoiler, spoiler leak

DM-only content that reaches something players can read: the public site, a
printed handout, this repo, a commit message. A **spoiler leak check** looks
for one before it happens.

## Credentials

Anything that grants access: API keys, access tokens (such as a GitHub token or
the app's per-launch token), passwords, and sign-ins.

- **Risk:** security and billing. A leaked credential lets someone act as you.
- **Guards:** never in code, config, logs, or prompts; kept in `.env` (git-ignored)
  or the OS keychain (Windows Credential Manager); GitHub secret scanning on the
  repo; constant-time comparison when checking one. See `docs/security.md`.

## Words to avoid

- **"Secret" on its own.** Say *DM-only content* (or *spoiler*) for story
  material, and *credential* for keys and tokens. Two exceptions: names that
  belong to other tools (Python's `secrets` module, GitHub's "secret scanning"),
  and in-world story text in fixtures ("the sage is secretly a dragon").
- **"Private" for story content.** Say *DM-only*. "Private" is fine for access
  settings, like a private repo or a private project.
