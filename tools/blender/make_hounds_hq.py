# Duskline: Dead Tide — HIGH-QUALITY Drowned HOUND generator (Blender 5.3). Same recipe as make_zombies_hq.py.
#   blender -b --factory-startup --python tools/blender/make_hounds_hq.py -- <out_dir> <preview_dir> [tex_size] [variants]
# Helpers below are copied verbatim from make_zombies_hq.py (that script runs on import, so it can't be imported).
import bpy, bmesh, math, random, sys, os, time
import numpy as np
from mathutils import Vector, Quaternion, noise
from mathutils.bvhtree import BVHTree

T0 = time.time()
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(args[0] if args else '.'); PREVIEW = os.path.abspath(args[1] if len(args) > 1 else OUT)
TEX = int(args[2]) if len(args) > 2 else 1024
VARIANTS = [int(x) for x in args[3].split(',')] if len(args) > 3 else [0, 1, 2, 3]
os.makedirs(OUT, exist_ok=True); os.makedirs(PREVIEW, exist_ok=True)
def log(*a): print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)

def G(x, y, z): return Vector((x, -z, y))          # game -> blender
def g_of(v): return Vector((v.x, v.z, -v.y))       # blender -> game
VIS = 0.575                                        # metaball visible radius / influence radius (stiffness 2, threshold 0.6)

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
def link(ob): SC.collection.objects.link(ob); return ob

# ------------------------------------------------------------------ metaball sculpting
class Clay:
    """One metaball family = one fused surface. Distinct name prefixes keep regions from fusing into each other."""
    def __init__(self, name, res=0.0045):
        self.mb = bpy.data.metaballs.new(name); self.mb.resolution = self.mb.render_resolution = res; self.mb.threshold = 0.6
        self.ob = link(bpy.data.objects.new(name, self.mb))
    def ell(self, c, r, neg=False, tilt=None, stiff=2.0):
        """Ellipsoid with VISIBLE radii r=(rx, ry, rz) in game axes; tilt=(axis_game, radians)."""
        m = max(r); e = self.mb.elements.new(type='ELLIPSOID'); e.co = G(*c); e.radius = m / VIS
        e.size_x, e.size_y, e.size_z = r[0] / m, r[2] / m, r[1] / m; e.stiffness = stiff; e.use_negative = neg
        if tilt: e.rotation = Quaternion(G(*tilt[0]), tilt[1])
        return self
    def cap(self, a, b, r, neg=False, stiff=2.0):
        """Capsule from a to b (game), visible radius r."""
        a, b = G(*a), G(*b); d = b - a; e = self.mb.elements.new(type='CAPSULE'); e.co = (a + b) / 2; e.radius = r / VIS
        e.size_x = d.length / 2; e.rotation = Vector((1, 0, 0)).rotation_difference(d.normalized()); e.stiffness = stiff; e.use_negative = neg
        return self
    def mesh(self, name):
        dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(self.ob.evaluated_get(dg))
        SC.collection.objects.unlink(self.ob); ob = link(bpy.data.objects.new(name, me)); return ob

def ntris(ob): return sum(len(p.vertices) - 2 for p in ob.data.polygons)

def subdivide(ob, levels=1, simple=False):
    m = ob.modifiers.new('sub', 'SUBSURF'); m.levels = m.render_levels = levels
    if simple: m.subdivision_type = 'SIMPLE'
    return apply_mods(ob)

def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data; ob.modifiers.clear(); ob.data = me
    if old.users == 0: bpy.data.meshes.remove(old)
    return ob

def smooth(ob, factor=0.5, iters=2):
    m = ob.modifiers.new('sm', 'SMOOTH'); m.factor = factor; m.iterations = iters; return apply_mods(ob)

def arrays(ob):
    me = ob.data; n = len(me.vertices); P = np.empty(n * 3, np.float32); N = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', P); me.vertices.foreach_get('normal', N); return P.reshape(n, 3), N.reshape(n, 3)

def set_co(ob, P): ob.data.vertices.foreach_set('co', P.astype(np.float32).ravel()); ob.data.update()

def game_xyz(P): return np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)   # blender -> game, vectorised

def displace(ob, fn):
    """fn(game_points[n,3], game_normals[n,3]) -> metres along the normal."""
    P, N = arrays(ob); d = fn(game_xyz(P), game_xyz(N)); set_co(ob, P + N * d[:, None])

def fnoise(Pg, scale, seed=0, kind='fractal', stretch=(1, 1, 1), oct=4):
    """Per-vertex noise (mathutils is scalar; this is the slow part, so callers keep it to a few passes)."""
    s = np.array(stretch) * scale; off = Vector((seed * 7.13, seed * 3.31, seed * 5.77)); out = np.empty(len(Pg), np.float32)
    for i, p in enumerate(Pg):
        q = Vector((p[0] * s[0], p[1] * s[1], p[2] * s[2])) + off
        out[i] = (noise.fractal(q, 0.7, 2.1, oct) if kind == 'fractal' else
                  noise.ridged_multi_fractal(q, 0.9, 2.2, 3, 0.1, 2.0) if kind == 'ridged' else
                  (lambda d: d[1] - d[0])(noise.voronoi(q, distance_metric='DISTANCE')[0]) if kind == 'veins' else
                  noise.voronoi(q, distance_metric='DISTANCE')[0][0] if kind == 'pores' else
                  noise.noise(q))
    return out

def falloff(Pg, c, r):
    d = np.linalg.norm(Pg - np.array(c), axis=1); return np.clip(1 - d / r, 0, 1) ** 2

def paint(ob, rgb, rough=0.7):
    """Per-vertex colour (numpy array n×3, sRGB 0..1) into a POINT colour attribute named Col; roughness (scalar or n) into Rgh."""
    me = ob.data
    for a in list(me.color_attributes): me.color_attributes.remove(a)
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = ca
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)   # FLOAT_COLOR is linear
    c = np.concatenate([np.clip(lin, 0, 1), np.ones((len(rgb), 1))], 1).astype(np.float32); ca.data.foreach_set('color', c.ravel())
    r = np.clip(np.broadcast_to(np.asarray(rough, np.float32), (len(rgb),)), 0.04, 1)   # stays linear: it's data, not colour
    me.color_attributes.new('Rgh', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.repeat(r, 4).astype(np.float32))

def hexc(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
def lerp(a, b, t): t = np.clip(t, 0, 1)[:, None] if np.ndim(t) else t; return a + (b - a) * t

def shell(src, name, keep, offset, hem=None, tatter=0.0, seed=0, holes=()):
    """Clothing from a high-poly body: keep faces passing keep(centre_game), push out, fray the hem, rip holes."""
    rnd = random.Random(seed); bm = bmesh.new(); bm.from_mesh(src.data); bm.normal_update(); dead = []
    for f in bm.faces:
        c = g_of(f.calc_center_median())
        if not keep(c): dead.append(f); continue
        if hem is not None and tatter:
            d = abs(c.y - hem) + 0.012 * noise.noise(Vector((c.x * 40, c.z * 40, seed)))
            if d < 0.05 and rnd.random() < tatter * (1 - d / 0.05) ** 1.5: dead.append(f); continue
        for (hx, hy, hz, hr) in holes:
            q = Vector((c.x - hx, (c.y - hy) * 0.85, c.z - hz)).length + 0.01 * noise.noise(Vector((c.x * 60, c.y * 60, seed)))
            if q < hr: dead.append(f); break
    bmesh.ops.delete(bm, geom=list(set(dead)), context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.normal_update()
    for v in bm.verts: v.co += v.normal * offset
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = link(bpy.data.objects.new(name, me))
    return ob   # single-sided: solidified thin cloth tore apart under decimation (spikes, black bake holes)

def uv_sphere(name, c, r, scale=(1, 1, 1), seg=(64, 40), cut=None):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=r)
    for v in bm.verts:
        p = g_of(v.co); v.co = G(c[0] + p.x * scale[0], c[1] + p.y * scale[1], c[2] + p.z * scale[2])
    if cut: bmesh.ops.delete(bm, geom=[f for f in bm.faces if cut(g_of(f.calc_center_median()))], context='FACES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return link(bpy.data.objects.new(name, me))

def ring(name, c, r, h, depth=1.0, seg=48):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=seg, radius1=r, radius2=r, depth=h)
    for v in bm.verts:
        p = g_of(v.co); v.co = G(c[0] + p.x, c[1] + p.y, c[2] + p.z * depth)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = link(bpy.data.objects.new(name, me))
    sol = ob.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = 0.006; return subdivide(apply_mods(ob), 1)

def surface_points(ob, n, filt, rnd):
    """Random points on a mesh surface (game coords + normal) passing filt(p_game, n_game)."""
    me = ob.data; out = []; polys = list(me.polygons)
    for _ in range(n * 40):
        if len(out) >= n: break
        f = polys[rnd.randrange(len(polys))]; p = g_of(f.center); nn = g_of(f.normal)
        if filt(p, nn): out.append((p, nn))
    return out

def blur(img, r=1):
    w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); a = px.reshape(h, w, 4)
    for _ in range(r): a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    img.pixels.foreach_set(a.ravel())

