# First-person gloved arms for Beacon of the Dead -> public/models/weapons/arms.glb (original model, built from code).
# Run: blender -b --factory-startup --python tools/blender/make_arms.py -- [ids...] [--export] [--preview DIR]
#   ids: pistol revolver smg ar dmr lmg sg coach (default all). --preview renders hip/ADS/side checks per gun.
#
# How it works
# - The whole scene is authored in the game's viewmodel frame (metres, +Y up, -Z toward the muzzle; exported with
#   export_yup=False so coordinates pass through untouched). The gun GLBs are imported and rotated back into that frame.
# - One posed hand mesh per gun and side. Each pose is placed on the real gun surfaces: the palm is pushed along its
#   normal until it touches the grip / handguard, then every finger joint curls until its segment meets the gun
#   (BVH contact test), the right index finger is searched onto the trigger face, the thumb curls the same way.
# - The posed skeleton is turned into metaballs (palm/wrist/forearm one family, each digit its own family so fingers
#   don't web together), voxel-remeshed into one watertight surface, smoothed and decimated (~3k tris), then given
#   vertex colours by region (fabric back, leather palm + fingertips, rubber knuckle pads, cuff, base-layer sleeve).
# - The rolled jacket sleeve is one shared mesh per side. Each hand mesh lives in its forearm frame (origin = wrist,
#   forearm along +Z in game space); the forearm frame per gun is written to the sleeve_r node's extras ("poses").
import bpy, bmesh, math, json, sys, os
from mathutils import Vector, Matrix, Quaternion, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
WDIR = os.path.join(ROOT, 'public', 'models', 'weapons')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
EXPORT = '--export' in argv
PREVIEW = argv[argv.index('--preview') + 1] if '--preview' in argv else None
IDS = [a for a in argv if not a.startswith('--') and a != PREVIEW] or ['pistol', 'revolver', 'smg', 'ar', 'dmr', 'lmg', 'sg', 'coach']

S = 10.0           # metaballs are built 10x up: their polygoniser has a 5 mm minimum resolution
K = 0.731          # surface radius / element radius at stiffness 6, threshold 0.6 (measured)
D = math.radians
V = lambda *a: Vector(a)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
COL = SC.collection

# ---------------------------------------------------------------- canonical right hand (hand frame)
# origin = wrist centre, +Y toward the fingers, +Z back of the hand, index on -X, pinky on +X.
# left hand = the same points with x mirrored.
FINGERS = [  # MCP joint, phalanx lengths, radii, splay (deg, toward +X)
    (V(-0.0290, 0.090, 0.002), (0.043, 0.026, 0.021), (0.0086, 0.0082, 0.0077), -5),
    (V(-0.0097, 0.094, 0.003), (0.047, 0.029, 0.023), (0.0088, 0.0084, 0.0079), -1),
    (V(0.0097, 0.091, 0.002), (0.044, 0.028, 0.022), (0.0085, 0.0081, 0.0076), 3),
    (V(0.0280, 0.083, 0.000), (0.035, 0.022, 0.019), (0.0078, 0.0074, 0.0070), 8),
]
THUMB = (V(-0.025, 0.018, -0.010), (0.040, 0.031, 0.026), (0.0118, 0.0102, 0.0093))
PALM_PTS = [V(x, y, -0.0135) for x in (-0.03, -0.015, 0, 0.015, 0.03) for y in (0.015, 0.035, 0.055, 0.075)]
PALM_PTS += [f[0] + V(0, 0.006, -0.0085) for f in FINGERS]  # finger roots must stay outside the gun too
PALM_C = V(0.0, 0.05, -0.0135)


def finger_segs(base, lens, radii, splay, angs):
    """joint points + per-segment frames for a planar curl (angles in rad, cumulative toward the palm)"""
    d0 = V(math.sin(D(splay)), math.cos(D(splay)), 0)
    pts, frames, phi, p = [base.copy()], [], 0.0, base.copy()
    for L, r, a in zip(lens, radii, angs):
        phi += a
        d = d0 * math.cos(phi) - V(0, 0, 1) * math.sin(phi)
        palmward = -(V(0, 0, 1) * math.cos(phi) + d0 * math.sin(phi))
        q = p + d * L
        frames.append((p, q, r, d, palmward)); pts.append(q); p = q
    return frames


def thumb_segs(t0, c0, angs):
    base, lens, radii = THUMB
    t0 = t0.normalized(); c0 = (c0 - t0 * c0.dot(t0)).normalized()
    frames, phi, p = [], 0.0, base.copy()
    for L, r, a in zip(lens, radii, angs):
        phi += a
        d = t0 * math.cos(phi) + c0 * math.sin(phi)
        palmward = -t0 * math.sin(phi) + c0 * math.cos(phi)  # toward the curl side
        q = p + d * L
        frames.append((p, q, r, d, palmward)); p = q
    return frames


