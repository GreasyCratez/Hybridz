#!/usr/bin/env python3
"""Hybridz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

0.2.0: the PEDAL page is a 3D pedal on a butcher-block desk (handbook pedal-3d-process.md + desk-and-margins.md).
tools/chassis/ holds the checked-in Blender plates (render_pedal.py: pedal.png, pedal_pressed.png, desk.png,
anchors.json) of the face painted by face_paint.py; this script only lays them down and draws the moving parts on top,
so a build never needs Blender.

The face follows the real polyphonic tracking-synth pedal (briefs/Hybridz-ref/photo_front.jpg): a satin off-white die-cast
box, wider than tall; two staggered clusters of five small black buttons round a small colour TFT; a frosted-white
"cloud" of four overlapping circles holding four big black encoders, each lit red / yellow / green / blue from under its
skirt; the squared pixel wordmark; chrome footswitches left, centre (lower, with a white LED above it) and right; sparse
pixel cross-stitch motifs; jacks on the top edge. Our spin, one idea: the cross-stitch becomes ours and the banana
becomes our crate; the Greasy.wtf mark sits where the maker's name sits.

Every other page is a "TFT screen card" page: black glass cards with a thin bezel on a sheet of the same off-white
lying on the desk, a white pixel-font header and four ring-gauge controls stacked red / yellow / green / blue (the colour
says which encoder of the pedal it was), top to bottom = the Key 61's Q-Link column.

Tabs (function keys): PEDAL (key 1) / SOUND + ADSR (key 2) / MOD + MOD 2 (key 3) / FX (key 4) / UTIL + OPTIONS + BANKS
(key 5) / BENT (key 6, tools/bent_board.py + tools/bent_spec.py).

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws value labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Hybridz's pearl mask, dark silkscreen and chimera mascot)
import face_paint  # noqa: E402  the cross-stitch motifs
import gc_mark     # noqa: E402  the Greasy.wtf mark

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_PIX = os.path.join(HERE, "fonts", "Silkscreen-Bold.ttf")
CHASSIS = os.path.join(HERE, "chassis")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: read from build/params.json (names are final; the slot choices will grow)
# ------------------------------------------------------------------------------------------------------------------
PN = {}          # name -> index
PINFO = {}       # name -> params.json entry


def H(name):
    return "Parameter %d" % PN[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette, sampled from the photo: a cool off-white satin box, grey print, black buttons and encoders
# ------------------------------------------------------------------------------------------------------------------
DECK = (212, 219, 227)           # the deck: the pedal's off-white powder coat
PRINT = (72, 82, 96)             # the grey caps-lock labels
PRINT_SOFT = (96, 106, 120)
WORD = (58, 66, 78)              # the dark slate of the wordmark
GLASS_TOP, GLASS_BOT = (16, 18, 26), (8, 9, 14)
RGBY = [(236, 66, 64), (246, 188, 42), (74, 190, 100), (54, 148, 236)]      # red / yellow / green / blue, as lit
RGBY_NAME = [(240, 92, 88), (248, 200, 70), (104, 206, 128), (88, 168, 244)]  # a touch lighter for text on glass
STITCH_BLUE, STITCH_YEL, STITCH_RED = face_paint.STITCH_BLUE, face_paint.STITCH_YEL, face_paint.STITCH_RED
SLATE = (74, 86, 102)
W, HT = 1280, 628
SS = 4
MARGIN = 26                      # wood showing round the deck
GAP = 22                         # wood between the pedal and the deck


def _plate(name):
    im = Image.open(os.path.join(CHASSIS, name)).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/%s must be %dx%d" % (name, W, HT))
    return im


with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)
# the deck hangs off the pedal's right-most solid pixel, so re-framing the pedal moves the deck by itself
PX = int(np.nonzero((np.asarray(_plate("pedal.png"))[:, :, 3] > 200).any(0))[0].max()) + 1 + GAP
PY = MARGIN
PW = W - MARGIN - PX
PH = HT - 2 * MARGIN

ENC_S = 80                       # encoder pointer sprite
ENC_CELL_W = 112
PILL_H = 30
STOMP_SZ = 80                    # footswitch touch area and pressed patch
BYP_W, BYP_H = 96, 48
CHIP_H = 48

# the deck: three cards, then two rows of chips
CARD_GAP, CARD_IN = 6, 14
PCARD_W = (PW - 2 * CARD_IN - 2 * CARD_GAP) // 3
PCARD_H, PCARD_Y = 420, MARGIN + 14
PCARD_X = [PX + (PW - (3 * PCARD_W + 2 * CARD_GAP)) // 2 + k * (PCARD_W + CARD_GAP) for k in range(3)]
ROW1_Y, ROW2_Y = 472, 528
SMALL = dict(ring=56, pitch=94, ch=86, vh=30, nfs=17, vfs=22, cw=PCARD_W - 12, pad=6)
BIG = dict(ring=80, pitch=118, ch=106, vh=34, nfs=19, vfs=24, cw=268, pad=10)
BIG_X = [46 + 300 * k for k in range(4)]
BIG_Y, BIG_W, BIG_H = 40, 288, 518


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy; 'lm' left, 'rm' right."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    p = xx * dx + yy * dy
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    arr = c1[None, None, :] + (c2 - c1)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def glaze(im, shape, box_or_pts, fill, width=0):
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    if shape == "ellipse":
        od.ellipse(box_or_pts, fill=fill)
    elif shape == "line":
        od.line(box_or_pts, fill=fill, width=width)
    else:
        od.polygon(box_or_pts, fill=fill)
    return Image.alpha_composite(im, ov)


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def metal(big, cx, cy, r, base=168, amp=70, lobes=2, rot=-35.0, spin=True, seed=1, tint=(1.0, 1.0, 1.02)):
    """Polished or spun metal disc (RGBA, big x big): the room reflected round the angle."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))
    b = np.clip(b, 0, 255)
    rgb = np.stack([b * tint[0], b * tint[1], b * tint[2]], -1)
    a = np.clip((r - rr) * 1.5, 0, 1) * 255
    arr = np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def soft_shadow(im, shape_box, alpha, blur, shape="ellipse", radius=10):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    if shape == "ellipse":
        sd.ellipse(shape_box, fill=(0, 0, 0, alpha))
    else:
        sd.rounded_rectangle(shape_box, radius=radius, fill=(0, 0, 0, alpha))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))


