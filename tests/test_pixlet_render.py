"""Render the app with the real Pixlet binary and check the WebP it produces.

Skipped when `pixlet` is not on PATH.
"""

import shutil
import subprocess

import pytest
from PIL import Image

from starlark_env import ROOT

PIXLET = shutil.which("pixlet")
pytestmark = pytest.mark.skipif(PIXLET is None, reason="pixlet is not installed")


def render(tmp_path, *args):
    """Render the app folder (so pixlet reads manifest.yaml) and return the frames as RGB images."""
    out = tmp_path / "out.webp"
    subprocess.run([PIXLET, "render", str(ROOT), *args, "-o", str(out)], check=True)
    frames, durations = [], []
    with Image.open(out) as img:
        for i in range(img.n_frames):
            img.seek(i)
            img.load()
            frames.append(img.convert("RGB"))
            durations.append(img.info["duration"])
    return frames, durations


@pytest.mark.parametrize("size, flags", [((64, 32), []), ((128, 64), ["--2x"])], ids=["64x32", "128x64"])
@pytest.mark.parametrize("speed, delay", [("slow", 150), ("normal", 100), ("fast", 70)])
@pytest.mark.parametrize("colors", ["show", "warm"])
def test_pixlet_renders_animation(tmp_path, size, flags, speed, delay, colors):
    frames, durations = render(tmp_path, *flags, "speed=" + speed, "colors=" + colors)
    assert all(f.size == size for f in frames)
    # Pixlet merges identical consecutive frames into one longer frame,
    # so check the loop length rather than the frame count
    assert len(durations) > 50
    assert all(d % delay == 0 for d in durations)
    assert sum(durations) == 100 * delay


def test_pixlet_2x_is_drawn_natively(tmp_path):
    # if pixlet were upscaling a 64x32 render, every 2x2 block would be one colour
    frames, _ = render(tmp_path, "--2x")
    px = frames[0].load()
    split = sum(
        1
        for x in range(0, 128, 2)
        for y in range(0, 64, 2)
        if len({px[x, y], px[x + 1, y], px[x, y + 1], px[x + 1, y + 1]}) > 1
    )
    assert split > 100


def test_pixlet_schema():
    result = subprocess.run(
        [PIXLET, "schema", str(ROOT / "gene_gel.star")], check=True, capture_output=True, text=True
    )
    assert '"speed"' in result.stdout
    assert '"colors"' in result.stdout
