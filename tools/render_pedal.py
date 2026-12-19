"""Optional art bake: blender -b -P tools/render_pedal.py [-- --draft] [-- --pressed] [-- --desk] [-- --dry] [-- --cpu]
(Blender 5.x), after python tools/face_paint.py and python tools/desk_wood.py.

The normal MPC build uses this script's checked-in results in tools/chassis/:
  pedal.png          the plate, 1280 x 628, RGBA on a transparent film with the pedal's own shadow (make_skin.py lays
                     it over the desk and the deck)
  pedal_pressed.png  --pressed: the same with all three footswitch plungers down (make_skin.py cuts the switches out)
  desk.png           --desk: the butcher-block desk alone under the same lights, the background of every page
  anchors.json       where every live part sits on the screen
All geometry, materials and lighting are original. Positions are in face_geom.py. Same route as Prismz 0.1.1 / Junkz
0.2.0 (handbook pedal-3d-process.md, desk-and-margins.md). --dry prints where the box lands and renders nothing.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
DESK = "--desk" in ARGS
DRY = "--dry" in ARGS
PRESSED = "--pressed" in ARGS
CPU = "--cpu" in ARGS             # when the graphics card is full
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
SW, SH = 1280, 628


def arg(name, default):
    return float(next((a.split("=")[1] for a in ARGS if a.startswith("--%s=" % name)), default))


OUTNAME = "desk.png" if DESK else ("pedal_pressed.png" if PRESSED else ("pedal_draft.png" if DRAFT else "pedal.png"))
TILT = math.radians(arg("tilt", 12.0))
DIST = arg("dist", 24.8)
LENS = arg("lens", 70.0)
CAMX = arg("camx", 3.55)
SHX = arg("shx", -0.0455)
SHY = arg("shy", 0.0245)
KEY = arg("key", 1.0)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 220
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in () if CPU else ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.film_transparent = not DESK
scene.render.image_settings.color_mode = "RGB" if DESK else "RGBA"
scene.world = bpy.data.worlds.new("Soft studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.42, 0.44, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def material(name, color, metal=0.0, rough=0.4, coat=0.0, sss=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.08
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = (0.08, 0.07, 0.06)
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
    return m


def image(name, noncolor=False):
    im = bpy.data.images.load(str(OUT / name))
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    return im


POWDER = srgb((216, 224, 231))     # the powder coat: the middle of the print's ground


def printed(name, rough, coat, glow=0.0, sss=0.0):
    """Powder coat with the painted face laid straight down on every part that faces up (no decal edge)."""
    m = material(name, POWDER, 0.0, rough, coat, sss)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image("face.png")
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = 0.55
    rng.inputs["From Max"].default_value = 0.90
    mixn = nt.nodes.new("ShaderNodeMix")
    mixn.data_type = "RGBA"
    mixn.inputs["A"].default_value = (*POWDER, 1)
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])   # world position = the box's own frame
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    nt.links.new(rng.outputs["Result"], mixn.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], mixn.inputs["B"])
    nt.links.new(mixn.outputs["Result"], bsdf.inputs["Base Color"])
    if glow:
        g = nt.nodes.new("ShaderNodeTexImage")
        g.image = image("face_glow.png")
        g.extension = "EXTEND"
        nt.links.new(mp.outputs["Vector"], g.inputs["Vector"])
        nt.links.new(g.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = glow
    return m


chrome = material("Chrome", (0.80, 0.81, 0.83), 1.0, 0.09)
nut_chrome = material("Nut chrome", (0.60, 0.62, 0.65), 1.0, 0.27)
nickel = material("Satin nickel", (0.60, 0.61, 0.62), 1.0, 0.30)
knurl = material("Black knurl", (0.008, 0.008, 0.009), 0.0, 0.52)
cap_black = material("Black cap", (0.008, 0.008, 0.010), 0.0, 0.50)
for _m in (knurl, cap_black):             # matte: the softbox would otherwise grey the black caps
    _m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.22
rubber = material("Black plastic", (0.010, 0.010, 0.011), 0.0, 0.5)
gloss_black = material("Bezel", (0.012, 0.013, 0.017), 0.0, 0.14, 0.6)
lamp_milk = material("Lamp dome", srgb((214, 220, 226)), 0.0, 0.12, 0.9, 0.3)
powder = printed("Powder coat", 0.46, 0.20)
frosted = printed("Frosted panel", 0.30, 0.55, glow=0.30, sss=0.04)
rings = [material("Light ring %d" % i, srgb(c), 0.0, 0.3, emit=srgb(c), strength=1.15) for i, c in enumerate(G.RGBY)]


def add_bevel(obj, width, segments):
    mod = obj.modifiers.new("Rolled edge", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(35)
    normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
    normal.keep_sharp = True


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        add_bevel(obj, bevel, segments)
    return obj


def prism(name, outline, z0, z1, mat, bevel=0.0, segments=8, smooth=True):
    """A flat-topped solid standing from z0 to z1 on the 2D outline [(x, y)] (counter-clockwise)."""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in outline]
    hi = [bm.verts.new((x, y, z1)) for x, y in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i])).smooth = smooth
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35):
            e.smooth = False
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return finish(o, name, mat, bevel, segments)


def rounded_rect(w, h, r, seg=20):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
                       (-w / 2 + r, -h / 2 + r, 180)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4 and n > 8
    return finish(o, name, mat, bevel)


def lathe(name, x, y, z0, profile, mat, seg=128):
    """A turned part from a profile [(z, r)], closed with a point on the axis at the top."""
    bm = bmesh.new()
    loops = [[bm.verts.new((r * math.cos(i * math.tau / seg), r * math.sin(i * math.tau / seg), z)) for i in range(seg)]
             for z, r in profile]
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    top = bm.verts.new((0, 0, profile[-1][0] + 0.001))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], top))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def dome(R, h, z0=0.0, n=10, flat=0.0):
    pts = []
    for i in range(1, n + 1):
        a = i / n * math.pi / 2
        pts.append((z0 + h * math.sin(a) ** (1.0 - flat * 0.5), R * math.cos(a) if i < n else R * 0.02))
    return pts


def fluted(name, x, y, z0, r, h, flutes, depth, mat, bevel=0.014):
    """A knurled skirt: a prism whose rim waves in and out `flutes` times."""
    seg = flutes * 4
    out = []
    for i in range(seg):
        a = i * math.tau / seg
        rr = r * (1.0 - depth * (0.5 + 0.5 * math.cos(flutes * a)))
        out.append((rr * math.cos(a), rr * math.sin(a)))
    o = prism(name, out, 0, h, mat, bevel, 3, smooth=False)
    o.location = (x, y, z0)
    return o


# ---- the desk: an oiled butcher-block top (tools/desk_wood.py draws colour and relief, 192 px per inch) ----
TABLE_W, TABLE_H, TABLE_CX = 18.0, 10.0, CAMX
wood = bpy.data.materials.new("Butcher block")
wood.use_nodes = True
wn = wood.node_tree
wb = wn.nodes["Principled BSDF"]
wtc = wn.nodes.new("ShaderNodeTexCoord")
wmp = wn.nodes.new("ShaderNodeMapping")
wmp.inputs["Location"].default_value = (0.5 - TABLE_CX / TABLE_W, 0.5, 0)
wmp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
wcol = wn.nodes.new("ShaderNodeTexImage")
wcol.image = image("desk_albedo.png")
wcol.interpolation = "Cubic"
whgt = wn.nodes.new("ShaderNodeTexImage")
whgt.image = image("desk_height.png", True)
wbump = wn.nodes.new("ShaderNodeBump")
wbump.inputs["Strength"].default_value = 0.22
wbump.inputs["Distance"].default_value = 0.012
wrough = wn.nodes.new("ShaderNodeMapRange")
wrough.inputs["To Min"].default_value = 0.68
wrough.inputs["To Max"].default_value = 0.50
wn.links.new(wtc.outputs["Object"], wmp.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], wcol.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], whgt.inputs["Vector"])
wn.links.new(wcol.outputs["Color"], wb.inputs["Base Color"])
wn.links.new(whgt.outputs["Color"], wbump.inputs["Height"])
wn.links.new(wbump.outputs["Normal"], wb.inputs["Normal"])
wn.links.new(whgt.outputs["Color"], wrough.inputs["Value"])
wn.links.new(wrough.outputs["Result"], wb.inputs["Roughness"])
wb.inputs["Coat Weight"].default_value = 0.10
wb.inputs["Coat Roughness"].default_value = 0.34

H = G.PED_H
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
catcher = bpy.context.object
catcher.name = "Desk"
catcher.data.materials.append(wood)
catcher.is_shadow_catcher = not DESK

# ---- the die-cast box: rounded corners, a rolled top edge ----
prism("Die-cast box", rounded_rect(G.PED_W, G.PED_L, G.CORNER_R * G.UNIT), 0.06, H, powder, 0.11, 12)
prism("Base plate", rounded_rect(G.PED_W - 0.06, G.PED_L - 0.06, G.CORNER_R * G.UNIT), 0.0, 0.08, rubber, 0.01, 2)
# the lid's seam round the walls
prism("Seam", rounded_rect(G.PED_W + 0.006, G.PED_L + 0.006, G.CORNER_R * G.UNIT + 0.003), 0.30, 0.318, nickel, 0.004, 2)

anchors = {}

# ---- the frosted cloud: four overlapping circles, one raised panel ----
CZ = H + G.CLOUD_H


def cloud_outline(seg=40):
    cx = [G.model_xy(u, G.CLOUD_V)[0] for u in G.ENC_U]
    cy = G.model_xy(0, G.CLOUD_V)[1]
    R = G.CLOUD_R * G.UNIT
    a = [math.acos(min(1.0, (cx[i + 1] - cx[i]) / 2.0 / R)) for i in range(3)]      # where neighbours cross
    pts = []

    def arc(i, a0, a1):
        for k in range(seg + 1):
            t = a0 + (a1 - a0) * k / seg
            p = (cx[i] + R * math.cos(t), cy + R * math.sin(t))
            if not pts or (pts[-1][0] - p[0]) ** 2 + (pts[-1][1] - p[1]) ** 2 > 1e-6:
                pts.append(p)

    for i in range(4):          # along the bottom, left to right
        arc(i, math.pi if i == 0 else math.pi + a[i - 1], 2 * math.pi if i == 3 else 2 * math.pi - a[i])
    for i in (3, 2, 1, 0):      # back along the top
        arc(i, 0.0 if i == 3 else a[i], math.pi if i == 0 else math.pi - a[i - 1])
    if (pts[0][0] - pts[-1][0]) ** 2 + (pts[0][1] - pts[-1][1]) ** 2 < 1e-6:
        pts.pop()
    return pts


prism("Frosted panel", cloud_outline(), H - 0.02, CZ, frosted, 0.03, 4)

# ---- four encoders: a nickel collar, a knurled black body, a smooth cap; a ring of coloured light round each ----
for i, u in enumerate(G.ENC_U):
    x, y = G.model_xy(u, G.ENC_V)
    R = G.ENC_R * G.UNIT
    bpy.ops.mesh.primitive_torus_add(major_radius=R * 1.17, minor_radius=0.030, major_segments=128, minor_segments=16,
                                     location=(x, y, CZ + 0.008))
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = True
    o.data.materials.append(rings[i])
    cyl("Encoder collar %d" % i, (x, y, CZ + 0.030), R * 1.035, 0.060, nickel, bevel=0.012)
    fluted("Encoder body %d" % i, x, y, CZ + 0.055, R, G.ENC_H - 0.085, 40, 0.045, knurl)
    zc = CZ + G.ENC_H - 0.04
    prof = [(0.0, R * 0.955), (0.030, R * 0.945), (0.046, R * 0.90), (0.052, R * 0.84), (0.053, R * 0.5)]
    lathe("Encoder cap %d" % i, x, y, zc, prof, cap_black)
    zt = zc + 0.055
    anchors["enc%d" % i] = dict(c=(x, y, zt), ex=(x + R * 0.90, y, zt), ey=(x, y + R * 0.90, zt),
                                front=(x, y - R * 1.035, CZ), back=(x, y + R * 0.955, zt))

# ---- the ten page buttons ----
for px, py, name in G.BUTTONS:
    x, y = G.model_xy(*G.photo(px, py))
    rb = G.BUTTON_R * G.UNIT
    lathe("Button seat", x, y, H - 0.004, [(0.0, rb * 1.28), (0.014, rb * 1.24), (0.020, rb * 1.10), (0.006, rb * 1.02)], nickel, 64)
    prof = [(0.0, rb * 0.96), (0.085, rb * 0.95), (0.112, rb * 0.86)] + dome(rb * 0.86, 0.026, 0.112, 8, 0.6)
    lathe("Page button", x, y, H, prof, cap_black, 64)

# ---- the colour screen: a glossy black bezel, the lit glass a hair above it ----
tx, ty, tw, th = G.TFT
x0, y0 = G.model_xy(tx - 4, ty - 4)
x1, y1 = G.model_xy(tx + tw + 4, ty + th + 4)
o = prism("TFT bezel", rounded_rect(x1 - x0, y0 - y1, 9 * G.UNIT, 8), H - 0.01, H + 0.065, gloss_black, 0.022, 4)
o.location = ((x0 + x1) / 2, (y0 + y1) / 2, 0)
screen = material("TFT glass", (0.0, 0.0, 0.0), 0.0, 0.07)
nt = screen.node_tree
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = image("tft.png")
tex.extension = "EXTEND"
tex.interpolation = "Cubic"
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Emission Color"])
nt.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.0
nt.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.25
SZ = H + 0.068
sx0, sy0 = G.model_xy(tx, ty)
sx1, sy1 = G.model_xy(tx + tw, ty + th)
bpy.ops.mesh.primitive_plane_add(size=1, location=((sx0 + sx1) / 2, (sy0 + sy1) / 2, SZ))
o = bpy.context.object
o.scale = (sx1 - sx0, sy0 - sy1, 1)
o.data.materials.append(screen)

# ---- the status LEDs: a chrome bezel and a milky dome (the skin lights them) ----
LEDS = {}
for k, (u, v, r) in G.LEDS.items():
    x, y = G.model_xy(u, v)
    rr = r * G.UNIT
    lathe("LED bezel %d" % k, x, y, H - 0.004, [(0.0, rr * 1.75), (0.018, rr * 1.68), (0.030, rr * 1.30), (0.012, rr * 1.05)], chrome, 64)
    lathe("LED dome %d" % k, x, y, H, [(0.0, rr), (0.012, rr)] + dome(rr, rr * 0.7, 0.012, 8), lamp_milk, 48)
    LEDS[k] = (x, y, rr, H + 0.012 + rr * 0.45)

# ---- footswitches: washer, hex nut (points left and right), threaded collar, a black domed cap ----
FSX = {}
for k, (u, v) in G.STOMPS.items():
    x, y = G.model_xy(u, v)
    FSX[k] = (x, y)
    cyl("Switch washer", (x, y, H + 0.012), 0.345, 0.028, nickel, bevel=0.008)
    cyl("Switch nut", (x, y, H + 0.062), 0.315, 0.084, nut_chrome, (0, 0, math.radians(30)), bevel=0.016, n=6)
    cyl("Switch collar", (x, y, H + 0.132), 0.232, 0.070, chrome, bevel=0.020)
    cyl("Switch gap", (x, y, H + 0.168), 0.188, 0.008, rubber, bevel=0.0)
    lip = [(0.0, 0.200), (0.030, 0.196), (0.042, 0.176), (0.040, 0.160)]
    lathe("Switch ring", x, y, H + 0.160, lip, chrome, 96)
    drop = 0.07 if PRESSED else 0.0
    prof = [(0.0, 0.160), (0.130 - drop, 0.158), (0.158 - drop, 0.142)] + dome(0.142, 0.032, 0.158 - drop, 8, 0.5)
    lathe("Switch cap", x, y, H + 0.160, prof, cap_black, 96)

# ---- jacks standing out of the back wall: the DC plug and two chrome 1/4" plugs ----
for u, r, kind in G.JACKS:
    x = G.model_xy(u, 0)[0]
    yb = G.PED_L / 2
    rot = (math.pi / 2, 0, 0)
    z = H * 0.60
    if kind == "dc":
        cyl("DC collar", (x, yb + 0.05, z), r * 1.15, 0.10, rubber, rot, bevel=0.015)
        cyl("DC plug", (x, yb + 0.30, z), r, 0.42, rubber, rot, bevel=0.035)
        cyl("DC lead", (x, yb + 0.66, z), r * 0.5, 0.34, rubber, rot, bevel=0.01)
    else:
        cyl("Jack nut", (x, yb + 0.035, z), r * 1.35, 0.07, nickel, rot, bevel=0.012, n=6)
        cyl("Plug barrel", (x, yb + 0.30, z), r, 0.46, chrome, rot, bevel=0.028)
        cyl("Plug band", (x, yb + 0.545, z), r * 0.82, 0.05, rubber, rot, bevel=0.006)
        cyl("Plug tail", (x, yb + 0.66, z), r * 0.92, 0.20, chrome, rot, bevel=0.035)


def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


area("Key softbox", (-7.5, 4.0, 12), 1420 * KEY, (1.0, 0.97, 0.92), 9, 7)
area("Front fill", (1.5, -11, 7.0), 390 * KEY, (1.0, 0.98, 0.95), 10, 3)
area("Right edge", (9, 1, 5.5), 420 * KEY, (0.86, 0.92, 1.0), 4, 6)
area("Back strip", (0, 11, 7.0), 380 * KEY, (1.0, 0.92, 0.82), 10, 1.2)

target = Vector((CAMX, 0.0, H * 0.55))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = LENS
cam.data.shift_x = SHX
cam.data.shift_y = SHY
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


def face_px(u, v, z):
    return pixel((*G.model_xy(u, v), z))


layout = {"enc": [{k: pixel(p) for k, p in anchors["enc%d" % i].items()} for i in range(4)]}
layout["pill"] = [[face_px(u - G.PILL_W / 2, G.PILL_V - G.PILL_H / 2, CZ), face_px(u + G.PILL_W / 2, G.PILL_V + G.PILL_H / 2, CZ)]
                  for u in G.ENC_U]
layout["gauge"] = [face_px(tx + tw / 4.0 * (i + 0.5), ty + G.TFT_GAUGE_V, SZ) for i in range(4)]
layout["gauge_r"] = face_px(tx + G.TFT_GAUGE_R, ty, SZ)[0] - face_px(tx, ty, SZ)[0]
layout["led"] = {str(k): dict(c=pixel((x, y, z)), r=pixel((x + rr, y, z))[0] - pixel((x, y, z))[0])
                 for k, (x, y, rr, z) in LEDS.items()}
layout["stomp"] = {str(k): dict(c=pixel((x, y, H + 0.22)), r=pixel((x + 0.345, y, H))[0] - pixel((x, y, H))[0])
                   for k, (x, y) in FSX.items()}
layout["byp"] = face_px(*G.BYP, H)
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
layout["jack_top"] = min(pixel((G.model_xy(u, 0)[0], G.PED_L / 2 + 0.83, H * 0.6))[1] for u, _, _ in G.JACKS)
print("BOX", layout["box"], "JACK TOP", layout["jack_top"])
if DRY:
    sys.exit(0)
if OUTNAME in ("pedal.png", "pedal_draft.png"):
    (OUT / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
if DESK:
    for ob in scene.objects:
        if ob.type == "MESH" and ob is not catcher:
            ob.hide_render = True
scene.render.filepath = str(OUT / OUTNAME)
bpy.ops.render.render(write_still=True)
