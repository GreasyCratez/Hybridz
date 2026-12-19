"""Hybridz face geometry, shared by the print (face_paint.py), the 3D bake (render_pedal.py) and the skin (make_skin.py).
No dependencies.

Face units = pixels of the 0.1.x flat face (612 wide x 510 tall, landscape like the real box), origin top left. The
positions were measured off the straight-on photo (briefs/Hybridz-ref, reference only, never shipped).
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 612, 510
PED_W = 5.71                          # inches across (145 mm)
PED_L = PED_W * FH / FW               # 4.76 deep (121 mm)
PED_H = 1.30                          # box height
UNIT = PED_W / FW                     # inches per face unit
CORNER_R = 34                         # the die-cast box's corner radius, face units
K = 612 / 704.0                       # photo pixels -> face units (the box is 704 x 587 at 18, 48 in the photo)


def photo(px, py):
    return (px - 18) * K, (py - 48) * K


# the four encoders on their frosted cloud (red, yellow, green, blue)
ENC_U = (126.0, 245.0, 363.0, 482.0)
ENC_V = 220.0
ENC_R = 36.0                          # the knurled black cap
ENC_H = 0.56                          # its height, inches
CLOUD_V = 228.0
CLOUD_R = 66.0
CLOUD_H = 0.075                       # how far the frosted panel stands off the face, inches
PILL_V, PILL_W, PILL_H = 276.0, 68.0, 28.0      # the value window printed in the cloud under each encoder
RGBY = [(236, 66, 64), (246, 188, 42), (74, 190, 100), (54, 148, 236)]

# footswitches by Footswitch value: 1 left, 2 centre (lower), 3 right; their LEDs
STOMPS = {1: (61.0, 372.0), 2: (306.0, 427.0), 3: (548.0, 372.0)}
LEDS = {1: (55.0, 434.0, 6.0), 2: (306.0, 377.0, 7.0), 3: (549.0, 434.0, 6.0)}      # u, v, lens radius
BYP = (404.0, 458.0)                  # the touch BYPASS key (skin only)

# the TFT (x, y, w, h) and where its four live gauges sit on it
TFT = (249.0, 36.0, 114.0, 117.0)
TFT_GAUGE_V = 89.0                    # from the screen's top
TFT_GAUGE_R = 13.0

# the ten page buttons (photo pixels)
BUTTONS = [(96, 104, "LFO/ENV"), (213, 104, "MOD"), (154, 145, "SAMPLE"), (95, 186, "SCOPE/UTIL"), (213, 186, "PRESET"),
           (523, 104, "OSC"), (640, 104, "LEVEL/\nTRACKER"), (581, 145, "FILTER"), (523, 186, "ADSR"), (640, 186, "FX")]
BUTTON_R = 13.5

# jack plugs standing out of the back wall (u, radius in inches, "dc" | "chrome")
JACKS = [(92.0, 0.13, "dc"), (357.0, 0.15, "chrome"), (514.0, 0.15, "chrome")]

MARK = (306.0, 482.5, 90.0)           # the Greasy.wtf mark: centre u, centre v, width
WORD_V = 338.0                        # the wordmark's centre line


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