# ------------------------------------------------------------------------------------------------------------------
# The live parts of the 3D pedal, placed from tools/chassis/anchors.json
# ------------------------------------------------------------------------------------------------------------------
def enc_origin(k):
    c = ANCH["enc"][k]["c"]
    return int(round(c[0] - ENC_S / 2.0)), int(round(c[1] - ENC_S / 2.0))


def pointer_strip(k, frames=127, sweep=270.0):
    """An encoder's indicator line on its cap, in the plate's own perspective."""
    a = ANCH["enc"][k]
    c = np.array(a["c"])
    ex, ey = np.array(a["ex"]) - c, np.array(a["ey"]) - c
    ox, oy = enc_origin(k)
    S = ENC_S
    strip = Image.new("RGBA", (S, S * frames), (0, 0, 0, 0))

    def px(rho, ang):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang))
        return ((v[0] - ox) * SS, (v[1] - oy) * SS)

    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for col, wd, off in (((0, 0, 0, 150), 4.6 * SS, SS), ((214, 220, 230, 255), 3.0 * SS, 0)):
            p0, p1 = px(0.40, ang), px(0.93, ang)
            p0, p1 = (p0[0], p0[1] + off), (p1[0], p1[1] + off)
            d.line([p0, p1], fill=col, width=int(wd))
            for q in (p0, p1):
                d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=col)
        strip.paste(downsample(im, S, S), (0, fi * S))
    return strip


def stomp_patch(value):
    """A footswitch pushed in: only the pixels that differ between the two plates, softly edged."""
    c = ANCH["stomp"][str(value)]["c"]
    x, y = int(round(c[0] - STOMP_SZ / 2)), int(round(c[1] - STOMP_SZ / 2))
    up = _plate("pedal.png").crop((x, y, x + STOMP_SZ, y + STOMP_SZ))
    down = _plate("pedal_pressed.png").crop((x, y, x + STOMP_SZ, y + STOMP_SZ))
    diff = np.abs(np.asarray(down, np.float32)[:, :, :3] - np.asarray(up, np.float32)[:, :, :3]).max(2)
    yy, xx = np.mgrid[0:STOMP_SZ, 0:STOMP_SZ].astype(np.float32)
    near = np.clip((34 - np.sqrt((xx + 0.5 - STOMP_SZ / 2) ** 2 + (yy + 0.5 - STOMP_SZ / 2) ** 2)) / 6.0, 0, 1)
    m = Image.fromarray(((diff > 10) * near * 255).astype(np.uint8), "L")
    m = m.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    down.putalpha(ImageChops.multiply(down.getchannel("A"), m))
    return down


def led_size(value):
    return 2 * int(round(ANCH["led"][str(value)]["r"] * 2.0))


def led_strip(value, tint):
    """A 4-frame strip bound to Footswitch (Bypass / Left / Centre / Right): lit only in frame `value`. The unlit
    frames are empty, so the plate's own dome shows."""
    r = ANCH["led"][str(value)]["r"]
    n = led_size(value)
    c = n * SS / 2
    strip = Image.new("RGBA", (n, n * 4), (0, 0, 0, 0))
    im = Image.new("RGBA", (n * SS, n * SS), (0, 0, 0, 0))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([c - r * 1.7 * SS, c - r * 1.7 * SS, c + r * 1.7 * SS, c + r * 1.7 * SS], fill=rgba(tint, 120))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(r * 0.35 * SS)))
    d = ImageDraw.Draw(im)
    rr = r * SS * 1.04
    d.ellipse([c - rr, c - rr, c + rr, c + rr], fill=rgba(tint))
    d.ellipse([c - rr * 0.55, c - rr * 0.55, c + rr * 0.55, c + rr * 0.55], fill=(255, 255, 255, 255))
    strip.paste(downsample(im, n, n), (0, value * n))
    return strip


