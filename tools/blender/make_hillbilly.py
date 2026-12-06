"""Hillbilly zombie (Manny, 2026-12-07) on the CC0 MakeHuman body: a gaunt old man gone to rot, torn dark-red plaid shirt,
worn denim bib overalls, a grimy feed cap, ragged beard, blood down his chin and on his hands. Built in a T-pose and skinned to
the zombies' shared skeleton (bone names and rest axes of zombie3.glb, joints moved to his), so every clip plays on him.
    blender -b --factory-startup --python tools/blender/make_hillbilly.py -- [--stage look|full] [--out dir] [--views a,b] [--tris n]
full writes public/models/mixamo/zombie4.glb. Uses make_hank_mh.py's pipeline and make_fenwick_mh.py's beard."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, kdtree
import mhlib as H, make_hank_mh as K, make_fenwick_mh as FW, make_scientist as S, charlib as C
from make_hank_mh import Mat, make_mesh, loop_uv, add_uv, coords, BN, F32, log
from make_scientist import sm, mesh_from_bm, set_attr, noise, ss, pos
from make_mara_mh import joined_bvh, vnormals
from make_fenwick_mh import wnoise, stretched_noise

OUT = K.OUT = S.OUT = FW.OUT = os.path.abspath(K.arg('--out', os.path.join(K.ROOT, 'tools', 'blender', 'survivors')))
MIX = os.path.join(K.ROOT, 'public', 'models', 'mixamo')
P_ = H.PACK; HEIGHT = 1.8; STRANDS = ('hi_beard', 'hi_hair', 'hi_hairmass')
C.VIEWS.update(hfront=((-1.2, -3.6, 1.2), (0, 0, 0.93), 62, (1000, 1000)), hback=((1.2, 3.6, 1.2), (0, 0, 0.93), 62, (1000, 1000)),
               hface=((-0.28, -0.85, 1.7), (0, 0, 1.62), 70, (900, 900)), htorso=((-0.5, -1.6, 1.45), (0, 0, 1.25), 60, (900, 900)))

def t_pose(J):
    """arms straight out at the shoulder's height, legs straight down, everything else where the body has it"""
    T = {k: np.array(v, float) for k, v in J.items()}
    for s, sx in (('l', 1), ('r', -1)):
        d = lambda a, b: np.linalg.norm(J[f'{s}-{a}'] - J[f'{s}-{b}']); ax = np.array([sx, 0, 0.0])
        T[f'{s}-shoulder'] = J[f'{s}-shoulder'] + np.array([0, 0, 0.012]); T[f'{s}-elbow'] = T[f'{s}-shoulder'] + ax * d('shoulder', 'elbow')
        T[f'{s}-hand'] = T[f'{s}-elbow'] + ax * d('elbow', 'hand'); T[f'{s}-hand-3'] = T[f'{s}-hand'] + ax * d('hand', 'hand-3')
        hp = J[f'{s}-upper-leg']; T[f'{s}-knee'] = np.array([hp[0] + sx * 0.012, J[f'{s}-knee'][1], J[f'{s}-knee'][2]])
        T[f'{s}-ankle'] = np.array([hp[0] + sx * 0.022, J[f'{s}-ankle'][1], J[f'{s}-ankle'][2]]); T[f'{s}-foot-1'] = T[f'{s}-ankle'] + (J[f'{s}-foot-1'] - J[f'{s}-ankle'])
    return T

def recolor(path, out):
    """split the overalls' texture: faded denim, a neutral shirt (alpha = shirt; the plaid is in the shader)"""
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, F32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); rgb = a[:, :, :3]
    r, b = rgb[..., 0], rgb[..., 2]; mx, mn = rgb.max(-1), rgb.min(-1); lum = rgb.mean(-1)
    den = np.clip((b - r - 0.05) / 0.12, 0, 1); sh = np.clip((mn - 0.5) / 0.2, 0, 1) * np.clip((0.3 - (mx - mn)) / 0.15, 0, 1)
    dl = np.median(lum[den > 0.9]); sl = np.median(lum[sh > 0.9])
    o = rgb * (1 - den - sh)[..., None] + np.array([0.24, 0.325, 0.46], F32) * np.clip(lum / dl, 0.35, 1.7)[..., None] * den[..., None] + np.clip(lum / sl, 0.3, 1.1)[..., None] * 0.8 * sh[..., None]
    img = bpy.data.images.new('hb', w, h, alpha=True); img.pixels.foreach_set(np.dstack([np.clip(o, 0, 1), sh]).astype(F32).ravel()); img.filepath_raw = out; img.file_format = 'PNG'; img.save()
    bpy.data.images.remove(img); bpy.data.images.remove(im); return out

