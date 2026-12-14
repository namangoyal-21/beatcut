# Architecture and engineering notes

## Design rules

- **Pure core, thin shell.** `plan.py` and `color.py` do no I/O, so the hard maths is tested in milliseconds.
- **Fail before rendering.** Bad config, missing clips or a song that is too short are reported up front.
- **One pass of ffmpeg for the picture.** No intermediate encodes per shot, so there is no generation loss.
- **No shell strings.** Every subprocess call passes an argument list, so file names cannot inject commands.

## Finding the beat

1. Short-time Fourier transform (1024 samples, hop 256).
2. *Spectral flux*: how much energy appeared since the previous frame. Drum hits spike.
3. Autocorrelation of the flux proposes a beat period.
4. A grid search over period (±2%) and phase picks the grid that collects the most onset energy.
5. Each cut snaps to a real onset when one is within 50 ms.

Step 4 matters: a 0.3% tempo error is inaudible on one beat but drifts about
90 ms over 30 seconds.

## HDR graphics

Drawing sRGB text straight onto HLG video produces glowing, over-saturated
letters. Graphics are linearised, converted from BT.709 to BT.2020 primaries,
scaled so white lands at 75% HLG (reference white) and then HLG encoded. Title
text gets a deliberate gain above reference white so it stays crisp on bright fabric.

## Three ffmpeg traps

| Symptom | Cause | Fix |
|---|---|---|
| `xfade` refuses a "constant frame rate" input of `1/0` | `concat` and `overlay` drop the frame rate | `settb`, then `setpts`, then `fps` **last** |
| HDR output tagged as *unknown* on ffmpeg 7 | frame properties override output colour flags | tag the frames with `setparams` inside the graph |
| Audio ends before the picture | container duration follows the longer stream | cap the output with `-t` |

The second one is guarded by the end-to-end test.

## Encoder selection

VideoToolbox (Apple hardware HEVC) when available, `libx265` everywhere else.
