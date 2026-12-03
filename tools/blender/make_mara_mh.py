"""Mara Quill (survivor slot 1, teal), the keeper's apprentice, rebuilt on the CC0 MakeHuman body like Hank: a young woman with
auburn hair combed back into a coiled bun (two loose tendrils), green eyes, freckles and wind-reddened cheeks; a long teal
oilskin coat to below the knee with a double row of brass buttons and a leather belt; a red knit scarf
wrapped twice with fringed tails down her front; a cream undershirt, charcoal trousers tucked into laced brown leather boots.
    blender -b --factory-startup --python tools/blender/make_mara_mh.py -- [--stage look|full] [--out <dir>] [--views ...] [--hide a,b]
Uses make_hank_mh.py's pipeline and make_scientist.py's garment and hair helpers."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, kdtree
import mhlib as H
import make_hank_mh as K
import make_scientist as S
from make_hank_mh import Mat, make_mesh, loop_uv, add_uv, coords, BN, F32, log
from make_scientist import sm, bvh_of, mesh_from_bm, solidify, set_attr, noise, ss, pos, recolor, normal_map, ring, band_mesh, tube, cylinder, sphere, box

TAG = 'survivor_1'
K.TAG = TAG; K.GLB = os.path.join(K.ROOT, 'public', 'models', 'characters', f'{TAG}.glb')
OUT = K.OUT = S.OUT = os.path.abspath(K.arg('--out', os.path.join(K.ROOT, 'tools', 'blender', 'survivors')))
STAGE = K.arg('--stage', 'full')
HEIGHT = 1.70
P_ = H.PACK
RNG = np.random.RandomState(11)
TEAL = (0.035, 0.2, 0.21)

def vnormals(o):
    o.data.update(); return np.array([v.normal[:] for v in o.data.vertices])

def joined_bvh(objs):
    Q, Fs, n = [], [], 0
    for o in objs:
        P = coords(o); Q.append(P); Fs += [[v + n for v in p.vertices] for p in o.data.polygons]; n += len(P)
    return bvh_of(np.concatenate(Q), Fs)

def grid_mesh(name, G, mat, size=(1.0, 1.0)):
    """quads over a rows x cols grid of points, with UVs in metres along each direction (for knit and seams)"""
    R, C = G.shape[:2]; P = G.reshape(-1, 3); F = []; UV = []
    du = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2).mean(0))]; dv = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]
    for r in range(R - 1):
        for c in range(C - 1):
            f = [r * C + c, r * C + c + 1, (r + 1) * C + c + 1, (r + 1) * C + c]; F.append(f)
            UV += [(du[c], dv[r]), (du[c + 1], dv[r]), (du[c + 1], dv[r + 1]), (du[c], dv[r + 1])]
    o = make_mesh(name, P, F, np.array(UV)); o.data.materials.append(mat); return o

def knit_mat(name, c0, c1, cols=150.0, rows=190.0):
    """stockinette knit from UVs in metres: columns of V-shaped loops, with matching bump"""
    M = Mat(name); s = M.node('ShaderNodeSeparateXYZ'); M.link(M.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0], s.inputs[0])
    fu = M.math('FRACT', M.math('MULTIPLY', s.outputs['X'], cols)); a = M.math('ABSOLUTE', M.math('SUBTRACT', fu, 0.5))
    g = M.math('FRACT', M.math('ADD', M.math('MULTIPLY', s.outputs['Y'], rows), M.math('MULTIPLY', a, 0.9)))
    loop = M.math('MULTIPLY', ss(M, 0.0, 0.45, g), ss(M, 1.0, 0.55, g)); groove = ss(M, 0.5, 0.4, a)
    h = M.math('MULTIPLY', loop, groove)
    col = M.mix(h, c0, c1); col = M.mix(M.math('MULTIPLY', ss(M, 0.45, 0.75, noise(M, 30.0, 4.0)), 0.35), col, (0.16, 0.03, 0.03))
    bp = M.node('ShaderNodeBump', i_Strength=0.7, i_Distance=0.0015); M.link(h, bp.inputs['Height'])
    return M.finish(col, 0.95, 0.0, bp.outputs['Normal'])

def surface_strip(bvh, xs, zs, front_off, name, mat, y0=-0.6):
    """a strip hanging down the front: rows at heights zs, columns at xs, each point cast from the front onto bvh"""
    G = np.zeros((len(zs), np.shape(xs)[-1], 3))
    for r, z in enumerate(zs):
        for c, x in enumerate(xs[r] if np.ndim(xs) == 2 else xs):
            hit, nor, _, _ = bvh.ray_cast(Vector((x, y0, z)), Vector((0, 1, 0)), 1.0)
            G[r, c] = np.array(hit + nor * front_off) if hit is not None else (x, -0.15, z)
    return grid_mesh(name, G, mat)

# ------------------------------------------------------------------ the build
def build_high():
    V, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(V, {'caucasian': 1.0}, {'young': 1.0}, {'averagemuscle': 0.7, 'maxmuscle': 0.3}, {'averageweight': 0.55, 'minweight': 0.45}, sex='female')
    groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    fb = [i for i, g in enumerate(G) if g == 'body']; bi = np.unique(np.concatenate([np.array(F[i]) for i in fb]))
    P0 = H.to_blender(M); z0 = P0[bi, 2].min(); k = HEIGHT / (P0[bi, 2].max() - z0)
    def conv(X): Q = H.to_blender(X); Q[:, 2] -= z0; return Q * k
    P = conv(M); J = H.joints(P, groups)
    PX = {n: H.Proxy(os.path.join(P_, *rel)) for n, rel in {
        'suit': ('clothes', 'female_casualsuit01', 'female_casualsuit01.mhclo'), 'coat': ('clothes', 'male_casualsuit05', 'male_casualsuit05.mhclo'),
        'boots': ('clothes', 'shoes03', 'shoes03.mhclo'), 'eyes': ('eyes', 'high-poly', 'high-poly.mhclo'),
        'brows': ('eyebrows', 'eyebrow009', 'eyebrow009.mhclo'), 'lashes': ('eyelashes', 'eyelashes01', 'eyelashes01.mhclo')}.items()}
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
    T = K.targets(J)
    for s, sx in (('l', 1), ('r', -1)):   # her shoulders: narrower than Hank's docker build
        sh = np.array([sx * 0.196, T[f'{s}-shoulder'][1], 1.50]); hd = T[f'{s}-hand']
        lu = np.linalg.norm(J[f'{s}-elbow'] - J[f'{s}-shoulder']); lf = np.linalg.norm(J[f'{s}-hand'] - J[f'{s}-elbow'])
        T[f'{s}-shoulder'] = sh; T[f'{s}-elbow'] = sh + (hd - sh) * lu / (lu + lf) + np.array([0, 0.012, 0])
    A = K.bone_affines(J, T)
    Pw = K.lbs(P, W, A); PPw = {n: K.lbs(PP[n], WP[n], A) for n in PP}
    lbl = np.array(BN)[W.argmax(1)]
    log('warped: top %.3f' % Pw[bi, 2].max())
    kdb = kdtree.KDTree(len(bi))
    for i in bi: kdb.insert(Pw[i], int(i))
    kdb.balance()
    def near_w(Q): return np.array([W[kdb.find(q)[1]] for q in Q], F32)
    def rigid(n, bone): w = np.zeros((n, len(BN)), F32); w[:, BN.index(bone)] = 1; return w
    hi = []; eye = (T['l-eye'] + T['r-eye']) / 2
    uvv = np.zeros((len(P), 2))
    for f, t in zip(F, FT): uvv[f] = VT[t]
    skin_png = os.path.join(P_, 'skins', 'young_caucasian_female', 'young_lightskinned_female_diffuse.png')
    if not os.path.exists(skin_png):
        d_ = os.path.join(P_, 'skins', 'young_caucasian_female'); skin_png = os.path.join(d_, [f for f in os.listdir(d_) if f.endswith('.png')][0])

    # ---------------- body: head, neck and hands show
    dele = PX['suit'].delete | PX['coat'].delete | PX['boots'].delete
    keep = [i for i in fb if not any(v in dele for v in F[i])]
    idx = np.unique(np.concatenate([np.array(F[i]) for i in keep])); rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx))
    body = make_mesh('hi_body', Pw[idx], [[int(rm[v]) for v in F[i]] for i in keep], loop_uv(VT, [FT[i] for i in keep])); hi.append((body, W[idx]))
    q = Pw[idx] - eye; x, y, z = q[:, 0], q[:, 1], q[:, 2]; headv = np.isin(lbl[idx], ['head', 'neck'])
    zf = 0.05 - 3.2 * x ** 2   # the front hairline: highest mid-forehead, dipping and drawing back at the temples
    scalp = headv * np.maximum.reduce([sm(zf - 0.004, zf + 0.016, z) * sm(-0.12, -0.09, y), sm(-0.006, 0.012, z) * sm(-0.052, -0.036, y) * sm(0.05, 0.062, np.abs(x)),
                                       sm(-0.072, -0.052, z) * sm(0.07, 0.1, y)])
    ear = sm(0.05, 0.064, np.abs(x)) * sm(0.06, 0.04, np.abs(y - 0.035)) * sm(0.04, 0.02, np.abs(z + 0.0) - 0.02)
    scalp = np.clip(scalp * (1 - ear), 0, 1)
    cheek = headv * sm(0.03, 0.0, np.sqrt(((np.abs(x) - 0.042) / 1.2) ** 2 + ((y + 0.075) / 1.5) ** 2 + ((z + 0.035) / 1.0) ** 2))
    freck = headv * sm(-0.04, -0.07, y) * sm(0.06, 0.035, np.abs(x)) * sm(-0.07, -0.05, z) * sm(0.015, -0.005, z)
    set_attr(body, 'scalp', scalp); set_attr(body, 'cheek', cheek); set_attr(body, 'freck', freck)
    sk = Mat('skin_mara'); a = sk.img(skin_png); c = a.outputs['Color']
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'cheek'), 0.5), c, (0.62, 0.26, 0.22))   # wind-reddened cheeks
    fr = sk.math('MULTIPLY', K.attr(sk, 'freck'), ss(sk, 0.62, 0.68, noise(sk, 420.0, 2.0, 0.5)))
    c = sk.mix(sk.math('MULTIPLY', fr, 0.55), c, (0.42, 0.22, 0.12))
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'scalp'), 0.92), c, (0.07, 0.025, 0.012))   # auburn roots under the strands
    # the combed-back hair painted on the scalp (what the game shows; the strands cover it in close renders): streaks run
    # along each strand's path to the bun (constant angle round the bun's axis), coppery lights, the hairline soft
    st = streaks(sk, K.attr(sk, 'cphi'), K.attr(sk, 'pol'), 150.0)
    hcol = sk.mix(st, (0.075, 0.02, 0.009), (0.24, 0.068, 0.028)); hcol = sk.mix(sk.math('MULTIPLY', ss(sk, 0.62, 0.85, noise(sk, 30.0, 3.0)), 0.35), hcol, (0.3, 0.1, 0.04))
    hedge = K.attr(sk, 'hedge'); c = sk.mix(hedge, c, hcol)
    bwl = sk.node('ShaderNodeRGBToBW'); sk.link(a.outputs['Color'], bwl.inputs[0])
    bh = sk.mix(hedge, bwl.outputs[0], st); bp = sk.node('ShaderNodeBump', i_Strength=0.25, i_Distance=0.001); sk.link(bh, bp.inputs['Height'])
    sk.finish(*K.skin_micro(sk, c, eye, age=0.35, rough=sk.math('ADD', 0.48, sk.math('MULTIPLY', hedge, 0.07)), normal=bp.outputs['Normal'], hair=K.attr(sk, 'hedge'))); body.data.materials.append(sk.m)

    # ---------------- undershirt, trousers, coat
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
        px = PX[n]; idx_ = np.unique(np.concatenate([np.array(px.F[i]) for i in fids])); rm_ = -np.ones(len(px.V), np.int64); rm_[idx_] = np.arange(len(idx_))
        o = make_mesh(name, PPw[n][idx_], [[int(rm_[v]) for v in px.F[i]] for i in fids], loop_uv(px.VT, [px.FT[i] for i in fids]))
        if mat is not None: o.data.materials.append(mat)
        return o, WP[n][idx_]
    def ztop(n, fs): return PPw[n][np.unique(np.concatenate([np.array(PX[n].F[i]) for i in fs]))][:, 2].max()
    su = PX['suit']; ps = parts(su); shirt_ids = max(ps, key=lambda fs: ztop('suit', fs)); trous_ids = [i for fs in ps if fs is not shirt_ids for i in fs]
    m_sh = Mat('undershirt'); c = m_sh.mix(ss(m_sh, 0.4, 0.7, noise(m_sh, 60.0, 4.0)), (0.62, 0.56, 0.46), (0.5, 0.45, 0.36)); m_sh.finish(c, 0.9)
    shirt, wsh = part_obj('hi_shirt', 'suit', shirt_ids, m_sh.m); solidify(shirt, 0.002); hi.append((shirt, wsh))
    m_tr = Mat('trousers'); c = m_tr.img(recolor(su.mhmat('diffuseTexture'), (0.085, 0.085, 0.095), 'mara_trousers_col')).outputs['Color']
    c = m_tr.mix(m_tr.math('MULTIPLY', ss(m_tr, 0.3, 0.14, pos(m_tr, 'Z')), ss(m_tr, 0.4, 0.65, noise(m_tr, 12.0, 6.0))), c, (0.07, 0.055, 0.04))
    m_tr.finish(c, 0.85, 0.0, normal_map(m_tr, su.mhmat('normalmapTexture')))
    trous, wtr = part_obj('hi_trousers', 'suit', trous_ids, m_tr.m); solidify(trous, 0.002); hi.append((trous, wtr))
    s5 = PX['coat']; p5 = parts(s5)
    coat_ids = max(p5, key=lambda fs: np.ptp(PPw['coat'][np.unique(np.concatenate([np.array(s5.F[i]) for i in fs]))][:, 0]))
    coat, wco = part_obj('hi_coat', 'coat', coat_ids, None)
    wco = S.lengthen_coat(coat, wco, Pw, bi, body, z_end=0.37, ragged=False, flare=0.0015)
    jp = recolor(s5.mhmat('diffuseTexture'), TEAL, 'mara_coat_col'); im = bpy.data.images.load(jp); px_ = np.array(im.pixels[:]).reshape(-1, 4)
    jmean = tuple(float(v) for v in px_[px_[:, 3] > 0.5, :3].mean(0)); bpy.data.images.remove(im)
    mc = Mat('oilskin'); jac = mc.img(jp).outputs['Color']
    base = mc.mix(K.attr(mc, 'skirt'), jac, tuple(v * 0.8 for v in jmean))
    wear = ss(mc, 0.6, 0.82, noise(mc, 18.0, 7.0, 0.62))   # waxed cotton rubbed pale where it creases and wears
    c = mc.mix(mc.math('MULTIPLY', wear, 0.4), base, (0.08, 0.26, 0.26))
    c = mc.mix(mc.math('MULTIPLY', K.attr(mc, 'cuff'), 0.5), c, (0.05, 0.13, 0.12))
    c = mc.mix(mc.math('MULTIPLY', ss(mc, 0.6, 0.38, pos(mc, 'Z')), ss(mc, 0.45, 0.7, noise(mc, 14.0, 6.0))), c, (0.04, 0.1, 0.09))   # salt and mud low down
    rough = mc.math('ADD', 0.52, mc.math('MULTIPLY', wear, 0.25))
    nm = mc.node('ShaderNodeNormalMap', uv_map='UVMap'); mc.link(mc.img(s5.mhmat('normalmapTexture'), 'Non-Color').outputs['Color'], nm.inputs['Color'])
    mc.link(mc.math('SUBTRACT', 1.0, K.attr(mc, 'skirt')), nm.inputs['Strength'])
    mc.finish(c, rough, 0.0, nm.outputs['Normal']); coat.data.materials.append(mc.m); solidify(coat, 0.003); hi.append((coat, wco))
    cy = float(np.median(coords(coat)[:, 1]))
    # ---------------- boots: brown leather, laced; trousers tucked in
    mb = Mat('boots'); c = mb.img(recolor(PX['boots'].mhmat('diffuseTexture'), (0.3, 0.15, 0.065), 'mara_boots_col')).outputs['Color']
    c = mb.mix(mb.math('MULTIPLY', ss(mb, 0.1, 0.02, pos(mb, 'Z')), ss(mb, 0.4, 0.65, noise(mb, 16.0, 6.0))), c, (0.09, 0.06, 0.04)); mb.finish(c, 0.5)
    px = PX['boots']; boots = make_mesh('hi_boots', PPw['boots'], px.F, loop_uv(px.VT, px.FT)); boots.data.materials.append(mb.m); hi.append((boots, WP['boots']))
    btop = np.percentile(coords(boots)[:, 2], 99.0); bb = bvh_of(PPw['boots'], px.F)
    S.tuck(trous, bb, btop, T)
    lace = Mat('laces').finish((0.06, 0.035, 0.02), 0.7); brass = Mat('brass')
    brass.finish(brass.mix(brass.math('MULTIPLY', ss(brass, 0.5, 0.72, noise(brass, 70.0, 5.0)), 0.7), (0.62, 0.44, 0.15), (0.2, 0.15, 0.07)), 0.32, 1.0)
    lbm, ebm = bmesh.new(), bmesh.new()
    for s, sx in (('l', 1), ('r', -1)):
        ax = T[f'{s}-ankle']; pts = []
        for j, zz in enumerate(np.linspace(0.075, btop - 0.012, 9)):
            for side in ((-1, 1) if j % 2 == 0 else (1, -1)):
                o_ = Vector((ax[0] + side * 0.013, -0.5, zz)); hit, nor, _, _ = bb.ray_cast(o_, Vector((0, 1, 0)), 1.0)
                if hit is not None: pts.append(hit + nor * 0.002); sphere(ebm, hit + nor * 0.001, 0.0022, seg=8, rings=5)
        for a_, b_ in zip(pts[:-1], pts[1:]): S.tube(lbm, [a_, (a_ + b_) / 2 + Vector((0, -0.002, 0)), b_], 0.0012, 0.0012, 4, cap=False)
    for nm_, bm_, mat in (('hi_laces', lbm, lace.m), ('hi_eyelets', ebm, brass.m)):
        o = mesh_from_bm(nm_, bm_, mat); hi.append((o, near_w(coords(o))))
    # ---------------- belt, buckle, buttons
    cb = joined_bvh([coat]); zw = 1.03
    belt_m = Mat('belt'); c = belt_m.mix(ss(belt_m, 0.45, 0.7, noise(belt_m, 40.0, 6.0)), (0.12, 0.06, 0.028), (0.06, 0.032, 0.016)); belt_m.finish(c, 0.55)
    rows = [ring(cb, 0.0, cy, (lambda th, d=d: zw + d), 72, 0.005) for d in (-0.02, 0.02)]
    belt = band_mesh('hi_belt', rows, belt_m.m); solidify(belt, 0.005); hi.append((belt, near_w(coords(belt))))
    mid = (rows[0][54] + rows[1][54]) / 2; bm = bmesh.new()
    for dx, dz, sx_, sz_ in ((0, 0.022, 0.06, 0.006), (0, -0.022, 0.06, 0.006), (0.028, 0, 0.006, 0.05), (-0.028, 0, 0.006, 0.05), (0, 0, 0.004, 0.044)):
        box(bm, Vector(mid) + Vector((dx, -0.007, dz)), (Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))), (sx_, sz_, 0.006))
    o = mesh_from_bm('hi_buckle', bm, brass.m); hi.append((o, near_w(coords(o))))
    bm = bmesh.new()
    for zz in (1.24, 1.14, 0.93, 0.82, 0.71, 0.6):
        for xx in (-0.062, 0.062):
            hit, nor, _, _ = cb.ray_cast(Vector((xx, -0.5, zz)), Vector((0, 1, 0)), 1.0)
            if hit is None: continue
            cylinder(bm, hit + nor * 0.003, nor, 0.0095, 0.004, 18); sphere(bm, hit + nor * 0.0045, 0.0075, (1, 0.5, 1), seg=14, rings=6)
    o = mesh_from_bm('hi_buttons', bm, brass.m); hi.append((o, near_w(coords(o))))
    # ---------------- scarf: red knit, wrapped twice round the neck, two fringed tails down her right front
    kn = knit_mat('knit', (0.2, 0.012, 0.012), (0.42, 0.03, 0.022))
    wraps = make_scarf_wraps(body, [coat, shirt], T, kn.m)
    for o in wraps: hi.append((o, near_w(coords(o))))
    tails = make_scarf_tails([coat, belt, shirt, body] + [o for o, _ in hi if o.name == 'hi_buttons'], T, kn.m)
    for o in tails: hi.append((o, near_w(coords(o))))
    # ---------------- eyes, brows, lashes, hair
    ey = Mat('eyes'); t = ey.img(os.path.join(P_, 'eyes', 'materials', 'green_eye.png')); ey.finish(K.eye_tone(ey, t.outputs['Color']), 0.06)
    px = PX['eyes']; fs = [i for i in range(len(px.F)) if not (px.VT[px.FT[i]][:, 0].mean() > 0.82 and px.VT[px.FT[i]][:, 1].mean() < 0.18)]
    o = make_mesh('hi_eyes', PPw['eyes'], [px.F[i] for i in fs], loop_uv(px.VT, [px.FT[i] for i in fs])); o.data.materials.append(ey.m); hi.append((o, WP['eyes']))
    px = PX['brows']; o = make_mesh('hi_brows', PPw['brows'], px.F, loop_uv(px.VT, px.FT)); o['tex'] = px.mhmat('diffuseTexture')
    import hairlib as HL_; HL_.snap_to(o, body)
    add_uv(o, 'skinUV', np.concatenate([(uvv[px.refs[f]] * px.wts[f][:, :, None]).sum(1) for f in [np.array(ff) for ff in px.F]]))
    for nm_ in ('scalp', 'cheek', 'freck', 'cphi', 'pol', 'hedge'): set_attr(o, nm_, np.zeros(len(px.V)))
    bw = Mat('brows'); t = bw.img(px.mhmat('diffuseTexture')); sk2 = bw.img(skin_png, uv='skinUV')
    bw.finish(bw.mix(t.outputs['Alpha'], sk2.outputs['Color'], (0.2, 0.08, 0.035)), 0.7); o.data.materials.append(bw.m); hi.append((o, WP['brows']))
    px = PX['lashes']; o = make_mesh('hi_lashes', PPw['lashes'], px.F, loop_uv(px.VT, px.FT))
    la = Mat('lashes'); t = la.img(px.mhmat('diffuseTexture')); la.finish((0.04, 0.025, 0.018), 0.6); la.link(t.outputs['Alpha'], la.bsdf.inputs['Alpha'])
    o.data.materials.append(la.m); hi.append((o, WP['lashes']))
    hair, bun = grow_bun_hair(body, scalp, eye)
    for o in (bun, hair): hi.append((o, rigid(len(o.data.vertices), 'head')))
    log('high model: %d objects, %d faces' % (len(hi), sum(len(o.data.polygons) for o, _ in hi)))
    return hi, T

def smooth_closed(R, passes):
    for _ in range(passes): R = 0.25 * np.roll(R, 1) + 0.5 * R + 0.25 * np.roll(R, -1)
    return R

def torus_band(name, path, hh, ht, mat, n_sec=16):
    """a soft roll of cloth along a closed path: an elliptical section hh tall and ht thick, knit UVs in metres"""
    n = len(path); c = path.mean(0); G = np.zeros((n_sec + 1, n + 1, 3))
    for i in range(n + 1):
        p = path[i % n]; t = path[(i + 1) % n] - path[(i - 1) % n]; t /= np.linalg.norm(t)
        out = np.array([p[0] - c[0], p[1] - c[1], 0.0]); out -= t * out.dot(t); out /= np.linalg.norm(out); up = np.cross(t, out)
        if up[2] < 0: up = -up
        for k in range(n_sec + 1):
            a = 2 * math.pi * k / n_sec; lump = 1 + 0.18 * math.sin(i * 0.55 + k * 0.4) * math.sin(i * 0.21)
            G[k, i] = p + out * ht * lump * math.cos(a) * (1 + 0.12 * math.sin(a)) + up * hh * math.sin(a) * (1 + 0.06 * math.sin(i * 0.37))
    return grid_mesh(name, G, mat)

def make_scarf_wraps(body, cloth, T, mat):
    """two rolls round the neck, the lower one drooping at the front. Each follows the neck at a fixed gap, and clears the
    coat collar where it stands closer; the radii are smoothed so the roll is round, not ruffled."""
    bb = bvh_of(coords(body), [list(p.vertices) for p in body.data.polygons]); cb = joined_bvh(cloth)
    nz = T['neck'][2]; ny = T['neck'][1] + 0.005; n = 72; out = []
    for k, (zc, droop, rise, hh, ht, gap) in enumerate(((nz - 0.058, 0.03, 0.045, 0.034, 0.013, 0.02), (nz - 0.006, 0.012, 0.02, 0.03, 0.012, 0.016))):
        R = np.zeros(n); Z = np.zeros(n); th = 2 * np.pi * np.arange(n) / n
        for i in range(n):
            d = Vector((math.cos(th[i]), math.sin(th[i]), 0)); Z[i] = zc - droop * max(0.0, -math.sin(th[i])) ** 1.5 + rise * max(0.0, math.sin(th[i])) ** 1.5
            c0 = Vector((0.0, ny, Z[i])); hit, _, _, _ = bb.ray_cast(c0 + d * 0.14, -d, 0.14)
            rb = (hit - c0).length if hit is not None else 0.06
            hc, _, _, _ = cb.ray_cast(c0 + d * 0.01, d, rb + 0.025)   # the collar, seen from inside the neck
            R[i] = min(rb + gap + 0.015, max(rb + gap, ((hc - c0).length + ht * 0.8) if hc is not None else 0.0))
        R = smooth_closed(R, 12)
        path = np.stack([R * np.cos(th), ny + R * np.sin(th), Z], 1)
        o = torus_band(f'hi_scarf_wrap{k}', path, hh, ht, mat); out.append(o)
    return out

def make_scarf_tails(under, T, mat):
    """two flat tails that start inside the lower roll and hang off her right chest. Each row lies just in front of the
    frontmost thing beneath it and, below the bust, keeps hanging forward (cloth does not follow the body back in)."""
    ub = joined_bvh(under); nz = T['neck'][2]; out = []; bm = bmesh.new()
    for k, (xc, w_, zb, extra) in enumerate(((-0.06, 0.11, 0.98, 0.0), (-0.1, 0.1, 1.1, 0.01))):
        zs = np.linspace(nz - 0.07, zb, 22); cols = 9; G = np.zeros((len(zs), cols, 3)); yrow = []
        for r, z in enumerate(zs):
            xs = np.linspace(xc - w_ / 2, xc + w_ / 2, cols) + 0.008 * math.sin(r * 0.35 + k * 2)
            ys = []
            for x in np.linspace(xs[0], xs[-1], 7):
                hit, _, _, _ = ub.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1.0)
                if hit is not None: ys.append(hit.y)
            yrow.append((min(ys) if ys else -0.12) - 0.008 - extra)
        y = np.array(yrow)
        for r in range(1, len(y)): y[r] = min(y[r], y[r - 1] + 0.12 * (zs[r - 1] - zs[r]))   # hangs, eases back slowly
        for _ in range(4): y[1:-1] = 0.25 * y[:-2] + 0.5 * y[1:-1] + 0.25 * y[2:]
        for r, z in enumerate(zs):
            xs = np.linspace(xc - w_ / 2, xc + w_ / 2, cols) + 0.008 * math.sin(r * 0.35 + k * 2); u = np.linspace(-1, 1, cols)
            G[r] = np.stack([xs, y[r] - 0.004 * (1 - u ** 2), np.full(cols, z)], 1)
        o = grid_mesh(f'hi_scarf_tail{k}', G, mat); solidify(o, 0.006); out.append(o)
        for j in range(cols * 2 - 1):
            t = j / (cols * 2 - 2); p0 = Vector(G[-1, 0] + (G[-1, -1] - G[-1, 0]) * t)
            L = RNG.uniform(0.035, 0.05); S.tube(bm, [p0 + Vector((0, 0, 0.004)), p0 + Vector((RNG.normal(0, 0.002), -0.001, -L * 0.5)), p0 + Vector((RNG.normal(0, 0.004), -0.002, -L))], 0.0026, 0.0018, 5)
    out.append(mesh_from_bm('hi_scarf_fringe', bm, mat)); return out

def slerp(a, b, t):
    c = max(-1.0, min(1.0, a.dot(b))); om = math.acos(c)
    if om < 1e-5: return a.copy()
    return (a * math.sin((1 - t) * om) + b * math.sin(t * om)) / math.sin(om)

def grow_bun_hair(body, scalp, eye):
    """auburn hair combed back over the scalp into a coiled bun at the back of the crown, and two loose tendrils by the ears.
    Each strand follows the head along the arc from its root toward the bun's foot, a few millimetres off the scalp.
    The bun is ~450 coiled strands wound round its centre, over a solid core (the core is also the game's bun)."""
    P = coords(body); bvh = bvh_of(P, [list(p.vertices) for p in body.data.polygons])
    hc = Vector(eye) + Vector((0, 0.035, 0.012))
    def surf(d, off):
        hit, nor, _, _ = bvh.ray_cast(hc + d * 0.35, -d, 0.35)
        return (hit + nor * off) if hit is not None else hc + d * 0.1
    dB = Vector((0, 0.9, 0.45)).normalized(); foot = surf(dB, 0.0); B = foot + dB * 0.02
    e1 = Vector((1, 0, 0)); e2 = dB.cross(e1).normalized()
    rel = P - np.array(eye); cand = np.nonzero((scalp > 0.08) & ((rel[:, 2] > 0.028) | (rel[:, 1] > 0.075)))[0]   # none from below the ear tops: they would ride over the ear
    pr = scalp[cand] ** 3; pr /= pr.sum()
    bm = bmesh.new(); L_hv = bm.verts.layers.float.new('hv'); L_t = bm.verts.layers.float.new('t')
    def add(pts, r0, r1, hv):
        vs = tube(bm, pts, r0, r1, 3)
        for k, v in enumerate(vs): v[L_hv] = hv; v[L_t] = min(1.0, (k // 3) / (len(pts) - 1))
    n_str = 5200
    for s in range(n_str):
        i = cand[RNG.choice(len(cand), p=pr)]; p0 = Vector(P[i]) + Vector(RNG.normal(0, 0.0025, 3))
        d0 = (p0 - hc).normalized(); ang = RNG.uniform(0, 2 * math.pi); tgt = foot + (e1 * math.cos(ang) + e2 * math.sin(ang)) * RNG.uniform(0.012, 0.022)
        d1 = (tgt - hc).normalized(); lay = RNG.uniform(0.0, 0.0035); seg = 16; pts = []; ph = RNG.uniform(0, 6.28)
        side = d0.cross(d1).normalized() if d0.cross(d1).length > 1e-6 else e1
        for j in range(seg + 1):
            t = j / seg; d = slerp(d0, d1, t); p = surf(d, -0.0015 if j == 0 else 0.0012 + (lay + 0.002 * math.sin(math.pi * t)) * min(1.0, t * 4))
            pts.append(p + side * 0.0012 * math.sin(t * 9 + ph))
        add(pts, RNG.uniform(0.00035, 0.0005), 0.00025, RNG.uniform())
        if s % 16 == 0: CARDS['scalp'].append([p + (p - hc).normalized() * 0.0025 for p in pts])   # the game's cards, just off the strands
    # the bun: a rope of hair wound in a flat spiral round the axis dB, three turns from the rim in to a domed centre;
    # each strand runs along the rope, twisted round its centreline. The core under it is the game's bun.
    C0 = foot + dB * 0.006; core_bm = bmesh.new(); sphere(core_bm, C0, 0.032, seg=24, rings=14)
    for v in core_bm.verts:
        r = v.co - C0; along = r.dot(dB); v.co = C0 + (r - dB * along) + dB * along * 0.75
    turns = 2.6; nst = 700; m = 140; Rm = 0.036
    def rope_c(u):   # u 0..1 from the rim inward
        th = 2 * math.pi * turns * u; rho = Rm * (1 - 0.82 * u); h = 0.026 * math.sqrt(max(0.0, 1 - (rho / Rm) ** 2))
        q = foot + (e1 * math.cos(th) + e2 * math.sin(th)) * rho   # on the scalp, then domed up off it
        return surf((q - hc).normalized(), 0.0095) + dB * h
    for c in range(nst):
        rr = 0.0085 * math.sqrt(RNG.uniform()); ph = RNG.uniform(0, 6.28); u0 = RNG.uniform(0, 0.1); u1 = RNG.uniform(0.85, 1.0); pts = []
        for j in range(m):
            u = u0 + (u1 - u0) * j / (m - 1); p = rope_c(u); pn = rope_c(min(1.0, u + 0.004)); t = (pn - p).normalized()
            a1 = t.cross(dB).normalized(); a2 = t.cross(a1)
            ang = ph + u * 2 * math.pi * turns * 1.3; pts.append(p + (a1 * math.cos(ang) + a2 * math.sin(ang)) * rr * (1 - 0.45 * u))
        add(pts, 0.0007, 0.0005, RNG.uniform())
        if c % 7 == 0: CARDS['bun'].append([p + (p - C0).normalized() * 0.002 for p in pts])
    CARDS['centre'] = Vector(hc); CARDS['bun_c'] = Vector(C0)
    o = mesh_from_bm('hi_hair', bm, None)
    M = Mat('hair'); a = K.attr(M, 'hv'); t = K.attr(M, 't')
    col = M.mix(a, (0.2, 0.055, 0.022), (0.11, 0.03, 0.013))
    col = M.mix(M.math('MULTIPLY', ss(M, 0.6, 0.9, noise(M, 40.0, 3.0)), 0.4), col, (0.33, 0.1, 0.04))   # coppery lights
    col = M.mix(M.math('MULTIPLY', ss(M, 0.3, 0.0, t), 0.5), col, (0.06, 0.02, 0.01))
    M.finish(col, 0.52); o.data.materials.append(M.m)
    core = mesh_from_bm('hi_bun', core_bm, None)
    # the bun core: a spiral groove where the rope's turns meet, fine strands along the turns
    Pc = coords(core); q = Pc - np.array(foot); al = q @ np.array(dB); rp = q - np.outer(al, np.array(dB))
    rho = np.linalg.norm(rp, axis=1); phi = np.arctan2(rp @ np.array(e2), rp @ np.array(e1))
    set_attr(core, 'cs', (Rm - rho) / (Rm * 0.82 / turns) - phi / (2 * np.pi)); set_attr(core, 'cphi', phi)
    Mc2 = Mat('buncore2'); cs = K.attr(Mc2, 'cs'); g = Mc2.math('ABSOLUTE', Mc2.math('SUBTRACT', Mc2.math('FRACT', cs), 0.5)); groove = ss(Mc2, 0.5, 0.25, g)
    st = streaks(Mc2, K.attr(Mc2, 'cphi'), cs, 70.0)
    col = Mc2.mix(st, (0.13, 0.036, 0.015), (0.3, 0.09, 0.035)); col = Mc2.mix(Mc2.math('MULTIPLY', Mc2.math('SUBTRACT', 1.0, groove), 0.8), col, (0.035, 0.012, 0.006))
    bp = Mc2.node('ShaderNodeBump', i_Strength=0.6, i_Distance=0.004); Mc2.link(groove, bp.inputs['Height'])
    Mc2.finish(col, 0.5, 0.0, bp.outputs['Normal']); core.data.materials.append(Mc2.m)
    # comb coordinates on the body for the painted hair: angle round the bun's axis, and angle from it
    q = P - np.array(hc); qd = q / np.linalg.norm(q, axis=1, keepdims=True); ax = np.array((foot - hc).normalized())
    pr_ = qd - np.outer(qd @ ax, ax); a1 = np.array(e1); a2 = np.cross(ax, a1)
    set_attr(body, 'cphi', np.arctan2(pr_ @ a2, pr_ @ a1)); set_attr(body, 'pol', np.arccos(np.clip(qd @ ax, -1, 1))); set_attr(body, 'hedge', sm(0.1, 0.4, scalp))
    log('hair: %d strands, %d faces' % (n_str + nst, len(o.data.polygons)))
    return o, core

def streaks(M, phi, along, k):
    """fine hair streaks: noise stretched along `along`, tight across `phi`"""
    v = M.node('ShaderNodeCombineXYZ'); M.link(M.math('MULTIPLY', phi, k), v.inputs['X']); M.link(M.math('MULTIPLY', along, 3.0), v.inputs['Y'])
    n = M.node('ShaderNodeTexNoise', i_Scale=1.0, i_Detail=6.0, i_Roughness=0.6); M.link(v.outputs[0], n.inputs['Vector'])
    return ss(M, 0.3, 0.7, n.outputs['Fac'])

import charlib as C
C.VIEWS['headside'] = ((0.62, 0.05, 1.74), (0, 0.04, 1.72), 75, (720, 720)); C.VIEWS['headback'] = ((-0.25, 0.62, 1.78), (0, 0.04, 1.71), 75, (720, 720))

def render_showcase(prefix, hi):
    for o, _ in hi:
        if o.name in K.arg('--hide', '').split(','): o.hide_render = True
    out = K.render(prefix, tuple(K.arg('--views', 'body,back,face,face34,torso,legs').split(',')))
    for o, _ in hi: o.hide_render = False
    return out

CARDS = {'scalp': [], 'bun': []}
def hair_cards():
    """the game's hair: cards combed back over the painted scalp, and cards wound along the bun's rope"""
    import hairlib as HL
    atlas = HL.strand_atlas(os.path.join(OUT, 'mara_hair_cards.png'), (0.075, 0.02, 0.009), (0.24, 0.07, 0.03), wave=(0.8, 2.0),
                            spread=0.12, short=0.12, strands=150, thick=(0.6, 1.1), seed=21)
    a = HL.card_mesh('cards_scalp', CARDS['scalp'], CARDS['centre'], atlas, width=(0.024, 0.016), roll=0.15, normal_bias=0.5, segs=10, seed=4)
    b = HL.card_mesh('cards_bun', CARDS['bun'], CARDS['bun_c'], atlas, width=(0.016, 0.013), roll=0.2, normal_bias=0.5, segs=36, seed=6)
    return [a, b, HL.brow_cards(atlas, n=180, width=(0.0019, 0.0008), length=(0.0055, 0.0085), rise=0.6, vspan=0.95, jitter=0.06)]   # brows combed: low jitter, strands long enough to overlap into strokes

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    hi, T = build_high(); K.cloth_folds(T)
    if STAGE == 'look':
        if K.arg('--shell', '') or K.arg('--game', ''):   # the game's hair: the painted scalp and the cards, strands off
            bpy.data.objects['hi_hair'].hide_render = True; hair_cards()
        log('rendered', render_showcase(os.path.join(OUT, 'mara_look'), hi)); return
    log('rendered', render_showcase(os.path.join(OUT, 'mara_high'), hi))
    skip = ('hi_hair', 'hi_lashes')   # fine strands and alpha cards: baked onto the head, not modelled in the game mesh
    low = K.game_mesh([x for x in hi if x[0].name not in skip], T, int(K.arg('--tris', 42000)))
    maps = K.bake_all(low, [o for o, _ in hi if o.name not in skip], int(K.arg('--size', 2048)), int(K.arg('--samples', 16)))
    K.finish(low, maps, hi, cards=hair_cards())
    log('rendered', K.render(os.path.join(OUT, TAG + '_mh'), ('body', 'back', 'face', 'face34')))

if __name__ == '__main__':
    main()
