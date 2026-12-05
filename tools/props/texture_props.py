"""Texture a Forma-built prop in Blender and bake it to one 2048 atlas (base colour, ORM, normal), one mesh, one material.
    blender -b --factory-startup --python tools/props/texture_props.py -- <in_forma.glb> <out.glb> <crate|bollard> [size] [samples]
Poly Haven CC0 textures (tools/assets_src/polyhaven/<id>/, 2K JPG) are box-projected in metres; their height maps drive
the bump. Procedural masks add grime in crevices, damp and algae at the foot (crate), and rust in edges and low areas,
a rubbed rope band and a dirty 3-strand rope (bollard). Output: GLB, Y-up, metres, origin at the base centre (y = 0 is
the ground), JPEG textures, AO in the ORM's red channel (exported as the occlusion texture).
"""
import bpy, bmesh, os, sys, math
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
IN, OUT, PRESET = argv[0], argv[1], argv[2]
SIZE = int(argv[3]) if len(argv) > 3 else 2048; SAMPLES = int(argv[4]) if len(argv) > 4 else 32
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PH = os.path.join(ROOT, 'tools', 'assets_src', 'polyhaven')
def log(*a): print('[props]', *a, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=IN)
objs = [o for o in sc.objects if o.type == 'MESH']
for o in sc.objects: o.select_set(o.type == 'MESH')
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in [o for o in sc.objects if o.type != 'MESH']: bpy.data.objects.remove(o)
log('parts', [(o.name, o.data.materials[0].name if o.data.materials else None, len(o.data.polygons)) for o in objs])

def set_grain(o):
    """'grain' corner attribute = the direction the wood grain runs on each face: along each wall plank, up the corner
    posts, along the rails, and along each diagonal brace (the brace's long axis by PCA). Read by wood(); removed before export."""
    me = o.data; mat = me.materials[0].name.lower() if me.materials else ''; bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); D = {}
    if 'brace' in o.name.lower():                          # loose parts by shared vertex positions (the glTF import splits vertices at hard edges)
        par = list(range(len(bm.faces))); key = {}
        def root(i):
            while par[i] != i: par[i] = par[par[i]]; i = par[i]
            return i
        for f in bm.faces:
            for v in f.verts:
                k = tuple(round(c, 5) for c in v.co)
                if k in key: par[root(f.index)] = root(key[k])
                else: key[k] = f.index
        parts = {}
        for f in bm.faces: parts.setdefault(root(f.index), []).append(f)
        dirs = []
        for part in parts.values():
            P = np.array([v.co[:] for x in part for v in x.verts]); P -= P.mean(0); d = np.linalg.eigh(P.T @ P)[1][:, -1]
            bad = sum(x.calc_area() for x in part if abs(x.normal.dot(d)) > 0.5) / sum(x.calc_area() for x in part)
            for x in part: D[x.index] = tuple(d)
            dirs.append((len(part), np.round(d, 2).tolist(), round(bad, 2)))
        log('brace grain (faces, axis, end-grain area share)', dirs)
    else:
        for f in bm.faces:
            c = f.calc_center_median(); ax, ay, z = abs(c.x), abs(c.y), c.z
            if 'planks' in mat: D[f.index] = (0, 1, 0) if (ax > 0.38 and ax >= ay) else (1, 0, 0)
            elif 'frame' in mat: D[f.index] = (0, 0, 1) if (ax > 0.385 and ay > 0.385 and 0.08 < z < 0.82) else ((1, 0, 0) if ay >= ax else (0, 1, 0))
    bm.free()
    at = me.attributes.new('grain', 'FLOAT_VECTOR', 'CORNER')            # a vector, not a colour: colours clamp negatives to 0
    for p in me.polygons:
        d = D.get(p.index, (0, 0, 1))
        for li in p.loop_indices: at.data[li].vector = d
for o in objs: set_grain(o)

