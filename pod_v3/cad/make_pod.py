"""Mesh Barista v2 print set: one Keurig-style machine built around four 12 oz cups.

    python cad/make_pod.py            # writes stl/v2/*.stl and stl/mesh_barista_pod_v2_H2C.3mf

Needs: pip install manifold3d numpy matplotlib   (matplotlib is only used for the label lettering)
All sizes are in mm. Every number you may need to change is in the PARAMETERS block.
Measure your own cups, pumps, tubing and modules before printing; the defaults are common sizes.

Seen from above:

        +-------------------------------------+
        |  ( 1 )        ( 2 )        ( 3 )    |   reservoir compartment (open top)
        |=====================================|   thin divider wall, full height
                 |   [ head ]    |                head on the wall, over the serving cup
                 |    ( S )      |                front bay, open at the front and sides
                 +---------------+

    base        T-shaped box under everything: Node 1 + Node 3 electronics, DC jack, USB
    deck        plate on the base: reservoir sleeves (big 1/2/3 inside each), serving-cup stop,
                cable ports at the back of the compartment
    walls       the thin divider (runs up to the head) + low compartment walls, one part
    head        on the divider, over the serving cup: ultrasonic sensor 4, nozzle sleeves, OLED, LED
    head_lid    three labeled inlets; each tube comes over the wall and drops straight in
    lid x3      on each reservoir cup: ultrasonic sensor 1/2/3, labeled fill funnel, tube + wire
                pass-through, vent. The submersible pump sits on the cup bottom.
    funnel x3, cap x3, console + console_plate (Node 2)
"""
import os
import zipfile
import numpy as np
from manifold3d import Manifold, CrossSection, FillRule

# ---------------- PARAMETERS ----------------
NAMES = ("COFFEE", "MILK", "CREAM")   # reservoir 1, 2, 3 (left to right, seen from the front)

CUP_TOP_D = 92.0      # 12 oz cup rim, outside diameter (measure yours)
CUP_BOT_D = 62.0      # cup base diameter (measure yours)
CUP_H = 114.0         # 4.5 in, from HANDOFF.md
LID_PLUG_D = 89.0     # lid plug that fits inside the cup rim (rim inside diameter minus ~1 mm)
LIP_CLEAR = 30.0      # serving cup rim to the head underside

TUBE_OD = 8.0         # pump outlet tubing outside diameter (measure yours)
PASS = (11.0, 22.0)   # lid pass-through slot for the pump tube + its two wires

WALL = 3.0            # base and head walls
DIV_T = 4.0           # the thin divider between reservoirs and the serving bay
SKIN = 2.4            # compartment side/back walls
COMP_H = 100.0        # compartment wall height above the deck (cups stick up 14 mm above it)
GAP = 10.0
PITCH = CUP_TOP_D + GAP
SLEEVE_H = 22.0

BASE_H = 36.0
TOP_T = 3.0
BAY_D = 115.0         # front bay depth (front edge to the divider)
BAY_W = 130.0         # front bay width
HEAD_H = 34.0
HEAD_W = 120.0
NOZZLE_DX = 15.0
GUSSET = 40.0

US_CAN_D = 16.4       # HC-SR04 transducer hole, snug so the cans hold the board
US_PITCH = 26.0
US_BOARD = (45.6, 20.6)

OLED_WIN = (25.0, 15.0)
OLED_HOLES = (23.4, 23.8)
LED_D = 5.3
JACK_D = 8.2
SNAP_GAP = 0.15       # clearance on press-fit edges (raise it if parts are too tight on your printer)
ENGRAVE = 0.8         # label depth

CONSOLE = (84.0, 66.0, 30.0)
JOY_HOLE_D = 24.0

BED = (330.0, 320.0)  # Bambu H2C
SEG = 96
# ---------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "stl")
LID_D = CUP_TOP_D + 6