def ring_strip(size, col, frames=64, width=0.17):
    """A ring gauge, as on the pedal's screen: a grey-violet track open at the bottom (270 degrees), the colour filling
    it up to the value, a small bright dot at its tip. Always shows a colour dot at the start so the colour reads."""
    big = size * SS
    c = big / 2
    rr = big / 2 - big * 0.08
    wd = max(2, int(big * width))
    box = [c - rr, c - rr, c + rr, c + rr]
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    track = (96, 100, 128)
    for fi in range(frames):
        v = fi / (frames - 1)
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.arc(box, 135, 405, fill=rgba(track), width=wd)
        for a_ in (135, 405):
            ex, ey = c + (rr - wd / 2) * math.cos(math.radians(a_)), c + (rr - wd / 2) * math.sin(math.radians(a_))
            d.ellipse([ex - wd / 2, ey - wd / 2, ex + wd / 2, ey + wd / 2], fill=rgba(track))
        end = 135 + 270 * v
        if v > 0.004:
            d.arc(box, 135, end, fill=rgba(col), width=wd)
        sx, sy = c + (rr - wd / 2) * math.cos(math.radians(135)), c + (rr - wd / 2) * math.sin(math.radians(135))
        d.ellipse([sx - wd / 2, sy - wd / 2, sx + wd / 2, sy + wd / 2], fill=rgba(col))
        ex, ey = c + (rr - wd / 2) * math.cos(math.radians(end)), c + (rr - wd / 2) * math.sin(math.radians(end))
        d.ellipse([ex - wd / 2, ey - wd / 2, ex + wd / 2, ey + wd / 2], fill=rgba(col))
        d.ellipse([ex - wd * 0.24, ey - wd * 0.24, ex + wd * 0.24, ey + wd * 0.24], fill=(255, 255, 255, 235))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def bar_strip(w, h, frames=33):
    """The OUT level (ours): a horizontal bar, a slate fill, a bright knob. Dragged sideways."""
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    r = 13 * 3
    for fi in range(frames):
        v = fi / (frames - 1)
        big = Image.new("RGBA", (w * 3, h * 3), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        mid = h * 1.5
        d.rounded_rectangle([0, mid - 6 * 3, w * 3 - 1, mid + 6 * 3], radius=6 * 3, fill=(150, 162, 178, 255))
        d.rounded_rectangle([0, mid - 4 * 3, w * 3 - 1, mid + 6 * 3], radius=5 * 3, fill=(178, 189, 203, 255))
        fx = r + (w * 3 - 2 * r) * v
        d.rounded_rectangle([0, mid - 6 * 3, fx, mid + 6 * 3], radius=6 * 3, fill=rgba(SLATE))
        sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([fx - r + 6, mid - r + 10, fx + r + 6, mid + r + 10], fill=(20, 26, 40, 110))
        big = Image.alpha_composite(big, sh.filter(ImageFilter.GaussianBlur(6)))
        big.alpha_composite(metal(w * 3, fx, mid, r, base=196, amp=46).crop((0, 0, w * 3, h * 3)))
        d = ImageDraw.Draw(big)
        d.ellipse([fx - r, mid - r, fx + r, mid + r], outline=rgba(SLATE), width=4)
        d.ellipse([fx - r * 0.3, mid - r * 0.3, fx + r * 0.3, mid + r * 0.3], fill=rgba(SLATE))
        strip.paste(downsample(big, w, h), (0, fi * h))
    return strip


def chip(text, on, w, h, size=16):
    """A touch key on the deck: a 40 px pill with a little height, in a w x h cell."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    y0, y1 = (h - 40) / 2 * SS, (h + 40) / 2 * SS
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([2 * SS, y0 + 2 * SS, w * SS - SS, y1 + 2 * SS], radius=20 * SS, fill=(20, 24, 36, 90))
    big = Image.alpha_composite(big, sh.filter(ImageFilter.GaussianBlur(2 * SS)))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, y0, w * SS - SS, y1], radius=20 * SS, fill=rgba(WORD), outline=(36, 42, 52, 255), width=SS)
        d.line([(18 * SS, y0 + 3 * SS), (w * SS - 18 * SS, y0 + 3 * SS)], fill=(10, 14, 22, 200), width=2 * SS)
    else:
        d.rounded_rectangle([SS, y0, w * SS - SS, y1], radius=20 * SS, fill=(226, 232, 239, 255), outline=(132, 145, 162, 255),
                            width=int(SS * 1.5))
        d.rounded_rectangle([4 * SS, y0 + 3 * SS, w * SS - 4 * SS, y1 - 7 * SS], radius=15 * SS, fill=(246, 249, 252, 255))
    tracked(d, (w * SS / 2, (h / 2 - (0 if on else 1)) * SS), text, font(FONT_SEMI, size * SS),
            (246, 248, 250, 255) if on else rgba(PRINT), track=SS * 1.0)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# The desk and the sheets lying on it (desk-and-margins.md)
# ------------------------------------------------------------------------------------------------------------------
def panel(w, h, seed=9, col=DECK):
    """The deck: the pedal's off-white powder coat, a faint grain, rounded corners, a shaded lip."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = np.array(col, np.float32)[None, None, :] * (1.03 - 0.06 * v)[..., None]
    lum = lum + rng.normal(0, 1.3, (h, w)).astype(np.float32)[..., None]
    im = Image.fromarray(np.clip(np.broadcast_to(lum, (h, w, 3)) + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=22, fill=255)
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=22, outline=(255, 255, 255, 160), width=2)
    lip = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(lip).rounded_rectangle([0, 0, w - 1, h - 1], radius=22, outline=(52, 60, 74, 255), width=3)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    side = np.clip(np.maximum((xx - (w - 60)) / 60.0, (yy - (h - 60)) / 60.0), 0.0, 1.0)
    la = np.asarray(lip, np.float32).copy()
    la[..., 3] *= side * 0.62
    lip = Image.fromarray(la.astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(0.8))
    out = Image.alpha_composite(im, lip)
    out.putalpha(m)
    return out


def lay_panel(im, pan, x, y):
    """Lay a sheet on the desk: a tight contact shadow and a wider soft one, thrown right and down like the pedal's."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def desk():
    return _plate("desk.png")


def mark(im, cx, cy, width, col=WORD):
    gc_mark.stamp(im, cx - width / 2, cy - width / gc_mark.ASPECT / 2, width, col)


def glass_card(im, x, y, w, h, title, accent=None, tsize=20):
    """A TFT screen card: a thin off-white bezel, black glass with a faint glare, a white pixel-font header with a rule."""
    soft_shadow(im, [x + 1, y + 5, x + w + 3, y + h + 7], 90, 5, "rr", 14)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x - 4, y - 4, x + w + 4, y + h + 4], radius=17, fill=(188, 199, 211, 255), outline=(150, 162, 176, 255), width=1)
    g = linear(w, h, GLASS_TOP, GLASS_BOT, 100).convert("RGBA")
    mk = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, w - 1, h - 1], radius=13, fill=255)
    im.paste(g, (x, y), mk)
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).polygon([(x + 4, y + 4), (x + w * 0.55, y + 4), (x + 4, y + h * 0.42)], fill=(255, 255, 255, 9))
    im.alpha_composite(gl)
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([x + 11, y + 11, x + 15, y + 15], fill=(255, 255, 255, 215))
    if accent:                      # the encoder's own colour, on the assignment cards
        d.ellipse([x + w - 22, y + 15, x + w - 12, y + 25], fill=rgba(accent))
    tracked(d, (x + w / 2, y + 22), title, font(FONT_PIX, tsize), (248, 250, 254, 255), track=1.0)
    d.line([(x + 10, y + 36), (x + w - 10, y + 36)], fill=(72, 78, 108, 170), width=1)


# ------------------------------------------------------------------------------------------------------------------
# Pages
# ------------------------------------------------------------------------------------------------------------------
# a card is (title, [(param name, printed label), ...]); the rows take red, yellow, green, blue in that order
PEDAL_CARDS = [
    ("LEVEL", [("Sens", "SENS"), ("Comp", "COMP"), ("Dry", "DRY"), ("Wet", "WET")]),
    ("TRACKER", [("Octave", "OCTAVE"), ("Chrom", "CHROM"), ("HNX", "HNX"), ("Glide", "GLIDE")]),
    ("FILTER", [("Flt Type", "TYPE"), ("Freq", "FREQ"), ("Reso", "RESO"), ("Flt ADSR", "ADSR")]),
]
ENC_PARAMS = ["Enc Red", "Enc Yellow", "Enc Green", "Enc Blue"]


def adsr(prefix):
    return [(prefix + " " + s, s.upper()) for s in ("Atk", "Dcy", "Sus", "Rls")]


def modcol(tag):
    return [("%s:%s" % (tag, s), t) for s, t in (("ADSR", "ADSR"), ("LFO1", "LFO 1"), ("LFO2", "LFO 2"), ("ENV", "ENV"))]


PAGES = [
    # (tab name, fn key, sub, cards)
    ("SOUND", 1, 0, [
        ("OSC A", [("A Wave", "WAVE"), ("A Pitch", "PITCH"), ("A Vol", "VOL")]),
        ("A SHAPE", [("A Sync", "SYNC"), ("A Morph", "MORPH"), ("A Play", "PLAY")]),
        ("OSC B", [("B Wave", "WAVE"), ("B Pitch", "PITCH"), ("B Tune", "TUNE"), ("B Vol", "VOL")]),
        ("FILTER OPT", [("Clip", "CLIP"), ("Drive", "DRIVE"), ("Key Trk", "KEY TRK"), ("Flt Mix", "MIX")])]),
    ("ADSR", 1, 1, [
        ("AMP", adsr("Amp")), ("FILTER", adsr("Flt")), ("MOD", adsr("Mod")),
        ("ENV", [("Env Sens", "SENS"), ("Env Atk", "ATK"), ("Env Rls", "RLS")])]),
    ("MOD", 2, 0, [
        ("LFO", [("LFO1 Wave", "LFO1 WAVE"), ("LFO1 Rate", "LFO1 RATE"), ("LFO2 Wave", "LFO2 WAVE"), ("LFO2 Rate", "LFO2 RATE")]),
        ("A PITCH", modcol("APitch")), ("A VOL", modcol("AVol")), ("A SYNC", modcol("ASync"))]),
    ("MOD 2", 2, 1, [
        ("A MORPH", modcol("AMorph")), ("B PITCH", modcol("BPitch")), ("B VOL", modcol("BVol")), ("FILTER", modcol("Filter"))]),
    ("FX", 3, 0, [
        ("DIST", [("Dist Type", "TYPE"), ("Dist Gain", "GAIN"), ("Dist Tone", "TONE"), ("Dist Mix", "MIX")]),
        ("MOD", [("Mod Type", "TYPE"), ("Mod Rate", "RATE"), ("Mod Depth", "DEPTH"), ("Mod Mix", "MIX")]),
        ("DELAY", [("Dly Type", "TYPE"), ("Dly Time", "TIME"), ("Dly FB", "FEEDBACK"), ("Dly Mix", "MIX")]),
        ("REVERB", [("Rev Type", "TYPE"), ("Rev Time", "TIME"), ("Rev Damp", "DAMP"), ("Rev Mix", "MIX")])]),
    ("UTIL", 4, 0, [
        ("RED ENC", [("Red Dest", "DEST"), ("Red Min", "MIN"), ("Red Max", "MAX")]),
        ("YELLOW ENC", [("Yel Dest", "DEST"), ("Yel Min", "MIN"), ("Yel Max", "MAX")]),
        ("GREEN ENC", [("Grn Dest", "DEST"), ("Grn Min", "MIN"), ("Grn Max", "MAX")]),
        ("BLUE ENC", [("Blu Dest", "DEST"), ("Blu Min", "MIN"), ("Blu Max", "MAX")])]),
    ("OPTIONS", 4, 1, [
        ("TUNING", [("Tuning", "A4 HZ"), ("Jitter", "JITTER"), ("Scale Key", "KEY"), ("Micro Tuning", "TEMPER.")]),
        ("DELAY OPT", [("Dly Sync", "SYNC"), ("Dly Mod Dep", "MOD DEPTH"), ("Dly Mod Rate", "MOD RATE")]),
        ("LFO OPT", [("LFO1 Sync", "LFO1 SYNC"), ("LFO1 Idx", "LFO1 START"), ("LFO2 Sync", "LFO2 SYNC"), ("LFO2 Idx", "LFO2 START")]),
        ("GLOBAL", [("Clean Route", "ROUTE"), ("Track Mode", "MODE"), ("Byp Out", "BYPASS")])]),
    ("BANKS", 4, 2, [
        ("BANK A", [("Slot A-L", "LEFT"), ("Slot A-C", "CENTER"), ("Slot A-R", "RIGHT")]),
        ("BANK B", [("Slot B-L", "LEFT"), ("Slot B-C", "CENTER"), ("Slot B-R", "RIGHT")]),
        ("BANK C", [("Slot C-L", "LEFT"), ("Slot C-C", "CENTER"), ("Slot C-R", "RIGHT")]),
        ("SELECT", [("Bank", "BANK"), ("Footswitch", "FOOT")])]),
]

# the chips under the cards on the PEDAL tab: (param, printed label, options as buttons, label x, y, button width, offset)
CHIPS = [("Clean Route", "ROUTE", ["MIX", "FTR", "FX", "TRU"], PX + 16, ROW1_Y, 54, 62),
         ("Bank", "BANK", ["A", "B", "C"], PX + 332, ROW1_Y, 56, 54),
         ("Track Mode", "MODE", ["FULL", "GTR", "BASS"], PX + 16, ROW2_Y, 72, 62)]
OUT_LABEL_X = PX + 320
OUT_BAR = (PX + 364, ROW2_Y, 142, CHIP_H)           # the OUT level bar (ours); its value label sits to the right
OUT_CELL = (PX + 364, ROW2_Y, 222, CHIP_H)


def card_cells(x, y, cards_style, rows):
    """Cell boxes (x, y, w, h) of a card's rows."""
    st = cards_style
    cx0 = x + (st["pad"] if st is BIG else (PCARD_W - st["cw"]) // 2)
    cy0 = y + 44
    return [(cx0, cy0 + r * st["pitch"], st["cw"], st["ch"]) for r in range(len(rows))]


def card_layouts(tab_name):
    """[(x, y, w, h, title, style, rows)] for a tab."""
    if tab_name == "PEDAL":
        return [(PCARD_X[k], PCARD_Y, PCARD_W, PCARD_H, t, SMALL, rows) for k, (t, rows) in enumerate(PEDAL_CARDS)]
    for name, fk, sub, cards in PAGES:
        if name == tab_name:
            return [(BIG_X[k], BIG_Y, BIG_W, BIG_H, t, BIG, rows) for k, (t, rows) in enumerate(cards)]
    return []


def draw_cards(im, tab_name, labels=True):
    for (x, y, w, h, title, st, rows) in card_layouts(tab_name):
        acc = None
        for k, nm in enumerate(("RED ENC", "YELLOW ENC", "GREEN ENC", "BLUE ENC")):
            if title == nm:
                acc = RGBY[k]
        glass_card(im, x, y, w, h, title, acc, tsize=20 if st is BIG else 18)
        d = ImageDraw.Draw(im, "RGBA")
        cells = card_cells(x, y, st, rows)
        for r, ((p, lab_), cell) in enumerate(zip(rows, cells)):
            cxx, cyy, cw, ch = cell
            tx = cxx + 4 + st["ring"] + 8
            tracked(d, (tx, cyy + ch / 2 - 17), lab_, font(FONT_SEMI, st["nfs"]), rgba(RGBY_NAME[r]), track=1.2, anchor="lm")
            if r < len(rows) - 1:
                ly = cyy + ch + (st["pitch"] - ch) / 2
                d.line([(cxx + 6, ly), (cxx + cw - 6, ly)], fill=(40, 44, 62, 150), width=1)


def draw_page(tab_name):
    """A card page: a sheet of the off-white lying on the desk, with four glass cards."""
    im = desk()
    lay_panel(im, panel(W - 2 * MARGIN, HT - 2 * MARGIN, seed=sum(map(ord, tab_name))), MARGIN, MARGIN)
    draw_cards(im, tab_name)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (574, 582), "HYBRIDZ   •   %s" % tab_name, font(FONT_SEMI, 16), rgba(PRINT_SOFT), track=2.4)
    mark(im, 744, 581, 92)
    for cx, cells, col in ((68, face_paint.cells_x(), STITCH_BLUE), (1212, face_paint.cells_x(), STITCH_RED),
                           (108, face_paint.cells_record(), STITCH_BLUE), (1170, face_paint.cells_crate(), STITCH_YEL)):
        for gx, gy in cells:
            px, py = cx + int(round(gx * 2.5)), 582 + int(round(gy * 2.5))
            d.rectangle([px - 1, py - 1, px, py], fill=rgba(col))
    return im


def draw_pedal_tab():
    im = desk()
    lay_panel(im, panel(PW, PH, seed=21), PX, PY)
    draw_cards(im, "PEDAL")
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 16)
    for p, name, opts, cx_, cy_, bw, off in CHIPS:
        tracked(d, (cx_, cy_ + CHIP_H / 2), name, lab, rgba(PRINT), track=1.6, anchor="lm")
    tracked(d, (OUT_LABEL_X, ROW2_Y + CHIP_H / 2), "OUT", lab, rgba(PRINT), track=1.6, anchor="lm")
    tracked(d, (PX + PW / 2, 590), "OUT is ours, not on the pedal", font(FONT_MED, 15), rgba(PRINT_SOFT), track=0.8)
    im.alpha_composite(_plate("pedal.png"))        # last, so its shadow falls across the desk and the deck's near edge
    return im


