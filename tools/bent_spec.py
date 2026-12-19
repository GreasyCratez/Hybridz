"""bent_spec.py - Hybridz's BENT page: the synth pedal's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Hybridz's board).

The board is a small Cortex-M7 synth pedal: the M7 (480 MHz) does the pitch tracking and every voice, an audio codec
turns the guitar into numbers and the numbers back into sound, 32 MB of SDRAM holds the delay and the wave tables, a
QSPI flash holds the samples, an FPC connector feeds the colour TFT, four encoder headers carry the big knobs and four
small LED-ring drivers light them red, yellow, green and blue. The bends:
  SLIP       a bodge wire from the codec's clock to the M7        -> the tracker slips off the note
  CLOCK      a trimpot across the crystal                          -> the 480 MHz brain runs slow and ragged
  STUCK      an SDRAM data line shorted to ground                  -> stuck bits in the tables and the delay
  SPILL      a lead from the codec input to its output             -> the dry harmonics spill into the synth
  SCAN       a jumper on the QSPI flash's address lines            -> the sample and table scan wanders
  CROSS      two encoder header pins bridged                       -> the knobs talk to each other
  TRACK CAP  three timing caps taped by the tracker: Stock, Slow, Jumpy
  BEND       the toggle that switches all of it in (down = the stock pedal)
Pearl solder mask (white, with dark silkscreen lines instead of the family's white print), a chimera head in the
copper (lion mane, goat horns, a snake tail curling out), REV GC-63.

Q-Links in COLUMNS (the house direction): left column (bank 1) Slip, Clock, Stuck, Spill; right column (bank 2) Scan,
Cross, Track Cap, BEND. The two-column layout, the pearl mask, the dark silkscreen and the chimera are registered here
at import, so bent_board.py stays identical to the master.
"""

import math

from PIL import Image, ImageDraw

import bent_board as bb

# ---- pearl mask: white solder mask, dark silkscreen (the family's silkscreen is white, so it is swapped here) ------
bb.MASKS.setdefault("pearl", dict(sub=(186, 192, 202), pour=(228, 231, 236), hi=(212, 216, 224), hi2=(246, 248, 251),
                                  hatch=(150, 160, 180), panel=(30, 34, 42), line=(120, 128, 142), dim=(84, 92, 106),
                                  edge=(150, 158, 170), bevel=(252, 252, 254)))
INK_SILK = (40, 46, 60)
bb.SILK = INK_SILK
bb.PAINT = (34, 40, 58)                       # the marker notes are dark ink on the white mask
bb.silk_rect.__defaults__ = (4, 1.4, INK_SILK)
bb.silk_text.__defaults__ = (15, INK_SILK, False, "la")

_mascot_mask = bb.mascot_mask


def _chimera_mask(kind, x, y, s=1.0):
    """A chimera head: a lion's mane (scalloped), a goat's horns, a snake for a tail curling out of the mane."""
    if kind != "chimera":
        return _mascot_mask(kind, x, y, s)
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def tube(path, r0, r1):
        n = len(path)
        for i, (px_, py_) in enumerate(path):
            r = r0 + (r1 - r0) * i / (n - 1)
            ell(px_, py_, r, r)

    cx, cy = 110, 128
    ell(cx, cy, 64, 64)                                                    # the mane: a disc with a scalloped edge
    for k in range(18):
        a = math.radians(k * 20)
        ell(cx + 66 * math.cos(a), cy + 66 * math.sin(a), 16, 16)
    ell(cx, cy, 46, 50, 0)                                                 # a moat round the face
    ell(cx, cy + 4, 40, 44)                                                # the face
    ell(cx - 15, cy - 2, 7, 5, 0)                                          # eyes
    ell(cx + 15, cy - 2, 7, 5, 0)
    ell(cx, cy + 20, 8, 5, 0)                                              # nose
    ell(cx, cy + 32, 12, 4, 0)                                             # mouth
    for sgn in (-1, 1):                                                    # the goat's horns, curling back and out
        p = bb.bezier((cx + sgn * 24, cy - 40), (cx + sgn * 40, cy - 92), (cx + sgn * 96, cy - 104),
                      (cx + sgn * 94, cy - 62), 40)
        tube(p, 11, 3)
        for k in (8, 16, 24, 32):                                          # the ridges of the horn
            ex, ey = T(*p[k])
            dots.append((ex, ey, 1.6 * s))
        ell(cx + sgn * 40, cy - 50, 9, 14, 0)                              # an ear notch between horn and mane
    tail = bb.bezier((cx + 54, cy + 54), (cx + 112, cy + 70), (cx + 120, cy + 6), (cx + 82, cy + 12), 44)
    tail += bb.bezier((cx + 82, cy + 12), (cx + 60, cy + 16), (cx + 66, cy + 52), (cx + 90, cy + 46), 24)[1:]
    tube(tail, 9, 4)                                                       # the snake's body, a loop and a tip
    hx, hy = tail[-1]
    ell(hx + 8, hy - 2, 9, 7)                                              # its head
    ex, ey = T(hx + 11, hy - 4)
    dots.append((ex, ey, 1.6 * s))
    extras.append(([T(hx + 16, hy - 2), T(hx + 28, hy - 4), T(hx + 34, hy - 9)], 1.6 * s))     # a forked tongue
    extras.append(([T(hx + 28, hy - 4), T(hx + 35, hy + 1)], 1.6 * s))
    rim = [T(cx + 46 * math.cos(math.radians(a)), cy + 4 + 50 * math.sin(math.radians(a))) for a in range(0, 361, 12)]
    extras.append((rim, 2.0))                                              # a gold rim round the face
    return m, extras, dots