# layout
RES_X = [SKIN + 2 + LID_D / 2 + i * PITCH for i in range(3)]
W = RES_X[-1] + LID_D / 2 + 2 + SKIN
CX = W / 2                                  # serving cup sits in line with the middle reservoir
CUP_Y = 56.0
RES_Y = BAY_D + DIV_T + 2 + LID_D / 2
D = RES_Y + LID_D / 2 + 2 + SKIN
TOP_Z = BASE_H                              # deck sits in a recess, flush with the base top
DECK_IN = WALL - 1.5                        # base wall is 1.5 mm thick around the deck recess
HEAD_Z0 = TOP_Z + CUP_H + LIP_CLEAR          # head underside
WALL_H = HEAD_Z0 + HEAD_H - TOP_Z           # divider height above the deck (flush with the head top)
BACK_Y0 = BAY_D - 12                        # where the wide back part of the base starts
GUSSET_X = (CX - HEAD_W / 2 + 3, CX + HEAD_W / 2 - 3)
# deck hooks that click into windows in the walls: (x, y, direction the barb points)
WALL_HOOKS = ([(x, D - SKIN, "+y") for x in (RES_X[0], CX, RES_X[2])] +
              [(SKIN, RES_Y, "-x"), (W - SKIN, RES_Y, "+x")] +
              [((RES_X[0] + RES_X[1]) / 2, BAY_D + DIV_T, "-y"), ((RES_X[1] + RES_X[2]) / 2, BAY_D + DIV_T, "-y")])
HOOK = dict(L=14.0, Lc=10.0, w=8.0, t=2.0, b=1.2)
DOVE = dict(base=12.0, tip=18.0, depth=5.0)  # dovetail rail on the divider that the head slides down
PORTS = [((RES_X[0] + RES_X[1]) / 2, D - 20), ((RES_X[1] + RES_X[2]) / 2, D - 20)]
PORT_D = 18.0
CABLE_HOLE = (CX + 40, 16.0, 16.0)          # x, width, height: head wiring through the divider


def box(x, y, z, at=(0, 0, 0)):
    return Manifold.cube([x, y, z]).translate(list(at))


def cyl(h, d, at=(0, 0, 0), d2=None, seg=SEG):
    r2 = (d2 if d2 is not None else d) / 2
    return Manifold.cylinder(h, d / 2, r2, seg).translate(list(at))


def ycyl(length, d, at):
    return Manifold.cylinder(length, d / 2, d / 2, SEG).rotate([-90, 0, 0]).translate(list(at))


def union(parts):
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def prism_yz(points, x0, thickness):
    """Extrude a polygon given in (y, z) along X."""
    m = Manifold.extrude(CrossSection([[(p[0], p[1]) for p in points]]), thickness)
    return m.rotate([90, 0, 0]).rotate([0, 0, 90]).translate([x0, 0, 0])


def slot(w, l, h, at):
    """Obround slot, long along Y, centred at `at` (x, y, z0)."""
    x, y, z = at
    r = w / 2
    return union([cyl(h, w, (x, y - l / 2 + r, z)), cyl(h, w, (x, y + l / 2 - r, z)), box(w, l - w, h, (x - r, y - l / 2 + r, z))])


