import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "examples")]

from beatcut import beats, color, config, ffmpeg, plan, render  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


class Grid:
    period, first = 0.5, 1.0

    def time(self, beat):
        return self.first + beat * self.period


class ColorTests(unittest.TestCase):
    def test_white_lands_on_hdr_reference(self):
        np.testing.assert_allclose(color.srgb_to_hlg([255, 255, 255]), 0.75, atol=0.002)

    def test_black_stays_black(self):
        np.testing.assert_allclose(color.srgb_to_hlg([0, 0, 0]), 0)

    def test_yuv_frame_size(self):
        self.assertEqual(len(color.hlg_to_yuv420p10(np.zeros((4, 8, 3)))), 4 * 8 * 3)


class PlanTests(unittest.TestCase):
    def test_cuts_follow_beats(self):
        shots = [{"path": "a", "start": 0.2, "beats": 4, "speed": 0.5}] * 3
        planned, outro_start, total = plan.build(shots, Grid(), 4, lambda _: 10.0)
        self.assertEqual([s.duration for s in planned], [2.0, 2.0, 2.0])
        self.assertEqual((outro_start, total), (6.0, 8.0))

    def test_short_clip_moves_start_then_slows(self):
        start, speed = plan.fit_shot(start=1.0, speed=0.5, duration=4.0, clip_length=2.5)
        self.assertAlmostEqual(start, 0.45)
        self.assertEqual(speed, 0.5)
        start, speed = plan.fit_shot(start=1.0, speed=1.0, duration=4.0, clip_length=2.45)
        self.assertEqual(start, 0.0)
        self.assertAlmostEqual(speed, 0.6)

    def test_hopeless_clip_is_rejected(self):
        with self.assertRaises(ValueError):
            plan.fit_shot(start=0, speed=1, duration=10, clip_length=1)


class ConfigTests(unittest.TestCase):
    def test_missing_keys(self):
        with self.assertRaisesRegex(ValueError, "clips_dir"):
            config.parse({}, Path("."))

    def test_output_is_not_used_as_a_clip(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("a.mp4", "reel.mp4"):
                Path(folder, name).touch()
            raw = {"clips_dir": ".", "song": {"path": "s"}, "output": "reel.mp4"}
            self.assertEqual([s["clip"] for s in config.parse(raw, Path(folder))["shots"]], ["a.mp4"])

    def test_bad_speed(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.mp4").touch()
            raw = {"clips_dir": ".", "song": {"path": "s"}, "output": "o",
                   "shots": [{"clip": "a.mp4", "speed": 0}]}
            with self.assertRaisesRegex(ValueError, "speed"):
                config.parse(raw, Path(folder))


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg not installed")
class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import make_demo
        cls.scratch = tempfile.TemporaryDirectory()
        cls.settings = config.load(make_demo.main(cls.scratch.name, size=(270, 480), clips=3))

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_tempo_is_recovered(self):
        grid = beats.analyze(self.settings["song"]["path"])
        self.assertAlmostEqual(grid.bpm, 96, delta=1)

    def test_phone_rotation_flag_does_not_turn_the_reel(self):
        clips = Path(self.settings["clips_dir"])
        for number, path in enumerate(sorted(clips.glob("clip*.mp4"))):
            turned = Path(self.scratch.name, "turned%d.mp4" % number)
            ffmpeg.run(["-display_rotation:v:0", "180", "-i", path, "-c", "copy", turned])
            turned.replace(path)
        render.render(self.settings)
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                              "stream_side_data=rotation", "-of", "csv=p=0", self.settings["output"]],
                             check=True, stdout=subprocess.PIPE).stdout
        self.assertIn(out.strip(), (b"", b"0"))

    def test_render_has_planned_length(self):
        _, shots, total = render.render(self.settings)
        self.assertEqual(len(shots), 3)
        self.assertAlmostEqual(ffmpeg.duration(self.settings["output"]), total, delta=0.05)
        tags = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                               "stream=color_transfer,color_primaries", "-of", "csv=p=0", self.settings["output"]],
                              check=True, stdout=subprocess.PIPE).stdout.decode()
        self.assertIn("arib-std-b67", tags)
        self.assertIn("bt2020", tags)


if __name__ == "__main__":
    unittest.main()
