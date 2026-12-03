"""The mad scientist (new survivor, slot 4) on the CC0 MakeHuman body, from Manny's reference (refs/scientist-reference.jpg):
an old, lean, gaunt man with wild grey-white hair, brass goggles with green lenses pushed up on his forehead and a cord necklace;
a filthy off-white lab coat to below the knee (ragged strip hem, burn holes, brown stitched patches on his left shoulder, green
slime), dark olive work shirt, olive cargo trousers patched with brown and tan squares and torn at the knees, two leather belts
(five glowing vials in loops, three buckled pouches), long dark green rubber gloves, muddy brown boots wrapped in bandages, and
a round-bottom flask of glowing green liquid (in his left hand for the showcase render; clipped to his belt in the game, where
his hands hold a rifle).
    blender -b --factory-startup --python tools/blender/make_scientist.py -- [--stage look|full] [--out <dir>] [--views ...]
Uses make_hank_mh.py's pipeline (fit, warp onto the game joints, bake, skin, export)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree
import mhlib as H
import make_hank_mh as K
from make_hank_mh import Mat, make_mesh, loop_uv, add_uv, coords, BN, F32, log

TAG = 'survivor_4'
K.TAG = TAG; K.GLB = os.path.join(K.ROOT, 'public', 'models', 'characters', f'{TAG}.glb')
OUT = K.OUT = os.path.abspath(K.arg('--out', os.path.join(K.ROOT, 'tools', 'blender', 'survivors')))
STAGE = K.arg('--stage', 'full')
HEIGHT = 1.78
P_ = H.PACK
RNG = np.random.RandomState(7)

def sm(a, b, v):
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def bvh_of(P, faces): return BVHTree.FromPolygons([tuple(p) for p in np.asarray(P, float)], [tuple(f) for f in faces])

def mesh_from_bm(name, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o); me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    if mat is not None: me.materials.append(mat)
    return o

def solidify(o, t, offset=-1.0, rim=True):
    s = o.modifiers.new('thick', 'SOLIDIFY'); s.thickness = t; s.offset = offset; s.use_rim = rim; return o

def set_attr(o, name, vals):
    a = o.data.attributes.get(name) or o.data.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(vals, F32))

def fbm2(x, y, seed=0.0, oct=3):
    v, a, f = 0.0, 0.5, 1.0
    for i in range(oct):
        v = v + a * np.sin(x * f * 1.7 + seed * 3.1 + i) * np.cos(y * f * 2.3 - seed * 1.3 + 2 * i); a *= 0.5; f *= 2.1
    return v

# ------------------------------------------------------------------ shader pieces
def noise(M, scale, detail=4.0, rough=0.55, coord='Object'):
    n = M.node('ShaderNodeTexNoise', i_Scale=scale, i_Detail=detail, i_Roughness=rough); M.link(M.node('ShaderNodeTexCoord').outputs[coord], n.inputs['Vector'])
    return n.outputs['Fac']
def band(M, x, a, b): return M.math('MULTIPLY', M.math('GREATER_THAN', x, a), M.math('LESS_THAN', x, b))
def ss(M, a, b, x):
    m = M.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); M.link(x, m.inputs['Value']); m.inputs['From Min'].default_value = a; m.inputs['From Max'].default_value = b
    return m.outputs['Result']
def pos(M, axis):
    s = M.node('ShaderNodeSeparateXYZ'); M.link(M.node('ShaderNodeTexCoord').outputs['Object'], s.inputs[0]); return s.outputs[axis]
def tex_lum(M, path):
    """an image's brightness (its folds, seams and weave), for re-dyeing a CC0 garment"""
    t = M.img(path); bw = M.node('ShaderNodeRGBToBW'); M.link(t.outputs['Color'], bw.inputs[0]); return bw.outputs[0], t
def recolor(path, col, name, blur=1):
    """a CC0 garment texture re-dyed `col`, keeping its folds, seams and weave (brightness over its median)"""
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, F32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)
    lum = a[:, :, :3].mean(-1)
    if blur > 1:   # block-average away a print (the shirt's pinstripes), keeping the seams and folds
        hb, wb = h // blur * blur, w // blur * blur; m = lum[:hb, :wb].reshape(hb // blur, blur, wb // blur, blur).mean((1, 3))
        lum = np.pad(np.repeat(np.repeat(m, blur, 0), blur, 1), ((0, h - hb), (0, w - wb)), mode='edge')
    med = np.median(lum[lum > 0.04]) if (lum > 0.04).any() else 0.5
    o = np.array(col, F32)[None, None] * np.clip(lum / med, 0.25, 1.6)[..., None]
    img = bpy.data.images.new(name, w, h); img.pixels.foreach_set(np.dstack([np.clip(o, 0, 1), np.ones((h, w, 1), F32)]).ravel())
    p = os.path.join(OUT, name + '.png'); img.filepath_raw = p; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img); bpy.data.images.remove(im); return p

def dyed(M, lum, ref, col):
    """colour `col` carrying the texture's detail: lum / ref brightness"""
    k = M.math('MINIMUM', M.math('DIVIDE', lum, ref), 1.5); g = M.node('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    g.inputs[0].default_value = 1.0; g.inputs[6].default_value = (*col, 1); cc = M.node('ShaderNodeCombineColor'); M.link(k, cc.inputs[0]); M.link(k, cc.inputs[1]); M.link(k, cc.inputs[2])
    M.link(cc.outputs[0], g.inputs[7]); return g.outputs[2]
def slime(M, col, region, scale=9.0, cut=0.6):
    """bright green splashes: noise blobs over a region mask, glossy"""
    n = noise(M, scale, 6.0, 0.62); blob = M.math('MULTIPLY', ss(M, cut, cut + 0.04, n), region)
    drip = M.math('MULTIPLY', ss(M, cut + 0.06, cut + 0.1, noise(M, scale * 2.5, 3.0)), region)
    m = M.math('MAXIMUM', blob, drip)
    return M.mix(m, col, (0.32, 0.9, 0.06)), m
def normal_map(M, path):
    nm = M.node('ShaderNodeNormalMap', uv_map='UVMap'); M.link(M.img(path, 'Non-Color').outputs['Color'], nm.inputs['Color']); return nm.outputs['Normal']

def seg_dist(M, a, b):
    """shader distance from the surface point to segment a-b (object space), for scars"""
    P = M.node('ShaderNodeTexCoord').outputs['Object']
    A = M.node('ShaderNodeCombineXYZ'); [setattr(A.inputs[i], 'default_value', a[i]) for i in range(3)]
    AB = np.array(b) - np.array(a)
    pa = M.node('ShaderNodeVectorMath', operation='SUBTRACT'); M.link(P, pa.inputs[0]); M.link(A.outputs[0], pa.inputs[1])
    d = M.node('ShaderNodeVectorMath', operation='DOT_PRODUCT'); M.link(pa.outputs[0], d.inputs[0]); d.inputs[1].default_value = tuple(AB / (AB @ AB))
    t = M.node('ShaderNodeClamp'); M.link(d.outputs['Value'], t.inputs[0])
    sc = M.node('ShaderNodeVectorMath', operation='SCALE'); sc.inputs[0].default_value = tuple(AB); M.link(t.outputs[0], sc.inputs['Scale'])
    q = M.node('ShaderNodeVectorMath', operation='SUBTRACT'); M.link(pa.outputs[0], q.inputs[0]); M.link(sc.outputs[0], q.inputs[1])
    L = M.node('ShaderNodeVectorMath', operation='LENGTH'); M.link(q.outputs[0], L.inputs[0]); return L.outputs['Value']

# ------------------------------------------------------------------ shapes
def ring(bvh, cx, cy, zf, n, off, reach=0.6):
    """points round a surface at height zf(theta), cast in from outside: the outermost layer there, pushed out by off"""
    pts, miss = [], []
    for i in range(n):
        th = 2 * math.pi * i / n; d = Vector((math.cos(th), math.sin(th), 0)); z = zf(th)
        o = Vector((cx, cy, z)) + d * reach; hit, nor, _, _ = bvh.ray_cast(o, -d, reach)
        if hit is None: miss.append(i); pts.append(None); continue
        pts.append(np.array(hit + nor * off))
    if miss:   # a ray that found nothing takes the mean radius of the rest
        ok = [p for p in pts if p is not None]; rm = np.mean([math.hypot(p[0] - cx, p[1] - cy) for p in ok]) if ok else 0.1
        for i in miss:
            th = 2 * math.pi * i / n; pts[i] = np.array([cx + rm * math.cos(th), cy + rm * math.sin(th), zf(th)])
    return np.array(pts)

def band_mesh(name, rows, mat, closed=True):
    """quads between successive rings"""
    n = len(rows[0]); P = np.concatenate(rows); F = []
    for r in range(len(rows) - 1):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n; F.append([r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i])
    o = make_mesh(name, P, F); o.data.materials.append(mat); return o

def tube(bm, pts, r0, r1, sides=5, cap=True):
    """a tapered tube along pts into bmesh bm; returns its vertices"""
    pts = [Vector(p) for p in pts]; rings, vs = [], []
    up = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = t.cross(up if abs(t.dot(up)) < 0.9 else Vector((1, 0, 0))).normalized(); b = t.cross(a)
        r = r0 + (r1 - r0) * i / max(1, len(pts) - 1)
        ring_ = [bm.verts.new(p + (a * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides)) * r) for k in range(sides)]
        rings.append(ring_); vs += ring_
    for i in range(len(rings) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides; bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    if cap: bm.faces.new(list(reversed(rings[0]))); tip = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * r1); vs.append(tip)
    if cap:
        for k in range(sides): bm.faces.new((rings[-1][k], rings[-1][(k + 1) % sides], tip))
    return vs

