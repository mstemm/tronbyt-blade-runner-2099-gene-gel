"""
Applet: Gene Gel
Summary: One panel of a sci-fi DNA data wall
Description: A genetic-computer panel: 16 gel-electrophoresis lanes (two stacked rows of eight). Each lane is a vertical bar with a white-hot centre, red-orange body and blue or green ends on black, like the data wall in Blade Runner 2099. Lanes re-randomise one at a time. Built for 64x32 matrices, and drawn at full resolution on 128x64.
Author: Claude
"""

load("render.star", "canvas", "render")
load("schema.star", "schema")
load("time.star", "time")

# ---- geometry ----------------------------------------------------------------
# On a 64 x 32 matrix: col 0 and col 63 are the frame; the 62 columns inside are
# shared by 8 lanes (each lane keeps its last column black as a gap).
# Rows 0, 15, 16, 31 are frame lines; rows 1-14 and 17-30 hold the lanes.
# On a 128 x 64 matrix every frame line and gap is 2 pixels and each lane is
# 28 rows tall, so the bands inside a lane come out finer.
LANES = 8
LANE_ROWS = 14  # rows per lane on 64 x 32
INNER_W = 62  # columns inside the frame on 64 x 32

# ---- animation timing ------------------------------------------------------
FRAMES = 100  # frames per loop (seamless)
STATES = 4  # how many different looks each lane cycles through per loop
FADE = 3  # frames a lane takes to fade into its next look

# ---- colours ---------------------------------------------------------------
FRAME = "#2e4254"  # dim steel blue frame
FRAME_DIM = "#162029"
BASE = (6, 2, 3)  # black

RED = (225, 52, 26)
RED_DEEP = (185, 36, 20)
ORANGE = (255, 105, 22)
AMBER = (255, 160, 35)
YELLOW = (255, 215, 70)
HOT = (255, 238, 190)
WHITE = (255, 250, 232)
BLUE = (30, 90, 255)
CYAN = (30, 170, 230)
GREEN = (40, 175, 75)
VIOLET = (130, 60, 220)

HOT_CORE = [WHITE, WHITE, HOT, YELLOW]
BODY = [RED, RED, RED, RED_DEEP, RED_DEEP, ORANGE, AMBER]
SPOT = [HOT, YELLOW, AMBER, WHITE]
GLOW = [AMBER, ORANGE, ORANGE]
COOL_END = [BLUE, BLUE, BLUE, GREEN, GREEN, CYAN, VIOLET]

EDGE_PCT = 60  # brightness of a lane's outer columns at 2x