def mul(M, a, b): return M.math('MULTIPLY', a, b)
def overalls(px, T):
    M = Mat('overalls'); t = M.img(recolor(px.mhmat('diffuseTexture'), os.path.join(OUT, 'hillbilly_suit.png'))); sh = t.outputs['Alpha']; x, y, z = (pos(M, k) for k in 'XYZ')
    def band(v, per, w): return ss(M, 1 - w, 1 - w + 0.25, M.math('SINE', mul(M, v, 2 * math.pi / per)))
    wob = mul(M, noise(M, 12.0, 2.0), 0.012); X = M.math('ADD', x, wob); Z = M.math('ADD', M.math('ADD', z, y), wob)
    pl = M.mix(mul(M, band(X, 0.07, 0.9), 0.75), (0.21, 0.022, 0.018), (0.022, 0.014, 0.013)); pl = M.mix(mul(M, band(Z, 0.07, 0.9), 0.75), pl, (0.022, 0.014, 0.013))
    pl = M.mix(mul(M, M.math('MAXIMUM', band(M.math('ADD', X, 0.035), 0.07, 0.06), band(M.math('ADD', Z, 0.035), 0.07, 0.06)), 0.5), pl, (0.42, 0.34, 0.2))
    mm = M.node('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mm.inputs[0].default_value = 1; M.link(t.outputs['Color'], mm.inputs[6]); M.link(pl, mm.inputs[7])
    col = M.mix(ss(M, 0.35, 0.65, sh), t.outputs['Color'], mm.outputs[2])
    ao = M.img(px.mhmat('aomapTexture'), 'Non-Color').outputs['Color']; col = M.mix(M.math('SUBTRACT', 1.0, mul(M, M.math('SUBTRACT', 1.0, ao), 0.7)), (0, 0, 0), col)
    # faded thighs and knees, earth ground in, mud to the shins, old blood down the bib
    fade = mul(M, mul(M, ss(M, 0.28, 0.0, M.math('ABSOLUTE', M.math('SUBTRACT', z, 0.62))), ss(M, 0.02, -0.06, y)), ss(M, 0.35, 0.7, noise(M, 9.0, 4.0))); col = M.mix(mul(M, fade, 0.35), col, (0.38, 0.42, 0.46))
    col = M.mix(mul(M, ss(M, 0.38, 0.62, noise(M, 4.5, 6.0)), 0.6), col, (0.055, 0.04, 0.024)); col = M.mix(mul(M, ss(M, 0.53, 0.62, noise(M, 17.0, 4.0)), 0.6), col, (0.04, 0.033, 0.024))
    mud = ss(M, 0.62, 0.2, M.math('ADD', z, mul(M, noise(M, 8.0, 5.0), 0.22))); col = M.mix(mul(M, mud, 0.85), col, (0.075, 0.054, 0.034))
    drip = mul(M, mul(M, ss(M, 0.16, 0.05, M.math('ABSOLUTE', x)), ss(M, 0.0, -0.05, y)), ss(M, 0.85, 1.4, z)); blood = mul(M, ss(M, 0.42, 0.56, stretched_noise(M, (1.0, 1.0, 0.16), 26.0)), drip)
    col = M.mix(mul(M, blood, 0.9), col, (0.085, 0.006, 0.004))
    # tears: frayed pale threads round a hole that shows raw, bloody flesh
    tn = noise(M, 7.5, 2.5); hole = ss(M, 0.655, 0.663, tn); fray = mul(M, ss(M, 0.63, 0.655, tn), M.math('SUBTRACT', 1.0, hole)); thr = ss(M, 0.4, 0.6, stretched_noise(M, (1.0, 1.0, 0.08), 260.0))
    col = M.mix(mul(M, mul(M, fray, thr), 0.6), col, (0.26, 0.24, 0.2)); flesh = M.mix(ss(M, 0.35, 0.65, noise(M, 60.0, 4.0)), (0.05, 0.006, 0.004), (0.26, 0.085, 0.055)); col = M.mix(hole, col, flesh)
    nm = M.node('ShaderNodeNormalMap', uv_map='UVMap', i_Strength=1.3); M.link(M.img(px.mhmat('normalmapTexture'), 'Non-Color').outputs['Color'], nm.inputs['Color'])
    bp = M.node('ShaderNodeBump', i_Strength=0.9, i_Distance=0.006); M.link(M.math('SUBTRACT', mul(M, fray, 0.3), hole), bp.inputs['Height']); M.link(nm.outputs[0], bp.inputs['Normal'])
    wet = M.math('MAXIMUM', hole, mul(M, blood, 0.8)); return M.finish(col, M.math('SUBTRACT', 0.9, mul(M, wet, 0.5)), 0.0, bp.outputs[0])

def feed_cap(hp, z0):
    """a foam-front feed cap: domed crown on the skull, curved bill, button; off-white front panel, olive mesh back"""
    up = hp[hp[:, 2] > z0 - 0.01]; cy = (up[:, 1].min() + up[:, 1].max()) / 2; rx = np.abs(up[:, 0]).max() + 0.009; ry = (up[:, 1].max() - up[:, 1].min()) / 2 + 0.01; rz = up[:, 2].max() - z0 + 0.022
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=56, v_segments=32, radius=1.0); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    for v in bm.verts:
        f = max(0.0, -v.co.y); h = v.co.z; seam = 0.0018 * math.exp(-(math.sin(3 * math.atan2(v.co.x, v.co.y)) / 0.1) ** 2) * (1 - h)
        lift = 0.02 * f * math.sin(math.pi * min(1.0, h * 1.15)); dent = -0.008 * math.exp(-((v.co.x - 0.35) ** 2 + (v.co.y + 0.35) ** 2) / 0.06)
        v.co = Vector((v.co.x * (rx + seam), cy + v.co.y * (ry + seam + lift * 0.5), z0 + h ** 0.86 * rz + lift * 0.6 + dent - 0.008 * max(0.0, v.co.y)))
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.007, matrix=__import__('mathutils').Matrix.Translation((0, cy, z0 + rz + 0.002)))
    crown = mesh_from_bm('hi_hatcrown', bm, None); s = crown.modifiers.new('s', 'SOLIDIFY'); s.thickness = 0.003; s.offset = 1
    bm = bmesh.new(); rows = []
    for i in range(15):
        t = i / 14; row = []
        for j in range(41):
            a = (j / 40 - 0.5) * 2 * 1.12; e = math.cos(a / 1.12 * math.pi / 2) ** 0.55; px_ = math.sin(a) * (rx + 0.002) * (1 + 0.04 * t); py = cy - math.cos(a) * (ry + 0.002) - 0.072 * t * e
            row.append(bm.verts.new((px_, py, z0 + 0.004 - 4.2 * px_ ** 2 * (0.35 + 0.65 * t) - 0.016 * t * e + 0.0012 * math.sin(t * 40) * (j % 2))))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for j in range(40): bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    bill = mesh_from_bm('hi_hatbill', bm, None); s = bill.modifiers.new('s', 'SOLIDIFY'); s.thickness = 0.004; s.offset = 0
    M = Mat('hatcap'); x, y, z = (pos(M, k) for k in 'XYZ'); front = mul(M, ss(M, cy - 0.022, cy - 0.026, y), ss(M, rx * 0.86, rx * 0.84, M.math('ABSOLUTE', x)))
    grid = M.math('MAXIMUM', M.math('SINE', mul(M, M.math('ADD', x, y), 1900.0)), M.math('SINE', mul(M, z, 1900.0))); net = ss(M, 0.2, 0.8, grid)
    col = M.mix(front, M.mix(net, (0.012, 0.012, 0.009), (0.11, 0.115, 0.045)), (0.5, 0.46, 0.35)); d = M.math('ADD', mul(M, M.math('DIVIDE', x, 0.034), M.math('DIVIDE', x, 0.034)), M.math('POWER', M.math('DIVIDE', M.math('SUBTRACT', z, z0 + 0.052), 0.022), 2.0))
    patch = mul(M, ss(M, 1.0, 0.97, d), front); col = M.mix(patch, col, (0.12, 0.13, 0.045)); col = M.mix(mul(M, mul(M, ss(M, 0.8, 0.77, d), ss(M, 0.66, 0.69, d)), front), col, (0.55, 0.4, 0.12))
    ear = M.math('ABSOLUTE', M.math('SUBTRACT', x, mul(M, M.math('SINE', mul(M, z, 300.0)), 0.004))); col = M.mix(mul(M, mul(M, ss(M, 0.0045, 0.003, ear), ss(M, 0.55, 0.5, d)), front), col, (0.6, 0.43, 0.12))
    B = Mat('hatbill'); bc = B.mix(noise(B, 300.0, 2.0), (0.085, 0.09, 0.033), (0.14, 0.145, 0.06))
    for m, c, ob in ((M, col, crown), (B, bc, bill)):
        c = m.mix(mul(m, ss(m, 0.36, 0.6, noise(m, 22.0, 6.0)), 0.85), c, (0.06, 0.045, 0.028)); sw = ss(m, z0 + 0.026, z0 + 0.004, m.math('ADD', pos(m, 'Z'), mul(m, noise(m, 30.0, 3.0), 0.014))); c = m.mix(mul(m, sw, 0.7), c, (0.055, 0.04, 0.025))
        c = m.mix(mul(m, ss(m, 0.64, 0.68, noise(m, 34.0, 3.0)), 0.85), c, (0.075, 0.006, 0.004)); bp = m.node('ShaderNodeBump', i_Strength=0.4, i_Distance=0.001); m.link(net if m is M else noise(m, 600.0, 2.0), bp.inputs['Height']); m.finish(c, 0.9, 0.0, bp.outputs[0]); ob.data.materials.append(m.m)
    return [crown, bill]

