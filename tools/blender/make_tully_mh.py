"""Tully Roe (survivor slot 3, green), the young fisherman, rebuilt on the CC0 MakeHuman body: a young man with a tanned,
wind-burnt face, stubble and short brown hair; a cream cable-knit sweater (rope cables, ribbed neck and cuffs); green
rubber chest waders with braces and buckles, wet and muddy toward the feet, running into green rubber boots; an olive
waxed-canvas bucket hat with a stitched brim.
    blender -b --factory-startup --python tools/blender/make_tully_mh.py -- [--stage look|full] [--out <dir>] [--views ...] [--hide a,b] [--game 1]
Uses make_hank_mh.py's pipeline and helpers from make_scientist.py, make_mara_mh.py and make_fenwick_mh.py."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, kdtree
import mhlib as H
import make_hank_mh as K
import make_scientist as S
import make_mara_mh as MR
import make_fenwick_mh as FW
from make_hank_mh import Mat, make_mesh, loop_uv, add_uv, coords, BN, F32, log
from make_scientist import sm, bvh_of, mesh_from_bm, solidify, set_attr, noise, ss, pos, recolor, normal_map, tube, cylinder, sphere
from make_mara_mh import joined_bvh, grid_mesh, vnormals, smooth_closed
from make_fenwick_mh import wnoise, stretched_noise, parts, grow_clumps

TAG = 'survivor_3'
K.TAG = TAG; K.GLB = os.path.join(K.ROOT, 'public', 'models', 'characters', f'{TAG}.glb')
OUT = K.OUT = S.OUT = MR.OUT = FW.OUT = os.path.abspath(K.arg('--out', os.path.join(K.ROOT, 'tools', 'blender', 'survivors')))
STAGE = K.arg('--stage', 'full')
HEIGHT = 1.79
P_ = H.PACK
RNG = np.random.RandomState(31)
GREEN = (0.05, 0.15, 0.06)

def uv_scale(o):
    """metres per UV unit along u and along v (median over the faces), so a pattern can be laid out in metres on a garment"""
    me = o.data; uv = np.array([d.uv[:] for d in me.uv_layers['UVMap'].data]); P = coords(o); ku, kv = [], []
    for p in me.polygons:
        ls = list(range(p.loop_start, p.loop_start + p.loop_total)); vs = list(p.vertices)
        for a in range(len(ls)):
            b = (a + 1) % len(ls); du = uv[ls[b]] - uv[ls[a]]; d3 = np.linalg.norm(P[vs[b]] - P[vs[a]])
            if abs(du[0]) > 4 * abs(du[1]) and abs(du[0]) > 1e-5: ku.append(d3 / abs(du[0]))
            if abs(du[1]) > 4 * abs(du[0]) and abs(du[1]) > 1e-5: kv.append(d3 / abs(du[1]))
    return float(np.median(ku)), float(np.median(kv))

def knit_uv(o, W, T, ny):
    """a 'knit' UV layer in metres: x round the body (torso) or the arm (sleeves), y down it; seams at the back and under
    the arms, where a sweater has them"""
    P = coords(o); lb = np.array(BN)[W.argmax(1)]; UV = np.zeros((len(P), 2)); arm = np.zeros(len(P), bool)
    for i, p in enumerate(P):
        b = lb[i]
        if b in ('lupper', 'lfore', 'lhand', 'rupper', 'rfore', 'rhand'):
            s = b[0]; sh = np.array(T[f'{s}-shoulder']); ax = np.array(T[f'{s}-hand']) - sh; ax /= np.linalg.norm(ax)
            e1 = np.cross(ax, (0, 1, 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1); r = p - sh; t = r @ ax; q = r - ax * t
            UV[i] = (math.atan2(q @ e2, q @ e1) * 0.05, -t); arm[i] = True
        else:
            UV[i] = (math.atan2(p[0], -(p[1] - ny)) * 0.15, -p[2])
    me = o.data; lay = me.uv_layers.new(name='knit'); L = np.zeros((len(me.loops), 2))
    for poly in me.polygons:
        vs = list(poly.vertices); u = UV[vs, 0].copy(); per = (0.05 if arm[vs[0]] else 0.15) * 2 * math.pi
        if u.max() - u.min() > per / 2: u[u < u.mean()] += per
        for k, li in enumerate(range(poly.loop_start, poly.loop_start + poly.loop_total)): L[li] = (u[k], UV[vs[k], 1])
    lay.data.foreach_set('uv', L.ravel().astype(F32))

def cable_knit(name, ku, kv, c0, c1):
    """an Aran sweater: rope cables (two strands crossing) 4 cm apart down the garment's v direction, purl channels between,
    fine stitch grain; from UVs in metres"""
    M = Mat(name); s = M.node('ShaderNodeSeparateXYZ'); M.link(M.node('ShaderNodeUVMap', uv_map='knit').outputs[0], s.inputs[0])
    u = s.outputs['X']; v = s.outputs['Y']   # metres: u round, v down
    su = M.math('FRACT', M.math('MULTIPLY', u, 25.0))            # 4 cm columns
    wav = M.math('MULTIPLY', M.math('SINE', M.math('MULTIPLY', v, 2 * math.pi / 0.05)), 0.22)
    d1 = M.math('ABSOLUTE', M.math('SUBTRACT', M.math('SUBTRACT', su, 0.5), wav)); d2 = M.math('ABSOLUTE', M.math('ADD', M.math('SUBTRACT', su, 0.5), wav))
    rope = M.math('MAXIMUM', ss(M, 0.2, 0.06, d1), ss(M, 0.2, 0.06, d2))
    chan = ss(M, 0.12, 0.04, M.math('ABSOLUTE', M.math('SUBTRACT', su, 0.0))); chan = M.math('MAXIMUM', chan, ss(M, 0.88, 0.96, su))
    grain = M.math('MULTIPLY', ss(M, 0.3, 0.7, M.math('ABSOLUTE', M.math('SUBTRACT', M.math('FRACT', M.math('MULTIPLY', v, 260.0)), 0.5))), 0.25)
    h = M.math('ADD', M.math('SUBTRACT', rope, M.math('MULTIPLY', chan, 0.6)), grain)
    col = M.mix(ss(M, -0.3, 1.0, h), c0, c1)
    col = M.mix(M.math('MULTIPLY', ss(M, 0.55, 0.8, noise(M, 9.0, 5.0)), 0.3), col, (0.4, 0.36, 0.28))   # wear and grime
    bp = M.node('ShaderNodeBump', i_Strength=0.9, i_Distance=0.004); M.link(h, bp.inputs['Height'])
    return M.finish(col, 0.92, 0.0, bp.outputs['Normal'])

def rib_mat(name, c0, c1):
    M = Mat(name); s = M.node('ShaderNodeSeparateXYZ'); M.link(M.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0], s.inputs[0])
    r = ss(M, 0.15, 0.45, M.math('ABSOLUTE', M.math('SUBTRACT', M.math('FRACT', M.math('MULTIPLY', s.outputs['X'], 220.0)), 0.5)))
    bp = M.node('ShaderNodeBump', i_Strength=0.8, i_Distance=0.002); M.link(r, bp.inputs['Height'])
    return M.finish(M.mix(r, c0, c1), 0.92, 0.0, bp.outputs['Normal'])

def bucket_hat(bb, hc, eye):
    """an olive waxed-canvas bucket hat: a crown tapering to a flat top round the skull above the band line (tilted back a
    little), and a brim sloping down all round, with rings of stitching"""
    zb = eye[2] + 0.062; na = 96; th = math.pi + 2 * np.pi * np.arange(na + 1) / na   # closes at the back
    R = np.zeros(na + 1)
    for i, a in enumerate(th):   # the head's outline just above the band line, from outside
        d = Vector((math.sin(a), -math.cos(a), 0)); z = zb + 0.012 - 0.012 * max(0.0, -math.cos(a))
        o = Vector((0, hc.y, z)) + d * 0.3; hit, _, _, _ = bb.ray_cast(o, -d, 0.3)
        R[i] = ((hit - Vector((0, hc.y, z))).length if hit is not None else 0.09) + 0.011
    R[:-1] = smooth_closed(R[:-1], 6); R[-1] = R[0]
    tilt = lambda a: -0.012 * max(0.0, -math.cos(a))   # lower at the back
    rows = []
    for j, (t, sc) in enumerate(((0.0, 1.0), (0.25, 0.985), (0.5, 0.965), (0.75, 0.94), (0.9, 0.925), (1.0, 0.91))):
        rows.append([(math.sin(a) * R[i] * sc, hc.y - math.cos(a) * R[i] * sc, zb + tilt(a) + 0.085 * t) for i, a in enumerate(th)])
    for t in (0.75, 0.5, 0.25, 0.02):   # the flat top, a slight dome
        rows.append([(math.sin(a) * R[i] * 0.91 * t, hc.y - math.cos(a) * R[i] * 0.91 * t, zb + tilt(a) * t + 0.085 + 0.006 * (1 - t * t)) for i, a in enumerate(th)])
    G = np.array(rows)
    m = Mat('canvas'); col = m.mix(ss(m, 0.3, 0.7, noise(m, 400.0, 2.0)), (0.075, 0.075, 0.035), (0.12, 0.115, 0.055))
    col = m.mix(m.math('MULTIPLY', ss(m, 0.55, 0.8, noise(m, 8.0, 5.0)), 0.5), col, (0.16, 0.15, 0.09))   # wax worn pale
    s = m.node('ShaderNodeSeparateXYZ'); m.link(m.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0], s.inputs[0])
    stitch = ss(m, 0.12, 0.0, m.math('ABSOLUTE', m.math('SUBTRACT', m.math('FRACT', m.math('MULTIPLY', s.outputs['Y'], 125.0)), 0.5)))
    col = m.mix(m.math('MULTIPLY', stitch, 0.6), col, (0.05, 0.05, 0.025))
    weave = noise(m, 900.0, 1.0); hgt = m.math('SUBTRACT', m.math('MULTIPLY', weave, 0.3), m.math('MULTIPLY', stitch, 0.7))
    bp = m.node('ShaderNodeBump', i_Strength=0.6, i_Distance=0.0015); m.link(hgt, bp.inputs['Height']); m.finish(col, 0.6, 0.0, bp.outputs['Normal'])
    crown = grid_mesh('hi_hat', G, m.m)
    # brim: from the band outward and down, a little wavy
    B = []
    for k, w in enumerate(np.linspace(0, 1, 7)):
        B.append([(math.sin(a) * (R[i] + 0.002 + 0.058 * w), hc.y - math.cos(a) * (R[i] + 0.002 + 0.058 * w),
                   zb + tilt(a) + 0.002 - 0.026 * w - 0.006 * w * w * (1 + 0.5 * math.sin(a * 3 + 0.7))) for i, a in enumerate(th)])
    brim = grid_mesh('hi_brim', np.array(B), m.m)
    for o in (crown, brim): solidify(o, 0.003)
    # a band round the crown's foot
    band = grid_mesh('hi_hatband', np.array([[(math.sin(a) * (R[i] + 0.0025), hc.y - math.cos(a) * (R[i] + 0.0025), zb + tilt(a) + dz) for i, a in enumerate(th)] for dz in (0.003, 0.02)]),
                     Mat('hatband').finish((0.07, 0.06, 0.04), 0.6).m)
    solidify(band, 0.002)
    return [crown, brim, band]

# ------------------------------------------------------------------ the build
def build_high():
    V, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(V, {'caucasian': 1.0}, {'young': 0.85, 'old': 0.15}, {'averagemuscle': 0.5, 'maxmuscle': 0.5}, {'averageweight': 0.7, 'minweight': 0.3})
    groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    fb = [i for i, g in enumerate(G) if g == 'body']; bi = np.unique(np.concatenate([np.array(F[i]) for i in fb]))
    P0 = H.to_blender(M); z0 = P0[bi, 2].min(); k = HEIGHT / (P0[bi, 2].max() - z0)
    def conv(X): Q = H.to_blender(X); Q[:, 2] -= z0; return Q * k
    P = conv(M); J = H.joints(P, groups)
    PX = {n: H.Proxy(os.path.join(P_, *rel)) for n, rel in {
        'suit3': ('clothes', 'male_casualsuit03', 'male_casualsuit03.mhclo'), 'work': ('clothes', 'male_worksuit01', 'male_worksuit01.mhclo'),
        'boots': ('clothes', 'shoes03', 'shoes03.mhclo'), 'eyes': ('eyes', 'high-poly', 'high-poly.mhclo'),
        'brows': ('eyebrows', 'eyebrow005', 'eyebrow005.mhclo'), 'lashes': ('eyelashes', 'eyelashes01', 'eyelashes01.mhclo')}.items()}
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
    d_ = os.path.join(P_, 'skins', 'young_caucasian_male'); skin_png = os.path.join(d_, sorted(f for f in os.listdir(d_) if f.endswith('.png'))[0])

    # ---------------- body: head, neck, hands
    dele = PX['suit3'].delete | PX['work'].delete | PX['boots'].delete
    keep = [i for i in fb if not any(v in dele for v in F[i])]
    idx = np.unique(np.concatenate([np.array(F[i]) for i in keep])); rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx))
    body = make_mesh('hi_body', Pw[idx], [[int(rm[v]) for v in F[i]] for i in keep], loop_uv(VT, [FT[i] for i in keep])); hi.append((body, W[idx]))
    Pb = Pw[idx]; q = Pb - eye; x, y, z = q[:, 0], q[:, 1], q[:, 2]; headv = np.isin(lbl[idx], ['head', 'neck'])
    mouth = sm(0.028, 0.02, np.abs(x)) * sm(-0.09, -0.084, z) * sm(-0.058, -0.064, z)
    stub = headv * np.maximum.reduce([sm(-0.048, -0.062, z) * sm(0.03, 0.0, y) * sm(0.085, 0.07, np.abs(x)), sm(-0.045, -0.058, z) * sm(-0.045, -0.06, y) * sm(0.04, 0.03, np.abs(x)),
                                      sm(-0.1, -0.125, z) * sm(0.01, -0.02, y)]) * (1 - mouth) * sm(-0.17, -0.14, z)
    ear = sm(0.058, 0.068, np.abs(x)) * sm(0.05, 0.035, np.abs(y - 0.035)) * sm(0.006, 0.0, np.abs(z + 0.01) - 0.03)   # the ear only, not the head above it
    hl = np.interp(y, [-0.1, -0.075, -0.045, 0.035, 0.07, 0.1], [0.056, 0.05, 0.014, 0.014, -0.058, -0.066]) + 0.006 * (np.abs(x) < 0.03) * (y < -0.07)
    scalp = headv * np.clip(sm(hl - 0.005, hl + 0.01, z) * (1 - ear), 0, 1)   # one hairline: mid-forehead, over the ears, down to the nape
    cheek = headv * sm(0.03, 0.0, np.sqrt(((np.abs(x) - 0.042) / 1.2) ** 2 + ((y + 0.075) / 1.5) ** 2 + ((z + 0.03) / 1.0) ** 2))
    nose = headv * sm(0.02, 0.0, np.sqrt(x ** 2 + ((y + 0.1) / 1.2) ** 2 + ((z + 0.04) / 1.3) ** 2))
    for nm_, v_ in (('stub', stub), ('scalp', scalp), ('cheek', np.maximum(cheek, nose))): set_attr(body, nm_, v_)
    sk = Mat('skin_tully'); a = sk.img(skin_png); c = a.outputs['Color']
    c = sk.mix(0.25, c, (0.5, 0.3, 0.2))   # tanned
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'cheek'), 0.45), c, (0.55, 0.2, 0.15))   # wind-burnt cheeks and nose
    grain = ss(sk, 0.5, 0.62, noise(sk, 1400.0, 1.0)); c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'stub'), sk.math('ADD', 0.35, sk.math('MULTIPLY', grain, 0.5))), c, (0.07, 0.045, 0.03))
    hs = ss(sk, 0.35, 0.65, noise(sk, 1100.0, 2.0)); hcol = sk.mix(hs, (0.025, 0.015, 0.008), (0.075, 0.045, 0.024))   # short-cropped: fine grain
    hcol = sk.mix(sk.math('MULTIPLY', ss(sk, 0.4, 0.7, noise(sk, 25.0, 2.0)), 0.3), hcol, (0.1, 0.065, 0.035))
    c = sk.mix(sk.math('MULTIPLY', K.attr(sk, 'scalp'), 0.95), c, hcol)   # short brown hair, combed back (shows under the hat)
    bwl = sk.node('ShaderNodeRGBToBW'); sk.link(a.outputs['Color'], bwl.inputs[0]); bp = sk.node('ShaderNodeBump', i_Strength=0.25, i_Distance=0.001); sk.link(bwl.outputs[0], bp.inputs['Height'])
    sk.finish(*K.skin_micro(sk, c, eye, age=0.15, rough=0.5, normal=bp.outputs['Normal'], hair=K.attr(sk, 'scalp'))); body.data.materials.append(sk.m)

    def part_obj(name, n, fids, mat):
        px = PX[n]; idx_ = np.unique(np.concatenate([np.array(px.F[i]) for i in fids])); rm_ = -np.ones(len(px.V), np.int64); rm_[idx_] = np.arange(len(idx_))
        o = make_mesh(name, PPw[n][idx_], [[int(rm_[v]) for v in px.F[i]] for i in fids], loop_uv(px.VT, [px.FT[i] for i in fids]))
        if mat is not None: o.data.materials.append(mat)
        return o, WP[n][idx_]
    def ztop(n, fs): return PPw[n][np.unique(np.concatenate([np.array(PX[n].F[i]) for i in fs]))][:, 2].max()
    # ---------------- sweater: the long-sleeved shirt, thickened; collar cut for a ribbed crew neck; cable knit
    s3 = PX['suit3']; p3 = parts(s3); shirt_ids = max(p3, key=lambda fs: ztop('suit3', fs))
    sw, wsw = part_obj('hi_sweater', 'suit3', shirt_ids, None)
    nzc = T['neck'][2] - 0.025
    bm = bmesh.new(); bm.from_mesh(sw.data); bm.faces.ensure_lookup_table()
    cut = [f for f in bm.faces if f.calc_center_median().z > nzc and abs(f.calc_center_median().x) < 0.11]
    lo = [f for f in bm.faces if f.calc_center_median().z < 1.04 and abs(f.calc_center_median().x) < 0.2]   # under the waders
    bmesh.ops.delete(bm, geom=list(set(cut + lo)), context='FACES'); bm.verts.ensure_lookup_table()
    keepv = np.array([v.index for v in bm.verts]); bm.to_mesh(sw.data); bm.free()
    old = PPw['suit3']; px = s3; idx_ = np.unique(np.concatenate([np.array(px.F[i]) for i in shirt_ids])); wsw = WP['suit3'][idx_]
    Psw = coords(sw); kdw = kdtree.KDTree(len(idx_))
    for j, i in enumerate(idx_): kdw.insert(old[i], j)
    kdw.balance(); wsw = np.array([wsw[kdw.find(p)[1]] for p in Psw], F32)
    N = vnormals(sw); Psw = Psw + N * 0.005; sw.data.vertices.foreach_set('co', Psw.ravel()); sw.data.update()
    knit_uv(sw, wsw, T, T['neck'][1]); kn = cable_knit('aran', 1.0, 1.0, (0.42, 0.37, 0.28), (0.72, 0.66, 0.53)); sw.data.materials.append(kn.m)
    solidify(sw, 0.004); hi.append((sw, wsw))
    rib = rib_mat('rib', (0.45, 0.4, 0.31), (0.68, 0.62, 0.5))
    swb = joined_bvh([sw]); nb = bvh_of(coords(body), [list(p.vertices) for p in body.data.polygons])
    ny = T['neck'][1]; th = 2 * np.pi * np.arange(72) / 72; Rn = np.zeros(72)
    for i, a_ in enumerate(th):
        d = Vector((math.cos(a_), math.sin(a_), 0)); c0 = Vector((0, ny, nzc + 0.004)); hit, _, _, _ = nb.ray_cast(c0 + d * 0.14, -d, 0.14)
        Rn[i] = ((hit - c0).length if hit is not None else 0.06) + 0.009
    Rn = smooth_closed(Rn, 8); path = np.stack([Rn * np.cos(th), ny + Rn * np.sin(th), np.full(72, nzc + 0.004) - 0.018 * np.maximum(0, -np.sin(th)) ** 2], 1)
    collar = MR.torus_band('hi_collar', path, 0.016, 0.0075, rib.m); hi.append((collar, near_w(coords(collar))))
    # cuffs: ribbed rolls round the sleeve ends
    for s, sx in (('l', 1), ('r', -1)):
        ends = [p for p in coords(sw) if sx * p[0] > 0.18 and p[2] < 1.12]
        if not ends: continue
        ends = np.array(ends); lowz = np.percentile(ends[:, 2], 4); ring_pts = ends[ends[:, 2] < lowz + 0.02]
        cc = ring_pts.mean(0); hd = Vector(T[f'{s}-hand']) - Vector(cc); ax = hd.normalized(); e1 = ax.cross(Vector((0, 1, 0))).normalized(); e2 = ax.cross(e1)
        rr = float(np.mean(np.linalg.norm((ring_pts - cc) - np.outer((ring_pts - cc) @ np.array(ax), np.array(ax)), axis=1))) + 0.002
        pth = np.array([np.array(Vector(cc) + ax * 0.012 + (e1 * math.cos(t) + e2 * math.sin(t)) * rr) for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)])
        cf = MR.torus_band(f'hi_cuff_{s}', pth, 0.014, 0.006, rib.m); hi.append((cf, near_w(coords(cf))))
    # ---------------- waders: the work suit's bib overalls in green rubber, kept over the sweater, into green boots
    wk = PX['work']; pw = parts(wk); wad_ids = max(pw, key=lambda fs: np.ptp(PPw['work'][np.unique(np.concatenate([np.array(wk.F[i]) for i in fs]))][:, 2]))
    buckle_ids = [i for fs in pw if len(fs) < 80 and len(fs) > 10 for i in fs]
    wad, wwd = part_obj('hi_waders', 'work', wad_ids, None)
    Pq = coords(wad); moved = 0
    for i, p in enumerate(Pq):
        if p[2] < 0.9: continue
        loc, nor, _, d = swb.find_nearest(Vector(p), 0.03)
        if loc is not None and (Vector(p) - loc).dot(nor) < 0.006: Pq[i] = np.array(loc + nor * 0.006); moved += 1
    wad.data.vertices.foreach_set('co', Pq.ravel()); wad.data.update(); log('waders kept over the sweater: %d vertices moved' % moved)
    rb = Mat('rubber'); c = rb.img(recolor(wk.mhmat('diffuseTexture'), GREEN, 'tully_waders_col', 32)).outputs['Color']
    zz = rb.math('ADD', pos(rb, 'Z'), rb.math('MULTIPLY', noise(rb, 5.0, 3.0), 0.06))
    wet = ss(rb, 0.55, 0.35, zz)
    c = rb.mix(rb.math('MULTIPLY', wet, rb.math('MULTIPLY', ss(rb, 0.45, 0.68, noise(rb, 11.0, 6.0)), 0.85)), c, (0.08, 0.06, 0.035))   # mud
    c = rb.mix(rb.math('MULTIPLY', ss(rb, 0.68, 0.82, noise(rb, 40.0, 4.0)), 0.35), c, (0.16, 0.2, 0.14))   # scuffs and dried spray
    rough = rb.math('ADD', 0.5, rb.math('MULTIPLY', ss(rb, 0.68, 0.82, noise(rb, 40.0, 4.0)), 0.25))
    rough = rb.math('SUBTRACT', rough, rb.math('MULTIPLY', wet, 0.15))
    rb.finish(c, rough, 0.0, normal_map(rb, wk.mhmat('normalmapTexture'))); wad.data.materials.append(rb.m); solidify(wad, 0.003); hi.append((wad, wwd))
    if buckle_ids:
        bk = Mat('buckles'); bk.finish(bk.mix(ss(bk, 0.4, 0.7, noise(bk, 80.0, 4.0)), (0.35, 0.36, 0.36), (0.6, 0.6, 0.58)), 0.35, 1.0)
        o, wb_ = part_obj('hi_buckles', 'work', buckle_ids, bk.m); hi.append((o, wb_))
    bt = Mat('wader_boots'); c = bt.mix(ss(bt, 0.4, 0.7, noise(bt, 30.0, 4.0)), (GREEN[0] * 0.38, GREEN[1] * 0.38, GREEN[2] * 0.38), (GREEN[0] * 0.55, GREEN[1] * 0.55, GREEN[2] * 0.55))   # the waders' rubber
    c = bt.mix(ss(bt, 0.05, 0.035, pos(bt, 'Z')), c, (0.02, 0.02, 0.018))   # dark sole
    c = bt.mix(bt.math('MULTIPLY', ss(bt, 0.14, 0.06, pos(bt, 'Z')), bt.math('MULTIPLY', ss(bt, 0.5, 0.7, noise(bt, 11.0, 6.0)), 0.6)), c, (0.06, 0.045, 0.028)); bt.finish(c, 0.5)
    px = PX['boots']; boots = make_mesh('hi_boots', PPw['boots'], px.F, loop_uv(px.VT, px.FT)); boots.data.materials.append(bt.m); hi.append((boots, WP['boots']))
    btop = np.percentile(coords(boots)[:, 2], 99.0); S.tuck(wad, bvh_of(PPw['boots'], px.F), btop, T)
    # ---------------- eyes, brows, lashes
    ey = Mat('eyes'); t = ey.img(os.path.join(P_, 'eyes', 'materials', 'bluegreen_eye.png')); ey.finish(K.eye_tone(ey, t.outputs['Color']), 0.06)
    px = PX['eyes']; fs = [i for i in range(len(px.F)) if not (px.VT[px.FT[i]][:, 0].mean() > 0.82 and px.VT[px.FT[i]][:, 1].mean() < 0.18)]
    o = make_mesh('hi_eyes', PPw['eyes'], [px.F[i] for i in fs], loop_uv(px.VT, [px.FT[i] for i in fs])); o.data.materials.append(ey.m); hi.append((o, WP['eyes']))
    uvv = np.zeros((len(P), 2))
    for f, t_ in zip(F, FT): uvv[f] = VT[t_]
    px = PX['brows']; o = make_mesh('hi_brows', PPw['brows'], px.F, loop_uv(px.VT, px.FT)); o['tex'] = px.mhmat('diffuseTexture')
    import hairlib as HL_; HL_.snap_to(o, body)
    add_uv(o, 'skinUV', np.concatenate([(uvv[px.refs[f]] * px.wts[f][:, :, None]).sum(1) for f in [np.array(ff) for ff in px.F]]))
    for nm_ in ('stub', 'scalp', 'cheek'): set_attr(o, nm_, np.zeros(len(px.V)))
    bw = Mat('brows'); t = bw.img(px.mhmat('diffuseTexture')); sk2 = bw.img(skin_png, uv='skinUV')
    bw.finish(bw.mix(bw.math('MULTIPLY', t.outputs['Alpha'], 1.5, clamp=True), sk2.outputs['Color'], (0.07, 0.045, 0.025)), 0.7); o.data.materials.append(bw.m); hi.append((o, WP['brows']))
    px = PX['lashes']; o = make_mesh('hi_lashes', PPw['lashes'], px.F, loop_uv(px.VT, px.FT))
    la = Mat('lashes'); t = la.img(px.mhmat('diffuseTexture')); la.finish((0.04, 0.025, 0.015), 0.6); la.link(t.outputs['Alpha'], la.bsdf.inputs['Alpha'])
    o.data.materials.append(la.m); hi.append((o, WP['lashes']))
    # ---------------- hat, and short hair showing under it
    bb = bvh_of(coords(body), [list(p.vertices) for p in body.data.polygons])
    hat = bucket_hat(bb, hc, eye)
    for o in hat: hi.append((o, rigid(len(o.data.vertices), 'head')))
    obst = joined_bvh([body, sw, collar] + hat)
    def collide(qq, gap=0.002):
        loc, nor, _, d = obst.find_nearest(qq, 0.03)
        if loc is not None and (qq - loc).dot(nor) < gap: qq = loc + nor * gap
        return qq
    Nb = vnormals(body); zb = eye[2] + 0.062
    cand = np.nonzero((scalp > 0.5) & (Pb[:, 2] < zb + 0.01) & (Pb[:, 2] > zb - 0.08) & (Pb[:, 1] - eye[1] > 0.03))[0]   # sides and back only: nothing hangs over the eyes
    pick = RNG.choice(cand, min(260, len(cand)), replace=False)
    def guide(i):
        n = Vector(Nb[i]); L = RNG.uniform(0.018, 0.035); d = (n * 0.5 + Vector((0, 0.25, -1))).normalized(); pts = [Vector(Pb[i]) - n * 0.001]
        for s_ in range(6):
            d = (d + Vector((0, 0, -0.25)) + Vector(RNG.normal(0, 0.2, 3))).normalized(); pts.append(collide(pts[-1] + d * L / 6, 0.002))
        return pts
    hbm, _, hpaths = grow_clumps(pick, Pb, Nb, guide, collide, 8, 0.004, rr=(0.00025, 0.00035), matted=0.3)
    CARDS['paths'] = [list(p) for p in hpaths]; CARDS['centre'] = Vector(hc)
    hair = mesh_from_bm('hi_hair', hbm, None); hm = Mat('brownhair'); a = K.attr(hm, 'hv')
    hm.finish(hm.mix(a, (0.02, 0.012, 0.006), (0.075, 0.042, 0.02)), 0.75)   # matte: thin strands at low roughness read as grey
    hair.data.materials.append(hm.m); hi.append((hair, rigid(len(hair.data.vertices), 'head')))
    log('high model: %d objects, %d faces' % (len(hi), sum(len(o.data.polygons) for o, _ in hi)))
    return hi, T

import charlib as C
C.VIEWS['headside'] = ((0.62, 0.05, 1.74), (0, 0.04, 1.72), 75, (720, 720)); C.VIEWS['headback'] = ((-0.25, 0.62, 1.78), (0, 0.04, 1.71), 75, (720, 720))

def render_showcase(prefix, hi):
    for o, _ in hi:
        if o.name in K.arg('--hide', '').split(','): o.hide_render = True
    out = K.render(prefix, tuple(K.arg('--views', 'body,back,face,face34,torso,legs').split(',')))
    for o, _ in hi: o.hide_render = False
    return out

CARDS = {'paths': [], 'centre': None}
def hair_cards():
    """the game's hair: short dark-brown cards at the sides and back, under the hat, over the painted crop"""
    import hairlib as HL
    atlas = HL.strand_atlas(os.path.join(OUT, 'tully_hair_cards.png'), (0.02, 0.012, 0.006), (0.09, 0.05, 0.024), wave=(1.2, 1.5),
                            spread=0.3, short=0.3, strands=130, thick=(0.6, 1.2), seed=31)
    return [HL.card_mesh('cards_tully', CARDS['paths'], CARDS['centre'], atlas, width=(0.016, 0.012), roll=0.3, normal_bias=0.55, segs=5, seed=8),
            HL.brow_cards(atlas, n=240, width=(0.0032, 0.0014), length=(0.005, 0.009), rise=0.7)]

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    hi, T = build_high(); K.cloth_folds(T)
    if K.arg('--game', ''): bpy.data.objects['hi_hair'].hide_render = True; hair_cards()
    if STAGE == 'look':
        log('rendered', render_showcase(os.path.join(OUT, 'tully_look'), hi)); return
    log('rendered', render_showcase(os.path.join(OUT, 'tully_high'), hi))
    skip = ('hi_hair', 'hi_lashes')   # short strands: the game shows the hair painted on the scalp
    low = K.game_mesh([x for x in hi if x[0].name not in skip], T, int(K.arg('--tris', 42000)))
    maps = K.bake_all(low, [o for o, _ in hi if o.name not in skip], int(K.arg('--size', 2048)), int(K.arg('--samples', 16)))
    K.finish(low, maps, hi, cards=hair_cards())
    log('rendered', K.render(os.path.join(OUT, TAG + '_mh'), ('body', 'back', 'face', 'face34')))

if __name__ == '__main__':
    main()