def frame_at(p, n):
    """orthonormal frame with z along n"""
    n = Vector(n).normalized(); a = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized(); b = n.cross(a)
    return Vector(p), a, b, n

def cylinder(bm, c, axis, r, h, seg=20, caps=True):
    c, a, b, n = frame_at(c, axis); r0, r1 = [], []
    for k in range(seg):
        d = a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)
        r0.append(bm.verts.new(c - n * h / 2 + d * r)); r1.append(bm.verts.new(c + n * h / 2 + d * r))
    for k in range(seg):
        k2 = (k + 1) % seg; bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
    if caps: bm.faces.new(list(reversed(r0))); bm.faces.new(r1)

def sphere(bm, c, r, scale=(1, 1, 1), seg=16, rings=10, zcut=None):
    g = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in g['verts']: v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) + Vector(c)
    return g['verts']

def box(bm, c, frame, size):
    """oriented box: frame = (a, b, n) axes; size = (sa, sb, sn)"""
    a, b, n = frame; c = Vector(c); V = []
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1): V.append(bm.verts.new(c + a * i * size[0] / 2 + b * j * size[1] / 2 + n * k * size[2] / 2))
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)): bm.faces.new([V[i] for i in f])
    return V

# ------------------------------------------------------------------ the build
def build_high():
    V, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(V, {'caucasian': 1.0}, {'young': 0.3, 'old': 0.7}, {'averagemuscle': 0.55, 'minmuscle': 0.45}, {'minweight': 0.75, 'averageweight': 0.25})
    groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    fb = [i for i, g in enumerate(G) if g == 'body']; bi = np.unique(np.concatenate([np.array(F[i]) for i in fb]))
    P0 = H.to_blender(M); z0 = P0[bi, 2].min(); k = HEIGHT / (P0[bi, 2].max() - z0)
    def conv(X): Q = H.to_blender(X); Q[:, 2] -= z0; return Q * k
    P = conv(M); J = H.joints(P, groups)
    PX = {n: H.Proxy(os.path.join(P_, *rel)) for n, rel in {
        'suit3': ('clothes', 'male_casualsuit03', 'male_casualsuit03.mhclo'), 'suit5': ('clothes', 'male_casualsuit05', 'male_casualsuit05.mhclo'),
        'boots': ('clothes', 'shoes03', 'shoes03.mhclo'), 'eyes': ('eyes', 'high-poly', 'high-poly.mhclo'),
        'brows': ('eyebrows', 'eyebrow010', 'eyebrow010.mhclo')}.items()}
    PP = {n: conv(px.fit(M)) for n, px in PX.items()}
    Wb, miss = K.heat_weights(P[bi], [[int(np.searchsorted(bi, v)) for v in F[i]] for i in fb], J)
    W = np.zeros((len(P), len(BN)), F32); W[bi] = Wb
    kd = kdtree.KDTree(len(bi))
    for j, i in enumerate(bi):
        if not miss[j]: kd.insert(P[i], int(i))
    kd.balance()
    for i in np.setdiff1d(np.arange(len(P)), bi[~miss]): W[i] = W[kd.find(P[i])[1]]
    W /= W.sum(1, keepdims=True)
    WP = {n: (W[px.refs] * px.wts[:, :, None]).sum(1) for n, px in PX.items()}
    for n in WP: WP[n] /= np.maximum(WP[n].sum(1, keepdims=True), 1e-6)
    T = K.targets(J); A = K.bone_affines(J, T)
    Pw = K.lbs(P, W, A); PPw = {n: K.lbs(PP[n], WP[n], A) for n in PP}
    lbl = np.array(BN)[W.argmax(1)]
    log('warped: top %.3f' % Pw[bi, 2].max())
    # nearest-body weights for anything made here
    kdb = kdtree.KDTree(len(bi))
    for i in bi: kdb.insert(Pw[i], int(i))
    kdb.balance()
    def near_w(Q): return np.array([W[kdb.find(q)[1]] for q in Q], F32)
    def rigid(n, bone): w = np.zeros((n, len(BN)), F32); w[:, BN.index(bone)] = 1; return w
    hi = []
    eye = (T['l-eye'] + T['r-eye']) / 2
    uvv = np.zeros((len(P), 2))
    for f, t in zip(F, FT): uvv[f] = VT[t]

    # ---------------- body (head, neck and the open collar show; hands and forearms are gloved)
    dele = PX['suit3'].delete | PX['suit5'].delete | PX['boots'].delete
    glove = np.isin(lbl, ['lhand', 'rhand']) | (np.isin(lbl, ['lfore', 'rfore']) & (Pw[:, 2] < 1.17))
    gl = [i for i in fb if glove[F[i]].all()]
    keep = [i for i in fb if not any(v in dele for v in F[i]) and not glove[F[i]].all()]
    idx = np.unique(np.concatenate([np.array(F[i]) for i in keep])); rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx))
    body = make_mesh('hi_body', Pw[idx], [[int(rm[v]) for v in F[i]] for i in keep], loop_uv(VT, [FT[i] for i in keep])); hi.append((body, W[idx]))
    q = Pw[idx] - eye; x, y, z = q[:, 0], q[:, 1], q[:, 2]; headv = np.isin(lbl[idx], ['head', 'neck'])
    # scalp under the hair (a receding hairline), grime smudges and stubble are painted by mask
    scalp = headv * np.maximum.reduce([sm(0.052, 0.072, z) * sm(-0.115, -0.085, y), sm(0.01, 0.035, z) * sm(-0.02, 0.01, y), sm(-0.08, -0.05, z) * sm(0.035, 0.06, y)])   # receding at the front
    ear = sm(0.06, 0.075, np.abs(x)) * sm(0.035, 0.0, np.abs(y - 0.03)) * sm(0.03, 0.0, np.abs(z + 0.01) - 0.02)
    scalp = np.clip(scalp * (1 - ear), 0, 1)
    stub = headv * sm(-0.05, -0.064, z) * sm(-0.17, -0.125, z) * sm(0.06, 0.02, y) * sm(0.075, 0.06, np.abs(x) + 0.35 * np.maximum(y, 0))
    set_attr(body, 'scalp', scalp); set_attr(body, 'stubble', stub)
    el, er = T['l-eye'] - eye, T['r-eye'] - eye
    sock = headv * np.maximum(*[sm(0.03, 0.012, np.sqrt(((q - e_ - [0, -0.005, -0.006]) ** 2 / [1.0, 1.0, 0.55]).sum(1))) for e_ in (el, er)])
    set_attr(body, 'socket', sock)
    sk = Mat('skin_old'); a = sk.img(os.path.join(P_, 'skins', 'old_caucasian_male', 'old_lightskinned_male_diffuse.png'))
    c = a.outputs['Color']
    c = sk.mix(0.22, c, (0.62, 0.47, 0.36))   # weathered
    grime = sk.math('MULTIPLY', ss(sk, 0.44, 0.7, noise(sk, 22.0, 6.0)), 0.85)
    c = sk.mix(grime, c, (0.2, 0.14, 0.09))
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'socket'), 0.5), c, (0.3, 0.2, 0.17))
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'stubble'), sk.math('ADD', 0.25, sk.math('MULTIPLY', sk.math('GREATER_THAN', noise(sk, 1500.0, 1.0), 0.47), 0.3))), c, (0.62, 0.6, 0.57))
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'scalp'), 0.9), c, (0.3, 0.29, 0.27))   # shadowed roots under the hair
    # two small old scars: one through his left brow, one on his right cheek
    for a_, b_ in ((eye + [0.045, -0.085, 0.035], eye + [0.03, -0.095, 0.006]), (eye + [-0.055, -0.07, -0.035], eye + [-0.04, -0.085, -0.06])):
        sc = ss(sk, 0.0016, 0.0006, seg_dist(sk, a_, b_)); c = sk.mix(sk.math('MULTIPLY', sc, 0.7), c, (0.72, 0.5, 0.45))
    bwl = sk.node('ShaderNodeRGBToBW'); sk.link(a.outputs['Color'], bwl.inputs[0]); bp = sk.node('ShaderNodeBump', i_Strength=0.35, i_Distance=0.0015); sk.link(bwl.outputs[0], bp.inputs['Height'])
    sk.finish(*K.skin_micro(sk, c, eye, age=0.95, rough=sk.math('ADD', 0.5, sk.math('MULTIPLY', grime, 0.3)), normal=bp.outputs['Normal'], hair=K.attr(sk, 'scalp'))); body.data.materials.append(sk.m)

    # ---------------- shirt and trousers (casualsuit03), coat (casualsuit05's jacket, lengthened)
    def parts(px):
        par = list(range(len(px.V)))
        def root(i):
            while par[i] != i: par[i] = par[par[i]]; i = par[i]
            return i
        for f in px.F:
            for v in f[1:]:
                r1, r2 = root(f[0]), root(v)
                if r1 != r2: par[r1] = r2
        comp = np.array([root(i) for i in range(len(px.V))]); out = {}
        for i, f in enumerate(px.F): out.setdefault(comp[f[0]], []).append(i)
        return sorted(out.values(), key=len, reverse=True)
    def part_obj(name, n, fids, mat):
        px = PX[n]; idx = np.unique(np.concatenate([np.array(px.F[i]) for i in fids])); rm = -np.ones(len(px.V), np.int64); rm[idx] = np.arange(len(idx))
        o = make_mesh(name, PPw[n][idx], [[int(rm[v]) for v in px.F[i]] for i in fids], loop_uv(px.VT, [px.FT[i] for i in fids]))
        if mat is not None: o.data.materials.append(mat)
        return o, WP[n][idx]
    p3 = parts(PX['suit3']); p5 = parts(PX['suit5'])
    s3 = PX['suit3']
    shirt_ids = max(p3, key=lambda fs: np.ptp(PPw['suit3'][np.unique(np.concatenate([np.array(s3.F[i]) for i in fs]))][:, 0]))
    trous_ids = [i for fs in p3 if fs is not shirt_ids for i in fs]
    s5 = PX['suit5']
    coat_ids = max(p5, key=lambda fs: np.ptp(PPw['suit5'][np.unique(np.concatenate([np.array(s5.F[i]) for i in fs]))][:, 0]))
    # shirt: dark olive, stained
    ms = Mat('shirt'); lum, t = tex_lum(ms, s3.mhmat('diffuseTexture'))
    c = ms.img(recolor(s3.mhmat('diffuseTexture'), (0.16, 0.17, 0.08), 'sci_shirt_col', 32)).outputs['Color']; c = ms.mix(ms.math('MULTIPLY', ss(ms, 0.6, 0.72, noise(ms, 14.0)), 0.6), c, (0.05, 0.045, 0.025))
    c, _ = slime(ms, c, ss(ms, 1.3, 1.36, pos(ms, 'Z')), 16.0, 0.72)
    ms.finish(c, 0.88)
    shirt, wsh = part_obj('hi_shirt', 'suit3', shirt_ids, ms.m); solidify(shirt, 0.002); hi.append((shirt, wsh))
    # trousers: olive cargo, muddy and torn at the knees
    mt = Mat('trousers'); lum, t = tex_lum(mt, s3.mhmat('diffuseTexture'))
    c = mt.img(recolor(s3.mhmat('diffuseTexture'), (0.2, 0.2, 0.1), 'sci_trousers_col')).outputs['Color']
    zz = pos(mt, 'Z'); knee = M_k = mt.math('MULTIPLY', ss(mt, 0.62, 0.55, zz), ss(mt, 0.38, 0.45, zz))
    mud = mt.math('MAXIMUM', mt.math('MULTIPLY', knee, ss(mt, 0.45, 0.7, noise(mt, 9.0, 6.0))), mt.math('MULTIPLY', ss(mt, 0.3, 0.12, zz), ss(mt, 0.35, 0.6, noise(mt, 11.0, 6.0))))
    c = mt.mix(mt.math('MULTIPLY', mud, 0.85), c, (0.09, 0.06, 0.035))
    tear = mt.math('MULTIPLY', knee, mt.math('MULTIPLY', ss(mt, 0.66, 0.7, noise(mt, 22.0, 4.0)), ss(mt, -0.02, -0.06, pos(mt, 'Y'))))
    c = mt.mix(tear, c, (0.012, 0.01, 0.008))
    c, _ = slime(mt, c, mt.math('MULTIPLY', ss(mt, 0.95, 0.85, zz), 0.8), 12.0, 0.74)
    mt.finish(c, 0.9, 0.0, normal_map(mt, s3.mhmat('normalmapTexture')))
    trous, wtr = part_obj('hi_trousers', 'suit3', trous_ids, mt.m); solidify(trous, 0.002); hi.append((trous, wtr))
    # coat
    coat, wco = part_obj('hi_coat', 'suit5', coat_ids, None)
    wco = lengthen_coat(coat, wco, Pw, bi, body, ragged=0.6, flare=0.0015)   # hangs nearly straight; shorter tatters
    open_coat(coat, under_bvh := bvh_of(np.concatenate([coords(body), coords(shirt), coords(trous)]), [list(p.vertices) for p in body.data.polygons] +
              [[v + len(body.data.vertices) for v in p.vertices] for p in shirt.data.polygons] +
              [[v + len(body.data.vertices) + len(shirt.data.vertices) for v in p.vertices] for p in trous.data.polygons]))
    coat_holes(coat, wco)
    mc = Mat('coat'); lum, t = tex_lum(mc, s5.mhmat('diffuseTexture'))
    base = mc.mix(K.attr(mc, 'skirt'), mc.img(recolor(s5.mhmat('diffuseTexture'), (0.74, 0.71, 0.62), 'sci_coat_col')).outputs['Color'], (0.66, 0.63, 0.55))
    zz = pos(mc, 'Z')
    age = mc.math('ADD', mc.math('MULTIPLY', ss(mc, 0.45, 0.75, noise(mc, 6.0, 6.0)), 0.55), mc.math('MULTIPLY', ss(mc, 0.85, 0.35, zz), 0.45))
    c = mc.mix(mc.math('MINIMUM', age, 0.85), base, (0.45, 0.38, 0.24))
    stain = mc.math('MULTIPLY', ss(mc, 0.52, 0.62, noise(mc, 3.5, 4.0, 0.5)), 0.75)   # big brown tea-and-chemical stains
    c = mc.mix(stain, c, (0.3, 0.22, 0.12))
    c = mc.mix(mc.math('MULTIPLY', ss(mc, 0.55, 0.8, noise(mc, 40.0, 8.0)), 0.5), c, (0.25, 0.22, 0.17))   # fine grime
    c = mc.mix(mc.math('MULTIPLY', K.attr(mc, 'cuff'), 0.8), c, (0.22, 0.19, 0.13))
    c = mc.mix(K.attr(mc, 'burn'), c, (0.03, 0.025, 0.02))
    sleeve = mc.math('MULTIPLY', ss(mc, 0.17, 0.21, mc.math('ABSOLUTE', pos(mc, 'X'))), ss(mc, 0.95, 1.05, zz))
    reg = mc.math('MAXIMUM', mc.math('MAXIMUM', ss(mc, 1.12, 1.22, zz), ss(mc, 0.7, 0.55, zz)), mc.math('MAXIMUM', K.attr(mc, 'cuff'), sleeve))
    c, sl = slime(mc, c, reg, 6.0, 0.585)
    mc.finish(c, mc.math('SUBTRACT', 0.82, mc.math('MULTIPLY', sl, 0.5)), 0.0, None)
    coat.data.materials.append(mc.m); solidify(coat, 0.003); hi.append((coat, wco))
    # patches: brown and tan squares with cross-stitched edges, on the trousers and his left shoulder
    pm = patch_mat()
    for obj, w, spots in ((trous, wtr, [((0.1, 0.0), 0.72, math.pi * 1.45, 0.07, 0.08), ((-0.1, 0.0), 0.5, math.pi * 1.6, 0.075, 0.07),
                                        ((0.1, 0.0), 0.37, math.pi * 0.05, 0.06, 0.07), ((-0.1, 0.0), 0.78, math.pi * 0.95, 0.07, 0.09),
                                        ((-0.1, 0.0), 0.36, math.pi * 1.35, 0.06, 0.06)]),
                          (coat, wco, [((0.2, 0.0), 1.44, math.pi * 1.85, 0.09, 0.08), ((0.22, 0.0), 1.32, math.pi * 0.15, 0.07, 0.06)])):
        for k_, (cxy, zc, th, hw, hh) in enumerate(spots):
            o = patch(obj, cxy, zc, th, hw, hh, pm, k_)
            if o: hi.append((o, near_w(coords(o))))
    # cargo pockets on the outer thighs, each with a flap
    cm = patch_mat('cargo', (0.2, 0.2, 0.095), (0.14, 0.14, 0.065), (0.1, 0.1, 0.05))
    for k_, (cx_, th) in enumerate(((0.1, 0.0), (-0.1, math.pi))):
        for part, zc, hh, lift, tone in (('pocket', 0.56, 0.085, 0.004, 0.0), ('flap', 0.635, 0.026, 0.008, 1.0)):
            o = patch(trous, (cx_, 0.0), zc, th, 0.072 if part == 'pocket' else 0.078, hh, cm, 10 + k_, lift, tone)
            if o: o.name = f'hi_cargo_{part}{k_}'; hi.append((o, near_w(coords(o))))
    # ---------------- gloves: long dark green rubber to mid-forearm, over the shirt cuff
    Q, fl, gidx = K.shell_from(Pw, [F[i] for i in gl], np.ones(len(gl), bool), 0.0, 0.0)
    zq = Q[:, 2]; Nn = np.zeros_like(Q)
    for f in fl:
        for i in range(1, len(f) - 1):
            a_, b_, c_ = Q[f[0]], Q[f[i]], Q[f[i + 1]]; n_ = np.cross(b_ - a_, c_ - a_); Nn[[f[0], f[i], f[i + 1]]] += n_
    Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)
    off = 0.0035 + 0.009 * sm(1.0, 1.06, zq) + 0.006 * sm(1.13, 1.17, zq)   # loose over the cuff, flared at the top
    gloves = make_mesh('hi_gloves', Q + Nn * off[:, None], fl); hi.append((gloves, W[gidx]))
    mg = Mat('gloves'); c = mg.mix(mg.math('MULTIPLY', ss(mg, 0.5, 0.7, noise(mg, 20.0, 5.0)), 0.5), (0.03, 0.075, 0.035), (0.07, 0.06, 0.04))
    c, _ = slime(mg, c, mg.value(0.5), 18.0, 0.7); mg.finish(c, 0.32); gloves.data.materials.append(mg.m); solidify(gloves, 0.0025)
    # ---------------- boots: dark CC0 boots re-dyed brown, muddy, wrapped in grimy bandages
    mb = Mat('boots'); lum, t = tex_lum(mb, PX['boots'].mhmat('diffuseTexture'))
    c = mb.img(recolor(PX['boots'].mhmat('diffuseTexture'), (0.24, 0.13, 0.05), 'sci_boots_col')).outputs['Color']; zz = pos(mb, 'Z')
    c = mb.mix(mb.math('MULTIPLY', ss(mb, 0.14, 0.03, zz), ss(mb, 0.35, 0.6, noise(mb, 14.0, 6.0))), c, (0.07, 0.05, 0.03))
    mb.finish(c, 0.72)
    px = PX['boots']; boots = make_mesh('hi_boots', PPw['boots'], px.F, loop_uv(px.VT, px.FT)); boots.data.materials.append(mb.m); hi.append((boots, WP['boots']))
    bz = coords(boots)[:, 2]; btop = np.percentile(bz, 99.0); log('boot top z %.3f' % btop)
    bb = bvh_of(PPw['boots'], px.F); wrap_m = Mat('wraps')
    tuck(trous, bb, btop, T)
    tv = len(PPw['boots']); bb = bvh_of(np.concatenate([PPw['boots'], coords(trous)]), px.F + [[v + tv for v in p.vertices] for p in trous.data.polygons])   # wraps go over the tuck
    c = wrap_m.mix(ss(wrap_m, 0.35, 0.68, noise(wrap_m, 26.0, 6.0)), (0.4, 0.35, 0.26), (0.16, 0.12, 0.07)); c = wrap_m.mix(wrap_m.math('MULTIPLY', ss(wrap_m, 0.17, 0.08, pos(wrap_m, 'Z')), 0.7), c, (0.1, 0.07, 0.04)); wrap_m.finish(c, 0.92)
    for s, sx in (('l', 1), ('r', -1)):
        ax = T[f'{s}-ankle']
        for z0, tilt, off in [(btop * fr, tl, of) for fr, tl, of in ((0.47, 0.012, 0.004), (0.63, -0.012, 0.004), (0.79, 0.01, 0.005), (0.95, -0.008, 0.011))]:
            zf = lambda th, z0=z0, tilt=tilt: z0 + tilt * math.sin(th)
            rows = [ring(bb, ax[0], ax[1] + 0.01, (lambda th, d=d, zf=zf: zf(th) + d), 48, off, 0.14) for d in (-0.014, 0.014)]
            o = band_mesh(f'hi_wrap_{s}{z0}', rows, wrap_m.m); solidify(o, 0.003); hi.append((o, near_w(coords(o))))
    # ---------------- belts, vials, pouches, flask
    tb = bvh_of(coords(trous), [list(p.vertices) for p in trous.data.polygons])
    tz = coords(trous)[:, 2]; top = np.percentile(tz, 99.5)
    cy = float(np.mean(coords(trous)[tz > top - 0.1][:, 1]))
    belt_m = Mat('belt'); c = belt_m.mix(ss(belt_m, 0.45, 0.7, noise(belt_m, 40.0, 6.0)), (0.17, 0.09, 0.04), (0.08, 0.045, 0.02)); belt_m.finish(c, 0.6)
    brass = Mat('brass'); brass.finish(brass.mix(brass.math('MULTIPLY', ss(brass, 0.45, 0.7, noise(brass, 60.0, 5.0)), 0.8), (0.55, 0.38, 0.12), (0.16, 0.13, 0.07)), 0.42, 1.0)
    belts = []
    for name, zf in (('hi_belt1', lambda th: top - 0.035), ('hi_belt2', lambda th: top - 0.085 - 0.045 * math.cos(th))):   # belt 2 hangs low on his left (+x)
        rows = [ring(tb, 0.0, cy, (lambda th, d=d, zf=zf: zf(th) + d), 72, 0.006 if name == 'hi_belt1' else 0.013) for d in (-0.019, 0.019)]
        o = band_mesh(name, rows, belt_m.m); solidify(o, 0.005); hi.append((o, rigid(len(rows[0]) * 2, 'pelvis'))); belts.append((o, rows, zf))
    # buckle on belt 1, vials on belt 2 (his front left), pouches on belt 1 (his right and back)
    bm = bmesh.new()
    r1 = belts[0][1]; mid = (r1[0] + r1[1]) / 2
    def on_belt(rows, i, out):
        m_ = (rows[0][i] + rows[1][i]) / 2; nx = m_ - np.array([0, cy, m_[2]]); nx[2] = 0; nx /= np.linalg.norm(nx); tng = np.cross([0, 0, 1], nx)
        return m_ + nx * out, Vector(tng), Vector((0, 0, 1)), Vector(nx)
    p_, a_, b_, n_ = on_belt(r1, 54, 0.006); box(bm, p_, (a_, b_, n_), (0.05, 0.045, 0.008))   # front (-y is theta 3pi/2 -> index 54 of 72)
    hb = mesh_from_bm('hi_buckle', bm, brass.m); hi.append((hb, rigid(len(hb.data.vertices), 'pelvis')))
    vial_m = Mat('vial'); vial_m.finish((0.42, 1.0, 0.08), 0.08)
    cork = Mat('cork').finish((0.32, 0.2, 0.1), 0.8)
    loop_bm, vial_bm, cork_bm = bmesh.new(), bmesh.new(), bmesh.new()
    r2 = belts[1][1]
    vial_m.link(vial_m.col, vial_m.bsdf.inputs['Emission Color']); vial_m.bsdf.inputs['Emission Strength'].default_value = 2.5
    for i in (56, 58, 60, 62, 64):   # across his front left, in the open coat
        p_, a_, b_, n_ = on_belt(r2, i, 0.02)
        cylinder(vial_bm, p_ + Vector((0, 0, 0.004)), (0, 0, 1), 0.0095, 0.072, 14)
        sphere(vial_bm, p_ + Vector((0, 0, -0.032)), 0.0095, seg=14, rings=8)
        cylinder(cork_bm, p_ + Vector((0, 0, 0.046)), (0, 0, 1), 0.0075, 0.014, 10)
        cylinder(loop_bm, p_ + Vector((0, 0, 0.0)), (0, 0, 1), 0.0125, 0.02, 14, caps=False)
    for nm_, bm_, mat in (('hi_vials', vial_bm, vial_m.m), ('hi_corks', cork_bm, cork.m), ('hi_loops', loop_bm, belt_m.m)):
        o = mesh_from_bm(nm_, bm_, mat); hi.append((o, rigid(len(o.data.vertices), 'pelvis')))
    pouch_bm, flap_bm, pbk = bmesh.new(), bmesh.new(), bmesh.new()
    for i in (50, 45, 40):   # his right front round to his right hip
        p_, a_, b_, n_ = on_belt(r1, i, 0.022)
        box(pouch_bm, p_ - Vector((0, 0, 0.022)), (a_, b_, n_), (0.056, 0.07, 0.035))
        box(flap_bm, p_ + Vector((0, 0, -0.002)) + n_ * 0.019, (a_, b_, n_), (0.061, 0.035, 0.006))
        box(pbk, p_ - Vector((0, 0, 0.016)) + n_ * 0.024, (a_, b_, n_), (0.016, 0.012, 0.004))
    for nm_, bm_, mat in (('hi_pouches', pouch_bm, belt_m.m), ('hi_flaps', flap_bm, belt_m.m), ('hi_pbuckles', pbk, brass.m)):
        o = mesh_from_bm(nm_, bm_, mat); bv = o.modifiers.new('bev', 'BEVEL'); bv.width = 0.004; bv.segments = 2
        hi.append((o, rigid(len(o.data.vertices), 'pelvis')))
    glass = Mat('glass').finish((0.75, 0.85, 0.8), 0.05); glass.bsdf.inputs['Transmission Weight'].default_value = 0.85
        # (no flask on the belt: his resting hand hangs beside the hip, so the bake would paint its glow onto the glove, and in
    # the game that arm holds the rifle. The showcase render puts the flask in his hand, as in the reference.)
    clear_coat(coat, [o for o, _ in hi if o.name.startswith(('hi_belt', 'hi_buckle', 'hi_vials', 'hi_corks', 'hi_loops', 'hi_pouches', 'hi_flaps', 'hi_pbuckles', 'hi_flask'))], cy)
    # ---------------- head: eyes, brows, goggles, necklace, hair
    ey = Mat('eyes'); t = ey.img(os.path.join(P_, 'eyes', 'materials', 'grey_eye.png')); ey.finish(K.eye_tone(ey, t.outputs['Color']), 0.08)
    px = PX['eyes']; fs = [i for i in range(len(px.F)) if not (px.VT[px.FT[i]][:, 0].mean() > 0.82 and px.VT[px.FT[i]][:, 1].mean() < 0.18)]
    o = make_mesh('hi_eyes', PPw['eyes'], [px.F[i] for i in fs], loop_uv(px.VT, [px.FT[i] for i in fs])); o.data.materials.append(ey.m); hi.append((o, WP['eyes']))
    px = PX['brows']; o = make_mesh('hi_brows', PPw['brows'], px.F, loop_uv(px.VT, px.FT)); o['tex'] = px.mhmat('diffuseTexture')
    import hairlib as HL_; HL_.snap_to(o, body)
    add_uv(o, 'skinUV', np.concatenate([(uvv[px.refs[f]] * px.wts[f][:, :, None]).sum(1) for f in [np.array(ff) for ff in px.F]]))
    set_attr(o, 'scalp', np.zeros(len(px.V))); set_attr(o, 'stubble', np.zeros(len(px.V)))
    bw = Mat('brows'); t = bw.img(px.mhmat('diffuseTexture')); sk2 = bw.img(os.path.join(P_, 'skins', 'old_caucasian_male', 'old_lightskinned_male_diffuse.png'), uv='skinUV')
    bw.finish(bw.mix(t.outputs['Alpha'], sk2.outputs['Color'], (0.62, 0.61, 0.58)), 0.7); o.data.materials.append(bw.m); hi.append((o, WP['brows']))
    hb_ = bvh_of(coords(body), [list(p.vertices) for p in body.data.polygons])
    gg = goggles(hb_, eye, brass.m)
    for o in gg: hi.append((o, rigid(len(o.data.vertices), 'head')))
    nk = necklace(bvh_of(np.concatenate([coords(body), coords(shirt)]), [list(p.vertices) for p in body.data.polygons] +
                         [[v + len(body.data.vertices) for v in p.vertices] for p in shirt.data.polygons]), T, brass.m)
    for o in nk: hi.append((o, near_w(coords(o))))
    obst = bvh_of(np.concatenate([coords(body), coords(shirt), coords(coat)]), [list(p.vertices) for p in body.data.polygons] +
                  [[v + len(body.data.vertices) for v in p.vertices] for p in shirt.data.polygons] +
                  [[v + len(body.data.vertices) + len(shirt.data.vertices) for v in p.vertices] for p in coat.data.polygons])
    hair, hmass = grow_hair(body, scalp, eye, obst)
    hi.append((hmass, rigid(len(hmass.data.vertices), 'head'))); hi.append((hair, rigid(len(hair.data.vertices), 'head')))
    log('high model: %d objects, %d faces' % (len(hi), sum(len(o.data.polygons) for o, _ in hi)))
    return hi, T

