#!/bin/sh
# Claude Brain installer for macOS: double-click in Finder (opens Terminal), or run from a terminal.
cd "$(dirname "$0")" || exit 1
sh ./install.sh "$@"
status=$?
[ $# -eq 0 ] && { printf '\nPress Return to close...'; read -r _; }
exit $status
