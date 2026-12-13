#!/usr/bin/env python3
"""Staged scene renders for Emberwick (PIL), used because this VM has no
usable headless Chromium (the bundled browser refuses direct startup and
downloading another was not approved).

These are NOT browser screenshots. They are deterministic re-renders of the
exact scenes the game stages for `#seed=..&level=..&shot=..`: the maze
generator, ember/wraith placement and staging below are faithful ports of
game/index.html (same seeds -> same mazes), and the layout/colours mirror
the game's CSS/Canvas art. Before submitting, retake real screenshots with
tests/screenshots.sh on a machine with Chrome.
"""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "screenshots")
os.makedirs(OUT, exist_ok=True)
W, H = 1400, 900
STAGE = 864                      # game's viewSize at 1400x900
SX, SY = 97, 18                  # stage origin (centred app row)
BX, BW = SX + STAGE + 18, 288    # sidebar

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF_I = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def F(path, size): return ImageFont.truetype(path, size)

# ---------- faithful ports of the game's pure logic ----------
def imul(a, b):
    r = (a & 0xFFFFFFFF) * (b & 0xFFFFFFFF) & 0xFFFFFFFF
    return r - 0x100000000 if r >= 0x80000000 else r

def mulberry32(a):
    state = [a & 0xFFFFFFFF]
    def rnd():
        state[0] = (state[0] + 0x6D2B79F5) & 0xFFFFFFFF
        a = state[0] - 0x100000000 if state[0] >= 0x80000000 else state[0]
        t = imul(a ^ ((a & 0xFFFFFFFF) >> 15), 1 | a)
        t = (t + imul(t ^ ((t & 0xFFFFFFFF) >> 7), 61 | t)) ^ t
        return ((t ^ ((t & 0xFFFFFFFF) >> 14)) & 0xFFFFFFFF) / 4294967296
    return rnd