def patch_mat(name='patch', c0=(0.3, 0.17, 0.07), c1=(0.5, 0.38, 0.22), thread=(0.8, 0.74, 0.6)):
    M = Mat(name); uv = M.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0]; s = M.node('ShaderNodeSeparateXYZ'); M.link(uv, s.inputs[0])
    u, v = s.outputs['X'], s.outputs['Y']
    edge = M.math('MINIMUM', M.math('MINIMUM', u, M.math('SUBTRACT', 1.0, u)), M.math('MINIMUM', v, M.math('SUBTRACT', 1.0, v)))
    inband = band(M, edge, 0.035, 0.085)
    # cross stitches: an X every ~1/9 of the side
    fu = M.math('FRACT', M.math('MULTIPLY', M.math('ADD', u, v), 9.0)); fv = M.math('FRACT', M.math('MULTIPLY', M.math('SUBTRACT', u, v), 9.0))
    x = M.math('MAXIMUM', M.math('LESS_THAN', M.math('ABSOLUTE', M.math('SUBTRACT', fu, 0.5)), 0.09), M.math('LESS_THAN', M.math('ABSOLUTE', M.math('SUBTRACT', fv, 0.5)), 0.09))
    stitch = M.math('MULTIPLY', inband, x)
    tone = K.attr(M, 'tone')
    base = M.mix(tone, c0, c1)
    base = M.mix(M.math('MULTIPLY', ss(M, 0.4, 0.75, noise(M, 35.0, 6.0)), 0.6), base, (0.12, 0.08, 0.04))
    return M.finish(M.mix(stitch, base, thread), 0.9)