# ---------------------------------------------------------------- frames
def frame(X, Y, Z, o):
    m = Matrix.Identity(4)
    for i in range(3): m[i][0], m[i][1], m[i][2], m[i][3] = X[i], Y[i], Z[i], o[i]
    return m


def ortho(Y, Z):
    Y = Y.normalized(); Z = (Z - Y * Z.dot(Y)).normalized(); return Y.cross(Z), Y, Z


MX = Matrix.Diagonal((-1, 1, 1, 1))


class Hand:
    """a hand in world (weapon) space: H = proper rotation+translation, local points mirrored for the left"""
    def __init__(self, H, left):
        self.H, self.left = H, left

    def P(self, p):
        return self.H @ (V(-p.x, p.y, p.z) if self.left else p)

    def Dv(self, d):
        return self.H.to_3x3() @ (V(-d.x, d.y, d.z) if self.left else d)


# ---------------------------------------------------------------- gun import + contact queries
def import_gun(id):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(WDIR, id + '.glb'))
    objs = [o for o in bpy.data.objects if o not in before]
    rx = Matrix.Rotation(D(-90), 4, 'X')  # undo the importer's Y-up -> Z-up conversion
    for o in objs:
        if o.parent is None: o.matrix_world = rx @ o.matrix_world
    bpy.context.view_layer.update()
    verts, polys = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.type != 'MESH': continue
        me = o.evaluated_get(dg).to_mesh(); mw = o.matrix_world; n = len(verts)
        verts += [mw @ v.co for v in me.vertices]; polys += [[n + i for i in p.vertices] for p in me.polygons]
        o.evaluated_get(dg).to_mesh_clear()
    return objs, (verts, polys)


class Contact:
    def __init__(self, *meshes):
        vs, ps = [], []
        for v, p in meshes:
            n = len(vs); vs += v; ps += [[n + i for i in q] for q in p]
        self.bvh = BVHTree.FromPolygons(vs, ps)

    def sd(self, p):  # signed distance (negative inside, by face normal)
        loc, nrm, _, d = self.bvh.find_nearest(p)
        if loc is None: return 1.0
        return d if (p - loc).dot(nrm) >= 0 else -d

    def hits(self, frames, slack=0.0006):
        for (a, b, r, _, _) in frames:
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                if self.sd(a.lerp(b, t)) < r - slack: return True
        return False


def world(hand, frames):
    return [(hand.P(a), hand.P(b), r, hand.Dv(d), hand.Dv(n)) for (a, b, r, d, n) in frames]


def curl(hand, C, mk, init=(D(-8), 0.05, 0.05), mx=(D(92), D(100), D(75)), free=(D(70), D(88), D(55))):
    """curl joint after joint until its distal segments touch; untouched digits settle into a loose fist"""
    angs = list(init); touched = False
    for j in range(3):
        a = angs[j]; hit = False
        free_once = not C.hits(world(hand, mk(angs)[j:]))
        while not free_once and a > D(-40):  # a digit that starts inside the gun first straightens back out of it
            a -= D(3); angs[j] = a; free_once = not C.hits(world(hand, mk(angs)[j:]))
        while a < mx[j]:
            angs[j] = a + D(2)
            h = C.hits(world(hand, mk(angs)[j:]))
            if h and free_once: angs[j] = a; hit = True; break
            free_once |= not h
            a = angs[j]
        if not free_once: angs[j] = init[j]
        touched |= hit
        if not touched and angs[j] > free[j]: angs[j] = free[j]
    return angs, touched


def place_palm(hand, C, gap=0.0004, its=6):
    """slide the hand along its palm normal until the palm surface just touches"""
    for _ in range(its):
        dmin = min(C.sd(hand.P(p)) for p in PALM_PTS)
        n = -hand.Dv(V(0, 0, 1))  # palm normal (toward the gun)
        hand.H = Matrix.Translation(n * (dmin - gap)) @ hand.H
        if abs(dmin - gap) < 0.0003: break
    return dmin


def trigger_finger(hand, C, T, f):
    base, lens, radii, sp = FINGERS[0]
    best = None
    for spl in (-10, -5, 0, 5):
        for a1 in range(0, 76, 3):
            for a2 in range(0, 96, 3):
                angs = (D(a1), D(a2), D(a2 * 0.55))
                fr = finger_segs(base, lens, radii, sp + spl, angs)
                w = world(hand, fr)
                pad = w[2][0].lerp(w[2][1], 0.45)
                score = (pad - T).length
                if score > (best[0] if best else 1e9): continue
                if C.hits(w[:2], 0.0) or C.hits(w[2:], 0.0012): continue
                best = (score, spl, angs)
    return best


