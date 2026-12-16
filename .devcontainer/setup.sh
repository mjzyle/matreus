#!/usr/bin/env bash
# Install the project into the dev container. Run once after the container is created.
set -euo pipefail
cd "$(dirname "$0")/.."

# The node_modules volume is created by root; hand it to the container user.
if [ -d ui/node_modules ] && [ ! -w ui/node_modules ]; then
  sudo chown pwuser:pwuser "$PWD/ui/node_modules"
fi

python -m pip install --quiet -c .devcontainer/constraints.txt -e ".[dev]"
(cd ui && npm ci --no-audit --no-fund)
(cd ui && npm run build)
echo "Dev container ready. Run all checks with: bash .devcontainer/check.sh"