def text(s, size, depth):
    """Label lettering as a solid, centred on the origin in XY, from z = 0 to depth."""
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    tp = TextPath((0, 0), s, size=size, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    polys = [p[:-1].tolist() for p in tp.to_polygons(closed_only=True)]
    cs = CrossSection(polys, FillRule.EvenOdd)
    x0, y0, x1, y1 = cs.bounds()
    return Manifold.extrude(cs, depth).translate([-(x0 + x1) / 2, -(y0 + y1) / 2, 0])


def engrave_top(part, s, size, at, z_top, rot=0):
    t = text(s, size, ENGRAVE + 1).rotate([0, 0, rot]).translate([at[0], at[1], z_top - ENGRAVE])
    return part - t


def sensor_cutouts(cx, cy, z0, depth):
    return union([cyl(depth, US_CAN_D, (cx + dx, cy, z0)) for dx in (-US_PITCH / 2, US_PITCH / 2)])


ROT = {"+y": 0, "-y": 180, "+x": -90, "-x": 90}


def hook(at, direction, L, Lc, w, t, b):
    """Cantilever snap hook standing up from `at` (x, y, z). Its outer face sits on (x, y) and the
    barb points `direction`: flat catch face underneath at height Lc, ramp on top up to L."""
    arm = box(w, t, L, (-w / 2, -t, 0))
    barb = prism_yz([(-0.3, Lc), (b, Lc), (-0.3, L - 0.05)], -w / 2, w)   # overlaps the arm so they fuse
    return (arm + barb).rotate([0, 0, ROT[direction]]).translate(list(at))


def hook_window(at, direction, L, Lc, w, t, b, wall_t):
    """Window in a wall for hook(): the barb clicks into it."""
    win = box(w + 0.8, wall_t + 2, L - Lc + 0.8, (-(w + 0.8) / 2, -1, Lc - 0.3))
    return win.rotate([0, 0, ROT[direction]]).translate(list(at))


def bead(shape_fn, inset, z0):
    """A 1 mm tall snap bead that sticks out 0.45 mm (stepped 45 deg) from a press-fit edge."""
    return shape_fn(0.3, inset + 0.2, z0) + shape_fn(0.4, inset, z0 + 0.3) + shape_fn(0.3, inset + 0.2, z0 + 0.7)


def t_shape(h, inset=0.0, z=0.0):
    """The machine's footprint: wide at the back, a narrower bay at the front."""
    i = inset
    back = box(W - 2 * i, D - BACK_Y0 - 2 * i, h, (i, BACK_Y0 + i, z))
    bay = box(BAY_W - 2 * i, BACK_Y0 + 1, h, (CX - BAY_W / 2 + i, i, z))
    return back + bay


# ============ BASE + DECK ============

def base():
    t = t_shape(BASE_H) - t_shape(BASE_H, WALL, 2.4)
    t = t - t_shape(TOP_T + 1, DECK_IN, BASE_H - TOP_T)                  # recess the deck presses into
    t = t - t_shape(1.0, DECK_IN - 0.45, BASE_H - TOP_T + 1.0)           # groove the deck's bead clicks into
    t = t - box(24, DECK_IN + 2, TOP_T + 1, (CX - 12, -1, BASE_H - TOP_T))   # finger notch to pop the deck out
    for fx, fy in ((14, D - 14), (W - 14, D - 14), (14, BACK_Y0 + 14), (W - 14, BACK_Y0 + 14), (CX - 50, 14), (CX + 50, 14)):
        t = t - cyl(1.0, 10.5, (fx, fy, -0.01))
    for gx in range(20, int(W) - 15, 22):          # zip-tie slots for the ESP32s and relay board
        for gy in range(int(BACK_Y0) + 20, int(D) - 12, 20):
            t = t - box(5, 2.6, 4, (gx - 2.5, gy - 1.3, -1))
    t = t - ycyl(WALL + 2, JACK_D, (W - 25, D - WALL - 1, 18))
    for ux in (25, 50):
        t = t - box(14, WALL + 2, 8, (ux - 7, D - WALL - 1, 10))
    for i in range(8):
        t = t - box(4, WALL + 2, 16, (90 + i * 10, D - WALL - 1, 10))
    for x0 in (-1, W - WALL - 1):
        for i in range(5):
            t = t - box(WALL + 2, 4, 16, (x0, BACK_Y0 + 25 + i * 14, 10))
    return t


SLEEVE_ID = CUP_BOT_D + (CUP_TOP_D - CUP_BOT_D) * (SLEEVE_H / CUP_H) + 1.5


def deck():
    p = t_shape(TOP_T, DECK_IN + SNAP_GAP) + bead(t_shape, DECK_IN - 0.3, 1.0)
    for x, y, d in WALL_HOOKS:                                           # the walls click onto these
        p = p + hook((x, y, TOP_T - 0.01), d, **HOOK)
    for i, x in enumerate(RES_X):
        p = p + (cyl(SLEEVE_H, SLEEVE_ID + 4, (x, RES_Y, TOP_T - 0.01)) - cyl(SLEEVE_H + 1, SLEEVE_ID, (x, RES_Y, TOP_T)))
        p = engrave_top(p, str(i + 1), 24, (x, RES_Y), TOP_T)            # big number under each cup
    ring = cyl(5, CUP_BOT_D + 10, (CX, CUP_Y, TOP_T - 0.01)) - cyl(6, CUP_BOT_D + 3, (CX, CUP_Y, TOP_T - 0.5))
    ring = ring - box(CUP_BOT_D * 0.75, CUP_Y + 1, 8, (CX - CUP_BOT_D * 0.375, -1, 0))
    p = p + ring
    for x, y in PORTS:                                                   # pump + sensor cables go down here
        p = p + cyl(5, PORT_D + 5, (x, y, TOP_T - 0.01))
        p = p - cyl(20, PORT_D, (x, y, -1))
    # guide rail along the front of the divider so it sits square
    p = p + box(W - 2 * SKIN - 4, 1.6, 1.5, (SKIN + 2, BAY_D - 1.8, TOP_T - 0.01))
    return p


# ============ WALLS (divider + compartment) ============

def walls():
    """z = 0 is the deck top."""
    h = WALL_H
    # the thin divider: compartment height across the width, full height where the head mounts
    w = box(W, DIV_T, COMP_H, (0, BAY_D, 0)) + box(HEAD_W + 20, DIV_T, h, (CX - HEAD_W / 2 - 10, BAY_D, 0))
    w = w + box(SKIN, D - BAY_D, COMP_H, (0, BAY_D, 0)) + box(SKIN, D - BAY_D, COMP_H, (W - SKIN, BAY_D, 0))
    w = w + box(W, SKIN, COMP_H, (0, D - SKIN, 0))
    hz = HEAD_Z0 - TOP_Z
    for gx in GUSSET_X:                                                  # gussets the head rests on
        w = w + prism_yz([(BAY_D, hz - GUSSET), (BAY_D, hz), (BAY_D - GUSSET, hz)], gx - 3, 6)
    for x, y, d in WALL_HOOKS:                                           # windows for the deck's hooks
        w = w - hook_window((x, y, 0), d, wall_t=DIV_T if d == "-y" else SKIN, **HOOK)
    # dovetail rail the head slides down onto, with a click bump near the bottom
    db, dt, dd = DOVE["base"], DOVE["tip"], DOVE["depth"]
    rail = Manifold.extrude(CrossSection([[(-dt / 2, -dd), (dt / 2, -dd), (db / 2, 0), (-db / 2, 0)]]), HEAD_H)
    w = w + rail.translate([CX, BAY_D + 0.01, hz])
    w = w + Manifold.sphere(1.2, 24).scale([1, 0.5, 1]).translate([CX, BAY_D - dd, hz + 5])
    cx, cw, ch = CABLE_HOLE
    w = w - box(cw, DIV_T + 2, ch, (cx - cw / 2, BAY_D - 1, hz + 9))
    return w


# ============ HEAD ============

def nozzle_pts():
    return [(CX + (i - 1) * NOZZLE_DX, CUP_Y + 14) for i in range(3)]


HEAD_Y0 = CUP_Y - 40


def head():
    x0, x1, y0, y1 = CX - HEAD_W / 2, CX + HEAD_W / 2, HEAD_Y0, BAY_D
    a = box(x1 - x0, y1 - y0, HEAD_H, (x0, y0, 0)) - box(x1 - x0 - 2 * WALL, y1 - y0 - 2 * WALL, HEAD_H, (x0 + WALL, y0 + WALL, WALL))
    # dovetail socket: a thick block on the back wall with the groove cut through it top to bottom
    db, dt, dd = DOVE["base"], DOVE["tip"], DOVE["depth"]
    a = a + box(dt + 8, dd + 4, HEAD_H, (CX - dt / 2 - 4, y1 - dd - 4, 0))
    g = 0.25
    groove = Manifold.extrude(CrossSection([[(-dt / 2 - g, -dd - g), (dt / 2 + g, -dd - g), (db / 2 + g, 0.01), (-db / 2 - g, 0.01)]]), HEAD_H + 2)
    a = a - groove.translate([CX, y1, -1])
    a = a - Manifold.sphere(1.5, 24).translate([CX, y1 - dd - g, 5])                   # the rail's bump clicks in here
    # groove inside the top of the walls for the lid's snap bead
    a = a - box(x1 - x0 - 2 * WALL + 0.9, y1 - y0 - 2 * WALL + 0.9, 1.1, (x0 + WALL - 0.45, y0 + WALL - 0.45, HEAD_H - 2.3))
    cx, cw, ch = CABLE_HOLE
    a = a - box(cw, WALL + 2, ch, (cx - cw / 2, y1 - WALL - 1, 9))
    sx, sy = CX, CUP_Y - 12
    a = a - sensor_cutouts(sx, sy, -1, WALL + 2)
    bw, bd = US_BOARD
    for yy in (sy - bd / 2 - 2.2, sy + bd / 2 + 0.2):
        a = a + box(bw, 2, 6, (sx - bw / 2, yy, WALL))
    for x, y in nozzle_pts():
        a = a + cyl(14, TUBE_OD + 4.4, (x, y, WALL - 0.01))
    for x, y in nozzle_pts():
        a = a - cyl(30, TUBE_OD + 0.4, (x, y, -1))
    ox, oz = CX + 35, HEAD_H / 2 + 1
    a = a - box(OLED_WIN[0], WALL + 2, OLED_WIN[1], (ox - OLED_WIN[0] / 2, y0 - 1, oz - OLED_WIN[1] / 2))
    for px in (-1, 1):
        for pz in (-1, 1):
            a = a + ycyl(3, 1.8, (ox + px * OLED_HOLES[0] / 2, y0 + WALL - 0.01, oz + pz * OLED_HOLES[1] / 2))
    a = a - ycyl(WALL + 2, LED_D, (CX - 35, y0 - 1, oz))
    return a


def head_lid():
    """Modelled in place (z = 0 is the top of the head walls). Printed top face down."""
    x0, x1, y0, y1 = CX - HEAD_W / 2, CX + HEAD_W / 2, HEAD_Y0, BAY_D
    t = 2.4
    l = box(x1 - x0, y1 - y0, t, (x0, y0, 0))
    # press-in lip with a snap bead that clicks into the groove inside the head walls
    def lip(h, inset, z):
        return box(x1 - x0 - 2 * (WALL + inset), y1 - y0 - 2 * (WALL + inset), h, (x0 + WALL + inset, y0 + WALL + inset, z))
    blk = DOVE["tip"] + 8.6
    l = l + (lip(3.0, SNAP_GAP, -3.0) + bead(lip, -0.3, -2.25) - lip(4, 1.6, -3.5))
    l = l - box(blk, DOVE["depth"] + 4.6, 4, (CX - blk / 2, y1 - WALL - DOVE["depth"] - 4.6, -3.5))   # clear the dovetail block
    for i, (x, y) in enumerate(nozzle_pts()):
        l = l - cyl(10, TUBE_OD + 0.6, (x, y, -5))
        l = engrave_top(l, str(i + 1), 6.0, (x, y - 10.5), t)
    legend = "   ".join(f"{i + 1} {n}" for i, n in enumerate(NAMES))
    l = engrave_top(l, legend, 4.6, (CX, y0 + 10), t)
    return l


# ============ RESERVOIR LID, FUNNEL, CAP ============

# Cap over each lid sensor. 3 mm taller than the first print, which sat 3 mm short. It is also 2 mm
# wider, so each clip sits 1 mm further out: the lid slots stay as printed (LID_SLOT_CAP_W), each
# slot runs 28.9-32.3 mm from the sensor centre, and the clip now fills its outer side (30.2-32.0)
# with the barb reaching 33.0, so the barb catches 0.7 mm under the slot's outer edge.
CAP = (64.0, 26.0, 19.0)
LID_SLOT_CAP_W = 62.0  # cap width the printed lids' slots were cut for; keep it so the lids don't change
# lid layout, with +Y toward the back of the machine (the tab hangs over the back wall)
LID_SENSOR = (0.0, -20.0)
LID_FUNNEL = (18.0, 18.0)
LID_PASS = (-24.0, 12.0)
LID_VENT = (-24.0, -6.0)
FUNNEL = dict(spout_od=12.0, spout_len=12.0, bot_od=17.0, top_od=46.0, h=26.0, wall=1.8)


def res_lid(i):
    """Modelled upright (z = 0 is the cup rim). Printed top face down."""
    l = cyl(3, LID_D, (0, 0, 0))
    l = l + box(46, 18, 3, (-23, LID_D / 2 - 4, 0))             # label tab / lift handle, at the back
    l = l + (cyl(8, LID_PLUG_D, (0, 0, -8)) - cyl(10, LID_PLUG_D - 3.2, (0, 0, -9)))
    sx, sy = LID_SENSOR
    l = l - sensor_cutouts(sx, sy, -1, 5)
    cw = LID_SLOT_CAP_W
    for s_ in (-1, 1):                                          # slots for the cap's two clips
        l = l - box(1.8 + 1.0 + 0.6, 8.8, 6, (sx + s_ * (cw / 2 - 1.8 - 0.3) - (0 if s_ > 0 else 1.8 + 1.0 + 0.6), sy - 4.4, -2))
    l = l - cyl(5, FUNNEL["spout_od"] + 0.6, (LID_FUNNEL[0], LID_FUNNEL[1], -1))
    l = l - slot(PASS[0], PASS[1], 5, (LID_PASS[0], LID_PASS[1], -1))
    l = l - cyl(5, 3.0, (LID_VENT[0], LID_VENT[1], -1))
    l = engrave_top(l, f"{i + 1} {NAMES[i]}", 7.0, (0, LID_D / 2 + 5), 3)   # reads from the front
    return l


def funnel(i):
    """Modelled upright (z = 0 rests on the lid). Printed wide end down."""
    f = FUNNEL
    w = f["wall"]
    outer = cyl(f["spout_len"], f["spout_od"], (0, 0, -f["spout_len"])) + cyl(f["h"], f["bot_od"], (0, 0, 0), d2=f["top_od"])
    inner = cyl(f["spout_len"] + 1, f["spout_od"] - 2 * w, (0, 0, -f["spout_len"] - 0.5)) + \
        cyl(f["h"] + 0.02, f["bot_od"] - 2 * w - 1, (0, 0, -0.01), d2=f["top_od"] - 2 * w)
    rim = cyl(2.4, f["top_od"] + 6, (0, 0, f["h"] - 2.4)) + box(32, 16, 2.4, (f["top_od"] / 2 - 2, -8, f["h"] - 2.4))
    fn = outer + rim - inner
    fn = engrave_top(fn, f"{i + 1} {NAMES[i]}", 4.6, (f["top_od"] / 2 + 14.5, 0), f["h"])
    return fn.rotate([0, 0, 45])   # label tab points out over the lid's back-right edge


def cap():
    """Modelled upright, open at the bottom. Printed top face down."""
    cw, cd, ch = CAP
    c = box(cw, cd, ch, (-cw / 2, -cd / 2, 0)) - box(cw - 3.6, cd - 3.6, ch - 1.8, (-cw / 2 + 1.8, -cd / 2 + 1.8, -0.01))
    # cable slot (pin side, toward the back). 9 mm tall: at 5 mm the HC-SR04's header pins hit the top
    # of the slot and held the whole cap ~3 mm off the lid, so the clips never reached under it.
    c = c - box(12, 3, 9, (-6, cd / 2 - 2.5, -0.01))
    # a flexible clip at each end: goes down through the lid's slot, barb catches under the 3 mm lid
    for s_ in (-1, 1):
        xo = s_ * cw / 2                                            # outer face of the end wall
        xi = xo - s_ * 1.8
        for sy in (-1, 1):                                          # slits free the clip from the end wall
            c = c - box(2.4, 0.8, 7.01, (min(xo, xi) - 0.3, sy * 4.4 - 0.4, -0.01))
        c = c + box(1.8, 8, 6.3 + 0.01, (min(xo, xi), -4, -6.3))
        barb = prism_yz([(-0.3, -3.3), (-0.3, -6.25), (1.0, -3.3)], -4, 8).rotate([0, 0, -90 if s_ > 0 else 90])
        c = c + barb.translate([xo, 0, 0])
    return c


def console():
    cw, cd, ch = CONSOLE
    t = 2.4
    box_ = box(cw, cd, ch) - box(cw - 2 * t, cd - 2 * t, ch, (t, t, t))  # printed top-down: z=0 is the top face
    jx, jy = cw * 0.70, cd / 2
    box_ = box_ - cyl(t + 2, JOY_HOLE_D, (jx, jy, -1))
    ox, oy = cw * 0.27, cd / 2
    box_ = box_ - box(OLED_WIN[1], OLED_WIN[0], t + 2, (ox - OLED_WIN[1] / 2, oy - OLED_WIN[0] / 2, -1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box_ = box_ + cyl(3 + t, 1.8, (ox + sx * OLED_HOLES[1] / 2, oy + sy * OLED_HOLES[0] / 2, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box_ = box_ + cyl(12, 6, (jx + sx * 10.2, jy + sy * 13.0, 0))
    for sx in (-1, 1):                                          # press-fit pegs through the joystick board's holes
        for sy in (-1, 1):
            box_ = box_ + cyl(16, 2.6, (jx + sx * 10.2, jy + sy * 13.0, 0))
    box_ = box_ - box(12, t + 2, 7, (cw / 2 - 6, cd - t - 1, ch - 7))
    corners = ((6, 6), (cw - 6, 6), (6, cd - 6), (cw - 6, cd - 6))
    for (x, y) in corners:                                      # the bottom plate rests on these
        box_ = box_ + cyl(ch - t, 7, (x, y, 0))
    # bottom plate drops inside the walls; two hooks per long side click into windows in the box
    pw, pd = cw - 2 * t - 2 * SNAP_GAP, cd - 2 * t - 2 * SNAP_GAP
    plate = box(pw, pd, t, (t + SNAP_GAP, t + SNAP_GAP, 0))
    ph = dict(L=12.0, Lc=8.0, w=8.0, t=1.6, b=0.9)
    for hx in (cw / 3, 2 * cw / 3):
        for yy, d in ((t + SNAP_GAP, "-y"), (cd - t - SNAP_GAP, "+y")):
            plate = plate + hook((hx, yy, t - 0.01), d, **ph)
            # window in the box wall (box is modelled top face at z = 0, open side at z = ch)
            win = hook_window((hx, yy, 0), d, wall_t=t, **ph).mirror([0, 0, 1]).translate([0, 0, ch - t])
            box_ = box_ - win
    return box_, plate


# ---------------- output ----------------

def mesh_arrays(m):
    mg = m.to_mesh()
    v = np.asarray(mg.vert_properties)[:, :3].astype(float)
    f = np.asarray(mg.tri_verts).astype(int)
    v = v - v.min(axis=0)  # sit on the bed at the origin
    return v, f


def write_stl(path, v, f):
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(b"Mesh Barista v2".ljust(80, b" "))
        fh.write(np.uint32(len(f)).tobytes())
        fh.write(rec.tobytes())


def write_3mf(path, plates):
    """plates: list of lists of (name, v, f, (x, y)) with x, y the part's position on that plate."""
    objs, items, cfg = [], [], []
    oid = 0
    pitch_x, pitch_y = BED[0] * 1.2, BED[1] * 1.2
    cfg_plates = []
    for pi, plate in enumerate(plates):
        col, row = pi % 3, pi // 3
        inst = []
        for name, v, f, (x, y) in plate:
            oid += 1
            vs = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v)
            ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
            objs.append(f'<object id="{oid}" name="{name}" type="model"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
            items.append(f'<item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {col * pitch_x + x:.3f} {-row * pitch_y + y:.3f} 0" printable="1"/>')
            cfg.append(f'<object id="{oid}"><metadata key="name" value="{name}"/></object>')
            inst.append(f'<model_instance><metadata key="object_id" value="{oid}"/><metadata key="instance_id" value="0"/></model_instance>')
        cfg_plates.append(f'<plate><metadata key="plater_id" value="{pi + 1}"/><metadata key="plater_name" value=""/><metadata key="locked" value="false"/>{"".join(inst)}</plate>')
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Application">BambuStudio-02.00.00.00</metadata>'
             '<metadata name="BambuStudio:3mfVersion">1</metadata>'
             '<metadata name="Title">Mesh Barista v2</metadata>'
             f'<resources>{"".join(objs)}</resources><build>{"".join(items)}</build></model>')
    config = f'<?xml version="1.0" encoding="UTF-8"?><config>{"".join(cfg)}{"".join(cfg_plates)}</config>'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/model_settings.config", config)


def build():
    """Parts in print orientation."""
    cons, cons_plate = console()
    parts = {
        "base": base(),
        "deck": deck(),
        "walls": walls(),
        "head": head(),
        "head_lid": head_lid().rotate([180, 0, 0]),
        "cap": cap().rotate([180, 0, 0]),
        "console": cons,
        "console_plate": cons_plate,
    }
    for i, n in enumerate(NAMES):
        parts[f"lid_{i + 1}_{n.lower()}"] = res_lid(i).rotate([180, 0, 0])
        parts[f"funnel_{i + 1}_{n.lower()}"] = funnel(i).rotate([180, 0, 0])
    return parts


def main():
    parts = build()
    d = os.path.join(OUT, "v2")
    os.makedirs(d, exist_ok=True)
    for old in os.listdir(d):
        if old.endswith(".stl"):
            os.remove(os.path.join(d, old))
    arr = {}
    for name, m in parts.items():
        assert m.status() == m.status().NoError, name
        v, f = mesh_arrays(m)
        arr[name] = (v, f)
        size = v.max(axis=0)
        print(f"{name:18s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:6.1f} mm  vol {m.volume() / 1000:6.1f} cm3")
        write_stl(os.path.join(d, f"{name}.stl"), v, f)

    def at(name, x, y, label=None):
        v, f = arr[name]
        return (label or name, v, f, (x, y))

    lids = [k for k in parts if k.startswith("lid_")]
    funs = [k for k in parts if k.startswith("funnel_")]
    plates = [
        [at("base", 5, 5)],
        [at("deck", 5, 5)],
        [at("walls", 5, 5)],
        [at("head", 5, 5), at("head_lid", 5, 115), at("console", 140, 5), at("console_plate", 140, 80),
         at("cap", 135, 160, "cap_1"), at("cap", 135, 195, "cap_2"), at("cap", 135, 230, "cap_3")],
        [at(k, 3 + i * 108, 3) for i, k in enumerate(lids)] +
        [at(k, 10 + i * 100, 150) for i, k in enumerate(funs)],
    ]
    for i, p in enumerate(plates):
        for name, v, f, (x, y) in p:
            s = v.max(axis=0)
            assert x + s[0] <= BED[0] and y + s[1] <= BED[1], f"{name} off plate {i + 1}"
    write_3mf(os.path.join(OUT, "mesh_barista_pod_v2_H2C.3mf"), plates)
    print(f"machine {W:.0f} wide x {D:.0f} deep x {HEAD_Z0 + HEAD_H + 2.4:.0f} mm tall")
    print("wrote stl/v2/*.stl (print cap.stl 3 times) and stl/mesh_barista_pod_v2_H2C.3mf")
    return parts


if __name__ == "__main__":
    main()
