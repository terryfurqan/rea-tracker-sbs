#!/usr/bin/env bash
set -euo pipefail

DEST_DIR="${1:-$HOME/.gemini/config/skills}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

mkdir -p "$DEST_DIR"

for skill in REA rea-tracker rea-manual-sbs; do
  rm -rf "$DEST_DIR/$skill"
  cp -R "$SCRIPT_DIR/skills/$skill" "$DEST_DIR/$skill"
  echo "Installed $skill -> $DEST_DIR/$skill"
done

echo "Done. Installed skills: REA, rea-tracker, rea-manual-sbs."
