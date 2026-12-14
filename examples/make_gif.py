"""Turn a rendered HLG reel into an SDR GIF for the README.

Usage: python examples/make_gif.py reel.mp4 docs/demo.gif
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beatcut import ffmpeg  # noqa: E402
from beatcut.color import BT709_TO_BT2020, REFERENCE_WHITE  # noqa: E402

WIDTH, HEIGHT = 270, 480


def hlg_to_srgb(yuv):
    y, cb, cr = (yuv[0] - 64) / 876, (yuv[1] - 512) / 896, (yuv[2] - 512) / 896
    r, b = y + 1.4746 * cr, y + 1.8814 * cb
    rgb = np.clip(np.stack([r, (y - 0.2627 * r - 0.0593 * b) / 0.678, b], -1), 0, 1)
    scene = np.where(rgb <= 0.5, rgb ** 2 / 3, (np.exp((rgb - 0.55991073) / 0.17883277) + 0.28466892) / 12)
    linear = np.clip(scene / REFERENCE_WHITE @ np.linalg.inv(BT709_TO_BT2020).T, 0, 1)
    srgb = np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055)
    return (srgb * 255).round().astype(np.uint8)


def main(video, out, fps=8):
    raw = ffmpeg.run(["-i", video, "-vf", "fps=%d,scale=%d:%d" % (fps, WIDTH, HEIGHT), "-pix_fmt", "yuv444p10le",
                      "-f", "rawvideo", "-"], capture=True)
    data = np.frombuffer(raw, "<u2").astype(np.float64).reshape(-1, 3, HEIGHT, WIDTH)
    frames = [Image.fromarray(hlg_to_srgb(f)).quantize(colors=200, method=Image.MAXCOVERAGE, dither=Image.NONE) for f in data]
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=1000 // fps, loop=0, optimize=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
