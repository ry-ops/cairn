#!/bin/sh
# Render cover SVG(s) to PNG through macOS QuickLook (WebKit, the same engine
# as the Cairn app) so you can look at the result before installing it.
# Usage: preview.sh cover.svg [more.svg ...]   → prints the PNG path(s)
#
# Animated covers: QuickLook snapshots frame 0, which for a one-shot SMIL
# cover is the blank start. So we render a copy with the SMIL elements
# stripped (the same pattern as src/motion.ts), which is the final frame:
# by contract the element's own attributes are the finished art.
set -eu
[ $# -ge 1 ] || { echo "usage: $0 cover.svg [...]" >&2; exit 2; }
out="${TMPDIR:-/tmp}/cairn-cover-preview"
work="$out/still"
mkdir -p "$out" "$work"
for svg in "$@"; do
  [ -f "$svg" ] || { echo "no such file: $svg" >&2; exit 1; }
  still="$work/$(basename "$svg")"
  perl -0pe 's{<(animate|animateTransform|animateMotion|set)\b[^>]*?(?:/>|>[\s\S]*?</\1\s*>)}{}g' "$svg" > "$still"
  qlmanage -t -s 700 -o "$out" "$still" >/dev/null 2>&1 || { echo "render failed: $svg" >&2; exit 1; }
  echo "$out/$(basename "$svg").png"
done
