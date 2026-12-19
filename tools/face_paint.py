"""The Hybridz face print (0.2.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py      writes tools/chassis/face.png (colour: powder coat, print, the cloud's milk),
                                    face_glow.png (the coloured light round each encoder, for emission) and tft.png

Our spin on the real tracking-synth pedal's face: the cross-stitch becomes crate-digging glyphs (a record, a crate, a
snake, a chimera head, two x's), the maker's yellow logo is our crate, the wordmark is HYBRIDZ in the same squared
blocky letters, and the Greasy.wtf mark sits where the maker's name sits. Everything is drawn from code.
MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_PIX = os.path.join(HERE, "fonts", "Silkscreen-Bold.ttf")
OUT = os.path.join(HERE, "chassis")

BODY_HI = (224, 231, 238)
BODY_LO = (208, 217, 225)
PRINT = (72, 82, 96)
PRINT_SOFT = (96, 106, 120)
WORD = (52, 60, 72)
CLOUD_HI, CLOUD_LO = (240, 244, 248), (231, 237, 242)
PILL = (206, 215, 226)
STITCH_BLUE, STITCH_YEL, STITCH_GRN, STITCH_RED = (40, 96, 172), (218, 164, 14), (36, 140, 76), (196, 44, 52)
RGBY_NAME = [(240, 92, 88), (248, 200, 70), (104, 206, 128), (88, 168, 244)]


# ------------------------------------------------------------------------------------------------------------------
# The wordmark: squared pixel capitals (8 units tall, 2-unit strokes), built from rectangles
# ------------------------------------------------------------------------------------------------------------------
GLYPHS = {
    "H": ["##..##"] * 3 + ["######"] * 2 + ["##..##"] * 3,
    "Y": ["##..##"] * 3 + ["######"] + ["..##.."] * 4,
    "B": ["#####.", "##..##", "##..##", "#####.", "#####.", "##..##", "##..##", "#####."],
    "R": ["#####.", "##..##", "##..##", "#####.", "#####.", "##.##.", "##..##", "##..##"],
    "I": ["##"] * 8,
    "D": ["#####."] + ["##..##"] * 6 + ["#####."],
    "Z": ["######", "....##", "...##.", "..##..", "..##..", ".##...", "##....", "######"],
}


# ------------------------------------------------------------------------------------------------------------------
# Cross-stitch motifs (cells of 3 units), ours: a record, a crate, a snake, a chimera, two x's
# ------------------------------------------------------------------------------------------------------------------
def cells_record():
    out = set()
    for y in range(-7, 8):
        for x in range(-7, 8):
            r = math.hypot(x, y)
            if r <= 6.4 and (r >= 3.3 and (x + y) % 2 == 0):
                out.add((x, y))
            elif 1.5 < r < 2.7:
                out.add((x, y))
    return out


def cells_crate():
    out = set()
    for x in range(-7, 8):
        for y in range(-3, 5):
            if x in (-7, 7) or y in (-3, 4) or y == 0 or (y == 2 and x % 2 == 0):
                out.add((x, y))
    for x in range(-4, 5):                          # a record peeking out of the top
        for y in range(-7, -3):
            r = math.hypot(x, y + 3)
            if r <= 4.4 and (x + y) % 2 == 0:
                out.add((x, y))
    return out


def cells_x():
    return {(k, k) for k in range(-2, 3)} | {(k, -k) for k in range(-2, 3)}


def cells_snake():
    """A little S-shaped snake (two stitches wide) with a diamond head and a forked tongue."""
    out = set()
    for i in range(0, 220):
        t = i / 219.0
        x = int(round(4.2 * math.sin(2 * math.pi * t * 1.1 + 0.6)))
        y = int(round(-7 + 13 * t))
        out.add((x, y))
        out.add((x + 1, y))
    hx, hy = int(round(4.2 * math.sin(2 * math.pi * 1.1 + 0.6))), 6
    out |= {(hx - 1, hy + 1), (hx, hy + 1), (hx + 1, hy + 1), (hx + 2, hy + 1), (hx, hy + 2), (hx + 1, hy + 2), (hx, hy + 4), (hx + 1, hy + 4)}
    return out


def cells_chimera():
    """A lion's face in its mane (a ring of stitches), a goat's two curled horns on top."""
    out = set()
    for y in range(-5, 6):
        for x in range(-5, 6):
            r = math.hypot(x, y + 1)
            if 3.3 <= r <= 5.2 and (x + y) % 2 == 0:
                out.add((x, y))
    out |= {(-2, -1), (-1, -1), (2, -1), (1, -1), (0, 1), (0, 2), (-1, 3), (1, 3)}          # eyes, nose, mouth
    out |= {(-2, -5), (-3, -6), (-4, -7), (-5, -7), (-6, -6), (-6, -5),
            (2, -5), (3, -6), (4, -7), (5, -7), (6, -6), (6, -5)}                          # the goat's horns
    return out


MOTIFS = [((196, 468), cells_record, STITCH_BLUE), ((512, 466), cells_crate, STITCH_YEL),
          ((253, 512), cells_x, STITCH_GRN), ((219, 570), cells_snake, STITCH_RED),
          ((558, 508), cells_chimera, STITCH_RED), ((553, 595), cells_x, STITCH_BLUE)]


# ------------------------------------------------------------------------------------------------------------------
def s(v):
    return v * K


def box(x0, y0, x1, y1):
    return [s(x0), s(y0), s(x1), s(y1)]


def font(path, size):
    return ImageFont.truetype(path, int(round(size * K)))


def tracked(d, xy, text, fnt, fill, track=1.0):
    """Text with letter spacing, centred on xy (face units)."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + s(track) * (len(text) - 1)
    x = s(xy[0]) - total / 2
    asc, desc = fnt.getmetrics()
    y = s(xy[1]) - (asc + desc) / 2 + desc * 0.35
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + s(track)


