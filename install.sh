#!/bin/sh
# Claude Brain installer (macOS / Linux, current user only).
#
#   bash install.sh                 install (or update) everything
#   bash install.sh --dry-run       show what would change, change nothing
#   bash install.sh --sync          also import your existing Claude transcripts now
#   bash install.sh --only claude,antigravity   only these tools (claude, antigravity, codex, windsurf)
#   bash install.sh --no-path       do not touch your shell profile (no `brain` command)
#   bash install.sh --no-app        do not add the Claude Brain app to Applications / the app menu
#   bash install.sh --uninstall     remove hooks, rules and the PATH line (your notes stay)
#
# Needs Python 3.8+. Safe to run again; changed files are backed up as <name>.brain-backup.
set -e
BRAIN=$(cd "$(dirname "$0")" && pwd)
BIN="$BRAIN/tools/bin"
DRY=0; SYNC=0; NOPATH=0; UNINSTALL=0; HOMEDIR=""; PYARGS=""

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run|-DryRun) DRY=1; PYARGS="$PYARGS --dry-run" ;;
    --sync|-Sync) SYNC=1 ;;
    --no-path|-NoPath) NOPATH=1 ;;
    --no-app|-NoApp) PYARGS="$PYARGS --no-app" ;;
    --uninstall|-Uninstall) UNINSTALL=1; PYARGS="$PYARGS --uninstall" ;;
    --only|-Only) shift; PYARGS="$PYARGS --only $1" ;;
    --home) shift; HOMEDIR="$1"; PYARGS="$PYARGS --home $1" ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $1 (try --help)" >&2; exit 1 ;;
  esac
  shift
done

# Python 3.8+
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' 2>/dev/null; then
    PY=$(command -v "$c"); break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.8+ was not found. Install it first:" >&2
  echo "  macOS:  xcode-select --install     (or: brew install python)" >&2
  echo "  Linux:  sudo apt install python3   (or your distro's package manager)" >&2
  exit 1
fi

# shellcheck disable=SC2086
"$PY" "$BRAIN/tools/install.py" $PYARGS
chmod +x "$BIN/brain" 2>/dev/null || true

# PATH: add tools/bin through a managed block in the shell profile(s)
BEGIN="# >>> claude-brain (managed by the Claude Brain installer) >>>"
END="# <<< claude-brain <<<"
H=${HOMEDIR:-$HOME}
if [ "$NOPATH" = 0 ]; then
  PROFILES=""
  for f in .zshrc .bashrc .bash_profile; do [ -f "$H/$f" ] && PROFILES="$PROFILES $H/$f"; done
  # macOS uses zsh by default: make sure .zshrc gets the line even if it does not exist yet
  if [ -z "$PROFILES" ]; then
    case "$(uname -s)" in Darwin) PROFILES="$H/.zshrc" ;; *) PROFILES="$H/.bashrc" ;; esac
  fi
  for p in $PROFILES; do
    has=0; grep -qF "$BEGIN" "$p" 2>/dev/null && has=1
    current=""; [ "$has" = 1 ] && current=$(sed -n "/^$BEGIN\$/,/^$END\$/p" "$p" | grep -F 'export PATH' || true)
    want="export PATH=\"$BIN:\$PATH\""
    if [ "$UNINSTALL" = 1 ]; then
      [ "$has" = 1 ] || continue
      if [ "$DRY" = 1 ]; then echo "  PATH       would remove the brain line from $p"; continue; fi
      tmp=$(mktemp); sed "/^$BEGIN\$/,/^$END\$/d" "$p" > "$tmp" && cat "$tmp" > "$p" && rm -f "$tmp"
      echo "  PATH       removed from $p"
    elif [ "$current" = "$want" ]; then
      echo "  ok         PATH already set in $p"
    elif [ "$DRY" = 1 ]; then
      echo "  PATH       would add $BIN to $p"
    else
      if [ "$has" = 1 ]; then tmp=$(mktemp); sed "/^$BEGIN\$/,/^$END\$/d" "$p" > "$tmp" && cat "$tmp" > "$p" && rm -f "$tmp"; fi
      printf '\n%s\n%s\n%s\n' "$BEGIN" "$want" "$END" >> "$p"
      echo "  PATH       added $BIN to $p  (open a NEW terminal)"
    fi
  done
fi

if [ "$SYNC" = 1 ] && [ "$UNINSTALL" = 0 ] && [ "$DRY" = 0 ]; then
  echo "Importing existing Claude sessions..."
  "$PY" "$BRAIN/tools/brain_save.py" backfill
fi
if [ "$UNINSTALL" = 0 ] && [ "$DRY" = 0 ]; then
  echo
  echo "Next: open a NEW terminal, start Claude Code in any project, and try:  /brain status"
  echo 'Tell Claude: "update my brain profile" to fill in profile/me.md. Run `brain` for all commands.'
fi
