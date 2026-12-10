#!/usr/bin/env python3
"""Hybridz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The face follows the real polyphonic tracking-synth pedal (briefs/Hybridz-ref/photo_front.jpg): a satin off-white die-cast
box, wider than tall; two staggered clusters of five small black buttons round a small colour TFT; a frosted-white
"cloud" of four overlapping circles holding four big black matte encoders, each lit red / yellow / green / blue from
under its skirt; the squared pixel wordmark; chrome round footswitches (hex nut, washer, black cap) left, centre (lower,
with a white LED above it) and right; sparse pixel cross-stitch motifs in blue / yellow / green / red; jacks on the top
edge. Our spin, one idea: the cross-stitch becomes ours and the banana becomes our crate. The six stitched motifs are
crate-digging glyphs (a record with its label hole, a crate, a snake coil, a chimera head, two x's); the maker's yellow
logo is our crate; the wordmark is HYBRIDZ in the same squared blocky letters; GREASYCRATEZ sits where the maker's
name sits.

Every other page is a "TFT screen card" page: black glass cards with a thin bezel on the same off-white enclosure, a white
pixel-font header and four ring-gauge controls stacked red / yellow / green / blue (the colour says which encoder of the
pedal it was), top to bottom = the Key 61's Q-Link column.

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

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_PIX = os.path.join(HERE, "fonts", "Silkscreen-Bold.ttf")
FONT_PIXR = os.path.join(HERE, "fonts", "Silkscreen-Regular.ttf")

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
BODY_HI = (226, 233, 239)
BODY_LO = (206, 215, 223)
PRINT = (84, 94, 108)            # the grey caps-lock labels
PRINT_SOFT = (112, 122, 136)
WORD = (64, 72, 84)              # the wordmark: dark slate
CLOUD_HI, CLOUD_LO = (239, 243, 247), (230, 236, 241)
GLASS_TOP, GLASS_BOT = (16, 18, 26), (8, 9, 14)
RED = (226, 38, 43)
RGBY = [(236, 66, 64), (246, 188, 42), (74, 190, 100), (54, 148, 236)]      # red / yellow / green / blue, as lit
RGBY_NAME = [(240, 92, 88), (248, 200, 70), (104, 206, 128), (88, 168, 244)]  # a touch lighter for text on glass
STITCH_BLUE, STITCH_YEL, STITCH_GRN, STITCH_RED = (46, 104, 178), (224, 172, 24), (44, 150, 82), (200, 52, 58)
BG_TOP, BG_BOT = (44, 50, 58), (22, 25, 30)
SLATE = (74, 86, 102)
W, HT = 1280, 628
SS = 4

# Face geometry: the photo's enclosure (704 x 587 at x 18, y 48) scaled by K into a 612 x 510 box
K = 612 / 704.0
FACE_X, FACE_Y, FACE_W, FACE_H = 12, 50, 612, 510


def F(px, py):
    return (FACE_X + (px - 18) * K, FACE_Y + (py - 48) * K)


ENC_X = [138, 257, 375, 494]
ENC_CY = 270
ENC_SZ = 92                       # knob sprite
ENC_CELL_W, ENC_CELL_H = 112, 108
ENC_PILL_DY, ENC_PILL_H, ENC_PILL_W = 90, 18, 92
CLOUD_R, CLOUD_CY = 66, 278
STOMP_SZ = 80
STOMPS = {1: (73, 424), 2: (318, 482), 3: (560, 424)}        # Footswitch value -> centre (L, C, R)
LEDS = {1: (67, 480, 30), 2: (318, 445, 52), 3: (561, 480, 30)}  # centre + sprite size
BYP = (366, 500, 72, 30)           # the touch BYPASS chip (x, y, w, h)
TFT = (254, 78, 114, 124)
BUTTONS = [(96, 104, "LFO/ENV"), (213, 104, "MOD"), (154, 148, "SAMPLE"), (95, 192, "SCOPE/UTIL"), (213, 192, "PRESET"),
           (523, 104, "OSC"), (640, 104, "LEVEL/\nTRACKER"), (581, 148, "FILTER"), (523, 192, "ADSR"), (640, 192, "FX")]

# the right-hand box (the pedal's other pages as cards, plus the chips)
RB = (640, 50, 628, 510)
PCARD_W, PCARD_H, PCARD_Y = 186, 378, 66
PCARD_X = [660, 860, 1060]
SMALL = dict(ring=56, pitch=82, ch=74, vh=26, nfs=17, vfs=19, cw=168)
BIG = dict(ring=80, pitch=118, ch=106, vh=34, nfs=19, vfs=24, cw=268)
BIG_X = [28 + 312 * k for k in range(4)]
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
    """Polished or spun metal disc (RGBA, big x big): the room reflected round the angle, a lit top-left, spin lines."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))
    if spin:
        rng = np.random.default_rng(seed)
        rings = rng.normal(0, 1, 4096).astype(np.float32)
        idx = np.clip((rr / max(r, 1) * 4000).astype(np.int32), 0, 4095)
        b += 7 * rings[idx]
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
# Hardware sprites
# ------------------------------------------------------------------------------------------------------------------
def enc_strip(size=ENC_SZ, frames=64, sweep=270.0):
    """The pedal's encoder from above, as in the photo: a flat matte black cap standing on a silver-grey skirt that
    shows at the lower right, a soft contact shadow, a fine pale indicator line on the cap. (The coloured light under
    the skirt is in the background, so one strip serves all four.)"""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.37, c - big * 0.30, c + big * 0.43, c + big * 0.50], fill=(0, 0, 0, 120))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    # the skirt: a cylinder wall seen a little from above, the base ellipse at the lower right of the cap
    sx, sy = c + big * 0.035, c + big * 0.075
    sr = big * 0.375
    rr = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2)
    ang = np.arctan2(yy - sy, xx - sx)
    b = 176 + 50 * np.cos(ang - math.radians(-150)) - 30 * (rr / sr)
    skirt = np.stack([b * 0.96, b * 0.99, b * 1.03], -1)
    a = np.clip((sr - rr) * 1.5, 0, 1) * 255
    base = Image.alpha_composite(base, Image.fromarray(
        np.concatenate([np.clip(skirt, 0, 255), a[..., None]], -1).astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(base)
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], outline=(66, 72, 80, 220), width=SS)
    # the cap
    cx_, cy_ = c - big * 0.012, c - big * 0.03
    cr = big * 0.365
    d.ellipse([cx_ - cr - SS * 1.5, cy_ - cr - SS * 1.5 + SS, cx_ + cr + SS * 1.5, cy_ + cr + SS * 1.5 + SS * 2], fill=(10, 12, 14, 200))
    cap = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    rr2 = np.sqrt((xx - cx_) ** 2 + (yy - cy_) ** 2)
    shade = 24 + 12 * np.clip(1 - np.sqrt((xx - cx_ + cr * 0.4) ** 2 + (yy - cy_ + cr * 0.45) ** 2) / (cr * 1.1), 0, 1) ** 1.5
    cap_arr = np.stack([shade * 0.96, shade * 1.0, shade * 1.1], -1)
    a2 = np.clip((cr - rr2) * 1.5, 0, 1) * 255
    cap = Image.fromarray(np.concatenate([np.clip(cap_arr, 0, 255), a2[..., None]], -1).astype(np.uint8), "RGBA")
    base = Image.alpha_composite(base, cap)
    d = ImageDraw.Draw(base)
    d.ellipse([cx_ - cr, cy_ - cr, cx_ + cr, cy_ + cr], outline=(70, 76, 84, 255), width=int(SS * 1.1))
    base = glaze(base, "ellipse", [cx_ - cr * 0.78, cy_ - cr * 0.92, cx_ + cr * 0.1, cy_ - cr * 0.3], (255, 255, 255, 14))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        an = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(an), math.sin(an)
        dd.line([(cx_ + ux * cr * 0.52, cy_ + uy * cr * 0.52), (cx_ + ux * cr * 0.88, cy_ + uy * cr * 0.88)],
                fill=(120, 128, 140, 255), width=int(SS * 2.2))
        for p_ in ((cx_ + ux * cr * 0.52, cy_ + uy * cr * 0.52), (cx_ + ux * cr * 0.88, cy_ + uy * cr * 0.88)):
            dd.ellipse([p_[0] - SS * 1.3, p_[1] - SS * 1.3, p_[0] + SS * 1.3, p_[1] + SS * 1.3], fill=(120, 128, 140, 255))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size=STOMP_SZ, pressed=False):
    """Footswitch from above, as in the photo: a chrome washer, a hex nut on it (points left and right), a ring of
    chrome with a dark gap, then the matte black cap with its small notch at the lower right."""
    big = size * SS
    c = big / 2
    B = big * 0.84
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - B * 0.47 + SS * 3, c - B * 0.47 + SS * 6, c + B * 0.47 + SS * 3, c + B * 0.47 + SS * 6],
                               fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(B * 0.035)))
    im = Image.alpha_composite(im, metal(big, c, c, B * 0.48, base=150, amp=52, lobes=2, rot=-40, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - B * 0.48, c - B * 0.48, c + B * 0.48, c + B * 0.48], outline=(96, 102, 110, 255), width=SS)
    hx = hex_points(c, c, B * 0.465, 0)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hx, fill=255)
    nut = metal(big, c, c, B * 0.48, base=204, amp=52, lobes=3, rot=-30, spin=False)
    nut.putalpha(ImageChops.multiply(nut.getchannel("A"), m))
    nsh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(nsh).polygon([(x + SS, y + SS * 2) for x, y in hx], fill=(0, 0, 0, 100))
    im = Image.alpha_composite(im, nsh.filter(ImageFilter.GaussianBlur(SS * 1.5)))
    im = Image.alpha_composite(im, nut)
    d = ImageDraw.Draw(im)
    d.polygon(hx, outline=(100, 106, 114, 255))
    for k in range(6):
        im = glaze(im, "line", [hx[k], (c + (hx[k][0] - c) * 0.86, c + (hx[k][1] - c) * 0.86)], (255, 255, 255, 80), SS)
    d = ImageDraw.Draw(im)
    d.ellipse([c - B * 0.385, c - B * 0.385, c + B * 0.385, c + B * 0.385], fill=(70, 74, 80, 255))
    im = Image.alpha_composite(im, metal(big, c, c, B * 0.365, base=186, amp=70, lobes=2, rot=140, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - B * 0.30, c - B * 0.30, c + B * 0.30, c + B * 0.30], fill=(58, 62, 68, 255))
    im = Image.alpha_composite(im, metal(big, c, c, B * 0.285, base=206, amp=44, lobes=2, rot=-40, spin=False))
    dy = SS * 2 if pressed else 0
    capr = big * (0.2 if not pressed else 0.19)
    d = ImageDraw.Draw(im)
    d.ellipse([c - capr - SS, c - capr - SS + dy, c + capr + SS, c + capr + SS + dy], fill=(20, 22, 26, 255))
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    shade = 28 + 14 * np.clip(1 - np.sqrt((xx - c + capr * 0.4) ** 2 + (yy - c - dy + capr * 0.45) ** 2) / (capr * 1.2), 0, 1)
    cap_arr = np.stack([shade * 0.96, shade, shade * 1.08], -1)
    a2 = np.clip((capr - np.sqrt((xx - c) ** 2 + (yy - c - dy) ** 2)) * 1.5, 0, 1) * 255
    im = Image.alpha_composite(im, Image.fromarray(np.concatenate([np.clip(cap_arr, 0, 255), a2[..., None]], -1).astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(im)
    d.ellipse([c - capr, c - capr + dy, c + capr, c + capr + dy], outline=(86, 92, 100, 255), width=SS)
    d.rectangle([c + B * 0.275, c + B * 0.065 + dy, c + B * 0.335, c + B * 0.115 + dy], fill=(24, 24, 28, 255))   # the notch
    return downsample(im, size, size)


def led_strip(size, which, tint=(255, 255, 255)):
    """A 4-frame strip bound to Footswitch (Bypass / Left / Centre / Right): the LED is lit only in frame `which`."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * 4), (0, 0, 0, 0))
    for fi in range(4):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        lit = fi == which
        if lit:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.30, c - big * 0.30, c + big * 0.30, c + big * 0.30], fill=rgba(tint, 170))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
        d = ImageDraw.Draw(im)
        r = big * (0.13 if lit else 0.115)
        if which == 2:                                              # the centre one is a bare bright LED
            d.ellipse([c - r, c - r, c + r, c + r], fill=rgba(tint) if lit else (206, 214, 222, 255))
            if lit:
                d.ellipse([c - r * 0.55, c - r * 0.55, c + r * 0.55, c + r * 0.55], fill=(255, 255, 255, 255))
        else:                                                       # the side ones are small recessed chrome dots
            sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(sh).ellipse([c - r * 1.5 + SS, c - r * 1.5 + SS * 2, c + r * 1.5 + SS, c + r * 1.5 + SS * 2], fill=(0, 0, 0, 90))
            im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 1.5)))
            im = Image.alpha_composite(im, metal(big, c, c, r * 1.45, base=150, amp=50, lobes=2, rot=-40, spin=False))
            d = ImageDraw.Draw(im)
            d.ellipse([c - r, c - r, c + r, c + r], fill=rgba(tint) if lit else (150, 160, 170, 255))
        im = glaze(im, "ellipse", [c - r * 0.6, c - r * 0.75, c - r * 0.05, c - r * 0.2], (255, 255, 255, 140))
        strip.paste(downsample(im, size, size), (0, fi * size))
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
    """The OUT level (ours): a horizontal bar, a slate fill, a bright handle. Dragged sideways."""
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        big = Image.new("RGBA", (w * 3, h * 3), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        d.rounded_rectangle([0, h * 3 * 0.30, w * 3 - 1, h * 3 * 0.70], radius=h * 0.2 * 3, fill=(176, 188, 202, 255))
        fx = 6 + (w * 3 - 12) * v
        d.rounded_rectangle([0, h * 3 * 0.30, fx, h * 3 * 0.70], radius=h * 0.2 * 3, fill=rgba(SLATE))
        d.ellipse([fx - h * 1.3, h * 1.5 - h * 1.3, fx + h * 1.3, h * 1.5 + h * 1.3], fill=(244, 247, 250, 255), outline=rgba(SLATE), width=6)
        strip.paste(downsample(big, w, h), (0, fi * h))
    return strip


def chip(text, on, w, h, size=16):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2, fill=rgba(WORD), outline=rgba(WORD), width=SS)
    else:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2, fill=(240, 244, 248, 255), outline=(150, 162, 176, 255), width=int(SS * 1.5))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, size * SS), (246, 248, 250, 255) if on else rgba(PRINT), track=SS * 1.0)
    return downsample(big, w, h)


def push_button(im, cx, cy, r=14):
    """A small black round push button from above: contact shadow, matte cap, a pale rim light at the top left."""
    big = Image.new("RGBA", (r * 2 * 4 + 40, r * 2 * 4 + 40), (0, 0, 0, 0))
    c = big.width / 2
    d = ImageDraw.Draw(big)
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - r * 4 + 6, c - r * 4 + 14, c + r * 4 + 6, c + r * 4 + 14], fill=(30, 40, 56, 110))
    big = Image.alpha_composite(big, sh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(big)
    d.ellipse([c - r * 4 - 4, c - r * 4 - 4, c + r * 4 + 4, c + r * 4 + 4], fill=(186, 196, 206, 255))          # the recess
    d.ellipse([c - r * 4, c - r * 4, c + r * 4, c + r * 4], fill=(26, 30, 36, 255))
    yy, xx = np.mgrid[0:big.height, 0:big.width].astype(np.float32)
    sheen = np.clip(1 - np.sqrt((xx - c + r * 1.4) ** 2 + (yy - c + r * 1.6) ** 2) / (r * 4.2), 0, 1) ** 1.6 * 26
    arr = np.asarray(big, np.float32).copy()
    msk = arr[..., 3] > 200
    for ch_ in range(3):
        arr[..., ch_] = np.where(msk & (arr[..., ch_] < 90), arr[..., ch_] + sheen, arr[..., ch_])
    big = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(big)
    d.ellipse([c - r * 4, c - r * 4, c + r * 4, c + r * 4], outline=(62, 70, 80, 255), width=3)
    sm = downsample(big, big.width // 4, big.height // 4)
    im.alpha_composite(sm, (int(cx - sm.width / 2), int(cy - sm.height / 2)))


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


def wordmark(word, u, col, gap=1):
    cols = sum(len(GLYPHS[ch][0]) for ch in word) + gap * (len(word) - 1)
    im = Image.new("RGBA", (cols * u + 2, 8 * u + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 0
    for ch in word:
        g = GLYPHS[ch]
        for ry, row in enumerate(g):
            for rx, v in enumerate(row):
                if v == "#":
                    d.rectangle([x + rx * u, ry * u, x + rx * u + u - 1, ry * u + u - 1], fill=rgba(col))
        x += (len(g[0]) + gap) * u
    return im


# ------------------------------------------------------------------------------------------------------------------
# Cross-stitch motifs (cells of 3 px, each a 2 x 2 px stitch), ours: a record, a crate, a snake, a chimera, two x's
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


def stitch(im, cx, cy, cells, col, alpha=232):
    d = ImageDraw.Draw(im, "RGBA")
    for (x, y) in cells:
        px, py = int(cx + x * 3), int(cy + y * 3)
        d.rectangle([px - 1, py - 1, px, py], fill=rgba(col, alpha))


# ------------------------------------------------------------------------------------------------------------------
# Enclosure, cloud, TFT, face
# ------------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, radius=30, seed=1):
    """Rounded die-cast box in satin powder coat: a soft shadow, a faint vertical shade, fine grain, a top-left edge light."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 8, x0 + w + 3, y0 + h + 8], radius=radius, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    body = np.array(linear(w, h, BODY_HI, BODY_LO, 100), np.float32)
    rng = np.random.default_rng(seed)
    body += rng.normal(0, 1.4, (h, w)).astype(np.float32)[..., None]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    body += (np.exp(-(((xx - w * 0.25) / (w * 0.6)) ** 2 + ((yy - h * 0.05) / (h * 0.55)) ** 2)) * 7)[..., None]
    body_im = Image.fromarray(np.clip(body + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body_im, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=(168, 180, 193, 170), width=2)
    hl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([x0 + 2, y0 + 2, x0 + w - 3, y0 + h - 3], radius=radius - 2, outline=(255, 255, 255, 150), width=2)
    hm = Image.new("L", im.size, 0)
    ImageDraw.Draw(hm).polygon([(x0, y0), (x0 + w * 0.8, y0), (x0, y0 + h * 0.6)], fill=255)
    hl.putalpha(ImageChops.multiply(hl.getchannel("A"), hm.filter(ImageFilter.GaussianBlur(40))))
    im.alpha_composite(hl)


def cloud(im):
    """The frosted translucent white panel: four overlapping circles, a soft shadow, a milky body, a bright top edge and
    the coloured light of each encoder glowing out from under its skirt."""
    S = 3
    cw, chh = FACE_W, 190
    ox, oy = FACE_X, CLOUD_CY - CLOUD_R - 12
    m = Image.new("L", (cw * S, chh * S), 0)
    md = ImageDraw.Draw(m)
    for ex in ENC_X:
        cx, cy = (ex - ox) * S, (CLOUD_CY - oy) * S
        md.ellipse([cx - CLOUD_R * S, cy - CLOUD_R * S, cx + CLOUD_R * S, cy + CLOUD_R * S], fill=255)
    m = downsample(m, cw, chh)
    sh = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    sh.putalpha(m.point(lambda v: int(v * 0.13)))
    sh = sh.filter(ImageFilter.GaussianBlur(4))
    im.alpha_composite(sh, (ox, oy + 4))
    body = linear(cw, chh, CLOUD_HI, CLOUD_LO, 100).convert("RGBA")
    body.putalpha(m)
    im.alpha_composite(body, (ox, oy))
    edge = ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(5)))
    rim = Image.new("RGBA", (cw, chh), (255, 255, 255, 0))
    rim.putalpha(edge.point(lambda v: int(v * 0.8)))
    im.alpha_composite(rim.filter(ImageFilter.GaussianBlur(0.8)), (ox, oy))
    lo = Image.new("RGBA", (cw, chh), (176, 188, 202, 0))
    lo.putalpha(ImageChops.subtract(m.filter(ImageFilter.MaxFilter(3)), m).point(lambda v: int(v * 0.6)))
    im.alpha_composite(lo, (ox, oy))
    for ex, col in zip(ENC_X, RGBY):
        glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([ex - 20, ENC_CY - 20 + 8, ex + 50, ENC_CY + 52], fill=rgba(col, 0))
        gd.ellipse([ex - 38, ENC_CY - 30, ex + 46, ENC_CY + 54], fill=rgba(col, 105))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))
        ring = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([ex - 36, ENC_CY - 34, ex + 38, ENC_CY + 38], fill=rgba(col, 205))
        im.alpha_composite(ring.filter(ImageFilter.GaussianBlur(1.2)))