# ---------------------------------------------------------------------------------------------------------------- nodes
class G:
    def __init__(s, m):
        s.m = m; m.use_nodes = True; s.t = m.node_tree; s.n = s.t.nodes; s.l = s.t.links
        for x in list(s.n): s.n.remove(x)
        s.out = s.n.new('ShaderNodeOutputMaterial'); s.bsdf = s.n.new('ShaderNodeBsdfPrincipled')
        s.l.new(s.bsdf.outputs[0], s.out.inputs['Surface'])
        s.co = s.n.new('ShaderNodeTexCoord').outputs['Object']; s.geo = s.n.new('ShaderNodeNewGeometry')
        xyz = s.n.new('ShaderNodeSeparateXYZ'); s.l.new(s.co, xyz.inputs[0]); s.z = xyz.outputs['Z']
    def link(s, a, b):
        if isinstance(a, (int, float)): b.default_value = a
        elif isinstance(a, tuple): b.default_value = (*a, 1.0) if len(b.default_value) == 4 else a
        else: s.l.new(a, b)
    def math(s, op, a, b=0.0, clamp=False):
        m = s.n.new('ShaderNodeMath'); m.operation = op; m.use_clamp = clamp; s.link(a, m.inputs[0]); s.link(b, m.inputs[1]); return m.outputs[0]
    def mix(s, f, a, b, blend='MIX'):
        m = s.n.new('ShaderNodeMix'); m.data_type = 'RGBA'; m.blend_type = blend; s.link(f, m.inputs['Factor'])
        s.link(a, m.inputs[6]); s.link(b, m.inputs[7]); return m.outputs[2]
    def mixf(s, f, a, b): return s.math('ADD', a, s.math('MULTIPLY', s.math('SUBTRACT', b, a), f))
    def smooth(s, x, a, b):
        m = s.n.new('ShaderNodeMapRange'); m.interpolation_type = 'SMOOTHSTEP'; s.link(x, m.inputs['Value'])
        m.inputs['From Min'].default_value = a; m.inputs['From Max'].default_value = b; return m.outputs['Result']
    def noise(s, scale, detail=4.0, rough=0.55, vec=None, stretch=None):
        t = s.n.new('ShaderNodeTexNoise'); v = vec or s.co
        if stretch:
            mp = s.n.new('ShaderNodeMapping'); s.l.new(v, mp.inputs['Vector']); mp.inputs['Scale'].default_value = stretch; v = mp.outputs['Vector']
        s.l.new(v, t.inputs['Vector']); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = detail
        t.inputs['Roughness'].default_value = rough; return t.outputs['Fac']
    def tex(s, aid, key, tile, colour=True, offset=(0, 0, 0)):
        """Poly Haven map box-projected in object space; tile = the texture's real-world size in metres"""
        d = os.path.join(PH, aid); f = next(x for x in os.listdir(d) if f'_{key}_' in x.lower() or x.lower().startswith(f'{aid}_{key}'))
        t = s.n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(d, f), check_existing=True)
        t.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; t.projection = 'BOX'; t.projection_blend = 0.25
        mp = s.n.new('ShaderNodeMapping'); s.l.new(s.co, mp.inputs['Vector']); mp.inputs['Scale'].default_value = (1 / tile,) * 3
        mp.inputs['Location'].default_value = offset; s.l.new(mp.outputs['Vector'], t.inputs['Vector']); return t.outputs['Color']
    def bw(s, c):
        m = s.n.new('ShaderNodeRGBToBW'); s.l.new(c, m.inputs[0]); return m.outputs[0]
    def edge(s, radius=0.01, k=6.0):
        b = s.n.new('ShaderNodeBevel'); b.samples = 8; b.inputs['Radius'].default_value = radius
        d = s.n.new('ShaderNodeVectorMath'); d.operation = 'DOT_PRODUCT'; s.l.new(b.outputs[0], d.inputs[0]); s.l.new(s.geo.outputs['Normal'], d.inputs[1])
        return s.math('MULTIPLY', s.math('SUBTRACT', 1.0, d.outputs['Value']), k, clamp=True)
    def ao(s, dist=0.08):
        a = s.n.new('ShaderNodeAmbientOcclusion'); a.samples = 12; a.inputs['Distance'].default_value = dist
        return s.math('SUBTRACT', 1.0, a.outputs['AO'])                    # 1 in crevices
    def finish(s, col, rough, metal, height=None, bstr=0.6, dist=0.003):
        s.link(col, s.bsdf.inputs['Base Color']); s.link(rough, s.bsdf.inputs['Roughness']); s.link(metal, s.bsdf.inputs['Metallic'])
        if height is not None:
            bp = s.n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bstr; bp.inputs['Distance'].default_value = dist
            s.link(height, bp.inputs['Height']); s.l.new(bp.outputs[0], s.bsdf.inputs['Normal'])
        SRC[s.m.name] = (col, rough, metal)

