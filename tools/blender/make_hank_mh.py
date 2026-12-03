"""Hank Duarte (co-op slot 0) on the CC0 MakeHuman body: MakeHuman's sculpted body and face, its CC0 clothes fitted to that body
(bib work overalls with the shirt dyed hi-vis amber and taped, boots, eyes, brows), work gloves and a hard hat made here, all
warped onto the game's joint positions, baked to game maps and skinned to the game's humanoid joints.
    blender -b --factory-startup --python tools/blender/make_hank_mh.py -- [--stage look|full] [--out <dir>] [--size 2048]
look: the high-detail model and renders only; full: + decimate, bake, skin, GLB (public/models/characters/survivor_0.glb).
Assets: tools/assets_src/makehuman (base mesh + targets from github.com/makehumancommunity/makehuman, and
makehuman_system_assets_cc0.zip from files.makehumancommunity.org), all CC0 1.0."""
import os, sys, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree
import mhlib as H

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None): return ARGS[ARGS.index(name) + 1] if name in ARGS else default
STAGE = arg('--stage', 'full')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.abspath(arg('--out', os.path.join(ROOT, 'tools', 'blender', 'survivors')))
GLB = os.path.join(ROOT, 'public', 'models', 'characters', 'survivor_0.glb')
TAG = 'survivor_0'
T0 = time.time()
def log(*a): print('[hank %6.1fs]' % (time.time() - T0), *a, flush=True)
F32 = np.float32
HEIGHT = 1.80
P_ = H.PACK

# ------------------------------------------------------------------ meshes
def make_mesh(name, P, faces, uv=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(P, np.float64).tolist(), [], [list(map(int, f)) for f in faces])
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, F32).ravel())
    me.update(); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    return ob

def loop_uv(VT, FT): return np.concatenate([VT[np.array(t)] for t in FT])
def add_uv(o, name, uv): o.data.uv_layers.new(name=name).data.foreach_set('uv', np.asarray(uv, F32).ravel())
def coords(o):
    a = np.empty(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get('co', a); return a.reshape(-1, 3)

# ------------------------------------------------------------------ the MakeHuman bone set (only to carry the heat weights)
BONES = [('pelvis', 'pelvis', 'spine-3', None), ('spine', 'spine-3', 'spine-1', 'pelvis'), ('chest', 'spine-1', 'neck', 'spine'),
         ('neck', 'neck', 'head', 'chest'), ('head', 'head', 'head-2', 'neck')]
for s in 'lr':
    BONES += [(f'{s}clav', f'{s}-clavicle', f'{s}-shoulder', 'chest'), (f'{s}upper', f'{s}-shoulder', f'{s}-elbow', f'{s}clav'),
              (f'{s}fore', f'{s}-elbow', f'{s}-hand', f'{s}upper'), (f'{s}hand', f'{s}-hand', f'{s}-hand-3', f'{s}fore'),
              (f'{s}thigh', f'{s}-upper-leg', f'{s}-knee', 'pelvis'), (f'{s}shin', f'{s}-knee', f'{s}-ankle', f'{s}thigh'),
              (f'{s}foot', f'{s}-ankle', f'{s}-foot-1', f'{s}shin')]
BN = [b[0] for b in BONES]
# MakeHuman bone -> game joint. MakeHuman's left (+x in Blender) is the game rig's 'r' side (JPOS rUpper is at x +0.25).
def game_joint(b):
    base = {'pelvis': 'hips', 'spine': 'spine', 'chest': 'chest', 'neck': 'neck', 'head': 'head'}.get(b)
    if base: return base
    side = 'r' if b[0] == 'l' else 'l'; part = b[1:]
    return {'clav': 'chest'}.get(part) or side + {'upper': 'Upper', 'fore': 'Fore', 'hand': 'Hand', 'thigh': 'Thigh', 'shin': 'Shin', 'foot': 'Foot'}[part]
JOINTS = ['hips', 'spine', 'chest', 'neck', 'head', 'lUpper', 'lFore', 'lHand', 'rUpper', 'rFore', 'rHand',
          'lThigh', 'lShin', 'lFoot', 'rThigh', 'rShin', 'rFoot']
JPOS = {'hips': (0, 0, 0.98), 'spine': (0, 0, 1.08), 'chest': (0, 0, 1.34), 'neck': (0, 0, 1.61), 'head': (0, 0, 1.71),
        'lUpper': (-0.25, 0, 1.56), 'lFore': (-0.25, 0, 1.28), 'lHand': (-0.25, 0, 1.02), 'rUpper': (0.25, 0, 1.56), 'rFore': (0.25, 0, 1.28),
        'rHand': (0.25, 0, 1.02), 'lThigh': (-0.1, 0, 0.92), 'lShin': (-0.1, 0, 0.48), 'lFoot': (-0.1, 0, 0.05),
        'rThigh': (0.1, 0, 0.92), 'rShin': (0.1, 0, 0.48), 'rFoot': (0.1, 0, 0.05)}
JPARENT = {'hips': None, 'spine': 'hips', 'chest': 'spine', 'neck': 'chest', 'head': 'neck', 'lUpper': 'chest', 'lFore': 'lUpper',
           'lHand': 'lFore', 'rUpper': 'chest', 'rFore': 'rUpper', 'rHand': 'rFore', 'lThigh': 'hips', 'lShin': 'lThigh',
           'lFoot': 'lShin', 'rThigh': 'hips', 'rShin': 'rThigh', 'rFoot': 'rShin'}
GMAP = np.zeros((len(BN), len(JOINTS)), F32)
for i, b in enumerate(BN): GMAP[i, JOINTS.index(game_joint(b))] = 1

def heat_weights(P, faces, J):
    """MakeHuman-bone weights per vertex of P (Blender's bone heat, on the A-pose body)"""
    body = make_mesh('heat', P, faces)
    arm = bpy.data.armatures.new('mh'); ao = bpy.data.objects.new('mh', arm); bpy.context.scene.collection.objects.link(ao)
    bpy.ops.object.select_all(action='DESELECT'); ao.select_set(True); bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode='EDIT')
    for n, h, t, p in BONES:
        eb = arm.edit_bones.new(n); eb.head = Vector(J[h]); eb.tail = Vector(J[t])
        if p: eb.parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); ao.select_set(True); bpy.context.view_layer.objects.active = ao
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    W = np.zeros((len(P), len(BN)), F32); gi = {g.index: BN.index(g.name) for g in body.vertex_groups if g.name in BN}
    for v in body.data.vertices:
        for e in v.groups:
            if e.group in gi: W[v.index, gi[e.group]] = e.weight
    miss = W.sum(1) == 0; log('heat weights:', int(miss.sum()), 'vertices without a bone')
    bpy.data.objects.remove(body); bpy.data.objects.remove(ao)
    return W, miss