def emit_material(name, layer='Col'):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes
    for n in list(N): N.remove(n)
    a = N.new('ShaderNodeVertexColor'); a.layer_name = layer; e = N.new('ShaderNodeEmission'); o = N.new('ShaderNodeOutputMaterial')
    nt.links.new(a.outputs['Color'], e.inputs['Color']); nt.links.new(e.outputs['Emission'], o.inputs['Surface']); return m

# ==================================================================================================== HOUNDS
# Game axes: x = side, y = up, z = forward (snout toward +z), ground at y = 0. A starved mastiff-sized hound,
# shoulder ~0.78 m. Same "sponge" rot flesh as the Drowned, mangy wet hide, ribs and spine showing, a torn flank,
# snarling jaw full of broken teeth, rusted anchor-chain collar, barnacles and kelp from the harbour.
if len(args) <= 3: VARIANTS = [0, 1]
HSKINS = ['#5c6652', '#5a5242']   # darker, sicker hide than the first pass
HIDE = ['#1c1e18', '#261c16']
SKULL = (-0.072, 0.885, 0.715)      # left cheek torn off: bare skull + molars showing
JAW_HINGE, JAW_OPEN = (0.0, 0.83, 0.69), 0.26   # rest pose: jaw hangs open in a snarl (radians)
EYES = [(s * 0.047, 0.926, 0.792) for s in (-1, 1)]
REG = dict(torso=0, chest=1, head=2, jaw=3, legFL=4, legFR=5, legBL=6, legBR=7, tail=8)   # skinning regions (game side)
WOUND = (-0.172, 0.63, 0.1)
HEAD_DROP = 0.11   # head + neck slung low and forward: a stalking, hackles-up carriage
def _drop(z): t = np.clip((np.asarray(z) - 0.36) / 0.3, 0, 1); return HEAD_DROP * t * t * (3 - 2 * t)
def head_drop_pt(p): return (p[0], p[1] - float(_drop(p[2])), p[2])
def head_lift_pt(p): return (p[0], p[1] + float(_drop(p[2])), p[2])
def head_drop(ob):
    P, _ = arrays(ob); Pg = game_xyz(P); P[:, 2] -= _drop(Pg[:, 2]); set_co(ob, P)   # game y = blender z

def region_of(p):
    """Per-vertex region for the fused body surface (game coords)."""
    x, y, z = p
    if z < -0.52 and y > 0.4: return REG['tail']
    if z > 0.56 and y > 0.74: return REG['head']
    if y < 0.5 or (abs(x) > 0.1 and y < 0.56 and (z > 0.18 or z < -0.24)):
        if z > 0: return REG['legFL'] if x < 0 else REG['legFR']
        return REG['legBL'] if x < 0 else REG['legBR']
    if z > 0.4 and y > 0.7: return REG['head']          # neck rides with the head
    return REG['chest'] if z > 0.0 else REG['torso']

def solid_colour(ob, hexcol, seed, dirt=0.4, rough=0.6):
    Pg = game_xyz(arrays(ob)[0]); n_ = fnoise(Pg, 60, seed, 'noise') * 0.5 + 0.5
    paint(ob, np.clip(lerp(np.tile(hexc(hexcol), (len(Pg), 1)), hexc('#2a2418'), n_ * dirt), 0, 1), rough)

def tint(ob, a, b, scale, seed, bias=0.0, rough=0.5):
    Pg = game_xyz(arrays(ob)[0]); t = np.clip(fnoise(Pg, scale, seed, 'noise') * 0.5 + 0.5 + bias, 0, 1)
    paint(ob, np.clip(lerp(np.tile(hexc(a), (len(Pg), 1)), hexc(b), t), 0, 1), rough)

# scattered damage, positions shared by sculpt and paint (game coords, undropped)
BITES = [(0.085, 0.79, 0.44), (0.095, 0.77, 0.47), (-0.155, 0.36, 0.24), (-0.15, 0.33, 0.255), (0.14, 0.5, -0.36), (0.146, 0.47, -0.35)]
SORES = [(0.12, 0.72, -0.12, 0.035), (-0.1, 0.78, -0.3, 0.03), (0.07, 0.86, 0.5, 0.025), (-0.14, 0.55, -0.42, 0.03), (0.16, 0.62, 0.2, 0.028), (-0.06, 0.93, 0.62, 0.02)]
CREASES = [((0, 0.82, 0.45), (0, 0.3, 1), 0.1, 0.013)] + [c for s in (-1, 1) for c in (
    ((s * 0.14, 0.4, 0.22), (0, -1, 0.1), 0.055, 0.008), ((s * 0.125, 0.115, 0.28), (0, -1, 0.15), 0.035, 0.006),
    ((s * 0.12, 0.17, -0.5), (0, -1, 0.2), 0.04, 0.007), ((s * 0.13, 0.46, -0.31), (0, -1, 0.3), 0.05, 0.01))]
SCARS = [((0.15, 0.72, 0.25), (0.165, 0.6, 0.12)), ((-0.152, 0.7, 0.3), (-0.165, 0.6, 0.18)), ((0.13, 0.75, -0.2), (0.155, 0.62, -0.28)),
         ((-0.125, 0.8, -0.1), (-0.155, 0.68, -0.22)), ((0.05, 0.935, 0.68), (0.07, 0.955, 0.58))]
FUR = {}
MUSCLE = (0.165, 0.6, -0.4)          # torn hide over the right haunch: raw striated muscle
INCISION = [((0.09, 0.84, 0.34), (0.1, 0.74, 0.5)), ((-0.03, 0.83, -0.32), (0.03, 0.83, -0.32))]   # crude surgery: neck seam + cable ports