# ---------------------------------------------------------------- metaball body
class Body:
    def __init__(self):
        self.fam = {}; self.prims = []

    def mb(self, fam):
        if fam not in self.fam:
            m = bpy.data.metaballs.new(fam); m.resolution = m.render_resolution = 0.005; m.threshold = 0.6
            o = bpy.data.objects.new(fam, m); COL.objects.link(o); self.fam[fam] = o
        return self.fam[fam].data

    def ell(self, fam, c, semi, R3=Matrix.Identity(3), label='fabric', pdir=None):
        e = self.mb(fam).elements.new(); e.type = 'ELLIPSOID'; R = min(semi) / K
        e.radius = R * S; e.stiffness = 6; e.co = c * S
        e.size_x, e.size_y, e.size_z = (s / (K * R) for s in semi)
        e.rotation = R3.to_quaternion()
        self.prims.append(('E', c.copy(), Vector(semi), R3.copy(), label, pdir))

    def cap(self, fam, a, b, r, label='fabric', pdir=None):
        e = self.mb(fam).elements.new(); e.type = 'CAPSULE'; ax = b - a
        e.radius = r / K * S; e.stiffness = 6; e.co = (a + b) / 2 * S; e.size_x = ax.length / 2 * S
        e.rotation = ax.to_track_quat('X', 'Z')
        self.prims.append(('C', a.copy(), b.copy(), r, label, pdir))

    def nearest(self, p):
        best, lab, pd = 1e9, 'fabric', None
        for pr in self.prims:
            if pr[0] == 'C':
                _, a, b, r, l, d = pr; ab = b - a; t = max(0, min(1, (p - a).dot(ab) / ab.length_squared))
                dist = (p - a.lerp(b, t)).length - r
            else:
                _, c, semi, R3, l, d = pr; q = R3.transposed() @ (p - c)
                dist = (Vector((q.x / semi.x, q.y / semi.y, q.z / semi.z)).length - 1) * min(semi)
            if dist < best: best, lab, pd = dist, l, d
        return lab, pd

    def mesh(self, name, tris=3000, voxel=0.0009):
        dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
        for o in self.fam.values():
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); bm.from_mesh(me); bpy.data.meshes.remove(me)
        for o in self.fam.values():
            m = o.data; bpy.data.objects.remove(o); bpy.data.metaballs.remove(m)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); COL.objects.link(o)
        rm = o.modifiers.new('rm', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = voxel * S; rm.adaptivity = 0
        sm = o.modifiers.new('sm', 'SMOOTH'); sm.factor = 0.6; sm.iterations = 3
        bake(o)
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        dc = o.modifiers.new('dc', 'DECIMATE'); dc.ratio = min(1, tris / n)
        bake(o)
        o.data.transform(Matrix.Scale(1 / S, 4)); o.data.shade_smooth()
        return o


def bake(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data; o.modifiers.clear(); o.data = me; bpy.data.meshes.remove(old)


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


# glove: dark olive-charcoal fabric back, dark brown-grey leather palm/fingertips, black rubber pads, black cuff
# (the game is mostly night lighting: darker than this and the hands read as black silhouettes)
PAL = {'fabric': srgb('#55594b'), 'leather': srgb('#61564c'), 'rubber': srgb('#2a2b29'), 'cuff': srgb('#363734'),
       'strap': srgb('#474a40'), 'base': srgb('#434549'), 'sleeve': srgb('#56594c')}


def paint(o, body, palm_up=None):
    me = o.data
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    for v in me.vertices:
        p, n = v.co, v.normal
        lab, pd = body.nearest(p)
        if lab in ('palm', 'finger', 'thumb'):
            lab = 'leather' if pd is not None and n.dot(pd) > 0.05 else 'fabric'
        if lab in ('cuff', 'base') and p.z > 0.0: lab = 'cuff' if p.z < 0.060 else 'base'  # p.z: along the forearm
        if lab == 'cuff' and p.y > 0.012 and 0.016 < p.z < 0.046 and abs(p.x) < 0.016: lab = 'strap'  # velcro tab
        c = PAL[lab]; k = 0.9 + 0.1 * noise.noise(p * 260) + 0.04 * noise.noise(p * 40)
        ca.data[v.index].color = (c[0] * k, c[1] * k, c[2] * k, 1)
    uv_cyl(me)


def uv_cyl(me):
    """cylindrical UVs around the forearm axis (+Z here): the fabric weave tiles at ~6 cm"""
    uv = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        us = []
        for li in poly.loop_indices:
            p = me.vertices[me.loops[li].vertex_index].co
            us.append((math.atan2(p.x, p.y) / (2 * math.pi) + 0.5, p.z / 0.064))
        wrap = max(u for u, _ in us) - min(u for u, _ in us) > 0.5  # face straddles the seam
        for li, (u, w) in zip(poly.loop_indices, us):
            uv.data[li].uv = ((u + 1 if wrap and u < 0.5 else u) * 3, w)


def material(name, rgb):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1); m.roughness = 0.85
    return m


MAT_GLOVE = material('armGlove', (0.75, 0.55, 0.35)); MAT_SLEEVE = material('armSleeve', (0.4, 0.45, 0.3))


# ---------------------------------------------------------------- build one posed hand
def build_hand(name, hand, Fobj, angs_f, spl_f, thumb):
    """hand: world Hand; Fobj: forearm frame (world). Everything is emitted in the forearm frame,
    reoriented so the exported mesh has the forearm along +Z (game: toward the camera), palm down (-Y)."""
    L = Fobj.inverted() @ hand.H  # hand frame in forearm frame
    # forearm frame axes: X, Y (toward fingers), Z (back of hand). Export axes: x=X, y=Z, z=-Y
    EXP = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    M = EXP @ L
    left = hand.left
    mir = (lambda p: V(-p.x, p.y, p.z)) if left else (lambda p: p)
    P = lambda p: M @ mir(p)
    Dd = lambda d: (M.to_3x3() @ mir(d)).normalized()
    def R3h(X, Y, Z):  # element basis; mirrored hands give a left-handed basis, flip x (ellipsoids are symmetric)
        m = Matrix((Dd(X), Dd(Y), Dd(Z))).transposed()
        if m.determinant() < 0: m.col[0] *= -1
        return m
    # wrist blob: half-way between the unbent hand (EXP) and the posed hand
    half = EXP.to_quaternion().slerp(M.to_quaternion(), 0.5)
    b = Body()
    palm_pd = Dd(V(0, 0, -1))
    sx = -1 if left else 1
    # palm, dorsum, heel pads
    b.ell('P', P(V(0.0, 0.050, -0.001)), (0.040, 0.046, 0.0132), R3h(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), 'palm', palm_pd)
    b.ell('P', P(V(0.0, 0.056, 0.002)), (0.038, 0.042, 0.0115), R3h(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), 'palm', palm_pd)
    b.ell('P', P(V(0.020, 0.028, -0.005)), (0.017, 0.028, 0.0125), R3h(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), 'leather')
    b.ell('P', P(V(-0.019, 0.030, -0.007)), (0.017, 0.028, 0.013), R3h(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), 'leather')
    # knuckle guard plate + per-knuckle bumps (rubber)
    b.ell('P', P(V(0.0, 0.082, 0.0105)), (0.037, 0.011, 0.0042), R3h(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), 'rubber')
    for base, _, radii, _ in FINGERS:
        b.ell('P', P(base + V(0, -0.002, 0.0)), (radii[0] * 1.08,) * 3, Matrix.Identity(3), 'palm', palm_pd)
        b.ell('P', P(base + V(0, -0.004, 0.0105)), (0.0082, 0.0072, 0.0035), R3h(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), 'rubber')
    # wrist (half-way between hand and forearm), cuff, base layer forearm (forearm frame, export axes)
    wr = half.to_matrix()
    b.ell('P', V(0, 0, 0), (0.030, 0.024, 0.020), wr, 'cuff')
    b.ell('P', V(0, 0.0, 0.03), (0.0335, 0.0255, 0.030), Matrix.Identity(3), 'cuff')
    b.ell('P', V(0, 0.0, 0.085), (0.032, 0.025, 0.045), Matrix.Identity(3), 'base')
    b.ell('P', V(0, 0.0, 0.13), (0.035, 0.028, 0.04), Matrix.Identity(3), 'base')
    # fingers
    for i, (base, lens, radii, sp) in enumerate(FINGERS):
        fr = finger_segs(base, lens, radii, sp + spl_f[i], angs_f[i])
        for k, (a, c, r, d, pw) in enumerate(fr):
            a2 = a - d * (0.006 if k == 0 else 0.0)
            b.cap('F%d' % i, P(a2), P(c), r, 'leather' if k == 2 else 'finger', Dd(pw))
        a, c, r, d, pw = fr[0]; mid = a.lerp(c, 0.5); back = -pw
        b.ell('F%d' % i, P(mid + back * (r * 0.9)), (r * 0.75, lens[0] * 0.26, 0.0028), R3h(d.cross(back), d, back), 'rubber')
    t0, c0, tang = thumb
    for k, (a, c, r, d, pw) in enumerate(thumb_segs(t0, c0, tang)):
        b.cap('T', P(a), P(c), r, 'leather' if k == 2 else 'thumb', Dd(pw))
    o = b.mesh(name)
    paint(o, b)
    o.data.materials.append(MAT_GLOVE)
    return o


def build_sleeve(name, left):
    """rolled jacket sleeve: a thick roll at mid-forearm, then the sleeve on to the elbow (+Z = toward the elbow)"""
    bm = bmesh.new(); N = 30
    prof = [(0.098, 0.70), (0.101, 1.0), (0.106, 1.20), (0.115, 1.30), (0.126, 1.33), (0.138, 1.30), (0.148, 1.24),
            (0.156, 1.20), (0.166, 1.22), (0.19, 1.25), (0.23, 1.29), (0.28, 1.34), (0.34, 1.40), (0.40, 1.46), (0.44, 1.48)]
    rings = []
    for zi, (z, s) in enumerate(prof):
        ring = []
        for i in range(N):
            a = 2 * math.pi * i / N
            fold = 1 + (0.05 * noise.noise(V(math.cos(a) * 2, math.sin(a) * 2, z * 30)) if zi > 1 else 0)
            ring.append(bm.verts.new((math.cos(a) * 0.0335 * s * fold, math.sin(a) * 0.0262 * s * fold, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(N): bm.faces.new((r0[i], r0[(i + 1) % N], r1[(i + 1) % N], r1[i]))
    bm.faces.new(rings[-1]); bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if left: me.transform(Matrix.Diagonal((-1, 1, 1, 1))); me.flip_normals()
    me.shade_smooth()
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); c = PAL['sleeve']
    for v in me.vertices:
        rr = math.hypot(v.co.x / 0.0335, v.co.y / 0.0262); k = 0.75 + 0.25 * min(1, max(0, (rr - 1.0) / 0.4)) + 0.06 * noise.noise(v.co * 200)
        if v.co.z < 0.1: k *= 0.6
        ca.data[v.index].color = (c[0] * k, c[1] * k, c[2] * k, 1)
    uv_cyl(me)
    o = bpy.data.objects.new(name, me); COL.objects.link(o); me.materials.append(MAT_SLEEVE)
    return o


# ---------------------------------------------------------------- per-gun grip specs (game frame)
# right hand on a pistol grip: O = grip top centre (y, z), B = a lower centre point (gives the grip axis),
# T = trigger contact point for the index pad, wrap = palm yaw around the grip, off = web point offset (R, F, A).
RG = {
    'ar':       dict(O=(-0.050, 0.0525), B=(-0.160, 0.0785), T=(0, -0.066, -0.013)),
    'dmr':      dict(O=(-0.050, 0.0525), B=(-0.160, 0.0785), T=(0, -0.066, -0.013)),
    'lmg':      dict(O=(-0.050, 0.0525), B=(-0.160, 0.0785), T=(0, -0.062, -0.014)),
    'smg':      dict(O=(-0.030, 0.0425), B=(-0.140, 0.0685), T=(0, -0.044, -0.014)),
    'sg':       dict(O=(-0.040, 0.0625), B=(-0.150, 0.0885), T=(0, -0.054, 0.012)),
    'pistol':   dict(O=(-0.036, 0.0180), B=(-0.125, 0.0300), T=(0, -0.042, -0.034)),
    'revolver': dict(O=(-0.037, 0.0220), B=(-0.110, 0.0410), T=(0, -0.040, -0.023)),
    'coach':    dict(O=(-0.045, 0.0650), B=(-0.100, 0.0800), T=(0, -0.042, -0.025)),
}
# left hand on a fore-end: axis centre y, hand z, radius; alpha = palm angle round the axis from straight below
# toward the left, beta = finger tilt toward the muzzle
LG = {
    'ar':  dict(y=0.003, z=-0.215, r=0.030, alpha=40, beta=35),
    'dmr': dict(y=0.003, z=-0.330, r=0.030, alpha=40, beta=35),
    'lmg': dict(y=0.000, z=-0.320, r=0.030, alpha=40, beta=35),
    'smg': dict(y=-0.002, z=-0.212, r=0.026, alpha=40, beta=35),
    'sg':  dict(y=-0.029, z=-0.315, r=0.027, alpha=50, beta=35, pitch=15),
    'coach': dict(y=-0.012, z=-0.245, r=0.026, alpha=50, beta=35, pitch=15),
}
CAM = V(-0.13, 0.135, 0.30)  # the viewmodel camera in weapon space at hip
ELBOW_R = CAM + V(0.15, -0.36, 0.10)
ELBOW_L = CAM + V(-0.18, -0.42, -0.10)
ELBOW_LP = CAM + V(-0.10, -0.38, 0.06)
TUNE = {'sg': {'r': {'off': (0.0, -0.026, 0.018)}}, 'coach': {'r': {'off': (0.0, 0.006, -0.004)}}}  # per-gun overrides: TUNE[id] = {'wrap':..., 'off':..., ...}


def grip_frame(id):
    g = RG[id]; O = V(0, g['O'][0], g['O'][1]); B = V(0, g['B'][0], g['B'][1])
    A = (B - O).normalized(); R = V(1, 0, 0); F = R.cross(A)
    return O, A, R, F


def grip_hand(id, C, t, left):
    """hand on a pistol grip; the left (support) hand is the mirror image of the same construction"""
    O, A, R, F = grip_frame(id); w = D(t['wrap'])
    Z = R * math.cos(w) - F * math.sin(w)
    X = Matrix.Rotation(D(t.get('roll', 0)), 3, Z) @ A
    Y = Z.cross(X)
    W = V(-0.040, 0.062, -0.004)  # web between thumb and index (hand frame)
    target = O + R * t['off'][0] + F * t['off'][1] + A * t['off'][2]
    H = frame(X, Y, Z, V(0, 0, 0)); H.translation = target - H.to_3x3() @ W
    if left: H = MX @ H @ MX
    h = Hand(H, left); place_palm(h, C)
    return h


def right_hand(id, C):
    return grip_hand(id, C, {**dict(wrap=28, roll=0, off=(0.0, -0.026, 0.006)), **TUNE.get(id, {}).get('r', {})}, False)


def left_fore(id, C):
    g = {**LG[id], **TUNE.get(id, {}).get('l', {})}
    a, bt = D(g['alpha']), D(g['beta'])
    u = V(-math.sin(a), -math.cos(a), 0)                 # palm side of the axis
    tan = V(math.cos(a), -math.sin(a), 0)                # round the bottom toward +x
    Y = (tan * math.cos(bt) + V(0, 0, -1) * math.sin(bt))
    X, Y, Z = ortho(Y, u)
    # the fore-end sits across the finger roots, the heel of the hand drops away from it (lets the forearm come
    # up from below instead of running back along the gun)
    p = D(g.get('pitch', 30)); Y, Z = Y * math.cos(p) - Z * math.sin(p), Z * math.cos(p) + Y * math.sin(p)
    c = V(0, g['y'], g['z'])
    H = frame(X, Y, Z, V(0, 0, 0)); h = Hand(H, True)
    H.translation = c + u * g['r'] - h.Dv(V(0, 0.075, -0.0135))  # upper palm on the fore-end surface
    h.H = H; place_palm(h, C)
    return h


def left_support(id, C, rh):
    """two-handed pistol: the left hand mirrors the right grip, lower, fingers wrapped over the right fingers"""
    return grip_hand(id, C, {**dict(wrap=10, off=(0.0, -0.010, 0.026)), **TUNE.get(id, {}).get('l', {})}, True)


def forearm_frame(hand, elbow, maxbend=32):
    """forearm heads toward the elbow point, but the wrist never bends more than maxbend degrees"""
    e1 = (elbow - hand.H.translation).normalized(); e0 = -hand.Dv(V(0, 1, 0))
    ang = e0.angle(e1)
    e = e1 if ang <= D(maxbend) else e0.slerp(e1, D(maxbend) / ang)
    Y = -e; Zh = hand.Dv(V(0, 0, 1))
    X, Y, Z = ortho(Y, Zh)
    return frame(X, Y, Z, hand.H.translation)


def solve_digits(hand, C, trig=None, thumb=None):
    angs, spl, info = [], [0, 0, 0, 0], []
    for i, (base, lens, radii, sp) in enumerate(FINGERS):
        if i == 0 and trig is not None:
            best = trigger_finger(hand, C, trig, i)
            if best:
                spl[0] = best[1]; angs.append(best[2]); info.append('trig%.1fmm' % (best[0] * 1000)); continue
        mk = lambda a, base=base, lens=lens, radii=radii, sp=sp, i=i: finger_segs(base, lens, radii, sp + spl[i], a)
        a, touched = curl(hand, C, mk); angs.append(a); info.append('%s%s' % ('/'.join('%d' % math.degrees(x) for x in a), '' if touched else '!'))
    t0, c0, ta, sc = thumb_search(hand, C, *thumb)
    info.append('th%.1f' % (sc * 1000))
    return angs, spl, (t0, c0, ta), info


def thumb_search(hand, C, pref, ymax):
    """thumb pose search: lie along the gun (small gaps), no penetration, point roughly along pref (world),
    tip kept below ymax (keeps the support thumb out of the sight line)"""
    best = None
    for s in range(0, 91, 10):
        for a in range(-20, 81, 10):
            t0 = V(-math.sin(D(s)) * math.cos(D(a)), math.cos(D(s)) * math.cos(D(a)), -math.sin(D(a)))
            c0 = V(0.6, 0, -1.0) - t0 * V(0.6, 0, -1.0).dot(t0)
            for a2 in (0, 15, 30, 45):
                for a3 in (0, 20, 40):
                    ang = (0.0, D(a2), D(a3)); w = world(hand, thumb_segs(t0, c0, ang))
                    pen = gap = 0.0; n = 0
                    for k, (p, q, r, d, _) in enumerate(w):
                        for t in (0.2, 0.5, 0.8, 1.0):
                            sd = C.sd(p.lerp(q, t)); pen += max(0.0, r - 0.0008 - sd)
                            if k: gap += min(0.03, max(0.0, sd - r)); n += 1
                    tip = w[2][1]
                    sc = gap / n + 20 * pen + 20 * max(0.0, tip.y - ymax) - 0.004 * w[2][3].dot(pref)
                    if best is None or sc < best[0]: best = (sc, t0, c0, ang)
    return best[1], best[2], best[3], best[0]


# thumb directions (canonical hand frame): along the left side of the frame / along the fore-end
FWD = V(0, 0, -1)


def solve(id, gunmesh):
    C = Contact(gunmesh)
    rh = right_hand(id, C)
    T = V(*RG[id]['T'])
    ra, rs, rt, rinfo = solve_digits(rh, C, T, (V(0, -0.5, -1).normalized(), 1.0))
    Fr = forearm_frame(rh, TUNE.get(id, {}).get('er', ELBOW_R))
    ro = build_hand('hand_r_' + id, rh, Fr, ra, rs, rt)
    if id in LG:
        lh = left_fore(id, C); Cl = C; th = (FWD, LG[id]['y'] + 0.012); el = ELBOW_L
    else:
        rmesh = ([Fr @ (MEXP_INV @ v.co) for v in ro.data.vertices], [list(p.vertices) for p in ro.data.polygons])
        Cl = Contact(gunmesh, rmesh); lh = left_support(id, Cl, rh); th = (FWD, 1.0); el = ELBOW_LP
    la, ls, lt, linfo = solve_digits(lh, Cl, None, th)
    Fl = forearm_frame(lh, TUNE.get(id, {}).get('el', el), 60)
    lo = build_hand('hand_l_' + id, lh, Fl, la, ls, lt)
    wr = lambda h, F: math.degrees((F.to_3x3() @ V(0, 1, 0)).angle(h.Dv(V(0, 1, 0))))
    print('POSE %-8s R %s wrist %.0f | L %s wrist %.0f | tris %d/%d' % (id, ' '.join(rinfo), wr(rh, Fr), ' '.join(linfo), wr(lh, Fl),
          len(ro.data.polygons), len(lo.data.polygons)))
    return ro, lo, Fr @ MEXP_INV, Fl @ MEXP_INV


# export axes -> forearm frame axes (inverse of EXP in build_hand)
MEXP_INV = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))).inverted()


