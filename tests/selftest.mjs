// Emberwick self-tests — pure Node, no dependencies.
// Run: node tests/selftest.mjs
// 1) game/index.html is self-contained and offline (no external refs / network APIs)
// 2) key game systems exist in the source
// 3) the maze generator + BFS extracted verbatim from the game produce
//    fully reachable mazes (exit + every floor tile) across seeds and sizes
// 4) main.ts runs end to end and its validation report passes
import { readFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const html = readFileSync(join(root, 'game', 'index.html'), 'utf8');
let pass = 0, fail = 0;
function ok(name, cond, detail = '') {
  if (cond) { pass++; console.log(`  PASS  ${name}${detail ? ' (' + detail + ')' : ''}`); }
  else { fail++; console.log(`  FAIL  ${name}${detail ? ' (' + detail + ')' : ''}`); }
}

console.log('== offline / self-contained ==');
ok('no external src/href', !/(?:src|href)\s*=\s*["'](?:https?:)?\/\//i.test(html));
ok('no http(s) URLs at all', !/https?:\/\//i.test(html));
ok('no fetch/XHR/WebSocket', !/\bfetch\s*\(|XMLHttpRequest|WebSocket/.test(html));
ok('no external CSS import/url', !/@import|url\s*\(/i.test(html));
ok('single inline <script>', (html.match(/<script/g) || []).length === 1);
ok('single inline <style>', (html.match(/<style/g) || []).length === 1);

console.log('== key systems present ==');
for (const marker of [
  'generateMaze', 'bfsPath', 'bfsDist', 'drawMinimap', 'exploreAround',
  'hudTime', 'hudSteps', 'hudEmbers', 'hudScore', 'hudHearts',
  'AudioContext', 'localStorage', 'requestAnimationFrame',
  'titleScreen', 'pauseScreen', 'helpScreen', 'completeScreen', 'gameOverScreen',
  'setPathTo', 'drawGate', 'drawWraith', 'toggleMute', 'stageShot',
]) ok(`contains ${marker}`, html.includes(marker));
ok('keyboard WASD + arrows mapped', html.includes('KeyW') && html.includes('ArrowUp'));
ok('mouse click pathing wired', html.includes('mousedown') && html.includes('mousemove'));

console.log('== maze generation & reachability (code extracted from the game) ==');
const pure = html.match(/\/\*PURE-BEGIN\*\/([\s\S]*?)\/\*PURE-END\*\//);
ok('pure-logic block found in game source', !!pure);
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(pure[1] + '\nthis.generateMaze=generateMaze;this.bfsPath=bfsPath;this.bfsDist=bfsDist;', sandbox);
const { generateMaze, bfsPath, bfsDist } = sandbox;

let mazesChecked = 0, unreachable = 0, badPaths = 0, loopsSeen = 0;
for (const size of [15, 17, 19, 21, 23, 25, 27]) {
  for (let seed = 1; seed <= 40; seed++) {
    const walls = generateMaze(size, size, (seed * 7919 + size * 104729) >>> 0);
    mazesChecked++;
    // border fully walled, start open
    let borderOk = !walls[1 * size + 1];
    for (let i = 0; i < size; i++) {
      if (!walls[i] || !walls[(size - 1) * size + i] || !walls[i * size] || !walls[i * size + size - 1]) borderOk = false;
    }
    if (!borderOk) unreachable++;
    // every floor tile reachable from start
    const dist = bfsDist(walls, size, size, 1, 1);
    let floor = 0, reached = 0, far = [1, 1], farD = -1;
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      if (walls[y * size + x]) continue;
      floor++;
      if (dist[y * size + x] !== Infinity) reached++;
      if (dist[y * size + x] > farD) { farD = dist[y * size + x]; far = [x, y]; }
    }
    if (reached !== floor) unreachable++;
    // solution path to farthest tile: valid steps through floor only
    const path = bfsPath(walls, size, size, 1, 1, far[0], far[1]);
    if (!path || path.length !== farD + 1) badPaths++;
    else {
      for (let i = 0; i < path.length; i++) {
        const [x, y] = path[i];
        if (walls[y * size + x]) { badPaths++; break; }
        if (i > 0 && Math.abs(x - path[i - 1][0]) + Math.abs(y - path[i - 1][1]) !== 1) { badPaths++; break; }
      }
    }
    // braiding: floor count above a perfect maze's (cells + passages) implies loops
    const cells = ((size - 1) / 2) ** 2;
    if (floor > cells * 2 - 1) loopsSeen++;
    // determinism: same seed, same maze
    const again = generateMaze(size, size, (seed * 7919 + size * 104729) >>> 0);
    if (again.some((w, i) => w !== walls[i])) badPaths++;
  }
}
ok(`${mazesChecked} mazes: every floor tile reachable`, unreachable === 0, `${unreachable} bad`);
ok('solution paths valid & deterministic', badPaths === 0, `${badPaths} bad`);
ok('braided loops present (escape routes)', loopsSeen > mazesChecked * 0.9, `${loopsSeen}/${mazesChecked}`);

console.log('== main.ts end to end ==');
const outDir = join(root, 'out');
const stdout = execFileSync(process.execPath, [join(root, 'main.ts')],
  { encoding: 'utf8', env: { ...process.env, MAKEFUN_OUTPUT_DIR: outDir } });
console.log(stdout.split('\n').map(l => '  ' + l).join('\n'));
ok('main.ts exit 0 and dossier written', existsSync(join(outDir, 'dossier.json')));
const dossier = JSON.parse(readFileSync(join(outDir, 'dossier.json'), 'utf8'));
ok('dossier has 4 screenshot images', dossier.images?.length === 4, `${dossier.images?.length} images`);
ok('game copied to out/game/index.html', existsSync(join(outDir, 'game', 'index.html')));

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