def hound_body(v):
    c = Clay(f'hB{v}', res=0.0042)
    gaunt = 1.0 if v == 0 else 1.25
    # ---- trunk: deep keel chest, starved waist tuck, bony croup
    c.ell((0, 0.66, 0.16), (0.165, 0.2, 0.28)).ell((0, 0.51, 0.2), (0.1, 0.085, 0.17))
    c.ell((0, 0.71, -0.16), (0.112 / gaunt ** 0.3, 0.1, 0.2)).ell((0, 0.69, -0.38), (0.13, 0.12, 0.15))
    c.ell((0, 0.6, -0.08), (0.1, 0.06, 0.12), neg=True, stiff=1.2)                          # sunken belly
    for i in range(15):                                                                         # spine knuckles
        z = 0.38 - i * 0.06; top = 0.855 if z > 0.0 else 0.81 + 0.01 * math.cos(z * 6)
        c.ell((0, top - 0.004, z), (0.02, 0.017, 0.021))
    for s in (-1, 1):
        c.ell((s * 0.11, 0.75, 0.3), (0.05, 0.13, 0.09), tilt=((1, 0, 0), 0.35))              # shoulder blades
        c.ell((s * 0.1, 0.6, -0.38), (0.07, 0.15, 0.13))                                       # haunches
        c.ell((s * 0.115, 0.76, -0.4), (0.03, 0.03, 0.03))                                     # hip points
        for k in range(7):                                                                      # starved ribs, intercostal grooves
            z = 0.33 - k * 0.065
            c.cap((s * 0.1, 0.83, z), (s * 0.158, 0.64, z - 0.03), 0.011).cap((s * 0.158, 0.64, z - 0.03), (s * 0.112, 0.48, z - 0.01), 0.009)
            if k < 6: c.cap((s * 0.16, 0.78, z - 0.034), (s * 0.178, 0.6, z - 0.064), 0.0065 * gaunt, neg=True, stiff=1.5)
    c.ell(WOUND, (0.05, 0.07, 0.09), neg=True)                                                  # the torn left flank
    # ---- neck: thick and roped, slung low and forward like a stalking dog
    c.cap((0, 0.76, 0.36), (0, 0.86, 0.6), 0.088).ell((0, 0.79, 0.47), (0.1, 0.11, 0.12), tilt=((1, 0, 0), -0.6))
    for s in (-1, 1): c.cap((s * 0.06, 0.82, 0.4), (s * 0.045, 0.88, 0.62), 0.03)          # neck tendons
    # ---- skull + muzzle
    c.ell((0, 0.9, 0.68), (0.08, 0.075, 0.1)).ell((0, 0.925, 0.6), (0.06, 0.06, 0.06))
    c.cap((0, 0.97, 0.62), (0, 0.955, 0.75), 0.012)                                           # sagittal crest
    for s in (-1, 1):
        c.ell((s * 0.042, 0.94, 0.77), (0.036, 0.02, 0.035), tilt=((0, 0, 1), s * -0.35))     # brow ridge, scowling
        c.ell((s * 0.066, 0.865, 0.7), (0.034, 0.05, 0.06))                                   # masseter
        c.ell((s * 0.03, 0.872, 0.86), (0.03, 0.03, 0.07))                                    # upper lip / muzzle side
        c.ell(EYES[0 if s < 0 else 1], (0.021, 0.017, 0.019), neg=True)                       # eye socket
        c.ell((s * 0.011, 0.884, 0.982), (0.0065, 0.006, 0.01), neg=True)                     # nostril
        c.cap((s * 0.043, 0.846, 0.74), (s * 0.02, 0.852, 0.94), 0.011, neg=True)            # snarl: lips pulled off the teeth
        c.cap((s * 0.03, 0.905, 0.88), (s * 0.012, 0.915, 0.94), 0.006)                       # snarl wrinkles
        c.cap((s * 0.036, 0.9, 0.85), (s * 0.016, 0.912, 0.9), 0.0055)
        c.cap((s * 0.04, 0.893, 0.82), (s * 0.022, 0.906, 0.865), 0.005).cap((s * 0.026, 0.912, 0.91), (s * 0.01, 0.918, 0.95), 0.0045)
        c.cap((s * 0.052, 0.87, 0.8), (s * 0.05, 0.855, 0.84), 0.006)                       # jowl fold
        ear = 1.0 if s > 0 else 0.55                                                            # left ear torn half off
        c.cap((s * 0.05, 0.955, 0.64), (s * (0.06 + 0.03 * ear), 0.965 + 0.025 * ear, 0.64 - 0.1 * ear), 0.016)
        c.ell((s * 0.07, 0.965 + 0.015 * ear, 0.6 - 0.03 * ear), (0.012, 0.022 * ear, 0.05 * ear), tilt=((1, 0, 0), 0.5))
    c.cap((0, 0.888, 0.76), (0, 0.872, 0.93), 0.036).ell((0, 0.884, 0.958), (0.021, 0.018, 0.017))
    # ---- legs
    for s in (-1, 1):
        x = s * 0.14
        c.cap((x, 0.64, 0.3), (x, 0.4, 0.24), 0.055).ell((x, 0.4, 0.22), (0.036, 0.042, 0.036))     # upper arm, elbow
        c.cap((x, 0.4, 0.24), (s * 0.125, 0.11, 0.28), 0.04).cap((s * 0.125, 0.11, 0.28), (s * 0.125, 0.045, 0.33), 0.031)
        c.ell((s * 0.125, 0.115, 0.28), (0.03, 0.028, 0.03))                                          # wrist knob
        c.ell((s * 0.125, 0.034, 0.36), (0.043, 0.03, 0.055))                                          # paw
        x = s * 0.12
        c.cap((s * 0.1, 0.62, -0.38), (x, 0.38, -0.27), 0.072).cap((x, 0.38, -0.27), (x, 0.17, -0.49), 0.045)  # thigh, gaskin
        c.ell((x, 0.17, -0.5), (0.026, 0.034, 0.03))                                                    # hock
        c.cap((x, 0.17, -0.49), (x, 0.045, -0.44), 0.027).ell((x, 0.034, -0.41), (0.04, 0.03, 0.05))
        for zz in (0.36, -0.41):                                                                         # toes
            for t in (-1.5, -0.5, 0.5, 1.5):
                c.ell((s * 0.125 + t * 0.017, 0.027, zz + 0.045 - abs(t) * 0.01), (0.012, 0.017, 0.016))
    # ---- detail anatomy: leg tendons and veins, triceps/stifle muscle, pecs, ear notches, bite punctures
    for s in (-1, 1):
        c.ell((s * 0.148, 0.54, 0.28), (0.022, 0.055, 0.03))                                         # triceps
        c.ell((s * 0.13, 0.46, -0.31), (0.035, 0.06, 0.05))                                         # stifle muscle
        c.cap((s * 0.125, 0.36, 0.215), (s * 0.122, 0.13, 0.255), 0.009)                            # flexor tendon (front)
        c.cap((s * 0.12, 0.34, -0.3), (s * 0.12, 0.2, -0.52), 0.011)                                 # achilles (hind)
        c.cap((s * 0.125, 0.16, -0.505), (s * 0.12, 0.07, -0.47), 0.008)
        for k in range(3):                                                                            # bulging leg veins
            z0 = 0.27 + 0.012 * k; c.cap((s * 0.152, 0.38 - 0.06 * k, z0), (s * 0.148, 0.3 - 0.07 * k, z0 + 0.015), 0.0045)
            c.cap((s * 0.152, 0.36 - 0.05 * k, -0.3 - 0.03 * k), (s * 0.15, 0.27 - 0.05 * k, -0.36 - 0.03 * k), 0.0045)
        ear = 1.0 if s > 0 else 0.55
        for k in range(2 if s > 0 else 3):                                                            # torn notches in the ear edge
            c.ell((s * (0.072 + 0.01 * k), 0.975 + 0.012 * k * ear, 0.565 - 0.02 * k), (0.012, 0.01, 0.01), neg=True)
    for (bx, by, bz) in BITES:                                                                        # old bite punctures
        c.ell((bx, by, bz), (0.007, 0.007, 0.007), neg=True)
    # ---- tail: a bitten-off stump
    prev = (0, 0.75, -0.5)
    for i, r in enumerate((0.034, 0.028, 0.023, 0.018)):
        nxt = (0.01 * math.sin(i * 1.3), 0.75 - 0.08 * (i + 1) - 0.015 * i * i, -0.5 - 0.075 * (i + 1)); c.cap(prev, nxt, r); prev = nxt
    return c.mesh(f'h{v}__body')

def hound_jaw(v):
    c = Clay(f'hJ{v}', res=0.004)
    c.cap((0, 0.83, 0.69), (0, 0.8, 0.9), 0.03)
    for s in (-1, 1): c.ell((s * 0.04, 0.822, 0.74), (0.026, 0.03, 0.05)).cap((s * 0.03, 0.81, 0.8), (s * 0.014, 0.797, 0.9), 0.016)
    c.ell((0, 0.83, 0.84), (0.022, 0.008, 0.05), neg=True)                                     # tongue trough
    return c.mesh(f'h{v}__jaw')

