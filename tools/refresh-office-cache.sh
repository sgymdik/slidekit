#!/usr/bin/env bash
# Make PowerPoint/Excel re-read the SlideKit manifest and taskpane.
# Office keeps its own copy of the add-in catalog (Wef/MetaOS, AppCommands,
# AggregatedCache) and of the taskpane web cache (WebKit). After a version bump
# it often keeps showing the old ribbon until these are cleared.
# The app must be closed. Caches are moved (not deleted) to ~/.slidekit/cache-backup-<time>.
#
# Usage: tools/refresh-office-cache.sh [ppt|xl]
set -euo pipefail
APP="${1:-ppt}"
case "$APP" in
  ppt) BUNDLE=com.microsoft.Powerpoint; PROC="Microsoft PowerPoint" ;;
  xl)  BUNDLE=com.microsoft.Excel;      PROC="Microsoft Excel" ;;
  *) echo "usage: $0 [ppt|xl]" >&2; exit 2 ;;
esac
if pgrep -f "$PROC.app/Contents/MacOS/$PROC" >/dev/null; then
  echo "$PROC is running. Quit it with ⌘Q first." >&2; exit 1
fi
LIB="$HOME/Library/Containers/$BUNDLE/Data/Library"
WEF="$LIB/Application Support/Microsoft/Office/16.0/Wef"
BK="$HOME/.slidekit/cache-backup-$(date +%Y%m%d-%H%M%S)-$APP"
mkdir -p "$BK"
for d in "$WEF/MetaOS" "$WEF/AppCommands" "$WEF/AggregatedCache" "$LIB/WebKit" "$LIB/Caches/WebKit"; do
  [[ -e "$d" ]] && mv "$d" "$BK/$(echo "${d#"$LIB"/}" | tr '/ ' '__')"
done
echo "moved caches to $BK"
open -a "$PROC"