def generate_maze(cols, rows, seed):
    rnd = mulberry32(seed)
    walls = [True] * (cols * rows)
    idx = lambda x, y: y * cols + x
    seen = {idx(1, 1)}; stack = [(1, 1)]; walls[idx(1, 1)] = False
    while stack:
        cx, cy = stack[-1]
        dirs = [(dx, dy) for dx, dy in [(2,0),(-2,0),(0,2),(0,-2)]
                if 0 < cx+dx < cols-1 and 0 < cy+dy < rows-1 and idx(cx+dx, cy+dy) not in seen]
        if not dirs:
            stack.pop(); continue
        dx, dy = dirs[int(rnd() * len(dirs))]
        walls[idx(cx+dx//2, cy+dy//2)] = False
        walls[idx(cx+dx, cy+dy)] = False
        seen.add(idx(cx+dx, cy+dy)); stack.append((cx+dx, cy+dy))
    loops = int(cols * rows * 0.045); guard = loops * 30
    while loops > 0 and guard > 0:
        guard -= 1
        x = 1 + int(rnd() * (cols - 2)); y = 1 + int(rnd() * (rows - 2))
        if not walls[idx(x, y)]: continue
        if (not walls[idx(x-1,y)] and not walls[idx(x+1,y)]) or \
           (not walls[idx(x,y-1)] and not walls[idx(x,y+1)]):
            walls[idx(x, y)] = False; loops -= 1
    return walls

def bfs_dist(walls, cols, rows, sx, sy):
    dist = [math.inf] * (cols * rows); dist[sy*cols+sx] = 0
    q = [(sx, sy)]; head = 0
    while head < len(q):
        cx, cy = q[head]; head += 1; d = dist[cy*cols+cx] + 1
        for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]:
            nx, ny = cx+dx, cy+dy
            if 0 <= nx < cols and 0 <= ny < rows and not walls[ny*cols+nx] \
               and dist[ny*cols+nx] == math.inf:
                dist[ny*cols+nx] = d; q.append((nx, ny))
    return dist

def bfs_path(walls, cols, rows, sx, sy, gx, gy):
    prev = [-2] * (cols * rows); prev[sy*cols+sx] = -1
    q = [(sx, sy)]; head = 0
    while head < len(q):
        cx, cy = q[head]; head += 1
        if (cx, cy) == (gx, gy): break
        for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]:
            nx, ny = cx+dx, cy+dy
            if 0 <= nx < cols and 0 <= ny < rows and not walls[ny*cols+nx] \
               and prev[ny*cols+nx] == -2:
                prev[ny*cols+nx] = cy*cols+cx; q.append((nx, ny))
    if prev[gy*cols+gx] == -2: return None
    path, at = [], gy*cols+gx
    while at != -1:
        path.append((at % cols, at // cols)); at = prev[at]
    return path[::-1]

LEVELS = [dict(size=15, embers=8, need=5, wraiths=1, name="The Outer Hedge"),
          dict(size=17, embers=9, need=6, wraiths=2, name="Mossbound Court"),
          dict(size=19, embers=10, need=7, wraiths=2, name="The Drowned Arcade"),
          dict(size=21, embers=12, need=8, wraiths=3, name="Wraith Hollow"),
          dict(size=23, embers=14, need=10, wraiths=3, name="The Moon Gate Deep")]

def setup(level, base_seed):
    cfg = LEVELS[level-1]; cols = rows = cfg["size"]
    seed = (base_seed + level * 7919) & 0xFFFFFFFF
    walls = generate_maze(cols, rows, seed)
    dist = bfs_dist(walls, cols, rows, 1, 1)
    exit_, best = (cols-2, rows-2), -1
    for y in range(1, rows-1):
        for x in range(1, cols-1):
            if walls[y*cols+x]: continue
            s = dist[y*cols+x] + (x+y) * 0.35
            if s > best: best, exit_ = s, (x, y)
    rnd = mulberry32(seed ^ 0x9E3779B9)
    cands = []
    for yy in range(1, rows-1):
        for xx in range(1, cols-1):
            if walls[yy*cols+xx] or dist[yy*cols+xx] < 6 or (xx, yy) == exit_: continue
            open_ = sum(1 for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]
                        if not walls[(yy+dy)*cols+(xx+dx)])
            cands.append(dict(x=xx, y=yy, dead=open_ == 1, far=dist[yy*cols+xx], r=rnd()))
    cands.sort(key=lambda c: -((1000 if c["dead"] else 0) + c["far"] + c["r"]*14))
    embers = []
    for cd in cands:
        if len(embers) >= cfg["embers"]: break
        if all(abs(e["x"]-cd["x"]) + abs(e["y"]-cd["y"]) >= 4 for e in embers):
            embers.append(dict(x=cd["x"], y=cd["y"], taken=False, phase=rnd()*6.28))
    far = [c for c in cands if c["far"] > cols * 0.9]
    wraiths = []
    for _ in range(cfg["wraiths"]):
        spot = far[int(rnd()*len(far))] if far else dict(x=cols-2, y=1)
        wraiths.append(dict(x=spot["x"]+0.5, y=spot["y"]+0.5, phase=rnd()*6.28))
    return dict(cfg=cfg, cols=cols, rows=rows, walls=walls, exit=exit_,
                embers=embers, wraiths=wraiths, level=level,
                player=dict(x=1.5, y=1.5, dirX=1, dirY=0),
                explored=[0]*(cols*rows), got=0, steps=0, time=0, hearts=3, score=0)

def explore(S, px, py, radius):
    for y in range(max(0, int(py-radius)), min(S["rows"]-1, math.ceil(py+radius))+1):
        for x in range(max(0, int(px-radius)), min(S["cols"]-1, math.ceil(px+radius))+1):
            if (x+0.5-px)**2 + (y+0.5-py)**2 <= radius*radius:
                S["explored"][y*S["cols"]+x] = 1

def stage(S, kind):
    path = bfs_path(S["walls"], S["cols"], S["rows"], 1, 1, S["exit"][0], S["exit"][1])
    if kind == "title":
        S["explored"] = [1] * len(S["explored"])
        at = path[int(len(path)*0.4)]
        S["player"].update(x=at[0]+0.5, y=at[1]+0.5)
        return S
    frac = 0.52 if kind == "play" else 0.94
    at = min(len(path)-2, int(len(path)*frac))
    for s in range(at+1):
        explore(S, path[s][0]+0.5, path[s][1]+0.5, 3.6)
    mid = path[int(at*0.5)]
    explore(S, mid[0]+0.5, mid[1]+0.5, 4.4)
    S["player"].update(x=path[at][0]+0.5, y=path[at][1]+0.5,
                       dirX=(path[at+1][0]-path[at][0]) or 1,
                       dirY=path[at+1][1]-path[at][1])
    want = max(1, S["cfg"]["need"]-2) if kind == "play" else S["cfg"]["need"]
    for i, e in enumerate(S["embers"]):
        if i < want: e["taken"] = True
    S["got"] = want; S["steps"] = at + 16
    S["time"] = 74 if kind == "play" else 138
    S["score"] = want*100 + (S["level"]-1)*900 + 250
    if kind == "play" and S["wraiths"]:
        wp = path[min(len(path)-1, at+7)]
        S["wraiths"][0].update(x=wp[0]+0.5, y=wp[1]+0.5)
        explore(S, wp[0]+0.5, wp[1]+0.5, 2.2)
    if kind == "complete":
        S["time"] = 142
    return S

# ---------- drawing helpers ----------
def hash2(x, y):
    h = math.sin(x*127.1 + y*311.7) * 43758.5453
    return h - math.floor(h)

def hsl(h, s, l):
    import colorsys
    r, g, b = colorsys.hls_to_rgb((h % 360)/360, l/100, s/100)
    return (int(r*255), int(g*255), int(b*255))

_glow_cache = {}
def glow(img, cx, cy, r, color, alpha):
    key = (int(r), color, alpha)
    if key not in _glow_cache:
        d = int(r*2)
        spr = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        px = spr.load()
        for yy in range(d):
            for xx in range(d):
                dist = math.hypot(xx-r, yy-r) / r
                if dist < 1:
                    px[xx, yy] = color + (int(alpha * (1-dist)**2),)
        _glow_cache[key] = spr
    spr = _glow_cache[key]
    img.alpha_composite(spr, (int(cx-r), int(cy-r)))

def rounded(d, box, rad, **kw):
    d.rounded_rectangle(box, radius=rad, **kw)

def text_c(d, cx, y, s, font, fill, spacing=0):
    if spacing:
        widths = [d.textlength(ch, font=font) for ch in s]
        total = sum(widths) + spacing * (len(s)-1)
        x = cx - total/2
        for ch, wch in zip(s, widths):
            d.text((x, y), ch, font=font, fill=fill)
            x += wch + spacing
        return
    w = d.textlength(s, font=font)
    d.text((cx - w/2, y), s, font=font, fill=fill)

def fmt_time(s): return f"{int(s)//60}:{int(s)%60:02d}"

# ---------- scene ----------
def render(S, kind):
    img = Image.new("RGBA", (W, H), (7, 19, 28, 255))
    glow(img, 250, -60, 620, (23, 58, 58), 130)
    glow(img, 1420, 980, 560, (42, 30, 63), 120)
    d = ImageDraw.Draw(img, "RGBA")
    cols, rows = S["cols"], S["rows"]
    TS = STAGE / cols
    def X(tx): return SX + tx * TS
    def Y(ty): return SY + ty * TS

    # stage frame shadow
    rounded(d, [SX-2, SY-2, SX+STAGE+2, SY+STAGE+2], 18, outline=(255, 196, 107, 70), width=2)

    # floor
    for y in range(rows):
        for x in range(cols):
            if S["walls"][y*cols+x]: continue
            base = hsl(196, 34, 12.5 if (x+y) % 2 == 0 else 10.2)
            d.rectangle([X(x), Y(y), X(x+1)+1, Y(y+1)+1], fill=base+(255,))
            h = hash2(x*3+1, y*5+2)
            d.ellipse([X(x+0.25+h*0.5)-2, Y(y+0.3+hash2(y, x)*0.4)-2,
                       X(x+0.25+h*0.5)+2, Y(y+0.3+hash2(y, x)*0.4)+2],
                      fill=(120, 200, 190, int(20+h*40)))
            if h > 0.86:
                d.ellipse([X(x+0.28), Y(y+0.28), X(x+0.72), Y(y+0.72)],
                          outline=(45, 212, 191, 30), width=2)
    # walls
    for y in range(rows):
        for x in range(cols):
            if not S["walls"][y*cols+x]: continue
            hh = hash2(x*7+3, y*11+1)
            top = hsl(224, 30, 24+hh*6); bot = hsl(228, 34, 15+hh*4)
            for i in range(int(TS)+1):
                c = tuple(int(top[k] + (bot[k]-top[k]) * i/TS) for k in range(3))
                d.line([X(x), Y(y)+i, X(x+1), Y(y)+i], fill=c+(255,))
            d.rectangle([X(x), Y(y), X(x+1), Y(y+1)], outline=(0, 0, 0, 70))
            if y+1 < rows and not S["walls"][(y+1)*cols+x]:
                d.rectangle([X(x), Y(y+1)-3, X(x+1), Y(y+1)], fill=(190, 220, 255, 55))
            if hh > 0.42:
                for m in range(3):
                    mh = hash2(x*13+m, y*17+m)
                    cx, cy = X(x+0.15+mh*0.7), Y(y+0.12+hash2(m, x+y)*0.75)
                    r = TS*(0.04+mh*0.06)
                    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=(74, 180, 120, int(16+mh*26)))
            if hh > 0.93:
                glow(img, X(x+0.72), Y(y+0.3), TS*0.18, (45, 212, 191), 90)
                d.ellipse([X(x+0.72)-2, Y(y+0.3)-2, X(x+0.72)+2, Y(y+0.3)+2],
                          fill=(45, 212, 191, 220))
    # entrance rune
    d.ellipse([X(1.14), Y(1.14), X(1.86), Y(1.86)], outline=(255, 196, 107, 140), width=2)

    gate_open = S["got"] >= S["cfg"]["need"]
    # Moon Gate
    ex, ey = X(S["exit"][0]+0.5), Y(S["exit"][1]+0.5)
    if gate_open: glow(img, ex, ey, TS*2.5, (165, 243, 252), 105)
    else: glow(img, ex, ey, TS*1.15, (120, 140, 180), 45)
    d = ImageDraw.Draw(img, "RGBA")
    w_, h_ = TS*0.40, TS*0.46
    arch = [(ex-w_, ey+h_), (ex-w_, ey-h_*0.25), (ex-w_*0.7, ey-h_*0.85), (ex, ey-h_),
            (ex+w_*0.7, ey-h_*0.85), (ex+w_, ey-h_*0.25), (ex+w_, ey+h_),
            (ex+w_*0.62, ey+h_), (ex+w_*0.62, ey-h_*0.1), (ex+w_*0.4, ey-h_*0.55),
            (ex, ey-h_*0.62), (ex-w_*0.4, ey-h_*0.55), (ex-w_*0.62, ey-h_*0.1),
            (ex-w_*0.62, ey+h_)]
    d.polygon(arch, fill=(39, 75, 92, 255) if gate_open else (28, 42, 56, 255),
              outline=(165, 243, 252, 235) if gate_open else (140, 160, 190, 150), width=2)
    portal = [(ex-w_*0.62, ey+h_), (ex-w_*0.62, ey-h_*0.1), (ex-w_*0.4, ey-h_*0.55),
              (ex, ey-h_*0.62), (ex+w_*0.4, ey-h_*0.55), (ex+w_*0.62, ey-h_*0.1),
              (ex+w_*0.62, ey+h_)]
    d.polygon(portal, fill=(150, 235, 245, 235) if gate_open else (22, 32, 48, 255))
    if gate_open:
        for i in range(6):
            yy = ey - h_*0.5 + i * h_*0.24
            d.line([ex-w_*0.5, yy, ex+w_*0.5, yy], fill=(255, 255, 255, 60), width=2)
    mr = TS*0.13
    d.ellipse([ex-mr, ey-h_*0.28-mr, ex+mr, ey-h_*0.28+mr],
              fill=(254, 249, 195, 255) if gate_open else (100, 116, 139, 255))
    d.ellipse([ex+TS*0.055-mr*0.85, ey-h_*0.33-mr*0.85, ex+TS*0.055+mr*0.85, ey-h_*0.33+mr*0.85],
              fill=(103, 232, 249, 220) if gate_open else (15, 23, 42, 235))
    if not gate_open:
        for i in range(S["cfg"]["need"]):
            px = ex + (i-(S["cfg"]["need"]-1)/2) * TS*0.17
            d.ellipse([px-3, ey+h_+TS*0.14-3, px+3, ey+h_+TS*0.14+3],
                      fill=(255, 184, 77, 255) if i < S["got"] else (100, 116, 139, 160))

    # embers
    for e in S["embers"]:
        if e["taken"]: continue
        cx, cy = X(e["x"]+0.5), Y(e["y"]+0.5)
        glow(img, cx, cy, TS*0.85, (255, 154, 61), 110)
    d = ImageDraw.Draw(img, "RGBA")
    for e in S["embers"]:
        if e["taken"]: continue
        cx, cy = X(e["x"]+0.5), Y(e["y"]+0.5)
        d.ellipse([cx-TS*0.24, cy-TS*0.24, cx+TS*0.24, cy+TS*0.24],
                  outline=(255, 196, 107, 130), width=2)
        d.ellipse([cx-TS*0.15, cy-TS*0.15, cx+TS*0.15, cy+TS*0.15], fill=(255, 154, 61, 255))
        d.ellipse([cx-TS*0.11, cy-TS*0.12, cx+TS*0.03, cy+TS*0.02], fill=(255, 233, 184, 255))

    # wraiths
    for wr in S["wraiths"]:
        glow(img, X(wr["x"]), Y(wr["y"]), TS*1.05, (168, 110, 240), 80)
    d = ImageDraw.Draw(img, "RGBA")
    for wr in S["wraiths"]:
        cx, cy, r = X(wr["x"]), Y(wr["y"]), TS*0.30
        pts = [(cx-r, cy+r*0.9), (cx-r*1.02, cy-r*0.5), (cx-r*0.55, cy-r*1.12),
               (cx, cy-r*1.25), (cx+r*0.55, cy-r*1.12), (cx+r*1.02, cy-r*0.5), (cx+r, cy+r*0.9)]
        for i in range(4):
            pts.append((cx+r-(i+0.5)*r/2, cy+r*1.3))
            pts.append((cx+r-(i+1)*r/2, cy+r*0.9))
        d.polygon(pts, fill=(150, 90, 225, 225))
        d.polygon([(cx-r*0.8, cy-r*0.2), (cx-r*0.5, cy-r*1.05), (cx, cy-r*1.18),
                   (cx+r*0.5, cy-r*1.05), (cx+r*0.8, cy-r*0.2), (cx+r*0.7, cy+r*0.4),
                   (cx-r*0.7, cy+r*0.4)], fill=(205, 170, 250, 200))
        for sgn in (-1, 1):
            exx = cx + sgn*r*0.34
            d.ellipse([exx-r*0.13, cy-r*0.48, exx+r*0.13, cy-r*0.08], fill=(30, 16, 51, 255))
            d.ellipse([exx-2, cy-r*0.38, exx+2, cy-r*0.30], fill=(253, 164, 175, 255))

    # player (lantern-keeper)
    p = S["player"]; px, py = X(p["x"]), Y(p["y"])
    glow(img, px, py, TS*1.5, (255, 178, 84), 80)
    d = ImageDraw.Draw(img, "RGBA")
    r = TS*0.30
    d.ellipse([px-TS*0.26, py+TS*0.20, px+TS*0.26, py+TS*0.40], fill=(0, 0, 0, 110))
    cloak = [(px-r*0.92, py+r*1.15), (px-r*1.0, py-r*0.4), (px, py-r*1.18),
             (px+r*1.0, py-r*0.4), (px+r*0.92, py+r*1.15), (px+r*0.45, py+r*0.92),
             (px, py+r*1.15), (px-r*0.45, py+r*0.92)]
    d.polygon(cloak, fill=(146, 64, 14, 255), outline=(255, 196, 107, 140), width=2)
    d.polygon([(px-r*0.7, py+r*0.5), (px-r*0.75, py-r*0.5), (px, py-r*1.05),
               (px+r*0.75, py-r*0.5), (px+r*0.7, py+r*0.5)], fill=(180, 83, 9, 255))
    d.ellipse([px-r*0.62, py-r*1.24, px+r*0.62, py-r*0.0], fill=(120, 53, 15, 255))
    fx = px + p["dirX"]*r*0.10
    d.ellipse([fx-r*0.40, py-r*0.96, fx+r*0.40, py-r*0.16], fill=(245, 215, 176, 255))
    for sgn in (-1, 1):
        d.ellipse([fx+sgn*r*0.15-2.2, py-r*0.66, fx+sgn*r*0.15+2.2, py-r*0.56],
                  fill=(59, 36, 16, 255))
    d.arc([fx-r*0.13, py-r*0.55, fx+r*0.13, py-r*0.30], 20, 160, fill=(120, 72, 32, 255), width=2)
    d.ellipse([px-r*0.52, py-r*0.28, px+r*0.52, py+r*0.12], fill=(15, 118, 110, 255))
    lx, ly = px + p["dirX"]*r*1.25, py + r*0.28 + p["dirY"]*r*0.55
    d.line([px+p["dirX"]*r*0.4, py+r*0.15, lx, ly-r*0.28], fill=(146, 64, 14, 255), width=max(3, int(r*0.3)))
    glow(img, lx, ly, r*2.1, (255, 196, 107), 150)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([lx-r*0.30, ly-r*0.38, lx+r*0.30, ly+r*0.38], fill=(63, 42, 18, 255),
                outline=(42, 26, 8, 255), width=2)
    d.rectangle([lx-r*0.20, ly-r*0.26, lx+r*0.20, ly+r*0.26], fill=(255, 217, 138, 255))
    d.ellipse([lx-r*0.13, ly-r*0.13, lx+r*0.13, ly+r*0.13], fill=(255, 247, 221, 255))

    # darkness: unexplored near-black, charted dim, lantern bright
    explored_mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(explored_mask)
    for y in range(rows):
        for x in range(cols):
            if S["explored"][y*cols+x]:
                md.ellipse([X(x-0.45), Y(y-0.45), X(x+1.45), Y(y+1.45)], fill=255)
    explored_mask = explored_mask.filter(ImageFilter.GaussianBlur(TS*0.35))
    light_mask = Image.new("L", (W, H), 0)
    ld = ImageDraw.Draw(light_mask)
    lr = TS*3.7
    ld.ellipse([px-lr, py-lr, px+lr, py+lr], fill=255)
    if gate_open:
        ld.ellipse([ex-TS*2.1, ey-TS*2.1, ex+TS*2.1, ey+TS*2.1], fill=230)
    light_mask = light_mask.filter(ImageFilter.GaussianBlur(TS*0.85))
    # alpha = 240 * (1 - 0.72*explored) * (1 - light)
    keep = ImageChops.multiply(
        explored_mask.point(lambda v: 255 - int(v*0.72)),
        light_mask.point(lambda v: 255 - v))
    alpha = keep.point(lambda v: int(v * 240 / 255))
    # confine darkness to the stage
    stage_box = Image.new("L", (W, H), 0)
    ImageDraw.Draw(stage_box).rounded_rectangle(
        [SX, SY, SX+STAGE, SY+STAGE], radius=18, fill=255)
    alpha = ImageChops.multiply(alpha, stage_box)
    dark = Image.new("RGBA", (W, H), (3, 7, 15, 255))
    dark.putalpha(alpha)
    img.alpha_composite(dark)
    glow(img, px, py, TS*3.4, (255, 170, 70), 36)

    # guidance spark
    d = ImageDraw.Draw(img, "RGBA")
    if kind in ("play", "gate"):
        if gate_open:
            tx, ty = S["exit"][0]+0.5, S["exit"][1]+0.5
        else:
            cand = [(math.hypot(e["x"]+0.5-p["x"], e["y"]+0.5-p["y"]), e)
                    for e in S["embers"] if not e["taken"]]
            e = min(cand, key=lambda c: c[0])[1]; tx, ty = e["x"]+0.5, e["y"]+0.5
        ang = math.atan2(ty-p["y"], tx-p["x"])
        sxp, syp = px+math.cos(ang)*TS*1.05, py+math.sin(ang)*TS*1.05
        tip = (sxp+math.cos(ang)*TS*0.16, syp+math.sin(ang)*TS*0.16)
        left = (sxp+math.cos(ang+2.5)*TS*0.13, syp+math.sin(ang+2.5)*TS*0.13)
        right = (sxp+math.cos(ang-2.5)*TS*0.13, syp+math.sin(ang-2.5)*TS*0.13)
        d.polygon([tip, left, right],
                  fill=(165, 243, 252, 245) if gate_open else (255, 196, 107, 240))

    draw_sidebar(img, S, kind)
    if kind == "title":
        draw_title_card(img)
    if kind == "complete":
        draw_complete_card(img, S)
    return img.convert("RGB")