def hound_detail(ob, v, hide_on=True):
    """Sponge rot flesh (as the Drowned) + mangy, wet clumped hide over the back."""
    Pg = game_xyz(arrays(ob)[0])
    lump = fnoise(Pg, 22, v, 'fractal'); vein = fnoise(Pg, 34, v + 7, 'veins'); veins = np.clip(1 - vein / 0.05, 0, 1)
    d1 = fnoise(Pg, 72, v + 9, 'pores'); d2 = fnoise(Pg, 170, v + 13, 'pores')
    pit = np.clip(1 - d1 / 0.42, 0, 1) ** 1.2; fine = np.clip(1 - d2 / 0.3, 0, 1); rim = np.clip(1 - np.abs(d1 - 0.5) / 0.12, 0, 1)
    if hide_on:
        fur = fnoise(Pg, 60, v + 21, 'ridged', (1.0, 1.0, 0.18), 3)                             # strands combed back along -z
        clump = fnoise(Pg, 9, v + 23, 'fractal')
        hide = np.clip((clump + 0.4) * 2.6, 0, 1) * np.clip((Pg[:, 1] - 0.36) * 4, 0, 1)        # patchy hide over back and neck
        hide = hide * (1 - np.clip(falloff(Pg, WOUND, 0.16) * 1.6, 0, 1))                       # torn away around the flank wound
        hide = hide * np.clip(1 - falloff(Pg, (0, 0.88, 0.86), 0.12) * 2, 0, 1)                 # bare muzzle
        hide = np.clip(hide, 0, 1)
    else:
        fur = np.zeros(len(Pg), np.float32); hide = np.zeros(len(Pg), np.float32)
    if hide_on:
        mus = np.clip(falloff(Pg, MUSCLE, 0.075) * 2.2, 0, 1); hide = hide * (1 - mus)
        fib = fnoise(Pg, 220, v + 31, 'ridged', (1.0, 0.12, 1.0), 2) * mus                          # fibres run down the leg
        sore = sum(falloff(Pg, (x, y, z), r * 1.3) for x, y, z, r in SORES); sore = np.clip(sore * 2.5, 0, 1); hide = hide * (1 - sore)
        crack = np.clip(1 - fnoise(Pg, 150, v + 41, 'veins') / 0.04, 0, 1) * np.clip(falloff(Pg, (0, 0.884, 0.958), 0.03) * 4, 0, 1)
        # skin creases ringing the limbs at the joints and across the neck scruff, wavering with the lumps
        wrk = np.zeros(len(Pg), np.float32)
        for c_, ax_, r_, per in CREASES:
            a_ = np.asarray(ax_, float); a_ /= np.linalg.norm(a_); q_ = Pg - np.array(c_)
            m_ = np.clip(1 - np.linalg.norm(q_, axis=1) / r_, 0, 1) ** 1.5
            wrk += m_ * np.clip(np.sin((q_ @ a_) * 2 * np.pi / per + lump * 5) * 1.6 - 0.6, 0, 1)
        wrk = np.clip(wrk, 0, 1) * (1 - hide * 0.7)
        # old raised scars across the flanks, shoulders and brow
        scar = np.zeros(len(Pg), np.float32)
        for a_, b_ in SCARS:
            a_, b_ = np.array(a_), np.array(b_); ab = b_ - a_; t_ = np.clip(((Pg - a_) @ ab) / (ab @ ab), 0, 1)
            dd = np.linalg.norm(Pg - (a_ + t_[:, None] * ab), axis=1); scar = np.maximum(scar, np.clip(1 - dd / 0.007, 0, 1) ** 0.7)
        scar = scar * (1 - hide); hide = hide * (1 - scar)
    else:
        mus = fib = sore = crack = wrk = scar = np.zeros(len(Pg), np.float32)
    skin = 1 - hide
    displace(ob, lambda P, N: -wrk * 0.0013 + scar * 0.0012 - mus * 0.004 + fib * 0.0016 - sore * 0.0016 + (fine * sore) * 0.001 - crack * 0.0008 + lump * 0.0024 + veins * 0.0006 * skin + (-pit * 0.0038 - fine * 0.001 + rim * 0.0007) * skin
             + hide * (0.0026 + (fur - 0.55) * 0.0034))
    return dict(wrk=wrk, scar=scar, veins=veins, lump=lump, pit=np.maximum(pit, fine * 0.6) * skin * (1 - mus), rim=rim * skin, hide=hide, fur=fur, mus=mus, fib=fib, sore=sore, crack=crack)

def hound_colour(ob, v, d):
    Pg = game_xyz(arrays(ob)[0]); n = len(Pg); b = fnoise(Pg, 6, v + 11, 'noise') * 0.5 + 0.5
    c = lerp(np.tile(hexc(HSKINS[v % 2]), (n, 1)), hexc('#4a3a46'), np.clip((b - 0.56) * 1.8, 0, 1))          # bruising
    c = lerp(c, hexc('#3e4a5e'), d['veins'] * 0.5)
    c = c * (0.93 + 0.13 * d['lump'][:, None])
    c = lerp(c, hexc('#6a5e44'), 0.33)                                                                         # the Drowned's rot tone
    c = lerp(c, hexc('#e8dcb0'), d['rim'] * 0.25); c = lerp(c, hexc('#26100a'), d['pit'] * 0.8)
    fur = lerp(np.tile(hexc(HIDE[v % 2]), (n, 1)), hexc('#0e0d0a'), np.clip((d['fur'] - 0.5) * 2, 0, 1))
    fur = lerp(fur, hexc('#5a5040'), np.clip((Pg[:, 1] - 0.82) * 8, 0, 1) * 0.35)                            # salt-dried tips on the ridge
    c = lerp(c, fur, d['hide'])
    c = lerp(c, hexc('#2a2418'), np.clip((0.22 - Pg[:, 1]) * 4, 0, 1))                                        # mud to the paws
    c = lerp(c, hexc('#5a1210'), np.clip((fnoise(Pg, 20, v + 5, 'noise') - 0.5) * 2.2, 0, 1) * (1 - d['hide']))  # dried blood
    c = lerp(c, hexc('#2a0505'), falloff(Pg, WOUND, 0.11) * 2.4)                                              # the wound
    c = lerp(c, hexc('#6a0e0a'), falloff(Pg, WOUND, 0.15) * 1.2)
    for e in EYES: c = lerp(c, hexc('#0e0806'), falloff(Pg, e, 0.04) * 2.2)                                   # sunken sockets
    sk = falloff(Pg, SKULL, 0.042)                                                                             # torn cheek: raw rim, bone inside
    c = lerp(c, hexc('#4a0a08'), np.clip(sk * 6, 0, 1)); c = lerp(c, hexc('#d6cba6'), np.clip((sk - 0.3) * 4, 0, 1))
    c = lerp(c, hexc('#3a0604'), np.clip(1 - fnoise(Pg, 90, v + 51, 'veins') / 0.05, 0, 1) * np.clip((Pg[:, 1] - 0.55) * 3, 0, 1) * 0.35)  # blood runnels
    c = lerp(c, hexc('#0c0a0a'), falloff(Pg, (0, 0.882, 0.97), 0.035) * 2.5)                                  # nose leather
    for s in (-1, 1):
        lip = np.exp(-((Pg[:, 0] - s * 0.03) / 0.02) ** 2) * np.clip(1 - np.abs(Pg[:, 1] - 0.85) / 0.02, 0, 1) * (Pg[:, 2] > 0.74)
        c = lerp(c, hexc('#4a0c0a'), lip)                                                                       # raw gum line
        for k in range(3):                                                                                      # blood drool off the chops
            x = s * (0.03 + 0.008 * k); ln = 0.05 + 0.04 * k
            m = (Pg[:, 1] < 0.85) & (Pg[:, 1] > 0.85 - ln) & (Pg[:, 2] > 0.8) & (Pg[:, 2] < 0.9)
            c = lerp(c, hexc('#3a0604'), np.exp(-((Pg[:, 0] - x) / 0.006) ** 2) * m * 0.85)
    # raw muscle, mange sores (crusted rims), bite punctures, cracked nose, black paw pads, surgical seams
    c = lerp(c, lerp(np.tile(hexc('#7a1a14'), (n, 1)), hexc('#d8a090'), d['fib'] * 0.8), d['mus'])
    c = lerp(c, hexc('#a0403a'), d['sore'] * 0.8); c = lerp(c, hexc('#4a2a1a'), np.clip(d['sore'] * (1 - d['sore']) * 4, 0, 1) * 0.7)
    for bp in BITES: c = lerp(c, hexc('#1a0404'), falloff(Pg, bp, 0.012) * 3); c = lerp(c, hexc('#5a1010'), falloff(Pg, bp, 0.03) * 0.9)
    c = lerp(c, hexc('#3a3634'), d['crack'] * 0.8)
    c = lerp(c, hexc('#241814'), d['wrk'] * 0.45)                                                              # grime in the creases
    c = lerp(c, hexc('#b49484'), d['scar'] * 0.65)                                                             # pale, shiny scar tissue
    c = lerp(c, hexc('#141010'), np.clip((0.022 - Pg[:, 1]) * 120, 0, 1))
    for a_, b_ in INCISION:
        a_, b_ = np.array(a_), np.array(b_); ab = b_ - a_; t = np.clip(((Pg - a_) @ ab) / (ab @ ab), 0, 1); dd = np.linalg.norm(Pg - (a_ + t[:, None] * ab), axis=1)
        c = lerp(c, hexc('#3a0c0a'), np.clip(1 - dd / 0.006, 0, 1)); c = lerp(c, hexc('#8a3a30'), np.clip(1 - dd / 0.018, 0, 1) * 0.5)
    rough = 0.42 + 0.25 * b + 0.25 * d['pit'] - 0.12 * d['hide'] * (1 - d['fur'])                              # wet matted fur stays glossy
    rough = np.where(falloff(Pg, (0, 0.882, 0.97), 0.03) > 0.1, 0.15, rough)                                  # wet nose
    rough = rough - 0.25 * d.get('mus', 0) - 0.15 * d.get('sore', 0) - 0.12 * d.get('scar', 0) + 0.1 * d.get('wrk', 0)                                              # raw tissue glistens
    paint(ob, np.clip(c, 0, 1), rough)