bb.mascot_mask = _chimera_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


_control_layout = bb.control_layout


def _layout_48(ctl, row, col):
    """The Track Cap segments at 50 px tall (the shared board draws them 40 px, under the 48 px touch minimum)."""
    out = _control_layout(ctl, row, col)
    for wd in out:
        if wd["kind"] == "bseg":
            wd["y"] -= 3
            wd["h"] = 50
    return out


bb.control_layout = _layout_48


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
MCU = (640, 290)         # the M7, a 100-pin flat pack
SDRAM = (520, 110)       # 32 MB of SDRAM
QSPI = (820, 110)        # the sample flash
CODEC = (480, 440)       # the audio codec
XTAL = (760, 214)        # the M7's crystal
RT = (808, 262)          # CLOCK: the trimpot across the crystal
TFT = (840, 556)         # the TFT's flat-cable connector
HDR = [(400, 372), (470, 372), (540, 372), (610, 372)]     # not used for pins; see headers()
LEDD = [(700 + 62 * k, 452) for k in range(4)]              # the four LED-ring drivers
ENC = [(430 + 100 * k, 516) for k in range(4)]              # the four encoder headers
LED_COL = [(226, 50, 54), (238, 190, 40), (60, 170, 80), (50, 120, 214)]


def qfp(d, cx, cy, size, lines):
    """A quad flat pack from above: pins on all four sides, a black body, a pin-1 dot, two printed lines."""
    n = 14
    half = size / 2
    for k in range(n):
        t = -half + size * (k + 0.5) / n
        for sgn in (-1, 1):
            d.rectangle([bb.P(cx + t - 1.3), bb.P(cy + sgn * half - (0 if sgn > 0 else 9)),
                         bb.P(cx + t + 1.3), bb.P(cy + sgn * half + (9 if sgn > 0 else 0))], fill=(196, 196, 192))
            d.rectangle([bb.P(cx + sgn * half - (0 if sgn > 0 else 9)), bb.P(cy + t - 1.3),
                         bb.P(cx + sgn * half + (9 if sgn > 0 else 0)), bb.P(cy + t + 1.3)], fill=(196, 196, 192))
    d.rectangle([bb.P(cx - half), bb.P(cy - half), bb.P(cx + half), bb.P(cy + half)], fill=(26, 26, 28),
                outline=(64, 64, 68), width=bb.PW(1))
    d.ellipse([bb.P(cx - half + 7), bb.P(cy - half + 7), bb.P(cx - half + 15), bb.P(cy - half + 15)], fill=(70, 70, 74))
    f = bb.sys_font("consolab.ttf", 16)
    for k, t in enumerate(lines):
        d.text((bb.P(cx + 4), bb.P(cy - 12 + k * 24)), t, font=f, fill=(206, 206, 200), anchor="mm")
    bb.silk_rect(d, (cx - half - 16, cy - half - 16, cx + half + 16, cy + half + 16), r=4)


def fpc(d, cx, cy, w):
    """A flat-cable connector for the TFT: a white housing, a row of gold contacts, a brown latch bar."""
    d.rectangle([bb.P(cx - w / 2), bb.P(cy - 9), bb.P(cx + w / 2), bb.P(cy + 9)], fill=(236, 234, 226),
                outline=(120, 118, 112), width=bb.PW(1))
    n = int(w / 6)
    for k in range(n):
        px = cx - w / 2 + 6 + k * (w - 12) / (n - 1)
        d.rectangle([bb.P(px - 1.2), bb.P(cy - 18), bb.P(px + 1.2), bb.P(cy - 9)], fill=(214, 172, 80))
    d.rectangle([bb.P(cx - w / 2 + 3), bb.P(cy - 1), bb.P(cx + w / 2 - 3), bb.P(cy + 6)], fill=(150, 96, 52))
    bb.silk_text(d, (cx - w / 2, cy + 14), "J1 TFT", 14)


