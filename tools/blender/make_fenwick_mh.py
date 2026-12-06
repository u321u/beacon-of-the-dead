"""Old Fenwick (survivor slot 2, red), the bosun who stayed too long in the marsh, rebuilt on the CC0 MakeHuman body: half man,
half swamp. An old man with grey-green algae-mottled skin and a barnacle cluster at his temple; a big matted white beard gone
green toward the tips with weed through it, white hair straggling from under a rotted red watch cap (rot stains, a rolled cuff,
weed hanging from it, a reed with a cattail stuck in it); a navy pea coat to mid-thigh with a ragged hem, brass buttons gone
green (one lost), moss on the shoulders, barnacles on a shoulder and a sleeve, soaked dark below a tide line and caked in mud;
a dull shirt, mud-caked trousers tucked into muddy boots.
    blender -b --factory-startup --python tools/blender/make_fenwick_mh.py -- [--stage look|full] [--out <dir>] [--views ...] [--hide a,b]
Uses make_hank_mh.py's pipeline and the garment helpers of make_scientist.py and make_mara_mh.py."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, kdtree
import mhlib as H
import make_hank_mh as K
import make_scientist as S
import make_mara_mh as MR
from make_hank_mh import Mat, make_mesh, loop_uv, add_uv, coords, BN, F32, log
from make_scientist import sm, bvh_of, mesh_from_bm, solidify, set_attr, noise, ss, pos, recolor, normal_map, tube, cylinder, sphere
from make_mara_mh import joined_bvh, grid_mesh, vnormals

TAG = 'survivor_2'
K.TAG = TAG; K.GLB = os.path.join(K.ROOT, 'public', 'models', 'characters', f'{TAG}.glb')
OUT = K.OUT = S.OUT = MR.OUT = os.path.abspath(K.arg('--out', os.path.join(K.ROOT, 'tools', 'blender', 'survivors')))
STAGE = K.arg('--stage', 'full')
HEIGHT = 1.74
P_ = H.PACK
RNG = np.random.RandomState(23)
HOLE = 2.0   # rot holes off: cut along the knit's quads they show stair-step edges; the rot is in the colour
NAVY = (0.028, 0.038, 0.075)

def wnoise(P, freq, seed, n=5):
    """0..1 smooth 3D noise from summed random plane waves (for masks computed in Python)"""
    r = np.random.RandomState(seed); v = np.zeros(len(P))
    for k in range(n):
        d = r.normal(0, 1, 3); d /= np.linalg.norm(d); f = freq * (1.6 ** k); v += np.sin(P @ d * f + r.uniform(0, 6.28)) / (1.6 ** k)
    return np.clip(0.5 + 0.5 * v / 1.6, 0, 1)

def stretched_noise(M, sxyz, scale, detail=4.0):
    tc = M.node('ShaderNodeTexCoord'); vm = M.node('ShaderNodeVectorMath', operation='MULTIPLY'); M.link(tc.outputs['Object'], vm.inputs[0])
    vm.inputs[1].default_value = sxyz
    n = M.node('ShaderNodeTexNoise', i_Scale=scale, i_Detail=detail, i_Roughness=0.6); M.link(vm.outputs[0], n.inputs['Vector']); return n.outputs['Fac']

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

def barnacle(bm, c, n, r, h):
    """one acorn barnacle: a ridged cone with an open crater on top"""
    n = Vector(n).normalized(); a = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized(); b = n.cross(a)
    seg = 9; rings = []
    for rr, hh in ((r, -0.001), (r * 0.98, h * 0.35), (r * 0.52, h), (r * 0.36, h * 0.82), (r * 0.2, h * 0.45)):
        rings.append([bm.verts.new(c + n * hh + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * rr * (1 + 0.12 * math.sin(k * 2.7 + r * 900)))
                      for k in range(seg)])
    for i in range(len(rings) - 1):
        for k in range(seg): bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
    ctr = bm.verts.new(c + n * h * 0.4)
    for k in range(seg): bm.faces.new((rings[-1][k], rings[-1][(k + 1) % seg], ctr))

def barnacle_cluster(bm, bvh, c, count, spread, rmax):
    for _ in range(count):
        q = Vector(c) + Vector(RNG.normal(0, spread, 3)); loc, nor, _, _ = bvh.find_nearest(q, 0.1)
        if loc is None: continue
        r = RNG.uniform(0.45, 1.0) * rmax; barnacle(bm, loc - nor * 0.0005, nor, r, r * RNG.uniform(0.8, 1.3))

def grow_clumps(roots, P, N, guide, collide, child, spread, rr=(0.0005, 0.0009), mass_r=(0.012, 0.006), matted=0.6, mass_from=3):
    """strands in locks: each guide path from guide(i) gets `child` strands that fan out from the root and (matted) gather
    again toward the tip. Returns the strand bmesh (with per-vertex hv, t) and a bmesh of fat guide tubes for the volume."""
    bm = bmesh.new(); L_hv = bm.verts.layers.float.new('hv'); L_t = bm.verts.layers.float.new('t'); mass = bmesh.new(); paths = []
    for i in roots:
        pts = guide(i)
        if len(pts) < 3: continue
        paths.append(pts); m = len(pts) - 1
        if len(pts) > mass_from + 2: tube(mass, pts[mass_from:], mass_r[0], mass_r[1], 6)   # the volume starts below the roots: no slab edge
        for c in range(child):
            o0 = Vector(RNG.normal(0, spread * 0.35, 3)); u = Vector(RNG.normal(0, 1, 3)).normalized(); lk = RNG.uniform(0.7, 1.0); fz = Vector((0, 0, 0)); q = []
            for j, gp in enumerate(pts):
                t = j / m
                if t > lk: break
                fz = fz + Vector(RNG.normal(0, 0.0016, 3)) * min(1.0, t * 3) + Vector((math.sin(t * 19 + c), math.cos(t * 17 + c * 1.3), 0)) * 0.0006
                fan = spread * (math.sin(math.pi * min(1.0, t)) * matted + t * (1 - matted))
                q.append(collide(gp + o0 * (1 - t) + u * fan + fz, 0.002))
            if len(q) < 3: continue
            vs = tube(bm, q, RNG.uniform(*rr), 0.00018, 3); hv = RNG.uniform()
            for k, v in enumerate(vs): v[L_hv] = hv; v[L_t] = min(1.0, (k // 3) / (len(q) - 1))
    return bm, mass, paths

def volume(name, mass, voxel=0.008):
    mo = mesh_from_bm(name + '_src', mass, None)
    r = mo.modifiers.new('rm', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel
    s_ = mo.modifiers.new('sm', 'SMOOTH'); s_.factor = 0.7; s_.iterations = 6
    dm = mo.modifiers.new('dec', 'DECIMATE'); dm.ratio = 0.3
    hm = K.applied_copy(mo); bpy.data.objects.remove(mo); hm.name = name; hm.visible_camera = False
    hm.data.polygons.foreach_set('use_smooth', np.ones(len(hm.data.polygons), bool)); return hm

def ribbon(bm, pts, w0, w1, out_c):
    """a flat weed blade along pts, its face turned toward out_c's outside"""
    pts = [Vector(p) for p in pts]; prev = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); o = (p - Vector(out_c)); o -= t * o.dot(t)
        s = t.cross(o.normalized() if o.length > 1e-6 else Vector((1, 0, 0))).normalized()
        w = w0 + (w1 - w0) * i / (len(pts) - 1); cur = (bm.verts.new(p - s * w), bm.verts.new(p + s * w))
        if prev: bm.faces.new((prev[0], prev[1], cur[1], cur[0]))
        prev = cur