# ------------------------------------------------------------------ retarget: MakeHuman's A-pose -> the game's rest pose and joints
def targets(J):
    """where each MakeHuman joint goes. The torso is stretched to the game's pelvis-to-neck height; limbs hang straight at the
    game's joints. The game's shoulder pivots sit higher and wider than an anatomical shoulder (x 0.25, z 1.56): the
    shoulder goes most of the way there (x 0.232, z 1.535), broadening the shoulders, a docker's build."""
    T = {}; zp, zn = J['pelvis'][2], J['neck'][2]; k = (1.61 - 0.98) / (zn - zp)
    def torso(p): q = np.array(p, float); q[2] = 0.98 + (p[2] - zp) * k; return q
    for n in ('pelvis', 'spine-3', 'spine-1', 'neck', 'l-clavicle', 'r-clavicle'): T[n] = torso(J[n])
    up = T['neck'] - J['neck']
    for n in ('head', 'head-2', 'l-eye', 'r-eye', 'jaw'): T[n] = J[n] + up
    for s, sx in (('l', 1), ('r', -1)):
        sh = np.array([sx * 0.212, J[f'{s}-shoulder'][1], 1.505]); hd = np.array([sx * 0.25, -0.01, 1.02])
        lu = np.linalg.norm(J[f'{s}-elbow'] - J[f'{s}-shoulder']); lf = np.linalg.norm(J[f'{s}-hand'] - J[f'{s}-elbow'])
        T[f'{s}-shoulder'] = sh; T[f'{s}-elbow'] = sh + (hd - sh) * lu / (lu + lf) + np.array([0, 0.012, 0]); T[f'{s}-hand'] = hd
        T[f'{s}-hand-3'] = hd + np.array([sx * 0.006, -0.004, -np.linalg.norm(J[f'{s}-hand-3'] - J[f'{s}-hand'])])
        T[f'{s}-upper-leg'] = np.array([sx * 0.1, J[f'{s}-upper-leg'][1], 0.92])
        T[f'{s}-knee'] = np.array([sx * 0.1, J[f'{s}-knee'][1], 0.50])
        T[f'{s}-ankle'] = np.array([sx * 0.1, J[f'{s}-ankle'][1], 0.07])
        T[f'{s}-foot-1'] = T[f'{s}-ankle'] + (J[f'{s}-foot-1'] - J[f'{s}-ankle'])
    return T

def rot_between(a, b):
    v = np.cross(a, b); s = np.linalg.norm(v); c = float(np.dot(a, b))
    if s < 1e-9: return np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K * ((1 - c) / s ** 2)

def bone_affines(J, T):
    A = []
    for n, h, t, p in BONES:
        d = J[t] - J[h]; L = np.linalg.norm(d); d = d / L; d2 = T[t] - T[h]; L2 = np.linalg.norm(d2); d2 = d2 / L2
        M = rot_between(d, d2) @ (np.eye(3) + (L2 / L - 1) * np.outer(d, d)); A.append((M, T[h] - M @ J[h]))
    return A

def lbs(P, W, A):
    out = np.zeros_like(P, dtype=np.float64)
    for i, (M, c) in enumerate(A):
        w = W[:, i]
        if w.any(): out += w[:, None] * (P @ M.T + c)
    return out

# ------------------------------------------------------------------ materials (every one keeps emission + sockets for the bake)
MATS = []
class Mat:
    def __init__(self, name):
        MATS.append(self)
        self.m = bpy.data.materials.new(name); self.m.use_nodes = True; self.nt = self.m.node_tree; N = self.nt.nodes
        self.bsdf = N['Principled BSDF']; self.out = N['Material Output']; self.em = N.new('ShaderNodeEmission')
        self.col = self.rough = self.metal = None
    def node(self, kind, **kw):
        n = self.nt.nodes.new(kind)
        for k, v in kw.items():
            if k.startswith('i_'): n.inputs[k[2:].replace('_', ' ')].default_value = v
            else: setattr(n, k, v)
        return n
    def link(self, a, b): self.nt.links.new(a, b)
    def value(self, v): n = self.node('ShaderNodeValue'); n.outputs[0].default_value = v; return n.outputs[0]
    def rgb(self, c): n = self.node('ShaderNodeRGB'); n.outputs[0].default_value = (*c, 1); return n.outputs[0]
    def img(self, path, cs='sRGB', uv='UVMap'):
        t = self.node('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True); t.image.colorspace_settings.name = cs; t.image.alpha_mode = 'CHANNEL_PACKED'   # colour not premultiplied: brow cards and the shirt mask use alpha on their own
        u = self.node('ShaderNodeUVMap', uv_map=uv); self.link(u.outputs[0], t.inputs['Vector']); return t
    def math(self, op, a, b=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: self.link(x, n.inputs[i])
        return n.outputs[0]
    def mix(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='RGBA')
        for sock, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)): n.inputs[sock].default_value = x
            elif isinstance(x, tuple): n.inputs[sock].default_value = (*x, 1)
            else: self.link(x, n.inputs[sock])
        return n.outputs[2]
    def finish(self, col, rough, metal=0.0, normal=None):
        self.col = col if not isinstance(col, tuple) else self.rgb(col)
        self.rough = rough if not isinstance(rough, (int, float)) else self.value(rough)
        self.metal = metal if not isinstance(metal, (int, float)) else self.value(metal)
        self.link(self.col, self.bsdf.inputs['Base Color']); self.link(self.rough, self.bsdf.inputs['Roughness']); self.link(self.metal, self.bsdf.inputs['Metallic'])
        if normal is not None: self.link(normal, self.bsdf.inputs['Normal'])
        return self

