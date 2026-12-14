"""Load and validate a reel description. Bad input fails here, not mid-render."""
import json
from pathlib import Path

VIDEO_SUFFIXES = {".mov", ".mp4", ".m4v"}
SHOT_DEFAULTS = {"start": 0.2, "beats": 4, "speed": 0.6}


def load(path):
    path = Path(path).resolve()
    with open(path) as handle:
        return parse(json.load(handle), path.parent)


def parse(raw, base):
    missing = [key for key in ("clips_dir", "song", "output") if key not in raw]
    if missing:
        raise ValueError("config is missing: " + ", ".join(missing))

    def resolve(value):
        return str((base / Path(value).expanduser()).resolve())

    config = dict(raw)
    config["clips_dir"] = resolve(raw["clips_dir"])
    config["output"] = resolve(raw["output"])
    config["song"] = dict(raw["song"], path=resolve(raw["song"]["path"]))
    outro = dict(raw.get("outro", {}))
    for key in ("logo", "font"):
        if outro.get(key):
            outro[key] = resolve(outro[key])
    config["outro"] = outro

    shots = raw.get("shots") or [
        {"clip": p.name} for p in sorted(Path(config["clips_dir"]).iterdir()) if p.suffix.lower() in VIDEO_SUFFIXES and str(p) != config["output"]  # never eat our own reel
    ]
    if not shots:
        raise ValueError("no clips found in " + config["clips_dir"])
    config["shots"] = []
    for shot in shots:
        shot = dict(SHOT_DEFAULTS, **shot)
        clip = Path(config["clips_dir"]) / shot["clip"]
        if not clip.is_file():
            raise ValueError("clip not found: %s" % clip)
        if not (0 < shot["speed"] <= 1 and shot["beats"] >= 1 and shot["start"] >= 0):
            raise ValueError("need 0 < speed <= 1, beats >= 1, start >= 0: %s" % shot)
        shot["path"] = str(clip)
        config["shots"].append(shot)

    size = tuple(raw.get("size", (1080, 1920)))
    if len(size) != 2 or any(v <= 0 or v % 2 for v in size):
        raise ValueError("size must be two positive even numbers")
    config["size"] = size
    return config
