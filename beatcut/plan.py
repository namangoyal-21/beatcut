"""Turn beats into frame-exact cut times and fit every shot to its footage."""
from dataclasses import dataclass

FPS = 60
CROSSFADE = 0.4
HANDLE = 0.05      # spare source footage kept after each shot, seconds
MIN_SPEED = 0.35   # slower than this looks like a slideshow


@dataclass
class Shot:
    path: str
    start: float
    duration: float  # on-screen seconds
    speed: float


def fit_shot(start, speed, duration, clip_length):
    """Keep the requested start and speed if the clip is long enough, else adapt."""
    needed = duration * speed
    if start + needed + HANDLE <= clip_length:
        return start, speed
    start = max(0.0, clip_length - needed - HANDLE)
    if start > 0:
        return start, speed
    speed = (clip_length - HANDLE) / duration
    if speed < MIN_SPEED:
        raise ValueError("clip of %.1fs is too short for a %.1fs shot" % (clip_length, duration))
    return 0.0, speed


def build(shots, grid, outro_beats, clip_length):
    """Return (shots, outro_start, total) in seconds, snapped to whole frames.

    `clip_length` is a function of a path, injected so this stays pure.
    """
    def at(beat):
        return round((grid.time(beat) - grid.first) * FPS) / FPS

    beats = 0
    planned = []
    for number, shot in enumerate(shots):
        begin = at(beats) if beats else 0.0
        beats += shot["beats"]
        duration = at(beats) - begin
        # the last shot also covers the crossfade into the outro
        footage = duration + (CROSSFADE if number == len(shots) - 1 else 0)
        start, speed = fit_shot(shot["start"], shot["speed"], footage, clip_length(shot["path"]))
        planned.append(Shot(shot["path"], start, duration, speed))
    total = round((beats + outro_beats) * grid.period * FPS) / FPS
    return planned, at(beats), total
