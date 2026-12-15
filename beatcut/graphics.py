"""Title overlay and outro card rendering."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .color import hlg_to_yuv420p10, srgb_to_hlg

FALLBACK_FONTS = [
    "/System/Library/Fonts/Supplemental/Didot.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]
SHADOW = (50, 26, 20)
TEXT_GAIN = 3.3


def load_font(path, size, index=0):
    for candidate in [path] if path else FALLBACK_FONTS:
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size, index=index)
    raise FileNotFoundError("font not found; set 'font' to a .ttf/.otf path in the config")


def _to_video_rgb(rgb, gain=1.0):
    """sRGB colour to the 8-bit HLG values ffmpeg will composite."""
    return tuple(int(v) for v in np.round(srgb_to_hlg(rgb, gain) * 255))


def _draw_line(draw, text, font, centre, baseline, fill, tracking):
    width = sum(font.getlength(c) for c in text) + tracking * (len(text) - 1) if tracking else font.getlength(text)
    x = centre - width / 2
    if not tracking:  # draw whole words so script fonts keep their joins
        draw.text((x, baseline), text, font=font, fill=fill, anchor="ls")
        return
    for char in text:
        draw.text((x, baseline), char, font=font, fill=fill, anchor="ls")
        x += font.getlength(char) + tracking


def render_title(title, size):
    """Transparent PNG-ready overlay: soft veil, blurred shadow, then the text.

    Sizes and positions in the config are for a 1080x1920 canvas.
    """
    width, height = size
    scale = width / 1080
    text = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(text)
    fill = _to_video_rgb(title.get("color", (250, 244, 232)), TEXT_GAIN) + (255,)
    for line in title["lines"]:
        font = load_font(line.get("font"), max(1, round(line["size"] * scale)), line.get("index", 0))
        _draw_line(draw, line["text"], font, line.get("x", 540) * scale, line["y"] * scale, fill,
                   line.get("tracking", 0) * scale)
    box = text.getbbox()
    if not box or box[0] <= 0 or box[2] >= width:
        raise ValueError("title is empty or wider than the frame; reduce the font size")

    shadow_colour = _to_video_rgb(SHADOW)
    shadow = Image.new("RGBA", size, shadow_colour + (0,))
    blurred = text.split()[3].filter(ImageFilter.GaussianBlur(16 * scale))
    shadow.putalpha(blurred.point(lambda v: v // 2))

    veil = np.zeros((height, width, 4), np.uint8)
    veil[..., :3] = shadow_colour
    centre = (box[1] + box[3]) / 2
    veil[..., 3] = (180 * np.exp(-((np.arange(height) - centre) / (450 * scale)) ** 2)).astype(np.uint8)[:, None]
    return Image.alpha_composite(Image.alpha_composite(Image.fromarray(veil), shadow), text)


def render_outro(outro, size):
    """Flat colour card with an optional logo and caption, as one HLG frame."""
    width, height = size
    colour = tuple(outro.get("color", (246, 232, 208)))
    card = Image.new("RGBA", size, colour + (255,))
    if outro.get("logo"):
        logo = Image.open(outro["logo"]).convert("RGBA")
        target = int(width * 0.55)
        ratio = min(target / logo.width, height * 0.15 / logo.height)  # tall logos must clear the caption
        logo = logo.resize((max(1, round(logo.width * ratio)), max(1, round(logo.height * ratio))), Image.LANCZOS)
        card.alpha_composite(logo, ((width - logo.width) // 2, (height - logo.height) // 2))
    if outro.get("text"):
        font = load_font(outro.get("font"), round(42 * width / 1080))
        _draw_line(ImageDraw.Draw(card), outro["text"], font, width / 2, height * 0.6, (38, 28, 20, 255), 2)
    return hlg_to_yuv420p10(srgb_to_hlg(np.asarray(card.convert("RGB"))))