def free_pose(left):
    """relaxed loose fist for the free hand (knife / grenade / injector): forearm straight behind the hand"""
    H = Matrix.Identity(4); h = Hand(H, left)
    angs = [(D(48), D(70), D(42)), (D(52), D(74), D(44)), (D(56), D(76), D(46)), (D(60), D(78), D(48))]
    F = Matrix.Identity(4)
    return build_hand('hand_%s_free' % ('l' if left else 'r'), h, F, angs, [0, 0, 0, 0], (V(-0.6, 0.6, -0.5), V(0.6, 0, -1), (D(10), D(30), D(30))))


# ---------------------------------------------------------------- preview renders
def setup_render():
    SC.render.engine = 'BLENDER_WORKBENCH'; SC.render.resolution_x = 640; SC.render.resolution_y = 360
    sh = SC.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.show_object_outline = True
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); COL.objects.link(cam); SC.camera = cam
    cam.data.clip_start = 0.005; cam.data.sensor_fit = 'VERTICAL'
    return cam


def render(cam, path, loc, rot, persp=True, fov=64, ortho=0.6):
    cam.location = loc; cam.rotation_euler = rot
    cam.data.type = 'PERSP' if persp else 'ORTHO'; cam.data.angle = D(fov); cam.data.ortho_scale = ortho
    SC.render.filepath = path; bpy.ops.render.render(write_still=True)