SRC = {}

def wood(m, aid, tile, darken, seed):
    """one seamless board texture (grain along image v) laid along each face's 'grain' direction"""
    g = G(m)
    at = g.n.new('ShaderNodeAttribute'); at.attribute_type = 'GEOMETRY'; at.attribute_name = 'grain'; gd = at.outputs['Vector']
    def vm(op, a, b=None):
        n = g.n.new('ShaderNodeVectorMath'); n.operation = op; g.l.new(a, n.inputs[0])
        if b is not None: g.l.new(b, n.inputs[1])
        return n
    v = vm('DOT_PRODUCT', g.co, gd).outputs['Value']
    w = vm('NORMALIZE', vm('CROSS_PRODUCT', g.geo.outputs['Normal'], gd).outputs['Vector']).outputs['Vector']
    u = vm('DOT_PRODUCT', g.co, w).outputs['Value']
    cx = g.n.new('ShaderNodeCombineXYZ')
    g.link(g.math('ADD', g.math('DIVIDE', u, tile), seed * 0.37), cx.inputs[0]); g.link(g.math('ADD', g.math('DIVIDE', v, tile), seed * 0.61), cx.inputs[1])
    def t(key, colour):
        d = os.path.join(PH, aid); fn = next(x for x in os.listdir(d) if f'_{key}_' in x)
        n = g.n.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(os.path.join(d, fn), check_existing=True)
        n.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; g.l.new(cx.outputs[0], n.inputs['Vector']); return n.outputs['Color']
    c = t('diff', True); r = g.bw(t('rough', False)); h = g.bw(t('disp', False))
    c = g.mix(1.0, c, (darken, darken, darken), 'MULTIPLY')
    crev = g.ao(0.05); grime = g.math('MULTIPLY', g.math('ADD', crev, g.math('MULTIPLY', g.noise(5, 3), 0.2)), 0.6, clamp=True)
    c = g.mix(grime, c, (0.05, 0.04, 0.03))
    wet = g.math('MULTIPLY', g.smooth(g.z, 0.30, 0.02), g.math('ADD', 0.6, g.math('MULTIPLY', g.noise(4, 3), 0.6)), clamp=True)   # damp creeping up from the dock
    c = g.mix(g.math('MULTIPLY', wet, 0.5), c, (0.06, 0.05, 0.04))
    alg = g.math('MULTIPLY', g.smooth(g.z, 0.10, 0.0), g.smooth(g.noise(9, 5, 0.6), 0.42, 0.6), clamp=True)      # a bit of algae at the very bottom
    alg = g.math('MAXIMUM', alg, g.math('MULTIPLY', crev, g.math('MULTIPLY', g.smooth(g.z, 0.12, 0.02), 0.9)))
    c = g.mix(alg, c, (0.07, 0.11, 0.035))
    rough = g.math('SUBTRACT', g.mixf(0.6, 0.88, r), g.math('MULTIPLY', wet, 0.15), clamp=True)
    g.finish(c, rough, 0.0, g.math('ADD', h, g.math('MULTIPLY', alg, 0.3)), 1.0, 0.006)