def patch(obj, cxy, zc, th, hw, hh, mat, k, lift=0.0045, tone=None):
    """a square patch sewn over `obj`: its faces inside the square (tangent plane at angle th round the axis cxy), lifted 2 mm"""
    P = coords(obj); faces = [list(p.vertices) for p in obj.data.polygons]
    d = np.array([math.cos(th), math.sin(th), 0.0]); c0 = np.array([cxy[0], cxy[1], zc])
    bvh = bvh_of(P, faces); hit, nor, _, _ = bvh.ray_cast(Vector(c0 + d * 0.5), Vector(-d), 0.6)
    if hit is None: return None
    t1 = np.cross([0, 0, 1], d); t1 /= np.linalg.norm(t1); t2 = np.array([0, 0, 1.0]); hp = np.array(hit)
    rel = P - hp; u = rel @ t1 / (2 * hw) + 0.5; v = rel @ t2 / (2 * hh) + 0.5; facing = (P - np.array([cxy[0], cxy[1], P[:, 2].mean()])) @ d > 0
    inside = (u > 0) & (u < 1) & (v > 0) & (v < 1) & facing & (np.abs(rel @ d) < 0.06)
    fs = [f for f in faces if inside[f].all()]
    if len(fs) < 2: return None
    idx = np.unique(np.concatenate([np.array(f) for f in fs])); rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx))
    N = np.zeros((len(P), 3));
    for f in fs:
        a, b, c = P[f[0]], P[f[1]], P[f[2]]; n = np.cross(b - a, c - a); N[f] += n
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    fl = [[int(rm[v]) for v in f] for f in fs]; Q = P[idx] + N[idx] * lift
    o = make_mesh(f'hi_patch_{obj.name}_{k}', Q, fl, np.concatenate([np.stack([u[f], v[f]], 1) for f in fs]))
    set_attr(o, 'tone', np.full(len(idx), float(k % 2) if tone is None else tone)); o.data.materials.append(mat.m); solidify(o, 0.0015)
    return o