# ------------------------------------------------------------------ the build
def build_high():
    V, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(V, {'caucasian': 1.0}, {'old': 0.92, 'young': 0.08}, {'averagemuscle': 0.6, 'minmuscle': 0.4}, {'averageweight': 0.55, 'maxweight': 0.45})
    groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    fb = [i for i, g in enumerate(G) if g == 'body']; bi = np.unique(np.concatenate([np.array(F[i]) for i in fb]))
    P0 = H.to_blender(M); z0 = P0[bi, 2].min(); k = HEIGHT / (P0[bi, 2].max() - z0)
    def conv(X): Q = H.to_blender(X); Q[:, 2] -= z0; return Q * k
    P = conv(M); J = H.joints(P, groups)
    PX = {n: H.Proxy(os.path.join(P_, *rel)) for n, rel in {
        'suit3': ('clothes', 'male_casualsuit03', 'male_casualsuit03.mhclo'), 'suit5': ('clothes', 'male_casualsuit05', 'male_casualsuit05.mhclo'),
        'boots': ('clothes', 'shoes03', 'shoes03.mhclo'), 'eyes': ('eyes', 'high-poly', 'high-poly.mhclo'),
        'brows': ('eyebrows', 'eyebrow010', 'eyebrow010.mhclo'), 'lashes': ('eyelashes', 'eyelashes01', 'eyelashes01.mhclo')}.items()}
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
    kdb = kdtree.KDTree(len(bi))
    for i in bi: kdb.insert(Pw[i], int(i))
    kdb.balance()
    def near_w(Q): return np.array([W[kdb.find(q)[1]] for q in Q], F32)
    def rigid(n, bone): w = np.zeros((n, len(BN)), F32); w[:, BN.index(bone)] = 1; return w
    hi = []; eye = (T['l-eye'] + T['r-eye']) / 2; hc = Vector(eye) + Vector((0, 0.035, 0.012))
    uvv = np.zeros((len(P), 2))
    for f, t in zip(F, FT): uvv[f] = VT[t]
    skin_png = os.path.join(P_, 'skins', 'old_caucasian_male', 'old_lightskinned_male_diffuse2.png')
    if not os.path.exists(skin_png):
        d_ = os.path.join(P_, 'skins', 'old_caucasian_male'); skin_png = os.path.join(d_, sorted(f for f in os.listdir(d_) if f.endswith('.png'))[0])

    # ---------------- body: head, neck, hands
    dele = PX['suit3'].delete | PX['suit5'].delete | PX['boots'].delete
    keep = [i for i in fb if not any(v in dele for v in F[i])]
    idx = np.unique(np.concatenate([np.array(F[i]) for i in keep])); rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx))
    body = make_mesh('hi_body', Pw[idx], [[int(rm[v]) for v in F[i]] for i in keep], loop_uv(VT, [FT[i] for i in keep])); hi.append((body, W[idx]))
    Pb = Pw[idx]; q = Pb - eye; x, y, z = q[:, 0], q[:, 1], q[:, 2]; headv = np.isin(lbl[idx], ['head', 'neck'])
    # the beard grows from the jaw, chin, cheeks below the cheekbones, upper lip and under the chin; the mouth stays clear
    mouth = sm(0.03, 0.022, np.abs(x)) * sm(-0.094, -0.088, z) * sm(-0.06, -0.066, z)
    beard = headv * np.maximum.reduce([sm(-0.052, -0.068, z) * sm(0.035, 0.0, y) * sm(0.085, 0.07, np.abs(x)),
                                       sm(-0.045, -0.06, z) * sm(-0.045, -0.06, y) * sm(0.045, 0.035, np.abs(x)),
                                       sm(-0.1, -0.13, z) * sm(0.01, -0.02, y)]) * (1 - mouth)
    beard *= sm(-0.19, -0.16, z)
    set_attr(body, 'beard', beard); set_attr(body, 'mud', np.isin(lbl[idx], ['lhand', 'rhand']) * sm(0.0, 0.5, wnoise(Pb, 40.0, 3)))
    set_attr(body, 'algae', wnoise(Pb, 45.0, 1)); set_attr(body, 'blot', wnoise(Pb, 110.0, 2))
    sk = Mat('skin_fenwick'); a = sk.img(skin_png); c = a.outputs['Color']
    c = sk.mix(0.42, c, (0.36, 0.41, 0.29))   # grey-green cast
    c = sk.mix(sk.math('MULTIPLY', ss(sk, 0.46, 0.7, K.attr(sk, 'algae')), 0.68), c, (0.22, 0.29, 0.13))   # algae mottling
    c = sk.mix(sk.math('MULTIPLY', ss(sk, 0.62, 0.8, K.attr(sk, 'blot')), 0.5), c, (0.14, 0.17, 0.09))
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'beard'), 0.6), c, (0.28, 0.27, 0.23))   # grey where the beard grows
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'mud'), 0.8), c, (0.11, 0.08, 0.05))
    c = sk.mix(K.attr(sk, 'nape'), c, sk.mix(ss(sk, 0.3, 0.7, stretched_noise(sk, (1.0, 1.0, 0.1), 120.0)), (0.36, 0.36, 0.32), (0.66, 0.65, 0.6)))   # hair under the cap's edge
    bwl = sk.node('ShaderNodeRGBToBW'); sk.link(a.outputs['Color'], bwl.inputs[0]); bp = sk.node('ShaderNodeBump', i_Strength=0.35, i_Distance=0.001); sk.link(bwl.outputs[0], bp.inputs['Height'])
    sk.finish(*K.skin_micro(sk, c, eye, age=1.0, rough=0.45, normal=bp.outputs['Normal'], hair=K.attr(sk, 'nape'))); body.data.materials.append(sk.m)

    # ---------------- shirt, trousers, coat
    def part_obj(name, n, fids, mat):
        px = PX[n]; idx_ = np.unique(np.concatenate([np.array(px.F[i]) for i in fids])); rm_ = -np.ones(len(px.V), np.int64); rm_[idx_] = np.arange(len(idx_))
        o = make_mesh(name, PPw[n][idx_], [[int(rm_[v]) for v in px.F[i]] for i in fids], loop_uv(px.VT, [px.FT[i] for i in fids]))
        if mat is not None: o.data.materials.append(mat)
        return o, WP[n][idx_]
    def ztop(n, fs): return PPw[n][np.unique(np.concatenate([np.array(PX[n].F[i]) for i in fs]))][:, 2].max()
    s3 = PX['suit3']; p3 = parts(s3); shirt_ids = max(p3, key=lambda fs: ztop('suit3', fs)); trous_ids = [i for fs in p3 if fs is not shirt_ids and ztop('suit3', fs) < 1.2 for i in fs]
    m_sh = Mat('shirt'); c = m_sh.img(recolor(s3.mhmat('diffuseTexture'), (0.22, 0.21, 0.17), 'fen_shirt_col', 32)).outputs['Color']
    c = m_sh.mix(m_sh.math('MULTIPLY', ss(m_sh, 0.5, 0.75, noise(m_sh, 14.0, 5.0)), 0.5), c, (0.17, 0.18, 0.11)); m_sh.finish(c, 0.85)
    shirt, wsh = part_obj('hi_shirt', 'suit3', shirt_ids, m_sh.m); solidify(shirt, 0.002); hi.append((shirt, wsh))
    m_tr = Mat('trousers'); c = m_tr.img(recolor(s3.mhmat('diffuseTexture'), (0.12, 0.1, 0.075), 'fen_trousers_col', 32)).outputs['Color']
    wet = ss(m_tr, 0.62, 0.5, m_tr.math('ADD', pos(m_tr, 'Z'), m_tr.math('MULTIPLY', noise(m_tr, 6.0, 3.0), 0.08)))
    c = m_tr.mix(m_tr.math('MULTIPLY', wet, 0.65), c, (0.07, 0.055, 0.035))
    c = m_tr.mix(m_tr.math('MULTIPLY', m_tr.math('MULTIPLY', wet, ss(m_tr, 0.55, 0.7, noise(m_tr, 25.0, 6.0))), 0.8), c, (0.22, 0.21, 0.16))   # dried silt crust
    m_tr.finish(c, m_tr.math('SUBTRACT', 0.85, m_tr.math('MULTIPLY', wet, 0.35)))
    trous, wtr = part_obj('hi_trousers', 'suit3', trous_ids, m_tr.m); solidify(trous, 0.002); hi.append((trous, wtr))
    s5 = PX['suit5']; p5 = parts(s5)
    coat_ids = max(p5, key=lambda fs: np.ptp(PPw['suit5'][np.unique(np.concatenate([np.array(s5.F[i]) for i in fs]))][:, 0]))
    coat, wco = part_obj('hi_coat', 'suit5', coat_ids, None)
    wco = S.lengthen_coat(coat, wco, Pw, bi, body, z_end=0.62, ragged=0.35, flare=0.0008)
    Pc = coords(coat); mossm = sm(1.38, 1.46, Pc[:, 2]) * sm(0.06, 0.11, np.abs(Pc[:, 0])) * sm(0.56, 0.68, wnoise(Pc, 30.0, 5))
    mossm = np.maximum(mossm, sm(1.3, 1.42, Pc[:, 2]) * sm(0.15, 0.19, np.abs(Pc[:, 0])) * sm(0.6, 0.7, wnoise(Pc, 30.0, 5)))
    set_attr(coat, 'moss', mossm)
    jp = recolor(s5.mhmat('diffuseTexture'), NAVY, 'fen_coat_col'); im = bpy.data.images.load(jp); px_ = np.array(im.pixels[:]).reshape(-1, 4)
    jmean = tuple(float(v) * 0.42 for v in px_[px_[:, 3] > 0.5, :3].mean(0)); bpy.data.images.remove(im)
    mc = Mat('peacoat'); c = mc.mix(K.attr(mc, 'skirt'), mc.img(jp).outputs['Color'], jmean)
    c = mc.mix(mc.math('MULTIPLY', ss(mc, 0.55, 0.8, noise(mc, 7.0, 6.0)), 0.4), c, (0.11, 0.12, 0.13))   # salt and wear
    tide = mc.math('ADD', pos(mc, 'Z'), mc.math('MULTIPLY', noise(mc, 5.0, 3.0), 0.06))
    soak = ss(mc, 0.86, 0.82, tide); line = mc.math('MULTIPLY', ss(mc, 0.83, 0.845, tide), ss(mc, 0.865, 0.85, tide))
    c = mc.mix(mc.math('MULTIPLY', soak, 0.7), c, (0.03, 0.03, 0.03))
    c = mc.mix(mc.math('MULTIPLY', soak, mc.math('MULTIPLY', ss(mc, 0.45, 0.68, noise(mc, 9.0, 6.0)), 0.7)), c, (0.06, 0.048, 0.03))   # mud
    c = mc.mix(mc.math('MULTIPLY', line, mc.math('MULTIPLY', ss(mc, 0.3, 0.6, noise(mc, 20.0, 4.0)), 0.55)), c, (0.2, 0.21, 0.17))   # the tide line: a pale crust of dried silt
    c = mc.mix(mc.math('MULTIPLY', soak, mc.math('MULTIPLY', ss(mc, 0.6, 0.72, noise(mc, 30.0, 4.0)), 0.6)), c, (0.18, 0.22, 0.12))   # green silt
    c = mc.mix(K.attr(mc, 'moss'), c, (0.03, 0.038, 0.014))
    rough = mc.math('SUBTRACT', 0.82, mc.math('MULTIPLY', soak, 0.4))
    nm = mc.node('ShaderNodeNormalMap', uv_map='UVMap'); mc.link(mc.img(s5.mhmat('normalmapTexture'), 'Non-Color').outputs['Color'], nm.inputs['Color'])
    mc.link(mc.math('SUBTRACT', 1.0, K.attr(mc, 'skirt')), nm.inputs['Strength'])
    # moss: the coat's smooth mask, fuzzy in the bump (cut as geometry along the coat's faces it showed stair-step blocks)
    mz = noise(mc, 700.0, 3.0, 0.8); c = mc.mix(mc.math('MULTIPLY', K.attr(mc, 'moss'), mz), c, (0.06, 0.075, 0.02))
    bpm = mc.node('ShaderNodeBump', i_Distance=0.002); mc.link(mc.math('MULTIPLY', K.attr(mc, 'moss'), 1.2), bpm.inputs['Strength'])
    mc.link(mz, bpm.inputs['Height']); mc.link(nm.outputs['Normal'], bpm.inputs['Normal'])
    rough = mc.math('ADD', rough, mc.math('MULTIPLY', K.attr(mc, 'moss'), 0.15))
    mc.finish(c, rough, 0.0, bpm.outputs['Normal']); coat.data.materials.append(mc.m); solidify(coat, 0.003); hi.append((coat, wco))
    # ---------------- boots, tucked trousers
    mb = Mat('boots'); c = mb.img(recolor(PX['boots'].mhmat('diffuseTexture'), (0.1, 0.075, 0.05), 'fen_boots_col')).outputs['Color']
    c = mb.mix(mb.math('MULTIPLY', ss(mb, 0.16, 0.05, pos(mb, 'Z')), 0.9), c, (0.11, 0.085, 0.055))
    c = mb.mix(mb.math('MULTIPLY', ss(mb, 0.55, 0.7, noise(mb, 22.0, 6.0)), 0.7), c, (0.24, 0.22, 0.17)); mb.finish(c, 0.6)
    px = PX['boots']; boots = make_mesh('hi_boots', PPw['boots'], px.F, loop_uv(px.VT, px.FT)); boots.data.materials.append(mb.m); hi.append((boots, WP['boots']))
    btop = np.percentile(coords(boots)[:, 2], 99.0); S.tuck(trous, bvh_of(PPw['boots'], px.F), btop, T)
    # ---------------- buttons (brass gone green, one lost), barnacles
    cb = joined_bvh([coat]); brass = Mat('brass_green')
    c = brass.mix(brass.math('MULTIPLY', ss(brass, 0.4, 0.65, noise(brass, 60.0, 5.0)), 0.85), (0.45, 0.33, 0.13), (0.2, 0.36, 0.3)); brass.finish(c, 0.45, 0.6)
    bm = bmesh.new()
    for zz in (1.27, 1.15, 1.03):
        for xx in (-0.075, 0.075):
            if (zz, xx) == (1.15, 0.075): continue   # lost
            hit, nor, _, _ = cb.ray_cast(Vector((xx, -0.5, zz)), Vector((0, 1, 0)), 1.0)
            if hit is None: continue
            cylinder(bm, hit + nor * 0.003, nor, 0.011, 0.004, 18); sphere(bm, hit + nor * 0.0045, 0.0085, (1, 0.5, 1), seg=14, rings=6)
    o = mesh_from_bm('hi_buttons', bm, brass.m); hi.append((o, near_w(coords(o))))
    mbar = Mat('barnacle'); c = mbar.mix(ss(mbar, 0.35, 0.7, noise(mbar, 300.0, 4.0)), (0.36, 0.34, 0.28), (0.66, 0.63, 0.55))
    c = mbar.mix(mbar.math('MULTIPLY', ss(mbar, 0.6, 0.8, noise(mbar, 80.0, 3.0)), 0.5), c, (0.2, 0.25, 0.14))
    bp = mbar.node('ShaderNodeBump', i_Strength=0.8, i_Distance=0.001); mbar.link(noise(mbar, 600.0, 3.0), bp.inputs['Height']); mbar.finish(c, 0.8, 0.0, bp.outputs['Normal'])
    bm = bmesh.new()
    barnacle_cluster(bm, cb, Vector((0.15, 0.02, 1.47)), 14, 0.018, 0.009)                     # left shoulder
    el, wr = Vector(T['r-elbow']), Vector(T['r-hand']); fa = el + (wr - el) * 0.4
    barnacle_cluster(bm, cb, fa + Vector((-0.05, 0.0, 0.0)), 9, 0.014, 0.007)                    # right sleeve
    o = mesh_from_bm('hi_barnacles', bm, mbar.m); hi.append((o, near_w(coords(o))))
    bb = bvh_of(coords(body), [list(p.vertices) for p in body.data.polygons]); bm = bmesh.new()
    barnacle_cluster(bm, bb, Vector(eye) + Vector((-0.075, 0.015, 0.03)), 6, 0.008, 0.005)        # right temple
    o = mesh_from_bm('hi_barnacles_head', bm, mbar.m); hi.append((o, rigid(len(o.data.vertices), 'head')))
    # ---------------- eyes, brows, lashes
    ey = Mat('eyes'); t = ey.img(os.path.join(P_, 'eyes', 'materials', 'grey_eye.png'))
    ey.finish(ey.mix(0.25, K.eye_tone(ey, t.outputs['Color']), (0.6, 0.55, 0.35)), 0.06)   # yellowed
    px = PX['eyes']; fs = [i for i in range(len(px.F)) if not (px.VT[px.FT[i]][:, 0].mean() > 0.82 and px.VT[px.FT[i]][:, 1].mean() < 0.18)]
    o = make_mesh('hi_eyes', PPw['eyes'], [px.F[i] for i in fs], loop_uv(px.VT, [px.FT[i] for i in fs])); o.data.materials.append(ey.m); hi.append((o, WP['eyes']))
    px = PX['brows']; o = make_mesh('hi_brows', PPw['brows'], px.F, loop_uv(px.VT, px.FT)); o['tex'] = px.mhmat('diffuseTexture')
    import hairlib as HL_; HL_.snap_to(o, body)
    add_uv(o, 'skinUV', np.concatenate([(uvv[px.refs[f]] * px.wts[f][:, :, None]).sum(1) for f in [np.array(ff) for ff in px.F]]))
    for nm_ in ('beard', 'mud', 'algae', 'blot', 'nape'): set_attr(o, nm_, np.zeros(len(px.V)))
    bw = Mat('brows'); t = bw.img(px.mhmat('diffuseTexture')); sk2 = bw.img(skin_png, uv='skinUV')
    bw.finish(bw.mix(bw.math('MULTIPLY', t.outputs['Alpha'], 1.8, clamp=True), sk2.outputs['Color'], (0.7, 0.69, 0.64)), 0.7); o.data.materials.append(bw.m); hi.append((o, WP['brows']))
    px = PX['lashes']; o = make_mesh('hi_lashes', PPw['lashes'], px.F, loop_uv(px.VT, px.FT))
    la = Mat('lashes'); t = la.img(px.mhmat('diffuseTexture')); la.finish((0.5, 0.48, 0.44), 0.6); la.link(t.outputs['Alpha'], la.bsdf.inputs['Alpha'])
    o.data.materials.append(la.m); hi.append((o, WP['lashes']))
    # ---------------- cap, beard, hair, weed, reed
    cap_objs, cap_edge = watch_cap(bb, hc)
    for o in cap_objs: hi.append((o, rigid(len(o.data.vertices), 'head')))
    obst = joined_bvh([body, coat, shirt] + cap_objs)
    def collide(q, gap=0.003):
        loc, nor, _, d = obst.find_nearest(q, 0.04)
        if loc is not None and (q - loc).dot(nor) < gap: q = loc + nor * gap
        return q
    Nb = vnormals(body)
    beard_s, beard_m, bpaths = grow_beard(Pb, Nb, beard, eye, collide)
    hair_s, hair_m, hpaths = grow_under_cap_hair(body, Pb, Nb, headv, hc, cap_edge, collide)
    CARDS.update(beard=[list(p) for p in bpaths], hair=[list(p) for p in hpaths], centre=Vector(hc), chin=Vector(eye) + Vector((0, 0.01, -0.1)))
    hm = Mat('whitehair'); a = K.attr(hm, 'hv'); t = K.attr(hm, 't')
    col = hm.mix(a, (0.66, 0.64, 0.57), (0.4, 0.39, 0.35))
    col = hm.mix(hm.math('MULTIPLY', ss(hm, 0.8, 1.0, a), 0.6), col, (0.62, 0.55, 0.38))   # yellowed
    col = hm.mix(hm.math('MULTIPLY', ss(hm, 0.35, 0.9, t), 0.85), col, (0.24, 0.27, 0.14))   # gone green toward the tips
    col = hm.mix(hm.math('MULTIPLY', ss(hm, 0.75, 1.0, t), ss(hm, 0.5, 0.8, a)), col, (0.12, 0.1, 0.06))   # mud at the ends
    hm.finish(col, 0.55)
    for o in (beard_s, hair_s): o.data.materials.append(hm.m); hi.append((o, rigid(len(o.data.vertices), 'head')))
    vm_ = Mat('beardmass'); st = ss(vm_, 0.3, 0.7, stretched_noise(vm_, (1.0, 1.0, 0.1), 85.0)); zz = pos(vm_, 'Z')
    col = vm_.mix(st, (0.25, 0.25, 0.22), (0.72, 0.71, 0.66))
    col = vm_.mix(vm_.math('MULTIPLY', ss(vm_, 1.52, 1.38, zz), 0.8), col, (0.24, 0.27, 0.14))
    col = vm_.mix(vm_.math('MULTIPLY', ss(vm_, 1.4, 1.3, zz), ss(vm_, 0.5, 0.75, noise(vm_, 30.0, 3.0))), col, (0.13, 0.11, 0.07))
    bp = vm_.node('ShaderNodeBump', i_Strength=1.0, i_Distance=0.005); vm_.link(st, bp.inputs['Height']); vm_.finish(col, 0.6, 0.0, bp.outputs['Normal'])
    for o in (beard_m, hair_m): o.data.materials.append(vm_.m); hi.append((o, near_w(coords(o)) if o is beard_m else rigid(len(o.data.vertices), 'head')))
    weed_m = Mat('weed'); c = weed_m.mix(ss(weed_m, 0.3, 0.7, noise(weed_m, 40.0, 3.0)), (0.02, 0.035, 0.01), (0.08, 0.09, 0.025))
    weed_m.finish(c, 0.35)
    bm = bmesh.new(); ub = obst
    for k_ in range(16):   # from the cap's cuff, mostly at the sides and back
        a_ = RNG.uniform(0.9, 5.4); e = cap_edge(a_) + 0.03; d = Vector((math.cos(e) * math.sin(a_), -math.cos(e) * math.cos(a_), math.sin(e)))
        hit, nor, _, _ = bb.ray_cast(hc + d * 0.35, -d, 0.35)
        if hit is None: continue
        p = hit + nor * 0.02; L = RNG.uniform(0.07, 0.2); n_ = 14; pts = [p]; dv = (nor * 0.3 + Vector((0, 0, -1))).normalized()
        for j in range(n_):
            dv = (dv + Vector((0, 0, -0.35)) + Vector(RNG.normal(0, 0.25, 3))).normalized(); pts.append(collide(pts[-1] + dv * L / n_, 0.003))
        ribbon(bm, pts, RNG.uniform(0.0018, 0.0035), 0.0007, hc)
    for pth in [bpaths[i] for i in RNG.choice(len(bpaths), 10, replace=False)]:   # weed tangled in the beard
        ribbon(bm, [Vector(p) + Vector((0, -0.004, 0)) for p in pth[len(pth) // 3:]], 0.0022, 0.0007, Vector(eye) + Vector((0, 0.1, -0.1)))
    weeds = mesh_from_bm('hi_weeds', bm, weed_m.m); solidify(weeds, 0.0004); hi.append((weeds, rigid(len(weeds.data.vertices), 'head')))
    reed = reed_and_cattail(bb, hc, cap_edge); hi.append((reed, rigid(len(reed.data.vertices), 'head')))
    log('high model: %d objects, %d faces' % (len(hi), sum(len(o.data.polygons) for o, _ in hi)))
    return hi, T

def watch_cap(bb, hc):
    """a knitted watch cap fitted over the skull: rows from its edge (low at the back, above the ears, mid-forehead in front)
    to the crown, holes rotted through it; and a rolled cuff round its edge"""
    def edge(a): return 0.06 + 0.26 * max(0.0, math.cos(a)) ** 1.2 - 0.28 * max(0.0, -math.cos(a)) ** 1.5 + 0.1 * math.sin(a) ** 2
    na, ne = 96, 26; Gc = np.zeros((ne, na + 1, 3))
    for i in range(na + 1):
        a = math.pi + 2 * math.pi * i / na; e0 = edge(a)   # the grid closes at the back, where its seam won't show
        for j in range(ne):
            u = j / (ne - 1); e = e0 + (math.pi / 2 - 0.004 - e0) * u
            d = Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))
            hit, nor, _, _ = bb.ray_cast(hc + d * 0.35, -d, 0.35)
            base = hit if hit is not None else hc + d * 0.095
            Gc[j, i] = np.array(base + d * (0.008 + 0.012 * u ** 2 * (1 - 0.3 * u)))
    m = Mat('watchcap'); s_ = m.node('ShaderNodeSeparateXYZ'); m.link(m.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0], s_.inputs[0])
    rib = ss(m, 0.2, 0.5, m.math('ABSOLUTE', m.math('SUBTRACT', m.math('FRACT', m.math('MULTIPLY', s_.outputs['X'], 160.0)), 0.5)))
    rib = m.math('SUBTRACT', 1.0, rib)
    col = m.mix(rib, (0.13, 0.018, 0.013), (0.28, 0.04, 0.028))
    col = m.mix(m.math('MULTIPLY', ss(m, 0.4, 0.7, noise(m, 12.0, 6.0)), 0.8), col, (0.14, 0.085, 0.05))   # rotted brown
    col = m.mix(m.math('MULTIPLY', ss(m, 0.55, 0.75, noise(m, 25.0, 5.0)), 0.7), col, (0.07, 0.09, 0.035))  # algae
    bp = m.node('ShaderNodeBump', i_Strength=0.8, i_Distance=0.0015); m.link(rib, bp.inputs['Height']); m.finish(col, 0.9, 0.0, bp.outputs['Normal'])
    cap = grid_mesh('hi_cap', Gc, m.m)
    # rotted holes: faces in the upper cap where a noise is high
    P = coords(cap); hn = wnoise(P, 90.0, 11)
    bm = bmesh.new(); bm.from_mesh(cap.data); bm.faces.ensure_lookup_table(); R = na + 1
    holes = [f for f in bm.faces if 4 < (f.verts[0].index // R) < ne - 4 and np.mean([hn[v.index] for v in f.verts]) > HOLE]
    bmesh.ops.delete(bm, geom=holes, context='FACES'); bm.to_mesh(cap.data); bm.free(); solidify(cap, 0.003)
    # cuff: a soft roll along a row a little above the edge
    path = Gc[3, :na] + (Gc[3, :na] - np.array(hc)) / np.linalg.norm(Gc[3, :na] - np.array(hc), axis=1, keepdims=True) * 0.006
    cuff = MR.torus_band('hi_capcuff', path, 0.019, 0.008, m.m)
    log('watch cap: %d holes' % len(holes))
    return [cap, cuff], edge

def grow_beard(Pb, Nb, beard, eye, collide, length=0.2):
    """a big matted beard: locks from the jaw, chin and cheeks fall over the chest; the moustache droops over the mouth"""
    cand = np.nonzero(beard > 0.15)[0]; pr = beard[cand] ** 2.5; pr /= pr.sum(); pick = RNG.choice(cand, min(380, len(cand)), replace=False, p=pr)
    def guide(i):
        rel = Vector(Pb[i]) - Vector(eye); n = Vector(Nb[i]); must = rel.z > -0.075 and abs(rel.x) < 0.04 and rel.y < -0.05
        if must:
            L = RNG.uniform(0.045, 0.07); d = (n * 0.5 + Vector((math.copysign(0.45, rel.x), 0, -1))).normalized(); grav = 0.25
        else:
            L = RNG.uniform(0.85, 1.15) * (length - 0.3 * length * float(sm(0.04, 0.075, abs(rel.x)))); d = (n * 0.7 + Vector((0, -0.25, -1))).normalized(); grav = 0.3
        pts = [Vector(Pb[i]) - n * 0.002]; seg = 14
        for s in range(seg):
            d = (d + Vector((0, 0, -grav)) + Vector(RNG.normal(0, 0.12, 3))).normalized(); pts.append(collide(pts[-1] + d * L / seg, 0.004))
        return pts
    bm, mass, paths = grow_clumps(pick, Pb, Nb, guide, collide, 22, 0.011, rr=(0.00025, 0.0004), mass_r=(0.006, 0.01), matted=0.75, mass_from=1)
    strands = mesh_from_bm('hi_beard', bm, None); vol = volume('hi_beardmass', mass, 0.008); vol.visible_camera = True   # the dense under-layer
    log('beard: %d locks, %d faces; volume %d faces' % (len(paths), len(strands.data.polygons), len(vol.data.polygons)))
    return strands, vol, paths

def grow_under_cap_hair(body, Pb, Nb, headv, hc, cap_edge, collide):
    """white hair straggling from under the cap at the sides and back"""
    q = Pb - np.array(hc); r = np.linalg.norm(q, axis=1); e = np.arcsin(np.clip(q[:, 2] / np.maximum(r, 1e-6), -1, 1)); a = np.arctan2(q[:, 0], -q[:, 1])
    ed = np.array([cap_edge(v) for v in a]); band = headv & (e < ed + 0.06) & (e > ed - 0.22) & (np.cos(a) < -0.2)
    set_attr(body, 'nape', headv * sm(ed - 0.26, ed - 0.16, e) * sm(-0.05, -0.3, np.cos(a)))
    cand = np.nonzero(band)[0]; pick = RNG.choice(cand, min(160, len(cand)), replace=False)
    def guide(i):
        n = Vector(Nb[i]); L = RNG.uniform(0.08, 0.15); d = (n * 0.4 + Vector((0, 0, -1))).normalized(); pts = [Vector(Pb[i]) - n * 0.002]
        for s in range(12):
            d = (d + Vector((0, 0, -0.5)) + Vector(RNG.normal(0, 0.15, 3))).normalized(); pts.append(collide(pts[-1] + d * L / 12, 0.003))
        return pts
    bm, mass, paths = grow_clumps(pick, Pb, Nb, guide, collide, 9, 0.006, rr=(0.0003, 0.00045), mass_r=(0.0045, 0.003), matted=0.7, mass_from=2)
    # the game's version: separate tapered locks along some of the guides (a remeshed volume merged them into one plank)
    lk = bmesh.new()
    for pth in [paths[i] for i in RNG.choice(len(paths), min(55, len(paths)), replace=False)]: tube(lk, pth[1:], 0.0042, 0.0012, 5)
    locks = mesh_from_bm('hi_hairmass', lk, None); locks.visible_camera = False
    log('under-cap hair: %d locks' % len(paths))
    return mesh_from_bm('hi_hair', bm, None), locks, paths

def reed_and_cattail(bb, hc, cap_edge):
    """a reed pushed through the cap on his left, leaning back, with a cattail head on it"""
    a = 1.75; e = cap_edge(a) + 0.35; d = Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))
    hit, nor, _, _ = bb.ray_cast(hc + d * 0.35, -d, 0.35); p0 = (hit if hit is not None else hc + d * 0.09) + nor * 0.004
    ax = Vector((0.25, 0.55, 1.0)).normalized(); bm = bmesh.new(); pts = [p0 + ax * 0.3 * t + Vector((0, 0.03, 0)) * t * t for t in np.linspace(0, 1, 12)]
    tube(bm, pts, 0.0028, 0.0009, 7)
    cn = p0 + ax * 0.2 + Vector((0, 0.012, 0)); bm2 = bmesh.new(); tube(bm2, [cn - ax * 0.035, cn - ax * 0.03, cn + ax * 0.03, cn + ax * 0.035], 0.0035, 0.0035, 14, cap=True)
    for v in bm2.verts:
        r = v.co - cn; al = r.dot(ax); rad = r - ax * al
        if rad.length > 1e-6: v.co = cn + ax * al + rad.normalized() * (0.0075 * math.sqrt(max(0.0, 1 - (al / 0.037) ** 2)) + 0.0006)
    m1 = Mat('reed'); m1.finish(m1.mix(ss(m1, 0.3, 0.7, noise(m1, 50.0, 3.0)), (0.2, 0.22, 0.09), (0.42, 0.4, 0.2)), 0.55)
    m2 = Mat('cattail'); fz = noise(m2, 700.0, 2.0); m2.finish(m2.mix(fz, (0.09, 0.05, 0.025), (0.2, 0.11, 0.05)), 0.9)
    o1 = mesh_from_bm('hi_reed', bm, m1.m); o2 = mesh_from_bm('hi_cattail', bm2, m2.m)
    with bpy.context.temp_override(active_object=o1, selected_editable_objects=[o1, o2], selected_objects=[o1, o2]): bpy.ops.object.join()
    return o1