def eye_tone(M, col, iris_boost=1.25):
    '''Eye colour pass: the sclera (bright, low-saturation texels) pulled from paper white to a warm ivory, so the eyes stop
    reading as doll eyes in game light; the iris (darker texels) a little more saturated. col: the eye texture colour.'''
    bw = M.node('ShaderNodeRGBToBW'); M.link(col, bw.inputs[0])
    mr = M.node('ShaderNodeMapRange', i_From_Min=0.5, i_From_Max=0.8); M.link(bw.outputs[0], mr.inputs['Value'])
    hs = M.node('ShaderNodeHueSaturation', i_Saturation=iris_boost); M.link(col, hs.inputs['Color'])
    mul = M.node('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mul.inputs[0].default_value = 1.0
    M.link(col, mul.inputs[6]); mul.inputs[7].default_value = (0.88, 0.83, 0.77, 1)
    return M.mix(mr.outputs[0], hs.outputs['Color'], mul.outputs[2])

def attr(M, name):
    return M.node('ShaderNodeAttribute', attribute_name=name).outputs['Fac']

def skin_color(M, uv='UVMap'):
    """the two CC0 middle-aged male skin textures, blended like Hank's morph; stubble and a buzz cut painted by mask"""
    a = M.img(os.path.join(P_, 'skins', 'middleage_caucasian_male', 'middleage_lightskinned_male_diffuse.png'), uv=uv)
    b = M.img(os.path.join(P_, 'skins', 'middleage_african_male', 'middleage_darkskinned_male_diffuse.png'), uv=uv)
    c = M.mix(0.68, a.outputs['Color'], b.outputs['Color'])
    geo = M.node('ShaderNodeTexCoord').outputs['Object']
    nz = M.node('ShaderNodeTexNoise', i_Scale=1500.0, i_Detail=1.0); M.link(geo, nz.inputs['Vector'])
    grain = M.math('GREATER_THAN', nz.outputs['Fac'], 0.47)
    stub = M.math('MULTIPLY', attr(M, 'stubble'), M.math('ADD', M.math('MULTIPLY', grain, 0.5), 0.5))
    c = M.mix(M.math('MULTIPLY', stub, 0.85), c, (0.045, 0.034, 0.028))
    hair = M.math('MULTIPLY', attr(M, 'scalp'), M.math('ADD', M.math('MULTIPLY', grain, 0.3), 0.7))
    return M.mix(M.math('MULTIPLY', hair, 0.92), c, (0.03, 0.022, 0.018))

def skin_micro(M, col, eye, age=0.5, rough=0.5, normal=None, hair=None):
    """the skin's fine detail, for the bake: pores and grain (a Voronoi bump), blotchy redness and sallow patches, an oilier
    forehead, nose and chin; with age (0..1), forehead lines and crow's feet laid out from the eyes (eye: the eyes' midpoint,
    object space; the face looks along -y); hair: a 0..1 socket of hair painted into the skin, kept clear of the skin tints.
    Returns finish()'s (colour, roughness, metal, normal)."""
    from make_scientist import noise, ss
    geo = M.node('ShaderNodeTexCoord').outputs['Object']
    vo = M.node('ShaderNodeTexVoronoi', i_Scale=1400.0); M.link(geo, vo.inputs['Vector'])
    pore = ss(M, 0.0, 0.32, vo.outputs['Distance'])                     # 0 in a pore, 1 between them
    q = M.node('ShaderNodeVectorMath', operation='SUBTRACT'); M.link(geo, q.inputs[0]); q.inputs[1].default_value = tuple(float(v) for v in eye)
    sx = M.node('ShaderNodeSeparateXYZ'); M.link(q.outputs[0], sx.inputs[0]); x, y, z = sx.outputs['X'], sx.outputs['Y'], sx.outputs['Z']
    ax = M.math('ABSOLUTE', x); front = ss(M, 0.045, 0.0, y)
    def band(v, a0, a1, a2, a3): return M.math('MULTIPLY', ss(M, a0, a1, v), ss(M, a3, a2, v))
    forehead = M.math('MULTIPLY', M.math('MULTIPLY', band(z, 0.018, 0.03, 0.06, 0.075), ss(M, 0.058, 0.035, ax)), front)
    warp = M.math('MULTIPLY', noise(M, 40.0, 2.0), 0.004)
    lines = M.math('SINE', M.math('MULTIPLY', M.math('ADD', z, warp), 2 * math.pi / 0.0095))
    brow = M.math('MULTIPLY', M.math('MULTIPLY', ss(M, 0.75, 0.98, lines), forehead), ss(M, 0.35, 0.65, noise(M, 18.0, 2.0)))
    dx = M.math('SUBTRACT', ax, 0.041); r = M.math('SQRT', M.math('ADD', M.math('MULTIPLY', dx, dx), M.math('MULTIPLY', z, z)))
    rays = M.math('SINE', M.math('MULTIPLY', M.math('ARCTAN2', z, dx), 15.0))
    crow = M.math('MULTIPLY', M.math('MULTIPLY', M.math('MULTIPLY', ss(M, 0.85, 0.99, rays), band(r, 0.004, 0.008, 0.017, 0.024)), ss(M, -0.002, 0.004, dx)),
                  ss(M, 0.03, 0.01, y))
    crease = M.math('MULTIPLY', M.math('ADD', brow, crow), float(age), clamp=True)
    tzone = M.math('MAXIMUM', forehead, M.math('MULTIPLY', M.math('MULTIPLY', ss(M, 0.02, 0.008, ax), band(z, -0.075, -0.06, 0.0, 0.015)), front))
    skin = 1.0 if hair is None else M.math('SUBTRACT', 1.0, hair, clamp=True)
    blot = M.math('MULTIPLY', ss(M, 0.5, 0.78, noise(M, 22.0, 4.0)), skin); sallow = M.math('MULTIPLY', ss(M, 0.55, 0.8, noise(M, 9.0, 3.0)), skin)
    col = M.mix(M.math('MULTIPLY', blot, 0.14), col, (0.55, 0.22, 0.18))
    col = M.mix(M.math('MULTIPLY', sallow, 0.08), col, (0.45, 0.38, 0.26))
    col = M.mix(M.math('MULTIPLY', M.math('MULTIPLY', M.math('SUBTRACT', 1.0, pore), 0.07), skin), col, (0.2, 0.11, 0.09))
    col = M.mix(M.math('MULTIPLY', crease, 0.35), col, (0.22, 0.13, 0.1))
    rough = M.math('ADD', rough, M.math('SUBTRACT', M.math('MULTIPLY', M.math('SUBTRACT', 1.0, pore), 0.06), M.math('MULTIPLY', tzone, 0.13)))
    hgt = M.math('SUBTRACT', M.math('ADD', M.math('MULTIPLY', pore, 0.25), M.math('MULTIPLY', noise(M, 2600.0, 2.0), 0.15)), M.math('MULTIPLY', crease, 1.2))
    bp = M.node('ShaderNodeBump', i_Strength=0.35, i_Distance=0.0006); M.link(hgt, bp.inputs['Height'])
    if normal is not None: M.link(normal, bp.inputs['Normal'])
    return col, rough, 0.0, bp.outputs['Normal']

NO_FOLDS = ('skin', 'eye', 'brow', 'lash', 'hair', 'bun', 'vial', 'glass', 'brass', 'buckle', 'goggle', 'flask', 'cards', 'hat', 'cap', 'boot',
            'barnacle', 'weed', 'reed', 'necklace', 'button', 'belt', 'low_target')
def cloth_folds(T, strength=1.0, skip=NO_FOLDS):
    """compression folds where cloth bunches: rings round the limb at the elbows and knees (and the inside of the elbow),
    wavering with noise, added as a bump onto every garment material's own normal (skip: name fragments left alone).
    T: the warped joints (targets); folds run along each limb's axis."""
    from make_scientist import noise, ss
    joints = []
    for s_ in 'lr':
        joints.append((T[f'{s_}-elbow'], T[f'{s_}-hand'] - T[f'{s_}-shoulder'], 0.085, 0.017))
        joints.append((T[f'{s_}-knee'], T[f'{s_}-ankle'] - T[f'{s_}-upper-leg'], 0.11, 0.024))
    n = 0
    for M in {id(M): M for M in MATS}.values():
        nm = M.m.name.lower()
        if any(k in nm for k in skip) or not hasattr(M, 'bsdf'): continue
        geo = M.node('ShaderNodeTexCoord').outputs['Object']; hgt = None
        for c, ax, reach, period in joints:
            axn = np.asarray(ax, float) / np.linalg.norm(ax)
            d = M.node('ShaderNodeVectorMath', operation='SUBTRACT'); M.link(geo, d.inputs[0]); d.inputs[1].default_value = tuple(float(v) for v in c)
            al = M.node('ShaderNodeVectorMath', operation='DOT_PRODUCT'); M.link(d.outputs[0], al.inputs[0]); al.inputs[1].default_value = tuple(float(v) for v in axn)
            ln = M.node('ShaderNodeVectorMath', operation='LENGTH'); M.link(d.outputs[0], ln.inputs[0])
            mask = ss(M, reach, reach * 0.35, ln.outputs['Value'])
            wav = M.math('SINE', M.math('ADD', M.math('MULTIPLY', al.outputs['Value'], 2 * math.pi / period), M.math('MULTIPLY', noise(M, 14.0, 3.0), 5.0)))
            f = M.math('MULTIPLY', M.math('MULTIPLY', ss(M, -0.2, 1.0, wav), mask), ss(M, 0.3, 0.6, noise(M, 9.0, 2.0)))
            hgt = f if hgt is None else M.math('ADD', hgt, f)
        bp = M.node('ShaderNodeBump', i_Strength=0.55 * strength, i_Distance=0.004)
        M.link(hgt, bp.inputs['Height'])
        old = [l for l in M.nt.links if l.to_node == M.bsdf and l.to_socket.name == 'Normal']
        if old: M.link(old[0].from_socket, bp.inputs['Normal']); M.nt.links.remove(old[0])
        M.link(bp.outputs['Normal'], M.bsdf.inputs['Normal']); n += 1
    log('cloth folds on %d materials' % n)

def recolor_suit(path, out):
    """the overalls' denim dyed navy, the shirt under them hi-vis amber (alpha = shirt, for the tape)"""
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, F32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)
    rgb = a[:, :, :3]; r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]; mx, mn = rgb.max(-1), rgb.min(-1); lum = rgb.mean(-1)
    denim = np.clip((b - r - 0.05) / 0.12, 0, 1); shirt = np.clip((mn - 0.5) / 0.2, 0, 1) * np.clip((0.3 - (mx - mn)) / 0.15, 0, 1)
    dl = np.median(lum[denim > 0.9]) if (denim > 0.9).any() else 0.5; sl = np.median(lum[shirt > 0.9]) if (shirt > 0.9).any() else 0.8
    navy = np.array([0.105, 0.13, 0.24], F32)[None, None] * np.clip(lum / dl, 0.4, 1.6)[..., None]
    amber = np.array([1.0, 0.5, 0.04], F32)[None, None] * np.clip(0.55 + 0.45 * lum / sl, 0.3, 1.1)[..., None]
    o = rgb * (1 - denim - shirt)[..., None] + navy * denim[..., None] + amber * shirt[..., None]
    img = bpy.data.images.new('suit_recolor', w, h, alpha=True); img.pixels.foreach_set(np.dstack([np.clip(o, 0, 1), shirt]).astype(F32).ravel())
    img.filepath_raw = out; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img); bpy.data.images.remove(im)
    log('overalls recoloured: denim %.0f%%, shirt %.0f%%' % (100 * (denim > 0.5).mean(), 100 * (shirt > 0.5).mean()))
    return out