def steel(m, rusty=0.5, base=(0.045, 0.045, 0.05)):
    g = G(m); rc = g.tex('rusty_metal_02', 'diff', 0.6); rr = g.bw(g.tex('rusty_metal_02', 'rough', 0.6, False)); h = g.bw(g.tex('rusty_metal_02', 'disp', 0.6, False))
    rust = g.smooth(g.math('ADD', g.math('ADD', g.math('MULTIPLY', g.edge(0.006), 0.8), g.math('MULTIPLY', g.ao(0.04), 1.2)), g.math('MULTIPLY', g.noise(14, 5), rusty)), 0.55, 0.85)
    c = g.mix(rust, base, g.mix(1.0, rc, (0.55, 0.5, 0.48), 'MULTIPLY')); c = g.mix(g.math('MULTIPLY', g.ao(0.05), 0.6), c, (0.03, 0.025, 0.02))
    g.finish(c, g.mixf(rust, 0.42, g.mixf(0.5, 0.7, rr)), g.mixf(rust, 0.85, 0.25), h, 0.5, 0.002)

def painted_iron(m, band=False):
    g = G(m); rc = g.tex('rust_coarse_01', 'diff', 0.8); rr = g.bw(g.tex('rust_coarse_01', 'rough', 0.8, False)); h = g.bw(g.tex('rust_coarse_01', 'disp', 0.8, False))
    edge = g.edge(0.012, 7.0); low = g.ao(0.1)
    rust = g.smooth(g.math('ADD', g.math('ADD', g.math('MULTIPLY', edge, 0.9), g.math('MULTIPLY', low, 1.3)),
                           g.math('MULTIPLY', g.math('SUBTRACT', g.noise(7, 6, 0.65), 0.45), 1.6)), 0.55, 0.8)
    streak = g.smooth(g.noise(1.0, 3, 0.5, stretch=(12, 12, 1.2)), 0.6, 0.75)                                         # run-down streaks
    rust = g.math('MAXIMUM', rust, g.math('MULTIPLY', streak, g.smooth(low, 0.05, 0.5)))
    paint = g.mix(g.math('MULTIPLY', g.noise(3, 3), 0.25), (0.025, 0.025, 0.028), (0.05, 0.048, 0.045))
    c = g.mix(rust, paint, rc); rough = g.mixf(rust, g.mixf(g.noise(6, 3), 0.38, 0.55), g.mixf(0.5, 0.75, rr)); metal = g.mixf(rust, 0.0, 0.2)
    hgt = g.math('ADD', g.math('MULTIPLY', h, rust), g.math('MULTIPLY', g.math('SUBTRACT', 1.0, rust), 0.35))      # paint sits proud of the rust
    if band:                                                                                                       # rubbed bare where the rope loop sits
        b = g.math('MULTIPLY', g.smooth(g.math('ABSOLUTE', g.math('SUBTRACT', g.z, 0.36)), 0.06, 0.025), g.smooth(g.noise(20, 4), 0.3, 0.6))
        c = g.mix(b, c, (0.16, 0.15, 0.14)); rough = g.mixf(b, rough, 0.3); metal = g.mixf(b, metal, 0.8)
    c = g.mix(g.math('MULTIPLY', low, 0.5), c, (0.02, 0.018, 0.015))
    g.finish(c, rough, metal, hgt, 0.6, 0.003)