def draw_sidebar(img, S, kind):
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0 = BX, SY
    rounded(d, [x0, y0, x0+BW, y0+STAGE], 18, fill=(13, 26, 32, 235),
            outline=(159, 180, 173, 55), width=1)
    ix = x0 + 18; iw = BW - 36
    y = y0 + 18
    d.text((ix, y), "EMBER", font=F(SERIF, 21), fill=(247, 236, 210, 255))
    w1 = d.textlength("EMBER", font=F(SERIF, 21))
    d.text((ix+w1, y), "WICK", font=F(SERIF, 21), fill=(255, 154, 61, 255))
    y += 30
    d.text((ix, y), "Gather embers. Wake the Moon Gate.", font=F(SANS, 12), fill=(159, 180, 173, 255))
    d.text((ix, y+17), "Outrun the wraiths in the dark.", font=F(SANS, 12), fill=(159, 180, 173, 255))
    y += 52
    need = S["cfg"]["need"]
    chips = [("LEVEL", f"{S['level']} / 5", (232, 227, 211)),
             ("TIME", fmt_time(S["time"]), (232, 227, 211)),
             ("EMBERS", f"{S['got']} / {need}", (255, 196, 107)),
             ("STEPS", str(S["steps"]), (232, 227, 211)),
             ("SCORE", str(S["score"]), (45, 212, 191)),
             ("LANTERN", "♥"*S["hearts"] + "♡"*(3-S["hearts"]), (255, 125, 107))]
    cw = (iw - 9) / 2
    for i, (label, val, color) in enumerate(chips):
        cx = ix + (i % 2) * (cw + 9); cy = y + (i // 2) * 62
        rounded(d, [cx, cy, cx+cw, cy+53], 12, fill=(22, 38, 44, 255),
                outline=(159, 180, 173, 50), width=1)
        d.text((cx+12, cy+8), label, font=F(SANS_B, 9), fill=(159, 180, 173, 255))
        d.text((cx+12, cy+22), val, font=F(SANS_B, 19), fill=color+(255,))
    y += 3*62 + 6
    # goal bar
    rounded(d, [ix, y, ix+iw, y+8], 4, fill=(32, 46, 52, 255))
    frac = min(1, S["got"]/need)
    if frac > 0:
        rounded(d, [ix, y, ix+iw*frac, y+8], 4, fill=(255, 154, 61, 255))
    y += 16
    goal = "The Moon Gate is awake — follow the pale light!" if S["got"] >= need \
        else f"Collect {need-S['got']} more embers to wake the Moon Gate."
    for line in wrap(d, goal, F(SANS, 11.5), iw):
        d.text((ix, y), line, font=F(SANS, 11.5), fill=(207, 224, 216, 255)); y += 16
    y += 14
    # minimap
    pct = round(sum(S["explored"]) / len(S["explored"]) * 100)
    box_h = 232 + 62
    rounded(d, [ix, y, ix+iw, y+box_h], 14, fill=(0, 0, 0, 90),
            outline=(159, 180, 173, 55), width=1)
    d.text((ix+12, y+10), "EXPLORER'S MAP", font=F(SANS_B, 9), fill=(159, 180, 173, 255))
    pct_s = f"{pct}% charted"
    d.text((ix+iw-12-d.textlength(pct_s, font=F(SANS_B, 10)), y+9), pct_s,
           font=F(SANS_B, 10), fill=(45, 212, 191, 255))
    mx, my, ms = ix + (iw-232)/2, y + 30, 232
    cell = ms / S["cols"]
    d.rectangle([mx, my, mx+ms, my+ms], fill=(5, 13, 19, 255))
    for yy in range(S["rows"]):
        for xx in range(S["cols"]):
            if not S["explored"][yy*S["cols"]+xx]: continue
            c = (51, 80, 107) if S["walls"][yy*S["cols"]+xx] else (20, 66, 74)
            d.rectangle([mx+xx*cell, my+yy*cell, mx+(xx+1)*cell+0.5, my+(yy+1)*cell+0.5],
                        fill=c+(255,))
    for e in S["embers"]:
        if e["taken"] or not S["explored"][e["y"]*S["cols"]+e["x"]]: continue
        cx, cy = mx+(e["x"]+0.5)*cell, my+(e["y"]+0.5)*cell
        d.ellipse([cx-cell*0.3, cy-cell*0.3, cx+cell*0.3, cy+cell*0.3], fill=(255, 154, 61, 255))
    if S["explored"][S["exit"][1]*S["cols"]+S["exit"][0]] or S["got"] >= need:
        cx, cy = mx+(S["exit"][0]+0.5)*cell, my+(S["exit"][1]+0.5)*cell
        glow(img, cx, cy, cell*1.4, (165, 243, 252), 120)
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([cx-cell*0.42, cy-cell*0.42, cx+cell*0.42, cy+cell*0.42], fill=(165, 243, 252, 255))
        d.ellipse([cx-cell*0.18, cy-cell*0.46, cx+cell*0.5, cy+cell*0.22], fill=(11, 37, 48, 255))
    for wr in S["wraiths"]:
        tx, ty = int(wr["x"]), int(wr["y"])
        if 0 <= tx < S["cols"] and 0 <= ty < S["rows"] and S["explored"][ty*S["cols"]+tx]:
            cx, cy = mx+wr["x"]*cell, my+wr["y"]*cell
            d.ellipse([cx-cell*0.34, cy-cell*0.34, cx+cell*0.34, cy+cell*0.34],
                      fill=(192, 132, 252, 255))
    px, py = mx+S["player"]["x"]*cell, my+S["player"]["y"]*cell
    d.ellipse([px-cell*0.62, py-cell*0.62, px+cell*0.62, py+cell*0.62],
              outline=(255, 196, 107, 200), width=2)
    d.ellipse([px-cell*0.38, py-cell*0.38, px+cell*0.38, py+cell*0.38], fill=(255, 196, 107, 255))
    ly = my + ms + 10
    legend = [("You", (255, 196, 107)), ("Ember", (255, 154, 61)),
              ("Moon Gate", (165, 243, 252)), ("Wraith", (192, 132, 252))]
    total = sum(d.textlength(t, font=F(SANS, 11)) + 22 for t, _ in legend) - 10
    lx = ix + (iw-total)/2
    for t, c in legend:
        d.ellipse([lx, ly+3, lx+8, ly+11], fill=c+(255,))
        d.text((lx+12, ly), t, font=F(SANS, 11), fill=(159, 180, 173, 255))
        lx += d.textlength(t, font=F(SANS, 11)) + 22
    y += box_h + 14
    bw = (iw - 24) / 4
    for i, label in enumerate(["Pause", "Restart", "Sound On", "Help"]):
        cx = ix + i*(bw+8)
        rounded(d, [cx, y, cx+bw, y+36], 10, fill=(22, 38, 44, 255),
                outline=(159, 180, 173, 80), width=1)
        text_c(d, cx+bw/2, y+12, label, F(SANS_B, 10), (232, 227, 211, 255))
    y += 54
    for line in ["WASD / Arrows walk  ·  Click / drag chart a path",
                 "P pause  ·  R restart  ·  M mute  ·  H help",
                 "Best score: —"]:
        d.text((ix, y), line, font=F(SANS, 11), fill=(159, 180, 173, 255))
        y += 19

def overlay_dim(img):
    dim = Image.new("RGBA", (W, H), (4, 9, 14, 150))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([SX, SY, SX+STAGE, SY+STAGE], radius=18, fill=255)
    dim.putalpha(ImageChops.multiply(dim.split()[3], mask))
    img.alpha_composite(dim)

def card(img, w, h):
    cx, cy = SX+STAGE/2, SY+STAGE/2
    d = ImageDraw.Draw(img, "RGBA")
    rounded(d, [cx-w/2, cy-h/2, cx+w/2, cy+h/2], 20, fill=(13, 27, 36, 248),
            outline=(255, 196, 107, 80), width=1)
    return cx, cy

def key_chips(d, cx, y, chips):
    widths = [d.textlength(c, font=F(SANS, 12)) + 20 for c in chips]
    total = sum(widths) + 7*(len(chips)-1)
    x = cx - total/2
    for c, wch in zip(chips, widths):
        rounded(d, [x, y, x+wch, y+28], 7, fill=(20, 34, 40, 255),
                outline=(159, 180, 173, 90), width=1)
        text_c(d, x+wch/2, y+7, c, F(SANS, 12), (207, 224, 216, 255))
        x += wch + 7

def wrap(d, s, font, max_w):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=font) > max_w and cur:
            lines.append(cur); cur = word
        else:
            cur = t
    if cur: lines.append(cur)
    return lines

