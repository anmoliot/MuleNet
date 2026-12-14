#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
RUNTIME="$ROOT/.tools/linux-browser"
NODE_VERSION=22.20.0
ARCHIVE="node-v$NODE_VERSION-linux-x64.tar.xz"
MODE=${1:-setup}
if [[ "$MODE" != setup && "$MODE" != --refresh-source ]]; then
  echo "Usage: prepare_linux_browser.sh [--refresh-source]" >&2
  exit 1
fi
mkdir -p "$RUNTIME/frontend"
cd "$RUNTIME"
if [[ "$MODE" == setup ]]; then
  if [[ ! -x "$RUNTIME/node-v$NODE_VERSION-linux-x64/bin/node" ]]; then
    curl --fail --location --retry 2 --output "$ARCHIVE" "https://nodejs.org/dist/v$NODE_VERSION/$ARCHIVE"
    curl --fail --location --retry 2 --output SHASUMS256.txt "https://nodejs.org/dist/v$NODE_VERSION/SHASUMS256.txt"
    awk -v name="$ARCHIVE" '$2 == name { print; found=1 } END { if (!found) exit 1 }' SHASUMS256.txt > selected-sha256.txt
    sha256sum --check selected-sha256.txt
    tar -xf "$ARCHIVE"
  fi
else
  test -x "$RUNTIME/node-v$NODE_VERSION-linux-x64/bin/node"
  test -d "$RUNTIME/frontend/node_modules/@playwright/test"
  cmp "$ROOT/frontend/package.json" "$RUNTIME/frontend/package.json"
  cmp "$ROOT/frontend/package-lock.json" "$RUNTIME/frontend/package-lock.json"
fi
export PATH="$RUNTIME/node-v$NODE_VERSION-linux-x64/bin:$PATH"
[[ "$(node --version)" == "v$NODE_VERSION" ]] || { echo "Unexpected prepared Node version" >&2; exit 1; }

for entry in src tests scripts index.html vite.config.js playwright.platform.config.js playwright.oidc.config.js Dockerfile nginx.conf nginx-main.conf start-nginx.sh; do
  target="$RUNTIME/frontend/$entry"
  if [[ -L "$target" ]]; then
    [[ "$(readlink "$target")" == "$ROOT/frontend/$entry" ]] || { echo "Unexpected browser fixture link: $target" >&2; exit 1; }
    unlink "$target"
  fi
  if [[ -d "$ROOT/frontend/$entry" ]]; then
    mkdir -p "$target"
    cp -R "$ROOT/frontend/$entry/." "$target/"
  else
    cp "$ROOT/frontend/$entry" "$target"
  fi
done
for entry in reports .tools; do
  target="$RUNTIME/$entry"
  if [[ -L "$target" ]]; then
    [[ "$(readlink "$target")" == "$ROOT/$entry" ]] || { echo "Unexpected evidence link: $target" >&2; exit 1; }
  elif [[ -e "$target" ]]; then
    echo "Refusing to replace evidence path: $target" >&2
    exit 1
  else
    ln -s "$ROOT/$entry" "$target"
  fi
done
cp "$ROOT/frontend/package.json" "$ROOT/frontend/package-lock.json" "$RUNTIME/frontend/"
cd "$RUNTIME/frontend"
if [[ "$MODE" == setup ]]; then
  npm ci --no-audit --no-fund
  PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT=180000 npx playwright install --with-deps --only-shell chromium
fi
node --version
echo "Prepared isolated Linux browser dependencies; copied source is verified against the checkout by the browser driver."
