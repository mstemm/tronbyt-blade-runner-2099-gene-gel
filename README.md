# Gene Gel

Tronbyt app for a 64x32 matrix, drawn at full resolution on 128x64 (2x) displays.

One cell of the "Genetic Computer Data Wall" animation: two stacked rows of 8 gel
lanes in a dim steel frame. Each lane is a vertical bar with a white-hot centre,
a red-orange body and blue or green ends, on black. Lanes fade to new random
patterns one at a time. 10 second seamless loop; a fresh pattern is drawn on
every render.

On a 128x64 display the app draws at full resolution rather than being scaled up:
the frame lines and gaps are twice as thick, each lane is 28 rows tall with finer
bands, and its outer columns are a little darker so it reads as a glowing tube.
The manifest sets `supports2x: true` for this, so install the whole folder (or
render it with `pixlet render . --2x`) rather than the `.star` file on its own.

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

## Releasing

Push a version tag, for example:

```sh
git tag v1.0.0
git push origin v1.0.0
```

The release workflow runs the same checks and tests as pull requests on the tagged commit. If they pass, it
publishes a GitHub release with generated notes and a `gene_gel-<tag>.zip` of the app's files (at the top level of the zip, with no folder).
Tags with a suffix, like `v1.0.0-rc1`, become pre-releases.

To build the same zip locally, run `make dist` (or `make dist REF=v1.0.0` for a tag).
It packages the files as committed, not your working tree, and the same commit always
gives the same zip. `make clean` removes `dist/`.
