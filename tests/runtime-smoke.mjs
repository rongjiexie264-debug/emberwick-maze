// Runtime smoke test: executes the game's real <script> in Node against a
// minimal DOM/Canvas stub, then plays it — boot staging, keyboard movement,
// click pathing, ember collection, gate completion, wraith game-over,
// pause/help/title overlays. Catches runtime errors a syntax check cannot.
// Run: node tests/runtime-smoke.mjs
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const html = readFileSync(join(root, 'game', 'index.html'), 'utf8');
const js = html.match(/<script>([\s\S]*)<\/script>/)[1];

let pass = 0, fail = 0;
function ok(name, cond, detail = '') {
  if (cond) { pass++; console.log(`  PASS  ${name}${detail ? ' (' + detail + ')' : ''}`); }
  else { fail++; console.log(`  FAIL  ${name}${detail ? ' (' + detail + ')' : ''}`); }
}

/* ---- DOM / Canvas stubs ---- */
function makeCtx() {
  const grad = { addColorStop() {} };
  return new Proxy({}, {
    get(t, p) {
      if (p === 'createLinearGradient' || p === 'createRadialGradient') return () => grad;
      if (p === 'measureText') return () => ({ width: 10 });
      if (typeof p === 'string' && !(p in t)) return () => {};
      return t[p];
    },
    set(t, p, v) { t[p] = v; return true; },
  });
}
function makeEl(id) {
  const el = {
    id, style: {}, children: [], width: 300, height: 300,
    textContent: '', innerHTML: '', _listeners: {},
    classList: { _s: new Set(), add(c) { this._s.add(c); }, remove(c) { this._s.delete(c); },
                 contains(c) { return this._s.has(c); } },
    addEventListener(type, fn) { (this._listeners[type] ??= []).push(fn); },
    getContext() { return makeCtx(); },
    getBoundingClientRect() { return { left: 0, top: 0, width: 760, height: 760 }; },
  };
  return el;
}
const elements = {};
const winListeners = {};
let rafCb = null;
const store = {};
const sandbox = {
  console, Math, JSON, Set, Int32Array, Uint8Array, Infinity, performance,
  setTimeout, clearTimeout,
  location: { hash: '#seed=7&level=2&shot=play' },
  localStorage: {
    getItem: k => store[k] ?? null,
    setItem: (k, v) => { store[k] = String(v); },
  },
  document: {
    getElementById: id => (elements[id] ??= makeEl(id)),
    createElement: () => makeEl('canvas'),
  },
  requestAnimationFrame: cb => { rafCb = cb; },
};
sandbox.window = sandbox;
sandbox.innerWidth = 1400; sandbox.innerHeight = 900; sandbox.devicePixelRatio = 1;
sandbox.addEventListener = (type, fn) => { (winListeners[type] ??= []).push(fn); };
vm.createContext(sandbox);
vm.runInContext(js, sandbox);

const S = () => sandbox.S, run = () => sandbox.run;
let clock = performance.now();
function frames(n, stepMs = 16.7) {
  for (let i = 0; i < n; i++) { clock += stepMs; const cb = rafCb; rafCb = null; cb(clock); }
}
function key(code, type = 'keydown') {
  for (const fn of winListeners[type] || []) fn({ code, preventDefault() {} });
}

console.log('== boot & staged scene ==');
ok('boots into staged play scene', run().state === 'playing');
ok('level 2 maze built', S().level === 2 && S().cols === 17);
ok('exploration pre-charted', S().exploredCount > 60, `${S().exploredCount} tiles`);
ok('embers partially gathered', S().got === S().cfg.need - 2, `${S().got}/${S().cfg.need}`);
frames(30);
ok('30 frames render without error', true);
ok('timer runs', S().time > 74, S().time.toFixed(2) + 's');

console.log('== keyboard movement ==');
const px0 = S().player.x, py0 = S().player.y, steps0 = S().steps;
key('KeyD'); frames(45); key('KeyD', 'keyup');
ok('keeper moves with WASD', Math.hypot(S().player.x - px0, S().player.y - py0) > 0.3,
   `moved ${Math.hypot(S().player.x - px0, S().player.y - py0).toFixed(2)} tiles`);
ok('steps counted', S().steps > steps0, `${steps0} -> ${S().steps}`);
ok('player never inside a wall', !sandbox.tileAt(S().player.x, S().player.y));

console.log('== click pathing ==');
const path = sandbox.bfsPath(S().walls, S().cols, S().rows,
  Math.floor(S().player.x), Math.floor(S().player.y), S().exit.x, S().exit.y);
const mid = path[Math.floor(path.length / 2)];
ok('setPathTo charts a route', sandbox.setPathTo(mid[0], mid[1]) === true);
const d0 = Math.hypot(S().player.x - (mid[0] + 0.5), S().player.y - (mid[1] + 0.5));
frames(90);
const d1 = Math.hypot(S().player.x - (mid[0] + 0.5), S().player.y - (mid[1] + 0.5));
ok('keeper follows the charted path', d1 < d0 - 1, `${d0.toFixed(1)} -> ${d1.toFixed(1)} tiles away`);

console.log('== embers, gate, completion ==');
sandbox.stageShot('gate');
ok('gate scene: embers complete', S().got === S().cfg.need && sandbox.gateOpen());
frames(10);
S().player.x = S().exit.x + 0.5; S().player.y = S().exit.y + 0.5;
frames(3);
ok('stepping through awake gate completes level', run().state === 'complete');
ok('score banked + best saved', run().score > 0 && !!store['emberwick-best'],
   `score ${run().score}`);
ok('complete overlay shown', elements.overlay.innerHTML.includes('LEVEL'));

console.log('== wraiths & game over ==');
sandbox.startRun();
ok('new run resets to level 1', run().state === 'playing' && S().level === 1 && S().hearts === 3);
S().hearts = 1; S().player.invuln = 0;
S().wraiths[0].x = S().player.x; S().wraiths[0].y = S().player.y;
frames(3);
ok('wraith touch at 1 heart ends the run', run().state === 'over');
ok('game-over overlay shown', elements.overlay.innerHTML.includes('LIGHT GOES OUT'));

console.log('== overlays & controls ==');
sandbox.startRun();
key('KeyP');
ok('P pauses', run().state === 'paused' && elements.overlay.innerHTML.includes('PAUSED'));
key('KeyP');
ok('P resumes', run().state === 'playing');
key('KeyH');
ok('H opens help', run().state === 'help' && elements.overlay.innerHTML.includes('HOW TO PLAY'));
sandbox.titleScreen();
ok('title screen renders', run().state === 'title' && elements.overlay.innerHTML.includes('EMBERWICK'));
key('Enter');
ok('Enter starts from title', run().state === 'playing');
sandbox.toggleMute();
ok('mute toggles', run().muted === true && elements.btnMute.textContent === 'Sound Off');
sandbox.toggleMute();
key('KeyR');
ok('R restarts level', run().state === 'playing' && S().time < 1 && S().got === 0);
frames(120);
ok('120 more frames (wraith AI, particles) without error', true);

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
