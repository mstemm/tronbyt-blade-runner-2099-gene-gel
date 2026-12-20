# Gene Gel

Tronbyt app for a 64x32 matrix.

One cell of the "Genetic Computer Data Wall" animation: two stacked rows of 8 gel
lanes in a dim steel frame. Each lane is a vertical bar with a white-hot centre,
a red-orange body and blue or green ends, on black. Lanes fade to new random
patterns one at a time. 10 second seamless loop; a fresh pattern is drawn on
every render.

![Example View](./preview.gif)

## Settings

- Speed: Slow / Normal / Fast
- Colors: Like the show / Mostly warm

## Installation

On a Tronbyt server, open the web UI, add/upload an app, and choose `gene_gel.star`.
To install from the apps folder instead, copy this whole `gene_gel` folder into it.

`preview.gif` is a simulated preview, not a Pixlet render.

## Tests

The unit tests run `gene_gel.star` in a real Starlark interpreter
([starlark-pyo3](https://pypi.org/project/starlark-pyo3/)) with Pixlet's `render`,
`schema` and `time` modules stubbed out, then rasterize every frame to a 64x32 grid
and check it. A few more tests render the app with the real `pixlet` and check the
WebP; they are skipped if `pixlet` isn't on your PATH.

```sh
python3.11 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
pixlet check --skip-category .
```

Needs Python 3.11 or newer (your macOS `python3` may be older; Homebrew `python3.11` works). GitHub Actions runs `pixlet check` and the tests on every pull request.
