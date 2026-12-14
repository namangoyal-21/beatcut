"""Generate rights-free synthetic HLG clips and a drum loop, then a config.

Usage: python examples/make_demo.py OUTPUT_DIR
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beatcut import ffmpeg  # noqa: E402
from beatcut.color import hlg_to_yuv420p10, srgb_to_hlg  # noqa: E402

PALETTES = [((88, 40, 110), (232, 205, 140)), ((170, 40, 90), (250, 225, 210)),
            ((196, 150, 20), (255, 244, 200)), ((30, 90, 80), (210, 235, 215)),
            ((40, 50, 100), (215, 220, 250)), ((120, 60, 40), (245, 215, 180))]


def make_clip(path, background, ink, seconds, size):
    """A slowly turning flower pattern: enough motion to judge the slow-mo."""
    width, height = size
    frames = []
    for n in range(int(seconds * 30)):
        image = Image.new("RGB", size, background)
        draw = ImageDraw.Draw(image)
        for ring in range(1, 5):
            for petal in range(6 * ring):
                angle = 2 * np.pi * petal / (6 * ring) + n / 90 * (1 if ring % 2 else -1)
                x = width / 2 + np.cos(angle) * ring * width / 10
                y = height / 2 + np.sin(angle) * ring * width / 10
                r = width / 45 * (1 + ring / 4)
                draw.ellipse((x - r, y - r, x + r, y + r), outline=ink, width=max(2, width // 200))
        frames.append(hlg_to_yuv420p10(srgb_to_hlg(np.asarray(image))))
    raw = path.with_suffix(".yuv")
    raw.write_bytes(b"".join(frames))
    ffmpeg.run(["-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", "%dx%d" % size, "-r", "30", "-i", raw,
                "-vf", "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc:range=tv", "-c:v", "libx265", "-crf", "20", "-x265-params", "log-level=error", "-tag:v", "hvc1", path])
    raw.unlink()


def make_song(path, bpm=96, seconds=40, rate=22050):
    audio = np.zeros(int(seconds * rate))
    noise = np.random.default_rng(7).standard_normal(int(0.08 * rate))
    t = np.arange(int(0.18 * rate)) / rate
    kick = np.sin(2 * np.pi * 70 * t) * np.exp(-t * 24)
    hat = noise * np.exp(-np.arange(len(noise)) / rate * 60) * 0.25
    for beat in range(int(seconds * bpm / 60)):
        at = int(beat * 60 / bpm * rate)
        for sound, offset in ((kick * (0.9 if beat % 4 == 0 else 0.6), 0), (hat, int(30 / bpm * rate))):
            end = min(len(audio), at + offset + len(sound))
            audio[at + offset:end] += sound[:max(0, end - at - offset)]
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())


def main(folder, size=(1080, 1920), clip_seconds=3.0, clips=6):
    folder = Path(folder).resolve()
    (folder / "clips").mkdir(parents=True, exist_ok=True)
    for i, (background, ink) in enumerate(PALETTES[:clips]):
        make_clip(folder / "clips" / ("clip%02d.mp4" % i), background, ink, clip_seconds, size)
    make_song(folder / "song.wav")
    settings = {
        "clips_dir": "clips", "song": {"path": "song.wav"}, "output": "reel.mp4", "size": list(size),
        "title": {"lines": [{"text": "THE", "size": 48, "y": 800, "tracking": 16},
                            {"text": "Demo Edit", "size": 140, "y": 940}]},
        "outro": {"text": "made with beatcut", "beats": 4},
    }
    (folder / "reel.json").write_text(json.dumps(settings, indent=2))
    return folder / "reel.json"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(main(sys.argv[1]))
