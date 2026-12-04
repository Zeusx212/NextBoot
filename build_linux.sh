#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "==================================================="
echo "  NextBoot 2.0 - Linux Standalone Binary Builder"
echo "==================================================="

PYTHON_BIN="${PYTHON_BIN:-python3}"

"$PYTHON_BIN" -m pip install --upgrade pip
"$PYTHON_BIN" -m pip install -r requirements.txt pyinstaller

"$PYTHON_BIN" -m PyInstaller --noconfirm NextBoot.spec

if [ -f "$SCRIPT_DIR/dist/NextBoot" ]; then
  chmod +x "$SCRIPT_DIR/dist/NextBoot"
  cp -f "$SCRIPT_DIR/dist/NextBoot" "$SCRIPT_DIR/NextBoot"
  echo ""
  echo "[SUCCESS] Standalone Linux binary built at: $SCRIPT_DIR/NextBoot"
  echo "Run with: ./NextBoot (or pkexec ./NextBoot)"
fi