def rope(m):
    g = G(m)
    fib = g.noise(260, 3, 0.6, stretch=(1, 1, 1))
    c = g.mix(g.math('MULTIPLY', fib, 0.5), (0.30, 0.23, 0.14), (0.42, 0.34, 0.22))
    c = g.mix(g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', g.ao(0.03), 1.6), g.math('MULTIPLY', g.noise(6, 4), 0.4)), 0.8, clamp=True), c, (0.08, 0.06, 0.04))
    c = g.mix(g.math('MULTIPLY', g.smooth(g.z, 0.08, 0.01), 0.7), c, (0.07, 0.06, 0.045))                          # wet and dirty where it lies on the dock
    g.finish(c, g.mixf(fib, 0.8, 0.95), 0.0, g.math('ADD', g.math('MULTIPLY', fib, 0.6), g.math('MULTIPLY', g.noise(90, 2), 0.4)), 0.7, 0.0015)

def flat(m, col, rough):
    g = G(m); g.finish(col, rough, 0.0)

for o in objs:
    m = o.data.materials[0]; n = m.name.lower()
    if m.name in SRC: continue
    if 'planks' in n: wood(m, 'rough_wood', 0.5, 1.0, 1)
    elif 'frame' in n: wood(m, 'rough_wood', 0.5, 0.72, 2)
    elif 'inner' in n: flat(m, (0.05, 0.035, 0.022), 0.95)
    elif 'steel' in n: steel(m, 0.45)
    elif 'nail' in n: steel(m, 0.9, (0.06, 0.05, 0.045))
    elif 'washer' in n or 'bolt' in n: steel(m, 0.8)
    elif 'cast_iron_body' in n: painted_iron(m, band=True)
    elif 'cast_iron' in n: painted_iron(m)
    elif 'rope' in n: rope(m)
    else: raise SystemExit(f'no shader for material {m.name}')
log('materials', sorted(SRC))

# ---------------------------------------------------------------------------------------------------------- join + UV
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
if len(objs) > 1: bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active; ob.name = PRESET
me = ob.data
while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
me.uv_layers.new(name='UVMap')
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
HIDDEN = [i for i, mt in enumerate(me.materials) if 'inner' in mt.name.lower()]          # only seen through the plank gaps: 1/4 the texels
uvd = me.uv_layers['UVMap'].data
for p in me.polygons:
    if p.material_index in HIDDEN:
        for li in p.loop_indices: uvd[li].uv = uvd[li].uv * 0.25
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.pack_islands(margin=0.004, rotate=True, scale=True)
bpy.ops.object.mode_set(mode='OBJECT')
V = np.array([v.co[:] for v in me.vertices])
for v in me.vertices: v.co.z -= V[:, 2].min()     # ground at 0; Forma already puts the base centre at the origin (the rope trails off to +x)
V = np.array([v.co[:] for v in me.vertices]); lo, hi = V.min(0), V.max(0)
log('tris', sum(len(p.vertices) - 2 for p in me.polygons), 'bounds', lo.round(3).tolist(), hi.round(3).tolist())

# ---------------------------------------------------------------------------------------------------------------- bake
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = False
sc.render.bake.margin = 8; sc.render.bake.margin_type = 'EXTEND'
img = bpy.data.images.new('bake', SIZE, SIZE, alpha=False, float_buffer=True); img.colorspace_settings.name = 'Non-Color'
mats = [s.material for s in ob.material_slots]; saved = {}
for mt in mats:
    nt = mt.node_tree; tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img
    for x in nt.nodes: x.select = False
    tn.select = True; nt.nodes.active = tn
    out = next(x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL'); saved[mt.name] = (out, out.inputs['Surface'].links[0].from_socket, [tn])
def grab():
    a = np.empty(SIZE * SIZE * 4, np.float32); img.pixels.foreach_get(a); return a.reshape(SIZE, SIZE, 4)[:, :, :3].copy()
def emit_from(which):
    for mt in mats:
        nt = mt.node_tree; out, _, extra = saved[mt.name]; col, rgh, mtl = SRC[mt.name]
        em = nt.nodes.new('ShaderNodeEmission'); extra.append(em)
        def put(v, sock):
            if isinstance(v, bpy.types.NodeSocket): nt.links.new(v, sock)
            elif isinstance(v, tuple): sock.default_value = (*v, 1.0)
            else: sock.default_value = v
        if which == 'col': put(col, em.inputs['Color'])
        else:
            cc = nt.nodes.new('ShaderNodeCombineColor'); extra.append(cc); put(rgh, cc.inputs[0]); put(mtl, cc.inputs[1]); nt.links.new(cc.outputs[0], em.inputs['Color'])
        nt.links.new(em.outputs[0], out.inputs['Surface'])
def restore():
    for mt in mats:
        nt = mt.node_tree; out, src, extra = saved[mt.name]; nt.links.new(src, out.inputs['Surface'])
        for x in extra[1:]: nt.nodes.remove(x)
        del extra[1:]
ob.select_set(True); bpy.context.view_layer.objects.active = ob
emit_from('col'); bpy.ops.object.bake(type='EMIT', use_clear=True); albedo = grab(); restore(); log('baked colour')
emit_from('rm'); bpy.ops.object.bake(type='EMIT', use_clear=True); rm = grab(); restore(); log('baked rough/metal')
sc.cycles.samples = max(64, SAMPLES * 2); bpy.ops.object.bake(type='AO', use_clear=True); ao = grab()[:, :, 0]; log('baked AO mean %.2f' % ao.mean())
sc.cycles.samples = 4; sc.render.bake.normal_space = 'TANGENT'; bpy.ops.object.bake(type='NORMAL', use_clear=True); nrm = grab(); log('baked normal')
v = nrm * 2 - 1; bad = (v[:, :, 2] < 0.2) | (np.linalg.norm(v, axis=2) < 0.5)                 # same repair as the survivors (NaN guard)
v[:, :, 2] = np.maximum(v[:, :, 2], 0.2); v /= np.linalg.norm(v, axis=2, keepdims=True); nrm = (v + 1) / 2; log('normal texels repaired', int(bad.sum()))

def lin2srgb(x): x = np.clip(x, 0, 1); return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)
tmpdir = os.path.join(ROOT, 'tools', 'props', f'_{PRESET}_bake'); os.makedirs(tmpdir, exist_ok=True)
def save(name, rgb, cs):
    im = bpy.data.images.new(f'{PRESET}_{name}', SIZE, SIZE, alpha=False); im.colorspace_settings.name = cs
    px = np.ones((SIZE, SIZE, 4), np.float32); px[:, :, :3] = np.clip(rgb, 0, 1); im.pixels.foreach_set(px.ravel())
    p = os.path.join(tmpdir, f'{PRESET}_{name}.jpg'); im.filepath_raw = p; im.file_format = 'JPEG'
    sc.render.image_settings.quality = 92; im.save(); im.reload(); return im
icol = save('col', lin2srgb(albedo), 'sRGB')
iorm = save('orm', np.dstack([0.25 + 0.75 * ao, np.clip(rm[:, :, 0], 0.04, 1), np.clip(rm[:, :, 1], 0, 1)]), 'Non-Color')
inrm = save('nrm', nrm, 'Non-Color')

# ----------------------------------------------------------------------------------------------- one material + export
fm = bpy.data.materials.new(f'{PRESET}_mat'); fm.use_nodes = True; nt = fm.node_tree; b = nt.nodes['Principled BSDF']
def tnode(im):
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; return t
tc, to, tn_ = tnode(icol), tnode(iorm), tnode(inrm)
nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs['Color'])
nt.links.new(sp.outputs['Green'], b.inputs['Roughness']); nt.links.new(sp.outputs['Blue'], b.inputs['Metallic'])
nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn_.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
grp = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')   # occlusion = ORM red
if not any(getattr(i, 'name', '') == 'Occlusion' for i in grp.interface.items_tree):
    grp.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = grp; nt.links.new(sp.outputs['Red'], gn.inputs['Occlusion'])
if 'grain' in me.attributes: me.attributes.remove(me.attributes['grain'])
me.materials.clear(); me.materials.append(fm)
for p in me.polygons: p.material_index = 0
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=False, export_apply=True, export_yup=True,
                          export_texcoords=True, export_normals=True, export_tangents=False, export_materials='EXPORT',
                          export_image_format='JPEG', export_jpeg_quality=82, export_animations=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(tmpdir, f'{PRESET}.blend'))
log('PROP_OK', PRESET, 'glb KB', os.path.getsize(OUT) // 1024)