def build_hound(v):
    rnd = random.Random(900 + v); parts = []
    body = hound_body(v); body = subdivide(body, 2); body = smooth(body, 0.35, 2)   # 2 levels: ~1 mm vertices, the 2K bake's texel size
    hound_colour(body, v, hound_detail(body, v)); parts.append((body, region_of))
    jaw = subdivide(hound_jaw(v), 2); jaw = smooth(jaw, 0.35, 2); hound_colour(jaw, v, hound_detail(jaw, v + 30, hide_on=False))
    parts.append((jaw, 'jaw'))
    # ---- teeth: upper arch under the muzzle, lower on the jaw, big fangs at the front, some snapped off
    # upper and lower rows are SEPARATE metaball families (same family fused them into columns that stretched on the bite),
    # staggered half a tooth apart so they interlock instead of meeting tip to tip
    for row, (y0, dy, stag, reg) in enumerate(((0.838, -1, 0.0, 'head'), (0.818, 1, 0.011, 'jaw'))):
        t = Clay(f'hT{row}{v}', res=0.0018)
        for i in range(9):
            zz = 0.92 - stag - i * 0.022
            if rnd.random() < 0.13 and i > 0: continue
            w = 0.022 + i * 0.003; fang = i == 0
            h = ((0.036 if row == 0 else 0.026) if fang else 0.009 + rnd.random() * 0.004) * (0.45 if (rnd.random() < 0.15 and not fang) else 1)
            for s in (-1, 1):
                if fang:   # tapered to a point and hooked back a little (one even capsule read as a bent copper pipe)
                    P_ = [(s * w * (1 - 0.2 * k), y0 - dy * 0.003 + dy * h * k, zz + 0.004 * k - 0.007 * k * k) for k in (0.0, 0.4, 0.75, 1.0)]
                    for (pa, pb, r_) in zip(P_, P_[1:], (0.0058, 0.0042, 0.0024)): t.cap(pa, pb, r_)
                else: t.cap((s * w, y0 - dy * 0.003, zz), (s * w, y0 + dy * h, zz), 0.0042)
        tm = t.mesh(f'h{v}__teeth{row}'); tint(tm, '#e4d8b4', '#4a2a1e', 120, v + row, 0.15, 0.3); parts.append((tm, reg))   # ivory, dirty at the roots
    gu = Clay(f'hGu{v}', res=0.0025); gl = Clay(f'hGl{v}', res=0.0025)                            # gums (upper / lower) + tongue
    for s in (-1, 1): gu.cap((s * 0.024, 0.842, 0.92), (s * 0.044, 0.842, 0.74), 0.006); gl.cap((s * 0.022, 0.815, 0.9), (s * 0.04, 0.815, 0.74), 0.006)
    gl.ell((0.004, 0.822, 0.83), (0.019, 0.006, 0.06))
    for gg, reg, nm in ((gu, 'head', 'gums0'), (gl, 'jaw', 'gums1')):
        gm = gg.mesh(f'h{v}__{nm}'); tint(gm, '#6a1e1e', '#2a0606', 60, v, 0.0, 0.2); parts.append((gm, reg))
    cl = Clay(f'hC{v}', res=0.0018)                                                              # claws
    for s in (-1, 1):
        for zz in (0.36, -0.41):
            for k in (-1.5, -0.5, 0.5, 1.5):
                x = s * 0.125 + k * 0.017; z0 = zz + 0.058 - abs(k) * 0.01
                cl.cap((x, 0.022, z0), (x, 0.012, z0 + 0.022), 0.0048).cap((x, 0.012, z0 + 0.022), (x, 0.002, z0 + 0.036), 0.0024)   # long hooked talons
    cm = cl.mesh(f'h{v}__claws'); solid_colour(cm, '#1a1410', 41, 0.3, rough=0.35); parts.append((cm, region_of))
    r = Clay(f'hR{v}', res=0.0028)                                                               # bare ribs across the torn flank
    for k in range(3):
        z = 0.16 - k * 0.055
        r.cap((-0.15, 0.7, z), (-0.172, 0.63, z - 0.012), 0.007).cap((-0.172, 0.63, z - 0.012), (-0.155, 0.56, z - 0.006), 0.0065)
    ribs = r.mesh(f'h{v}__ribs'); tint(ribs, '#d8ceb0', '#6a2a1e', 90, v, -0.1, 0.45); parts.append((ribs, 'chest'))
    # ---- rusted anchor-chain collar: links alternate flat / on edge around the neck, a broken length dangles
    a0 = Vector((0, 0.8, 0.47)); ax = Vector((0, 0.1, 0.22)).normalized(); u = Vector((1, 0, 0)); w_ = ax.cross(u)
    ch = Clay(f'hK{v}', res=0.0022); NL = 18
    for i in range(NL):
        t0 = 2 * math.pi * i / NL; t1 = 2 * math.pi * (i + 0.8) / NL; R = 0.112
        p0 = a0 + (u * math.cos(t0) + w_ * math.sin(t0)) * R; p1 = a0 + (u * math.cos(t1) + w_ * math.sin(t1)) * R
        off = (ax if i % 2 else ((p0 + p1) / 2 - a0).normalized()) * 0.007
        ch.cap(tuple(p0 + off), tuple(p1 + off), 0.0045).cap(tuple(p0 - off), tuple(p1 - off), 0.0045)
    for i in range(4):
        q0 = a0 + w_ * -0.112 + Vector((0.004 * i, -0.03 * i, 0.01 * i)); ch.cap(tuple(q0), tuple(q0 + Vector((0.002, -0.026, 0.008))), 0.0045)
    km = ch.mesh(f'h{v}__chain'); tint(km, '#5a3018', '#2a1a12', 70, v, 0.0, 0.85); parts.append((km, 'head'))
    # ---- barnacles crusted along the spine/shoulders, kelp off the belly and collar
    barn = Clay(f'hN{v}', res=0.0022)
    for p, nn in surface_points(body, 22 + 6 * v, lambda p, n: p.y > 0.74 and n.y > 0.45 and -0.45 < p.z < 0.45, rnd):
        q = p + nn * 0.003; rr = rnd.uniform(0.006, 0.013)
        barn.ell((q.x, q.y, q.z), (rr, rr * 0.6, rr)); barn.ell((q.x + nn.x * rr * 0.4, q.y + nn.y * rr * 0.4, q.z + nn.z * rr * 0.4), (rr * 0.35,) * 3, neg=True)
    bm_ = barn.mesh(f'h{v}__barnacles'); solid_colour(bm_, '#a8a090', 95, 0.8, rough=0.92); parts.append((bm_, region_of))
    weed = Clay(f'hW{v}', res=0.0028)
    for k in range(6):
        if k < 4: sx, sy, sz = rnd.uniform(-0.07, 0.07), 0.44, rnd.uniform(-0.05, 0.28)
        else: sx, sy, sz = rnd.uniform(-0.06, 0.06), 0.7, 0.46 + rnd.uniform(-0.02, 0.02)
        L = rnd.uniform(0.1, 0.2); prev = (sx, sy, sz)
        for i in range(1, 6):
            nxt = (sx + math.sin(i * 1.7 + k) * 0.01, sy - L * i / 5, sz - 0.01 * i); weed.cap(prev, nxt, 0.005 - i * 0.0006); prev = nxt
    wm = weed.mesh(f'h{v}__seaweed'); tint(wm, '#2f4a26', '#141e10', 40, v, 0.0, 0.2)
    parts.append((wm, lambda p: REG['head'] if p[2] > 0.4 else REG['chest']))
    parts += detail_extras(v, rnd, body)
    # ---- bone spurs erupting through the hide: neck ridge, shoulders, elbows, tail stump (clear of the turret saddle)
    sp = Clay(f'hP{v}', res=0.0018)
    def spur(base, tip, r):
        base, tip = Vector(base), Vector(tip); mid = base.lerp(tip, 0.55) + Vector((0, 0.004, 0))
        sp.cap(tuple(base), tuple(mid), r).cap(tuple(mid), tuple(tip), r * 0.45)
    for i in range(5):
        z = 0.39 + i * 0.048; yt = 0.84 + (z - 0.36) / 0.24 * 0.1 - float(_drop(z)) * 0
        L = 0.05 + 0.025 * math.sin(i * 1.9 + v) ** 2
        spur((0, yt - 0.012, z), (0.006 * math.sin(i + v), yt + L, z - 0.03), 0.0085)
    for s in (-1, 1):
        spur((s * 0.14, 0.8, 0.34), (s * 0.2, 0.87, 0.3), 0.009)                                   # shoulder blade breaking out
        spur((s * 0.13, 0.46, 0.3), (s * 0.15, 0.43, 0.22), 0.008)                                 # elbow spur, swept back
    for i, (z, L) in enumerate(((-0.56, 0.04), (-0.63, 0.035))):
        yt = 0.75 - 0.08 * (i + 1) + 0.03; spur((0, yt - 0.01, z), (0, yt + L, z - 0.02), 0.0075)
    spm = sp.mesh(f'h{v}__spurs'); Pg = game_xyz(arrays(spm)[0])
    tip_n = np.clip(fnoise(Pg, 70, v + 61, 'noise') * 0.5 + 0.5, 0, 1)
    paint(spm, np.clip(lerp(np.tile(hexc('#d8ccaa'), (len(Pg), 1)), hexc('#5a0e0a'), tip_n * 0.7), 0, 1), 0.35); parts.append((spm, region_of))
    # exposed molars through the torn cheek
    mo = Clay(f'hO{v}', res=0.0015)
    for k in range(3): mo.ell((SKULL[0] + 0.012, 0.845 - 0.002 * k, SKULL[2] + 0.025 - 0.02 * k), (0.006, 0.008, 0.008))
    mom = mo.mesh(f'h{v}__molars'); tint(mom, '#d8c890', '#4a2a1e', 120, v, 0.3, 0.3); parts.append((mom, 'head'))
    # ---- drool: bloody strings hanging off the lower lip, thinning to a drop (they swing with the jaw)
    dr = Clay(f'hD{v}', res=0.0007)   # fine: at 1.1 mm the thin strings came out as fat rods
    for s_, z0, L in ((-1, 0.86, 0.07), (-1, 0.82, 0.045), (1, 0.875, 0.055), (1, 0.835, 0.085), (1, 0.8, 0.035)):
        x0 = s_ * (0.024 + 0.01 * rnd.random()); prev = (x0, 0.795, z0); n_ = 5
        for i in range(1, n_ + 1):
            t_ = i / n_; nxt = (x0 + 0.004 * math.sin(i * 1.7 + v), 0.795 - L * t_, z0 - 0.012 * t_ * t_); dr.cap(prev, nxt, 0.0013 - 0.0007 * t_); prev = nxt
        dr.ell(prev, (0.0019, 0.0026, 0.0019))
    drm = dr.mesh(f'h{v}__drool'); solid_colour(drm, '#3d0b09', 77, 0.2, rough=0.04); parts.append((drm, 'jaw'))
    # ---- hang the jaw open: rotate every jaw-region part about the hinge (game coords)
    a = JAW_OPEN; hy, hz = JAW_HINGE[1], JAW_HINGE[2]
    for o, reg in parts:
        if reg != 'jaw': continue
        P, _ = arrays(o); Pg = game_xyz(P); dy = Pg[:, 1] - hy; dz = Pg[:, 2] - hz
        y2 = hy + dy * math.cos(a) - dz * math.sin(a); z2 = hz + dy * math.sin(a) + dz * math.cos(a)
        set_co(o, np.stack([Pg[:, 0], -z2, y2], 1))
    return parts

