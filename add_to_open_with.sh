#!/usr/bin/env bash
# Blockliner: add_to_open_with.sh - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
# Linux, running from source: adds "Blockliner (source)" to your file manager's "Open With" list (for your user only).
# Run it again after moving this folder. Take it away with:  ./add_to_open_with.sh --remove
set -e
here="$(cd "$(dirname "$0")" && pwd)"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
entry="$apps/blockliner-source.desktop"

if [ "$1" = "--remove" ]; then
    rm -f "$entry"
    echo "Removed $entry"
else
    python="$here/venv/bin/python"
    [ -x "$python" ] || python="$(command -v python3)"
    mkdir -p "$apps"
    cat >"$entry" <<ENTRY
[Desktop Entry]
Type=Application
Name=Blockliner (source)
Exec="$python" "$here/main.py" %F
Icon=$here/logo.png
Categories=Development;
Terminal=false
MimeType=text/x-python;text/x-python3;text/x-csrc;text/x-chdr;text/x-c++src;text/x-c++hdr;text/x-csharp;text/javascript;application/javascript;text/x-java;text/rust;text/x-go;text/html;application/json;
ENTRY
    echo "Added $entry"
fi
command -v update-desktop-database >/dev/null && update-desktop-database "$apps" || true
