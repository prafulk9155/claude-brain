#!/bin/sh
# Claude Brain graph for macOS: double-click in Finder. Opens http://127.0.0.1:4444 (local only).
# Close this Terminal window (or press Ctrl+C) to stop.
cd "$(dirname "$0")" || exit 1
exec "$(command -v python3 || command -v python)" tools/brain_server.py 4444