def tangent_flow(p, n, up=0.0):
    """Fur lies back along -z and down the flanks, tangent to the surface; up lifts it off the skin (hackles)."""
    f = Vector((0, -0.35, -1.0)); f = (f - n * f.dot(n)).normalized(); return (f + n * up).normalized()

def detail_extras(v, rnd, body):
    out = []
    # ---- wet fur clumps over the hide: hundreds of tapered locks, hackles bristling along the neck and spine
    off = Vector(((v + 23) * 7.13, (v + 23) * 3.31, (v + 23) * 5.77))
    def hide_at(p):   # same mask hound_detail paints (fractal clumps, back and neck only)
        h = min(1, max(0, (noise.fractal(Vector((p.x * 9, p.y * 9, p.z * 9)) + off, 0.7, 2.1, 4) + 0.4) * 2.6)) * min(1, max(0, (p.y - 0.36) * 4))
        q = np.array([[p.x, p.y, p.z]]); h *= 1 - min(1, falloff(q, WOUND, 0.16)[0] * 1.6); h *= 1 - min(1, falloff(q, MUSCLE, 0.075)[0] * 2.2)
        return h * max(0, 1 - falloff(q, (0, 0.88, 0.86), 0.12)[0] * 2)
    def ok(p, n): return n.y > -0.35 and -0.56 < p.z < 0.66 and hide_at(p) > 0.55
    # wet clumps as alpha cards (fur_cards() builds them; they ship as a second mesh, h<v>__fur)
    FUR[v] = []
    for p, n in surface_points(body, 2300 + 300 * v, ok, rnd):
        hack = max(0.0, 1 - abs(p.x) / 0.045) * (1.0 if p.y > 0.76 and p.z > -0.1 else 0.3)          # hackles bristle along the neck/shoulder ridge
        L = rnd.uniform(0.024, 0.042) * (1 + 0.5 * hack); d = tangent_flow(p, n, 0.05 + 0.7 * hack)  # otherwise wet and plastered flat
        d = (d + Vector((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.05, 0.05), rnd.uniform(-0.15, 0.15)))).normalized()
        root = p + n * 0.0008; mid = root + d * L * 0.5 + n * (0.0015 + 0.006 * hack); tip = root + d * L + n * (0.001 + 0.01 * hack)
        FUR[v].append(([root, mid, tip], p - n * 0.08))
    # ---- surgery: sewn neck seam and the cable ports, cross-stitched with tarred cord and steel staples
    st = Clay(f'hS{v}', res=0.0014)
    for a_, b_ in INCISION:
        a_, b_ = Vector(a_), Vector(b_); ab = b_ - a_
        side = ab.cross(Vector((0, 1, 0))).normalized() if abs(ab.y) < 0.9 * ab.length else Vector((1, 0, 0))
        nst = max(4, int(ab.length / 0.014))
        for i in range(nst):
            q = a_ + ab * ((i + 0.5) / nst); nrm = Vector((q.x * 2.0, 1.0, 0)).normalized()
            c0 = q + side * 0.008 + nrm * 0.002; c1 = q - side * 0.008 + nrm * 0.002
            if i % 3 == 2: st.cap(tuple(c0), tuple(q + nrm * 0.004), 0.0016).cap(tuple(q + nrm * 0.004), tuple(c1), 0.0016)   # staple
            else: st.cap(tuple(c0 + ab.normalized() * 0.004), tuple(c1 - ab.normalized() * 0.004), 0.0013)                   # stitch
    sm = st.mesh(f'h{v}__stitches'); tint(sm, '#1a1410', '#6a6a66', 200, v, -0.2, 0.4); out.append((sm, region_of))
    # ---- harbour life: mussel clusters on belly and elbows, a starfish clamped on the left haunch
    mu = Clay(f'hM{v}', res=0.0016)
    for (cx, cy, cz, nn_) in ((0.04, 0.45, 0.12, 5), (-0.05, 0.46, 0.0, 4), (0.15, 0.39, 0.22, 3), (-0.16, 0.55, -0.43, 4)):
        for k in range(nn_):
            a = rnd.uniform(0, 6.28); q = (cx + math.cos(a) * 0.012 * k ** 0.5, cy + rnd.uniform(-0.006, 0.006), cz + math.sin(a) * 0.012 * k ** 0.5)
            mu.ell(q, (0.0075, 0.005, 0.016), tilt=((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)), rnd.uniform(0, 3)))
    mm = mu.mesh(f'h{v}__mussels'); Pg = game_xyz(arrays(mm)[0])
    paint(mm, np.clip(lerp(np.tile(hexc('#1a2230'), (len(Pg), 1)), hexc('#6a7a8a'), np.clip(fnoise(Pg, 160, v, 'noise'), 0, 1) * 0.6), 0, 1), 0.25); out.append((mm, region_of))
    sf = Clay(f'hX{v}', res=0.0016); sc_ = Vector((-0.165, 0.66, -0.36)); sn = Vector((-1, 0.2, 0)).normalized()
    su = Vector((0, 1, 0)); su = (su - sn * su.dot(sn)).normalized(); sv = sn.cross(su)
    sf.ell(tuple(sc_), (0.006, 0.012, 0.012))
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.3; dirv = su * math.cos(a) + sv * math.sin(a); prev = sc_
        for j, r in enumerate((0.0075, 0.006, 0.0042, 0.0026)):
            nxt = sc_ + dirv * 0.012 * (j + 1) + sn * 0.0015 * math.sin(j + k); sf.cap(tuple(prev), tuple(nxt), r); prev = nxt
    sfm = sf.mesh(f'h{v}__starfish'); Pg = game_xyz(arrays(sfm)[0])
    paint(sfm, np.clip(lerp(np.tile(hexc('#c0502a'), (len(Pg), 1)), hexc('#f0b070'), np.clip(1 - fnoise(Pg, 300, v, 'pores') / 0.35, 0, 1)), 0, 1), 0.6); out.append((sfm, region_of))
    # ---- a rusted fishing hook through the right lower lip, line trailing; a brass dog tag on the broken chain
    hk = Clay(f'hH{v}', res=0.0011); hc = Vector((0.03, 0.806, 0.86)); prev = hc + Vector((0, 0.012, -0.004))
    for j in range(7):
        a = j / 6 * math.pi * 1.2; nxt = hc + Vector((0.004, 0.012 * math.cos(a), -0.008 * math.sin(a) - 0.004)); hk.cap(tuple(prev), tuple(nxt), 0.0011); prev = nxt
    for j in range(8):
        nxt = prev + Vector((0.004 * math.sin(j), -0.016, 0.002 * j)); hk.cap(tuple(prev), tuple(nxt), 0.0006); prev = nxt
    hm = hk.mesh(f'h{v}__hook'); tint(hm, '#6a4a2a', '#c8c0b0', 90, v, -0.3, 0.35); out.append((hm, 'jaw'))
    a0 = Vector((0, 0.8, 0.47)); ax = Vector((0, 0.1, 0.22)).normalized(); w_ = ax.cross(Vector((1, 0, 0)))
    tagc = a0 + w_ * -0.112 + Vector((0.016, -0.135, 0.04))
    tg = Clay(f'hY{v}', res=0.0012).ell(tuple(tagc), (0.017, 0.022, 0.0028)).ell(tuple(tagc + Vector((0, 0.016, 0))), (0.003, 0.003, 0.004), neg=True)
    tgm = tg.mesh(f'h{v}__tag'); Pg = game_xyz(arrays(tgm)[0])
    paint(tgm, np.clip(lerp(np.tile(hexc('#b08a3a'), (len(Pg), 1)), hexc('#3a5a40'), np.clip(fnoise(Pg, 120, v, 'noise') * 0.9, 0, 1)), 0, 1), 0.35); out.append((tgm, 'head'))
    # ---- whisker stubs, dew claws
    wk = Clay(f'hK2{v}', res=0.0010)
    for s in (-1, 1):
        for i in range(9):
            q = Vector((s * (0.034 + 0.004 * (i % 3)), 0.866 + 0.008 * (i // 3), 0.88 + 0.016 * (i % 3)))
            wk.cap(tuple(q), tuple(q + Vector((s * 0.012, -0.002 + 0.002 * (i // 3), -0.003))), 0.0007)
    wkm = wk.mesh(f'h{v}__whiskers'); solid_colour(wkm, '#1a1612', 3, 0.2, rough=0.4); out.append((wkm, 'head'))
    dc = Clay(f'hD{v}', res=0.0016)
    for s in (-1, 1): dc.cap((s * 0.108, 0.1, 0.26), (s * 0.104, 0.075, 0.275), 0.0045).cap((s * 0.104, 0.075, 0.275), (s * 0.103, 0.068, 0.292), 0.003)
    dcm = dc.mesh(f'h{v}__dewclaws'); solid_colour(dcm, '#1a1410', 41, 0.3, rough=0.35); out.append((dcm, region_of))
    return out

# ------------------------------------------------------------------ fur cards (alpha-tested strand clumps, a second mesh per hound)
def srgb2lin(c): c = np.asarray(c, np.float32); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

def fur_cards(v):
    """the wet clumps detail_extras() laid out, as hairlib cards: lying flat along the body (each card faces away from a
    point under its root), hackles lifted on the ridge. Head-dropped like the body; _REGION stamped for the game's skinning."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import hairlib as HL
    root = srgb2lin(hexc(HIDE[v % 2])) * 1.15; tip = srgb2lin(lerp(hexc(HIDE[v % 2]), hexc('#5a5040'), 0.35))
    atlas = HL.strand_atlas(os.path.join(PREVIEW, f'h{v}_fur_atlas.png'), tuple(root), tuple(tip), strands=70, wave=(0.4, 1.0), frizz=0.12,
                            spread=0.1, thick=(1.0, 1.9), shade=0.3, short=0.3, root_fade=0.18, seed=11 + v)
    paths = [[G(*q) for q in pth] for pth, _ in FUR[v]]; cs = [G(*c) for _, c in FUR[v]]
    o = HL.card_mesh(f'h{v}__fur', paths, (0, 0, 0), atlas, width=(0.014, 0.009), roll=0.15, normal_bias=0.45, seed=21 + v, segs=3,
                     rough=0.35, centres=cs)
    o.active_material.name = f'h{v}_fur'
    head_drop(o)
    Pg = game_xyz(arrays(o)[0]); ids = np.array([region_of(head_lift_pt(p)) for p in Pg], np.float32)
    o.data.attributes.new('_REGION', 'FLOAT', 'POINT').data.foreach_set('value', ids)
    log(f'hound {v}: fur cards {ntris(o)} tris')
    return o

# ------------------------------------------------------------------ bake to a game mesh (one textured mesh per hound)
BUDGET = dict(body=30000, drool=360, stitches=260, mussels=320, starfish=180, hook=120, tag=60, whiskers=120, dewclaws=60, jaw=1800, teeth0=380, teeth1=340, gums0=80, gums1=110, claws=260, ribs=140, spurs=520, molars=90, chain=700, barnacles=420, seaweed=220)

def bake_hound(v, parts):
    lows = []
    for hi, region in parts:
        piece = hi.name.split('__')[-1].split('.')[0]
        lo = link(bpy.data.objects.new(hi.name + '_lo', hi.data.copy()))
        t = ntris(lo); target = BUDGET.get(piece, 300)
        if t > target:
            d = lo.modifiers.new('dec', 'DECIMATE'); d.ratio = max(0.001, target / t); bpy.context.view_layer.update(); apply_mods(lo)
        log(f'   {piece:10s} {t:8d} -> {ntris(lo):6d}  (budget {target})')
        Pg = game_xyz(arrays(lo)[0])
        ids = np.array([region(head_lift_pt(p)) for p in Pg], np.float32) if callable(region) else np.full(len(Pg), REG[region], np.float32)
        lo.data.attributes.new('_REGION', 'FLOAT', 'POINT').data.foreach_set('value', ids)
        for p in lo.data.polygons: p.use_smooth = True
        lows.append(lo)
    for hi, _ in parts:
        for p in hi.data.polygons: p.use_smooth = True
    bpy.ops.object.select_all(action='DESELECT')
    for lo in lows: lo.select_set(True)
    low = lows[0]; bpy.context.view_layer.objects.active = low; bpy.ops.object.join(); low.name = f'h{v}__all'
    for a in list(low.data.color_attributes): low.data.color_attributes.remove(a)
    log(f'hound {v}: game mesh {ntris(low)} tris from {sum(ntris(h) for h, _ in parts)} high-poly tris')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, scale_to_bounds=True)
    bm = bmesh.from_edit_mesh(low.data); uvl = bm.loops.layers.uv.active; rl = bm.verts.layers.float.get('_REGION')
    for f in bm.faces:   # texel bias: the snarling head gets ~2x its share of the texture
        if all(v_[rl] in (REG['head'], REG['jaw']) for v_ in f.verts) and g_of(f.calc_center_median()).z > 0.58:
            for lp in f.loops: lp[uvl].uv *= 2.0
    bmesh.update_edit_mesh(low.data); bpy.ops.uv.pack_islands(rotate=True, margin=0.004); bpy.ops.object.mode_set(mode='OBJECT')
    imgs = {k: bpy.data.images.new(f'h{v}_{k}', TEX, TEX, alpha=False, float_buffer=(k == 'nrm')) for k in ('nrm', 'col', 'rgh', 'ao')}
    for k in ('nrm', 'rgh', 'ao'): imgs[k].colorspace_settings.name = 'Non-Color'
    m = bpy.data.materials.new(f'h{v}_skin'); m.use_nodes = True; low.data.materials.clear(); low.data.materials.append(m)
    tn = m.node_tree.nodes.new('ShaderNodeTexImage'); m.node_tree.nodes.active = tn
    em = emit_material(f'h{v}_emit'); em_r = emit_material(f'h{v}_emitR', 'Rgh')
    for hi, _ in parts: hi.data.materials.clear(); hi.data.materials.append(em)
    SC.render.engine = 'CYCLES'; SC.cycles.device = 'CPU'; SC.render.bake.margin = 16
    bpy.ops.object.select_all(action='DESELECT')
    for hi, _ in parts: hi.hide_render = False; hi.select_set(True)
    low.select_set(True); bpy.context.view_layer.objects.active = low
    for k, typ, samples, mat in (('nrm', 'NORMAL', 4, em), ('col', 'EMIT', 4, em), ('rgh', 'EMIT', 4, em_r), ('ao', 'AO', 32, em)):   # 32 AO samples + a 2-px blur: 96 took ~3 h for two hounds on this CPU
        for hi, _ in parts: hi.data.materials[0] = mat
        tn.image = imgs[k]; SC.cycles.samples = samples
        bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=0.005, max_ray_distance=0.012, normal_space='TANGENT', margin=16)
        log(f'hound {v}: baked {k}')
    for k in ('col', 'nrm', 'rgh'):   # WebP files, loaded back for the export (the GLB carries them as WebP, not PNG)
        p_ = os.path.join(PREVIEW, f'h{v}_{k}.webp'); imgs[k].filepath_raw = p_; imgs[k].file_format = 'WEBP'; imgs[k].save(quality=92)
        im_ = bpy.data.images.load(p_); im_.colorspace_settings.name = 'sRGB' if k == 'col' else 'Non-Color'; imgs[k] = im_
    blur(imgs['ao'], 2)
    if imgs['ao'].size[0] > 1024: imgs['ao'].scale(1024, 1024)   # ambient occlusion is soft: 1K is plenty (less GPU memory)
    imgs['ao'].filepath_raw = os.path.join(OUT, f'hound{v}_ao.jpg'); imgs['ao'].file_format = 'JPEG'; imgs['ao'].save()
    low['ao_image'] = imgs['ao'].name
    nt = m.node_tree; N = nt.nodes; bsdf = N.get('Principled BSDF'); N.remove(tn)
    ti = N.new('ShaderNodeTexImage'); ti.image = imgs['col']; nt.links.new(ti.outputs['Color'], bsdf.inputs['Base Color'])
    tnm = N.new('ShaderNodeTexImage'); tnm.image = imgs['nrm']; nm = N.new('ShaderNodeNormalMap'); nt.links.new(tnm.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    tr = N.new('ShaderNodeTexImage'); tr.image = imgs['rgh']; nt.links.new(tr.outputs['Color'], bsdf.inputs['Roughness'])
    for hi, _ in parts: me = hi.data; bpy.data.objects.remove(hi); bpy.data.meshes.remove(me)
    return low

# ------------------------------------------------------------------ run
LOWS, FURS = [], []
for v in VARIANTS:
    parts = build_hound(v); [head_drop(o) for o, _ in parts]; log(f'hound {v}: high poly built, {len(parts)} parts')
    fo = fur_cards(v); fo.hide_render = True; FURS.append(fo)   # kept out of the bake (they would shadow the AO solid)
    LOWS.append(bake_hound(v, parts))
for fo in FURS: fo.hide_render = False

bpy.ops.object.select_all(action='DESELECT')
for lo in LOWS + FURS: lo.select_set(True)
glb = os.path.join(OUT, 'hounds.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_apply=False, export_normals=True, export_texcoords=True,
                          export_materials='EXPORT', export_image_format='AUTO', export_attributes=True, export_animations=False, export_skins=False,
                          export_vertex_color='NONE')
log('exported', glb, f'{os.path.getsize(glb) / 1e6:.1f} MB', 'tris per hound', [ntris(l) for l in LOWS])

# ------------------------------------------------------------------ preview renders + editable .blend
for i, lo in enumerate(LOWS): lo.location.x = (i - (len(LOWS) - 1) / 2) * 1.0
for lo in LOWS:   # preview only: AO multiplied in the way the game's aoMap will
    nt = lo.data.materials[0].node_tree; N = nt.nodes; bsdf = N.get('Principled BSDF'); src = bsdf.inputs['Base Color'].links[0].from_socket
    ao = N.new('ShaderNodeTexImage'); ao.image = bpy.data.images[lo['ao_image']]; mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
    mx.inputs['Factor'].default_value = 1.0; nt.links.new(src, mx.inputs[6]); nt.links.new(ao.outputs['Color'], mx.inputs[7]); nt.links.new(mx.outputs[2], bsdf.inputs['Base Color'])
w = bpy.data.worlds.new('W'); SC.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.025, 0.024, 0.032, 1)
for name, loc, energy, col, size in (('Key', G(-1.6, 2.0, 2.4), 230, (1.0, 0.85, 0.72), 1.6), ('Rim', G(2.0, 1.8, -2.2), 320, (0.55, 0.75, 1.0), 1.0), ('Fill', G(2.4, 0.9, 2.4), 45, (0.9, 0.85, 1.0), 2.5)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.color = col; ld.size = size; lo_ = link(bpy.data.objects.new(name, ld)); lo_.location = loc
    lo_.rotation_euler = (Vector((0, 0, 0.6)) - lo_.location).to_track_quat('-Z', 'Y').to_euler()
fl = bpy.data.meshes.new('floor'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4); bm.to_mesh(fl); bm.free()
fo = link(bpy.data.objects.new('floor', fl)); fm = bpy.data.materials.new('floor'); fm.use_nodes = True
fb = fm.node_tree.nodes['Principled BSDF']; fb.inputs['Base Color'].default_value = (0.03, 0.03, 0.032, 1); fb.inputs['Roughness'].default_value = 0.35; fl.materials.append(fm)
glow = bpy.data.materials.new('Eye'); glow.use_nodes = True; e = glow.node_tree.nodes.get('Principled BSDF')
e.inputs['Base Color'].default_value = (0.55, 0.5, 0.4, 1); e.inputs['Roughness'].default_value = 0.1
e.inputs['Emission Color'].default_value = (1.0, 0.12, 0.05, 1); e.inputs['Emission Strength'].default_value = 5.0
for i, lo in enumerate(LOWS):
    for j, ec in enumerate(EYES):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.0115)
        for vv in bm.verts: vv.co += G(*head_drop_pt((ec[0], ec[1], ec[2] - 0.006)))
        me = bpy.data.meshes.new('eye'); bm.to_mesh(me); bm.free(); ob = link(bpy.data.objects.new(f'eye{i}_{j}', me)); me.materials.append(glow)
        ob.parent = lo
cam = link(bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))); SC.camera = cam
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try: SC.render.engine = eng; break
    except TypeError: pass
SC.view_settings.view_transform = 'Standard'

def shot(path, loc, target, lens=50, res=(1400, 900)):
    SC.render.resolution_x, SC.render.resolution_y = res; cam.data.lens = lens; cam.location = G(*loc)
    cam.rotation_euler = (G(*target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    SC.render.filepath = os.path.join(PREVIEW, path); bpy.ops.render.render(write_still=True)

shot('hound_lineup.png', (1.6, 0.9, 2.6), (0, 0.5, 0.1), 40)
for i, lo in enumerate(LOWS):
    x = lo.location.x
    for o in SC.objects:
        if o in LOWS: o.hide_render = (o is not lo)
        elif o.name.startswith('eye'): o.hide_render = (o.parent is not lo)
    shot(f'hound{i}_face.png', (x + 0.34, 0.84, 1.42), (x, 0.77, 0.82), 70, (1000, 1000))
    for view, deg in (('34', 40), ('side', 90), ('back', 200)):
        a = math.radians(deg); shot(f'hound{i}_{view}.png', (x + 2.4 * math.sin(a), 0.85, 2.4 * math.cos(a)), (x, 0.48, 0.05), 50, (1200, 900))
for o in SC.objects: o.hide_render = False
for im in bpy.data.images:
    if im.filepath_raw and os.path.exists(im.filepath_raw): im.source = 'FILE'
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW, 'hounds_hq.blend'))
log('DONE')