def build_high():
    V, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(V, {'caucasian': 1.0}, {'old': 0.85, 'young': 0.15}, {'minmuscle': 0.65, 'averagemuscle': 0.35}, {'minweight': 0.75, 'averageweight': 0.25}); groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    fb = [i for i, g in enumerate(G) if g == 'body']; bi = np.unique(np.concatenate([np.array(F[i]) for i in fb])); P0 = H.to_blender(M); g0 = P0[bi, 2].min(); k = HEIGHT / (P0[bi, 2].max() - g0)
    def conv(X): Q = H.to_blender(X); Q[:, 2] -= g0; return Q * k
    P = conv(M); J = H.joints(P, groups)
    PX = {n: H.Proxy(os.path.join(P_, *r)) for n, r in {'suit': ('clothes', 'male_worksuit01', 'male_worksuit01.mhclo'), 'boots': ('clothes', 'shoes03', 'shoes03.mhclo'), 'eyes': ('eyes', 'high-poly', 'high-poly.mhclo')}.items()}
    PP = {n: conv(px.fit(M)) for n, px in PX.items()}; Wb, miss = K.heat_weights(P[bi], [[int(np.searchsorted(bi, v)) for v in F[i]] for i in fb], J)
    W = np.zeros((len(P), len(BN)), F32); W[bi] = Wb; kd = kdtree.KDTree(len(bi))
    for j, i in enumerate(bi):
        if not miss[j]: kd.insert(P[i], int(i))
    kd.balance()
    for i in np.setdiff1d(np.arange(len(P)), bi[~miss]): W[i] = W[kd.find(P[i])[1]]
    W /= W.sum(1, keepdims=True); WP = {n: (W[px.refs] * px.wts[:, :, None]).sum(1) for n, px in PX.items()}
    for n in WP: WP[n] /= np.maximum(WP[n].sum(1, keepdims=True), 1e-6)
    T = t_pose(J); A = K.bone_affines(J, T); Pw = K.lbs(P, W, A); PPw = {n: K.lbs(PP[n], WP[n], A) for n in PP}; lbl = np.array(BN)[W.argmax(1)]; hi = []; eye = (T['l-eye'] + T['r-eye']) / 2
    def rigid(o): w = np.zeros((len(o.data.vertices), len(BN)), F32); w[:, BN.index('head')] = 1; return w
    dele = PX['suit'].delete | PX['boots'].delete; keep = [i for i in fb if not any(v in dele for v in F[i])]; idx = np.unique(np.concatenate([np.array(F[i]) for i in keep])); rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx))
    Pb = Pw[idx].copy(); q = Pb - eye; x, y, z = q.T; headv = np.isin(lbl[idx], ['head', 'neck'])
    # starved: cheeks and temples sucked in, eyes sunk in their sockets
    hol = headv * np.exp(-((np.abs(x) - 0.05) / 0.016) ** 2 - ((z + 0.062) / 0.022) ** 2) * sm(0.02, -0.02, y); tem = headv * np.exp(-((np.abs(x) - 0.066) / 0.014) ** 2 - ((z - 0.022) / 0.02) ** 2); Pb[:, 0] -= np.sign(x) * (hol * 0.015 + tem * 0.009)
    body = make_mesh('hi_body', Pb, [[int(rm[v]) for v in F[i]] for i in keep], loop_uv(VT, [FT[i] for i in keep])); hi.append((body, W[idx]))
    mouth = sm(0.034, 0.026, np.abs(x)) * sm(-0.1, -0.09, z) * sm(-0.056, -0.064, z)
    beard = headv * np.maximum.reduce([sm(-0.056, -0.072, z) * sm(0.03, 0.0, y) * sm(0.085, 0.07, np.abs(x)), sm(-0.047, -0.058, z) * sm(-0.045, -0.06, y) * sm(0.04, 0.03, np.abs(x)), sm(-0.1, -0.13, z) * sm(0.01, -0.02, y)]) * (1 - mouth) * sm(-0.18, -0.15, z)
    sock = headv * np.exp(-((np.abs(x) - 0.032) / 0.021) ** 2 - (z / 0.019) ** 2) * sm(0.04, 0.005, y); gore = headv * sm(0.05, 0.02, np.abs(x)) * sm(-0.056, -0.07, z) * sm(0.02, -0.03, y)
    gash = headv * np.exp(-(((x + 0.052) * 0.8 + (z + 0.028) * 0.6) / 0.006) ** 2 - ((-(x + 0.052) * 0.6 + (z + 0.028) * 0.8) / 0.026) ** 2) * sm(0.02, -0.01, y); hand = np.isin(lbl[idx], ['lhand', 'rhand']) * 1.0
    for n, v in (('beard', beard), ('sock', sock), ('gore', gore), ('gash', gash), ('hand', hand), ('lips', headv * mouth * sm(-0.05, -0.08, y)), ('nape', np.zeros(len(Pb)))): set_attr(body, n, v)
    d_ = os.path.join(P_, 'skins', 'old_caucasian_male'); png = os.path.join(d_, sorted(f for f in os.listdir(d_) if f.endswith('.png'))[0])
    s = Mat('skin_hillbilly'); a = s.img(png); c = s.mix(0.62, a.outputs['Color'], (0.17, 0.135, 0.075)); at = lambda n: K.attr(s, n)
    c = s.mix(mul(s, ss(s, 0.4, 0.58, noise(s, 16.0, 5.0)), 0.75), c, (0.1, 0.105, 0.055)); c = s.mix(mul(s, ss(s, 0.52, 0.64, noise(s, 27.0, 5.0)), 0.8), c, (0.06, 0.024, 0.026))
    ve = s.node('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE', i_Scale=34.0); s.link(s.node('ShaderNodeTexCoord').outputs['Object'], ve.inputs['Vector']); vein = mul(s, ss(s, 0.05, 0.0, ve.outputs['Distance']), ss(s, 0.45, 0.65, noise(s, 10.0, 3.0))); c = s.mix(mul(s, vein, 0.45), c, (0.075, 0.06, 0.085))
    rot = ss(s, 0.63, 0.65, noise(s, 24.0, 4.0)); raw = s.mix(ss(s, 0.35, 0.65, noise(s, 110.0, 4.0)), (0.07, 0.008, 0.006), (0.3, 0.075, 0.045)); c = s.mix(mul(s, at('sock'), 0.95), c, (0.022, 0.011, 0.012)); c = s.mix(mul(s, at('beard'), 0.5), c, (0.14, 0.11, 0.075))
    c = s.mix(mul(s, at('nape'), 0.9), c, (0.05, 0.036, 0.024)); wound = s.math('MAXIMUM', mul(s, rot, 0.9), ss(s, 0.3, 0.55, at('gash'))); c = s.mix(wound, c, raw); blood = s.math('MAXIMUM', mul(s, at('gore'), ss(s, 0.4, 0.55, stretched_noise(s, (1.0, 1.0, 0.22), 55.0))), mul(s, at('hand'), ss(s, 0.38, 0.6, noise(s, 20.0, 5.0))))
    blood = s.math('MAXIMUM', blood, mul(s, at('lips'), 0.8)); c = s.mix(mul(s, blood, 0.92), c, (0.11, 0.007, 0.005)); hg = s.math('SUBTRACT', mul(s, vein, 0.25), wound); bp = s.node('ShaderNodeBump', i_Strength=0.9, i_Distance=0.003); s.link(hg, bp.inputs['Height'])
    s.finish(*K.skin_micro(s, c, eye, age=1.0, rough=s.math('SUBTRACT', 0.58, mul(s, s.math('MAXIMUM', wound, blood), 0.32)), normal=bp.outputs[0])); body.data.materials.append(s.m)
    suit = make_mesh('hi_suit', PPw['suit'], PX['suit'].F, loop_uv(PX['suit'].VT, PX['suit'].FT)); suit.data.materials.append(overalls(PX['suit'], T).m); m = suit.modifiers.new('c', 'SOLIDIFY'); m.thickness = 0.003; m.offset = -1; hi.append((suit, WP['suit']))
    b = Mat('boots'); c = b.mix(0.55, b.img(PX['boots'].mhmat('diffuseTexture')).outputs['Color'], (0.075, 0.04, 0.02)); c = b.mix(mul(b, ss(b, 0.12, 0.03, b.math('ADD', pos(b, 'Z'), mul(b, noise(b, 14.0, 5.0), 0.07))), 0.85), c, (0.085, 0.062, 0.04)); b.finish(c, 0.78)
    o = make_mesh('hi_boots', PPw['boots'], PX['boots'].F, loop_uv(PX['boots'].VT, PX['boots'].FT)); o.data.materials.append(b.m); hi.append((o, WP['boots']))
    e = Mat('eyes'); t = e.img(os.path.join(P_, 'eyes', 'materials', 'grey_eye.png')); e.finish(e.mix(0.62, t.outputs['Color'], (0.62, 0.58, 0.38)), 0.1); px = PX['eyes']; fs = [i for i in range(len(px.F)) if not (px.VT[px.FT[i]][:, 0].mean() > 0.82 and px.VT[px.FT[i]][:, 1].mean() < 0.18)]
    o = make_mesh('hi_eyes', PPw['eyes'], [px.F[i] for i in fs], loop_uv(px.VT, [px.FT[i] for i in fs])); o.data.materials.append(e.m); hi.append((o, WP['eyes']))
    hat = feed_cap(Pb[headv & (Pb[:, 2] > eye[2] + 0.03)], eye[2] + 0.05)
    for o in hat: hi.append((o, rigid(o)))
    obst = joined_bvh([body, suit] + hat); Nb = vnormals(body)
    def collide(p, gap=0.003):
        loc, nor, _, d = obst.find_nearest(p, 0.04); return loc + nor * gap if loc is not None and (p - loc).dot(nor) < gap else p
    st, vol, paths = FW.grow_beard(Pb, Nb, beard, eye, collide, 0.095); FW.CARDS.update(beard=[list(p) for p in paths], chin=Vector(eye) + Vector((0, 0.01, -0.1)))
    hs, hv_, hp_ = FW.grow_under_cap_hair(body, Pb, Nb, headv, Vector(eye) + Vector((0, 0.035, 0.012)), np.vectorize(lambda a_: 0.4), collide); hv_.visible_camera = True; FW.CARDS.update(hair=[list(p) for p in hp_], centre=Vector(eye) + Vector((0, 0.035, 0.012)))
    h = Mat('hairbeard'); c = h.mix(K.attr(h, 'hv'), (0.05, 0.032, 0.019), (0.17, 0.135, 0.095)); c = h.mix(mul(h, ss(h, 0.3, 0.9, K.attr(h, 't')), 0.6), c, (0.07, 0.03, 0.02)); h.finish(c, 0.65); 
    for o in (st, hs): o.data.materials.append(h.m); hi.append((o, rigid(o)))
    v = Mat('hairmass'); sn = ss(v, 0.3, 0.7, stretched_noise(v, (1.0, 1.0, 0.1), 85.0)); c = v.mix(sn, (0.02, 0.013, 0.009), (0.13, 0.1, 0.068)); c = v.mix(mul(v, mul(v, ss(v, 0.06, 0.02, v.math('ABSOLUTE', pos(v, 'X'))), ss(v, 0.4, 0.6, noise(v, 24.0, 4.0))), 0.85), c, (0.085, 0.008, 0.005))
    bp = v.node('ShaderNodeBump', i_Strength=1.0, i_Distance=0.005); v.link(sn, bp.inputs['Height']); v.finish(c, 0.65, 0.0, bp.outputs[0]); 
    for o in (vol, hv_): o.data.materials.append(v.m); hi.append((o, rigid(o)))
    log('high model: top %.3f, %d faces' % (max(coords(o)[:, 2].max() for o, _ in hi), sum(len(o.data.polygons) for o, _ in hi))); return hi, T

