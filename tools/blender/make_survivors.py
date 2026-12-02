"""Co-op player characters: four original harbor survivors, one per co-op slot (slot colour in the outfit).
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_survivors.py -- <0-3> [--size 1024 --samples 16]
Writes public/models/characters/survivor_<n>.glb: one baked mesh in the rest pose of the game's humanoid skeleton
(characters.js buildHumanoid): standing, arms straight down, hips joint at 0.98 m, shoulders at x +-0.25, hips at x +-0.1.
The game skins it onto those same joints at load (src/net/survivor.js), so every existing animation drives it.
Frame: Blender Z up, front = Blender -Y (= game +Z); x = game x.
  0 Hank Duarte  stevedore: amber hi-vis rain jacket with reflective tape, hard hat, navy work trousers, rubber boots, stubble beard
  1 Mara Quill   keeper's apprentice: long teal oilskin, knit scarf, hair in a bun, leather boots
  2 Old Fenwick  bosun: navy double-breasted pea coat with brass buttons, red watch cap, big white beard
  3 Tully Roe    young fisherman: green chest waders over a cream cable-knit sweater, bucket hat
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitlib as K
from kitlib import box, cyl, lathe, sphere, torus, tube, pmat, R, PARTS
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
V = int(argv[0]) if argv and argv[0].isdigit() else 0
opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
F = -1   # front is -Y

def fabric(name, c, rough=0.85, bstr=1.0, grime=0.6, wear=0.15): return pmat(name, c, rough, 0.0, wear=wear, grime=grime, bump='fabric', bstr=bstr, dust=0.35)
SKINS = [(0.62, 0.42, 0.3), (0.78, 0.58, 0.46), (0.7, 0.52, 0.42), (0.45, 0.3, 0.2)]
SKIN = pmat('skin', SKINS[V], 0.55, 0.0, grime=0.15, bump='cast', bstr=0.15, dust=0.0)
LIP = pmat('lip', tuple(c * 0.82 for c in SKINS[V][:1]) + (SKINS[V][1] * 0.6, SKINS[V][2] * 0.6), 0.45, 0.0, grime=0.05, bump=None, dust=0.0)
EYEW = pmat('sclera', (0.9, 0.88, 0.84), 0.12, 0.0, grime=0.0, bump=None, dust=0.0)
IRIS = pmat('iris', [(0.25, 0.17, 0.08), (0.12, 0.35, 0.42), (0.3, 0.4, 0.5), (0.2, 0.32, 0.12)][V], 0.1, 0.0, grime=0.0, bump=None, dust=0.0)
PUPIL = pmat('pupil', (0.01, 0.01, 0.01), 0.05, 0.0, grime=0.0, bump=None, dust=0.0)
HAIR = pmat('hair', [(0.08, 0.06, 0.05), (0.25, 0.12, 0.05), (0.85, 0.84, 0.8), (0.32, 0.2, 0.1)][V], 0.7, 0.0, grime=0.1, bump='fabric', bstr=1.6, dust=0.0)
RUBBER = pmat('boot_rubber', (0.03, 0.03, 0.035), 0.6, 0.0, wear=0.3, grime=0.8, bump='stipple', bstr=0.6)
LEATHER = pmat('leather', (0.25, 0.14, 0.07), 0.55, 0.0, wear=0.5, bare=(0.45, 0.3, 0.18), grime=0.7, bump='cast', bstr=0.5)
TAPE = pmat('reflect_tape', (0.75, 0.76, 0.78), 0.3, 0.6, wear=0.4, grime=0.6, bump='brushed', bstr=0.3)
BRASS = K.BRASS; VOID = K.VOID; GLOVE = pmat('work_glove', (0.55, 0.45, 0.25), 0.8, 0.0, wear=0.4, grime=0.9, bump='fabric', bstr=1.2)

def tr(o, m): o.data.transform(m); return o
def ring(z, r, depth, mat, h=0.02, x=0.0, y=0.0, sx=1.0):   # a band hugging an elliptical body section
    o = lathe([(r, -h / 2), (r, h / 2)], (0, 0, 0), mat, 32, cap=False)
    return tr(o, Matrix.Translation((x, y, z)) @ Matrix.Diagonal((sx, depth / r, 1, 1)))

# ---------------- head: a shaped sphere with a real face ----------------
def head(cz=1.80):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=56, v_segments=40, radius=0.1)
    g = lambda d2, s: math.exp(-d2 / (s * s))
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.84; z *= 1.12; y *= 1.02
        fr = max(0.0, -y / 0.1)                                    # 1 at the face, 0 at the sides/back
        if z < 0: x *= 1 - 0.28 * (-z / 0.112) ** 1.6             # jaw tapers to the chin
        if z < -0.06 and fr > 0.3: y -= 0.012 * fr * min(1, (-z - 0.06) / 0.03)      # chin forward
        y -= 0.03 * g(x * x + ((z + 0.012) * 0.55) ** 2, 0.013) * fr * (1 + max(0, -(z + 0.012)) * 18)   # nose, fuller at the tip
        y -= 0.007 * fr * g((x) ** 2 * 0.25 + (z - 0.036) ** 2, 0.012)                 # brow ridge
        for s in (-1, 1):
            y += 0.009 * fr * g((x - s * 0.032) ** 2 + (z - 0.018) ** 2, 0.013)       # eye sockets
            y -= 0.006 * fr * g((x - s * 0.05) ** 2 + (z + 0.004) ** 2, 0.016)        # cheekbones
            y -= 0.004 * fr * g((x - s * 0.012) ** 2 + (z + 0.036) ** 2, 0.008)       # nostril wings
        y -= 0.008 * fr * g(x * x * 0.35 + (z + 0.05) ** 2, 0.007)                     # upper lip
        y -= 0.008 * fr * g(x * x * 0.4 + (z + 0.064) ** 2, 0.007)                     # lower lip
        y += 0.004 * fr * g(x * x * 0.3 + (z + 0.057) ** 2, 0.0025)                    # mouth line
        v.co = Vector((x, y, z + cz))
    o = K._obj(bpy.data.meshes.new('head'), SKIN); bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    # lips coloured separately (a thin overlay shell), eyes, brows, ears, neck
    for zc, w in ((-0.05, 0.022), (-0.064, 0.02)):
        sphere(0.006, (0, F * 0.097, cz + zc * 1.12), LIP, 16, 8, scale=(w / 0.006, 0.6, 0.85))
    for s in (-1, 1):
        ex, ez, ey = s * 0.0268, cz + 0.02, F * 0.0735
        sphere(0.0125, (ex, ey, ez), EYEW, 16, 10)
        sphere(0.0062, (ex, ey + F * 0.0098, ez), IRIS, 14, 8, scale=(1, 0.5, 1))
        sphere(0.003, (ex, ey + F * 0.0128, ez), PUPIL, 10, 6, scale=(1, 0.4, 1))
        tube([(s * 0.012, F * 0.088, cz + 0.043), (s * 0.03, F * 0.088, cz + 0.047), (s * 0.048, F * 0.08, cz + 0.042)], 0.0035, HAIR, ring=6)   # brow
        tube([(s * 0.014, F * 0.0855, ez + 0.011), (s * 0.027, F * 0.087, ez + 0.0145), (s * 0.04, F * 0.082, ez + 0.01)], 0.0022, SKIN, ring=6)  # upper lid
        e = sphere(0.032, (s * 0.083, F * 0.0, cz + 0.008), SKIN, 16, 10, scale=(0.32, 0.62, 1.0))                # ear
        torus(0.016, 0.004, (s * 0.088, F * 0.0, cz + 0.008), SKIN, 'X', 20, 6)                                 # ear rim
    cyl(0.052, 0.16, (0, 0.004, cz - 0.16), SKIN, 24, r2=0.048)                                                 # neck

# ---------------- body parts ----------------
def torso(mat, z0=0.9, z1=1.58, long=0.0):
    prof = [(0.165, z0 - long), (0.17, z0), (0.155, 1.06), (0.165, 1.22), (0.182, 1.4), (0.19, 1.5), (0.15, z1), (0.06, z1 + 0.02)]
    o = lathe(prof, (0, 0, 0), mat, 40)
    for v in o.data.vertices:   # flatter front/back, a little chest
        v.co.y *= 0.66 if v.co.z > 1.0 else 0.72
        if v.co.y < 0 and 1.25 < v.co.z < 1.5: v.co.y *= 1.08
    return o
def limb(x, z0, z1, r0, r1, mat, seg=20):   # a sleeve / trouser leg from z0 (top) to z1
    return lathe([(r1, z1), (r0, z0)], (x, 0, 0), mat, seg)
def arm(s, sleeve, cuff=None, hand=SKIN, glove=False):
    x = s * 0.25
    sphere(0.068, (x - s * 0.01, 0, 1.53), sleeve, 20, 12, scale=(1, 0.95, 0.95))      # shoulder cap
    limb(x, 1.56, 1.29, 0.06, 0.054, sleeve); sphere(0.055, (x, 0, 1.285), sleeve, 16, 10)    # upper arm, elbow
    limb(x, 1.285, 1.06, 0.052, 0.044, sleeve)
    ring(1.27, 0.057, 0.057, VOID, 0.004, x=x); ring(1.3, 0.058, 0.058, VOID, 0.003, x=x)        # elbow creases
    if cuff: ring(1.07, 0.048, 0.048, cuff, 0.03, x=x)
    hm = GLOVE if glove else hand
    box(0.055, 0.03, 0.08, (x, 0, 1.0), hm, bev=0.012, segs=2)                                    # palm
    for i, dx in enumerate((-0.019, -0.006, 0.007, 0.019)):                                       # fingers, curled a little
        cyl(0.0075, 0.06 - abs(i - 1.5) * 0.006, (x + dx * (1 if s > 0 else -1) * 0 + dx, F * 0.004, 0.935), hm, 8, r2=0.0065)
    o = cyl(0.009, 0.045, (0, 0, 0), hm, 8); tr(o, Matrix.Translation((x - s * 0.033, F * 0.014, 0.985)) @ Matrix.Rotation(R(s * 30), 4, 'Y'))   # thumb
def leg(s, trouser, boot, cuffz=0.22):
    x = s * 0.1
    limb(x, 0.95, 0.5, 0.082, 0.064, trouser, 24); sphere(0.064, (x, 0, 0.49), trouser, 16, 10)
    limb(x, 0.49, cuffz - 0.02, 0.06, 0.056, trouser, 24)
    ring(0.5, 0.066, 0.066, VOID, 0.004, x=x)
    lathe([(0.062, 0.03), (0.064, 0.08), (0.058, cuffz + 0.02), (0.062, cuffz + 0.04)], (x, 0, 0), boot, 24)      # boot shaft
    box(0.1, 0.25, 0.07, (x, F * 0.055, 0.035), boot, bev=0.03, segs=3)                                          # foot
    box(0.108, 0.262, 0.018, (x, F * 0.055, 0.009), RUBBER, bev=0.006)                                           # sole

def buttons(zs, xs, mat, y=F * 0.13, r=0.011):
    for z in zs:
        for xx in xs: o = cyl(r, 0.006, (0, 0, 0), mat, 12); tr(o, Matrix.Translation((xx, y, z)) @ Matrix.Rotation(R(90), 4, 'X'))

def build(v):
    head(1.8)
    if v == 0:   # ---- Hank: stevedore ----
        JK = fabric('hivis_jacket', (0.95, 0.5, 0.04), 0.6, 0.6, 0.7); TR = fabric('work_trousers', (0.07, 0.09, 0.16));
        torso(JK, long=0.05); arm(-1, JK, TAPE, glove=True); arm(1, JK, TAPE, glove=True)
        for z in (1.12, 1.2): ring(z, 0.162, 0.115, TAPE, 0.03)                                                   # reflective bands
        for s in (-1, 1): ring(1.38, 0.059, 0.059, TAPE, 0.025, x=s * 0.25)
        box(0.012, 0.01, 0.58, (0, F * 0.125, 1.25), K.DARK)                                                       # zipper
        for s in (-1, 1): box(0.1, 0.02, 0.08, (s * 0.09, F * 0.12, 1.03), JK, bev=0.008); box(0.104, 0.024, 0.02, (s * 0.09, F * 0.122, 1.075), JK, bev=0.004)   # pockets + flaps
        torus(0.085, 0.022, (0, 0.005, 1.58), JK, 'Z', 28, 8)                                                     # collar
        leg(-1, TR, RUBBER); leg(1, TR, RUBBER)
        HAT = pmat('hard_hat', (0.92, 0.72, 0.05), 0.35, 0.0, wear=0.4, grime=0.7, bump='cast', bstr=0.3)
        sphere(0.112, (0, 0.004, 1.86), HAT, 28, 14, z0=0.0, scale=(0.95, 1.08, 0.85)); box(0.2, 0.06, 0.012, (0, F * 0.1, 1.865), HAT, bev=0.004)   # shell + peak
        ring(1.865, 0.107, 0.12, HAT, 0.014)
        for _ in range(140):   # stubble beard
            a = np.random.uniform(-1.2, 1.2); zz = np.random.uniform(1.715, 1.775)
            sphere(0.0018, (math.sin(a) * 0.075 * (1 - (1.775 - zz) * 3), F * math.cos(a) * 0.075 * 0.95, zz), HAIR, 4, 3)
        sphere(0.097, (0, 0.012, 1.83), HAIR, 24, 12, z0=-0.1, scale=(0.9, 1.02, 0.9))                          # cropped hair under the hat
    elif v == 1:   # ---- Mara: keeper's apprentice ----
        CT = pmat('oilskin', (0.08, 0.42, 0.42), 0.4, 0.0, wear=0.35, bare=(0.15, 0.55, 0.52), grime=0.6, bump='peel', bstr=0.5)
        TR = fabric('grey_trousers', (0.18, 0.18, 0.2)); SC = fabric('scarf', (0.55, 0.12, 0.1), bstr=1.8)
        torso(CT, long=0.28); arm(-1, CT, CT); arm(1, CT, CT)
        buttons((1.0, 1.14, 1.28, 1.42), (0.0,), K.DARK, r=0.013)
        box(0.006, 0.01, 0.8, (0.03, F * 0.126, 1.12), VOID)                                                    # placket edge
        for s in (-1, 1): box(0.11, 0.02, 0.09, (s * 0.1, F * 0.122, 0.98), CT, bev=0.01)
        torus(0.07, 0.03, (0, 0.0, 1.6), SC, 'Z', 28, 10); tube([(0.03, F * 0.11, 1.58), (0.05, F * 0.13, 1.45), (0.04, F * 0.13, 1.33)], 0.02, SC, ring=8)   # scarf + tail
        leg(-1, TR, LEATHER, 0.3); leg(1, TR, LEATHER, 0.3)
        sphere(0.104, (0, 0.012, 1.825), HAIR, 28, 14, z0=-0.25, scale=(0.9, 1.04, 0.95))                       # hair
        sphere(0.04, (0, 0.1, 1.88), HAIR, 16, 10); torus(0.03, 0.01, (0, 0.085, 1.87), HAIR, 'B', 16, 6)       # bun + tie
        for s in (-1, 1): tube([(s * 0.07, F * 0.06, 1.88), (s * 0.085, F * 0.06, 1.8), (s * 0.08, F * 0.05, 1.74)], 0.012, HAIR, ring=6)   # loose strands
    elif v == 2:   # ---- Old Fenwick: bosun ----
        CT = fabric('pea_coat', (0.05, 0.07, 0.15), 0.9, 1.4, 0.5); TR = fabric('bosun_trousers', (0.22, 0.22, 0.24))
        torso(CT, long=0.2); arm(-1, CT, CT); arm(1, CT, CT)
        buttons((1.04, 1.18, 1.32), (-0.06, 0.06), BRASS, r=0.013)
        for s in (-1, 1): box(0.012, 0.016, 0.3, (s * 0.1, F * 0.124, 1.42), CT, bev=0.004, rot=(0, s * -25, 0))   # lapels
        torus(0.09, 0.028, (0, 0.005, 1.575), CT, 'Z', 28, 8)
        leg(-1, TR, RUBBER, 0.25); leg(1, TR, RUBBER, 0.25)
        CAP = fabric('watch_cap', (0.62, 0.08, 0.08), bstr=2.0)
        sphere(0.106, (0, 0.006, 1.86), CAP, 28, 14, z0=-0.05, scale=(0.92, 1.03, 0.95)); ring(1.86, 0.1, 0.108, CAP, 0.04)   # cap + turn-up
        beard = sphere(0.085, (0, F * 0.035, 1.735), HAIR, 28, 16, scale=(0.95, 0.7, 1.05))                      # big white beard
        for vv in beard.data.vertices:
            if vv.co.y > F * 0.02 + 0.03: vv.co.y = F * 0.02 + 0.03                                              # flat against the jaw
        tube([(-0.04, F * 0.1, 1.755), (0, F * 0.104, 1.75), (0.04, F * 0.1, 1.755)], 0.011, HAIR, ring=8)       # moustache
        for s in (-1, 1): sphere(0.03, (s * 0.075, 0.0, 1.8), HAIR, 12, 8, scale=(0.5, 1, 0.9))                  # side hair
    else:   # ---- Tully: young fisherman ----
        SW = fabric('cable_knit', (0.86, 0.8, 0.66), 0.95, 2.2, 0.35); WD = pmat('waders', (0.12, 0.3, 0.12), 0.5, 0.0, wear=0.3, grime=0.75, bump='peel', bstr=0.5)
        torso(SW, z1=1.58); arm(-1, SW, SW); arm(1, SW, SW)
        for x in (-0.06, 0.0, 0.06): tube([(x, F * 0.122, 1.5), (x + 0.008, F * 0.126, 1.35), (x, F * 0.124, 1.2)], 0.008, SW, ring=6)   # cable knit ribs
        lathe([(0.168, 0.9), (0.158, 1.06), (0.168, 1.2), (0.172, 1.28)], (0, 0, 0), WD, 40); o = PARTS[-1]
        for vv in o.data.vertices: vv.co.y *= 0.72
        for s in (-1, 1): box(0.035, 0.012, 0.34, (s * 0.09, F * 0.11, 1.42), WD, bev=0.004, rot=(-6, 0, 0)); box(0.035, 0.012, 0.34, (s * 0.09, 0.1, 1.42), WD, bev=0.004)   # braces
        for s in (-1, 1): box(0.04, 0.02, 0.03, (s * 0.09, F * 0.122, 1.27), K.STEEL, bev=0.004)
        box(0.14, 0.02, 0.1, (0, F * 0.126, 1.17), WD, bev=0.01)                                                 # bib pocket
        leg(-1, WD, WD, 0.45); leg(1, WD, WD, 0.45)
        HAT = fabric('bucket_hat', (0.55, 0.5, 0.32), bstr=1.4)
        sphere(0.104, (0, 0.006, 1.86), HAT, 28, 14, z0=0.0, scale=(0.94, 1.0, 0.8)); lathe([(0.1, 1.86), (0.15, 1.83), (0.152, 1.825)], (0, 0.006, 0), HAT, 32, cap=False)
        sphere(0.1, (0, 0.012, 1.82), HAIR, 24, 12, z0=-0.3, scale=(0.9, 1.0, 0.9))
        for _ in range(90):
            a = np.random.uniform(-1.1, 1.1); zz = np.random.uniform(1.72, 1.77)
            sphere(0.0015, (math.sin(a) * 0.072, F * math.cos(a) * 0.072, zz), HAIR, 4, 3)

np.random.seed(7 + V)
build(V)
K.finish(f'survivor_{V}', os.path.join(ROOT, 'public', 'models', 'characters', f'survivor_{V}.glb'), os.path.join(ROOT, 'tools', 'blender', 'survivors'),
         opt('--size', 1024), opt('--samples', 16))
