# Gun upgrade pass: tools/assets_src/weapons_raw/<id>.glb (from tools/build_weapons.mjs) ->
#   public/models/weapons/<id>.glb       cleaned geometry, weighted normals, a second UV set (TEXCOORD_1) for the maps
#   public/models/weapons/<id>_maps.webp R = baked ambient occlusion, G = roughness factor (worn edges polished,
#                                        crevices duller), B = metalness factor, A = paint left (1) or chipped to bare
#                                        metal (0): only materials with a bare colour (userData.bare) read it
# Run one gun per process (keeps memory low; this is a small per-gun bake, NOT the level lighting bake):
#   blender -b --factory-startup --python tools/blender/upgrade_guns.py -- <id> [--size 2048] [--samples 48]
# The frame (metres, +Y up in game, -Z to the muzzle), node names (body / mag / pump), node origins and material
# names (vmMats() keys) all pass through unchanged, so sights, muzzle, eject anchors and the arm poses still line up.
import bpy, bmesh, math, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
RAW = os.path.join(ROOT, 'tools', 'assets_src', 'weapons_raw')
OUT = os.path.join(ROOT, 'public', 'models', 'weapons')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
GID = argv[0]
opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
SIZE = opt('--size', 2048)   # every gun at 2K now: the detail normal map needs the texels (was 1K for the small guns)
SAMPLES = opt('--samples', 48)
SHARP = math.radians(40)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(RAW, GID + '.glb'))
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
stats = {'before': sum(len(o.data.polygons) for o in meshes)}

# ---- 1. clean geometry + normals -------------------------------------------------------------------------------
for o in meshes:
    me = o.data
    if me.has_custom_normals: bpy.context.view_layer.objects.active = o; bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)          # the code builder writes split vertices at creases
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > SHARP)
    bm.to_mesh(me); bm.free()
    # weighted normals: big flat faces stay dead flat, the rounded bevels carry the highlight (the clean hard-surface look)
    m = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); m.keep_sharp = True; m.weight = 50; m.mode = 'FACE_AREA'
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='wn')
stats['after'] = sum(len(o.data.polygons) for o in meshes)

# ---- 2. second UV set: every surface of the gun in one non-overlapping 0..1 atlas ------------------------------
for o in meshes:
    uvs = o.data.uv_layers
    if 'AtlasUV' not in uvs: uvs.new(name='AtlasUV')
    uvs.active = uvs['AtlasUV']
bpy.ops.object.select_all(action='DESELECT')
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
bpy.ops.uv.pack_islands(margin=0.004, rotate=True)                  # packs the islands of every selected object together
bpy.ops.object.mode_set(mode='OBJECT')

# ---- 3. bake: ambient occlusion, then an edge mask (bevel normal vs true normal) -------------------------------
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES
sc.render.bake.margin = 8; sc.render.bake.margin_type = 'EXTEND'
if not sc.world: sc.world = bpy.data.worlds.new('w')
sc.world.light_settings.distance = 0.05                              # AO reach: 5 cm, a gun-scale crevice
img = bpy.data.images.new('maps', SIZE, SIZE, alpha=False, float_buffer=True)
mats = {s.material for o in meshes for s in o.material_slots if s.material}
saved = {}
for mt in mats:
    mt.use_nodes = True; nt = mt.node_tree
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'AtlasUV'
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img; nt.links.new(uvn.outputs['UV'], tn.inputs['Vector'])
    for n in nt.nodes: n.select = False
    tn.select = True; nt.nodes.active = tn
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); saved[mt.name] = (out, out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].links else None, [uvn, tn])

def pixels():
    a = np.empty(SIZE * SIZE * 4, dtype=np.float32); img.pixels.foreach_get(a); return a.reshape(SIZE, SIZE, 4)[:, :, 0].copy()

bpy.ops.object.bake(type='AO', use_clear=True); ao = pixels()
for mt in mats:   # edge mask: emit 1 - dot(bevelled normal, true normal), scaled up
    nt = mt.node_tree; out, _, extra = saved[mt.name]
    bev = nt.nodes.new('ShaderNodeBevel'); bev.inputs['Radius'].default_value = 0.0016; bev.samples = 8
    geo = nt.nodes.new('ShaderNodeNewGeometry'); dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    nt.links.new(bev.outputs['Normal'], dot.inputs[0]); nt.links.new(geo.outputs['Normal'], dot.inputs[1])
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; nt.links.new(dot.outputs['Value'], inv.inputs[1])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.use_clamp = True; mul.inputs[1].default_value = 6.0; nt.links.new(inv.outputs['Value'], mul.inputs[0])
    em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(mul.outputs['Value'], em.inputs['Color']); nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    extra += [bev, geo, dot, inv, mul, em]
