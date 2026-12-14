"""Command line: beatcut analyze | plan | render."""
import argparse
import sys
import time
from pathlib import Path

from . import beats, config, render


def main(argv=None):
    parser = argparse.ArgumentParser(prog="beatcut", description="Beat-synced vertical reels from raw clips.")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="print a song's tempo and first beat")
    analyze.add_argument("song")
    analyze.add_argument("--start", type=float, default=0.0)
    for name, text in (("plan", "show the cut list without rendering"), ("render", "render the reel")):
        commands.add_parser(name, help=text).add_argument("config")
    args = parser.parse_args(argv)

    try:
        if args.command == "analyze":
            grid = beats.analyze(args.song, args.start)
            print("%.1f BPM, first beat at %.3fs" % (grid.bpm, grid.first))
        elif args.command == "plan":
            grid, shots, _, total = render.analyze_and_plan(config.load(args.config))
            print("%.1f BPM, %d shots, %.1fs" % (grid.bpm, len(shots), total))
            at = 0.0
            for shot in shots:
                print("  %6.2fs  %-24s from %.2fs, %.2fs at %.2fx"
                      % (at, Path(shot.path).name, shot.start, shot.duration, shot.speed))
                at += shot.duration
        else:
            started = time.time()
            settings = config.load(args.config)
            _, shots, total = render.render(settings)
            print("%s: %.1fs reel, %d shots, rendered in %.1fs"
                  % (settings["output"], total, len(shots), time.time() - started))
    except (ValueError, OSError, RuntimeError) as error:
        sys.exit("beatcut: %s" % error)
