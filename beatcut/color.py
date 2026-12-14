"""sRGB to HLG (BT.2100) conversion, so graphics match HDR phone footage.

Pasting sRGB pixels straight into an HLG video gives glowing, over-saturated
text. Graphics must be linearised, moved to BT.2020 primaries, scaled to HDR
reference white and then HLG encoded.
"""
import numpy as np

BT709_TO_BT2020 = np.array([
    [0.6274, 0.3293, 0.0433],
    [0.0691, 0.9195, 0.0114],
    [0.0164, 0.0880, 0.8956],
])
REFERENCE_WHITE = 0.2658  # scene-linear level that encodes to 75% HLG
_A, _B, _C = 0.17883277, 0.28466892, 0.55991073


def srgb_to_linear(value):
    return np.where(value <= 0.04045, value / 12.92, ((value + 0.055) / 1.055) ** 2.4)


def hlg_oetf(scene):
    scene = np.clip(scene, 0, 1)
    return np.where(scene <= 1 / 12, np.sqrt(3 * scene), _A * np.log(np.maximum(12 * scene - _B, 1e-9)) + _C)


def srgb_to_hlg(rgb, gain=1.0):
    """(..., 3) sRGB in 0..255 to (..., 3) HLG BT.2020 in 0..1.

    gain > 1 lifts a colour above reference white, so text stays bright over HDR.
    """
    linear = srgb_to_linear(np.asarray(rgb, dtype=np.float64) / 255)
    return hlg_oetf(linear @ BT709_TO_BT2020.T * REFERENCE_WHITE * gain)


def hlg_to_yuv420p10(rgb):
    """HLG RGB (H, W, 3) to limited-range BT.2020 yuv420p10le bytes."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.2627 * r + 0.6780 * g + 0.0593 * b
    cb, cr = (b - y) / 1.8814, (r - y) / 1.4746

    def subsample(c):
        return (c[0::2, 0::2] + c[1::2, 0::2] + c[0::2, 1::2] + c[1::2, 1::2]) / 4

    planes = [64 + 876 * y, 512 + 896 * subsample(cb), 512 + 896 * subsample(cr)]
    return b"".join(np.round(p).astype("<u2").tobytes() for p in planes)