def header(d, cx, cy, col, label):
    """A 1 x 4 pin header (the encoder's lead plugs on here) with a tinted LED-ring pad above it."""
    d.rectangle([bb.P(cx - 26), bb.P(cy - 7), bb.P(cx + 26), bb.P(cy + 7)], fill=(24, 24, 26), outline=(70, 70, 74),
                width=bb.PW(1))
    for k in range(4):
        px = cx - 19.5 + k * 13
        d.ellipse([bb.P(px - 3.2), bb.P(cy - 3.2), bb.P(px + 3.2), bb.P(cy + 3.2)], fill=(214, 172, 80))
    d.ellipse([bb.P(cx - 5), bb.P(cy - 24), bb.P(cx + 5), bb.P(cy - 14)], fill=col, outline=(30, 30, 34), width=bb.PW(1))
    bb.silk_text(d, (cx - 24, cy + 12), label, 13)


def parts(d, lyr):
    _ = lyr
    qfp(d, MCU[0], MCU[1], 112, ["M7", "480MHz"])
    bb.silk_text(d, (MCU[0] - 56, MCU[1] - 88), "U1", 14)
    bb.dip(d, SDRAM[0], SDRAM[1], 16, 150, 44, ["SDRAM", "32 MB"], print_size=14)
    bb.silk_text(d, (SDRAM[0] - 86, SDRAM[1] - 14), "U2", 14)
    bb.dip(d, QSPI[0], QSPI[1], 8, 96, 40, ["QSPI", "16 MB"], print_size=13)
    bb.silk_text(d, (QSPI[0] + 58, QSPI[1] - 14), "U3", 14)
    bb.dip(d, CODEC[0], CODEC[1], 8, 104, 40, ["CODEC", "24-BIT"], print_size=13)
    bb.silk_text(d, (CODEC[0] - 76, CODEC[1] - 14), "U4", 14)
    bb.crystal(d, XTAL[0], XTAL[1], "25.000")
    bb.silk_text(d, (XTAL[0] - 14, XTAL[1] - 34), "Y1", 13)
    bb.trimpot(d, RT[0], RT[1], 24, 30)
    bb.silk_text(d, (RT[0] - 14, RT[1] + 20), "RV1", 12)
    fpc(d, TFT[0], TFT[1], 150)
    for (hx, hy), col, lab in zip(ENC, LED_COL, ("ENC1", "ENC2", "ENC3", "ENC4")):
        header(d, hx, hy, col, lab)
    for (lx, ly), col, lab in zip(LEDD, LED_COL, ("DR1", "DR2", "DR3", "DR4")):
        bb.dip(d, lx, ly, 8, 46, 26, ["LED", "DRV"], socket=False, print_size=9)
        d.ellipse([bb.P(lx + 20), bb.P(ly - 22), bb.P(lx + 30), bb.P(ly - 12)], fill=col, outline=(30, 30, 34),
                  width=bb.PW(1))
        bb.silk_text(d, (lx - 14, ly + 22), lab, 12)
    bb.resistor(d, 380, 424, 312)
    bb.silk_text(d, (390, 286), "R7", 13)
    bb.ceramic(d, 590, 176, 9, "104")
    bb.ceramic(d, 612, 176, 9, "104")


def on_tape(d, lyr):
    _ = lyr
    # TRACK CAP: three timing caps taped above the tracker (Stock, Slow, Jumpy)
    for x, label, col in ((620, "10n", (196, 120, 40)), (704, "1u", (40, 60, 150)), (788, "47p", (200, 60, 50))):
        bb.film_box(d, x, 380, 46, 24, label, col)
        bb.leads(d, (x - 12, 392), (x - 16, 404), 2)
        bb.leads(d, (x + 12, 392), (x + 16, 404), 2)


