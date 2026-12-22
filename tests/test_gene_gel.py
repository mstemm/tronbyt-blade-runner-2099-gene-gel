"""Unit tests for gene_gel.star, run in a Starlark interpreter with stubbed Pixlet modules."""

import functools

import pytest

from starlark_env import EMPTY, Starlark, hex_to_rgb, rasterize

env = Starlark()

# display scale: 1 is a 64 x 32 matrix, 2 is 128 x 64
SCALES = [1, 2]


def const(name):
    return env.eval('load("gene_gel.star", "%s")\n%s' % (name, name))


FRAMES = const("FRAMES")
FADE = const("FADE")
LANES = const("LANES")
LANE_ROWS = const("LANE_ROWS")
STATES = const("STATES")
BASE = tuple(const("BASE"))
FRAME = const("FRAME")
FRAME_DIM = const("FRAME_DIM")
EDGE_PCT = const("EDGE_PCT")


class Layout:
    """Where things should be on a display of scale s."""

    def __init__(self, s):
        self.s = s
        self.width, self.height = 64 * s, 32 * s
        self.lane_rows = LANE_ROWS * s
        inner = 62 * s
        self.widths = [(i + 1) * inner // LANES - i * inner // LANES for i in range(LANES)]
        # (first column, drawn width) of each lane; the s columns after it are a gap
        self.lanes = [(s + sum(self.widths[:c]), self.widths[c] - s) for c in range(LANES)]
        self.lane_tops = [s, 17 * s]
        self.frame_rows = list(range(0, s)) + list(range(15 * s, 16 * s)) + list(range(31 * s, 32 * s))
        self.dim_rows = list(range(16 * s, 17 * s))
        self.lane_ys = [y for top in self.lane_tops for y in range(top, top + self.lane_rows)]


def is_cool(rgb):
    # every warm colour in the app has red >= green and red >= blue;
    # every blue / green / cyan / violet end has green or blue above red
    return rgb[1] > rgb[0] or rgb[2] > rgb[0]


def gen_lane(seed, cool, s=1):
    rows = env.eval(
        'load("gene_gel.star", "gen_lane")\nrng = [%d]\ngen_lane(rng, %d, %d)' % (seed, cool, s)
    )
    return [tuple(c) for c in rows]


@functools.lru_cache(maxsize=None)
def render_app(now=1_700_000_000, s=1, **config):
    """Run main(config) at a clock time on a display of scale s; returns (root, frames as pixel grids)."""
    root = Starlark(now=now, size=(64 * s, 32 * s)).call("main", dict(config))
    grids = [rasterize(f) for f in root["child"]["children"]]
    return root, grids


# ---- rnd -----------------------------------------------------------------


def test_rnd_is_the_documented_lcg():
    seq = env.eval(
        'load("gene_gel.star", "rnd")\nrng = [42]\n[(rnd(rng, 1000), rng[0]) for _ in range(20)]'
    )
    state = 42
    for value, new_state in seq:
        state = (state * 1103515245 + 12345) % 2147483648
        assert new_state == state
        assert value == (state // 65536) % 1000


@pytest.mark.parametrize("n", [1, 2, 7, 100, 256])
def test_rnd_stays_in_range_and_covers_it(n):
    values = env.eval(
        'load("gene_gel.star", "rnd")\nrng = [7]\n[rnd(rng, %d) for _ in range(5000)]' % n
    )
    assert set(values) == set(range(n))


def test_rnd_is_deterministic_for_a_seed():
    src = 'load("gene_gel.star", "rnd")\nrng = [%d]\n[rnd(rng, 100) for _ in range(10)]'
    assert env.eval(src % 5) == env.eval(src % 5)
    assert env.eval(src % 5) != env.eval(src % 6)


# ---- colour helpers --------------------------------------------------------


@pytest.mark.parametrize(
    "rgb, expected",
    [((0, 0, 0), "#000000"), ((255, 255, 255), "#ffffff"), ((255, 0, 16), "#ff0010"), ((1, 10, 171), "#010aab")],
)
def test_hexc(rgb, expected):
    assert env.call("hexc", rgb) == expected


def test_hex_table():
    table = const("HEX")
    assert len(table) == 256
    assert table == ["%02x" % i for i in range(256)]


@pytest.mark.parametrize(
    "rgb, pct, expected",
    [
        ((200, 100, 50), 100, (200, 100, 50)),
        ((200, 100, 50), 0, (0, 0, 0)),
        ((200, 100, 50), 50, (100, 50, 25)),
        ((255, 105, 22), 33, (84, 34, 7)),  # rounds down
    ],
)
def test_scale(rgb, pct, expected):
    assert tuple(env.call("scale", rgb, pct)) == expected


def test_blend_rows_endpoints_and_midpoint():
    a = [(0, 0, 0)] * LANE_ROWS
    b = [(200, 100, 50)] * LANE_ROWS
    assert [tuple(c) for c in env.call("blend_rows", a, b, 0)] == a
    assert [tuple(c) for c in env.call("blend_rows", a, b, 256)] == b
    assert [tuple(c) for c in env.call("blend_rows", a, b, 128)] == [(100, 50, 25)] * LANE_ROWS


# ---- lane generation -------------------------------------------------------


@pytest.mark.parametrize("s", SCALES)
@pytest.mark.parametrize("seed", range(50))
def test_gen_lane_shape_and_colours(seed, s):
    rows = gen_lane(seed, 55, s)
    assert len(rows) == LANE_ROWS * s
    for c in rows:
        assert len(c) == 3
        assert all(0 <= v <= 255 for v in c)
    # there is always a lit bar, and its centre (rows 5-9 at 1x) is lit
    lit = [i for i, c in enumerate(rows) if c != BASE]
    assert len(lit) >= 4 * s
    assert any(rows[i] != BASE for i in range(5 * s, 10 * s))


@pytest.mark.parametrize("s", SCALES)
def test_gen_lane_is_deterministic_for_a_seed(s):
    assert gen_lane(123, 55, s) == gen_lane(123, 55, s)
    assert gen_lane(123, 55, s) != gen_lane(124, 55, s)


@pytest.mark.parametrize("s", SCALES)
def test_gen_lane_without_cool_ends_is_all_warm(s):
    for seed in range(100):
        assert not any(is_cool(c) for c in gen_lane(seed, 0, s)), seed


@pytest.mark.parametrize("s", SCALES)
def test_gen_lane_with_cool_ends_shows_blue_or_green(s):
    lanes = [gen_lane(seed, 100, s) for seed in range(100)]
    assert sum(any(is_cool(c) for c in lane) for lane in lanes) > 50


def bands(rows):
    """Lengths of the runs of identical rows."""
    runs = [1]
    for a, b in zip(rows, rows[1:]):
        if a == b:
            runs[-1] += 1
        else:
            runs.append(1)
    return runs


def test_gen_lane_at_2x_has_finer_bands_than_upscaled_1x():
    # an upscaled 1x lane would only ever have bands of even height
    lanes = [gen_lane(seed, 55, 2) for seed in range(50)]
    odd = sum(1 for lane in lanes for b in bands(lane) if b % 2)
    assert odd > 100


# ---- lane timing -----------------------------------------------------------


def test_lane_view_before_first_switch_shows_last_look():
    ts = [10, 30, 55, 80]
    for f in range(10):
        assert tuple(env.call("lane_view", ts, f)) == (3, 0, 0)


def test_lane_view_fades_in_over_fade_frames():
    ts = [10, 30, 55, 80]
    fades = []
    for f in range(30, 30 + FADE):
        cur, prev, t = env.call("lane_view", ts, f)
        assert (cur, prev) == (1, 0)
        assert 0 < t < 256
        fades.append(t)
    assert fades == sorted(fades)
    assert tuple(env.call("lane_view", ts, 30 + FADE)) == (1, 0, 0)


def test_lane_view_first_switch_fades_from_last_look():
    cur, prev, t = env.call("lane_view", [10, 30, 55, 80], 10)
    assert (cur, prev) == (0, 3)
    assert t > 0


def test_lane_view_after_last_switch():
    assert tuple(env.call("lane_view", [10, 30, 55, 80], FRAMES - 1)) == (3, 0, 0)


# ---- lane widget -----------------------------------------------------------


@pytest.mark.parametrize("seed", range(10))
def test_lane_widget_draws_the_rows(seed):
    rows = gen_lane(seed, 55)
    widget = env.call("lane_widget", rows, 6)
    boxes = widget["children"]
    assert all(b["_kind"] == "Box" and b["width"] == 6 for b in boxes)
    # adjacent identical rows are merged into one box
    assert all(a["color"] != b["color"] for a, b in zip(boxes, boxes[1:]))
    grid = rasterize(widget)
    assert len(grid) == LANE_ROWS
    assert [hex_to_rgb(r[0]) for r in grid] == rows


@pytest.mark.parametrize("seed", range(10))
def test_lane_widget_at_2x_has_darker_edges(seed):
    rows = gen_lane(seed, 55, 2)
    grid = rasterize(env.call("lane_widget", rows, 14, 2))
    assert len(grid) == LANE_ROWS * 2
    assert all(len(r) == 14 for r in grid)
    for y, c in enumerate(rows):
        dim = tuple(v * EDGE_PCT // 100 for v in c)
        assert [hex_to_rgb(p) for p in grid[y]] == [dim] + [c] * 12 + [dim]


# ---- main ------------------------------------------------------------------


@pytest.mark.parametrize("s", SCALES)
def test_main_renders_full_animation(s):
    lay = Layout(s)
    root, grids = render_app(s=s)
    assert root["_kind"] == "Root"
    assert root["child"]["_kind"] == "Animation"
    assert len(grids) == FRAMES
    for g in grids:
        assert len(g) == lay.height
        assert all(len(row) == lay.width for row in g)


@pytest.mark.parametrize("s", SCALES)
def test_frame_layout(s):
    lay = Layout(s)
    _, grids = render_app(s=s)
    for g in grids:
        for x in list(range(s)) + list(range(lay.width - s, lay.width)):
            assert all(g[y][x] == FRAME for y in range(lay.height))
        for y in lay.frame_rows:
            assert all(c == FRAME for c in g[y][s:-s])
        for y in lay.dim_rows:
            assert all(c == FRAME_DIM for c in g[y][s:-s])


@pytest.mark.parametrize("s", SCALES)
def test_lanes_are_separated_by_black_gaps(s):
    lay = Layout(s)
    gap_cols = [x0 + w + k for x0, w in lay.lanes for k in range(s)]
    _, grids = render_app(s=s)
    for g in grids:
        for x in gap_cols:
            for y in lay.lane_ys:
                assert g[y][x] == EMPTY


@pytest.mark.parametrize("s", SCALES)
def test_lanes_fill_their_space(s):
    lay = Layout(s)
    _, grids = render_app(s=s)
    for g in grids:
        for x0, w in lay.lanes:
            for y in lay.lane_ys:
                assert EMPTY not in g[y][x0:x0 + w]


@pytest.mark.parametrize("s", SCALES)
def test_loop_is_seamless(s):
    _, grids = render_app(s=s)
    assert grids[0] == grids[-1]


@pytest.mark.parametrize("s", SCALES)
def test_every_lane_changes_during_the_loop(s):
    lay = Layout(s)
    _, grids = render_app(s=s)
    for x0, w in lay.lanes:
        for top in lay.lane_tops:
            looks = {
                tuple(tuple(g[y][x0:x0 + w]) for y in range(top, top + lay.lane_rows))
                for g in grids
            }
            # STATES looks, plus the in-between frames of each fade
            assert len(looks) >= STATES, (x0, top)


@pytest.mark.parametrize("s", SCALES)
def test_same_time_gives_same_wall_and_new_time_gives_new_wall(s):
    _, a = render_app(now=1_700_000_000, s=s)
    _, b = render_app(now=1_700_000_000, s=s)
    _, c = render_app(now=1_700_000_001, s=s)
    assert a == b
    assert a != c


@pytest.mark.parametrize("s", SCALES)
@pytest.mark.parametrize(
    "speed, delay", [("slow", 150), ("normal", 100), ("fast", 70), ("bogus", 100), (None, 100)]
)
def test_speed_sets_frame_delay(speed, delay, s):
    config = {} if speed is None else {"speed": speed}
    root, _ = render_app(s=s, **config)
    assert root["delay"] == delay


def cool_fraction(grids, lay):
    lit = cool = 0
    for g in grids:
        for y in lay.lane_ys:
            for x0, w in lay.lanes:
                for c in g[y][x0:x0 + w]:
                    rgb = hex_to_rgb(c)
                    if rgb != BASE:
                        lit += 1
                        cool += is_cool(rgb)
    return cool / lit


@pytest.mark.parametrize("s", SCALES)
def test_warm_colors_setting_has_fewer_cool_pixels(s):
    lay = Layout(s)
    show = sum(cool_fraction(render_app(now=t, s=s, colors="show")[1], lay) for t in range(5))
    warm = sum(cool_fraction(render_app(now=t, s=s, colors="warm")[1], lay) for t in range(5))
    assert warm < show / 2


# ---- schema ----------------------------------------------------------------


def test_schema_options_match_what_main_understands():
    s = env.call("get_schema")
    fields = {f["id"]: f for f in s["fields"]}
    assert set(fields) == {"speed", "colors"}
    for f in fields.values():
        assert f["_kind"] == "Dropdown"
        assert f["default"] in [o["value"] for o in f["options"]]
    assert [o["value"] for o in fields["speed"]["options"]] == ["slow", "normal", "fast"]
    assert [o["value"] for o in fields["colors"]["options"]] == ["show", "warm"]
