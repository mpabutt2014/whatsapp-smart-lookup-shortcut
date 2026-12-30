#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: ./release.sh <semver-version> \"<release notes>\""
  echo "Example: ./release.sh 1.2.0 \"Added new quick message templates\""
  exit 1
fi

VERSION="$1"
NOTES="$2"
GH_BIN="${GH_BIN:-/opt/homebrew/bin/gh}"
if [[ ! -x "$GH_BIN" ]]; then
  GH_BIN="$(command -v gh)"
fi

echo "==> Building & testing v${VERSION}..."
python3 build_shortcut.py \
  --version "${VERSION}" \
  --notes "${NOTES}" \
  --test \
  --output WhatsApp_Smart_Lookup_unsigned.shortcut

echo "==> Linting binary plist..."
plutil -lint WhatsApp_Smart_Lookup_unsigned.shortcut

echo "==> Signing shortcut with Apple shortcuts CLI..."
shortcuts sign --mode anyone \
  --input WhatsApp_Smart_Lookup_unsigned.shortcut \
  --output WhatsApp_Smart_Lookup.shortcut
chmod 644 WhatsApp_Smart_Lookup.shortcut

echo "==> Committing & pushing main..."
git add -A
git commit -m "Release v${VERSION}: ${NOTES}"
git push origin main

echo "==> Publishing GitHub Release v${VERSION}..."
"$GH_BIN" release create "v${VERSION}" WhatsApp_Smart_Lookup.shortcut \
  --title "v${VERSION} — WhatsApp Smart Lookup & Launcher" \
  --notes "${NOTES}"

echo "==> Done! iPhone users will be notified automatically on their next daily check (or via 'Check for Update')."