def beard_cards():
    import hairlib as HL
    at = HL.strand_atlas(os.path.join(OUT, 'hillbilly_cards.png'), (0.15, 0.115, 0.078), (0.11, 0.065, 0.042), size=512, wave=(1.5, 2.5), frizz=0.3, spread=0.2, short=0.3, strands=90, thick=(0.8, 1.6), seed=41)
    P = FW.CARDS['beard']; pick = np.random.RandomState(4).choice(len(P), min(170, len(P)), replace=False)
    h = HL.card_mesh('cards_hair', FW.CARDS['hair'], FW.CARDS['centre'], at, width=(0.024, 0.014), roll=0.4, normal_bias=0.55, segs=5, seed=10, rough=0.7)
    b = HL.card_mesh('cards', [[Vector(q) + (Vector(q) - FW.CARDS['chin']).normalized() * 0.005 for q in P[i]] + [Vector(P[i][-1]) + Vector((0, -0.004, -0.02))] for i in pick], FW.CARDS['chin'], at, width=(0.024, 0.017), roll=0.5, normal_bias=0.5, segs=5, seed=9, rough=0.7)
    with bpy.context.temp_override(active_object=b, selected_editable_objects=[b, h], selected_objects=[b, h]): bpy.ops.object.join()
    return [b]