PRODUCT = "Hybridz"
TABS = ["PEDAL", "SOUND", "MOD", "FX", "UTIL", "BENT"]
ACTIVE = 5
DEMO = {"Slip": (0.3, "30"), "Clock": (0.0, "0"), "Stuck": (0.15, "15"), "Spill": (0.4, "40"),
        "Scan": (0.55, "55"), "Cross": (0.0, "0"), "Track Cap": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="pearl",
    title="HYBRIDZ",
    rev="REV GC-63",
    mascot=("chimera", 600, 70, 1.3),
    seed=63,
    top=[
        dict(kind="knob", param="Slip", name="Slip", pad_dx=LPAD, to=(CODEC[0] + 56, CODEC[1] - 8),
             path=bb.route_hv(lpad(0), (CODEC[0] + 70, CODEC[1] - 30))),
        dict(kind="knob", param="Clock", name="Clock", pad_dx=LPAD, to=(RT[0] - 14, RT[1] + 6),
             path=[lpad(1), (480, lpad(1)[1]), (480, 232), (560, 232), (RT[0] - 14, RT[1] + 6)]),
        dict(kind="knob", param="Stuck", name="Stuck", pad_dx=LPAD, to=(SDRAM[0] - 76, SDRAM[1] + 20),
             path=bb.route_hv(lpad(2), (SDRAM[0] - 100, SDRAM[1] + 30))),
        dict(kind="knob", param="Spill", name="Spill", pad_dx=LPAD, to=(CODEC[0] - 60, CODEC[1] + 8),
             path=bb.route_hv(lpad(3), (CODEC[0] - 60, CODEC[1] + 14))),
    ],
    bottom=[
        dict(kind="knob", param="Scan", name="Scan", pad_dx=RPAD, to=(QSPI[0] + 50, QSPI[1] + 10),
             path=bb.route_hv(rpad(0), (QSPI[0] + 60, QSPI[1] + 10))),
        dict(kind="knob", param="Cross", name="Cross", pad_dx=RPAD, to=(ENC[3][0] + 26, ENC[3][1]),
             path=bb.route_hv(rpad(1), (ENC[3][0] + 34, ENC[3][1] - 20))),
        dict(kind="seg", param="Track Cap", name="Track Cap", options=["Stock", "Slow", "Jumpy"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(MCU[0] - 56, MCU[1] - 30), (MCU[0] - 120, MCU[1] - 30), (SDRAM[0] + 76, SDRAM[1] + 10)],        # M7 -> SDRAM
        [(MCU[0] + 56, MCU[1] - 20), (QSPI[0] - 52, QSPI[1] + 8)],                                           # M7 -> QSPI
        [(MCU[0] + 10, MCU[1] + 56), (MCU[0] + 10, 470), (TFT[0], 470), (TFT[0], TFT[1] - 22)],                                                      # M7 -> TFT
        [(MCU[0] - 56, MCU[1] + 30), (CODEC[0] + 52, CODEC[1] - 14)],                                        # M7 <-> codec
        [(XTAL[0] - 30, XTAL[1] + 4), (MCU[0] + 56, MCU[1] - 60)],                                           # crystal -> M7
        [(MCU[0] + 30, MCU[1] + 56), (LEDD[0][0] - 24, LEDD[0][1] - 10)],                                    # M7 -> LED drivers
        [(LEDD[0][0] + 24, LEDD[0][1]), (LEDD[3][0] - 24, LEDD[3][1])],
    ],
    parts=parts,
    tape=[(704, 384, 262, 46, 0.8, 63), (RT[0], RT[1] + 4, 56, 24, -6.0, 18)],
    on_tape=on_tape,
    wires=[
        ((CODEC[0] + 44, CODEC[1] - 24), (540, 400), (MCU[0] - 40, MCU[1] + 76), (MCU[0] - 58, MCU[1] + 20),
         (240, 200, 40)),                                                                                   # SLIP: codec clock -> M7
        ((SDRAM[0] + 20, SDRAM[1] + 26), (430, 230), (410, 340), (396, 316), (226, 60, 60)),               # STUCK: data line -> ground
        ((CODEC[0] - 34, CODEC[1] + 24), (440, 484), (520, 486), (CODEC[0] + 42, CODEC[1] + 24), (60, 120, 220)),  # SPILL: in -> out
    ],
    leads=[],
    glue=[(RT[0], RT[1] + 2, 30, 24)],
    kapton=[(QSPI[0] + 10, QSPI[1] + 40, 80, 14, -4, 21), (ENC[3][0] + 6, ENC[3][1] - 28, 70, 14, 5, 22)],
    notes=[
        (360, 40, "tracker slips", 19, -2),
        (790, 322, "480 MHz?!", 19, 3),
        (420, 180, "stuck bits", 19, -3),
        (340, 470, "harmonics spill", 19, 3),
        (760, 44, "scan the flash", 19, -2),
        (760, 596, "knobs talk", 19, -3),
        (640, 340, "slow / jumpy tracker", 19, 3, bb.PAINT_RED),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 604), (924, 600), (948, 588)]],
    skulls=[(1150, 120, 10)],
    stars=[(350, 140), (944, 380)],
    tag=(560, 420),
    legend=(350, 568),
)
