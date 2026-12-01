"""Salvage Crate v3: a barnacled sea chest dredged out of the harbor (one Blender process, small per-prop bake).
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_crate_v3.py [-- --size 1024 --samples 24]
Writes public/models/props/crate_v3.glb: node 'body' (+ glow), and the lid parts 'anim_lid__s' / 'anim_lid__g' whose
origin is the hinge line (game (0, 0.75, -0.475)); map.js re-parents them into its lid pivot, so the open / roll /
reveal animations run unchanged. Footprint as before: 2.0 x 1.05 m, top rim 0.75 m; front = game +z (Blender -Y).
The front nameboard leaves room for the game's SALVAGE label (map.js, game z 0.525).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitlib as K
from kitlib import box, cyl, lathe, torus, prism, tube, sphere, rivets, screw, hexbolt, pmat, R, PIV, GLOW, VOID, STEEL, BRASS, RUBBER, DARK, wood
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def patina(a, b):
    def f(g, co):
        n = g.noise(co, 9, 4, 0.6); return g.mixc(g.smooth(n, 0.5, 0.62), a, b)
    return f
OAK = pmat('oak', (0.2, 0.12, 0.06), 0.72, 0.0, grime=0.8, bump='wood', dust=0.3, pattern=wood((0.2, 0.115, 0.06), (0.07, 0.04, 0.022)))
OAK_D = pmat('oak_dark', (0.08, 0.05, 0.03), 0.8, 0.0, grime=0.7, bump='wood', dust=0.2, pattern=wood((0.09, 0.055, 0.03), (0.035, 0.02, 0.012)))
IRON = pmat('iron', (0.05, 0.047, 0.044), 0.62, 0.85, wear=0.5, bare=(0.4, 0.4, 0.41), grime=0.7, rust=0.9, bump='cast')
PATINA = pmat('brass_patina', (0.6, 0.44, 0.2), 0.38, 1.0, grime=0.6, rust=0.0, bump='cast', bstr=0.5, pattern=patina((0.6, 0.44, 0.2), (0.1, 0.28, 0.2)))
BARN = pmat('barnacle', (0.5, 0.47, 0.4), 0.85, 0.0, grime=0.7, bump='cast', bstr=1.4, dust=0.0)
KELP = pmat('kelp', (0.04, 0.09, 0.03), 0.45, 0.0, grime=0.3, bump='peel', dust=0.0)
ROPE = pmat('rope', (0.33, 0.27, 0.17), 0.9, 0.0, grime=0.7, bump='fabric', bstr=1.4, dust=0.2)

X2, Y2, TOP = 0.98, 0.5, 0.75
rng = np.random.default_rng(11)
# ---------------- body ----------------
for y in (-0.38, 0.38): box(1.96, 0.1, 0.06, (0, y, 0.03), IRON, bev=0.008)                    # skids
body = box(1.96, 1.0, 0.66, (0, 0, 0.39), OAK, bev=0.012)
for z in (0.22, 0.39, 0.56):                                                                       # plank seams all round
    box(1.9, 1.004, 0.007, (0, 0, z), VOID); box(1.964, 0.94, 0.007, (0, 0, z), VOID)
box(1.98, 1.02, 0.04, (0, 0, 0.73), IRON, bev=0.006)                                              # top rim band
box(1.98, 1.02, 0.05, (0, 0, 0.085), IRON, bev=0.006)                                             # bottom band
for sx in (-1, 1):
    box(0.09, 1.016, 0.6, (sx * 0.85, 0, 0.4), IRON, bev=0.005)                                   # wrap straps
    rivets([(sx * 0.85, -0.509, z) for z in np.linspace(0.16, 0.66, 6)] + [(sx * 0.85, 0.509, z) for z in np.linspace(0.16, 0.66, 6)][:0], PATINA, 0.011)
    for sy in (-1, 1):                                                                            # brass corner caps, top and bottom
        for z in (0.1, 0.71): box(0.13, 0.13, 0.12, (sx * 0.935, sy * 0.465, z), PATINA, bev=0.02, segs=3)
    # rope handle through iron eyes
    for y in (-0.12, 0.12): torus(0.03, 0.009, (sx * 0.99, y, 0.5), IRON, 'X', 20, 6)
    o = torus(0.14, 0.018, (0, 0, 0), ROPE, 'Z', 28, 8, arc=0.5); o.data.transform(Matrix.Rotation(R(-90 * sx), 4, 'Z')); o.data.transform(Matrix.Rotation(R(sx * 35), 4, 'Y')); o.data.transform(Matrix.Translation((sx * 0.99, 0, 0.47)))
# front nameboard for the game's SALVAGE label: iron frame round a dark board
box(1.5, 0.012, 0.42, (0, -0.505, 0.4), OAK_D, bev=0.004)
for (w, h, x, z) in ((1.56, 0.03, 0, 0.625), (1.56, 0.03, 0, 0.175), (0.03, 0.44, -0.765, 0.4), (0.03, 0.44, 0.765, 0.4)):
    box(w, 0.02, h, (x, -0.512, z), IRON, bev=0.004)
for sx in (-1, 1):
    for z in (0.175, 0.625): K.hexbolt((sx * 0.765, -0.522, z), PATINA, 0.012)
# barnacles crusting the lower corners and the skids
for _ in range(70):
    side = rng.integers(0, 3); u = rng.random(); h = rng.random() ** 2
    if side == 0: p, face = (rng.choice([-1, 1]) * (0.55 + 0.42 * u), -0.506, 0.06 + 0.2 * h), 'F'
    elif side == 1: p, face = (rng.choice([-1, 1]) * 0.986, (u - 0.5) * 0.9, 0.06 + 0.22 * h), 'X'
    else: p, face = (rng.choice([-1, 1]) * (0.5 + 0.48 * u), 0.506, 0.06 + 0.2 * h), 'B'
    r = 0.008 + 0.012 * rng.random()
    o = lathe([(r, 0), (r * 0.9, r * 0.6), (r * 0.45, r * 0.9), (r * 0.25, r * 0.7), (0, r * 0.6)], (0, 0, 0), BARN, 8)
    if face == 'X': o.data.transform(Matrix.Rotation(R(90 * (1 if p[0] > 0 else -1)), 4, 'Y'))
    elif face == 'F': o.data.transform(Matrix.Rotation(R(90), 4, 'X'))
    else: o.data.transform(Matrix.Rotation(R(-90), 4, 'X'))
    o.data.transform(Matrix.Translation(p))
# a length of anchor chain draped down the right end, and kelp hanging off the skids
pts = [(0.99, -0.35 + 0.05 * i, 0.74 - 0.052 * i + 0.002 * i * i) for i in range(15)]
for i, p in enumerate(pts):
    o = torus(0.024, 0.0065, (0, 0, 0), IRON, 'Z', 14, 6); o.data.transform(Matrix.Diagonal((1.0, 1.6, 1.0, 1.0)))
    o.data.transform(Matrix.Rotation(R(90 if i % 2 else 0), 4, 'Y')); o.data.transform(Matrix.Rotation(R(70), 4, 'X')); o.data.transform(Matrix.Translation((p[0] + 0.012 * (i % 2), p[1], p[2])))
for x, y in ((-0.9, -0.43), (-0.6, -0.44), (0.7, 0.44), (0.95, -0.2)):
    for k in range(2):
        tube([(x, y, 0.06), (x + 0.03 * (k - 0.5), y - 0.04, 0.03), (x + 0.06 * (k - 0.5), y - 0.08, 0.004)], 0.006 + 0.003 * k, KELP)
# glow strips inside the rim (the lid gap glows when the chest is live)
for sy in (-1, 1): box(1.84, 0.014, 0.012, (0, sy * 0.47, 0.735), GLOW)
for sx in (-1, 1): box(0.014, 0.9, 0.012, (sx * 0.94, 0, 0.735), GLOW)

# ---------------- lid (anim_lid: pivot on the hinge line) ----------------
A = 'anim_lid'; PIV[A] = (0, 0.475, 0.75)
y0, y1 = -0.515, 0.505
arc = [(y0 + (y1 - y0) * t, TOP + 0.06 + 0.16 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 17)]
prism([(y0, TOP), (y1, TOP)] + arc[::-1], 1.96, (0, 0, 0), OAK, 'YZ', bev=0.01, anim=A)
for z in (0.0,): pass
for sx in (-1, 1):                                                                                 # iron bands over the dome
    band = [(y0 - 0.012, TOP)] + [(y, z + 0.012) for y, z in arc] + [(y1 + 0.012, TOP)]
    prism(band, 0.09, (sx * 0.85, 0, 0), IRON, 'YZ', bev=0.004, anim=A)
    for t in np.linspace(0.1, 0.9, 6):
        y = y0 + (y1 - y0) * t; z = TOP + 0.06 + 0.16 * math.sin(math.pi * t) + 0.012
        sphere(0.011, (0, 0, 0), PATINA, 10, 3, z0=0.0, anim=A); K.PARTS[-1].data.transform(Matrix.Translation((sx * 0.85, y, z)))
    for sy in (-1, 1): box(0.13, 0.13, 0.1, (sx * 0.935, sy * 0.455, TOP + 0.05), PATINA, bev=0.02, segs=3, anim=A)
box(1.98, 0.03, 0.07, (0, y0, TOP + 0.035), IRON, bev=0.005, anim=A)                                # front lip
for i in range(1, 8): box(1.96, 0.004, 0.006, (0, y0 + (y1 - y0) * i / 8, TOP + 0.06 + 0.16 * math.sin(math.pi * i / 8) + 0.001), VOID, anim=A)  # plank seams
# hasp and padlock hanging off the lip, glowing keyhole
box(0.18, 0.016, 0.16, (0, y0 - 0.02, TOP - 0.03), PATINA, bev=0.006, anim=A)
for z in (TOP - 0.08, TOP + 0.02): K.screw((0, y0 - 0.029, z), STEEL, 0.008); K.PARTS[-1]['anim'] = A; K.PARTS[-2]['anim'] = A
box(0.13, 0.05, 0.12, (0, y0 - 0.05, TOP - 0.13), PATINA, bev=0.015, segs=3, anim=A)
torus(0.04, 0.009, (0, y0 - 0.05, TOP - 0.06), STEEL, 'F', 24, 8, anim=A)
prism([(-0.012, 0.02), (0.012, 0.02), (0.006, -0.01), (0.012, -0.035), (-0.012, -0.035), (-0.006, -0.01)], 0.006, (0, y0 - 0.077, TOP - 0.13), GLOW, anim=A)
# glowing anchor inlaid in the crown of the lid
zt = TOP + 0.06 + 0.16 + 0.004
box(0.03, 0.34, 0.006, (0, 0.02, zt), GLOW, anim=A); box(0.2, 0.03, 0.006, (0, -0.1, zt), GLOW, anim=A)
o = torus(0.12, 0.012, (0, 0, 0), GLOW, 'Z', 28, 6, arc=0.5, anim=A); o.data.transform(Matrix.Rotation(R(180), 4, 'Z')); o.data.transform(Matrix.Translation((0, 0.06, zt)))
torus(0.03, 0.009, (0, -0.17, zt), GLOW, 'Z', 20, 6, anim=A)
# barnacles on the lid's back corners
for _ in range(16):
    x = rng.choice([-1, 1]) * (0.6 + 0.35 * rng.random()); t = 0.75 + 0.22 * rng.random(); r = 0.008 + 0.01 * rng.random()
    y = y0 + (y1 - y0) * t; z = TOP + 0.06 + 0.16 * math.sin(math.pi * t)
    o = lathe([(r, 0), (r * 0.9, r * 0.6), (r * 0.45, r * 0.9), (r * 0.25, r * 0.7), (0, r * 0.6)], (0, 0, 0), BARN, 8, anim=A)
    o.data.transform(Matrix.Translation((x, y, z)))

for o in K.PARTS:   # the screw helper's slot boxes inherit the lid key from their head
    pass
K.finish('crate_v3', os.path.join(ROOT, 'public', 'models', 'props', 'crate_v3.glb'), os.path.join(ROOT, 'tools', 'blender', 'crate_v3'),
         opt('--size', 1024), opt('--samples', 24))