import charlib as C
C.VIEWS['headside'] = ((0.62, 0.05, 1.74), (0, 0.04, 1.72), 75, (720, 720)); C.VIEWS['headback'] = ((-0.25, 0.62, 1.78), (0, 0.04, 1.71), 75, (720, 720))

def render_showcase(prefix, hi):
    for o, _ in hi:
        if o.name in K.arg('--hide', '').split(','): o.hide_render = True
    out = K.render(prefix, tuple(K.arg('--views', 'body,back,face,face34,torso,legs').split(',')))
    for o, _ in hi: o.hide_render = False
    return out

CARDS = {}
def hair_cards():
    """the game's beard and hair: cards over the volumes, white going yellow, green and muddy toward the tips"""
    import hairlib as HL
    atlas = HL.strand_atlas(os.path.join(OUT, 'fen_hair_cards.png'), (0.6, 0.58, 0.5), (0.22, 0.25, 0.13), wave=(1.5, 2.5), frizz=0.25,
                            spread=0.18, short=0.25, strands=130, thick=(0.7, 1.4), seed=41)
    b = HL.card_mesh('cards_beard', CARDS['beard'], CARDS['chin'], atlas, width=(0.03, 0.02), roll=0.4, normal_bias=0.5, segs=7, seed=9)
    h = HL.card_mesh('cards_hair', CARDS['hair'], CARDS['centre'], atlas, width=(0.02, 0.012), roll=0.35, normal_bias=0.55, segs=6, seed=10)
    return [b, h, HL.brow_cards(atlas, n=170, width=(0.005, 0.002))]

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    hi, T = build_high(); K.cloth_folds(T)
    if K.arg('--game', ''):   # preview the game's hair: volumes on, strands off
        for n in ('hi_beardmass', 'hi_hairmass'): bpy.data.objects[n].visible_camera = True
        for n in ('hi_beard', 'hi_hair'): bpy.data.objects[n].hide_render = True
        hair_cards()
    if STAGE == 'look':
        log('rendered', render_showcase(os.path.join(OUT, 'fenwick_look'), hi)); return
    log('rendered', render_showcase(os.path.join(OUT, 'fenwick_high'), hi))
    skip = ('hi_beard', 'hi_hair', 'hi_lashes', 'hi_weeds')   # strands and blades: baked onto the volumes and coat, not modelled
    for n in ('hi_beardmass', 'hi_hairmass'): bpy.data.objects[n].visible_camera = True
    low = K.game_mesh([x for x in hi if x[0].name not in skip], T, int(K.arg('--tris', 42000)))
    maps = K.bake_all(low, [o for o, _ in hi if o.name not in ('hi_beard', 'hi_hair', 'hi_lashes')], int(K.arg('--size', 2048)), int(K.arg('--samples', 16)))
    K.finish(low, maps, hi, cards=hair_cards())
    log('rendered', K.render(os.path.join(OUT, TAG + '_mh'), ('body', 'back', 'face', 'face34')))

if __name__ == '__main__':
    main()
