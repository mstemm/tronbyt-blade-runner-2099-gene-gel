"""Run gene_gel.star in a real Starlark interpreter, outside Pixlet.

Pixlet's `render`, `schema` and `time` modules are replaced by small stubs:
every widget constructor returns a dict of its keyword arguments plus a
"_kind" key, and `time.now().unix` and the `canvas` size return values the test
controls. This lets tests call any top-level function in the app and inspect
what it returns.
"""

import pathlib

import starlark as sl

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = "gene_gel.star"

_WIDGET = '''
def _widget(kind):
    def make(**kw):
        d = dict(kw)
        d["_kind"] = kind
        return d
    return make
'''

STUBS = {
    "render.star": _WIDGET + '''
render = struct(
    Root = _widget("Root"),
    Box = _widget("Box"),
    Row = _widget("Row"),
    Column = _widget("Column"),
    Animation = _widget("Animation"),
)
canvas = struct(
    width = lambda: _canvas()[0],
    height = lambda: _canvas()[1],
    is2x = lambda: _canvas()[0] >= 128,
)
''',
    "schema.star": _WIDGET + '''
schema = struct(
    Schema = _widget("Schema"),
    Dropdown = _widget("Dropdown"),
    Option = _widget("Option"),
)
''',
    "time.star": '''
time = struct(now = lambda: struct(unix = _unix()))
''',
}

_GLOBALS = sl.Globals.extended_by([sl.LibraryExtension.StructType])


def _dialect():
    d = sl.Dialect.extended()
    d.enable_load = True
    d.enable_top_level_stmt = True
    return d


class Starlark:
    """An interpreter session with gene_gel.star loadable, a fake clock and a fake display."""

    def __init__(self, now=1_700_000_000, size=(64, 32), app=None):
        self.now = now
        self.size = size
        self.app_src = app  # source to use instead of gene_gel.star
        self._frozen = {}

    def _module(self, name, src):
        m = sl.Module()
        m.add_callable("_unix", lambda: self.now)
        m.add_callable("_canvas", lambda: list(self.size))
        sl.eval(m, sl.parse(name, src, _dialect()), _GLOBALS, sl.FileLoader(self._load))
        return m

    def _load(self, name):
        if name not in self._frozen:
            if name in STUBS:
                src = STUBS[name]
            elif name == APP and self.app_src is not None:
                src = self.app_src
            else:
                src = (ROOT / name).read_text()
            self._frozen[name] = self._module(name, src).freeze()
        return self._frozen[name]

    def eval(self, src):
        """Evaluate Starlark source; returns the value of its last expression.

        `load("gene_gel.star", ...)` works inside src.
        """
        m = sl.Module()
        return sl.eval(m, sl.parse("test.star", src, _dialect()), _GLOBALS, sl.FileLoader(self._load))

    def call(self, fn, *args):
        """Call a top-level function of the app with Python arguments."""
        return self._load(APP).call(fn, *args)


EMPTY = "#000000"  # where no widget draws, the display stays black


def rasterize(widget):
    """Turn a stub Box/Row/Column tree into a grid: list of rows of "#rrggbb".

    Like Pixlet, a Column is as wide as its widest child and a Row as tall as
    its tallest; the space next to smaller children is left empty.
    """
    kind = widget["_kind"]
    if kind == "Box":
        return [[widget["color"]] * widget["width"] for _ in range(widget["height"])]
    parts = [rasterize(c) for c in widget["children"]]
    if kind == "Column":
        width = max(len(p[0]) for p in parts if p)
        return [row + [EMPTY] * (width - len(row)) for p in parts for row in p]
    if kind == "Row":
        height = max(len(p) for p in parts)
        widths = [len(p[0]) if p else 0 for p in parts]
        return [
            sum((p[y] if y < len(p) else [EMPTY] * w for p, w in zip(parts, widths)), [])
            for y in range(height)
        ]
    raise ValueError("cannot rasterize %s" % kind)


def hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
