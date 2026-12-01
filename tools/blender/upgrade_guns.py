# Gun upgrade pass: tools/assets_src/weapons_raw/<id>.glb (from tools/build_weapons.mjs) ->
#   public/models/weapons/<id>.glb       cleaned geometry, weighted normals, a second UV set (TEXCOORD_1) for the maps
#   public/models/weapons/<id>_maps.webp R = baked ambient occlusion, G = roughness factor (worn edges polished,
#                                        crevices duller), B = metalness factor; the game puts it on that gun's materials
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
SIZE = opt('--size', 1024 if GID in ('pistol', 'revolver', 'smg', 'coach') else 2048)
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

# ---- 4. pack the map: R = AO, G = roughness factor, B = metalness factor ----------------------------------------
sm = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
wear = edge * sm(0.55, 0.9, ao)                          # convex edges (open, so AO stays high) get rubbed shiny
cav = 1 - ao                                              # crevices: dust and dull
R = np.clip(0.25 + 0.75 * ao, 0, 1)                      # keep some light in the deepest crevices
G = np.clip(0.82 - 0.42 * wear + 0.18 * cav, 0.2, 1)
Bm = np.clip(0.92 + 0.08 * wear, 0, 1)
rgba = np.dstack([R, G, Bm, np.ones_like(R)]).astype(np.float32).ravel()
img.pixels.foreach_set(rgba); img.update()
out8 = bpy.data.images.new('maps8', SIZE, SIZE, alpha=False); out8.pixels.foreach_set(rgba)
out8.filepath_raw = os.path.join(OUT, GID + '_maps.webp'); out8.file_format = 'WEBP'
sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 92; sc.render.image_settings.color_mode = 'RGB'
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
      'AO mean %.2f edge mean %.3f wear px %.3f' % (ao.mean(), edge.mean(), (wear > 0.3).mean()))
