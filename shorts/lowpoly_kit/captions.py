"""2D overlays composited after the 3D render (PIL): word-synced captions,
colour-coded callout pills, speech bubbles, arrows, tilt-shift blur, retro dither.

Colour code (consistent across every video):
    red = wrong/danger, green = correct/safe, blue = neutral info, yellow = warning
Safe zone for 1080x1920: keep content between y = 12% and y = 80% of the height."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_BLACK = "/usr/share/fonts/opentype/montserrat/Montserrat-Black.otf"
FONT_XBOLD = "/usr/share/fonts/opentype/montserrat/Montserrat-ExtraBold.otf"
CODE = {"red": (235, 64, 52), "green": (52, 199, 89), "blue": (48, 120, 235), "yellow": (255, 204, 0)}
TEXT_ON = {"red": (255, 255, 255), "green": (255, 255, 255), "blue": (255, 255, 255), "yellow": (30, 24, 40)}
SAFE_TOP, SAFE_BOTTOM = 0.12, 0.80


def font(size, black=True):
    return ImageFont.truetype(FONT_BLACK if black else FONT_XBOLD, int(size))


def _scale_for(img):
    return img.width / 1080.0


def pop_scale(age, dur=0.28):
    """Pop-in with overshoot: 0 -> 1.15 -> 1.0 over `dur` seconds."""
    if age <= 0:
        return 0.0
    x = min(age / dur, 1.0)
    if x < 0.6:
        return 1.15 * math.sin(x / 0.6 * math.pi / 2)
    return 1.15 - 0.15 * (x - 0.6) / 0.4


def _layer(img):
    return Image.new("RGBA", img.size, (0, 0, 0, 0))


def pill(img, text, code, cx, cy, scale=1.0, size=62, rotate=0.0, outline=True):
    """Rounded coloured box with bold text, centred at (cx, cy) in pixels."""
    if scale <= 0.01:
        return img
    k = _scale_for(img) * scale
    if size * k < 3:  # too small to see (first frame of a pop-in)
        return img
    f = font(size * k)
    l, t, r, b = f.getbbox(text)
    tw, th = r - l, b - t
    px, py = 34 * k, 20 * k
    w, h = tw + 2 * px, th + 2 * py
    lay = Image.new("RGBA", (int(w + 40 * k), int(h + 40 * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    o = 20 * k
    d.rounded_rectangle((o + 6 * k, o + 9 * k, o + w + 6 * k, o + h + 9 * k), radius=h / 2, fill=(20, 14, 30, 150))
    d.rounded_rectangle((o, o, o + w, o + h), radius=h / 2, fill=(*CODE[code], 255),
                        outline=(255, 255, 255, 255) if outline else None, width=max(2, int(5 * k)))
    d.text((o + px - l, o + py - t), text, font=f, fill=TEXT_ON[code])
    if rotate:
        lay = lay.rotate(rotate, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))
    return img


def caption(img, text, cx=None, cy=None, scale=1.0, size=96, highlight=None):
    """Big white word(s), dark outline + soft shadow. highlight: colour code for emphasis words."""
    if scale <= 0.01:
        return img
    k = _scale_for(img) * scale
    cx = img.width / 2 if cx is None else cx
    cy = img.height * 0.6 if cy is None else cy
    if size * k < 3:
        return img
    f = font(size * k)
    l, t, r, b = f.getbbox(text)
    lay = _layer(img)
    d = ImageDraw.Draw(lay)
    x, y = cx - (r - l) / 2 - l, cy - (b - t) / 2 - t
    sh = _layer(img); ds = ImageDraw.Draw(sh)
    ds.text((x + 5 * k, y + 8 * k), text, font=f, fill=(15, 10, 25, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(6 * k))
    lay.alpha_composite(sh)
    fill = CODE[highlight] if highlight else (255, 255, 255)
    d.text((x, y), text, font=f, fill=fill, stroke_width=int(9 * k), stroke_fill=(24, 18, 36))
    img.alpha_composite(lay)
    return img


def bubble(img, text, cx, cy, tail_to, scale=1.0, size=88, jitter=0):
    """Comic speech bubble (white, black outline) with a tail pointing at tail_to (x, y)."""
    if scale <= 0.01:
        return img
    k = _scale_for(img) * scale
    if size * k < 3:
        return img
    f = font(size * k)
    l, t, r, b = f.getbbox(text)
    w, h = (r - l) + 90 * k, (b - t) + 70 * k
    lay = _layer(img); d = ImageDraw.Draw(lay)
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    tx, ty = tail_to
    base = [(cx - 40 * k, cy + h / 2 - 12 * k), (cx + 30 * k, cy + h / 2 - 12 * k)]
    d.polygon([base[0], (tx, ty), base[1]], fill=(255, 255, 255), outline=(20, 16, 28), width=int(8 * k))
    d.ellipse(box, fill=(255, 255, 255), outline=(20, 16, 28), width=int(8 * k))
    d.polygon([(base[0][0] + 6 * k, base[0][1] - 4 * k), (tx, ty), (base[1][0] - 6 * k, base[1][1] - 4 * k)],
              fill=(255, 255, 255))
    d.text((cx - (r - l) / 2 - l + jitter, cy - (b - t) / 2 - t), text, font=f, fill=(225, 40, 40),
           stroke_width=int(3 * k), stroke_fill=(90, 10, 10))
    img.alpha_composite(lay)
    return img


def arrow(img, x0, y0, x1, y1, code="blue", width=26, label=None, label_size=46):
    k = _scale_for(img)
    lay = _layer(img); d = ImageDraw.Draw(lay)
    ang = math.atan2(y1 - y0, x1 - x0)
    hl = 60 * k
    bx, by = x1 - hl * math.cos(ang), y1 - hl * math.sin(ang)
    col = (*CODE[code], 255)
    d.line((x0, y0, bx, by), fill=(20, 14, 30, 255), width=int((width + 12) * k))
    d.line((x0, y0, bx, by), fill=col, width=int(width * k))
    pts = [(x1, y1), (bx + 36 * k * math.sin(ang), by - 36 * k * math.cos(ang)),
           (bx - 36 * k * math.sin(ang), by + 36 * k * math.cos(ang))]
    d.polygon(pts, fill=col, outline=(20, 14, 30, 255), width=int(6 * k))
    img.alpha_composite(lay)
    if label:
        pill(img, label, code, (x0 + x1) / 2, (y0 + y1) / 2 - 70 * k, size=label_size)
    return img


def tilt_shift(img, focus_y=0.5, band=0.22, radius=10, boost=1.12):
    """Miniature look: blur above/below a horizontal focus band, slightly more saturation."""
    from PIL import ImageEnhance
    base = img.convert("RGB")
    blur = base.filter(ImageFilter.GaussianBlur(radius * _scale_for(img)))
    h = img.height
    yy = np.linspace(0, 1, h)[:, None]
    m = np.clip((np.abs(yy - focus_y) - band / 2) / 0.18, 0, 1)
    mask = Image.fromarray((np.repeat(m, img.width, 1) * 255).astype(np.uint8))
    out = Image.composite(blur, base, mask)
    out = ImageEnhance.Color(out).enhance(boost)
    return out.convert("RGBA")


_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.5


def retro_dither(img, levels=48, strength=1.0):
    """Very subtle ordered dither + colour quantisation (PS1 flavour, readability first)."""
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255.0
    h, w, _ = a.shape
    px = max(1, int(round(img.width / 540)))  # dither cell ~ 2px at 1080 wide
    by = np.kron(np.tile(_BAYER, (h // (4 * px) + 1, w // (4 * px) + 1)), np.ones((px, px)))[:h, :w]
    q = np.round(a * levels + by[..., None] * strength) / levels
    out = Image.fromarray((np.clip(q, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
    return out


def safe_guides(img):
    lay = _layer(img); d = ImageDraw.Draw(lay)
    h = img.height
    d.rectangle((0, 0, img.width, h * SAFE_TOP), fill=(255, 0, 0, 50))
    d.rectangle((0, h * SAFE_BOTTOM, img.width, h), fill=(255, 0, 0, 50))
    img.alpha_composite(lay)
    return img
