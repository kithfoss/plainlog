#!/usr/bin/env bash
# Install plainlog — symlinks the script into ~/bin
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="${HOME}/bin/plainlog"

mkdir -p "$(dirname "$DEST")"
chmod +x "${SCRIPT_DIR}/plainlog.py"
ln -sf "${SCRIPT_DIR}/plainlog.py" "$DEST"

echo "installed → $DEST"

# Check if ~/bin is on PATH
if ! echo "$PATH" | tr ':' '\n' | grep -qx "${HOME}/bin"; then
    echo "note: ~/bin is not on your PATH"
    echo "add this to your shell profile:"
    echo "  export PATH=\"\$HOME/bin:\$PATH\""
fi
