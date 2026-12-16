# Dev container for Matreus: the back end, the UI build, and a headless
# Chromium, on Linux. For development and CI only; the shipped app is a
# Windows exe with a pywebview window. See .devcontainer/README.md.

# Microsoft's Playwright image: Ubuntu 24.04, Python 3.12, and Chromium with
# every system library it needs. Its version must match the `playwright`
# Python package pinned in constraints.txt, or the browser won't be found.
FROM mcr.microsoft.com/playwright/python:v1.66.0-noble

# Node.js for the React build, from nodejs.org, checked against its published SHA-256.
ARG NODE_VERSION=22.24.0
ARG TARGETARCH
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in amd64) arch=x64 ;; arm64) arch=arm64 ;; *) echo "unsupported: $TARGETARCH"; exit 1 ;; esac; \
    file="node-v${NODE_VERSION}-linux-${arch}.tar.gz"; \
    cd /tmp; \
    curl -fsSLO "https://nodejs.org/dist/v${NODE_VERSION}/${file}"; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/SHASUMS256.txt" | grep " ${file}\$" | sha256sum -c -; \
    tar -xzf "${file}" -C /usr/local --strip-components=1 --no-same-owner; \
    rm "${file}"; \
    node --version; npm --version

# python3-venv for the virtual environment below. sudo so the container user can
# take ownership of the node_modules volume (see devcontainer.json), which is
# created owned by root, and for nothing else.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3.12-venv sudo \
    && rm -rf /var/lib/apt/lists/* \
    && echo 'pwuser ALL=(root) NOPASSWD: /usr/bin/chown pwuser\:pwuser /workspaces/*/ui/node_modules' > /etc/sudoers.d/pwuser \
    && chmod 0440 /etc/sudoers.d/pwuser

# The Python virtual environment lives outside the workspace, so it never
# collides with a Windows .venv in the same folder when the repo is mounted
# from the DM's PC.
ENV VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python3 -m venv /opt/venv && chown -R pwuser:pwuser /opt/venv

# The image's non-root user. Tests and the app never need root.
USER pwuser