def tuck(trous, boots, btop, T):
    """trouser legs bunched into the boot tops: the hems drawn in onto the boot shafts with a few bunching rolls, and what
    would cover the boot below its top cut away"""
    P = coords(trous); moved = 0
    for i, p in enumerate(P):
        if p[2] > btop + 0.07: continue
        ax = T['l-ankle'] if p[0] > 0 else T['r-ankle']; c = Vector((ax[0], ax[1] + 0.01, 0)); rad = Vector((p[0] - c.x, p[1] - c.y, 0))
        if rad.length < 1e-6: continue
        rad.normalize(); z = min(p[2], btop - 0.012)
        hit, nor, _, _ = boots.ray_cast(Vector((c.x, c.y, z)) + rad * 0.14, -rad, 0.14)
        if hit is None: continue
        f = float(sm(btop + 0.07, btop, p[2])); r_t = (Vector((hit.x, hit.y, 0)) - c).length + 0.005 + 0.004 * max(0.0, math.sin(p[2] * 260))
        r0 = math.hypot(p[0] - c.x, p[1] - c.y); r = r0 + (r_t - r0) * f
        P[i, 0], P[i, 1] = c.x + rad.x * r, c.y + rad.y * r; moved += 1
    trous.data.vertices.foreach_set('co', P.astype(F32).ravel()); trous.data.update()
    bm = bmesh.new(); bm.from_mesh(trous.data)
    gone = [f for f in bm.faces if all(v.co.z < btop - 0.02 for v in f.verts)]; bmesh.ops.delete(bm, geom=gone, context='FACES_ONLY')
    bm.to_mesh(trous.data); bm.free(); log('trousers tucked into the boots: %d vertices drawn in, %d faces cut' % (moved, len(gone)))