def draw_tft(im):
    x, y, w, h = TFT
    soft_shadow(im, [x + 1, y + 4, x + w + 3, y + h + 6], 70, 4, "rr", 10)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x - 3, y - 3, x + w + 3, y + h + 3], radius=11, fill=(44, 50, 60, 255))
    g = linear(w, h, (20, 22, 30), (8, 9, 14), 100).convert("RGBA")
    mk = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, w - 1, h - 1], radius=9, fill=255)
    im.paste(g, (x, y), mk)
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([x + 7, y + 7, x + 10, y + 10], fill=(255, 255, 255, 220))
    tracked(d, (x + w / 2, y + 17), "HYBRIDZ", font(FONT_PIX, 15), (246, 248, 252, 255), track=0.5)
    d.line([(x + 6, y + 31), (x + w - 6, y + 31)], fill=(80, 84, 110, 180), width=1)
    pts = [(0, 0.55), (0.1, 0.5), (0.18, 0.5), (0.26, 0.6), (0.33, 0.55), (0.5, 0.12), (0.65, 0.78), (0.8, 0.1), (0.92, 0.7), (1.0, 0.45)]
    px0, px1, py0, py1 = x + 10, x + w - 10, y + 40, y + 78
    line = [(px0 + (px1 - px0) * a, py0 + (py1 - py0) * b) for a, b in pts]
    d.line(line, fill=(238, 244, 252, 255), width=2, joint="curve")
    for k in range(1, 4):
        gx = px0 + (px1 - px0) * k / 4
        d.line([(gx, py0 - 2), (gx, py1 + 2)], fill=(70, 74, 100, 120), width=1)
    pitch = w / 4.0
    for k in range(4):
        tracked(d, (x + pitch * (k + 0.5), y + h - 13), str(k + 1), font(FONT_PIX, 15), rgba(RGBY_NAME[k]), track=0)
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).polygon([(x + 4, y + 4), (x + w * 0.6, y + 4), (x + 4, y + h * 0.5)], fill=(255, 255, 255, 12))
    im.alpha_composite(gl)


