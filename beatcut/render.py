"""Build one ffmpeg filtergraph for the whole reel, encode it, then add music."""
import sys
import tempfile
from pathlib import Path

from . import beats, ffmpeg, graphics, plan

# set on the frames themselves: ffmpeg 7 ignores output colour flags when frames say otherwise
HDR_PARAMS = "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc:range=tv"


def pick_encoder():
    if sys.platform == "darwin" and ffmpeg.has_encoder("hevc_videotoolbox"):
        return ["-c:v", "hevc_videotoolbox", "-profile:v", "main10", "-pix_fmt", "p010le", "-b:v", "40M"]
    return ["-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-crf", "18", "-x265-params", "log-level=error"]


def filtergraph(shots, size, outro_length, total, has_title):
    width, height = size
    chains = []
    for i, shot in enumerate(shots):
        duration = shot.duration + (plan.CROSSFADE if i == len(shots) - 1 else 0)
        slow = ("setpts=PTS/%.4f,framerate=fps=60:interp_start=0:interp_end=255:scene=100," % shot.speed
                if shot.speed < 1 else "")
        chains.append(
            "[%d:v]%strim=duration=%.4f,setpts=PTS-STARTPTS,fps=60,"
            "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,"
            "format=yuv420p10le,settb=1/60,setpts=N/60/TB[v%d]" % (i, slow, duration, width, height, width, height, i))
    count = len(shots)
    chains.append(
        "[%d:v]loop=loop=-1:size=1:start=0,trim=duration=%.4f,setpts=N/60/TB,settb=1/60,fps=60,"
        "setsar=1,format=yuv420p10le[outro]" % (count, outro_length))
    # settb + setpts + fps (in that order) gives xfade the constant frame rate it insists on
    timing = "settb=1/60,setpts=N/60/TB,fps=60"
    joined = "".join("[v%d]" % i for i in range(count)) + "concat=n=%d:v=1:a=0,%s" % (count, timing)
    if has_title:
        chains.append(
            "[%d:v]format=rgba,scale=in_range=full:out_color_matrix=bt2020:out_range=tv,format=yuva420p10le,"
            "fade=in:st=0.15:d=0.45:alpha=1,fade=out:st=1.9:d=0.6:alpha=1[title]" % (count + 1))
        chains.append(joined + "[cut];[cut][title]overlay=format=yuv420:eof_action=pass,"
                      "format=yuv420p10le,%s[main]" % timing)
    else:
        chains.append(joined + "[main]")
    offset = sum(s.duration for s in shots)
    chains.append("[main][outro]xfade=transition=fade:duration=%.2f:offset=%.4f,fade=t=out:st=%.4f:d=0.8,"
                  "format=yuv420p10le,%s[out]" % (plan.CROSSFADE, offset, total - 0.8, HDR_PARAMS))
    return ";".join(chains)


def analyze_and_plan(config):
    song = config["song"]
    grid = beats.analyze(song["path"], song.get("start", 0.0), song.get("bpm"))
    shots, outro_start, total = plan.build(
        config["shots"], grid, config["outro"].get("beats", 4), ffmpeg.duration)
    available = ffmpeg.duration(song["path"]) - grid.first
    if total > available:
        raise ValueError("song has %.1fs after its first beat, reel needs %.1fs" % (available, total))
    return grid, shots, outro_start, total


def render(config):
    grid, shots, outro_start, total = analyze_and_plan(config)
    size = config["size"]
    title = config.get("title")
    output = Path(config["output"])
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="beatcut-") as scratch:
        card = Path(scratch, "outro.yuv")
        card.write_bytes(graphics.render_outro(config["outro"], size))
        inputs = []
        for i, shot in enumerate(shots):
            need = (shot.duration + plan.CROSSFADE) * shot.speed + plan.HANDLE
            inputs += ["-ss", "%.4f" % shot.start, "-t", "%.4f" % need, "-i", shot.path]
        inputs += ["-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", "%dx%d" % size, "-framerate", "60", "-i", card]
        if title:
            overlay = Path(scratch, "title.png")
            graphics.render_title(title, size).save(overlay)
            inputs += ["-loop", "1", "-framerate", "60", "-t", "4", "-i", overlay]

        video = Path(scratch, "video.mp4")
        graph = filtergraph(shots, size, total - outro_start + plan.CROSSFADE, total, bool(title))
        ffmpeg.run(inputs + ["-filter_complex", graph, "-map", "[out]", "-r", "60", "-t", "%.4f" % total]
                   + pick_encoder() + ["-tag:v", "hvc1", "-an", video])

        fade = "afade=t=in:d=0.1,afade=t=out:st=%.3f:d=1.8:curve=qua" % (total - 1.8)
        # frames are already upright; a leaked phone rotation flag would turn the reel sideways
        ffmpeg.run(["-display_rotation:v:0", "0", "-i", video, "-ss", "%.4f" % grid.first, "-t", "%.4f" % total, "-i", config["song"]["path"],
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-tag:v", "hvc1", "-af", fade,
                    "-c:a", "aac", "-b:a", "256k", "-t", "%.4f" % total, "-movflags", "+faststart", output])
    return grid, shots, total