# ------------------------------------------------------------------------------------------------------------------
# Widgets (one table for the TUI and the previews)
# ------------------------------------------------------------------------------------------------------------------
def cell_name(style_key, ci):
    return "ring_%s_%d" % (style_key, ci)


def enc_boxes(k):
    """(cell, knob, value) screen boxes of encoder k; knob and value are inside the cell."""
    a = ANCH["enc"][k]
    cx = int(round(a["c"][0]))
    (px0, py0), (px1, py1) = ANCH["pill"][k]
    py = int(round((py0 + py1) / 2 - PILL_H / 2))
    top = int(round(a["back"][1])) - 1
    cell = (cx - ENC_CELL_W // 2, top, ENC_CELL_W, py + PILL_H - top)
    ox, oy = enc_origin(k)
    knob = (ox - cell[0], oy - cell[1], ENC_S, ENC_S)
    pw = int(round(px1 - px0)) + 4
    value = (int(round((px0 + px1) / 2 - pw / 2)) - cell[0], py - cell[1], pw, PILL_H)
    return cell, knob, value


def pedal_widgets():
    wg = []
    for v in (1, 2, 3):                 # lamps first: a picture placed over a button would take its taps
        c = ANCH["led"][str(v)]["c"]
        wg.append(dict(kind="led", param="Footswitch", cx=int(round(c[0])), cy=int(round(c[1])), size=led_size(v),
                       strip="led_%d.png" % v, frames=4))
    for v in (1, 2, 3):
        c = ANCH["stomp"][str(v)]["c"]
        wg.append(dict(kind="stomp", param="Footswitch", idx=v, n=4, cx=int(round(c[0])), cy=int(round(c[1])), size=STOMP_SZ))
    bx, by = ANCH["byp"]
    wg.append(dict(kind="chip", param="Footswitch", idx=0, n=4, x=int(round(bx)) - BYP_W // 2, y=int(round(by)) - BYP_H // 2,
                   w=BYP_W, h=BYP_H, img="chip_byp", text="BYPASS"))
    for k, p in enumerate(ENC_PARAMS):
        g = ANCH["gauge"][k]
        wg.append(dict(kind="gauge", param=p, cx=int(round(g[0])), cy=int(round(g[1])), size=28, strip="gauge_%d.png" % k,
                       frames=40))
    for k, p in enumerate(ENC_PARAMS):
        wg.append(dict(kind="enc", param=p, k=k))
    for p, name, opts, cx_, cy_, bw, off in CHIPS:
        n = len(opts)
        for k, t in enumerate(opts):
            wg.append(dict(kind="chip", param=p, idx=k, n=n, x=cx_ + off + k * (bw + 2), y=cy_, w=bw, h=CHIP_H,
                           img="chip_%s_%d" % (name.lower(), k), text=t))
    ox, oy, ow, oh = OUT_CELL
    wg.append(dict(kind="bar", param="Level", x=ox, y=oy, w=ow, h=oh))
    for (x, y, w, h, title, st, rows) in card_layouts("PEDAL"):
        for r, ((p, lab_), cell) in enumerate(zip(rows, card_cells(x, y, st, rows))):
            wg.append(dict(kind="ring", param=p, ci=r, style="small", box=cell))
    return wg


def page_widgets(tab_name):
    wg = []
    for (x, y, w, h, title, st, rows) in card_layouts(tab_name):
        for r, ((p, lab_), cell) in enumerate(zip(rows, card_cells(x, y, st, rows))):
            wg.append(dict(kind="ring", param=p, ci=r, style="big", box=cell))
    return wg


STYLES = {"small": SMALL, "big": BIG}


def widget_box(wd):
    k = wd["kind"]
    if k == "enc":
        return enc_boxes(wd["k"])[0]
    if k in ("stomp", "led", "gauge"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    if k == "ring":
        return wd["box"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_rects(tab_name, pad=8):
    """One Q-Link frame per card, fitted round its cells (the same gap on every side)."""
    out = []
    for (x, y, w, h, title, st, rows) in card_layouts(tab_name):
        cells = card_cells(x, y, st, rows)
        l = min(c[0] for c in cells) - pad
        t = min(c[1] for c in cells) - pad
        r = max(c[0] + c[2] for c in cells) + pad
        b = max(c[1] + c[3] for c in cells) + pad
        out.append((l, t, r - l, b - t))
    return out


def pedal_qrects(pad=6):
    cells = [enc_boxes(k)[0] for k in range(4)]
    ex0 = min(c[0] for c in cells) - pad
    ex1 = max(c[0] + c[2] for c in cells) + pad
    ey0 = min(c[1] for c in cells) - 2         # tight: the button labels sit just above
    ey1 = max(c[1] + c[3] for c in cells) + pad
    return ["%d %d %d %d" % (ex0, ey0, ex1 - ex0, ey1 - ey0)] + ["%d %d %d %d" % r for r in column_rects("PEDAL", 6)]


def page_qrects(tab_name):
    return ["%d %d %d %d" % r for r in column_rects(tab_name)]


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def ring_geom(st):
    """(ring x, ring y, text x, text y, text w, text h) inside a cell."""
    rx, ry = 4, (st["ch"] - st["ring"]) // 2
    tx = 4 + st["ring"] + 8
    return rx, ry, tx, st["ch"] // 2 - 4, st["cw"] - tx - 4, st["vh"]


def ring_cell_def(style_key, ci):
    st = STYLES[style_key]
    rx, ry, tx, ty, tw, th = ring_geom(st)
    strip = "ring_%s_%d.png" % (style_key, ci)
    children = [focus_child(st["cw"], st["ch"]),
                entry("knob", "Knob", knob_filmstrip_data(strip, 64), "%d %d %d %d" % (rx, ry, st["ring"], st["ring"]), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb((244, 247, 252)), float(st["vfs"]), just="left verticallyCentred"),
                      "%d %d %d %d" % (tx, ty, tw, th), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def enc_cell_def(k):
    cell, kn, val = enc_boxes(k)
    children = [focus_child(cell[2], cell[3]),
                entry("knob", "Knob", knob_filmstrip_data("enc_%d.png" % k, 127), "%d %d %d %d" % kn, "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb((38, 46, 60)), 22.0), "%d %d %d %d" % val, "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def bar_cell_def():
    ox, oy, ow, oh = OUT_CELL
    children = [focus_child(ow, oh),
                entry("bar", "Knob", knob_filmstrip_data("out_bar.png", 33, drag="Horizontal"), "0 0 %d %d" % (OUT_BAR[2], oh), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb((38, 46, 60)), 22.0, just="left verticallyCentred"),
                      "%d 0 %d %d" % (OUT_BAR[2] + 6, ow - OUT_BAR[2] - 6, oh), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def build_tui(tabs_spec, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff5e4330"                    # the desk's brown, so a late image never flashes grey
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))

    def children_for(widgets):
        ch = []
        seen = {}
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            x, y, w, h = widget_box(wd)
            bounds = "%d %d %d %d" % (x, y, w, h)
            nm = "%s %s" % (p, k)
            seen[nm] = seen.get(nm, 0) + 1
            if seen[nm] > 1:
                nm = "%s %d" % (nm, seen[nm])
            if k == "ring":
                ch.append(entry(nm, cell_name(wd["style"], wd["ci"]), obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k == "enc":
                ch.append(entry(nm, "enc_cell_%d" % wd["k"], obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k == "bar":
                ch.append(entry(nm, "out_cell", obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k in ("chip", "stomp"):
                if k == "chip":
                    on, off = wd["img"] + "_on.png", wd["img"] + "_off.png"
                else:
                    on, off = "stomp_%d_on.png" % wd["idx"], "stomp_off.png"
                ch.append(entry("%s %d" % (nm, wd["idx"]), "Button", button_data(on, off, wd["idx"], wd["n"]), bounds, "No", "Hide", "Always", remap=remap))
            elif k in ("led", "gauge"):
                strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                            ("numFrames", wd["frames"]), ("handleName", "Data"))
                ch.append(entry(nm + " " + wd["strip"], "Image", strip, bounds, "No", "Hide", "Always", remap=remap))
        return ch

    tabs = []
    for name, fk, sub, bg, widgets, rects in tabs_spec:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", sub),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 5), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, info in PINFO.items():
        ch = info.get("choices")
        if ch:
            replacements.append(obj(("key", H(n)), ("value", list(ch))))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def tab_columns(name):
    if name == "PEDAL":
        return [ENC_PARAMS] + [[p for p, _ in rows] for _, rows in PEDAL_CARDS]
    for n, fk, sub, cards in PAGES:
        if n == name:
            return [[p for p, _ in rows] for _, rows in cards]
    raise KeyError(name)


def build_qlinks():
    def qmap_cols(cols):
        """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = PN[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(tab_columns("PEDAL"))))]
    for n, fk, sub, cards in PAGES:
        entries.append(obj(("Tab", fk + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(tab_columns(n)))))
    entries.append(obj(("Tab", 6), ("SubTab", 1), ("Bank Direction", "Column"),
                       ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC)))))
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", qmap_cols(tab_columns("PEDAL"))))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
def norm_of(p):
    return float(PINFO[p].get("default", 0.0))


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        x, y, w, h = widget_box(wd)
        nv = norm_of(p)
        txt = PINFO[p].get("display", "")
        if k == "ring":
            st = STYLES[wd["style"]]
            fi = int(round(nv * 63))
            im.alpha_composite(frame(assets["ring_%s_%d.png" % (wd["style"], wd["ci"])], fi, 64), (x + 4, y + (st["ch"] - st["ring"]) // 2))
            rx, ry, tx, ty, tw, th = ring_geom(st)
            tracked(d, (x + tx, y + ty + th / 2), txt, font(FONT_SEMI, st["vfs"] - 3), (244, 247, 252, 255), track=0.4, anchor="lm")
        elif k == "enc":
            cell, kn, val = enc_boxes(wd["k"])
            im.alpha_composite(frame(assets["enc_%d.png" % wd["k"]], int(round(nv * 126)), 127), (x + kn[0], y + kn[1]))
            tracked(d, (x + val[0] + val[2] / 2, y + val[1] + val[3] / 2), txt, font(FONT_SEMI, 19), rgba((38, 46, 60)), track=0.4)
        elif k == "bar":
            im.alpha_composite(frame(assets["out_bar.png"], int(round(nv * 32)), 33), (x, y))
            tracked(d, (x + OUT_BAR[2] + 6, y + h / 2), txt, font(FONT_SEMI, 19), rgba((38, 46, 60)), track=0.4, anchor="lm")
        elif k in ("chip", "stomp"):
            n = wd["n"]
            on = int(round(nv * (n - 1))) == wd["idx"]
            if k == "chip":
                img = assets[wd["img"] + ("_on.png" if on else "_off.png")]
            else:
                img = assets["stomp_%d_on.png" % wd["idx"] if on else "stomp_off.png"]
            im.alpha_composite(img, (x, y))
        elif k in ("led", "gauge"):
            n = wd["frames"]
            fi = int(round(nv * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (x, y))
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    for p in params:
        PN[p["name"]] = p["index"]
        PINFO[p["name"]] = p
    need = set(ENC_PARAMS) | {"Footswitch", "Level", "Clean Route", "Bank", "Track Mode"}
    for n, fk, sub, cards in PAGES:
        for t, rows in cards:
            need |= {p for p, _ in rows}
    for t, rows in PEDAL_CARDS:
        need |= {p for p, _ in rows}
    need |= {c["param"] for c in bent_spec.SPEC["top"] + bent_spec.SPEC["bottom"]}
    missing = sorted(n for n in need if n not in PN)
    if missing:
        sys.exit("make_skin: parameters not in the plugin: %s" % ", ".join(missing))
    if PN["Footswitch"] != 87:
        sys.exit("make_skin: Footswitch is parameter %d, expected 87" % PN["Footswitch"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for k in range(4):
        save("enc_%d.png" % k, pointer_strip(k))
    save("stomp_off.png", Image.new("RGBA", (STOMP_SZ, STOMP_SZ), (0, 0, 0, 0)))
    for v in (1, 2, 3):
        save("stomp_%d_on.png" % v, stomp_patch(v))
        save("led_%d.png" % v, led_strip(v, (255, 255, 255) if v == 2 else (255, 236, 190)))
    for ci in range(4):
        save("ring_small_%d.png" % ci, ring_strip(SMALL["ring"], RGBY[ci], 64, 0.16))
        save("ring_big_%d.png" % ci, ring_strip(BIG["ring"], RGBY[ci], 64, 0.15))
        save("gauge_%d.png" % ci, ring_strip(28, RGBY[ci], 40, 0.22))
    save("out_bar.png", bar_strip(OUT_BAR[2], OUT_BAR[3], 33))
    for wd in pedal_widgets():
        if wd["kind"] == "chip":
            save(wd["img"] + "_on.png", chip(wd["text"], True, wd["w"], wd["h"]))
            save(wd["img"] + "_off.png", chip(wd["text"], False, wd["w"], wd["h"]))

    bgs = {"PEDAL": draw_pedal_tab()}
    for n, fk, sub, cards in PAGES:
        bgs[n] = draw_page(n)
    for n, im in bgs.items():
        im.convert("RGB").save(os.path.join(a.out, "bg_%s.png" % n.lower().replace(" ", "")), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {"enc_cell_%d" % k: enc_cell_def(k) for k in range(4)}
    cell_defs["out_cell"] = bar_cell_def()
    for sk in ("small", "big"):
        for ci in range(4):
            cell_defs[cell_name(sk, ci)] = ring_cell_def(sk, ci)

    def bgname(n):
        return "bg_%s.png" % n.lower().replace(" ", "")

    tabs_spec = [("PEDAL", 0, 0, bgname("PEDAL"), pedal_widgets(), pedal_qrects())]
    for n, fk, sub, cards in PAGES:
        tabs_spec.append((n, fk, sub, bgname(n), page_widgets(n), page_qrects(n)))
    tui = build_tui(tabs_spec, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for old in os.listdir(a.preview):
            if old.startswith("Hybridz - ") and old.endswith(".png"):
                os.remove(os.path.join(a.preview, old))
        for name, fk, sub, bg, wg, qr in tabs_spec:
            base = bgs[name]
            render_preview(base, wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Hybridz - %s.png" % name))
            render_preview(base, wg, assets).convert("RGB").save(os.path.join(a.preview, "Hybridz - %s (clean).png" % name))
        page = bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO)
        page.convert("RGB").save(os.path.join(a.preview, "Hybridz - BENT (clean).png"))
        fr = page.copy()
        fd = ImageDraw.Draw(fr, "RGBA")
        for qr_ in bent_board.qlink_rects():
            x, y, w, h = map(int, qr_.split())
            fd.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
        fr.convert("RGB").save(os.path.join(a.preview, "Hybridz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