def draw_crescent(d, cx, cy, r):
    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=(255, 196, 107, 255))
    d.ellipse([cx-r*0.25, cy-r*1.05, cx+r*1.35, cy+r*0.75], fill=(13, 27, 36, 255))

def draw_title_card(img):
    overlay_dim(img)
    cx, cy = card(img, 540, 500)
    d = ImageDraw.Draw(img, "RGBA")
    y = cy - 222
    glow(img, cx, y+22, 60, (255, 196, 107), 90)
    d = ImageDraw.Draw(img, "RGBA")
    draw_crescent(d, cx, y+20, 17)
    text_c(d, cx, y+48, "EMBERWICK", F(SERIF, 46), (247, 236, 210, 255), spacing=6)
    text_c(d, cx, y+112, "THE LANTERN LABYRINTH", F(SERIF_I, 14), (45, 212, 191, 255), spacing=3)
    story = ("The moon has dropped its embers into the old stone maze. You are the "
             "lantern-keeper: gather enough embers to wake the Moon Gate, chart the "
             "dark as you go — and do not let the violet wraiths snuff your light. "
             "Five depths await.")
    yy = y + 148
    for line in wrap(d, story, F(SANS, 15), 450):
        text_c(d, cx, yy, line, F(SANS, 15), (207, 224, 216, 255)); yy += 25
    key_chips(d, cx, yy+14, ["WASD / ←↑↓→ walk", "Click / drag chart a path"])
    key_chips(d, cx, yy+50, ["P pause", "R restart", "M mute", "H help"])
    by = yy + 104
    rounded(d, [cx-118, by, cx+118, by+50], 25, fill=(255, 164, 60, 255))
    text_c(d, cx, by+14, "Light the lantern", F(SANS_B, 17), (36, 21, 3, 255))

