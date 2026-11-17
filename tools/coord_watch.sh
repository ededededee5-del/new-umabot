#!/bin/bash
# Wait for a new message from the cloud session in the `coord` mailbox branch (README.md there), then print it and
# exit, so a background run of this script wakes the PC session. Polls every POLL seconds (default 180); only a change
# to TO_PC.md counts (the PC session's own pushes to TO_CLOUD.md / STATUS.md / CLAIMS.md don't wake it).
#
# Usage: bash tools/coord_watch.sh [REMOTE] [POLL]
#   REMOTE: the git remote holding `coord` (default: github)
set -u
REMOTE="${1:-github}"
POLL="${2:-180}"
cd "$(dirname "$0")/.." || exit 2
blob() { git rev-parse --verify --quiet "refs/remotes/$REMOTE/coord:TO_PC.md" 2>/dev/null; }
git fetch -q "$REMOTE" coord || { echo "coord_watch: can't fetch $REMOTE coord"; exit 2; }
start="$(blob)"
while true; do
  sleep "$POLL"
  git fetch -q "$REMOTE" coord 2>/dev/null || continue
  now="$(blob)"
  # only a new message from the cloud counts, not the PC marking messages read
  if [ -n "$now" ] && [ "$now" != "$start" ] && git diff "$start" "$now" | grep -q '^+## .*from cloud'; then
    echo "coord_watch: TO_PC.md changed on $REMOTE/coord ($(git log -1 --format='%h %s' "$REMOTE/coord"))"
    git diff "$start" "$now" | sed -n 's/^+//p' | grep -v '^++' | head -120
    exit 0
  fi
done