sc.cycles.samples = max(8, SAMPLES // 3)
bpy.ops.object.bake(type='EMIT', use_clear=True); edge = pixels()
for mt in mats:   # object-space fields for the paint chips: R = blotchy patches, G = knocks, B = long scratch lines
    nt = mt.node_tree; out, _, extra = saved[mt.name]; NN = nt.nodes
    co = NN.new('ShaderNodeTexCoord'); n1 = NN.new('ShaderNodeTexNoise'); n2 = NN.new('ShaderNodeTexNoise'); n3 = NN.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 70.0; n1.inputs['Detail'].default_value = 8.0; n1.inputs['Roughness'].default_value = 0.62
    n2.inputs['Scale'].default_value = 240.0; n2.inputs['Detail'].default_value = 3.0
    mp = NN.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0.3, 0.2, 0.7); mp.inputs['Scale'].default_value = (1, 45, 1)
    n3.inputs['Scale'].default_value = 70.0; n3.inputs['Detail'].default_value = 2.0
    nt.links.new(co.outputs['Object'], n1.inputs['Vector']); nt.links.new(co.outputs['Object'], n2.inputs['Vector'])
    nt.links.new(co.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], n3.inputs['Vector'])
    cc = NN.new('ShaderNodeCombineColor'); nt.links.new(n1.outputs['Fac'], cc.inputs[0]); nt.links.new(n2.outputs['Fac'], cc.inputs[1]); nt.links.new(n3.outputs['Fac'], cc.inputs[2])
    em = NN.new('ShaderNodeEmission'); nt.links.new(cc.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    extra += [co, n1, n2, n3, mp, cc, em]
sc.cycles.samples = 4
bpy.ops.object.bake(type='EMIT', use_clear=True)
_a = np.empty(SIZE * SIZE * 4, dtype=np.float32); img.pixels.foreach_get(_a); _a = _a.reshape(SIZE, SIZE, 4); nz1, nz2, nz3 = _a[:, :, 0].copy(), _a[:, :, 1].copy(), _a[:, :, 2].copy(); del _a
_u = ao > 0.02   # covered texels only
print('NOISE pct 50/90/98/99.5: n1 %s n2 %s n3 %s' % tuple(np.round(np.percentile(x[_u], [50, 90, 98, 99.5]), 3).tolist() for x in (nz1, nz2, nz3)))

# ---- 3b. detail normal map on AtlasUV: machining lines, scratches, pitting and edge dings on metal; stippling and grain
# on polymer; scuffs on brass. Procedural bump per material (by its vmMats key), baked to tangent space.
PAINT = ('rocketTube', 'warhead', 'orange', 'decalY', 'decalW', 'ceramic', 'hornetBand', 'pvc', 'hornM')
def detail_bump(mt):
    nt = mt.node_tree; N = nt.nodes; L = nt.links; made = []
    def node(kind, **kw):
        n = N.new(kind); made.append(n)
        for k, v in kw.items():
            if k.startswith('i_'): n.inputs[k[2:].replace('_', ' ')].default_value = v
            else: setattr(n, k, v)
        return n
    def math(op, a, b, clamp=False):
        n = node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: L.new(x, n.inputs[i])
        return n.outputs[0]
    co = node('ShaderNodeTexCoord').outputs['Object']
    def stretched(scale, rot, stretch, detail=2.0):   # noise squashed along one direction: a field of fine parallel scratches
        mp = node('ShaderNodeMapping'); L.new(co, mp.inputs['Vector']); mp.inputs['Rotation'].default_value = rot; mp.inputs['Scale'].default_value = stretch
        nz = node('ShaderNodeTexNoise', i_Scale=scale, i_Detail=detail); L.new(mp.outputs['Vector'], nz.inputs['Vector']); return nz.outputs['Fac']
    def ridge(f, w):   # thin lines where the noise crosses 0.5
        return math('SUBTRACT', 1.0, math('MULTIPLY', math('ABSOLUTE', math('SUBTRACT', f, 0.5), None), 1.0 / w, True), True)
    key = mt.name.split('.')[0]
    if key in ('gun', 'gunDark', 'brass', 'blade', 'bore', 'copper', 'chromeV', 'tin'):
        scr = math('MAXIMUM', ridge(stretched(90.0, (0.3, 0.2, 0.7), (1, 60, 1)), 0.012), ridge(stretched(70.0, (0.1, 1.1, -0.4), (60, 1, 1)), 0.01))
        scr = math('MULTIPLY', scr, math('GREATER_THAN', stretched(18.0, (0, 0, 0), (1, 1, 1)), 0.52))   # in patches, not everywhere
        h = math('MULTIPLY', scr, -0.6)
        if key not in ('brass', 'copper', 'chromeV'):
            wv = node('ShaderNodeTexWave', wave_type='BANDS', bands_direction='Y', i_Scale=900.0, i_Distortion=1.5, i_Detail=1.0)
            L.new(co, wv.inputs['Vector']); h = math('ADD', h, math('MULTIPLY', wv.outputs['Fac'], 0.08))      # machining marks
            vo = node('ShaderNodeTexVoronoi', i_Scale=1800.0); L.new(co, vo.inputs['Vector'])
            pit = math('MULTIPLY', math('LESS_THAN', vo.outputs['Distance'], 0.08), math('GREATER_THAN', stretched(40.0, (0, 0, 0), (1, 1, 1)), 0.55))
            h = math('SUBTRACT', h, math('MULTIPLY', pit, 0.35))                                                 # corrosion pits
        strength, dist = 0.5, 0.0004
    elif key in ('polymer', 'fde'):
        vo = node('ShaderNodeTexVoronoi', i_Scale=2600.0 if key == 'polymer' else 3400.0); L.new(co, vo.inputs['Vector'])
        h = math('ADD', math('MULTIPLY', vo.outputs['Distance'], 0.8), math('MULTIPLY', stretched(400.0, (0, 0, 0), (1, 1, 1), 4.0), 0.3))
        scuff = ridge(stretched(60.0, (0.4, 0.9, 0.2), (1, 30, 1)), 0.02)
        h = math('SUBTRACT', h, math('MULTIPLY', math('MULTIPLY', scuff, math('GREATER_THAN', stretched(12.0, (0, 0, 0), (1, 1, 1)), 0.55)), 0.7))
        strength, dist = 0.35, 0.0004
    elif key in PAINT:   # orange-peel paint, a few scuffs through it
        h = math('MULTIPLY', stretched(650.0, (0, 0, 0), (1, 1, 1), 3.0), 0.3)
        scr = math('MULTIPLY', ridge(stretched(80.0, (0.3, 0.2, 0.7), (1, 50, 1)), 0.012), math('GREATER_THAN', stretched(14.0, (0, 0, 0), (1, 1, 1)), 0.58))
        h = math('SUBTRACT', h, math('MULTIPLY', scr, 0.5)); strength, dist = 0.3, 0.0004
    elif key in ('spudSkin', 'potato'):   # potato skin: netted russet cells, lumps
        vo = node('ShaderNodeTexVoronoi', i_Scale=260.0); L.new(co, vo.inputs['Vector'])
        h = math('ADD', math('MULTIPLY', vo.outputs['Distance'], 0.7), math('MULTIPLY', stretched(60.0, (0, 0, 0), (1, 1, 1), 4.0), 0.6))
        strength, dist = 0.7, 0.0012
    elif key == 'tape':   # duct tape: a woven scrim under the film
        wa = node('ShaderNodeTexWave', wave_type='BANDS', bands_direction='X', i_Scale=1400.0); wb = node('ShaderNodeTexWave', wave_type='BANDS', bands_direction='Z', i_Scale=1400.0)
        L.new(co, wa.inputs['Vector']); L.new(co, wb.inputs['Vector']); h = math('MULTIPLY', math('ADD', wa.outputs['Fac'], wb.outputs['Fac']), 0.25)
        strength, dist = 0.25, 0.0003
    elif key == 'rubber':   # moulded rubber: fine pebbling, soft scuffs
        vo = node('ShaderNodeTexVoronoi', i_Scale=1600.0); L.new(co, vo.inputs['Vector'])
        h = math('ADD', math('MULTIPLY', vo.outputs['Distance'], 0.6), math('MULTIPLY', stretched(300.0, (0, 0, 0), (1, 1, 1), 4.0), 0.4))
        strength, dist = 0.3, 0.0004
    else:
        h = math('MULTIPLY', stretched(500.0, (0, 0, 0), (1, 1, 1), 3.0), 0.3); strength, dist = 0.15, 0.0003
    bp = node('ShaderNodeBump', i_Strength=strength, i_Distance=dist); L.new(h, bp.inputs['Height'])
    bs = node('ShaderNodeBsdfDiffuse'); L.new(bp.outputs['Normal'], bs.inputs['Normal'])
    return bs, made
for mt in mats:
    nt = mt.node_tree; out, _, extra = saved[mt.name]
    bs, made = detail_bump(mt); extra += made; nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
nimg = bpy.data.images.new('nrm', SIZE, SIZE, alpha=False, float_buffer=True); nimg.colorspace_settings.name = 'Non-Color'
for mt in mats: saved[mt.name][2][1].image = nimg   # the bake target node
sc.cycles.samples = 4
bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', use_clear=True, uv_layer='AtlasUV')
a = np.empty(SIZE * SIZE * 4, dtype=np.float32); nimg.pixels.foreach_get(a)
n8 = bpy.data.images.new('nrm8', SIZE, SIZE, alpha=False); n8.pixels.foreach_set(a); n8.filepath_raw = os.path.join(OUT, GID + '_nrm.webp'); n8.file_format = 'WEBP'
sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 94; sc.render.image_settings.color_mode = 'RGB'
n8.save_render(n8.filepath_raw, scene=sc)
nflat = float(np.abs(a.reshape(-1, 4)[:, :2] - 0.5).mean())

# ---- 4. pack the map: R = AO, G = roughness factor, B = metalness factor ----------------------------------------
sm = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
Q2 = float(np.percentile(nz2[ao > 0.02], 98.5))   # knocks: the top ~1.5% of the speck field
wear = edge * sm(0.55, 0.9, ao)                          # convex edges (open, so AO stays high) get rubbed shiny
cav = 1 - ao                                              # crevices: dust and dull
R = np.clip(0.25 + 0.75 * ao, 0, 1)                      # keep some light in the deepest crevices
G = np.clip(0.82 - 0.42 * wear + 0.18 * cav, 0.2, 1)
Bm = np.clip(0.92 + 0.08 * wear, 0, 1)
# worn edges in blotches, knocks scattered in patches, fine scratch lines through the paint in other patches
patch = sm(0.5, 0.6, nz1)
chip = np.maximum.reduce([sm(0.36, 0.52, wear * (0.45 + 1.1 * nz1)), sm(Q2, Q2 + 0.025, nz2) * patch,
                          sm(1 - 0.018 / 0.5 * 0.5, 1.0, 1 - np.abs(nz3 - 0.5) / 0.5) * sm(0.52, 0.6, nz1) * 0.85])
A = 1 - chip
rgba = np.dstack([R, G, Bm, A]).astype(np.float32).ravel()
img.pixels.foreach_set(rgba); img.update()
out8 = bpy.data.images.new('maps8', SIZE, SIZE, alpha=True); out8.pixels.foreach_set(rgba)
out8.filepath_raw = os.path.join(OUT, GID + '_maps.webp'); out8.file_format = 'WEBP'
sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 92; sc.render.image_settings.color_mode = 'RGBA'
out8.save_render(out8.filepath_raw, scene=sc)

# ---- 5. strip the bake nodes, restore each surface, export ------------------------------------------------------
for mt in mats:
    nt = mt.node_tree; out, src, extra = saved[mt.name]
    for n in extra: nt.nodes.remove(n)
    if src: nt.links.new(src, out.inputs['Surface'])
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, GID + '.glb'), export_format='GLB', use_selection=False,
                          export_texcoords=True, export_normals=True, export_materials='EXPORT', export_image_format='NONE',
                          export_apply=False, export_animations=False)
print('UPGRADED', GID, 'faces', stats, 'map', SIZE, 'glb KB', os.path.getsize(os.path.join(OUT, GID + '.glb')) // 1024,
      'map KB', os.path.getsize(os.path.join(OUT, GID + '_maps.webp')) // 1024,
      'AO mean %.2f edge mean %.3f wear px %.3f chip px %.3f nrm dev %.4f' % (ao.mean(), edge.mean(), (wear > 0.3).mean(), (chip > 0.5).mean(), nflat))