def lengthen_coat(coat, w, Pw, bi, body, z_end=0.40, ragged=True, flare=0.006):
    """casualsuit05's jacket grown into a lab coat: its hem extruded in rows down to below the knee, flaring a little and kept
    clear of the legs, the last rows torn into ragged strips (ragged: 0 a plain hem, 1 the lab coat's long tatters, between: shorter).
    Skirt vertices ride the hips, more the thigh on their side lower down."""
    bm = bmesh.new(); bm.from_mesh(coat.data)
    skirt = bm.verts.layers.float.new('skirt'); row = bm.verts.layers.int.new('row')   # before taking any vertex: new layers invalidate them
    bm.verts.ensure_lookup_table(); zmin = min(v.co.z for v in bm.verts)
    hem = [e for e in bm.edges if e.is_boundary and all(v.co.z < zmin + 0.07 for v in e.verts)]
    hv = {v for e in hem for v in e.verts}; cy = float(np.mean([v.co.y for v in hv]))
    legs = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    R = 22
    bmesh.ops.subdivide_edges(bm, edges=hem, cuts=2)   # finer round the hem, for folds
    hem = [e for e in bm.edges if e.is_boundary and all(v.co.z < zmin + 0.07 for v in e.verts)]; cur = hem
    newverts = []
    for r in range(1, R + 1):
        g = bmesh.ops.extrude_edge_only(bm, edges=cur)
        nv = [x for x in g['geom'] if isinstance(x, bmesh.types.BMVert)]
        for v in nv:
            radial = Vector((v.co.x, v.co.y - cy, 0)); rl = radial.length; radial = radial / max(rl, 1e-6)
            zt = v.co.z - (v.co.z - z_end) / (R - r + 1)
            th = math.atan2(v.co.y - cy, v.co.x); fold = 0.011 * (r / R) * math.sin(th * 15 + 0.8 * math.sin(th * 4))   # hanging folds deepen down the skirt
            co = Vector((v.co.x, v.co.y, zt)) + radial * (flare + fold / (R - r + 1))
            loc, nor, _, dist = legs.find_nearest(co)
            if loc is not None and dist < 0.045: co = co + radial * (0.045 - dist)
            v.co = co; v[skirt] = 1.0; v[row] = r; newverts.append(v)
        cur = [x for x in g['geom'] if isinstance(x, bmesh.types.BMEdge) and all(vv in nv for vv in x.verts)]
    # ragged hem: the last rows vary in length and split into strips
    for v in (newverts if ragged else []):
        th = math.atan2(v.co.y - cy, v.co.x)
        if v[row] >= R - 3: v.co.z += float(ragged) * (0.035 * math.sin(th * 23.0 + 1.3) + 0.025 * math.sin(th * 51.0) + (0.02 if v[row] == R else 0.0) * math.sin(th * 9))
    kill = []
    for f in bm.faces:
        if ragged and all(v[row] >= R - max(2, round(5 * float(ragged))) for v in f.verts):
            th = math.atan2(f.calc_center_median().y - cy, f.calc_center_median().x)
            if (int((th + math.pi) * 15) * 2654435761) % 7 < 2: kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context='FACES_ONLY')
    bm.verts.ensure_lookup_table()
    # skin weights for the new vertices
    n0 = len(w); P = np.array([v.co[:] for v in bm.verts]); S = np.array([v[skirt] for v in bm.verts])
    wn = np.zeros((len(bm.verts), len(BN)), F32); wn[:n0] = w[:n0] if len(w) >= n0 else w
    for i, v in enumerate(bm.verts):
        if S[i] > 0 or i >= n0:   # the skirt, and the hem's subdivision vertices
            a = 0.75 * float(sm(0.98, 0.5, v.co.z)); side = float(sm(-0.05, 0.05, v.co.x))
            wn[i] = 0; wn[i, BN.index('pelvis')] = 1 - a; wn[i, BN.index('lthigh')] = a * side; wn[i, BN.index('rthigh')] = a * (1 - side)
    # cuffs: the sleeve ends (for grime)
    cuff = np.zeros(len(bm.verts))
    for e in bm.edges:
        if e.is_boundary and all(abs(v.co.x) > 0.16 and v.co.z > 0.9 and v.co.z < 1.15 for v in e.verts):
            for v in e.verts: cuff[v.index] = 1
    bm.to_mesh(coat.data); bm.free()
    P = coords(coat); cu = np.zeros(len(P))
    for i in np.nonzero(cuff)[0]: cu = np.maximum(cu, sm(0.06, 0.0, np.linalg.norm(P - P[i], axis=1)))
    set_attr(coat, 'cuff', cu); set_attr(coat, 'skirt', np.array([S[i] if i < len(S) else 0 for i in range(len(P))]))
    log('coat: hem %d edges, grown to z %.2f, %d faces; skirt verts %d' % (len(hem), z_end, len(coat.data.polygons), int(S.sum())))
    return wn