def linear(w, h, c1, c2):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    return np.broadcast_to(c1 + (c2 - c1) * t, (h, w, 3))


def cloud_mask(size, grow=0.0):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for u in G.ENC_U:
        r = G.CLOUD_R + grow
        d.ellipse(box(u - r, G.CLOUD_V - r, u + r, G.CLOUD_V + r), fill=255)
    return m


def stitch(im, cx, cy, cells, col):
    """Cross-stitch on the 3-unit grid: two crossed threads a cell, a soft shadow under them."""
    d = ImageDraw.Draw(im, "RGBA")
    hi = tuple(min(255, int(c * 1.25 + 30)) for c in col)
    for (x, y) in cells:
        px, py = cx + x * 3, cy + y * 3
        d.rounded_rectangle(box(px - 1.2, py - 1.0, px + 1.5, py + 1.8), radius=s(0.7), fill=(60, 70, 86, 60))
        d.rounded_rectangle(box(px - 1.45, py - 1.45, px + 1.25, py + 1.25), radius=s(0.8), fill=col + (255,))
        d.line([(s(px - 0.9), s(py - 0.9)), (s(px + 0.6), s(py + 0.6))], fill=hi + (170,), width=int(s(0.55)))


def crate_logo(d, cx, cy):
    """Our crate, in the small yellow mark's place (the maker's banana sits here on the real pedal)."""
    col, dk = (244, 188, 28), (140, 100, 10)
    d.ellipse(box(cx - 8, cy - 15, cx + 8, cy + 1), outline=dk, width=int(s(1.6)))
    d.ellipse(box(cx - 2, cy - 9, cx + 2, cy - 5), fill=dk)
    d.rounded_rectangle(box(cx - 14, cy - 3, cx + 14, cy + 14), radius=s(2), fill=col, outline=dk, width=int(s(1.6)))
    for k in (-1, 1):
        d.line([(s(cx + k * 5), s(cy - 3)), (s(cx + k * 5), s(cy + 14))], fill=dk, width=int(s(1)))
    d.line([(s(cx - 14), s(cy + 5)), (s(cx + 14), s(cy + 5))], fill=dk, width=int(s(1)))


