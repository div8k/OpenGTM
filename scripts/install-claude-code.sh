#!/usr/bin/env bash
# Install the OpenGTM skill for Claude Code.
#
#   scripts/install-claude-code.sh --personal            # ~/.claude/skills/open-gtm (all projects)
#   scripts/install-claude-code.sh --project PATH        # PATH/.claude/skills/open-gtm (one project)
#   add --force to replace an existing install
#
# This only copies files. It does not install anything into claude.ai or the
# Claude desktop app; see docs/installation.md for the upload ZIP.
set -euo pipefail

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
src="$here/skills/open-gtm"
target_root=""
force=0

while [ $# -gt 0 ]; do
  case "$1" in
    --personal) target_root="$HOME/.claude/skills"; shift ;;
    --project)  [ $# -ge 2 ] || usage 1; target_root="$2/.claude/skills"; shift 2 ;;
    --force)    force=1; shift ;;
    -h|--help)  usage 0 ;;
    *) echo "unknown option: $1" >&2; usage 1 ;;
  esac
done

[ -n "$target_root" ] || usage 1
[ -f "$src/SKILL.md" ] || { echo "error: $src/SKILL.md not found" >&2; exit 1; }

dest="$target_root/open-gtm"
if [ -e "$dest" ]; then
  if [ "$force" -ne 1 ]; then
    echo "error: $dest already exists. Re-run with --force to replace it." >&2
    exit 1
  fi
  rm -rf "$dest"
fi

mkdir -p "$target_root"
cp -R "$src" "$dest"
find "$dest" -name '.DS_Store' -delete 2>/dev/null || true
echo "Installed OpenGTM skill to: $dest"
echo "Start a new Claude Code session, then type /open-gtm or just ask a GTM question."
