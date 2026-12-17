#!/bin/sh
# Claude Brain app for macOS / Linux: double-click in Finder (or run: sh app.command).
# Opens its own window; closing it stops the app. For a real Applications / app-menu entry run:
#   python3 tools/brain_app.py --install-shortcut
cd "$(dirname "$0")" || exit 1
PY=$(command -v python3 || command -v python)
[ -n "$PY" ] || { echo "Python 3 was not found (macOS: xcode-select --install)." >&2; exit 1; }
nohup "$PY" tools/brain_app.py "$@" >/dev/null 2>&1 &
exit 0