def jack_chrome(im, cx, y_top, y_bot, w=24):
    """A jack's chrome plug barrel standing up out of the top edge."""
    big = Image.new("RGBA", (w * SS, (y_bot - y_top) * SS), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:big.height, 0:big.width].astype(np.float32)
    u = xx / big.width
    b = 90 + 150 * np.sin(np.clip(u, 0, 1) * math.pi * 0.95 + 0.15) - 20 * u
    b += 20 * np.sin(yy / big.height * math.pi * 3)
    arr = np.clip(np.stack([b, b * 1.01, b * 1.05], -1), 0, 255)
    m = Image.new("L", big.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, big.width - 1, big.height - 1], radius=4 * SS, fill=255)
    big = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    big.putalpha(m)
    nut = downsample(big, w, y_bot - y_top)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([cx - w // 2 + 3, y_top + 3, cx + w // 2 + 3, y_bot + 3], radius=4, fill=(0, 0, 0, 130))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    im.alpha_composite(nut, (int(cx - w // 2), int(y_top)))


def crate_logo(im, cx, cy):
    """Our crate, in the small yellow mark's place (the maker's banana sits here on the real pedal)."""
    d = ImageDraw.Draw(im, "RGBA")
    col, dk = (242, 190, 36), (150, 108, 14)
    d.ellipse([cx - 8, cy - 15, cx + 8, cy + 1], outline=rgba(dk), width=2)
    d.ellipse([cx - 2, cy - 9, cx + 2, cy - 5], fill=rgba(dk))
    d.rounded_rectangle([cx - 14, cy - 3, cx + 14, cy + 14], radius=2, fill=rgba(col), outline=rgba(dk), width=2)
    for k in (-1, 1):
        d.line([(cx + k * 5, cy - 3), (cx + k * 5, cy + 14)], fill=rgba(dk), width=1)
    d.line([(cx - 14, cy + 5), (cx + 14, cy + 5)], fill=rgba(dk), width=1)


def draw_face(im):
    x0, y0, w, h = FACE_X, FACE_Y, FACE_W, FACE_H
    cx = x0 + w / 2
    jack_chrome(im, F(432, 0)[0], y0 - 34, y0 + 6, 30)
    jack_chrome(im, F(612, 0)[0], y0 - 34, y0 + 6, 30)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([F(124, 0)[0] - 13, y0 - 40, F(124, 0)[0] + 13, y0 + 6], radius=6, fill=(30, 32, 36, 255))     # the DC plug
    enclosure(im, x0, y0, w, h, radius=30, seed=7)
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_MED, 15)
    for txt, px in (("9V DC", 131), ("USB", 185), ("MIDI", 336), ("WET", 415), ("DRY", 545)):
        tracked(d, (F(px, 0)[0], y0 + 13), txt, lab, rgba(PRINT_SOFT), track=1.2)
    crate_logo(im, F(40, 0)[0] + 2, F(0, 80)[1])
    # the encoders' cloud
    cloud(im)
    d = ImageDraw.Draw(im, "RGBA")
    for ex in ENC_X:        # the engraved value windows live inside the cloud
        pill = Image.new("RGBA", (ENC_PILL_W * 3, ENC_PILL_H * 3), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle([0, 0, ENC_PILL_W * 3 - 1, ENC_PILL_H * 3 - 1], radius=ENC_PILL_H * 1.5, fill=(200, 210, 222, 140))
        im.alpha_composite(downsample(pill, ENC_PILL_W, ENC_PILL_H), (ex - ENC_PILL_W // 2, ENC_CY + ENC_PILL_DY - ENC_SZ // 2 + 0))
    # buttons and their labels
    draw_tft(im)
    for px, py, name in BUTTONS:
        bx, by = F(px, py)
        push_button(im, bx, by, 14)
        d = ImageDraw.Draw(im, "RGBA")
        lines = name.split("\n")
        for k, t in enumerate(lines):
            tracked(d, (bx, by + 27 + k * 15), t, lab, rgba(PRINT), track=0.9)
    # wordmark (our name, the same squared lettering) with a faint printed highlight
    wm = wordmark("HYBRIDZ", 3, WORD)
    wx, wy = int(cx - wm.width / 2), int(F(0, 445)[1] - wm.height / 2)
    hi = wordmark("HYBRIDZ", 3, (255, 255, 255))
    hi.putalpha(hi.getchannel("A").point(lambda v: v // 2))
    im.alpha_composite(hi, (wx + 1, wy + 1))
    im.alpha_composite(wm, (wx, wy))
    # the six stitched motifs
    for (px, py), cells, col in (((196, 468), cells_record(), STITCH_BLUE), ((512, 466), cells_crate(), STITCH_YEL),
                                 ((253, 512), cells_x(), STITCH_GRN), ((219, 573), cells_snake(), STITCH_RED),
                                 ((558, 512), cells_chimera(), STITCH_RED), ((553, 595), cells_x(), STITCH_BLUE)):
        mx, my = F(px, py)
        stitch(im, mx, my, cells, col, 255)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (cx, F(0, 615)[1]), "GREASYCRATEZ", font(FONT_SEMI, 15), rgba(PRINT_SOFT), track=2.6)
    for k, (sx, sy) in enumerate(((F(52, 0)[0], F(0, 606)[1]), (F(690, 0)[0], F(0, 606)[1]))):      # corner screws, as in the photo's rim
        pass


def box_panel(im, x0, y0, w, h, seed):
    enclosure(im, x0, y0, w, h, radius=26, seed=seed)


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

# the right-hand chips on the PEDAL tab: (param, printed label, options as buttons, x, y, per-button width)
CHIPS = [("Clean Route", "ROUTE", ["MIX", "FTR", "FX", "TRU"], 662, 468, 50),
         ("Bank", "BANK", ["A", "B", "C"], 962, 468, 46),
         ("Track Mode", "MODE", ["FULL", "GTR", "BASS"], 662, 506, 62)]
OUT_BAR = (1010, 506, 150, 26)           # the OUT level bar (ours); its value label sits to the right
OUT_CELL = (1010, 506, 236, 26)


def card_cells(x, y, cards_style, rows):
    """Cell boxes (x, y, w, h) of a card's rows."""
    st = cards_style
    cx0 = x + (BIGCARD_PAD if st is BIG else 10)
    cy0 = y + 44
    return [(cx0, cy0 + r * st["pitch"], st["cw"], st["ch"]) for r in range(len(rows))]


BIGCARD_PAD = 10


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
    """A card page: the enclosure across the screen with four glass cards."""
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    enclosure(im, 12, 8, 1256, 612, radius=30, seed=sum(map(ord, tab_name)))
    draw_cards(im, tab_name)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (640, 590), "HYBRIDZ   •   %s   •   GREASYCRATEZ" % tab_name, font(FONT_SEMI, 15), rgba(PRINT_SOFT), track=2.4)
    stitch(im, 66, 592, cells_x(), STITCH_BLUE)
    stitch(im, 1214, 592, cells_x(), STITCH_RED)
    stitch(im, 100, 592, cells_record(), STITCH_BLUE, 200)
    stitch(im, 1180, 592, cells_crate(), STITCH_YEL, 200)
    return im


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_face(im)
    x, y, w, h = RB
    box_panel(im, x, y, w, h, 21)
    draw_cards(im, "PEDAL")
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 16)
    for p, name, opts, cx_, cy_, bw in CHIPS:
        tracked(d, (cx_, cy_ + 15), name, lab, rgba(PRINT), track=1.6, anchor="lm")
    tracked(d, (962, 506 + 15), "OUT", lab, rgba(PRINT), track=1.6, anchor="lm")
    tracked(d, (x + w / 2, 546), "OUT is ours, not on the pedal", font(FONT_MED, 15), rgba(PRINT_SOFT), track=0.8)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Widgets (one table for the TUI and the previews)
# ------------------------------------------------------------------------------------------------------------------
def cell_name(style_key, ci):
    return "ring_%s_%d" % (style_key, ci)


def pedal_widgets():
    wg = []
    for k, (p, cx) in enumerate(zip(ENC_PARAMS, ENC_X)):
        wg.append(dict(kind="enc", param=p, cx=cx, cy=ENC_CY))
    for v, (cx, cy) in STOMPS.items():
        wg.append(dict(kind="stomp", param="Footswitch", idx=v, n=4, cx=cx, cy=cy, size=STOMP_SZ))
    for v, (cx, cy, sz) in LEDS.items():
        wg.append(dict(kind="led", param="Footswitch", cx=cx, cy=cy, size=sz, strip="led_%d.png" % v, frames=4))
    bx, by, bw, bh = BYP
    wg.append(dict(kind="chip", param="Footswitch", idx=0, n=4, x=bx, y=by, w=bw, h=bh, img="chip_byp", text="BYPASS"))
    for k, ex in enumerate(ENC_X):
        pass
    tx, ty, tw, th = TFT
    pitch = tw / 4.0
    for k, p in enumerate(ENC_PARAMS):
        wg.append(dict(kind="gauge", param=p, cx=int(tx + pitch * (k + 0.5)), cy=ty + 78 + 17, size=28, strip="gauge_%d.png" % k, frames=40))
    for p, name, opts, cx_, cy_, bw_ in CHIPS:
        n = len(opts)
        off = cx_ + (60 if name == "ROUTE" else 46 if name == "BANK" else 52)
        for k, t in enumerate(opts):
            wg.append(dict(kind="chip", param=p, idx=k, n=n, x=off + k * (bw_ + 2), y=cy_, w=bw_, h=30,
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
        return wd["cx"] - ENC_CELL_W // 2, wd["cy"] - ENC_SZ // 2, ENC_CELL_W, ENC_CELL_H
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


def pedal_qrects():
    ex0 = ENC_X[0] - ENC_CELL_W // 2 - 8
    ex1 = ENC_X[3] + ENC_CELL_W // 2 + 8
    ey0 = ENC_CY - ENC_SZ // 2 - 8
    ey1 = ENC_CY - ENC_SZ // 2 + ENC_CELL_H + 8
    return ["%d %d %d %d" % (ex0, ey0, ex1 - ex0, ey1 - ey0)] + ["%d %d %d %d" % r for r in column_rects("PEDAL")]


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


def enc_cell_def():
    children = [focus_child(ENC_CELL_W, ENC_CELL_H),
                entry("knob", "Knob", knob_filmstrip_data("enc_knob.png", 64), "%d 0 %d %d" % ((ENC_CELL_W - ENC_SZ) // 2, ENC_SZ, ENC_SZ), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb((52, 62, 76)), 17.0),
                      "%d %d %d %d" % ((ENC_CELL_W - ENC_PILL_W) // 2, ENC_PILL_DY, ENC_PILL_W, ENC_PILL_H), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def bar_cell_def():
    ox, oy, ow, oh = OUT_CELL
    children = [focus_child(ow, oh),
                entry("bar", "Knob", knob_filmstrip_data("out_bar.png", 33, drag="Horizontal"), "0 0 %d %d" % (OUT_BAR[2], oh), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb((52, 62, 76)), 18.0, just="left verticallyCentred"),
                      "%d 0 %d %d" % (OUT_BAR[2] + 10, ow - OUT_BAR[2] - 10, oh), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def build_tui(tabs_spec, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff141312"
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
                ch.append(entry(nm, "enc_cell", obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k == "bar":
                ch.append(entry(nm, "out_cell", obj(("version", 1), ("handleName", "Data")), bounds, "Yes", "Hide", "Always", remap=remap))
            elif k in ("chip", "stomp"):
                if k == "chip":
                    on, off = wd["img"] + "_on.png", wd["img"] + "_off.png"
                else:
                    on, off = "stomp_on.png", "stomp_off.png"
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
            tracked(d, (x + tx, y + ty + th / 2), txt, font(FONT_SEMI, st["vfs"]), (244, 247, 252, 255), track=0.4, anchor="lm")
        elif k == "enc":
            fi = int(round(nv * 63))
            im.alpha_composite(frame(assets["enc_knob.png"], fi, 64), (x + (ENC_CELL_W - ENC_SZ) // 2, y))
            tracked(d, (x + ENC_CELL_W / 2, y + ENC_PILL_DY + ENC_PILL_H / 2), txt, font(FONT_SEMI, 17), rgba((52, 62, 76)), track=0.4)
        elif k == "bar":
            im.alpha_composite(frame(assets["out_bar.png"], int(round(nv * 32)), 33), (x, y))
            tracked(d, (x + OUT_BAR[2] + 10, y + h / 2), txt, font(FONT_SEMI, 18), rgba((52, 62, 76)), track=0.4, anchor="lm")
        elif k in ("chip", "stomp"):
            n = wd["n"]
            on = int(round(nv * (n - 1))) == wd["idx"]
            if k == "chip":
                img = assets[wd["img"] + ("_on.png" if on else "_off.png")]
            else:
                img = assets["stomp_on.png" if on else "stomp_off.png"]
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

    save("enc_knob.png", enc_strip())
    save("stomp_off.png", stomp())
    save("stomp_on.png", stomp(pressed=True))
    for v, (cx, cy, sz) in LEDS.items():
        save("led_%d.png" % v, led_strip(sz, v, (255, 255, 255) if v == 2 else (255, 244, 214)))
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

    cell_defs = {"enc_cell": enc_cell_def(), "out_cell": bar_cell_def()}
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
