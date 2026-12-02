"""Co-op player characters: four original harbor survivors, one per co-op slot (slot colour in the outfit).
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_survivors.py -- <0-3>
        [--quick head|body] [--rebake] [--size 2048] [--samples 16] [--tris 36000]
    --reskin weights and exports again from the saved .blend (~1 min); --rebake bakes and exports again from tools/blender/survivors/survivor_<n>.blend without remeshing (~5 min)
Sculpted as signed-distance clay with charlib (head and hands meshed at 1 mm, the figure at 2 mm), baked onto a ~36k-triangle
game mesh, skinned to the game's humanoid joints (characters.js buildHumanoid) and written to
public/models/characters/survivor_<n>.glb. Rest pose: standing, arms straight down, hips joint at 0.98 m, shoulders at
x +-0.25, hips at x +-0.1. Frame: Blender Z up, front = Blender -Y (= game +Z); x = game x.
  0 Hank Duarte  stevedore: amber hi-vis rain jacket with reflective tape, hard hat, navy work trousers, rubber boots, stubble
  1 Mara Quill   keeper's apprentice: long teal oilskin, red knit scarf, hair in a bun, leather boots
  2 Old Fenwick  the bosun who stayed too long in the marsh: half man, half swamp; mud-caked pea coat, rotted red watch cap, weed-hung beard
  3 Tully Roe    young fisherman: green chest waders over a cream cable-knit sweater, bucket hat, stubble
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
import charlib as C
from charlib import (Sph, Ell, RCone, RBox, Tor, Tube, Half, Above, Below, U, I, Sub, Offset, Fn, Clay, Garment, MAT,
                     ss, fbm, perlin, V3, smax, smin, rotm, F32)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
V = int(argv[0]) if argv and argv[0].isdigit() else 0
opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
QUICK = opt('--quick', '') or None
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = opt('--out', os.path.join(ROOT, 'tools', 'blender', 'survivors'))
bpy.ops.wm.read_factory_settings(use_empty=True)

H0 = 1.72   # eye level
def hp(x, y, z): return (x, y, H0 + z)

class Onion(C.Prim):
    def __init__(s, p, t): s.p, s.t = p, F32(t); s.lo, s.hi = p.lo - t, p.hi + t
    def __call__(s, P): return np.abs(s.p(P)) - s.t * 0.5

def surf_y(p, x, z, y0=-0.4, y1=0.05):
    """front surface of prim p along the ray (x, y0..y1, z): the first y (from the front) where p < 0"""
    ys = np.linspace(y0, y1, 600, dtype=F32); P = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], 1)
    d = p(P); i = int(np.argmax(d < 0)); return float(ys[max(0, i - 1)] + (ys[i] - ys[max(0, i - 1)]) * 0.5)
def surf_x(p, y, z, x0=0.45, x1=0.0):
    xs = np.linspace(x0, x1, 600, dtype=F32); P = np.stack([xs, np.full_like(xs, y), np.full_like(xs, z)], 1)
    d = p(P); i = int(np.argmax(d < 0)); return float(xs[max(0, i - 1)])

# ================================================================== head
def lid(c, r, t, zu, zl, cu, cl, roll):
    c = V3(c); M = rotm(0, roll, 0)
    def f(P):
        q = (P - c) @ M
        shell = np.abs(np.sqrt((q ** 2).sum(1)) - (r + t * 0.5)) - t * 0.5
        up = (zu - cu * (q[:, 1] + r)) - q[:, 2]
        lo = q[:, 2] - (zl + cl * (q[:, 1] + r))
        return smax(smax(shell, np.minimum(up, lo), 0.0007), q[:, 1] - 0.003, 0.002)
    e = r + t + 0.004; return Fn(f, c - e, c + e)

def head(S, P, skin='skin'):
    hf = Clay()     # skull form for hair, caps and hats
    def both(p, k):
        S.add(p, skin, k, g='H'); hf.add(p, None, k); return p
    both(Ell(hp(0, 0.012, 0.045), P['skull']), 0)
    both(Ell(hp(0, -0.03, -0.03), P['face']), 0.03)
    jw = P['jaw_w']
    for s in (-1, 1):
        both(Ell(hp(s * P['cheek_x'], P['cheek_y'], -0.012), P['cheek'], rot=(0, 0, -s * 22)), 0.018)
        both(Ell(hp(s * (jw + 0.0), -0.01, -0.058), (0.011, 0.022, 0.026)), 0.02)                  # masseter
        both(Tube([hp(s * (P['cheek_x'] + 0.008), -0.046, -0.008), hp(s * 0.0655, -0.012, -0.012), hp(s * 0.066, 0.006, -0.014)], [0.009, 0.0075, 0.006]), 0.012)   # zygomatic arch
    jw = P['jaw_w']
    for s in (-1, 1):
        both(Tube([hp(s * 0.062, 0.02, -0.022), hp(s * jw, 0.012, -0.08), hp(s * jw * 0.6, -0.048, -0.099),
                   hp(s * 0.012, P['chin_y'] + 0.006, P['chin_z'] + 0.001)], [0.0105, 0.012, 0.0105, 0.0095]), 0.02)
    for s in (-1, 1):
        if P['fill'] > 0: both(Ell(hp(s * 0.045, -0.06, -0.05), (0.019 * P['fill'], 0.017 * P['fill'], 0.024)), 0.022)   # buccal fat: no gaunt hollow
        if P['fill'] > 0:   # and the hollow between the muzzle and the jaw, which on a narrow jaw left the muzzle bulging like a pod
            f = P['fill']; both(Ell(hp(s * 0.036, -0.064, -0.08), (0.013 * f, 0.015 * f, 0.018)), 0.02)
    both(Ell(hp(0, P['chin_y'], P['chin_z']), P['chin']), 0.016)
    both(Ell(hp(0, -0.064, -0.064), (0.033, 0.03, 0.028)), 0.02)                                   # muzzle
    by = P['brow_y']
    both(Tube([hp(-0.052, by + 0.022, 0.016), hp(-0.026, by + 0.008, 0.022), hp(0, by + 0.006, 0.019),
               hp(0.026, by + 0.008, 0.022), hp(0.052, by + 0.022, 0.016)], [P['brow'] * 0.45, P['brow'], P['brow'], P['brow'], P['brow'] * 0.45]), 0.016)
    # eyes: carve the sockets, set the eyeballs, lids over them
    ex, ey, ez, er = P['eye_x'], P['eye_y'], P['eye_z'], P['eye_r']
    eyes = []
    # the socket is a soft, shallow hollow no wider than the lids: a bigger carve left a trench round each eye and the
    # eyeball dome stood proud inside it (read as goggles)
    for s in (-1, 1):
        S.sub(Ell(hp(s * ex, ey - 0.0085, ez + 0.0015), (0.0158, 0.0085, 0.0102), rot=(0, 0, -s * 10)), k=0.009)
    for s in (-1, 1):
        c = hp(s * ex, ey, ez); eyes.append((c, er))
        S.add(Sph(c, er), 'eye', 0, g='H')
        S.add(lid(c, er, P['lid_t'], P['lid_up'], P['lid_lo'], 0.62, 0.48, s * P['tilt']), skin, 0.0038)   # lids blend into brow and cheek
        S.add(Ell(hp(s * (ex + 0.002), ey + 0.0045, ez - 0.001), (0.0195, 0.0105, 0.0145), rot=(0, 0, -s * 10)), skin, 0.006, g='H')   # orbital fill round the lids
        # the lid-to-eyeball fillet is skin: only the eyeball's own surface keeps the eye material (else glossy crescents
        # of sclera baked into the eye corners)
        S.paint(Fn(lambda Q, c=V3(c), r=er: np.maximum((r + 0.0007) - np.sqrt(((Q - c) ** 2).sum(1)), np.sqrt(((Q - c) ** 2).sum(1)) - (r + 0.004)),
                   V3(c) - (er + 0.005), V3(c) + (er + 0.005)), skin)   # a shell 0.7-4 mm off the eyeball
    for s in (-1, 1):
        pts = [(s * ex + s * dx, surf_y(S, s * ex + s * dx, H0 + ez + dz) + 0.0009, H0 + ez + dz) for dx, dz in ((-0.012, 0.0075), (-0.004, 0.0105), (0.005, 0.0105), (0.0125, 0.0068))]
        S.sub(Tube(pts, [0.0005, 0.0009, 0.0009, 0.0005]), 0.0018)
        pts = [(s * ex + s * dx, surf_y(S, s * ex + s * dx, H0 + ez + dz) + 0.0008, H0 + ez + dz) for dx, dz in ((-0.009, -0.0085), (0.0, -0.0105), (0.01, -0.0085))]
        S.sub(Tube(pts, [0.0004, 0.0007, 0.0004]), 0.002)
    # nose
    nl, nw = P['nose_len'], P['nose_w']
    S.add(RCone(hp(0, -0.081, 0.010), hp(0, -0.081 - 0.022 * nl, 0.010 - 0.046 * nl), 0.0052 * nw, 0.0064 * nw, sq=(1.0, 0.85)), skin, 0.012)
    if P.get('nose_bump'): S.add(Ell(hp(0, -0.089 - 0.004, -0.012), (0.006 * nw, 0.004, 0.008)), skin, 0.006)
    tip = V3(hp(0, -0.081 - 0.026 * nl + P['tip_y'], 0.010 - 0.051 * nl))
    S.add(Ell(tip, (0.0088 * nw * P['tip_r'], 0.0078 * P['tip_r'], 0.0078 * P['tip_r'])), skin, 0.008)
    for s in (-1, 1):
        S.add(Ell((s * 0.0125 * nw, tip[1] + 0.015, tip[2] - 0.0045), (0.0072 * nw, 0.0078, 0.0062), rot=(0, 0, s * 20)), skin, 0.007)
        S.sub(Tube([(s * 0.0185 * nw, tip[1] + 0.0105, tip[2] + 0.0005), (s * 0.0205 * nw, tip[1] + 0.017, tip[2] - 0.0045), (s * 0.017 * nw, tip[1] + 0.0175, tip[2] - 0.0085)], 0.0011), 0.002)   # alar groove
    S.add(RCone((0, tip[1] + 0.003, tip[2] - 0.007), hp(0, -0.089, -0.052), 0.0036, 0.0042), skin, 0.004)
    for s in (-1, 1):
        S.sub(Ell((s * 0.0068 * nw, tip[1] + 0.0085, tip[2] - 0.0095), (0.0033 * nw, 0.0055, 0.0022), rot=(-18, 0, s * 18)), 0.0012, 'nostril')
    # mouth
    mz, mw, lu, ll = P['mouth_z'], P['mouth_w'], P['lip_up'], P['lip_lo']
    for s in (-1, 1): S.add(RCone(hp(s * 0.0045, -0.0905, -0.052), hp(s * 0.0052, -0.0972, mz + 0.006), 0.0022, 0.0024), skin, 0.003)   # philtrum
    S.add(Tube([hp(-mw, -0.0855, mz + 0.001), hp(-mw * 0.5, -0.0938, mz + 0.0035), hp(-0.004, -0.0962, mz + 0.0048), hp(0, -0.0957, mz + 0.0042),
                hp(0.004, -0.0962, mz + 0.0048), hp(mw * 0.5, -0.0938, mz + 0.0035), hp(mw, -0.0855, mz + 0.001)],
               [0.0022, lu * 0.85, lu, lu * 0.95, lu, lu * 0.85, 0.0022], sq=(0.75, 0.8), side=(0, 0, 1)), 'lip', 0.004)
    S.add(Tube([hp(-mw * 0.88, -0.0855, mz - 0.0015), hp(-mw * 0.45, -0.0925, mz - 0.0056), hp(0, -0.0942, mz - 0.0064),
                hp(mw * 0.45, -0.0925, mz - 0.0056), hp(mw * 0.88, -0.0855, mz - 0.0015)],
               [0.0024, ll * 0.9, ll, ll * 0.9, 0.0024], sq=(0.8, 0.8), side=(0, 0, 1)), 'lip', 0.004)
    S.sub(Tube([hp(-mw - 0.002, -0.087, mz), hp(-mw * 0.5, -0.096, mz + 0.0005), hp(0, -0.099, mz + 0.0008),
                hp(mw * 0.5, -0.096, mz + 0.0005), hp(mw + 0.002, -0.087, mz)], 0.009, sq=(0.12, 1.0), side=(0, 0, 1)), 0.001, 'mouth')
    for s in (-1, 1): S.sub(Sph(hp(s * (mw + 0.002), -0.087, mz), 0.0022), 0.002)
    for s in (-1, 1):
        a = P['age']; yf = min(1.0, 0.4 + 1.2 * a)   # nasolabial fold: full from age 0.5 up, fainter on a young face
        S.sub(Tube([hp(s * 0.0215, -0.0905, -0.046), hp(s * 0.028, -0.089, -0.06), hp(s * (mw + 0.006), -0.085, -0.078)], (0.0008 + 0.0008 * a) * yf), 0.0025)
        S.add(Tube([hp(s * 0.027, -0.0845, -0.044), hp(s * 0.0335, -0.0825, -0.059), hp(s * (mw + 0.011), -0.078, -0.078)], (0.0022 + 0.0015 * a) * yf), skin, 0.01)
    # eyebrows
    bh = P['brow_hair']; P['brow_pts'] = []
    for s in (-1, 1):
        pts = []
        for x, z in ((0.012, 0.0165), (0.026, 0.0215), (0.04, 0.0215), (0.051, 0.0165)):
            pts.append((s * x, surf_y(S, s * x, H0 + z) + 0.0003, H0 + z))
        rr = [0.0026 * bh, 0.0028 * bh, 0.0024 * bh, 0.0016 * bh]; P['brow_pts'].append((pts, rr))
        S.add(Tube(pts, [r * 0.7 for r in rr], sq=(1.0, 0.5), side=(0, 0, 1)), 'brow', 0.0015)
    # ears
    for s in (-1, 1): ear(S, s, P, skin)
    # neck
    S.add(RCone(hp(0, 0.016, -0.235), hp(0, 0.008, -0.06), P['neck'], P['neck'] * 0.9), skin, 0.022, g='N')
    for s in (-1, 1): S.add(RCone(hp(s * 0.05, 0.03, -0.05), hp(s * 0.014, -0.036, -0.2), 0.012, 0.012), skin, 0.016, g='N')
    if P.get('adam'): S.add(Ell(hp(0, -0.046, -0.13), (0.008, 0.007, 0.012)), skin, 0.01, g='N')
    S.disp(RBox(hp(0, 0, -0.03), (0.1, 0.13, 0.2)), lambda Q: 0.00035 * fbm(Q, 70, 2, 5.0))     # soft fleshy irregularity
    return hf, eyes

def ear(S, s, P, skin):
    k = P['ear']; Ce = V3(hp(s * 0.0735, 0.016, -0.014)); rot = (-15, 0, -s * 20); M = rotm(*rot)
    W = lambda u, v, w: tuple(Ce + M @ V3((s * u * k, v * k, w * k)))
    S.add(Ell(W(0.004, 0, 0), (0.0055 * k, 0.0175 * k, 0.031 * k), rot), skin, 0.004, g='H')
    rim = [W(0.0065, 0.0165 * math.cos(t) * 0.96, 0.03 * math.sin(t) * 0.96) for t in np.radians([112, 80, 45, 10, -25, -60])]
    S.add(Tube(rim, [0.0022 * k, 0.003 * k, 0.0032 * k, 0.003 * k, 0.0028 * k, 0.0022 * k]), skin, 0.002)
    S.add(Tube([W(0.006, 0.009, 0.015), W(0.0068, 0.006, 0.0), W(0.006, 0.002, -0.012)], 0.0018 * k), skin, 0.0025)   # antihelix
    S.sub(Ell(W(0.0085, -0.002, -0.004), (0.0045 * k, 0.0075 * k, 0.0095 * k), rot), 0.002)                       # concha
    S.add(Ell(W(0.002, 0.002, -0.026), (0.0045 * k, 0.0075 * k, 0.0085 * k), rot), skin, 0.003)                   # lobe
    S.add(Ell(W(0.0045, -0.0105, -0.006), (0.003 * k, 0.003 * k, 0.005 * k), rot), skin, 0.002)                   # tragus

def hairline(P, front=0.072, side=0.03, burn=-0.015, back=-0.07):
    """region above a hairline that runs around the head (inside < 0); local z relative to eye level"""
    a = np.radians([0, 40, 57, 72, 81, 89, 96, 120, 143, 180]); z = np.array([front, front - 0.004, 0.05, side, burn, burn, side - 0.005, side - 0.01, back + 0.02, back])
    def f(Q):
        az = np.abs(np.arctan2(Q[:, 0], -(Q[:, 1] - 0.01))); return (H0 + np.interp(az, a, z)) - Q[:, 2]
    return Fn(f, (-0.2, -0.2, H0 - 0.12), (0.2, 0.2, H0 + 0.2))

# ================================================================== hands, boots
def hand(S, s, mat='skin', glove=0.0, nails=True, splay=8.0, webs=0.0):
    g = 'AL' if s < 0 else 'AR'
    # the hand hangs splayed out by `splay` degrees about the wrist: straight down, the palm and curled fingers touched the
    # hips, the sculpt fused hand and jacket, and the bridge stretched when the arms lifted
    a = math.radians(splay)
    W = V3((s * 0.252, 0.0, 1.035)); fw = V3((0, -1, 0))
    nv, dn = V3((-s * math.cos(a), 0, -math.sin(a))), V3((s * math.sin(a), 0, -math.cos(a)))
    at = lambda a, b, c: W + a * fw + b * nv + c * dn
    gl = glove
    S.add(RCone(at(0, 0, -0.035), at(0, 0.0, 0.012), 0.027 + gl, 0.025 + gl, sq=(0.78, 1.0), side=(1, 0, 0)), mat, 0.01, g=g)  # wrist
    S.add(RBox(at(0.002, -0.001, 0.05), (0.0125 + gl, 0.039 + gl, 0.043), 0.011), mat, 0.012, g=g)                             # palm
    S.add(Ell(at(0.024, 0.008, 0.036), (0.012 + gl, 0.016 + gl, 0.025)), mat, 0.01, g=g)                                         # thenar
    S.add(Ell(at(-0.03, 0.006, 0.048), (0.01 + gl, 0.012 + gl, 0.028)), mat, 0.01, g=g)                                          # hypothenar
    fingers = [(0.028, 0.091, (0.040, 0.024, 0.019), 0.0088, (12, 20, 10), 4), (0.009, 0.094, (0.044, 0.028, 0.020), 0.009, (16, 26, 14), 1),
               (-0.010, 0.092, (0.041, 0.027, 0.020), 0.0085, (20, 30, 16), -2), (-0.028, 0.086, (0.032, 0.019, 0.017), 0.0075, (26, 36, 20), -6)]
    roots = []
    for a0, c0, L, r0, curl, spread in fingers:
        if webs: spread *= 2.6   # webbed hands spread their fingers, so the skin between them shows
        p = at(a0, 0.0, c0); pts = [p]; th = 0.0; sp = math.radians(spread)
        for seg, ang in zip(L, curl):
            th += math.radians(ang); d = math.cos(th) * dn + math.sin(th) * nv; d = d * math.cos(sp) + fw * math.sin(sp)
            p = p + seg * d; pts.append(p)
        rr = [r0 + gl, r0 * 0.94 + gl, r0 * 0.86 + gl, r0 * 0.8 + gl]
        S.add(Tube(pts, rr), mat, 0.004, g=g); roots.append(pts)
        dor = math.sin(th) * dn - math.cos(th) * nv
        S.add(Sph(pts[0] - nv * 0.004, 0.0075 + gl), mat, 0.006, g=g)                                                         # knuckle
        if nails and not glove:
            nc = pts[3] - 0.0055 * d + dor * (rr[3] * 0.72)
            S.add(Ell(nc, (0.0052, 0.0052, 0.0052)), 'nail', 0.0012); S.paint(Sph(nc + dor * 0.001, 0.0056), 'nail')
    for f0, f1 in zip(roots[:-1], roots[1:]) if webs else ():   # webs between the fingers, out along the first joint
        a, b = V3(f0[0]), V3(f1[0]); ea, eb = a + webs * (V3(f0[1]) - a), b + webs * (V3(f1[1]) - b)
        S.add(membrane([a, ea, eb, b], 0.0011), mat, 0.003, g=g)
    th = [at(0.021, 0.010, 0.022), at(0.039, 0.016, 0.05), at(0.049, 0.02, 0.074), at(0.054, 0.022, 0.093)]
    S.add(Tube(th, [0.0118 + gl, 0.0104 + gl, 0.0094 + gl, 0.0082 + gl]), mat, 0.006, g=g)
    if nails and not glove:
        d = nrm_(th[3] - th[2]); nc = th[3] - 0.005 * d + V3((s, 0, 0)) * 0.006
        S.add(Ell(nc, (0.005, 0.005, 0.005)), 'nail', 0.0012); S.paint(Sph(nc + V3((s, 0, 0)) * 0.001, 0.0054), 'nail')
def nrm_(v): v = V3(v); return v / np.linalg.norm(v)

def boot(S, s, mat, sole, top=0.34, shaft=(0.052, 0.058), rim=None, laces=None):
    g = 'LL' if s < 0 else 'LR'; x = s * 0.098
    S.add(RCone((x, 0.004, 0.1), (x, 0.0, top), shaft[0], shaft[1], sq=(0.92, 1.0)), mat, 0.0, g=g)
    S.add(Ell((x, 0.045, 0.048), (0.045, 0.042, 0.048)), mat, 0.02, g=g)                         # heel
    S.add(RBox((x, -0.045, 0.042), (0.044, 0.085, 0.038), 0.03), mat, 0.03, g=g)                  # foot
    S.add(Ell((x + s * 0.002, -0.145, 0.036), (0.047, 0.06, 0.036)), mat, 0.02, g=g)              # toe
    S.add(Ell((x, -0.075, 0.075), (0.04, 0.06, 0.04)), mat, 0.03, g=g)                            # instep
    S.add(RBox((x + s * 0.001, -0.05, 0.011), (0.05, 0.138, 0.011), 0.007), sole, 0.002, g=g)    # sole
    for i in range(9): S.sub(RBox((x, -0.17 + i * 0.032, -0.001), (0.06, 0.006, 0.004), 0.002), 0.001)   # tread
    S.add(RBox((x, 0.058, 0.019), (0.044, 0.03, 0.019), 0.005), sole, 0.002, g=g)                # heel block
    if rim: S.add(Tor((x, 0.002, top - 0.004), shaft[1] + 0.001, 0.007, sq=(0.92, 1.0)), rim, 0.004)
    S.sub(Tor((x, 0.008, 0.125), 0.05, 0.0028, rot=(8, 0, 0)), 0.003)                                # ankle crease

# ================================================================== cloth helpers
def cloth_noise(amp, scale, region=None, seed=0.0):
    lo, hi = (region.lo, region.hi) if region is not None else ((-1, -1, -0.1), (1, 1, 2.2))
    return Fn(lambda P: amp * fbm(P, scale, 2, seed), lo, hi)
def folds(axis_pts, zc, zw, lam, amp, seed=0.0, around=None):
    """soft, irregular bunching ridges around a limb near height zc (width zw)"""
    def f(P):
        z = P[:, 2]; env = np.exp(-((z - zc) / zw) ** 2)
        w = (z + 0.014 * perlin(P * 16 + seed) + 0.004 * perlin(P * 55 + seed)) / lam
        r = (0.5 + 0.5 * np.cos(2 * np.pi * w)) ** 2 * np.clip(0.55 + 0.6 * perlin(P * 22 + seed + 3.3), 0, 1)
        if around is not None:
            ang = np.arctan2(P[:, 0] - around[0], -(P[:, 1] - around[1])); r = r * (0.5 + 0.5 * np.cos(ang - around[2])) ** 1.5
        return amp * env * r
    return f

def region_xz(xmin, xmax, zmin, zmax, y=(-1, 1)):
    return RBox(((xmin + xmax) / 2, (y[0] + y[1]) / 2, (zmin + zmax) / 2), ((xmax - xmin) / 2, (y[1] - y[0]) / 2, (zmax - zmin) / 2))


# ================================================================== body forms (loose shapes the garments are inflated from)
def XIn(w): return I(Half((w, 0, 0), (1, 0, 0)), Half((-w, 0, 0), (-1, 0, 0)))
def XOut(w): return U(Half((w, 0, 0), (-1, 0, 0)), Half((-w, 0, 0), (1, 0, 0)))
def slab(z0, z1): return I(Above(z0), Below(z1))
def XSide(sx, w): return Half((sx * w, 0, 0), (-sx, 0, 0))   # the side x * sx > w
def torso_form(chest=1.0, waist=1.0, hips=1.0, belly=1.0, back=1.0, drop=True):
    f = Clay()
    f.add(Ell((0, 0.0, 1.37), (0.165 * chest, 0.118 * chest, 0.19)), None, 0)
    f.add(Ell((0, -0.008 * belly, 1.14), (0.152 * waist, 0.116 * belly, 0.16)), None, 0.05)
    f.add(Ell((0, 0.008, 0.95), (0.168 * hips, 0.12, 0.13)), None, 0.05)
    if drop: f.add(RCone((0, 0.008, 0.97), (0, 0.012, 0.55), 0.166 * hips, 0.17 * hips, sq=(1.0, 0.72)), None, 0.04)   # hangs straight below the hips
    for s in (-1, 1): f.add(RCone((0, 0.01, 1.565), (s * 0.2, 0.004, 1.5), 0.068, 0.058), None, 0.05)
    f.add(Ell((0, 0.035, 1.45), (0.15 * back, 0.08 * back, 0.1)), None, 0.04)
    return f
def sleeve_form(s, r=1.0):
    f = Clay()
    f.add(Tube([(s * 0.236, 0.0, 1.47), (s * 0.25, 0.006, 1.29), (s * 0.252, 0.0, 1.06)], [0.05 * r, 0.043 * r, 0.037 * r]), None, 0)
    f.add(Ell((s * 0.222, 0.0, 1.475), (0.05 * r, 0.052 * r, 0.06)), None, 0.03)
    return f
def leg_form(s, r=1.0):
    f = Clay(); x = s * 0.1
    f.add(Tube([(x, 0.008, 0.95), (s * 0.098, -0.004, 0.5), (s * 0.096, 0.004, 0.08)], [0.088 * r, 0.058 * r, 0.05 * r]), None, 0)
    f.add(Ell((x, -0.018, 0.72), (0.07 * r, 0.07 * r, 0.16)), None, 0.04)
    f.add(Ell((x, 0.02, 0.36), (0.05 * r, 0.05 * r, 0.1)), None, 0.03)
    return f
def upper_form(S, chest=1.0, waist=1.0, hips=1.0, belly=1.0, sleeve=1.0, drop=True):
    """torso + both sleeves, tagged for skinning"""
    T = torso_form(chest, waist, hips, belly, drop=False); f = Clay(); f.add(T, None, 0); S.tag(T, 'T')   # the tag leaves out the drop: thighs stay with the legs
    if drop: f.add(RCone((0, 0.008, 0.97), (0, 0.012, 0.55), 0.166 * hips, 0.17 * hips, sq=(1.0, 0.72)), None, 0.04)
    for s in (-1, 1):
        sl = sleeve_form(s, sleeve); f.add(sl, None, 0.025); S.tag(sl, 'AL' if s < 0 else 'AR')
    return f
def lower_form(S, r=1.0, hips=1.0):
    pel = Ell((0, 0.008, 0.96), (0.17 * hips, 0.122, 0.12)); f = Clay(); f.add(pel, None, 0); S.tag(pel, 'T')
    for s in (-1, 1):
        lg = leg_form(s, r); f.add(lg, None, 0.012); S.tag(lg, 'LL' if s < 0 else 'LR')
    return f
def patch(S, form, off, mat, region, k=0.002, kr=0.003, disp=None):
    """a raised layer that follows a garment: pockets, flaps, tape, patches"""
    return S.add(Garment(form, off, region, kr, disp), mat, k)
def frontbox(x, z, hw, hh, y0=-0.4, y1=-0.02, r=0.004): return RBox((x, (y0 + y1) / 2, z), (hw, (y1 - y0) / 2, hh), r)
def backbox(x, z, hw, hh, r=0.004): return RBox((x, 0.2, z), (hw, 0.19, hh), r)
def sidebox(s, y, z, hw, hh, r=0.004): return RBox((s * 0.22, y, z), (0.16, hw, hh), r)
def combine(*fs):
    return lambda P: sum(f(P) for f in fs)
def noise_disp(amp, scale, seed=0.0): return lambda P: amp * fbm(P, scale, 2, seed)
def elbow_folds(amp=0.004): return combine(*[folds(None, 1.3, 0.045, 0.03, amp, 3.0 + s, around=(s * 0.252, 0.0, 0.0)) for s in (-1, 1)])
def gate(f, region):
    """apply displacement f only inside region (soft edge 1 cm)"""
    return lambda P: f(P) * ss(0.01, -0.005, region(P))
def hardhat(S, mat='hardhat'):
    o = hp(0, -0.1, 0.038); cut = Half(o, (0, -0.19, -1))
    shell = Ell(hp(0, 0.008, 0.07), (0.092, 0.115, 0.085))
    S.add(I(shell, cut, k=0.003), mat, 0.003, g='H')
    S.add(Ell(hp(0, -0.012, 0.021), (0.097, 0.13, 0.0055), rot=(-10.8, 0, 0)), mat, 0.008, g='H')            # brim with the front peak
    for x, r in ((0.0, 0.008), (-0.042, 0.005), (0.042, 0.005)):
        pts = []
        for th in np.radians(np.linspace(28, 165, 9)):
            yy = 0.008 - 0.109 * math.cos(th); zz = 0.07 + 0.08 * math.sin(th) * math.sqrt(max(0.0, 1 - (x / 0.092) ** 2))
            pts.append(hp(x * 0.97, yy, zz))
        S.add(Tube(pts, r), mat, 0.006)
    S.add(Tor(hp(0, 0.008, 0.115), 0.022, 0.004, rot=(0, 0, 0), sq=(0.9, 1.1)), mat, 0.004)                       # suspension button ring
    for s in (-1, 1): S.paint(RBox(hp(s * 0.09, 0.025, 0.085), (0.02, 0.022, 0.014), 0.004), 'decal')

# ================================================================== the four survivors
def faceparams(**kw):
    P = dict(skull=(0.074, 0.098, 0.088), cheek=(0.024, 0.02, 0.017), cheek_x=0.047, cheek_y=-0.055,
             jaw_w=0.044, chin=(0.021, 0.014, 0.012), chin_y=-0.079, chin_z=-0.101, brow=0.011, brow_y=-0.083, brow_hair=1.0,
             eye_r=0.0114, eye_x=0.0315, eye_y=-0.0655, eye_z=0.0, lid_t=0.0026, lid_up=0.0029, lid_lo=-0.0049, tilt=4, age=0.5,
             nose_len=1.0, nose_w=1.0, tip_y=0.0, tip_r=1.0, mouth_z=-0.0705, mouth_w=0.025, lip_up=0.0052, lip_lo=0.0064,
             ear=1.0, neck=0.056, adam=True, face=(0.058, 0.062, 0.065), fill=0.0)
    P.update(kw); return P

def hank():
    S = Clay(); MAT.define('skin', (0.33, 0.19, 0.115), 0.5, kind='skin'); MAT.define('lip', (0.3, 0.12, 0.09), 0.42, kind='smooth')
    MAT.define('eye', (0.8, 0.8, 0.78), 0.06, kind='eye'); MAT.define('nail', (0.5, 0.33, 0.27), 0.3, kind='smooth')
    MAT.define('brow', (0.035, 0.025, 0.02), 0.8, kind='hair'); MAT.define('hair', (0.05, 0.04, 0.035), 0.7, kind='hair')
    MAT.define('mouth', (0.22, 0.08, 0.07), 0.5, kind='smooth'); MAT.define('nostril', (0.25, 0.1, 0.08), 0.6, kind='skin')
    P = faceparams(jaw_w=0.05, chin=(0.023, 0.015, 0.0135), chin_z=-0.099, face=(0.061, 0.063, 0.066), cheek=(0.025, 0.021, 0.018), fill=1.0,
                   nose_len=0.96, nose_w=1.12, nose_bump=1, tip_r=1.08, brow=0.012, brow_hair=1.15, mouth_z=-0.0685, lip_up=0.0048, lip_lo=0.0066,
                   eye_y=-0.0638, lid_t=0.003, lid_up=0.0021, lid_lo=-0.0046, neck=0.062)
    hf, eyes = head(S, P)
    # cropped hair under the hard hat
    S.add(Garment(hf, 0.0035, hairline(P, side=0.028, burn=-0.012), 0.002, None), 'hair', 0.002, g='H')
    MAT.define('jacket', (0.86, 0.34, 0.02), 0.55, kind='canvas'); MAT.define('tape', (0.5, 0.51, 0.53), 0.25, 0.4, kind='tape')
    MAT.define('trousers', (0.025, 0.032, 0.06), 0.85, kind='fabric'); MAT.define('patchcloth', (0.02, 0.024, 0.045), 0.9, kind='fabric')
    MAT.define('rubber', (0.018, 0.018, 0.02), 0.5, kind='rubber'); MAT.define('sole', (0.5, 0.2, 0.02), 0.7, kind='rubber')
    MAT.define('glove', (0.42, 0.3, 0.16), 0.8, kind='leather'); MAT.define('hardhat', (0.82, 0.5, 0.02), 0.32, kind='plastic')
    MAT.define('snap', (0.55, 0.55, 0.57), 0.3, 1.0, kind='metal'); MAT.define('decal', (0.75, 0.75, 0.72), 0.4, kind='tape')
    UF = upper_form(S, chest=1.04, waist=1.05, hips=1.14, belly=1.06, sleeve=0.98)   # hips: the jacket hangs over the trousers (at 1.0 they poked through at the sides)
    jreg = U(I(Above(0.79), XIn(0.205)), I(Above(1.075), XOut(0.2)))
    jdisp = combine(noise_disp(0.0018, 8, 1.0), elbow_folds(0.003), gate(folds(None, 1.09, 0.035, 0.04, 0.0018, 9.0), XIn(0.2)))
    S.wear(UF, 0.011, 'jacket', jreg, k=0.004, kr=0.004, disp=jdisp)
    # the jacket below the waist hangs on upper_form's drop, which carries no tag (so the trousers stay with the legs); without
    # one its nearest tags were the hanging hands and forearms, and it stretched up with them. Skirt weights, down to the hem:
    S.tag(I(RCone((0, 0.008, 0.97), (0, 0.012, 0.55), 0.166 * 1.14, 0.17 * 1.14, sq=(1.0, 0.72)), Above(0.78), Below(0.97)), 'SK')   # capped: the round top reached the cuffs
    # stand-up collar
    col = RCone((0, 0.008, 1.50), (0, 0.004, 1.65), 0.082, 0.075); S.add(I(Onion(col, 0.012), Below(1.65), Above(1.5), k=0.003), 'jacket', 0.006); S.tag(col, 'T')
    # lining fills the collar up to 5 mm below the rim: an 8 mm groove between collar and neck baked dark skin onto the collar
    S.add(I(col, Below(1.645), Above(1.5), k=0.003), 'jacket', 0.006)
    # reflective tape: two hoops round the body, two round each sleeve, braces over the shoulders
    for z0 in (1.0, 1.1): patch(S, UF, 0.0122, 'tape', I(slab(z0, z0 + 0.034), XIn(0.205)), disp=jdisp)
    for z0 in (1.15, 1.215): patch(S, UF, 0.0122, 'tape', I(slab(z0, z0 + 0.03), XOut(0.2)), disp=jdisp)
    # braces keep more than the bake cage (12 mm) clear of the collar: closer, the collar baked pale tape spots
    neckclear = Fn(lambda Q: 0.108 - np.sqrt(Q[:, 0] ** 2 + (Q[:, 1] - 0.006) ** 2), (-0.3, -0.3, 1.0), (0.3, 0.3, 1.7))
    for sx in (-1, 1):
        patch(S, UF, 0.0122, 'tape', I(RBox((sx * 0.1, 0, 1.4), (0.0175, 0.3, 0.27)), neckclear), disp=jdisp)
    # storm flap over the zip with snaps, two flap pockets, a chest pocket
    patch(S, UF, 0.0145, 'jacket', frontbox(0.012, 1.2, 0.017, 0.41, r=0.003), disp=jdisp)
    for z in (0.86, 0.99, 1.12, 1.25, 1.38, 1.51):
        y = surf_y(S, 0.012, z); S.add(Ell((0.012, y + 0.0008, z), (0.0058, 0.0028, 0.0058)), 'snap', 0.0012)
    for sx in (-1, 1):
        patch(S, UF, 0.015, 'jacket', frontbox(sx * 0.098, 0.9, 0.05, 0.05), disp=jdisp)
        patch(S, UF, 0.0175, 'jacket', frontbox(sx * 0.098, 0.962, 0.054, 0.016), disp=jdisp)
    patch(S, UF, 0.0145, 'jacket', frontbox(-0.085, 1.37, 0.04, 0.045), disp=jdisp)
    patch(S, UF, 0.017, 'jacket', frontbox(-0.085, 1.418, 0.043, 0.013), disp=jdisp)
    # navy work trousers with knee patches and a cargo pocket, tucked into the boots
    LF = lower_form(S, r=1.06)
    tdisp = combine(noise_disp(0.0016, 9, 4.0), *[folds(None, 0.47, 0.04, 0.03, 0.0025, 11.0 + sx, around=(sx * 0.098, 0.0, math.pi)) for sx in (-1, 1)],
                    folds(None, 0.39, 0.035, 0.034, 0.0028, 13.0))
    S.wear(LF, 0.008, 'trousers', I(Below(1.0), Above(0.3)), k=0.004, kr=0.003, disp=tdisp)
    for sx in (-1, 1):
        patch(S, LF, 0.0105, 'patchcloth', frontbox(sx * 0.1, 0.5, 0.055, 0.065, r=0.012), disp=tdisp)
        patch(S, LF, 0.0115, 'trousers', sidebox(sx, 0.0, 0.7, 0.055, 0.065), disp=tdisp)
        patch(S, LF, 0.0135, 'trousers', sidebox(sx, 0.0, 0.775, 0.058, 0.014), disp=tdisp)
    for sx in (-1, 1):
        boot(S, sx, 'rubber', 'sole', top=0.37, shaft=(0.06, 0.068), rim='rubber')
        hand(S, sx, 'glove', glove=0.0025, nails=False)
        S.add(RCone((sx * 0.252, 0.0, 1.085), (sx * 0.252, 0.0, 1.015), 0.037, 0.032, sq=(0.82, 1.0)), 'glove', 0.004, g='AL' if sx < 0 else 'AR')
    hardhat(S)
    return S, eyes, P


def grime(P_, nm, col, rough, dirt=1.0):
    """shared wear: dust and mud low on the legs and boots, darker hems, soft large-scale variation"""
    x, y, z = P_[:, 0], P_[:, 1], P_[:, 2]
    n1 = fbm(P_, 7, 3, 11.0); n2 = fbm(P_, 40, 2, 12.0)
    cloth = ~np.isin(nm, ['skin', 'nostril', 'lip', 'eye', 'nail', 'brow', 'hair', 'mouth', 'beard'])
    col[cloth] *= (1 + 0.08 * n1[cloth, None] + 0.05 * n2[cloth, None])
    mud = ss(0.16, 0.0, z) * (0.55 + 0.45 * ss(-0.2, 0.5, n1)) * dirt
    dust = ss(0.6, 0.1, z) * 0.35 * dirt
    brown = V3((0.11, 0.085, 0.06))
    w = (np.maximum(mud, dust) * cloth)[:, None]
    col = col * (1 - w) + brown * w
    rough = rough + 0.25 * mud * cloth
    return col, rough

def stubble(P_, skin, col, rough, k=1.0, tint=(0.05, 0.045, 0.045)):
    """shadow of shaved beard: jaw, chin, upper lip and the lower cheeks, sharp-ish edge on the cheek line"""
    x, y, z = P_[:, 0], P_[:, 1], P_[:, 2] - H0
    zb = -0.042 - 0.022 * ss(-0.075, -0.03, y) + 0.05 * ss(-0.02, 0.012, y)          # cheek line, down the jaw, up the sideburn
    beard = ss(zb + 0.006, zb - 0.008, z) * ss(-0.165, -0.13, z) * (y < 0.03)
    beard = np.maximum(beard, ss(-0.044, -0.05, z) * ss(-0.07, -0.062, z) * (np.abs(x) < 0.028))       # moustache band
    speck = np.clip(0.55 + 0.9 * perlin(P_ * 2600), 0, 1)
    b = (beard * skin * k)[:, None]
    col = col * (1 - b * (0.22 + 0.3 * speck[:, None])) + b * V3(tint) * 0.15
    rough[skin] = rough[skin] + 0.15 * beard[skin] * k
    return col, rough
BROWS = []   # set by main from P['brow_pts']: [(pts, radii), ...]
def brows(P_, skin, col, tint, k=0.85):
    """eyebrow hair painted onto the skin: soft edge, short strokes along the brow"""
    if not BROWS: return col
    w = np.zeros(len(P_), F32)
    for pts, rr in BROWS:
        for (a, b), ra, rb in zip(zip(pts[:-1], pts[1:]), rr[:-1], rr[1:]):
            a, b = V3(a), V3(b); e = b - a; t = np.clip(((P_ - a) @ e) / float(e @ e), 0, 1)
            d = np.linalg.norm(P_ - (a + t[:, None] * e), axis=1); r = (ra + (rb - ra) * t) * 1.7
            w = np.maximum(w, ss(r, r * 0.35, d))
    strokes = np.clip(0.55 + 0.8 * perlin(P_ * V3((260.0, 900.0, 900.0))), 0, 1)
    w = (w * strokes * k * skin)[:, None]
    return col * (1 - w) + V3(tint) * w
def blush(P_, skin, col, amt=0.25, tint=(0.55, 0.16, 0.12), nose=1.2, ears=1.0):
    x, y, z = P_[:, 0], P_[:, 1], P_[:, 2] - H0
    g = lambda cx, cy, cz, r: np.exp(-((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) / (r * r))
    red = g(0.045, -0.075, -0.02, 0.022) + g(-0.045, -0.075, -0.02, 0.022) + g(0, -0.11, -0.04, 0.012) * nose + (g(0.075, 0.015, -0.01, 0.02) + g(-0.075, 0.015, -0.01, 0.02)) * ears
    w = np.clip(amt * red, 0, 0.8)[skin, None]
    col[skin] = col[skin] * (1 - w) + V3(tint) * w
    return col

def colorize_hank(P_, m, names, col, rough, N):
    nm = names[m]; skin = (nm == 'skin') | (nm == 'nostril')
    x, y, z = P_[:, 0], P_[:, 1], P_[:, 2] - H0
    v = fbm(P_, 18, 3, 3.0)
    col = col * (1 + 0.06 * v[:, None])
    g = lambda cx, cy, cz, r: np.exp(-((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) / (r * r))
    red = (g(0.045, -0.075, -0.02, 0.022) + g(-0.045, -0.075, -0.02, 0.022) + g(0, -0.11, -0.04, 0.012) * 1.2 + g(0.075, 0.015, -0.01, 0.02) + g(-0.075, 0.015, -0.01, 0.02))
    col[skin] = col[skin] * (1 - 0.25 * red[skin, None]) + V3((0.55, 0.16, 0.12)) * 0.25 * red[skin, None]
    col, rough = stubble(P_, skin, col, rough, 0.75)
    col = brows(P_, skin, col, (0.03, 0.022, 0.016))
    jk = nm == 'jacket'; hem = ss(0.86, 0.79, z + H0) * jk
    col = col * (1 - 0.3 * hem[:, None]) + V3((0.12, 0.08, 0.04)) * 0.3 * hem[:, None]
    tape = nm == 'tape'; col[tape] *= (0.75 + 0.25 * ss(-0.4, 0.6, fbm(P_[tape], 30, 2, 2.0)))[:, None]
    gl = nm == 'glove'; col[gl] *= (0.8 + 0.35 * ss(-0.3, 0.7, fbm(P_[gl], 35, 2, 6.0)))[:, None]
    hat = nm == 'hardhat'; col[hat] *= (0.82 + 0.18 * ss(-0.5, 0.5, fbm(P_[hat], 25, 3, 8.0)))[:, None]
    col, rough = grime(P_, nm, col, rough, 1.0)
    return col, rough


# ================================================================== shared bits for the other three
def quad_xz(pts, y=(-1.0, 1.0)):
    """a convex polygon in the x-z plane (any winding), extruded along y between y[0] and y[1]"""
    c = np.mean(np.array(pts), 0); hs = []
    for i in range(len(pts)):
        a, b = np.array(pts[i]), np.array(pts[(i + 1) % len(pts)]); e = b - a; n = np.array([e[1], -e[0]])
        if np.dot(n, c - a) > 0: n = -n
        hs.append(Half((a[0], 0, a[1]), (n[0], 0, n[1])))
    hs += [Half((0, y[0], 0), (0, -1, 0)), Half((0, y[1], 0), (0, 1, 0))]
    return I(*hs)
def ribs(n, amp, cx=0.0, cy=0.01, seed=0.0):
    """vertical knit ribs around a vertical axis (caps, cuffs, collars)"""
    return lambda Q: amp * np.abs(np.sin(np.arctan2(Q[:, 0] - cx, -(Q[:, 1] - cy)) * n * 0.5 + 0.4 * perlin(Q * 30 + seed)))
def knit_cells(amp, sx=520.0, sz=340.0):
    """the little V of stockinette stitches"""
    return lambda Q: amp * np.abs(np.sin(Q[:, 0] * sx + np.abs(np.sin(Q[:, 2] * sz)) * 1.2)) * np.abs(np.sin(Q[:, 2] * sz))
def drape(n, amp, z0, z1, seed=0.0):
    """vertical folds hanging from z0, deepest toward z1 (coat skirts)"""
    def f(Q):
        th = np.arctan2(Q[:, 0], -(Q[:, 1] - 0.01)); return amp * ss(z0, z1, Q[:, 2]) * (0.5 + 0.5 * np.cos(th * n + 2.5 * perlin(Q * 4 + seed))) ** 2
    return f
def button(S, x, z, r, mat, y0=-0.4, rim=True):
    y = surf_y(S, x, z, y0=y0)
    S.add(Ell((x, y + r * 0.2, z), (r, r * 0.38, r)), mat, 0.0015)
    if rim: S.add(Tor((x, y - r * 0.12, z), r * 0.78, r * 0.16, rot=(90, 0, 0)), mat, 0.001)
def laces(S, s, mat, z0=0.13, z1=0.33, n=6, eyelet='snap'):
    """criss-cross laces up the front of a boot shaft"""
    x = s * 0.098
    for i in range(n):
        z = z0 + (z1 - z0) * i / (n - 1); y = surf_y(S, x, z, y0=-0.25)
        S.add(Tube([(x - 0.017, y + 0.0015, z), (x, y - 0.0028, z + 0.008), (x + 0.017, y + 0.0015, z + 0.016)], 0.0019), mat, 0.0012)
        S.add(Tube([(x + 0.017, y + 0.0015, z), (x, y - 0.0024, z + 0.008), (x - 0.017, y + 0.0015, z + 0.016)], 0.0019), mat, 0.0012)
        for e in (-1, 1): S.add(Tor((x + e * 0.019, y + 0.0004, z), 0.0026, 0.0009, rot=(90, 0, 0)), eyelet, 0.0006)
def wrinkle(S, pts, r, k=0.0025):
    """a carved crease that follows the skin surface (pts given as (x, z) at the front)"""
    S.sub(Tube([(x, surf_y(S, x, H0 + z) + r * 0.35, H0 + z) for x, z in pts], r), k)
def face_skin_mats(skin, lip, nail, brow, hair, mouth=(0.22, 0.08, 0.07), nostril=None):
    MAT.define('skin', skin, 0.5, kind='skin'); MAT.define('lip', lip, 0.42, kind='smooth')
    MAT.define('eye', (0.8, 0.8, 0.78), 0.06, kind='eye'); MAT.define('nail', nail, 0.3, kind='smooth')
    MAT.define('brow', brow, 0.75, kind='hair'); MAT.define('hair', hair, 0.62, kind='hair')
    MAT.define('mouth', mouth, 0.5, kind='smooth'); MAT.define('nostril', nostril or tuple(c * 0.7 for c in skin), 0.6, kind='skin')

# ================================================================== 1 Mara Quill: keeper's apprentice
def mara():
    S = Clay()
    face_skin_mats((0.5, 0.3, 0.21), (0.42, 0.13, 0.11), (0.62, 0.42, 0.36), (0.11, 0.045, 0.022), (0.14, 0.05, 0.022))
    P = faceparams(skull=(0.073, 0.096, 0.086), face=(0.055, 0.059, 0.061), jaw_w=0.041, chin=(0.018, 0.012, 0.011), chin_y=-0.077, chin_z=-0.098,
                   cheek=(0.023, 0.019, 0.016), cheek_x=0.046, cheek_y=-0.055, brow=0.0085, brow_y=-0.082, brow_hair=0.78,
                   tilt=6, nose_len=0.93, nose_w=0.9, tip_r=0.92, tip_y=0.001, mouth_w=0.0235, lip_up=0.0058, lip_lo=0.0072,
                   neck=0.05, adam=False, age=0.2, ear=0.94, fill=1.0, eye_y=-0.064, lid_up=0.0026)
    hf, eyes = head(S, P)
    # hair combed back into a bun: strands converge on the knot
    bc = V3(hp(0, 0.098, 0.032))
    def hdisp(Q):
        phi = np.arctan2(Q[:, 0], Q[:, 2] - bc[2]); return 0.0011 * np.sin(phi * 64 + 3 * perlin(Q * 18)) + 0.0012 * fbm(Q, 30, 2, 7.0)
    S.add(Garment(hf, 0.0045, hairline(P, front=0.07, side=0.027, burn=-0.03, back=-0.09), 0.002, hdisp), 'hair', 0.002, g='H')
    bun = Clay(); bun.add(Ell(bc, (0.033, 0.026, 0.03)), None, 0)
    bun.add(Tor(bc + V3((0, 0.004, 0)), 0.02, 0.012, rot=(78, 0, 8)), None, 0.006); bun.add(Tor(bc + V3((0, 0.012, 0.002)), 0.011, 0.009, rot=(70, 0, -20)), None, 0.005)
    def bdisp(Q):
        q = Q - bc; return 0.0013 * np.sin(np.arctan2(q[:, 2], q[:, 0]) * 22 + np.linalg.norm(q, axis=1) * 260 + 2 * perlin(Q * 25))
    S.add(Garment(bun, 0.0, None, 0.002, bdisp), 'hair', 0.006, g='H')
    for sx in (-1, 1):   # loose strands at the temples
        S.add(Tube([hp(sx * 0.066, -0.03, 0.04), hp(sx * 0.072, -0.04, 0.012), hp(sx * 0.074, -0.044, -0.018)], [0.003, 0.0027, 0.0012]), 'hair', 0.002)
    MAT.define('oilskin', (0.016, 0.135, 0.13), 0.4, kind='canvas'); MAT.define('scarf', (0.42, 0.035, 0.03), 0.9, kind='knit')
    MAT.define('belt', (0.16, 0.085, 0.04), 0.55, kind='leather'); MAT.define('brass', (0.62, 0.43, 0.16), 0.32, 1.0, kind='metal')
    MAT.define('trousers', (0.035, 0.034, 0.036), 0.85, kind='fabric'); MAT.define('boots', (0.2, 0.11, 0.055), 0.5, kind='leather')
    MAT.define('bsole', (0.05, 0.04, 0.03), 0.75, kind='rubber'); MAT.define('lace', (0.12, 0.08, 0.05), 0.8, kind='fabric')
    MAT.define('snap', (0.45, 0.4, 0.3), 0.35, 1.0, kind='metal')
    # long drover coat with a shoulder cape, belted, to just below the knee
    UF = upper_form(S, chest=0.97, waist=0.93, hips=1.03, belly=0.94, sleeve=0.95, drop=False)
    SK = Clay(); SK.add(RCone((0, 0.01, 1.0), (0, 0.024, 0.45), 0.168, 0.215, sq=(1.0, 0.74)), None, 0); S.tag(SK, 'SK')
    # the skirt blends into the body only; the sleeves join after with a plain union (blended with the sleeves too, the 6 cm
    # fillet webbed each hanging cuff to the skirt, and the game mesh tore strands when the arms lifted)
    BF = Clay(); BF.add(torso_form(0.97, 0.93, 1.03, 0.94, drop=False), None, 0); BF.add(SK, None, 0.06)
    CF = Clay(); CF.add(BF, None, 0); CF.add(UF, None, 0)
    cdisp = combine(noise_disp(0.0022, 7, 2.0), elbow_folds(0.003), drape(11, 0.006, 0.95, 0.55, 5.0),
                    gate(folds(None, 1.08, 0.03, 0.035, 0.002, 8.0), XIn(0.19)))
    # the body form's yoke climbs the neck to z 1.63: offset by the coat and the cape it swallowed the chin and the scarf.
    # Above z 1.52 the coat and the cape keep 82 mm off the neck's axis; the collar ring closes the opening.
    offneck = Fn(lambda Q: np.minimum(0.082 - np.hypot(Q[:, 0], Q[:, 1] - 0.006), Q[:, 2] - 1.52), (-0.5, -0.5, -0.1), (0.5, 0.5, 2.1))   # bounds: the whole body (a region's box clips the garment)
    S.wear(CF, 0.012, 'oilskin', I(Above(0.47), offneck), k=0.004, kr=0.004, disp=cdisp)
    S.sub(I(RBox((0, -0.3, 0.56), (0.006, 0.3, 0.11), 0.003), Below(0.67)), 0.004)          # front vent at the hem
    patch(S, CF, 0.0145, 'oilskin', frontbox(0.03, 0.98, 0.012, 0.52, r=0.003), disp=cdisp)  # front edge overlap
    capeneck = Fn(lambda Q: np.minimum(0.108 - np.hypot(Q[:, 0], Q[:, 1] - 0.006), Q[:, 2] - 1.5), (-0.5, -0.5, -0.1), (0.5, 0.5, 2.1))   # wider: the scarf sits inside
    patch(S, UF, 0.026, 'oilskin', I(Above(1.315), capeneck), k=0.003, kr=0.004, disp=combine(cdisp, noise_disp(0.002, 11, 3.0)))   # the shoulder cape
    col = RCone((0, 0.006, 1.5), (0, 0.004, 1.66), 0.083, 0.075)   # stand collar, low in front (clear of the chin), high at the back
    S.add(I(Onion(col, 0.009), Below(1.66), Above(1.5), Half((0, -0.08, 1.575), (0, -0.6, 1.0)), k=0.002), 'oilskin', 0.006); S.tag(col, 'T')
    for z in (0.73, 0.86, 0.99, 1.12, 1.25): button(S, 0.03, z, 0.0085, 'brass')
    for sx in (-1, 1):
        patch(S, CF, 0.016, 'oilskin', frontbox(sx * 0.11, 0.86, 0.055, 0.048), disp=cdisp)
        patch(S, CF, 0.0185, 'oilskin', frontbox(sx * 0.11, 0.922, 0.06, 0.017), disp=cdisp)
        patch(S, UF, 0.0165, 'oilskin', I(slab(1.055, 1.115), XSide(sx, 0.2)), disp=cdisp)    # turned cuffs
    # belt with a brass buckle
    # fitted to the body without sleeves: round the coat form it also wrapped the hanging cuffs and welded them to the waist
    patch(S, BF, 0.0158, 'belt', slab(1.035, 1.075), disp=cdisp)
    y = surf_y(S, 0.0, 1.055); S.add(Onion(RBox((0, y - 0.002, 1.055), (0.026, 0.004, 0.024), 0.004), 0.005), 'brass', 0.002)
    # red knit scarf: two turns round the neck, one end hanging down the front
    sd = combine(knit_cells(0.0011), noise_disp(0.0016, 14, 9.0))
    SC = Clay(); SC.add(Tor((0, 0.004, 1.55), 0.075, 0.024, rot=(6, 0, 0), sq=(1.0, 0.92)), None, 0)
    SC.add(Tor((0, 0.0, 1.586), 0.067, 0.019, rot=(-8, 4, 0), sq=(1.0, 0.95)), None, 0.01)
    SC.add(RBox((-0.055, -0.137, 1.36), (0.045, 0.012, 0.2), 0.008, rot=(0, 0, -6)), None, 0.02)
    SC.add(Ell((-0.04, -0.09, 1.56), (0.04, 0.03, 0.035)), None, 0.015)                    # the knot
    S.add(Garment(SC, 0.0, None, 0.002, sd), 'scarf', 0.004); S.tag(SC, 'N')
    for i in range(7):   # fringe
        x = -0.088 + i * 0.011; S.add(Tube([(x - 0.006, -0.142, 1.17), (x - 0.008, -0.146, 1.13)], [0.0028, 0.0018]), 'scarf', 0.002)
    # trousers under the coat, laced leather boots
    LF = lower_form(S, r=0.98)
    S.wear(LF, 0.007, 'trousers', I(Below(1.0), Above(0.3)), k=0.004, kr=0.003, disp=noise_disp(0.0014, 10, 4.0))
    for sx in (-1, 1):
        boot(S, sx, 'boots', 'bsole', top=0.38, shaft=(0.054, 0.059), rim='boots')
        hand(S, sx, 'skin', nails=True)
        S.add(RCone((sx * 0.252, 0.0, 1.09), (sx * 0.252, 0.0, 1.03), 0.031, 0.029, sq=(0.82, 1.0)), 'skin', 0.012, g='AL' if sx < 0 else 'AR')
    for sx in (-1, 1): laces(S, sx, 'lace', z0=0.15, z1=0.35, n=6)
    return S, eyes, P

def colorize_mara(P_, m, names, col, rough, N):
    nm = names[m]; skin = (nm == 'skin') | (nm == 'nostril')
    x, y, z = P_[:, 0], P_[:, 1], P_[:, 2] - H0
    col = col * (1 + 0.05 * fbm(P_, 18, 3, 3.0)[:, None])
    col = blush(P_, skin, col, 0.3, (0.6, 0.2, 0.16), nose=0.8, ears=0.8)
    col = brows(P_, skin, col, (0.07, 0.03, 0.015), 0.75)
    # freckles across the nose and cheeks
    fr = np.clip((perlin(P_ * 900) - 0.28) * 4, 0, 1) * np.exp(-((np.abs(x) - 0.03) ** 2 + (y + 0.08) ** 2 * 0.5 + (z + 0.018) ** 2) / 0.0012)
    col[skin] = col[skin] * (1 - 0.35 * fr[skin, None]) + V3((0.25, 0.1, 0.05)) * 0.35 * fr[skin, None]
    oil = nm == 'oilskin'   # waxed cotton: lighter, rougher where it creases and rubs
    wear = ss(0.1, 0.7, fbm(P_[oil], 22, 3, 4.0)); col[oil] *= (0.85 + 0.35 * wear)[:, None]; rough[oil] = rough[oil] + 0.25 * wear
    sc = nm == 'scarf'; col[sc] *= (0.85 + 0.2 * fbm(P_[sc], 60, 2, 1.0))[:, None]
    br = nm == 'boots'; col[br] *= (0.75 + 0.4 * ss(-0.3, 0.6, fbm(P_[br], 30, 2, 2.0)))[:, None]
    col, rough = grime(P_, nm, col, rough, 0.8)
    return col, rough

def surf_dir(p, start, d, length=0.3, n=600):
    """first point where prim p < 0 marching from `start` along unit direction `d` (d points into the body)"""
    s = V3(start); d = nrm_(d); t = np.linspace(0, length, n, dtype=F32); P = s[None] + t[:, None] * d[None]
    v = p(P); v = v[0] if isinstance(v, tuple) else v; i = int(np.argmax(np.asarray(v).ravel() < 0))
    return s + t[max(0, i - 1)] * d
def tri_dist(a, b, c):
    """unsigned distance to the triangle abc (numpy, vectorised over points)"""
    a, b, c = V3(a), V3(b), V3(c); ba, cb, ac = b - a, c - b, a - c; nor = np.cross(ba, ac)
    def f(P):
        pa, pb, pc = P - a, P - b, P - c
        ins = (np.sign(pa @ np.cross(ba, nor)) + np.sign(pb @ np.cross(cb, nor)) + np.sign(pc @ np.cross(ac, nor))) >= 2
        def seg(e, p): return np.linalg.norm(e[None] * np.clip((p @ e) / float(e @ e), 0, 1)[:, None] - p, axis=1)
        out = np.minimum(np.minimum(seg(ba, pa), seg(cb, pb)), seg(ac, pc))
        return np.where(ins, np.abs(pa @ nor) / np.linalg.norm(nor), out).astype(F32)
    return f
def membrane(pts, th):
    """a thin skin over the quad pts[0..3] (two triangles), th thick"""
    t1, t2 = tri_dist(pts[0], pts[1], pts[2]), tri_dist(pts[0], pts[2], pts[3]); A = np.array([V3(p) for p in pts])
    return Fn(lambda Q: np.minimum(t1(Q), t2(Q)) - th, A.min(0) - th - 0.01, A.max(0) + th + 0.01)
def barnacle(S, p, d, r, mat):
    """a small volcano-shaped shell on the surface point p, opening along d"""
    p, d = V3(p), nrm_(d)
    S.add(Sub(RCone(p - d * r * 0.4, p + d * r * 0.95, r, r * 0.55), Sph(p + d * r * 1.05, r * 0.4), k=0.0006), mat, 0.0016)

# ================================================================== 2 Old Fenwick: the bosun who stayed too long in the marsh
# Half man, half swamp: grey-green algae-mottled skin, webbed fingers, barnacles and bark-like growths, weeds and a reed
# tangled in his hair and beard, moss on his shoulders, a mud-caked pea coat with a ragged hem and a waterline.
def fenwick():
    S = Clay()
    face_skin_mats((0.35, 0.31, 0.21), (0.3, 0.16, 0.13), (0.24, 0.21, 0.12), (0.36, 0.37, 0.28), (0.36, 0.37, 0.29))
    MAT.define('eye', (0.74, 0.7, 0.52), 0.06, kind='eye')    # yellowed whites
    P = faceparams(skull=(0.075, 0.098, 0.087), face=(0.058, 0.062, 0.064), jaw_w=0.046, chin=(0.022, 0.015, 0.014), nose_len=1.08, nose_w=1.15,
                   tip_r=1.18, nose_bump=1, brow=0.0135, brow_y=-0.085, brow_hair=1.45, lid_up=0.0026, lid_lo=-0.0053, tilt=-3, age=1.0,
                   mouth_w=0.0245, lip_up=0.0042, lip_lo=0.0055, ear=1.1, neck=0.058, cheek=(0.023, 0.019, 0.016), fill=0.5, eye_y=-0.0635)
    hf, eyes = head(S, P)
    for zz in (0.045, 0.057, 0.069):   # forehead lines
        wrinkle(S, [(-0.04, zz - 0.003), (-0.015, zz), (0.015, zz + 0.001), (0.04, zz - 0.002)], 0.0011)
    for sx in (-1, 1):
        for a in (-0.006, 0.0, 0.007):   # crow's feet
            wrinkle(S, [(sx * 0.047, 0.002 + a * 0.6), (sx * 0.057, 0.004 + a * 1.8)], 0.0007, 0.0015)
        y = surf_y(S, sx * 0.032, H0 - 0.018); S.add(Ell((sx * 0.032, y + 0.003, H0 - 0.019), (0.014, 0.004, 0.005), rot=(0, 0, 0)), 'skin', 0.006)   # bags
    for x, z, r in ((0.028, 0.03, 0.0042), (0.041, 0.022, 0.0031), (-0.012, 0.052, 0.0026)):   # warty lumps on the brow
        y = surf_y(S, x, H0 + z); S.add(Sph((x, y + r * 0.55, H0 + z), r), 'skin', 0.0035)
    MAT.define('beard', (0.44, 0.44, 0.35), 0.82, kind='hair'); MAT.define('cap', (0.36, 0.06, 0.05), 0.95, kind='knit')
    MAT.define('wool', (0.02, 0.026, 0.045), 0.9, kind='fabric'); MAT.define('brass', (0.5, 0.4, 0.17), 0.45, 1.0, kind='metal')
    MAT.define('trousers', (0.07, 0.068, 0.06), 0.88, kind='fabric'); MAT.define('boots', (0.03, 0.026, 0.02), 0.5, kind='leather')
    MAT.define('bsole', (0.03, 0.028, 0.026), 0.75, kind='rubber'); MAT.define('lace', (0.05, 0.045, 0.03), 0.85, kind='fabric'); MAT.define('snap', (0.4, 0.4, 0.42), 0.35, 1.0, kind='metal')
    MAT.define('weed', (0.09, 0.15, 0.04), 0.55, kind='hair'); MAT.define('reed', (0.42, 0.37, 0.21), 0.7, kind='canvas')
    MAT.define('cattail', (0.2, 0.11, 0.05), 0.9, kind='knit'); MAT.define('moss', (0.055, 0.075, 0.02), 0.95, kind='fabric')
    MAT.define('mud', (0.05, 0.036, 0.02), 0.75, kind='leather'); MAT.define('bark', (0.16, 0.11, 0.065), 0.85, kind='leather')
    MAT.define('barnacle', (0.6, 0.58, 0.5), 0.7, kind='plastic')
    # a big beard, matted grey-green: strands run down and out from the face
    B = Clay()
    for sx in (-1, 1):
        B.add(Tube([hp(sx * 0.066, 0.004, -0.02), hp(sx * 0.064, -0.028, -0.068), hp(sx * 0.038, -0.07, -0.112), hp(sx * 0.008, -0.092, -0.14)], [0.008, 0.016, 0.022, 0.026]), None, 0.02)
    B.add(Ell(hp(0, -0.078, -0.15), (0.05, 0.04, 0.058)), None, 0.03)
    B.add(Ell(hp(0, -0.07, -0.2), (0.034, 0.03, 0.042)), None, 0.03)
    B.add(Ell(hp(0.012, -0.064, -0.245), (0.016, 0.018, 0.03)), None, 0.02)    # a straggling matted point
    B.add(Ell(hp(0, -0.088, -0.095), (0.03, 0.02, 0.022)), None, 0.02)
    mouthhole = Ell(hp(0, -0.11, -0.074), (0.021, 0.04, 0.0085))
    def bdisp(Q):
        q = Q - V3(hp(0, -0.02, -0.06)); phi = np.arctan2(q[:, 0], -q[:, 1])
        return 0.0034 * np.abs(np.sin(phi * 32 + q[:, 2] * 25 + 4 * perlin(Q * 14))) + 0.0055 * fbm(Q, 20, 2, 3.0)   # clumped
    S.add(Garment(Sub(B, mouthhole, k=0.006), 0.0, None, 0.002, bdisp), 'beard', 0.004)
    for sx in (-1, 1):
        S.add(Tube([hp(sx * 0.002, -0.097, -0.058), hp(sx * 0.016, -0.098, -0.064), hp(sx * 0.03, -0.09, -0.077), hp(sx * 0.038, -0.083, -0.095)], [0.0055, 0.0075, 0.0065, 0.003]), 'beard', 0.003)
    # the red watch cap, rotted and weed-hung; matted hair below it
    capline = lambda lift: Fn(lambda Q: (H0 + lift + 0.012 * ss(-0.02, 0.06, Q[:, 1]) * -1.0 + 0.0 * Q[:, 0]) - Q[:, 2], (-0.2, -0.2, H0 - 0.1), (0.2, 0.2, H0 + 0.25))
    S.add(Garment(hf, 0.0095, capline(0.036), 0.003, combine(ribs(110, 0.0013), noise_disp(0.0016, 18, 5.0))), 'cap', 0.003, g='H')
    S.add(Garment(hf, 0.0165, I(capline(0.034), Fn(lambda Q: Q[:, 2] - (H0 + 0.08 - 0.012 * ss(-0.02, 0.06, Q[:, 1])), (-0.2, -0.2, H0 - 0.1), (0.2, 0.2, H0 + 0.25))), 0.003,
                  combine(ribs(110, 0.0016), noise_disp(0.0014, 18, 6.0))), 'cap', 0.003)
    hreg = I(hairline(P, front=0.06, side=0.024, burn=-0.022, back=-0.075), Fn(lambda Q: Q[:, 2] - (H0 + 0.045), (-0.2, -0.2, H0 - 0.12), (0.2, 0.2, H0 + 0.2)))
    S.add(Garment(hf, 0.0075, hreg, 0.003, lambda Q: 0.003 * fbm(Q, 34, 2, 8.0) + 0.0013 * np.sin(Q[:, 2] * 700 + 5 * perlin(Q * 26))), 'hair', 0.003, g='H')
    capweed = Fn(lambda Q: fbm(Q, 26, 2, 41.0) + 0.05, (-0.2, -0.2, H0 + 0.06), (0.2, 0.2, H0 + 0.2))   # duckweed in patches on the crown
    S.add(Garment(hf, 0.0125, I(Above(H0 + 0.07), capweed), 0.002, lambda Q: 0.0018 * np.abs(fbm(Q, 120, 2, 42.0))), 'weed', 0.002)
    # weed strands: hung over the cap edge down the sides of the head, and draped through the beard
    def onside(sx, x, y, z):   # just outside the surface on side sx, or x itself if the ray finds nothing
        xs = surf_x(S, y, z, x0=sx * 0.25, x1=0.0); return xs + sx * 0.0016 if abs(xs) < 0.2 else x
    for sx in (-1, 1):
        for i, (y0, drop) in enumerate(((0.0, 0.1), (0.025, 0.075), (-0.015, 0.06))):
            xs = [sx * (0.095 - 0.006 * i), sx * (0.094 - 0.004 * i), sx * (0.088 - 0.003 * i), sx * (0.082 - 0.004 * i)]
            zs = [H0 + 0.04, H0 + 0.04 - drop * 0.35, H0 + 0.04 - drop * 0.7, H0 + 0.04 - drop]
            ys = [y0, y0 + 0.004 * sx, y0 - 0.003, y0 + 0.006]
            pts = [(onside(sx, x, y, z), y, z) for x, y, z in zip(xs, ys, zs)]
            S.add(Tube(pts, [0.0026, 0.0023, 0.002, 0.0015]), 'weed', 0.0015)
    for x0, x1, z1 in ((-0.034, -0.02, -0.235), (0.006, 0.022, -0.26), (0.03, 0.036, -0.205)):
        path = [(x0 + (x1 - x0) * t + 0.006 * math.sin(t * 9 + x0 * 90), 0.0, H0 - 0.095 + (z1 + 0.095) * t) for t in np.linspace(0, 1, 6)]
        pts = [(x, surf_y(S, x, z, y0=-0.3, y1=0.1) + 0.0012, z) for x, _, z in path]
        S.add(Tube(pts, list(np.linspace(0.0024, 0.0014, len(pts)))), 'weed', 0.0015)
    # a reed and a cattail stuck through the cap fold
    rb = V3(hp(0.052, 0.035, 0.072)); rt = V3(hp(0.082, 0.062, 0.215)); S.add(Tube([rb, (rb + rt) / 2 + V3((0.004, 0, 0)), rt], [0.0028, 0.0024, 0.0012]), 'reed', 0.0012)
    cb = rb + (rt - rb) * 0.62; S.add(Tube([cb, cb + (rt - rb) * 0.2], [0.0062, 0.0058]), 'cattail', 0.002)
    # navy pea coat, waterlogged: double-breasted, wide lapels, collar up, brass buttons, ragged at mid-thigh
    UF = upper_form(S, chest=1.05, waist=1.06, hips=1.05, belly=1.08, sleeve=1.0, drop=False)
    SK = Clay(); SK.add(RCone((0, 0.01, 1.0), (0, 0.018, 0.66), 0.172, 0.185, sq=(1.0, 0.74)), None, 0); S.tag(SK, 'SK')
    # the skirt blends into the body only; the sleeves join after with a plain union (see Mara)
    BF = Clay(); BF.add(torso_form(1.05, 1.06, 1.05, 1.08, drop=False), None, 0); BF.add(SK, None, 0.06)
    CF = Clay(); CF.add(BF, None, 0); CF.add(UF, None, 0)
    cdisp = combine(noise_disp(0.0022, 8, 2.0), elbow_folds(0.0034), gate(folds(None, 1.09, 0.03, 0.04, 0.0018, 8.0), XIn(0.19)))
    hem = Fn(lambda Q: (0.7 + 0.022 * fbm(Q, 15, 2, 31.0) + 0.012 * np.abs(np.sin(Q[:, 0] * 70 + 3 * perlin(Q * 9)))) - Q[:, 2], (-0.5, -0.5, 0.5), (0.5, 0.5, 2.1))
    S.wear(CF, 0.012, 'wool', hem, k=0.004, kr=0.003, disp=cdisp)
    patch(S, CF, 0.015, 'wool', I(quad_xz([(-0.03, 0.69), (0.115, 0.69), (0.115, 1.3), (-0.03, 1.3)], y=(-0.4, -0.02)), hem), disp=cdisp)   # overlapping front panel
    for sx in (-1, 1):   # lapels: wide, notched, pointing up to the shoulders
        patch(S, CF, 0.0185, 'wool', quad_xz([(sx * 0.038, 1.5), (sx * 0.135, 1.5), (sx * 0.132, 1.4), (sx * 0.112, 1.36), (sx * 0.04, 1.27)], y=(-0.4, -0.02)), disp=cdisp)
    col = RCone((0, 0.004, 1.49), (0, 0.006, 1.665), 0.09, 0.08); S.add(I(Onion(col, 0.011), Below(1.665), Above(1.49), Half((0, -0.06, 1.5), (0, -1, 0.35)), k=0.002), 'wool', 0.006); S.tag(col, 'T')
    for z in (0.92, 1.05, 1.18):
        for bx in (-0.075, 0.075):
            if (z, bx) != (0.92, 0.075): button(S, bx, z, 0.011, 'brass')   # one button lost
    for sx in (-1, 1):
        patch(S, CF, 0.0165, 'wool', frontbox(sx * 0.12, 0.85, 0.05, 0.013), disp=cdisp)            # pocket welts
        patch(S, UF, 0.016, 'wool', I(slab(1.06, 1.12), XSide(sx, 0.2)), disp=cdisp)               # cuffs
    # moss over the shoulders and collar, dried mud caked on the coat's lower half
    lumpy = lambda seed: (lambda Q: 0.0028 * np.abs(fbm(Q, 60, 2, seed)) + 0.0012 * fbm(Q, 180, 1, seed + 1))
    mossreg = I(Above(1.4), Fn(lambda Q: fbm(Q, 9, 2, 21.0) - 0.02, (-0.5, -0.5, 1.3), (0.5, 0.5, 1.8)))
    patch(S, CF, 0.0158, 'moss', mossreg, k=0.002, kr=0.004, disp=lumpy(22.0))
    mudreg = I(Below(0.98), Fn(lambda Q: fbm(Q, 11, 2, 25.0) + 0.04 * ss(0.95, 0.72, Q[:, 2]) - 0.0, (-0.5, -0.5, 0.5), (0.5, 0.5, 1.1)))
    patch(S, CF, 0.0148, 'mud', I(mudreg, hem), k=0.002, kr=0.004, disp=lumpy(26.0))
    # barnacles: a cluster on the right shoulder, a few on the right forearm and the left temple
    for i, (x, y) in enumerate(((0.17, -0.02), (0.185, 0.01), (0.2, -0.01), (0.165, 0.025), (0.205, 0.02), (0.18, -0.045), (0.195, 0.04))):
        p = surf_dir(S, (x, y, 1.8), (0.05, 0, -1)); barnacle(S, p, (0.15, 0, 1), 0.0042 + 0.0018 * math.sin(i * 2.3), 'barnacle')
    for i, (y, z) in enumerate(((-0.02, 1.2), (0.01, 1.17), (-0.01, 1.235), (0.025, 1.21))):
        p = surf_dir(S, (0.45, y, z), (-1, 0, 0)); barnacle(S, p, (1, 0, 0.1), 0.0036 + 0.001 * math.cos(i * 1.7), 'barnacle')
    for i, (y, z) in enumerate(((-0.035, 0.012), (-0.026, 0.0), (-0.04, -0.008))):
        p = surf_dir(S, (-0.15, y, H0 + z), (1, 0, 0)); barnacle(S, p, (-1, -0.3, 0.1), 0.0026 + 0.0006 * i, 'barnacle')
    # bark-like growth: ridged plates on the left forearm and the back of the left hand
    ridges = lambda seed: (lambda Q: 0.0022 * np.abs(np.sin(Q[:, 2] * 260 + 7 * perlin(Q * 30 + seed))) + 0.0012 * fbm(Q, 90, 2, seed))
    for i, (y, z, ry, rz) in enumerate(((-0.01, 1.19, 0.022, 0.04), (0.018, 1.13, 0.016, 0.026), (-0.004, 0.975, 0.014, 0.022))):
        p = surf_dir(S, (-0.45, y, z), (1, 0, 0))
        S.add(Garment(Ell(p + V3((0.0015, 0, 0)), (0.0045, ry, rz), rot=(0, 10 * i, 0)), 0.0, None, 0.002, ridges(50.0 + i)), 'bark', 0.004)
    LF = lower_form(S, r=1.02)
    S.wear(LF, 0.008, 'trousers', I(Below(1.0), Above(0.25)), k=0.004, kr=0.003,
           disp=combine(noise_disp(0.0018, 9, 4.0), folds(None, 0.32, 0.04, 0.03, 0.003, 13.0)))
    patch(S, LF, 0.0105, 'mud', I(Below(0.62), Above(0.27), Fn(lambda Q: fbm(Q, 12, 2, 27.0) + 0.05, (-0.5, -0.5, 0.2), (0.5, 0.5, 0.7))), k=0.002, kr=0.004, disp=lumpy(28.0))
    for sx in (-1, 1):
        boot(S, sx, 'boots', 'bsole', top=0.3, shaft=(0.056, 0.062), rim='boots')
        hand(S, sx, 'skin', nails=True, webs=0.7)
        S.add(RCone((sx * 0.252, 0.0, 1.09), (sx * 0.252, 0.0, 1.03), 0.033, 0.031, sq=(0.82, 1.0)), 'skin', 0.012, g='AL' if sx < 0 else 'AR')
    for sx in (-1, 1): laces(S, sx, 'lace', z0=0.15, z1=0.27, n=4)
    return S, eyes, P

def colorize_fenwick(P_, m, names, col, rough, N):
    nm = names[m]; skin = (nm == 'skin') | (nm == 'nostril')
    x, y, z = P_[:, 0], P_[:, 1], P_[:, 2] - H0; zw = P_[:, 2]
    col = col * (1 + 0.12 * fbm(P_, 18, 3, 3.0)[:, None])
    col = blush(P_, skin, col, 0.18, (0.45, 0.2, 0.14), nose=1.6, ears=1.2)
    col = brows(P_, skin, col, (0.3, 0.32, 0.24), 0.8)
    # algae-green mottling, darker blotches and fine pores of silt
    alg = ss(-0.05, 0.3, fbm(P_, 11, 3, 40.0)); blot = ss(0.1, 0.4, fbm(P_, 31, 2, 43.0))
    sk = skin
    col[sk] = col[sk] * (1 - 0.6 * alg[sk, None]) + V3((0.16, 0.24, 0.08)) * 0.6 * alg[sk, None]
    col[sk] *= (1 - 0.3 * blot[sk])[:, None]
    col[sk] *= (0.85 + 0.25 * np.clip(perlin(P_[sk] * 900), -0.4, 0.6))[:, None]
    rough[sk] = rough[sk] - 0.18 * alg[sk]                                                     # slick where green
    nl = nm == 'nail'; col[nl] *= (0.7 + 0.4 * fbm(P_[nl], 200, 1, 5.0))[:, None]
    bd = (nm == 'beard') | (nm == 'hair') | (nm == 'brow')
    col[bd] *= (0.72 + 0.4 * fbm(P_[bd], 70, 2, 4.0))[:, None]
    low = ss(-0.07, -0.22, z[bd])[:, None]                                                     # greener and silted toward the tips
    col[bd] = col[bd] * (1 - 0.55 * low) + V3((0.15, 0.2, 0.07)) * 0.55 * low
    wd = nm == 'weed'; col[wd] *= (0.6 + 0.8 * np.clip(fbm(P_[wd], 50, 2, 6.0) + 0.5, 0, 1))[:, None]
    for name, s in (('moss', 7.0), ('reed', 8.0), ('cattail', 9.0), ('bark', 10.0), ('barnacle', 11.0)):
        k = nm == name; col[k] *= (0.75 + 0.45 * np.clip(fbm(P_[k], 90, 2, s) + 0.5, 0, 1))[:, None]
    mo = nm == 'moss'; tip = np.clip(perlin(P_[mo] * 400), 0, 1)[:, None]; col[mo] = col[mo] * (1 - 0.5 * tip) + V3((0.11, 0.13, 0.03)) * 0.5 * tip
    md = nm == 'mud'; wet = ss(0.1, -0.2, fbm(P_[md], 25, 2, 13.0)); col[md] *= (1 - 0.35 * wet)[:, None]; rough[md] -= 0.4 * wet
    silt = ss(0.0, 0.35, fbm(P_[md], 9, 2, 14.0))[:, None]; col[md] = col[md] * (1 - 0.4 * silt) + V3((0.05, 0.06, 0.025)) * 0.4 * silt   # green-grey silt in the mud
    # the waterline: below it the coat and trousers are soaked olive-brown; above it, green streaks run down from the moss
    line = 1.0 + 0.03 * fbm(P_, 6, 2, 17.0)
    cloth = np.isin(nm, ['wool', 'trousers', 'cap', 'lace'])
    under = (ss(line + 0.01, line - 0.01, zw) * cloth)[:, None]
    col = col * (1 - 0.7 * under) + V3((0.04, 0.036, 0.02)) * 0.7 * under
    rough = rough - 0.2 * under[:, 0]
    streak = np.clip(perlin(P_ * V3((70.0, 70.0, 5.0)) + 2.0) * 2.2 - 0.5, 0, 1) * ss(1.0, 1.15, zw) * ss(1.62, 1.4, zw) * (nm == 'wool')
    col = col * (1 - 0.5 * streak[:, None]) + V3((0.1, 0.16, 0.05)) * 0.5 * streak[:, None]
    wl = nm == 'wool'; col[wl] *= (0.9 + 0.25 * np.clip(perlin(P_[wl] * 700), -0.5, 1))[:, None]   # flecked melton
    cap = nm == 'cap'; col[cap] = col[cap] * (0.8 + 0.2 * fbm(P_[cap], 50, 2, 1.0))[:, None] * 0.8 + V3((0.16, 0.15, 0.1)) * 0.2   # faded
    br = nm == 'brass'; pat = ss(-0.2, 0.4, fbm(P_[br], 120, 2, 3.0)); col[br] = col[br] * (1 - 0.75 * pat[:, None]) + V3((0.14, 0.3, 0.2)) * 0.75 * pat[:, None]
    col, rough = grime(P_, nm, col, rough, 1.4)
    return col, np.clip(rough, 0.15, 1.0)

# ================================================================== 3 Tully Roe: young fisherman
def tully():
    S = Clay()
    face_skin_mats((0.46, 0.27, 0.18), (0.38, 0.15, 0.12), (0.58, 0.4, 0.33), (0.13, 0.08, 0.04), (0.2, 0.12, 0.055))
    P = faceparams(jaw_w=0.0455, chin=(0.023, 0.015, 0.0145), nose_len=0.98, tip_y=0.0015, tip_r=1.02, brow=0.0105, brow_hair=1.05,
                   lip_up=0.0051, lip_lo=0.0064, age=0.15, neck=0.058, ear=1.03, tilt=2, fill=0.9, eye_y=-0.064, lid_up=0.0023)
    hf, eyes = head(S, P)
    MAT.define('hat', (0.21, 0.19, 0.11), 0.85, kind='canvas'); MAT.define('sweater', (0.6, 0.53, 0.41), 0.95, kind='knit')
    MAT.define('wader', (0.05, 0.12, 0.035), 0.42, kind='rubber'); MAT.define('wsole', (0.02, 0.02, 0.018), 0.7, kind='rubber')
    MAT.define('strap', (0.03, 0.06, 0.02), 0.6, kind='fabric'); MAT.define('snap', (0.5, 0.5, 0.52), 0.35, 1.0, kind='metal')
    # bucket hat: soft crown, brim sloping down all round, stitched rings
    crown = I(RCone(hp(0, 0.012, -0.1), hp(0, 0.014, 0.4), 0.097, 0.084, sq=(0.9, 1.07)), Below(H0 + 0.152), k=0.014)   # flat top, rounded edge
    hd = combine(noise_disp(0.0014, 16, 2.0), lambda Q: 0.0006 * np.sin(Q[:, 2] * 520))
    S.add(Garment(crown, 0.0, Above(H0 + 0.048), 0.003, hd), 'hat', 0.006, g='H')
    def brim(Q):   # a band swept down and out: (r, z) from (0.086, +0.062) to (0.152, +0.02)
        r = np.sqrt((Q[:, 0] / 0.92) ** 2 + ((Q[:, 1] - 0.013) / 1.04) ** 2); zz = Q[:, 2] - H0 - 0.004 * perlin(Q * 6) * np.clip((r - 0.09) / 0.06, 0, 1)   # soft wave
        a = np.array([0.086, 0.062]); b = np.array([0.152, 0.02]); e = b - a
        t = np.clip(((r - a[0]) * e[0] + (zz - a[1]) * e[1]) / (e @ e), 0, 1)
        return np.sqrt((r - a[0] - t * e[0]) ** 2 + (zz - a[1] - t * e[1]) ** 2) - 0.0026
    def rimdisp(Q):
        r = np.sqrt((Q[:, 0] / 0.92) ** 2 + ((Q[:, 1] - 0.013) / 1.04) ** 2); return 0.0005 * np.sin(r * 700) + 0.0006 * fbm(Q, 14, 2, 3.0)   # (a 3 mm noise here tore holes in the 2.6 mm brim; the wave is in brim() now)
    S.add(Garment(Fn(brim, (-0.17, -0.17, H0 - 0.0), (0.17, 0.19, H0 + 0.08)), 0.0, None, 0.002, rimdisp), 'hat', 0.004)
    S.add(I(Onion(crown, 0.004), slab(H0 + 0.05, H0 + 0.064)), 'hat', 0.003)                     # band
    # messy hair under the hat: sides, back, a fringe
    hreg = I(hairline(P, front=0.075, side=0.03, burn=-0.012, back=-0.075), Below(H0 + 0.07))
    S.add(Garment(hf, 0.008, hreg, 0.003, lambda Q: 0.004 * fbm(Q, 28, 2, 6.0) + 0.0016 * np.sin(Q[:, 2] * 600 + 5 * perlin(Q * 22))), 'hair', 0.004, g='H')
    for i, xx in enumerate((-0.045, -0.025, -0.005, 0.015, 0.035)):
        S.add(Tube([hp(xx, -0.085, 0.06), hp(xx - 0.004, -0.095, 0.045), hp(xx - 0.01 + 0.004 * i, -0.094, 0.032)], [0.006, 0.0045, 0.001]), 'hair', 0.003)
    # cream cable-knit sweater
    UF = upper_form(S, chest=1.03, waist=1.02, belly=1.0, sleeve=1.04)
    def cables(Q):
        th = np.arctan2(Q[:, 0], -(Q[:, 1] - 0.01)); u = th * 14 / (2 * np.pi); fu = (u - np.floor(u)) - 0.5
        ph = Q[:, 2] * 2 * np.pi / 0.055; a = 0.18 * np.sin(ph)
        braid = np.exp(-((fu - a) / 0.09) ** 2) + np.exp(-((fu + a) / 0.09) ** 2)
        return 0.0026 * np.clip(braid, 0, 1.2) + 0.0006 * np.abs(np.sin(Q[:, 2] * 380))
    def sleeve_ribs(Q):
        sx = np.sign(Q[:, 0]); th = np.arctan2(Q[:, 0] - sx * 0.25, -(Q[:, 1])); return 0.0011 * np.abs(np.sin(th * 18)) + 0.0006 * np.abs(np.sin(Q[:, 2] * 380))
    kd = lambda Q: np.where(np.abs(Q[:, 0]) < 0.2, cables(Q), sleeve_ribs(Q)) + 0.0012 * fbm(Q, 9, 2, 1.0)
    S.wear(UF, 0.012, 'sweater', U(I(Above(1.12), XIn(0.205)), I(Above(1.04), XOut(0.2))),   # torso only above 1.12: lower down the waders hide it, and it poked through them at the belly and hips
           k=0.004, kr=0.004, disp=combine(kd, elbow_folds(0.003)))
    S.add(Garment(Tor((0, 0.008, 1.575), 0.07, 0.016, sq=(1.0, 1.0)), 0.0, None, 0.002, ribs(90, 0.0011)), 'sweater', 0.006); S.tag(Tor((0, 0.008, 1.575), 0.07, 0.016), 'N')
    for sx in (-1, 1): patch(S, UF, 0.0145, 'sweater', I(slab(1.035, 1.09), XSide(sx, 0.2)), disp=ribs(60, 0.0012, cx=sx * 0.25, cy=0.0))
    # chest waders over it: bib to the chest, braces over the shoulders, boots built in
    W = Clay(); TT = torso_form(1.02, 1.04, 1.04, 1.02, drop=False); W.add(TT, None, 0); S.tag(TT, 'T')
    LF = lower_form(S, r=1.12, hips=1.04); W.add(LF, None, 0.03)
    wtop = Half((0, 0, 1.25), (0, 0.38, 1))
    wd = combine(noise_disp(0.0022, 7, 3.0), *[folds(None, 0.46, 0.05, 0.035, 0.004, 21.0 + sx, around=(sx * 0.098, 0.0, math.pi)) for sx in (-1, 1)],
                 folds(None, 0.36, 0.04, 0.04, 0.004, 23.0), folds(None, 0.95, 0.04, 0.05, 0.003, 25.0))
    S.wear(W, 0.019, 'wader', I(wtop, Above(0.3)), k=0.004, kr=0.004, disp=wd)
    patch(S, W, 0.0225, 'wader', I(wtop, Half((0, 0, 1.215), (0, 0.38, -1)), Half((0, 0, 0), (0, 1, 0))), disp=wd)   # rolled bib edge
    patch(S, W, 0.0215, 'wader', frontbox(0.0, 1.17, 0.07, 0.05, r=0.006), disp=wd)                 # bib pocket
    neckclear = Fn(lambda Q: 0.092 - np.sqrt(Q[:, 0] ** 2 + (Q[:, 1] - 0.006) ** 2), (-0.3, -0.3, 1.0), (0.3, 0.3, 1.7))
    for sx in (-1, 1):
        patch(S, UF, 0.0162, 'strap', I(RBox((sx * 0.095, 0, 1.43), (0.016, 0.3, 0.2)), neckclear, Above(1.24)))
        y = surf_y(S, sx * 0.095, 1.29); S.add(RBox((sx * 0.095, y - 0.001, 1.29), (0.019, 0.003, 0.014), 0.002), 'snap', 0.0015)
    for sx in (-1, 1):
        boot(S, sx, 'wader', 'wsole', top=0.36, shaft=(0.064, 0.072))
        hand(S, sx, 'skin', nails=True)
        S.add(RCone((sx * 0.252, 0.0, 1.075), (sx * 0.252, 0.0, 1.03), 0.031, 0.029, sq=(0.82, 1.0)), 'skin', 0.012, g='AL' if sx < 0 else 'AR')
    return S, eyes, P

def colorize_tully(P_, m, names, col, rough, N):
    nm = names[m]; skin = (nm == 'skin') | (nm == 'nostril')
    col = col * (1 + 0.06 * fbm(P_, 18, 3, 3.0)[:, None])
    col = blush(P_, skin, col, 0.3, (0.58, 0.18, 0.13), nose=1.3, ears=1.2)
    col, rough = stubble(P_, skin, col, rough, 0.8, (0.12, 0.08, 0.04))
    col = brows(P_, skin, col, (0.09, 0.055, 0.025), 0.8)
    sw = nm == 'sweater'; col[sw] *= (0.9 + 0.15 * fbm(P_[sw], 40, 2, 2.0))[:, None]
    wd = nm == 'wader'; sh = ss(-0.2, 0.6, fbm(P_[wd], 18, 3, 6.0)); col[wd] *= (0.85 + 0.3 * sh)[:, None]; rough[wd] = rough[wd] + 0.2 * sh
    ht = nm == 'hat'; z = P_[:, 2] - H0
    col[ht] *= (0.8 + 0.35 * ss(-0.4, 0.6, fbm(P_[ht], 20, 3, 9.0)))[:, None]
    band = ss(0.07, 0.055, z) * ht; col = col * (1 - 0.25 * band[:, None])                    # sweat-darkened band
    col, rough = grime(P_, nm, col, rough, 1.3)
    return col, rough

# (build, colorize, iris colour, head box for the 1 mm pass)
SURV = [(hank, colorize_hank, (0.16, 0.09, 0.035), ((-0.13, -0.17, 1.52), (0.13, 0.16, 1.97))),
        (mara, colorize_mara, (0.11, 0.13, 0.05), ((-0.13, -0.17, 1.52), (0.13, 0.16, 1.97))),
        (fenwick, colorize_fenwick, (0.24, 0.26, 0.1), ((-0.13, -0.17, 1.44), (0.13, 0.16, 1.97))),
        (tully, colorize_tully, (0.06, 0.12, 0.24), ((-0.17, -0.2, 1.52), (0.17, 0.19, 2.0)))]
RIGID = ('hardhat', 'hair', 'brow', 'eye', 'decal', 'beard', 'cap', 'hat', 'weed', 'reed', 'cattail')
def face_detail(eyes):
    """1 over the front of the face (brows to chin, cheek to cheek), fading out over ~2 cm: the game mesh keeps more triangles there"""
    c = np.mean([V3(e[0]) for e in eyes], 0) + V3((0, -0.011, -0.035))
    def f(P):
        q = (P - c) / np.array((0.06, 0.045, 0.06), F32); return np.clip((1.3 - np.sqrt((q ** 2).sum(1))) / 0.3, 0, 1)
    return f
if __name__ == '__main__' and not os.environ.get('SURV_NOMAIN'):
  build, colorize, iris, headbox = SURV[V]
  S, eyes, P = build(); BROWS[:] = P['brow_pts']
  tag = f'survivor_{V}'
  FINE = [headbox, ((-0.33, -0.11, 0.78), (-0.17, 0.08, 1.1)), ((0.17, -0.11, 0.78), (0.33, 0.08, 1.1))]
  BODY = ((-0.42, -0.3, -0.02), (0.42, 0.25, 2.0))
  if '--reskin' in argv:   # skin weights + export again from the saved .blend (no bake)
    C.reskin(tag, S, OUT, os.path.join(ROOT, 'public', 'models', 'characters', f'{tag}.glb'), rigid_mats=RIGID)
  elif '--rebake' in argv:   # bake + export again from the saved .blend (no remeshing)
    C.rebake(tag, S, OUT, os.path.join(ROOT, 'public', 'models', 'characters', f'{tag}.glb'), size=opt('--size', 2048),
             samples=opt('--samples', 16), rigid_mats=RIGID, iris=iris, colorize=colorize, eyes=eyes)
  elif not QUICK:
    glb = os.path.join(ROOT, 'public', 'models', 'characters', f'{tag}.glb')
    C.build(tag, S, colorize, glb, OUT, FINE, BODY, tris=opt('--tris', 36000), size=opt('--size', 2048), samples=opt('--samples', 16),
            rigid_mats=RIGID, iris=iris, eyes=eyes, detail=face_detail(eyes))
  if QUICK:
    o = C.build(tag, S, colorize, None, OUT, [headbox], ((-0.42, -0.3, -0.02), (0.42, 0.25, 2.0)),
                quick=QUICK, iris=iris, eyes=eyes)
    C.render_views(os.path.join(OUT, f'{tag}_{QUICK}'), views=('face', 'face34') if QUICK == 'head' else ('body', 'back', 'torso', 'legs'))