def rig_and_export(low, maps, hi, T, cards):
    """his joints on the shared skeleton: each bone moves to its joint and keeps its rest axes, so the clips' rotations fit"""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(MIX, 'zombie3.glb')); new = set(bpy.data.objects) - before; arm = next(o for o in new if o.type == 'ARMATURE')
    for o in new:
        if o.type == 'MESH': bpy.data.objects.remove(o)
    pre = next(b.name for b in arm.data.bones if b.name.endswith('Hips'))[:-4]; up = (T['l-upper-leg'] + T['r-upper-leg']) / 2
    tgt = {'Hips': up + np.array([0, 0, 0.06]), 'Spine': T['spine-3'], 'Spine1': (T['spine-3'] + T['spine-1']) / 2, 'Spine2': T['spine-1'], 'Neck': T['neck'], 'Head': T['head']}
    for s, S_ in (('l', 'Left'), ('r', 'Right')):
        for b, j in (('Shoulder', 'clavicle'), ('Arm', 'shoulder'), ('ForeArm', 'elbow'), ('Hand', 'hand'), ('UpLeg', 'upper-leg'), ('Leg', 'knee'), ('Foot', 'ankle'), ('ToeBase', 'foot-1')): tgt[S_ + b] = T[f'{s}-{j}']
    inv = arm.matrix_world.inverted(); bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT'); eb = arm.data.edit_bones; D = {}
    for b in eb: b.use_connect = False
    def walk(b, d):
        n = b.name[len(pre):]; h = b.head.copy()
        if n in tgt: d = inv @ Vector(tgt[n]) - h
        D[b.name] = (h + d, b.tail + d)
        for c in b.children: walk(c, d)
    for b in [b for b in eb if b.parent is None]: walk(b, Vector((0, 0, 0)))
    rolls = {b.name: b.roll for b in eb}
    for b in eb: b.head, b.tail = D[b.name]; b.roll = rolls[b.name]
    bpy.ops.object.mode_set(mode='OBJECT')
    src = [(coords(o), w) for o, w in hi if o.name not in STRANDS]; SP = np.concatenate([a for a, _ in src]); SW = np.concatenate([w for _, w in src]); kd = kdtree.KDTree(len(SP))
    for i, p in enumerate(SP): kd.insert(p, i)
    kd.balance(); part = {'clav': 'Shoulder', 'upper': 'Arm', 'fore': 'ForeArm', 'hand': 'Hand', 'thigh': 'UpLeg', 'shin': 'Leg', 'foot': 'Foot'}; one = {'pelvis': 'Hips', 'chest': 'Spine2', 'neck': 'Neck', 'head': 'Head'}
    for ob in [low] + cards:
        vg = {}; Q = coords(ob)
        for i, p in enumerate(Q):
            w = {}
            if ob is not low: w = {'Head': 1.0}
            else:
                near = kd.find_n(p, 4); tot = sum(1 / (d + 1e-4) for _, _, d in near); ws = sum(SW[j] / (d + 1e-4) for _, j, d in near) / tot
                for b, v in zip(BN, ws):
                    if v < 0.01: continue
                    if b == 'spine': t = float(sm(T['spine-3'][2], T['spine-1'][2], p[2])); w['Spine'] = v * (1 - t); w['Spine1'] = v * t
                    else: n = one.get(b) or ('Left' if b[0] == 'l' else 'Right') + part[b[1:]]; w[n] = w.get(n, 0) + v
            top = sorted(w.items(), key=lambda e: -e[1])[:4]; s = sum(v for _, v in top)
            for n, v in top: (vg.get(n) or vg.setdefault(n, ob.vertex_groups.new(name=pre + n))).add([i], float(v / s), 'REPLACE')
        ob.parent = arm; ob.matrix_parent_inverse = arm.matrix_world.inverted(); ob.modifiers.new('a', 'ARMATURE').object = arm
    ao = 0.35 + 0.65 * np.clip(maps['ao'], 0, 1) ** 0.8; half = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).mean((1, 3)).astype(F32)
    v = half(maps['nrm']) * 2 - 1; v /= np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6)
    cp = C.save_img(C.lin2srgb(maps['col'] * ao[:, :, None] * 1.5), os.path.join(OUT, 'hillbilly_col.webp'), 'sRGB'); np_ = C.save_img(((v + 1) / 2).astype(F32), os.path.join(OUT, 'hillbilly_nrm.webp'), 'Non-Color', 92)
    rp = C.save_img(half(half(np.dstack([np.ones_like(ao), np.clip(maps['rm'][:, :, 0], 0.05, 1), np.clip(maps['rm'][:, :, 1], 0, 1)]))), os.path.join(OUT, 'hillbilly_orm.webp'), 'Non-Color')
    m = bpy.data.materials.new('hillbilly'); N = m.node_tree.nodes; L = m.node_tree.links; bs = next(x for x in N if x.type == 'BSDF_PRINCIPLED'); m.use_backface_culling = False
    def tex(p, cs): t = N.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = cs; return t
    L.new(tex(cp, 'sRGB').outputs[0], bs.inputs['Base Color']); sp = N.new('ShaderNodeSeparateColor'); L.new(tex(rp, 'Non-Color').outputs[0], sp.inputs[0]); L.new(sp.outputs[1], bs.inputs['Roughness']); L.new(sp.outputs[2], bs.inputs['Metallic']); nm = N.new('ShaderNodeNormalMap'); L.new(tex(np_, 'Non-Color').outputs[0], nm.inputs['Color']); L.new(nm.outputs[0], bs.inputs['Normal'])
    low.data.materials.clear(); low.data.materials.append(m); low.name = 'hillbilly'; bpy.ops.object.select_all(action='DESELECT')
    for o in [arm, low] + cards: o.hide_render = False; o.select_set(True)
    for a in ('visible_diffuse', 'visible_glossy', 'visible_shadow'): setattr(low, a, True)
    dst = os.path.join(MIX, 'zombie4.glb'); bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True, export_animations=False, export_skins=True, export_image_format='AUTO', export_yup=True)
    for o, _ in hi: o.hide_render = True
    log('EXPORTED %d KB, %d tris' % (os.path.getsize(dst) // 1024, sum(len(p.vertices) - 2 for o in [low] + cards for p in o.data.polygons)))

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True); os.makedirs(OUT, exist_ok=True); hi, T = build_high(); K.cloth_folds(T); views = tuple(K.arg('--views', 'hfront,hback,hface,htorso').split(','))
    log('rendered', K.render(os.path.join(OUT, 'hillbilly_look'), views))
    if K.arg('--stage', 'full') == 'look': return
    # the game mesh is single-sided (drawn double-sided): the clothes' insides would eat half the triangles and texture
    for o, _ in hi:
        for m in o.modifiers:
            if m.type == 'SOLIDIFY': m.show_viewport = False
    low = K.game_mesh([x for x in hi if x[0].name not in STRANDS], T, int(K.arg('--tris', 13000)), angle=74)
    for o, _ in hi:
        for m in o.modifiers: m.show_viewport = True
    maps = K.bake_all(low, [o for o, _ in hi if o.name not in STRANDS], int(K.arg('--size', 2048)), 12)
    rig_and_export(low, maps, hi, T, beard_cards()); log('rendered', K.render(os.path.join(OUT, 'hillbilly_game'), views))
if __name__ == '__main__': main()