SIGHT = {'ar': 0.088, 'dmr': 0.1, 'lmg': 0.11, 'smg': 0.055, 'sg': 0.062, 'pistol': 0.03, 'revolver': 0.036, 'coach': 0.03}
ADSZ = {'ar': -0.2, 'dmr': -0.16, 'lmg': -0.2, 'smg': -0.24, 'sg': -0.26, 'pistol': -0.28, 'revolver': -0.28, 'coach': -0.24}


def preview(id, objs, cam):
    pivot = bpy.data.objects.new('pivot', None); COL.objects.link(pivot)
    for o in objs:
        if o.parent is None: mw = o.matrix_world.copy(); o.parent = pivot; o.matrix_world = mw
    out = os.path.join(PREVIEW, id)
    pivot.location = (0.13, -0.135, -0.3); render(cam, out + '_hip.png', (0, 0, 0), (0, 0, 0))
    pivot.location = (0, -SIGHT[id], ADSZ[id]); render(cam, out + '_ads.png', (0, 0, 0), (0, 0, 0), fov=64 * 0.85)
    pivot.location = (0, 0, 0); bpy.context.view_layer.update()
    sz = 0.45 if id in ('pistol', 'revolver') else 0.75; zc = 0.0 if id in ('pistol', 'revolver') else -0.12
    render(cam, out + '_right.png', (0.6, -0.04, zc), (0, D(90), 0), False, ortho=sz)
    render(cam, out + '_left.png', (-0.6, -0.04, zc), (0, D(-90), 0), False, ortho=sz)
    render(cam, out + '_below.png', (0, -0.6, zc), (D(90), 0, 0), False, ortho=sz)
    for side, o in (('r', objs[-2]), ('l', objs[-1])):  # close-ups round each hand
        c = o.matrix_world @ V(0, 0, -0.05)
        for k, (d, rot) in enumerate(((V(1, 0, 0), (0, D(90), 0)), (V(-1, 0, 0), (0, D(-90), 0)), (V(0, -1, 0), (D(90), 0, 0)), (V(0, 0, -1), (0, D(180), 0)))):
            render(cam, '%s_c%s%d.png' % (out, side, k), c + d * 0.5, rot, False, ortho=0.2)
    for o in objs:
        if o.parent == pivot: mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    bpy.data.objects.remove(pivot)


