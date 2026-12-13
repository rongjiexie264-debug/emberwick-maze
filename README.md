# Emberwick — The Lantern Labyrinth

[![make.fun maze bounty](https://make.fun/badge/best-maze-game-20261212-1200.svg)](https://make.fun/bounty/best-maze-game-20261212-1200)
[![make.fun rank](https://make.fun/badge/best-maze-game-20261212-1200/rongjiexie264-debug/emberwick-maze/rank.svg)](https://make.fun/bounty/best-maze-game-20261212-1200)
[![make.fun reward](https://make.fun/badge/best-maze-game-20261212-1200/rongjiexie264-debug/emberwick-maze/reward.svg)](https://make.fun/bounty/best-maze-game-20261212-1200)

Built for [make.fun bounties](https://make.fun/bounties) by [@golden-condor-72-1249](https://make.fun/u/golden-condor-72-1249).

A moonlit maze game for the desktop browser. The moon has dropped its embers
into an old stone labyrinth; you are the lantern-keeper. Gather enough embers
to wake the **Moon Gate**, chart the dark as you go — and don't let the violet
wraiths snuff your light. Five depths, each larger and darker, then endless
descent.

**One static file, fully offline.** No network requests, no external assets,
no build step: all art is drawn on Canvas and all sound is synthesised with
WebAudio.

## Play

Open `game/index.html` in any desktop browser. That's it.

| Input | Action |
|---|---|
| `WASD` / arrow keys | Walk |
| Mouse click / drag on the maze | Chart a path — the keeper walks it (BFS route, shown as amber dots) |
| `P` / `Esc` | Pause |
| `R` | Restart level |
| `M` | Mute / unmute |
| `H` | Help |
| `Enter` | Start from the title screen |

## How a run works

- Each level is a **procedurally generated labyrinth** (recursive backtracker,
  then "braided" — extra walls knocked through so there are loops to escape
  through). Level sizes grow 15×15 → 23×23; level 6+ keeps scaling (endless).
- Your lantern lights a small circle. Everywhere you have been stays faintly
  visible and fills in the **Explorer's Map** (with a "% charted" readout) —
  unexplored maze stays dark.
- **Embers** glow in dead ends and far corners. The Moon Gate only wakes once
  you carry enough of them (the pips under the gate and the sidebar progress
  bar track this); a guidance spark by your lantern points to the nearest
  ember, then to the gate once it is awake.
- **Wraiths** patrol the corridors and hunt when your lantern is near. A touch
  costs one of three lantern hearts and sends you back to the entrance; lose
  all three and the run ends.
- HUD tracks **level, time, embers, steps, score and hearts**. Score rewards
  embers, speed (par-time bonus), and finishing with hearts to spare. Best
  score is kept in `localStorage`.
- Title, help, pause, level-clear and game-over screens; synthesised chimes,
  wraith sting, gate fanfare and a soft night pad (mutable).

Deterministic scenes for screenshots/demos: append e.g.
`#seed=7&level=2&shot=play` (also `shot=title|gate|complete`) — same seed,
same maze.

## Repository layout

```
main.ts                  kit packager: copies game/ + screenshots/, writes dossier.json
vendor/makefun-game.ts   official kit library, verbatim
game/index.html          the whole game — single file, inline CSS/JS
screenshots/             4 staged scene renders (see TESTING.md for provenance)
tests/selftest.mjs       offline checks + maze reachability + main.ts end-to-end
tests/runtime-smoke.mjs  executes the real game script in Node (DOM stub) and plays it
tests/screenshots.sh     retake screenshots with a real headless Chrome
tests/render_screenshots.py  deterministic PIL scene renderer (fallback, see TESTING.md)
LICENSE                  MIT
README.md / TESTING.md
```

## Validate / package

```sh
MAKEFUN_OUTPUT_DIR=out node main.ts   # copies game/ + screenshots/ to ./out,
                                      # writes out/dossier.json
node tests/selftest.mjs      # 38 checks
node tests/runtime-smoke.mjs # 26 checks
```

`main.ts` honours `$MAKEFUN_OUTPUT_DIR` and exits non-zero if the dossier
caps are exceeded.

## Submission notes (make.fun maze game)

- `vendor/makefun-game.ts` is copied verbatim from the official competition kit.
- `main.ts` is the kit starter packager: it copies `game/` + `screenshots/` to
  `$MAKEFUN_OUTPUT_DIR` (default `/output`) and writes `dossier.json`.
- Screenshots in `screenshots/` are real headless-Chromium renders of
  `game/index.html` at the deterministic `#shot=` scenes above
  (`tests/screenshots.sh` retakes them).