TAPE = ((1.315, 1.345),)   # reflective band round the shirt (z, metres)
def suit_mat(tex, nrm, ao):
    M = Mat('overalls'); t = M.img(tex)
    col = M.mix(M.math('SUBTRACT', 1.0, M.math('MULTIPLY', M.math('SUBTRACT', 1.0, M.img(ao, 'Non-Color').outputs['Color']), 0.6)), (0, 0, 0), t.outputs['Color'])
    z = M.node('ShaderNodeSeparateXYZ'); M.link(M.node('ShaderNodeTexCoord').outputs['Object'], z.inputs[0]); z = z.outputs['Z']
    band = None
    for z0, z1 in TAPE:
        bnd = M.math('MULTIPLY', M.math('GREATER_THAN', z, z0), M.math('LESS_THAN', z, z1)); band = bnd if band is None else M.math('MAXIMUM', band, bnd)
    tape = M.math('MULTIPLY', band, M.math('GREATER_THAN', t.outputs['Alpha'], 0.5))
    from make_scientist import noise, ss
    # a working man's wear: denim faded at the knees and seat, general grime, grease smears, mud up the cuffs; tape dulled
    knee = M.math('MULTIPLY', ss(M, 0.09, 0.0, M.math('ABSOLUTE', M.math('SUBTRACT', z, 0.5))), ss(M, 0.4, 0.7, noise(M, 7.0, 4.0)))
    col = M.mix(M.math('MULTIPLY', knee, 0.2), col, (0.2, 0.24, 0.4))
    col = M.mix(M.math('MULTIPLY', ss(M, 0.52, 0.78, noise(M, 5.0, 5.0)), 0.35), col, (0.09, 0.08, 0.065))
    grease = M.math('MULTIPLY', ss(M, 0.64, 0.7, noise(M, 13.0, 3.0)), 0.7)
    col = M.mix(grease, col, (0.03, 0.028, 0.025))
    mud = M.math('MULTIPLY', ss(M, 0.2, 0.08, M.math('ADD', z, M.math('MULTIPLY', noise(M, 9.0, 4.0), 0.1))), 0.6)
    col = M.mix(mud, col, (0.075, 0.06, 0.04))
    col = M.mix(M.math('MULTIPLY', tape, M.math('MULTIPLY', ss(M, 0.45, 0.7, noise(M, 30.0, 4.0)), 0.6)), col, (0.3, 0.29, 0.25))
    rough = M.math('SUBTRACT', M.math('ADD', 0.86, M.math('MULTIPLY', tape, -0.5)), M.math('MULTIPLY', grease, 0.35))
    nm = M.node('ShaderNodeNormalMap', uv_map='UVMap'); M.link(M.img(nrm, 'Non-Color').outputs['Color'], nm.inputs['Color'])
    return M.finish(col, rough, M.math('MULTIPLY', tape, 0.55), nm.outputs['Normal'])