def open_coat(coat, under):
    """the coat hangs open, as in the reference: cut down the front below the collar and swing both fronts out to the hips,
    standing a little off whatever is underneath"""
    bm = bmesh.new(); bm.from_mesh(coat.data)
    P = np.array([v.co[:] for v in bm.verts]); cy = float(np.median(P[:, 1]))
    cut = [f for f in bm.faces if (lambda c: c.y < cy - 0.04 and abs(c.x) < 0.012 and c.z < 1.40)(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=cut, context='FACES_ONLY')
    for v in bm.verts:
        c = v.co
        if c.y < cy and c.z < 1.44:
            k = float(sm(1.44, 1.12, c.z)) * float(sm(0.24, 0.03, abs(c.x)))
            c.x += math.copysign(0.085 * k, c.x); c.y -= 0.012 * k
            loc, nor, _, d = under.find_nearest(c, 0.1)
            if loc is not None and (c - loc).dot(nor) < 0.008: v.co = loc + nor * 0.008
    bm.to_mesh(coat.data); bm.free()
    log('coat: opened (%d faces cut)' % len(cut))

def clear_coat(coat, gear, cy):
    """push the coat out over the belt kit where they meet"""
    Q, F = [], []
    for o in gear:
        n0 = sum(len(x) for x in Q); Q.append(coords(o)); F += [[v + n0 for v in p.vertices] for p in o.data.polygons]
    bv = bvh_of(np.concatenate(Q), F); P = coords(coat); moved = 0
    for i, p in enumerate(P):
        loc, nor, _, d = bv.find_nearest(Vector(p), 0.03)
        if loc is None: continue
        rad = Vector((p[0], p[1] - cy, 0)).normalized(); inside = (Vector(p) - loc).dot(nor) < 0
        if inside or d < 0.01: P[i] = np.array(loc + rad * 0.01); moved += 1
    coat.data.vertices.foreach_set('co', P.astype(F32).ravel()); coat.data.update(); log('coat: %d vertices pushed clear of the belt kit' % moved)

def coat_holes(coat, w):
    """a few burn holes (faces removed) with charred rims"""
    P = coords(coat); sk = np.empty(len(P), F32); coat.data.attributes['skirt'].data.foreach_get('value', sk); rs = np.random.RandomState(3); my = np.median(P[:, 1])
    pools = [(np.nonzero((sk > 0.5) & (P[:, 2] > 0.55) & (P[:, 2] < 0.85))[0], 3), (np.nonzero((np.abs(P[:, 0]) > 0.21) & (P[:, 2] > 1.02) & (P[:, 2] < 1.25))[0], 1),
             (np.nonzero((sk < 0.5) & (P[:, 2] > 1.0) & (P[:, 2] < 1.3) & (P[:, 1] < my))[0], 1)]
    centres = [P[rs.choice(pl)] for pl, n in pools for _ in range(n) if len(pl)]
    r = 0.03; d = np.min([np.linalg.norm(P - c, axis=1) for c in centres], 0)
    bm = bmesh.new(); bm.from_mesh(coat.data); bm.verts.ensure_lookup_table()
    gone = [f for f in bm.faces if all(d[v.index] < r for v in f.verts)]
    bmesh.ops.delete(bm, geom=gone, context='FACES_ONLY'); bm.to_mesh(coat.data); bm.free()
    set_attr(coat, 'burn', sm(r + 0.02, r, d))
    log('coat: %d faces burnt through' % len(gone))

def flask(name, c, liquid, glass):
    """round-bottom flask: glowing liquid filling the lower half of the bulb, a glass upper half and neck"""
    bm = bmesh.new(); r = 0.045
    vs = sphere(bm, c, r * 0.97, seg=20, rings=12)
    bmesh.ops.delete(bm, geom=[v for v in vs if v.co.z > c[2] + 0.004], context='VERTS')
    # top of the liquid
    edge = [e for e in bm.edges if e.is_boundary]; bmesh.ops.holes_fill(bm, edges=edge)
    o1 = mesh_from_bm(name + '_liquid', bm, liquid)
    bm = bmesh.new(); vs = sphere(bm, c, r, seg=20, rings=12)
    bmesh.ops.delete(bm, geom=[v for v in vs if v.co.z < c[2] + 0.002 or v.co.z > c[2] + r * 0.93], context='VERTS')
    cylinder(bm, Vector(c) + Vector((0, 0, r + 0.035)), (0, 0, 1), 0.013, 0.075, 14, caps=False)
    cylinder(bm, Vector(c) + Vector((0, 0, r + 0.074)), (0, 0, 1), 0.017, 0.006, 14)
    o2 = mesh_from_bm(name + '_glass', bm, glass)
    bpy.ops.object.select_all(action='DESELECT'); o1.select_set(True); o2.select_set(True); bpy.context.view_layer.objects.active = o1; bpy.ops.object.join()
    o1.name = name; return o1

def goggles(bvh, eye, brass):
    """brass goggles with green lenses, pushed up on the forehead; a leather strap round the head"""
    lens = Mat('lens').finish((0.05, 0.3, 0.12), 0.05, 0.2)
    strap = Mat('strap'); strap.finish(strap.mix(ss(strap, 0.45, 0.7, noise(strap, 45.0, 5.0)), (0.11, 0.065, 0.035), (0.05, 0.03, 0.018)), 0.7)
    zc = eye[2] + 0.05; cups = bmesh.new(); glassb = bmesh.new(); outs = []
    centres = []
    for sx in (1, -1):
        o = Vector((sx * 0.034, -0.3, zc)); hit, nor, _, _ = bvh.ray_cast(o, Vector((0, 1, 0)), 0.5)
        if hit is None: hit, nor = Vector((sx * 0.034, eye[1] - 0.09, zc)), Vector((0, -1, 0.3)).normalized()
        n = (nor + Vector((0, 0, 0.35))).normalized(); c = hit + n * 0.012; centres.append((c, n))
        cylinder(cups, c, n, 0.022, 0.02, 24)
        cylinder(cups, c + n * 0.011, n, 0.0245, 0.005, 24)   # rim
        cylinder(glassb, c + n * 0.0125, n, 0.0185, 0.002, 24)
    cylinder(cups, (centres[0][0] + centres[1][0]) / 2, (centres[0][0] - centres[1][0]).normalized(), 0.004, 0.025, 8)
    outs.append(mesh_from_bm('hi_goggles', cups, brass)); outs.append(mesh_from_bm('hi_lenses', glassb, lens.m))
    rows = [ring(bvh, 0.0, eye[1] + 0.03, (lambda th, d=d: zc + d + 0.012 * math.sin(th)), 64, 0.006) for d in (-0.008, 0.008)]
    st = band_mesh('hi_strap', rows, strap.m); solidify(st, 0.003); outs.append(st)
    return outs

def necklace(bvh, T, brass):
    cord = Mat('cord').finish((0.12, 0.09, 0.06), 0.8)
    zn = T['neck'][2] - 0.045; pts = []
    for i in range(49):
        th = 2 * math.pi * i / 48; front = max(0.0, -math.sin(th)); z = zn - 0.13 * front ** 3
        o = Vector((0.0, T['neck'][1] + 0.01, z)); d = Vector((math.cos(th), math.sin(th), 0))
        hit, nor, _, _ = bvh.ray_cast(o + d * 0.4, -d, 0.5)
        pts.append((hit + nor * 0.004) if hit is not None else o + d * 0.07)
    bm = bmesh.new(); tube(bm, pts, 0.0016, 0.0016, 5, cap=False); c1 = mesh_from_bm('hi_cord', bm, cord.m)
    low = min(pts, key=lambda p: p.z); bm = bmesh.new(); cylinder(bm, low + Vector((0, -0.006, -0.012)), (0, -1, 0), 0.011, 0.004, 16)
    return [c1, mesh_from_bm('hi_pendant', bm, brass)]

def grow_hair(body, scalp, eye, obstacles):
    """wild frizzy shoulder-length hair: ~400 guide clumps from the scalp, each with crimped child strands that fan out toward
    the tips, sweeping up and back off the forehead, out and down to the shoulders at the sides and back, kept off the face
    and out of the head, collar and coat. Also returns a solid hair volume (the strands remeshed): the dense under-layer in
    renders and the game's hair, which the strands are baked onto."""
    P = coords(body); N = np.zeros_like(P)
    for p in body.data.polygons:
        f = list(p.vertices); N[f] += np.array(p.normal)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    hc = Vector(eye) + Vector((0, 0.035, 0.01))
    def collide(q, gap=0.004):
        rel = q - hc
        if rel.y < 0.0 and abs(rel.x) < 0.095 and -0.16 < rel.z < 0.05:   # the face stays clear: round the side, back to the ears
            q = Vector((hc.x + math.copysign(max(abs(rel.x), 0.085), rel.x if abs(rel.x) > 1e-4 else RNG.uniform(-1, 1)), hc.y, q.z))
        loc, nor, _, d = obstacles.find_nearest(q, 0.05)
        if loc is not None and (q - loc).dot(nor) < gap: q = loc + nor * gap
        return q
    roots = np.nonzero(scalp > 0.6)[0]; pick = RNG.choice(roots, 400, replace=False)
    bm = bmesh.new(); L_hv = bm.verts.layers.float.new('hv'); L_t = bm.verts.layers.float.new('t')
    mass = bmesh.new(); guides = []
    for i in pick:
        rel = Vector(P[i]) - hc; n = Vector(N[i])
        front = float(sm(0.0, -0.06, rel.y)); back = float(sm(0.0, 0.07, rel.y)); side = float(sm(0.035, 0.07, abs(rel.x))); top = float(sm(0.05, 0.1, rel.z))
        L = RNG.uniform(0.85, 1.15) * (0.1 + 0.07 * side + 0.2 * back * (1 - 0.6 * top) + 0.03 * top)
        grav = 0.05 + 0.16 * max(side, back) * (1 - 0.7 * top)
        d = (n + front * Vector((0, 0.8, 0.6)) + Vector(RNG.normal(0, 0.25, 3))).normalized()
        pts = [Vector(P[i]) - n * 0.002]; seg = 12
        for s in range(seg):
            d = (d + Vector((0, 0, -grav)) + Vector(RNG.normal(0, 0.12, 3))).normalized()
            pts.append(collide(pts[-1] + d * L / seg))
        guides.append(pts)
        near = float(sm(0.03, -0.01, rel.y)) * float(sm(0.13, 0.09, abs(rel.x)))   # beside the face: a slimmer volume, off the cheek
        tube(mass, pts, 0.017 * (1 - 0.5 * near), 0.008 * (1 - 0.5 * near), 6)   # about as wide as the strands fan out
        for c in range(22):
            fly = RNG.uniform() < 0.12
            o0 = Vector(RNG.normal(0, 0.004, 3)); u = Vector(RNG.normal(0, 1, 3)).normalized(); lk = RNG.uniform(0.65, 1.05)
            fz = Vector((0, 0, 0)); q = []
            for j, gp in enumerate(pts):
                t = j / seg
                if t > lk: break
                fz = fz + Vector(RNG.normal(0, 0.006 if fly else 0.0032, 3)) * min(1.0, t * 3)
                q.append(collide(gp + o0 * (1 - t) + u * ((0.004 + (0.05 if fly else 0.022) * t ** 1.2)) + fz, 0.003))
            if len(q) < 3: continue
            vs = tube(bm, q, RNG.uniform(0.00045, 0.0008), 0.0002, 3); hv = RNG.uniform()
            for k, v in enumerate(vs): v[L_hv] = hv; v[L_t] = min(1.0, (k // 3) / (len(q) - 1))
    # the game's hair cards follow the guides, plus flyaways that wander off them (hairlib)
    fly = []
    for gi in RNG.choice(len(guides), 220, replace=False):
        pts = guides[gi]; u = Vector(RNG.normal(0, 1, 3)).normalized(); fz = Vector((0, 0, 0)); q = []
        for j, gp in enumerate(pts):
            t = j / (len(pts) - 1); fz = fz + Vector(RNG.normal(0, 0.006, 3)) * min(1.0, t * 3)
            q.append(collide(gp + u * (0.006 + 0.045 * t ** 1.2) + fz, 0.004))
        fly.append(q)
    global CARD_PATHS, HAIR_CENTRE
    CARD_PATHS = [list(p) for p in guides] + fly; HAIR_CENTRE = Vector(hc)
    o = mesh_from_bm('hi_hair', bm, None)
    M = Mat('hair'); a = K.attr(M, 'hv'); t = K.attr(M, 't')
    col = M.mix(a, (0.8, 0.79, 0.76), (0.47, 0.46, 0.43))
    col = M.mix(M.math('MULTIPLY', ss(M, 0.45, 0.0, t), 0.7), col, (0.27, 0.26, 0.24))   # darker at the roots
    M.finish(col, 0.42); o.data.materials.append(M.m)
    # the volume: guide tubes remeshed into one smooth mass, decimated, pulled in a little under the strands
    mo = mesh_from_bm('hair_mass_src', mass, None)
    r = mo.modifiers.new('rm', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = 0.011   # coarse and well smoothed, so the game
    s_ = mo.modifiers.new('sm', 'SMOOTH'); s_.factor = 0.9; s_.iterations = 20         # mesh can keep its shape and bake clean
    dm = mo.modifiers.new('dec', 'DECIMATE'); dm.ratio = 0.25
    hm = K.applied_copy(mo); bpy.data.objects.remove(mo); hm.name = 'hi_hairmass'
    hm.visible_camera = False   # in renders it only shades the strands; the game's hair is this volume with the strands baked on
    hm.data.polygons.foreach_set('use_smooth', np.ones(len(hm.data.polygons), bool))
    Ph = coords(hm); Nh = np.zeros_like(Ph)
    for p in hm.data.polygons: Nh[list(p.vertices)] += np.array(p.normal)
    Nh /= np.maximum(np.linalg.norm(Nh, axis=1, keepdims=True), 1e-9); hm.data.vertices.foreach_set('co', (Ph - Nh * 0.007).ravel()); hm.data.update()
    # the game's hair: streaks that run outward from the head (noise of the direction from its centre), as colour and bump
    Mm = Mat('hairmass'); d_ = Mm.node('ShaderNodeVectorMath', operation='SUBTRACT'); Mm.link(Mm.node('ShaderNodeTexCoord').outputs['Object'], d_.inputs[0])
    d_.inputs[1].default_value = tuple(hc); nv = Mm.node('ShaderNodeVectorMath', operation='NORMALIZE'); Mm.link(d_.outputs[0], nv.inputs[0])
    n1 = Mm.node('ShaderNodeTexNoise', i_Scale=90.0, i_Detail=4.0, i_Roughness=0.6); Mm.link(nv.outputs[0], n1.inputs['Vector'])
    n2 = Mm.node('ShaderNodeTexNoise', i_Scale=22.0, i_Detail=2.0); Mm.link(nv.outputs[0], n2.inputs['Vector'])
    st = ss(Mm, 0.35, 0.68, n1.outputs['Fac']); col = Mm.mix(st, (0.22, 0.21, 0.195), (0.5, 0.49, 0.46))   # the core under the cards:
    col = Mm.mix(Mm.math('MULTIPLY', ss(Mm, 0.45, 0.7, n2.outputs['Fac']), 0.45), col, (0.4, 0.38, 0.35))       # darker, depth between them
    bp = Mm.node('ShaderNodeBump', i_Strength=0.6, i_Distance=0.003); Mm.link(st, bp.inputs['Height'])
    Mm.finish(col, 0.55, 0.0, bp.outputs['Normal']); hm.data.materials.append(Mm.m)
    log('hair: %d guides, %d strand faces; volume %d faces' % (len(guides), len(o.data.polygons), len(hm.data.polygons)))
    return o, hm

def render_showcase(prefix, hi):
    """the reference pose: flask in his left hand instead of on the belt"""
    for o, _ in hi:
        if o.name == 'hi_flask': o.hide_render = True
    T = TJ; vial = bpy.data.materials['vial']; glass = bpy.data.materials['glass']
    hand = T['l-hand'] + np.array([0.0, -0.01, -0.105])
    fo = flask('show_flask', hand + np.array([0, 0, -0.06]), vial, glass)
    for o, _ in hi:
        if o.name in K.arg('--hide', '').split(','): o.hide_render = True
    out = K.render(prefix, tuple(K.arg('--views', 'body,back,face,face34,torso,legs').split(',')))
    bpy.data.objects.remove(fo)
    for o, _ in hi: o.hide_render = False
    return out

CARD_PATHS, HAIR_CENTRE = [], None
def hair_cards():
    import hairlib as HL
    atlas = HL.strand_atlas(os.path.join(OUT, 'sci_hair_cards.png'), (0.2, 0.19, 0.175), (0.82, 0.81, 0.77), wave=(2.5, 3.0), frizz=0.45,
                            spread=0.5, short=0.3, strands=120, seed=11)
    o = HL.card_mesh('cards_sci', CARD_PATHS, HAIR_CENTRE, atlas, width=(0.042, 0.036), roll=0.5, seed=5)
    # card edges reach past their guides: keep the face and the front of the neck clear, as the guides are
    P = coords(o); hc = np.array(HAIR_CENTRE); r = P - hc
    face = (r[:, 1] < 0.0) & (r[:, 2] > -0.16) & (r[:, 2] < 0.05); neck = (r[:, 1] < 0.02) & (r[:, 2] <= -0.16) & (r[:, 2] > -0.32)
    lim = np.where(face, 0.088, np.where(neck, 0.075, 0.0))
    sx = np.where(np.abs(r[:, 0]) > 1e-4, np.sign(r[:, 0]), 1.0)
    P[:, 0] = np.where(np.abs(r[:, 0]) < lim, hc[0] + sx * lim, P[:, 0]); o.data.vertices.foreach_set('co', P.ravel()); o.data.update()
    return [o, HL.brow_cards(atlas, n=170, width=(0.005, 0.002))]

def main():
    global TJ
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    hi, TJ = build_high(); K.cloth_folds(TJ)
    if K.arg('--game', ''):   # preview the game's hair: the darker core and the cards
        bpy.data.objects['hi_hair'].hide_render = True; bpy.data.objects['hi_hairmass'].visible_camera = True; hair_cards()
    if STAGE == 'look':
        log('rendered', render_showcase(os.path.join(OUT, 'sci_look'), hi)); return
    log('rendered', render_showcase(os.path.join(OUT, 'sci_high'), hi))
    bpy.data.objects['hi_hairmass'].visible_camera = True
    def hair_detail(P, hx):   # the mane round the head: enough triangles that the bake rays reach the volume (no facets)
        q = (P - hx - np.array((0, 0.04, -0.03))) / np.array((0.2, 0.19, 0.24)); return 0.8 * np.clip((1.15 - np.sqrt((q ** 2).sum(1))) / 0.3, 0, 1)
    low = K.game_mesh([x for x in hi if x[0].name != 'hi_hair'], TJ, int(K.arg('--tris', 50000)), hair_detail,
                      [lambda hx: ((-0.24, hx[1] - 0.12, hx[2] - 0.3), (0.24, hx[1] + 0.26, hx[2] + 0.2))], angle=float(K.arg('--angle', 78)))   # wider: the mane and tatters split into specks at 62
    maps = K.bake_all(low, [o for o, _ in hi if o.name != 'hi_hair'],   # fine strands bake as specks: the volume's own streaks instead
                        int(K.arg('--size', 2048)), int(K.arg('--samples', 16)), glow=('vial',))
    K.finish(low, maps, hi, cards=hair_cards())
    log('rendered', K.render(os.path.join(OUT, TAG + '_mh'), ('body', 'back', 'face', 'face34')))

if __name__ == '__main__':   # make_mara_mh.py imports this file for its helpers
    main()