def paint_face():
    W, H = G.FW * K, G.FH * K
    base = np.array(linear(W, H, BODY_HI, BODY_LO))
    rng = np.random.default_rng(63)
    fine = rng.normal(0, 1, (H // 3 + 1, W // 3 + 1)).astype(np.float32)     # powder-coat tooth
    fine = np.asarray(Image.fromarray(np.clip(fine * 30 + 128, 0, 255).astype(np.uint8), "L").resize((W, H), Image.BICUBIC),
                      np.float32)
    base += ((fine - 128) / 30 * 1.7)[..., None]
    im = Image.fromarray(np.clip(base + 0.5, 0, 255).astype(np.uint8), "RGB")

    # the frosted cloud: a milky body and the coloured light of each encoder soaking into it
    cm = cloud_mask((W, H))
    milk = Image.fromarray(np.clip(np.array(linear(W, H, CLOUD_HI, CLOUD_LO)) + ((fine - 128) / 30 * 0.8)[..., None],
                                   0, 255).astype(np.uint8), "RGB")
    halo_edge = cloud_mask((W, H), 4).filter(ImageFilter.GaussianBlur(s(3)))
    im.paste(Image.new("RGB", (W, H), (178, 189, 202)), (0, 0), halo_edge.point(lambda v: v * 120 // 255))
    im.paste(milk, (0, 0), cm)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    for u, col in zip(G.ENC_U, G.RGBY):
        m = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(m)
        md.ellipse(box(u - 50, G.ENC_V - 45, u + 50, G.ENC_V + 55), fill=150)
        m = m.filter(ImageFilter.GaussianBlur(s(7)))
        md = ImageDraw.Draw(m)
        ring = Image.new("L", (W, H), 0)
        ImageDraw.Draw(ring).ellipse(box(u - 43, G.ENC_V - 40, u + 43, G.ENC_V + 46), fill=215)
        m = ImageChops.lighter(m, ring.filter(ImageFilter.GaussianBlur(s(2.2))))
        m = ImageChops.multiply(m, cm)
        im.paste(Image.new("RGB", (W, H), col), (0, 0), m)
        glow.paste(Image.new("RGB", (W, H), col), (0, 0), m)

    d = ImageDraw.Draw(im, "RGBA")
    # the value window under each encoder
    for u in G.ENC_U:
        x0, y0, x1, y1 = u - G.PILL_W / 2, G.PILL_V - G.PILL_H / 2, u + G.PILL_W / 2, G.PILL_V + G.PILL_H / 2
        d.rounded_rectangle(box(x0, y0 - 1.2, x1, y1), radius=s(G.PILL_H / 2), fill=(150, 163, 180, 255))
        d.rounded_rectangle(box(x0, y0, x1, y1 + 1.2), radius=s(G.PILL_H / 2), fill=(248, 250, 253, 255))
        d.rounded_rectangle(box(x0 + 0.6, y0 + 0.6, x1 - 0.6, y1), radius=s(G.PILL_H / 2), fill=PILL + (255,))

    lab = font(FONT_SEMI, 16)
    for txt, px in (("9V DC", 131), ("USB", 190), ("MIDI", 336), ("WET", 415), ("DRY", 545)):
        tracked(d, (G.photo(px, 0)[0], 18), txt, lab, PRINT_SOFT, 1.2)
    crate_logo(d, G.photo(40, 0)[0] + 12, G.photo(0, 80)[1] + 7)

    for px, py, name in G.BUTTONS:
        u, v = G.photo(px, py)
        d.ellipse(box(u - 17, v - 17, u + 17, v + 17), fill=(176, 188, 202, 150))       # a shallow recess
        for k, line in enumerate(name.split("\n")):
            tracked(d, (u, v + 26 + k * 15), line, lab, PRINT, 0.9)

    for u, v, _ in ((x[0], x[1], 0) for x in G.STOMPS.values()):
        d.ellipse(box(u - 37, v - 37, u + 37, v + 37), outline=(160, 173, 189, 130), width=int(s(1.2)))

    # HYBRIDZ in squared pixel capitals
    unit, gap = 3.25, 1
    word = "HYBRIDZ"
    cols = sum(len(GLYPHS[c][0]) for c in word) + gap * (len(word) - 1)
    x, y = G.FW / 2 - cols * unit / 2, G.WORD_V - 4 * unit
    for ch in word:
        g = GLYPHS[ch]
        for ry, row in enumerate(g):
            for rx, v in enumerate(row):
                if v == "#":
                    bx, by = x + rx * unit, y + ry * unit
                    d.rectangle([s(bx) + 5, s(by) + 5, s(bx + unit) + 4, s(by + unit) + 4], fill=(255, 255, 255, 150))
        x += (len(g[0]) + gap) * unit
    x = G.FW / 2 - cols * unit / 2
    for ch in word:
        g = GLYPHS[ch]
        for ry, row in enumerate(g):
            for rx, v in enumerate(row):
                if v == "#":
                    bx, by = x + rx * unit, y + ry * unit
                    d.rectangle([s(bx), s(by), s(bx + unit) - 1, s(by + unit) - 1], fill=WORD + (255,))
        x += (len(g[0]) + gap) * unit

    for (px, py), cells, col in MOTIFS:
        u, v = G.photo(px, py)
        stitch(im, u, v, cells(), col)

    mu, mv, mw = G.MARK
    m = gc_mark.mask(int(s(mw)))
    x0, y0 = int(s(mu) - m.width / 2), int(s(mv) - m.height / 2)
    im.paste(Image.new("RGB", m.size, WORD), (x0, y0), m)
    return im, glow


def paint_tft():
    """The little colour screen: header, the tracked wave, the four gauge numbers (the gauges are live)."""
    _, _, w, h = G.TFT
    W, H = int(w * K), int(h * K)
    im = Image.fromarray(np.clip(np.array(linear(W, H, (22, 25, 36), (7, 8, 13))) + 0.5, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse(box(7, 7, 10.5, 10.5), fill=(255, 255, 255, 225))
    tracked(d, (w / 2, 17), "HYBRIDZ", font(FONT_PIX, 16), (246, 248, 252, 255), 0.5)
    d.line([(s(6), s(31)), (s(w - 6), s(31))], fill=(84, 90, 122, 255), width=int(s(1)))
    px0, px1, py0, py1 = 10, w - 10, 39, 75
    for k in range(1, 4):
        gx = px0 + (px1 - px0) * k / 4
        d.line([(s(gx), s(py0 - 2)), (s(gx), s(py1 + 2))], fill=(70, 76, 108, 190), width=int(s(0.8)))
    pts = [(0, 0.55), (0.1, 0.5), (0.18, 0.5), (0.26, 0.6), (0.33, 0.55), (0.5, 0.12), (0.65, 0.78), (0.8, 0.1),
           (0.92, 0.7), (1.0, 0.45)]
    line = [(s(px0 + (px1 - px0) * a), s(py0 + (py1 - py0) * b)) for a, b in pts]
    halo = Image.new("RGB", (W, H), (0, 0, 0))
    ImageDraw.Draw(halo).line(line, fill=(60, 110, 160), width=int(s(4)), joint="curve")
    im = ImageChops.add(im, halo.filter(ImageFilter.GaussianBlur(s(1.6))))
    d = ImageDraw.Draw(im, "RGBA")
    d.line(line, fill=(238, 246, 255, 255), width=int(s(1.8)), joint="curve")
    pitch = w / 4.0
    for k in range(4):
        tracked(d, (pitch * (k + 0.5), h - 12), str(k + 1), font(FONT_PIX, 15), RGBY_NAME[k] + (255,), 0)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    face, glow = paint_face()
    face.save(os.path.join(OUT, "face.png"), optimize=True)
    glow.resize((G.FW * 2, G.FH * 2), Image.LANCZOS).save(os.path.join(OUT, "face_glow.png"), optimize=True)
    paint_tft().save(os.path.join(OUT, "tft.png"), optimize=True)
    print("face_paint: face.png %dx%d" % face.size)


if __name__ == "__main__":
    main()
