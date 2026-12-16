#!/usr/bin/env bash
# Every automated check for Matreus, in order. Used by CI and by hand in the dev container.
# Strict mode: a test skipped for a missing browser or a missing UI build fails the run,
# because in this container nothing should be missing.
set -euo pipefail
cd "$(dirname "$0")/.."
export MATREUS_STRICT=1

echo "== UI: type check, unit tests, build =="
(cd ui && npm run typecheck && npm test && npm run build)

echo "== Python: unit, leak, API, render, and end-to-end tests =="
python -m pytest --doctest-modules matreus tests -q -rs

echo "All checks passed. Screenshots of the UI are in test-artifacts/screenshots/."
