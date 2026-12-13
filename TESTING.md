# Testing — Emberwick

Environment: Node v24.22.1 (game + `main.ts` target Node 22, standard library
only), Python 3 + PIL 10.2.0 for scene renders. Date: 2026-12-13.

## Test commands

```sh
node tests/selftest.mjs       # 38 passed, 0 failed
node tests/runtime-smoke.mjs  # 26 passed, 0 failed
MAKEFUN_OUTPUT_DIR=out node main.ts  # kit packager, writes out/dossier.json
```

### What each suite actually verifies

- **selftest.mjs**
  - Offline/self-contained: no external `src`/`href`, no `http(s)` URLs
    anywhere in `game/index.html`, no `fetch`/XHR/WebSocket, no CSS
    `@import`/`url()`, exactly one inline `<script>` and `<style>`.
  - Key systems present in source (maze gen, BFS, minimap, HUD fields,
    WebAudio, localStorage, all overlay screens, keyboard + mouse wiring).
  - **Maze correctness**: the pure-logic block is extracted *verbatim* from
    the game file and run in Node — 280 mazes (sizes 15–27 × 40 seeds):
    border sealed, **every floor tile reachable** from the start, solution
    path to the farthest tile valid step-by-step, same seed → same maze,
    braided loops present in 280/280.
  - `main.ts` runs end to end: exit 0, `out/dossier.json` holds 4 screenshot
    images, game copied to `out/game/index.html`.
- **runtime-smoke.mjs** — executes the game's real `<script>` against a
  minimal DOM/Canvas stub and plays it: boot into a staged scene, 30 frames,
  WASD movement (moved 3.23 tiles, steps counted, never inside a wall),
  click-path following (distance to target 14.1 → 10.5 tiles), ember-complete
  gate → stepping through completes the level (score banked, best saved to
  localStorage), wraith touch at 1 heart → game over, pause/resume/help/
  title/Enter-start/mute/restart, then 120 more frames of wraith AI and
  particles without errors.
- **main.ts** — official kit packager (vendor/makefun-game.ts verbatim):
  copies game/ + screenshots/ to $MAKEFUN_OUTPUT_DIR, writes dossier.json
  under the scorer caps (each screenshot <= 256 KiB).

## Screenshots

`screenshots/*.jpg` are real headless-Chromium renders of `game/index.html`
(1400x900, deterministic `#seed=&level=&shot=` scenes via
`tests/screenshots.sh`), converted PNG -> JPEG quality 82 so each file is
under the 256 KiB dossier cap. Retaken 2026-12-13 for submission.