def hat_mat():
    """a site helmet that has seen years: dirt in the grain, pale scuffs and scratches through the gloss"""
    from make_scientist import noise, ss
    M = Mat('hat'); col = M.mix(ss(M, 0.3, 0.7, noise(M, 40.0, 3.0)), (0.78, 0.27, 0.01), (0.88, 0.32, 0.015))
    dirt = M.math('MULTIPLY', ss(M, 0.5, 0.78, noise(M, 9.0, 5.0)), 0.55); col = M.mix(dirt, col, (0.22, 0.13, 0.045))
    mp = M.node('ShaderNodeMapping', vector_type='POINT'); M.link(M.node('ShaderNodeTexCoord').outputs['Object'], mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (1.0, 1.0, 14.0)
    sc = M.node('ShaderNodeTexNoise', i_Scale=70.0, i_Detail=2.0); M.link(mp.outputs['Vector'], sc.inputs['Vector'])
    scratch = M.math('MULTIPLY', ss(M, 0.695, 0.71, sc.outputs['Fac']), 0.5); scuff = M.math('MULTIPLY', ss(M, 0.68, 0.76, noise(M, 22.0, 4.0)), 0.45)
    wear = M.math('MAXIMUM', scratch, scuff); col = M.mix(wear, col, (0.7, 0.42, 0.16))
    rough = M.math('ADD', 0.26, M.math('ADD', M.math('MULTIPLY', dirt, 0.45), M.math('MULTIPLY', wear, 0.35)))
    bp = M.node('ShaderNodeBump', i_Strength=0.25, i_Distance=0.0006); M.link(M.math('SUBTRACT', 0.0, wear), bp.inputs['Height'])
    return M.finish(col, rough, 0.0, bp.outputs['Normal'])

# ------------------------------------------------------------------ gloves and hard hat (made here)
def shell_from(P, faces, sel, off, thick):
    fs = [faces[i] for i in np.nonzero(sel)[0]]; idx = np.unique(np.concatenate([np.array(f) for f in fs]))
    rm = -np.ones(len(P), np.int64); rm[idx] = np.arange(len(idx)); fl = [[int(rm[v]) for v in f] for f in fs]
    Q = P[idx].astype(np.float64); N = np.zeros_like(Q)
    for f in fl:
        for i in range(1, len(f) - 1):
            a, b, c = Q[f[0]], Q[f[i]], Q[f[i + 1]]; n = np.cross(b - a, c - a); N[[f[0], f[i], f[i + 1]]] += n
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return Q + N * off, fl, idx

def hard_hat(head_pts, brim_z, mat):
    up = head_pts[head_pts[:, 2] > brim_z - 0.01]; c = np.array([0.0, (up[:, 1].min() + up[:, 1].max()) / 2, brim_z])
    rx = np.abs(up[:, 0]).max() + 0.016; ry = (up[:, 1].max() - up[:, 1].min()) / 2 + 0.018; rz = up[:, 2].max() - brim_z + 0.03
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=1.0)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    for v in bm.verts:
        # a ridge along the crown, like a real hard hat
        ridge = 0.012 * math.exp(-(v.co.x / 0.12) ** 2) * max(0.0, v.co.z) ** 0.5
        v.co = Vector((c[0] + v.co.x * rx, c[1] + v.co.y * ry, c[2] + v.co.z * rz + ridge))
    es = [e for e in bm.edges if e.is_boundary]; r = bmesh.ops.extrude_edge_only(bm, edges=es)
    for v in r['geom']:
        if isinstance(v, bmesh.types.BMVert):
            d = Vector((v.co.x - c[0], v.co.y - c[1], 0)); a = d.normalized(); front = max(0.0, -a.y)
            v.co = v.co + a * (0.01 + 0.04 * front ** 3) + Vector((0, 0, -0.004 - 0.006 * front))
    me = bpy.data.meshes.new('hat'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('hat', me); bpy.context.scene.collection.objects.link(o)
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.materials.append(mat)
    s = o.modifiers.new('shell', 'SOLIDIFY'); s.thickness = 0.005; s.offset = 1; s.use_rim = True
    return o

# ------------------------------------------------------------------ build the high-detail Hank
def build_high():
    V, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(V, {'caucasian': 0.6, 'african': 0.4}, {'young': 0.5, 'old': 0.5}, {'averagemuscle': 0.3, 'maxmuscle': 0.7}, {'averageweight': 0.55, 'maxweight': 0.45})
    groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    fb = [i for i, g in enumerate(G) if g == 'body']; bi = np.unique(np.concatenate([np.array(F[i]) for i in fb]))
    P = H.to_blender(M); z0 = P[bi, 2].min(); k = HEIGHT / (P[bi, 2].max() - z0)
    def conv(X): Q = H.to_blender(X); Q[:, 2] -= z0; return Q * k
    P = conv(M); J = H.joints(P, groups)
    PX = {n: H.Proxy(os.path.join(P_, *rel)) for n, rel in {
        'suit': ('clothes', 'male_worksuit01', 'male_worksuit01.mhclo'), 'boots': ('clothes', 'shoes03', 'shoes03.mhclo'),
        'eyes': ('eyes', 'high-poly', 'high-poly.mhclo'), 'brows': ('eyebrows', 'eyebrow005', 'eyebrow005.mhclo')}.items()}
    PP = {n: conv(px.fit(M)) for n, px in PX.items()}
    # weights: heat on the body; helper vertices (eyes, tights) take their nearest body vertex's
    Wb, miss = heat_weights(P[bi], [[int(np.searchsorted(bi, v)) for v in F[i]] for i in fb], J)
    W = np.zeros((len(P), len(BN)), F32); W[bi] = Wb
    kd = kdtree.KDTree(len(bi))
    for j, i in enumerate(bi):
        if not miss[j]: kd.insert(P[i], int(i))
    kd.balance()
    for i in np.setdiff1d(np.arange(len(P)), bi[~miss]): W[i] = W[kd.find(P[i])[1]]
    W /= W.sum(1, keepdims=True)
    WP = {n: (W[px.refs] * px.wts[:, :, None]).sum(1) for n, px in PX.items()}
    for n in WP: WP[n] /= np.maximum(WP[n].sum(1, keepdims=True), 1e-6)
    # warp everything onto the game's rest pose
    T = targets(J); A = bone_affines(J, T)
    Pw = lbs(P, W, A); PPw = {n: lbs(PP[n], WP[n], A) for n in PP}
    log('warped: ground %.3f, top %.3f, hands z %.3f/%.3f' % (Pw[bi, 2].min(), Pw[bi, 2].max(), T['l-hand'][2], T['r-hand'][2]))
    hi = []
    # body: what the clothes leave showing, less the hands (gloved)
    lbl = np.array(BN)[W.argmax(1)]
    dele = PX['suit'].delete | PX['boots'].delete
    hand = np.isin(lbl, ['lhand', 'rhand']) | (np.isin(lbl, ['lfore', 'rfore']) & (Pw[:, 2] < 1.06))
    gl = [i for i in fb if hand[F[i]].all()]
    keep = [i for i in fb if not any(v in dele for v in F[i]) and not hand[F[i]].all()]
    uvv = np.zeros((len(P), 2));
    for f, t in zip(F, FT): uvv[f] = VT[t]
    def sub(name, fids, Pv):
        idx = np.unique(np.concatenate([np.array(F[i]) for i in fids])); rm = -np.ones(len(Pv), np.int64); rm[idx] = np.arange(len(idx))
        o = make_mesh(name, Pv[idx], [[int(rm[v]) for v in F[i]] for i in fids], loop_uv(VT, [FT[i] for i in fids])); return o, idx
    body, bidx = sub('hi_body', keep, Pw); hi.append((body, W[bidx]))
    # stubble and buzz-cut masks, in the head's frame
    eye = (T['l-eye'] + T['r-eye']) / 2; q = Pw[bidx] - eye; x, y, z = q[:, 0], q[:, 1], q[:, 2]
    sm = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
    head = np.isin(lbl[bidx], ['head', 'neck'])
    jaw = sm(-0.05, -0.064, z) * sm(-0.17, -0.125, z) * sm(0.06, 0.02, y) * head
    lips = sm(0.02, 0.012, np.abs(x)) * sm(-0.06, -0.068, z) * sm(-0.09, -0.083, z) * sm(-0.05, -0.08, y)   # bare lips
    neck = sm(-0.2, -0.13, z) * sm(-0.02, -0.05, y) * (lbl[bidx] == 'neck')
    stub = np.clip(jaw * (1 - lips), 0, 1) * sm(0.075, 0.06, np.abs(x) + 0.35 * np.maximum(y, 0))
    ear = sm(0.06, 0.075, np.abs(x)) * sm(0.035, 0.0, np.abs(y - 0.03)) * sm(0.03, -0.0, np.abs(z + 0.01) - 0.02)   # round the ears
    scalp = head * np.where(y < -0.02, sm(0.09, 0.105, z), sm(0.0, 0.025, z) * sm(-0.02, 0.01, y) + sm(-0.06, -0.035, z) * sm(0.04, 0.07, y)) * (1 - ear)
    log('masks: stubble > 0.5 on %d verts, scalp > 0.5 on %d' % ((stub > 0.5).sum(), (scalp > 0.5).sum()))
    for nm_, vals in (('stubble', stub), ('scalp', np.clip(scalp, 0, 1))):
        a = body.data.attributes.new(nm_, 'FLOAT', 'POINT'); a.data.foreach_set('value', vals.astype(F32))
    sk = Mat('skin'); sk.finish(*skin_micro(sk, skin_color(sk), eye, age=0.5, rough=0.52, hair=attr(sk, 'scalp'))); body.data.materials.append(sk.m)
    # gloves: a shell over the hands
    Q, fl, gidx = shell_from(Pw, [F[i] for i in gl], np.ones(len(gl), bool), 0.0032, 0.0)
    gloves = make_mesh('hi_gloves', Q, fl); hi.append((gloves, W[gidx]))
    gm = Mat('gloves'); nz = gm.node('ShaderNodeTexNoise', i_Scale=160.0, i_Detail=6.0)
    gm.finish(gm.mix(gm.math('MULTIPLY', nz.outputs['Fac'], 0.5), (0.16, 0.085, 0.035), (0.085, 0.045, 0.02)), 0.7); gloves.data.materials.append(gm.m)
    s = gloves.modifiers.new('shell', 'SOLIDIFY'); s.thickness = 0.0025; s.offset = -1
    # clothes and eyes from the pack
    suit_tex = recolor_suit(PX['suit'].mhmat('diffuseTexture'), os.path.join(OUT, 'hank_overalls_col.png'))
    mats = {'suit': suit_mat(suit_tex, PX['suit'].mhmat('normalmapTexture'), PX['suit'].mhmat('aomapTexture'))}
    from make_scientist import noise, ss, pos
    bt = Mat('boots'); c = bt.img(PX['boots'].mhmat('diffuseTexture')).outputs['Color']
    c = bt.mix(bt.math('MULTIPLY', ss(bt, 0.045, 0.015, bt.math('ADD', pos(bt, 'Z'), bt.math('MULTIPLY', noise(bt, 14.0, 4.0), 0.03))), 0.6), c, (0.1, 0.08, 0.055))   # dried mud
    mats['boots'] = bt.finish(c, 0.62)
    ey = Mat('eyes'); t = ey.img(PX['eyes'].mhmat('diffuseTexture')); hs = ey.node('ShaderNodeHueSaturation', i_Saturation=0.55, i_Value=0.8)
    ey.link(t.outputs['Color'], hs.inputs['Color']); mats['eyes'] = ey.finish(eye_tone(ey, hs.outputs['Color'], 1.1), 0.08)
    for n in ('suit', 'boots', 'eyes'):
        px = PX[n]; fs = list(range(len(px.F)))
        if n == 'eyes':   # the cornea shells (uv in the texture's blue corner) are see-through in MakeHuman; opaque they hide the iris
            fs = [i for i in fs if not (px.VT[px.FT[i]][:, 0].mean() > 0.82 and px.VT[px.FT[i]][:, 1].mean() < 0.18)]
        o = make_mesh('hi_' + n, PPw[n], [px.F[i] for i in fs], loop_uv(px.VT, [px.FT[i] for i in fs])); o.data.materials.append(mats[n].m); hi.append((o, WP[n]))
        if n == 'suit': s = o.modifiers.new('cloth', 'SOLIDIFY'); s.thickness = 0.003; s.offset = -1
    # brows: cards over the skin that show the skin texture (at the skin's own uv) wherever the brow hair is clear, so the bake
    # sees brow hair over skin and never a hole
    px = PX['brows']; o = make_mesh('hi_brows', PPw['brows'], px.F, loop_uv(px.VT, px.FT)); o['tex'] = px.mhmat('diffuseTexture')
    import hairlib as HL_; HL_.snap_to(o, body)
    add_uv(o, 'skinUV', np.concatenate([(uvv[px.refs[f]] * px.wts[f][:, :, None]).sum(1) for f in [np.array(ff) for ff in px.F]]))
    for nm_ in ('stubble', 'scalp'): a = o.data.attributes.new(nm_, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.zeros(len(px.V), F32))
    bw = Mat('brows'); t = bw.img(px.mhmat('diffuseTexture'))
    bw.finish(bw.mix(t.outputs['Alpha'], skin_color(bw, 'skinUV'), t.outputs['Color']), 0.6)
    o.data.materials.append(bw.m); hi.append((o, WP['brows']))
    # hard hat
    hp = Pw[bidx][head & (Pw[bidx][:, 2] > eye[2] + 0.03)]
    hat = hard_hat(hp, eye[2] + 0.052, hat_mat().m)
    hw = np.zeros((len(hat.data.vertices), len(BN)), F32); hw[:, BN.index('head')] = 1; hi.append((hat, hw))
    log('high model:', ', '.join('%s %d' % (o.name, len(o.data.polygons)) for o, _ in hi))
    return hi, T

# ------------------------------------------------------------------ the game mesh: decimate, unwrap, bake, skin, export
def applied_copy(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    x = bpy.data.objects.new(o.name + '_c', me); bpy.context.scene.collection.objects.link(x); return x

def game_mesh(hi, T, tris, more_detail=None, more_fine=(), angle=62):
    """more_detail(P, hx)->0..1 keeps more triangles there (beside the face's own); more_fine adds boxes that get the face's texel boost"""
    import charlib as C
    parts = [applied_copy(o) for o, _ in hi]
    for p in parts:
        while p.data.uv_layers: p.data.uv_layers.remove(p.data.uv_layers[0])
        p.data.materials.clear()
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts: p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); src = parts[0]; src.name = 'joined'
    eye = (T['l-eye'] + T['r-eye']) / 2 + np.array([0, -0.01, -0.03])
    def detail(P):
        q = (P - eye) / np.array((0.075, 0.07, 0.085)); d = np.clip((1.3 - np.sqrt((q ** 2).sum(1))) / 0.3, 0, 1)
        return d if more_detail is None else np.maximum(d, more_detail(P, (T['l-eye'] + T['r-eye']) / 2))
    me = C.decimate(src, tris, detail); low = bpy.data.objects.new('survivor', me); bpy.context.scene.collection.objects.link(low)
    bpy.data.objects.remove(src)
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    hx = (T['l-eye'] + T['r-eye']) / 2
    fine = [((-0.13, hx[1] - 0.14, hx[2] - 0.2), (0.13, hx[1] + 0.16, hx[2] + 0.06)),
            ((-0.33, -0.12, 0.8), (-0.18, 0.1, 1.07)), ((0.18, -0.12, 0.8), (0.33, 0.1, 1.07))] + [b(hx) for b in more_fine]
    C.unwrap(low, fine, boost=2.2, angle=angle)
    log('game mesh: %d tris' % sum(len(p.vertices) - 2 for p in me.polygons))
    return low

def bake_all(low, his, size, samples, glow=()):
    """charlib.bake for several materials: every high-detail material is switched to emit its colour, then rough/metal"""
    import charlib as C
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = False
    sc.render.bake.margin = 8; sc.render.bake.margin_type = 'EXTEND'
    sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = C.BAKE_CAGE; sc.render.bake.max_ray_distance = C.BAKE_RAY
    sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = 0.08
    img = bpy.data.images.new('bake', size, size, alpha=False, float_buffer=True)
    lm = bpy.data.materials.new('low_target'); lm.use_nodes = True
    t = lm.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; lm.node_tree.nodes.active = t
    low.data.materials.clear(); low.data.materials.append(lm)
    for a in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'): setattr(low, a, False)
    bpy.ops.object.select_all(action='DESELECT')
    for o in his: o.select_set(True); o.hide_render = False
    low.select_set(True); bpy.context.view_layer.objects.active = low
    mats = {id(M): M for M in MATS}.values()
    def grab():
        a = np.empty(size * size * 4, F32); img.pixels.foreach_get(a); return a.reshape(size, size, 4)[:, :, :3].copy()
    def emit(which):
        for M in mats:
            if which == 'color': M.link(M.col, M.em.inputs['Color'])
            else:
                cc = M.node('ShaderNodeCombineColor'); M.link(M.rough, cc.inputs[0]); M.link(M.metal, cc.inputs[1]); M.link(cc.outputs[0], M.em.inputs['Color'])
            M.link(M.em.outputs[0], M.out.inputs['Surface'])
    sc.cycles.samples = 4
    emit('color'); bpy.ops.object.bake(type='EMIT', use_clear=True); col = grab(); log('baked colour')
    emit('rm'); bpy.ops.object.bake(type='EMIT', use_clear=True); rm = grab(); log('baked rough/metal')
    emi = None
    if glow:   # an emission map: the named materials' colour, everything else black (the scientist's glowing vials)
        for M in mats:
            for l in list(M.em.inputs['Color'].links): M.nt.links.remove(l)
            if M.m.name in glow: M.link(M.col, M.em.inputs['Color'])
            else: M.em.inputs['Color'].default_value = (0, 0, 0, 1)
        bpy.ops.object.bake(type='EMIT', use_clear=True); emi = grab(); log('baked emission')
    for M in mats: M.link(M.bsdf.outputs[0], M.out.inputs['Surface'])
    sc.render.bake.normal_space = 'TANGENT'; bpy.ops.object.bake(type='NORMAL', use_clear=True); nr = grab()
    # repair: cage misses at seams leave normals pointing into the surface (z < 0) or near zero; filtering between two
    # opposite texels then averages to a zero vector, which shades as NaN (a black screen through the game's bloom)
    v = nr * 2 - 1; bad = (v[:, :, 2] < 0.2) | (np.linalg.norm(v, axis=2) < 0.5)
    v[:, :, 2] = np.maximum(v[:, :, 2], 0.2); v /= np.linalg.norm(v, axis=2, keepdims=True); nr = (v + 1) / 2
    log('baked normal (%d texels repaired)' % int(bad.sum()))
    sc.cycles.samples = max(24, samples * 2); bpy.ops.object.bake(type='AO', use_clear=True); ao = grab()[:, :, 0]; log('baked AO, mean %.2f' % ao.mean())
    return dict(col=col, rm=rm, nrm=nr, ao=ao, **({'emi': emi} if emi is not None else {}))

def finish(low, maps, hi, cards=(), card_joint=None):
    """the baked game mesh, skinned and exported; cards (hairlib.card_mesh objects) go out with it as a second skinned mesh
    named 'cards' with their own alpha-tested material, skinned like the nearest high-detail surface (or rigid on card_joint)"""
    import charlib as C
    ao = 0.35 + 0.65 * np.clip(maps['ao'], 0, 1) ** 0.8
    p_col = C.save_img(C.lin2srgb(maps['col'] * ao[:, :, None]), os.path.join(OUT, f'{TAG}_col.webp'), 'sRGB')
    p_orm = C.save_img(np.dstack([np.ones_like(ao), np.clip(maps['rm'][:, :, 0], 0.05, 1), np.clip(maps['rm'][:, :, 1], 0, 1)]), os.path.join(OUT, f'{TAG}_orm.webp'), 'Non-Color')
    p_nrm = C.save_img(maps['nrm'], os.path.join(OUT, f'{TAG}_nrm.webp'), 'Non-Color', 92)
    fm = bpy.data.materials.new(TAG); fm.use_nodes = True; nt = fm.node_tree; b = nt.nodes['Principled BSDF']; fm.use_backface_culling = True
    def tex(p, cs):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = cs; return t
    tc, to, tn = tex(p_col, 'sRGB'), tex(p_orm, 'Non-Color'), tex(p_nrm, 'Non-Color')
    nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
    sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs['Color'])
    nt.links.new(sp.outputs['Green'], b.inputs['Roughness']); nt.links.new(sp.outputs['Blue'], b.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if 'emi' in maps:
        te = tex(C.save_img(C.lin2srgb(maps['emi']), os.path.join(OUT, f'{TAG}_emi.webp'), 'sRGB'), 'sRGB')
        nt.links.new(te.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1.0
    low.data.materials.clear(); low.data.materials.append(fm)
    for a in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'): setattr(low, a, True)
    # skin: each game vertex takes the game-joint weights of the nearest high-detail vertex (no blending across the hip-hand gap)
    HP, HW = [], []
    for o, w in hi: HP.append(coords(o)); HW.append(w @ GMAP)
    HP = np.concatenate(HP); HW = np.concatenate(HW)
    kd = kdtree.KDTree(len(HP))
    for i, p in enumerate(HP): kd.insert(p, i)
    kd.balance()
    PL = coords(low); WL = np.array([HW[kd.find(p)[1]] for p in PL], F32)
    order = np.argsort(-WL, 1)[:, :4]; top = np.take_along_axis(WL, order, 1); top[top < 0.02] = 0; top /= np.maximum(top.sum(1, keepdims=True), 1e-6)
    arm = bpy.data.armatures.new('rig'); ao_ = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(ao_)
    bpy.ops.object.select_all(action='DESELECT'); ao_.select_set(True); bpy.context.view_layer.objects.active = ao_
    bpy.ops.object.mode_set(mode='EDIT')
    for j in JOINTS:
        eb = arm.edit_bones.new(j); p = Vector(JPOS[j]); eb.head = p; eb.tail = p + Vector((0, 0, 0.06 if j in ('hips', 'spine', 'chest', 'neck', 'head') else -0.06))
    for j in JOINTS:
        if JPARENT[j]: arm.edit_bones[j].parent = arm.edit_bones[JPARENT[j]]
    bpy.ops.object.mode_set(mode='OBJECT')
    cobj = None
    if cards:
        bpy.ops.object.select_all(action='DESELECT')
        for o in cards: o.select_set(True)
        bpy.context.view_layer.objects.active = cards[0]
        if len(cards) > 1: bpy.ops.object.join()
        cobj = cards[0]; cobj.name = 'cards'; cobj.data.name = 'cards'
        cobj.vertex_groups.clear()
        for j in JOINTS: cobj.vertex_groups.new(name=j)
        if card_joint: cobj.vertex_groups[card_joint].add(list(range(len(cobj.data.vertices))), 1.0, 'REPLACE')
        else:
            WC = np.array([HW[kd.find(p)[1]] for p in coords(cobj)], F32)
            oc = np.argsort(-WC, 1)[:, :4]; tc = np.take_along_axis(WC, oc, 1); tc[tc < 0.02] = 0; tc /= np.maximum(tc.sum(1, keepdims=True), 1e-6)
            for jx in range(len(JOINTS)):
                for sl in range(4):
                    for vi in np.nonzero((oc[:, sl] == jx) & (tc[:, sl] > 0))[0]: cobj.vertex_groups[JOINTS[jx]].add([int(vi)], float(tc[vi, sl]), 'REPLACE')
        cobj.parent = ao_; cm = cobj.modifiers.new('rig', 'ARMATURE'); cm.object = ao_
        log('cards: %d tris' % sum(len(p.vertices) - 2 for p in cobj.data.polygons))
    low.vertex_groups.clear()
    for j in JOINTS: low.vertex_groups.new(name=j)
    for jx in range(len(JOINTS)):
        g = low.vertex_groups[JOINTS[jx]]
        for slot in range(4):
            sel = np.nonzero((order[:, slot] == jx) & (top[:, slot] > 0))[0]
            for wv in np.unique(np.round(top[sel, slot], 3)):
                ids = sel[np.round(top[sel, slot], 3) == wv]; g.add(ids.tolist(), float(wv), 'REPLACE')
    low.parent = ao_; md = low.modifiers.new('rig', 'ARMATURE'); md.object = ao_
    for o in list(bpy.context.scene.objects):
        if o not in (low, ao_, cobj): o.hide_set(True); o.hide_render = True
    bpy.ops.object.select_all(action='DESELECT'); low.select_set(True); ao_.select_set(True)
    if cobj: cobj.select_set(True)
    # written beside the target, then swapped in: a straight write onto public/models/... failed with Errno 22 once
    tmp = os.path.join(OUT, f'{TAG}_export.glb')
    bpy.ops.export_scene.gltf(filepath=tmp, export_format='GLB', use_selection=True, export_apply=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=True, export_materials='EXPORT',
                              export_image_format='AUTO', export_animations=False, export_skins=True, export_morph=False)
    for k in range(10):
        try: os.replace(tmp, GLB); break
        except OSError as e: log('swap in failed, retrying:', e); time.sleep(2)
    else: raise RuntimeError(f'could not move {tmp} onto {GLB}')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f'{TAG}_mh.blend'))
    log('CHAR_OK', TAG, 'tris', sum(len(p.vertices) - 2 for p in low.data.polygons), 'glb KB', os.path.getsize(GLB) // 1024)

def render(prefix, views):
    import charlib as C
    return C.render_views(prefix, views=views)

def hair_cards():
    """Hank's buzz cut stays painted: his cards are the brows, dark and wiry"""
    import hairlib as HL
    atlas = HL.strand_atlas(os.path.join(OUT, 'hank_hair_cards.png'), (0.011, 0.008, 0.006), (0.04, 0.03, 0.022), wave=(0.5, 1.5), frizz=0.3,
                            spread=0.4, strands=90, seed=4)
    return [HL.brow_cards(atlas, n=240, width=(0.0034, 0.0015), length=(0.005, 0.009), rise=0.7)]

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    hi, T = build_high(); cloth_folds(T)
    if arg('--game', ''): hair_cards()
    if STAGE == 'look':
        log('rendered', render(os.path.join(OUT, 'hank_look'), tuple(arg('--views', 'body,back,face,face34').split(','))))
        return
    low = game_mesh(hi, T, int(arg('--tris', 40000)))
    maps = bake_all(low, [o for o, _ in hi], int(arg('--size', 2048)), int(arg('--samples', 16)))
    finish(low, maps, hi, cards=hair_cards())
    log('rendered', render(os.path.join(OUT, TAG + '_mh'), ('body', 'back', 'face', 'face34')))

if __name__ == '__main__':   # imported by make_scientist.py for its pipeline
    main()
