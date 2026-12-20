"""
Applet: Gene Gel
Summary: One panel of a sci-fi DNA data wall
Description: A genetic-computer panel: 16 gel-electrophoresis lanes (two stacked rows of eight). Each lane is a vertical bar with a white-hot centre, red-orange body and blue or green ends on black, like the data wall in Blade Runner 2099. Lanes re-randomise one at a time. Built for a 64x32 matrix.
Author: Claude
"""

load("render.star", "render")
load("schema.star", "schema")
load("time.star", "time")

# ---- geometry (64 x 32 matrix) -------------------------------------------
# col 0 and col 63 are the frame; the 62 columns inside are shared by 8 lanes
# (each lane keeps its last column black as a gap).
# rows 0, 15, 16, 31 are frame lines; rows 1-14 and 17-30 hold the lanes.
LANES = 8
LANE_ROWS = 14
INNER_W = 62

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

def walk(rng, rows, start, step, cool, reach, dist0):
    # paint one half of a lane outward from the hot centre: red/orange body first,
    # then the end, which is often blue / green. Runs of 1-2 rows, now and then a dim gap.
    y = start
    dist = dist0
    for _ in range(LANE_ROWS):
        if y < 0 or y >= LANE_ROWS or dist > reach:
            break
        run = 1 + rnd(rng, 2)
        gap = 10
        if dist <= 3:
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
            if y < 0 or y >= LANE_ROWS or dist > reach:
                break
            rows[y] = col
            y += step
            dist += 1
        if rnd(rng, 100) < 32 and y >= 0 and y < LANE_ROWS:
            rows[y] = scale(col, gap)
            y += step
            dist += 1

def gen_lane(rng, cool):
    # one "look" for a lane: LANE_ROWS colours, top to bottom (a vertical bar)
    rows = [BASE] * LANE_ROWS
    c = 5 + rnd(rng, 4)  # row of the hot centre
    hh = 1 + rnd(rng, 2)
    if rnd(rng, 100) < 22:
        core = scale(AMBER, 90 + rnd(rng, 11))  # some lanes have no white-hot core
    else:
        core = scale(HOT_CORE[rnd(rng, len(HOT_CORE))], 92 + rnd(rng, 9))
    for k in range(hh):
        if c + k < LANE_ROWS:
            rows[c + k] = core

    # orange glow right around the hot centre
    if c - 1 >= 0:
        rows[c - 1] = scale(GLOW[rnd(rng, len(GLOW))], 85 + rnd(rng, 16))
    if c + hh < LANE_ROWS:
        rows[c + hh] = scale(GLOW[rnd(rng, len(GLOW))], 85 + rnd(rng, 16))
    up = 4 + rnd(rng, 4)
    down = 4 + rnd(rng, 4)
    walk(rng, rows, c - 2, -1, cool, up, 2)
    walk(rng, rows, c + hh + 1, 1, cool, down, 2)

    # a couple of extra bright spots further along the bar
    for _ in range(2):
        if rnd(rng, 100) < 55:
            r = rnd(rng, LANE_ROWS)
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
    for i in range(LANE_ROWS):
        ca = a[i]
        cb = b[i]
        out.append((
            (ca[0] * (256 - t) + cb[0] * t) // 256,
            (ca[1] * (256 - t) + cb[1] * t) // 256,
            (ca[2] * (256 - t) + cb[2] * t) // 256,
        ))
    return out

def lane_widget(rows, vw):
    # one box per run of identical rows
    kids = []
    start = 0
    n = len(rows)
    for i in range(1, n + 1):
        if i == n or rows[i] != rows[start]:
            kids.append(render.Box(width = vw, height = i - start, color = hexc(rows[start])))
            start = i
    return render.Column(children = kids)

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

    widths = []
    for i in range(LANES):
        widths.append((i + 1) * INNER_W // LANES - i * INNER_W // LANES)

    # every lane (8 top + 8 bottom) gets a few looks and the frames at which it switches
    slot = (FRAMES - 1) // STATES
    all_states = []
    all_ts = []
    for _ in range(2 * LANES):
        states = []
        ts = []
        for j in range(STATES):
            states.append(gen_lane(rng, cool))
            ts.append(j * slot + 1 + rnd(rng, slot - FADE - 1))
        all_states.append(states)
        all_ts.append(ts)

    edge = render.Box(width = 1, height = 32, color = FRAME)
    lines = []
    dims = []
    for c in range(LANES):
        lines.append(render.Box(width = widths[c], height = 1, color = FRAME))
        dims.append(render.Box(width = widths[c], height = 1, color = FRAME_DIM))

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
                        cache[key] = lane_widget(all_states[lane][cur], widths[c] - 1)
                    col.append(cache[key])
                else:
                    col.append(lane_widget(blend_rows(all_states[lane][prev], all_states[lane][cur], t), widths[c] - 1))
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
