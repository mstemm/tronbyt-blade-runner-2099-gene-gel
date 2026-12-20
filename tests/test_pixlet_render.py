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


@pytest.mark.parametrize("speed, delay", [("slow", 150), ("normal", 100), ("fast", 70)])
@pytest.mark.parametrize("colors", ["show", "warm"])
def test_pixlet_renders_64x32_animation(tmp_path, speed, delay, colors):
    out = tmp_path / "out.webp"
    subprocess.run(
        [PIXLET, "render", str(ROOT / "gene_gel.star"), "speed=" + speed, "colors=" + colors, "-o", str(out)],
        check=True,
    )
    with Image.open(out) as img:
        assert img.size == (64, 32)
        # Pixlet merges identical consecutive frames into one longer frame,
        # so check the loop length rather than the frame count
        durations = []
        for i in range(img.n_frames):
            img.seek(i)
            img.load()
            durations.append(img.info["duration"])
    assert len(durations) > 50
    assert all(d % delay == 0 for d in durations)
    assert sum(durations) == 100 * delay


def test_pixlet_schema():
    result = subprocess.run(
        [PIXLET, "schema", str(ROOT / "gene_gel.star")], check=True, capture_output=True, text=True
    )
    assert '"speed"' in result.stdout
    assert '"colors"' in result.stdout
