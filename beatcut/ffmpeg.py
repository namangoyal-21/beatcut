"""Thin, loud-failing wrappers around the ffmpeg binaries."""
import json
import subprocess


def run(args, capture=False):
    """Run ffmpeg with a list of arguments (never a shell string)."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y"] + [str(a) for a in args]
    done = subprocess.run(cmd, stdout=subprocess.PIPE if capture else None, stderr=subprocess.PIPE)
    if done.returncode:
        raise RuntimeError("ffmpeg failed:\n" + done.stderr.decode(errors="replace")[-2000:])
    return done.stdout


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, stdout=subprocess.PIPE,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def has_encoder(name):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], check=True, stdout=subprocess.PIPE).stdout
    return name.encode() in out