# ---------------------------------------------------------------- main
cam = setup_render() if PREVIEW else None
poses, keep = {}, []
sr, sl = build_sleeve('sleeve_r', False), build_sleeve('sleeve_l', True)
for id in IDS:
    gobjs, gmesh = import_gun(id)
    ro, lo, Mr, Ml = solve(id, gmesh)
    for o, M in ((ro, Mr), (lo, Ml)):
        q = M.to_quaternion(); t = M.translation
        poses.setdefault(id, {})['r' if o is ro else 'l'] = [round(x, 5) for x in (t.x, t.y, t.z, q.x, q.y, q.z, q.w)]
    if PREVIEW:
        ro.matrix_world = Mr; lo.matrix_world = Ml; sr.matrix_world = Mr; sl.matrix_world = Ml
        lo.data.materials[0] = material('previewLeft', (0.45, 0.6, 0.8))  # tell the hands apart in previews
        preview(id, gobjs + [sr, sl, ro, lo], cam)
        lo.data.materials[0] = MAT_GLOVE
        for o in (ro, lo, sr, sl): o.matrix_world = Matrix.Identity(4)
    for o in gobjs: bpy.data.objects.remove(o, do_unlink=True)
    keep += [ro, lo]; ro.hide_render = lo.hide_render = True  # out of later previews (export ignores it)

if EXPORT:
    keep += [free_pose(True)]
    sr['poses'] = json.dumps(poses)
    for o in bpy.data.objects: o.select_set(False)
    for o in keep + [sr, sl]: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(WDIR, 'arms.glb'), export_format='GLB', use_selection=True, export_yup=False,
                              export_extras=True, export_vertex_color='ACTIVE', export_normals=True, export_texcoords=True,
                              export_materials='EXPORT', export_apply=False, export_animations=False)
    print('EXPORTED', os.path.getsize(os.path.join(WDIR, 'arms.glb')) // 1024, 'KB')
