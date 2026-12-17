#!/bin/sh
# One-command setup for Claude Brain on a new computer (macOS / Linux, current user).
#
#   BRAIN_REPO=<git-url> sh -c "$(curl -fsSL https://raw.githubusercontent.com/<you>/<repo>/main/bootstrap.sh)"
#
#   or, from a downloaded copy:   sh bootstrap.sh <git-url> [--sync]
#
# Clones the repo to ~/claude-brain (or pulls if it is already there), then runs install.sh.
# Set BRAIN_DIR to clone somewhere else. Edit DEFAULT_REPO below once the repo is pushed.
set -e
DEFAULT_REPO=""   # <- put the repo's git URL here once it is pushed
REPO=${BRAIN_REPO:-$DEFAULT_REPO}
DIR=${BRAIN_DIR:-$HOME/claude-brain}
FLAGS=""
for a in "$@"; do
  case "$a" in
    --sync) FLAGS="--sync" ;;
    *) REPO="$a" ;;
  esac
done

command -v git >/dev/null 2>&1 || {
  echo "Git is required. macOS: xcode-select --install   Linux: sudo apt install git" >&2; exit 1; }

if [ -d "$DIR/.git" ]; then
  echo "Updating $DIR ..."
  git -C "$DIR" pull --ff-only
else
  [ -n "$REPO" ] || { echo 'No repo URL. Run: BRAIN_REPO=<git-url> sh bootstrap.sh   (or: sh bootstrap.sh <git-url>)' >&2; exit 1; }
  echo "Cloning $REPO into $DIR ..."
  git clone "$REPO" "$DIR"
fi
# shellcheck disable=SC2086
sh "$DIR/install.sh" $FLAGS