def draw_complete_card(img, S):
    overlay_dim(img)
    cx, cy = card(img, 560, 470)
    d = ImageDraw.Draw(img, "RGBA")
    y = cy - 205
    glow(img, cx, y+22, 60, (165, 243, 252), 80)
    d = ImageDraw.Draw(img, "RGBA")
    draw_crescent(d, cx, y+20, 17)
    text_c(d, cx, y+50, "THE GATE REMEMBERS YOU", F(SERIF, 27), (247, 236, 210, 255), spacing=2)
    text_c(d, cx, y+98, "THE MOON GATE DEEP", F(SERIF_I, 13), (45, 212, 191, 255), spacing=3)
    story = ("Five depths charted, every ember home. The moon hangs whole again — "
             "thanks to one small lantern.")
    yy = y + 130
    for line in wrap(d, story, F(SANS, 15), 460):
        text_c(d, cx, yy, line, F(SANS, 15), (207, 224, 216, 255)); yy += 25
    par = S["cols"]*9
    bonus = 500 + max(0, round((par-S["time"])*5)) + S["hearts"]*50
    stats = [(fmt_time(S["time"]), "TIME"), (str(S["steps"]), "STEPS"),
             (f"{S['got']} embers", "GATHERED"), (f"+{bonus}", "BONUS"),
             (str(S["score"]+bonus), "SCORE")]
    widths = [max(84, d.textlength(v, font=F(SANS_B, 20))+30) for v, _ in stats]
    total = sum(widths) + 10*(len(stats)-1)
    x = cx - total/2; sy = yy + 18
    for (v, label), wch in zip(stats, widths):
        rounded(d, [x, sy, x+wch, sy+64], 12, fill=(22, 38, 44, 255),
                outline=(159, 180, 173, 60), width=1)
        text_c(d, x+wch/2, sy+10, v, F(SANS_B, 20), (255, 196, 107, 255))
        text_c(d, x+wch/2, sy+40, label, F(SANS_B, 9), (159, 180, 173, 255))
        x += wch + 10
    by = sy + 88
    rounded(d, [cx-238, by, cx+62, by+50], 25, fill=(255, 164, 60, 255))
    text_c(d, cx-88, by+14, "Keep descending (endless)", F(SANS_B, 16), (36, 21, 3, 255))
    rounded(d, [cx+78, by, cx+198, by+50], 25, outline=(159, 180, 173, 140), width=1)
    text_c(d, cx+138, by+15, "New run", F(SANS_B, 15), (232, 227, 211, 255))

SCENES = [("01-emberwick-title.png", 1, 7, "title"),
          ("02-charting-the-dark.png", 2, 7, "play"),
          ("03-the-moon-gate-wakes.png", 3, 11, "gate"),
          ("04-the-gate-remembers.png", 5, 5, "complete")]
if __name__ == "__main__":
    for name, level, seed, kind in SCENES:
        S = stage(setup(level, seed), kind)
        img = render(S, kind)
        path = os.path.join(OUT, name)
        img.save(path, optimize=True)
        print(path, os.path.getsize(path), "bytes")
