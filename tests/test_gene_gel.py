"""Unit tests for gene_gel.star, run in a Starlark interpreter with stubbed Pixlet modules."""

import functools

import pytest

from starlark_env import EMPTY, Starlark, hex_to_rgb, rasterize

WIDTH, HEIGHT = 64, 32

env = Starlark()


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


def is_cool(rgb):
    # every warm colour in the app has red >= green and red >= blue;
    # every blue / green / cyan / violet end has green or blue above red
    return rgb[1] > rgb[0] or rgb[2] > rgb[0]


def gen_lane(seed, cool):
    rows = env.eval(
        'load("gene_gel.star", "gen_lane")\nrng = [%d]\ngen_lane(rng, %d)' % (seed, cool)
    )
    return [tuple(c) for c in rows]


@functools.lru_cache(maxsize=None)
def render_app(now=1_700_000_000, **config):
    """Run main(config) at a given clock time; returns (root, frames as pixel grids)."""
    root = Starlark(now=now).call("main", dict(config))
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


@pytest.mark.parametrize("seed", range(50))
def test_gen_lane_shape_and_colours(seed):
    rows = gen_lane(seed, 55)
    assert len(rows) == LANE_ROWS
    for c in rows:
        assert len(c) == 3
        assert all(0 <= v <= 255 for v in c)
    # there is always a lit bar, and its centre (rows 5-9) is lit
    lit = [i for i, c in enumerate(rows) if c != BASE]
    assert len(lit) >= 4
    assert any(rows[i] != BASE for i in range(5, 10))


def test_gen_lane_is_deterministic_for_a_seed():
    assert gen_lane(123, 55) == gen_lane(123, 55)
    assert gen_lane(123, 55) != gen_lane(124, 55)


def test_gen_lane_without_cool_ends_is_all_warm():
    for seed in range(100):
        assert not any(is_cool(c) for c in gen_lane(seed, 0)), seed


def test_gen_lane_with_cool_ends_shows_blue_or_green():
    lanes = [gen_lane(seed, 100) for seed in range(100)]
    assert sum(any(is_cool(c) for c in lane) for lane in lanes) > 50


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


# ---- main ------------------------------------------------------------------


def test_main_renders_full_animation():
    root, grids = render_app()
    assert root["_kind"] == "Root"
    assert root["child"]["_kind"] == "Animation"
    assert len(grids) == FRAMES
    for g in grids:
        assert len(g) == HEIGHT
        assert all(len(row) == WIDTH for row in g)


def test_frame_layout():
    _, grids = render_app()
    for g in grids:
        assert all(g[y][0] == FRAME and g[y][WIDTH - 1] == FRAME for y in range(HEIGHT))
        for y in (0, 15, 31):
            assert all(c == FRAME for c in g[y][1:-1])
        assert all(c == FRAME_DIM for c in g[16][1:-1])


def test_lanes_are_separated_by_black_gaps():
    widths = [(i + 1) * 62 // LANES - i * 62 // LANES for i in range(LANES)]
    gap_cols = [1 + sum(widths[: i + 1]) - 1 for i in range(LANES)]
    _, grids = render_app()
    for g in grids:
        for x in gap_cols:
            for y in list(range(1, 15)) + list(range(17, 31)):
                assert g[y][x] == EMPTY


def test_loop_is_seamless():
    _, grids = render_app()
    assert grids[0] == grids[-1]


def test_every_lane_changes_during_the_loop():
    widths = [(i + 1) * 62 // LANES - i * 62 // LANES for i in range(LANES)]
    _, grids = render_app()
    for c in range(LANES):
        x0 = 1 + sum(widths[:c])
        for top in (1, 17):
            looks = {
                tuple(tuple(g[y][x0:x0 + widths[c] - 1]) for y in range(top, top + LANE_ROWS))
                for g in grids
            }
            # STATES looks, plus the in-between frames of each fade
            assert len(looks) >= STATES, (c, top)


def test_same_time_gives_same_wall_and_new_time_gives_new_wall():
    _, a = render_app(now=1_700_000_000)
    _, b = render_app(now=1_700_000_000)
    _, c = render_app(now=1_700_000_001)
    assert a == b
    assert a != c


@pytest.mark.parametrize(
    "speed, delay", [("slow", 150), ("normal", 100), ("fast", 70), ("bogus", 100), (None, 100)]
)
def test_speed_sets_frame_delay(speed, delay):
    config = {} if speed is None else {"speed": speed}
    root, _ = render_app(**config)
    assert root["delay"] == delay


def cool_fraction(grids):
    lit = cool = 0
    for g in grids:
        for row in g[1:15] + g[17:31]:
            for c in row[1:-1]:
                rgb = hex_to_rgb(c)
                if rgb != BASE:
                    lit += 1
                    cool += is_cool(rgb)
    return cool / lit


def test_warm_colors_setting_has_fewer_cool_pixels():
    show = sum(cool_fraction(render_app(now=t, colors="show")[1]) for t in range(5))
    warm = sum(cool_fraction(render_app(now=t, colors="warm")[1]) for t in range(5))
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