DIGITS = "0123456789abcdef"
HEX = [DIGITS[i // 16] + DIGITS[i % 16] for i in range(256)]

# ---- helpers ---------------------------------------------------------------
def rnd(rng, n):
    # tiny LCG; rng is a one-item list holding the state. Returns 0..n-1
    s = (rng[0] * 1103515245 + 12345) % 2147483648
    rng[0] = s
    return (s // 65536) % n

def hexc(c):
    return "#" + HEX[c[0]] + HEX[c[1]] + HEX[c[2]]

def scale(c, pct):
    return (c[0] * pct // 100, c[1] * pct // 100, c[2] * pct // 100)

def walk(rng, rows, start, step, cool, reach, dist0, s):
    # paint one half of a lane outward from the hot centre: red/orange body first,
    # then the end, which is often blue / green. Runs of 1-2 rows (1-4 at 2x),
    # now and then a dim one-row gap.
    n = len(rows)
    y = start
    dist = dist0
    for _ in range(n):
        if y < 0 or y >= n or dist > reach:
            break
        run = 1 + rnd(rng, 2 * s)
        gap = 10
        if dist <= 3 * s:
            col = scale(BODY[rnd(rng, len(BODY))], 62 + rnd(rng, 35))
            gap = 30
        elif rnd(rng, 100) < cool:
            col = scale(COOL_END[rnd(rng, len(COOL_END))], 70 + rnd(rng, 31))
        else:
            base = RED_DEEP
            if rnd(rng, 2) == 0:
                base = ORANGE
            col = scale(base, 40 + rnd(rng, 26))
        for _ in range(run):
            if y < 0 or y >= n or dist > reach:
                break
            rows[y] = col
            y += step
            dist += 1
        if rnd(rng, 100) < 32 and y >= 0 and y < n:
            rows[y] = scale(col, gap)
            y += step
            dist += 1

def gen_lane(rng, cool, s = 1):
    # one "look" for a lane: LANE_ROWS * s colours, top to bottom (a vertical bar).
    # s is the display scale: 1 on 64 x 32, 2 on 128 x 64.
    n = LANE_ROWS * s
    rows = [BASE] * n
    c = 5 * s + rnd(rng, 4 * s)  # row of the hot centre
    hh = s + rnd(rng, 2 * s)
    if rnd(rng, 100) < 22:
        core = scale(AMBER, 90 + rnd(rng, 11))  # some lanes have no white-hot core
    else:
        core = scale(HOT_CORE[rnd(rng, len(HOT_CORE))], 92 + rnd(rng, 9))
    for k in range(hh):
        if c + k < n:
            rows[c + k] = core

    # orange glow right around the hot centre
    glow = scale(GLOW[rnd(rng, len(GLOW))], 85 + rnd(rng, 16))
    for k in range(1, s + 1):
        if c - k >= 0:
            rows[c - k] = glow
    glow = scale(GLOW[rnd(rng, len(GLOW))], 85 + rnd(rng, 16))
    for k in range(s):
        if c + hh + k < n:
            rows[c + hh + k] = glow
    up = (4 + rnd(rng, 4)) * s
    down = (4 + rnd(rng, 4)) * s
    walk(rng, rows, c - s - 1, -1, cool, up, s + 1, s)
    walk(rng, rows, c + hh + s, 1, cool, down, s + 1, s)

    # a couple of extra bright spots further along the bar
    for _ in range(2):
        if rnd(rng, 100) < 55:
            r = rnd(rng, n)
            if rows[r] != BASE:
                rows[r] = scale(SPOT[rnd(rng, len(SPOT))], 85 + rnd(rng, 16))
    return rows

def lane_view(ts, f):
    # (current look, previous look, fade 1..255). Fade 0 means the lane is showing the current look.
    k = len(ts)
    j = -1
    for i in range(k):
        if f >= ts[i]:
            j = i
    if j == -1:
        return (k - 1, 0, 0)
    d = f - ts[j]
    if d >= FADE:
        return (j, 0, 0)
    return (j, (j - 1) % k, (d + 1) * 256 // (FADE + 1))

def blend_rows(a, b, t):
    out = []
    for i in range(len(a)):
        ca = a[i]
        cb = b[i]
        out.append((
            (ca[0] * (256 - t) + cb[0] * t) // 256,
            (ca[1] * (256 - t) + cb[1] * t) // 256,
            (ca[2] * (256 - t) + cb[2] * t) // 256,
        ))
    return out

def strip(rows, vw):
    # one box per run of identical rows
    kids = []
    start = 0
    n = len(rows)
    for i in range(1, n + 1):
        if i == n or rows[i] != rows[start]:
            kids.append(render.Box(width = vw, height = i - start, color = hexc(rows[start])))
            start = i
    return render.Column(children = kids)

def lane_widget(rows, vw, s = 1):
    # a lane vw pixels wide. At 2x and up its outer columns are a little darker,
    # so the lane reads as a glowing tube.
    if s == 1 or vw < 3:
        return strip(rows, vw)
    edge = strip([scale(c, EDGE_PCT) for c in rows], 1)
    return render.Row(children = [edge, strip(rows, vw - 2), edge])

# ---- app -------------------------------------------------------------------
def main(config):
    speed = config.get("speed", "normal")
    delay = {"slow": 150, "normal": 100, "fast": 70}.get(speed, 100)
    cool = 55  # how often a lane end is blue / green / cyan, like the show
    if config.get("colors", "show") == "warm":
        cool = 12

    # a fresh random wall every time the app is rendered
    rng = [time.now().unix % 2147483647]
    for _ in range(8):
        rnd(rng, 2)

    # 1 on a 64 x 32 matrix, 2 on 128 x 64: every line, gap and lane row is s pixels
    s = max(1, min(canvas.width() // 64, canvas.height() // 32))
    inner_w = INNER_W * s
    widths = []
    for i in range(LANES):
        widths.append((i + 1) * inner_w // LANES - i * inner_w // LANES)

    # every lane (8 top + 8 bottom) gets a few looks and the frames at which it switches
    slot = (FRAMES - 1) // STATES
    all_states = []
    all_ts = []
    for _ in range(2 * LANES):
        states = []
        ts = []
        for j in range(STATES):
            states.append(gen_lane(rng, cool, s))
            ts.append(j * slot + 1 + rnd(rng, slot - FADE - 1))
        all_states.append(states)
        all_ts.append(ts)

    edge = render.Box(width = s, height = 32 * s, color = FRAME)
    lines = []
    dims = []
    for c in range(LANES):
        lines.append(render.Box(width = widths[c], height = s, color = FRAME))
        dims.append(render.Box(width = widths[c], height = s, color = FRAME_DIM))

    cache = {}
    frames = []
    for f in range(FRAMES):
        kids = [edge]
        for c in range(LANES):
            col = [lines[c]]
            for panel in range(2):
                lane = panel * LANES + c
                cur, prev, t = lane_view(all_ts[lane], f)
                if t == 0:
                    key = lane * STATES + cur
                    if key not in cache:
                        cache[key] = lane_widget(all_states[lane][cur], widths[c] - s, s)
                    col.append(cache[key])
                else:
                    col.append(lane_widget(blend_rows(all_states[lane][prev], all_states[lane][cur], t), widths[c] - s, s))
                if panel == 0:
                    col.append(lines[c])
                    col.append(dims[c])
            col.append(lines[c])
            kids.append(render.Column(children = col))
        kids.append(edge)
        frames.append(render.Row(children = kids))

    return render.Root(
        delay = delay,
        child = render.Animation(children = frames),
    )

def get_schema():
    return schema.Schema(
        version = "1",
        fields = [
            schema.Dropdown(
                id = "speed",
                name = "Speed",
                desc = "How quickly the lanes flicker.",
                icon = "gauge",
                default = "normal",
                options = [
                    schema.Option(display = "Slow", value = "slow"),
                    schema.Option(display = "Normal", value = "normal"),
                    schema.Option(display = "Fast", value = "fast"),
                ],
            ),
            schema.Dropdown(
                id = "colors",
                name = "Colors",
                desc = "Like the show, with blue and green ends, or mostly warm orange and red.",
                icon = "palette",
                default = "show",
                options = [
                    schema.Option(display = "Like the show", value = "show"),
                    schema.Option(display = "Mostly warm", value = "warm"),
                ],
            ),
        ],
    )
