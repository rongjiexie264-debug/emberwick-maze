#!/usr/bin/env bash
# Real browser renders of game/index.html (headless Chromium, deterministic seeds).
# Usage: CHROME=/path/to/chrome bash tests/screenshots.sh
set -euo pipefail
cd "$(dirname "$0")/.."
CHROME="${CHROME:-/opt/meta-chromium/chrome}"
GAME="file://$PWD/game/index.html"
mkdir -p screenshots
shot() { # name, hash
  "$CHROME" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --window-size=1400,900 --force-device-scale-factor=1 \
    --virtual-time-budget=5000 \
    --screenshot="screenshots/$1" "$GAME#$2" 2>/dev/null
  echo "screenshots/$1"
}
shot 01-emberwick-title.png # then convert to .jpg q82 (256KiB cap)    "seed=7&level=1&shot=title"
shot 02-charting-the-dark.png  "seed=7&level=2&shot=play"
shot 03-the-moon-gate-wakes.png "seed=11&level=3&shot=gate"
shot 04-the-gate-remembers.png "seed=5&level=5&shot=complete"
ls -la screenshots/
