<div align="center">

# ✂️ BeatCut

### Raw phone clips and a song go in. A beat-perfect HDR reel comes out.

**No timeline. No dragging clips. No cloud. No subscription.**

![tests](https://img.shields.io/badge/tests-11_passing-brightgreen)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![deps](https://img.shields.io/badge/dependencies-NumPy_%2B_Pillow-orange)
![license](https://img.shields.io/badge/license-MIT-black)

<img src="docs/demo.gif" alt="A reel rendered by BeatCut from synthetic demo footage" width="270">

</div>

---

Editing a product reel by hand means scrubbing for beats, nudging cuts frame by
frame, watching HDR footage turn neon the moment you add text, and then doing it
all again because someone wants a different song.

**BeatCut deletes that afternoon.** It listens to your track, finds the beat,
lands the cuts on it, bends every shot to fit its footage, grades your titles
into true HDR and ships a 60 fps reel, all on your own machine.

## ⚡ Highlights

| | |
|---|---|
| 🥁 **Hears the beat** | Its own tempo and phase detector, written from scratch in NumPy. No audio libraries. |
| 🎯 **Frame-exact cuts** | Cuts land on real drum hits, rounded to the 60 fps frame grid. |
| 🌈 **HDR done properly** | sRGB → linear → BT.2020 → HLG, so text sits *in* the HDR picture instead of glowing on top of it. |
| 🐢 **Silky slow-motion** | Frame-blended slow-mo for detail shots. |
| 🩹 **Self-healing timeline** | Clip too short? BeatCut moves the in-point, then eases the speed, and only then complains. |
| 🚀 **Hardware accelerated** | A 17.5 s 1080×1920 60 fps HDR reel renders in **about 10 s** on an Apple M5.¹ |
| 🔒 **100% local** | Your footage never leaves your laptop. |

<sub>¹ Measured with the bundled synthetic demo and the VideoToolbox encoder. In one run on real iPhone 1080p HLG footage, a 28.8 s reel took 17.5 s.</sub>

## 🚀 Quick start

```bash
brew install ffmpeg            # or: apt-get install ffmpeg
pip install -e .

python examples/make_demo.py demo    # synthetic clips + drum loop, nothing to download
beatcut render demo/reel.json
```

## 🎛️ Usage

```bash
beatcut analyze song.mp3 --start 11   # tempo and first beat
beatcut plan reel.json                # the cut list, without rendering
beatcut render reel.json              # the reel
```

A whole edit is one small, reviewable file ([full example](examples/reel.example.json)):

```json
{
  "clips_dir": "clips",
  "song": { "path": "song.mp3", "start": 11.0 },
  "output": "out/reel.mp4",
  "shots": [
    { "clip": "wide.mov",   "beats": 4, "speed": 0.8 },
    { "clip": "detail.mov", "start": 1.5, "beats": 6, "speed": 0.5 }
  ]
}
```

Leave out `shots` and BeatCut uses every video in the folder, in name order, so save finished reels somewhere else.

## 🧠 How it works

```mermaid
flowchart LR
    S[Song] --> F[Spectral flux] --> A[Autocorrelation<br/>tempo] --> G[Grid search<br/>period + phase]
    C[reel.json] --> V[Validate]
    G --> P[Planner<br/>beats to frames]
    V --> P
    P --> R[One ffmpeg<br/>filtergraph]
    T[Titles and outro<br/>Pillow to HLG] --> R
    R --> E[HEVC 10-bit<br/>+ music] --> O((Reel))
```

The interesting problems, and how they were solved, are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 🗂️ Project layout

```
beatcut/
  beats.py      tempo and beat grid (NumPy only)
  plan.py       pure timeline maths, no I/O
  color.py      sRGB to HLG / BT.2020
  graphics.py   title overlay and outro card
  render.py     filtergraph, encoder selection, audio mux
  config.py     validation at the boundary
  cli.py        analyze / plan / render
tests/          unit tests plus a real end-to-end render
examples/       synthetic demo generator and sample config
```

## 🧪 Tests

```bash
python -m unittest discover -s tests -v
```

## 🧭 Limits

- Input is expected to be HLG HDR (the iPhone default). SDR footage is not converted.
- Tempo detection searches 70–140 BPM and expects a steady beat. Set `song.bpm` when it guesses wrong.
- Output is 60 fps.

## 🤝 Origin

Born from a real workflow of editing fashion reels.

## 📄 License

MIT
