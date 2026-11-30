"""Perk machine ("stim kiosk") v2: a higher-detail model built in Blender and exported for the game.

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b -P tools/blender/make_perk_kiosk.py

Writes public/models/props/perk_kiosk.glb plus tools/blender/perk_kiosk/perk_kiosk.blend and a preview render.
No baking: wear comes from a small generated roughness texture. The game recolours it per perk by material name:
  kiosk_body  cabinet paint (tinted to the perk colour)    kiosk_glow  neon / vials / emitter (perk-coloured glow)
  kiosk_trim  chrome                                         kiosk_dark  black cabinet parts
  kiosk_pane  window glass                                   kiosk_sign  lightbox face (the game puts the perk label on it)
  kiosk_void  coin slot / tray interior
Size and pivot match the old code-built kiosk: 1.2 m wide, 0.9 m deep, ~2.85 m tall, base at 0, front facing +Z in game.
"""
import bpy, bmesh, math, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_GLB = os.path.join(ROOT, 'public', 'models', 'props', 'perk_kiosk.glb')
OUT_DIR = os.path.join(ROOT, 'tools', 'blender', 'perk_kiosk'); os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------
def wear_image(name, size=256, seed=7, base=0.42, scratch=0.25):
    """tileable roughness wear: soft noise plus thin bright scratches (rougher), packed into the .blend/.glb"""
    rng = np.random.default_rng(seed); img = np.full((size, size), base, np.float32)
    for oct_, amp in ((8, 0.06), (32, 0.04), (128, 0.02)):       # value noise octaves
        g = rng.random((oct_, oct_)).astype(np.float32); rep = size // oct_
        img += (np.kron(g, np.ones((rep, rep))) - 0.5) * amp
    for _ in range(140):                                           # scratches
        x, y = rng.integers(0, size, 2); ang = rng.random() * math.pi; ln = rng.integers(6, 40)
        for t in range(ln):
            xi = int(x + math.cos(ang) * t) % size; yi = int(y + math.sin(ang) * t) % size; img[yi, xi] = min(1, img[yi, xi] + scratch)
    img = np.clip(img, 0, 1); rgba = np.stack([img, img, img, np.ones_like(img)], -1).reshape(-1)
    im = bpy.data.images.new(name, size, size, alpha=False); im.pixels.foreach_set(rgba); im.pack(); return im

def mat(name, color, metal, rough, emit=None, emit_str=0.0, alpha=1.0, rough_img=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_str
    if alpha < 1: b.inputs['Alpha'].default_value = alpha; m.surface_render_method = 'BLENDED'
    if rough_img is not None:   # glTF reads roughness from the G channel of a metallic-roughness texture
        nt = m.node_tree; tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = rough_img; tex.image.colorspace_settings.name = 'Non-Color'
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex.outputs['Color'], sep.inputs['Color']); nt.links.new(sep.outputs['Green'], b.inputs['Roughness'])
        uv = nt.nodes.new('ShaderNodeUVMap'); nt.links.new(uv.outputs['UV'], tex.inputs['Vector'])
    return m

wear = wear_image('kiosk_wear')
M = {
    'body': mat('kiosk_body', (0.55, 0.12, 0.10), 0.55, 0.35, rough_img=wear),
    'trim': mat('kiosk_trim', (0.80, 0.81, 0.83), 1.0, 0.18),
    'dark': mat('kiosk_dark', (0.035, 0.035, 0.04), 0.5, 0.6, rough_img=wear),
    'glow': mat('kiosk_glow', (0.02, 0.02, 0.02), 0.3, 0.15, emit=(1.0, 0.3, 0.2), emit_str=0.0),
    'pane': mat('kiosk_pane', (0.5, 0.56, 0.62), 0.9, 0.04, alpha=0.18),
    'sign': mat('kiosk_sign', (0.9, 0.9, 0.9), 0.0, 0.5),
    'void': mat('kiosk_void', (0.0, 0.0, 0.0), 0.0, 0.9),
}

# ---------- helpers (Blender: X width, Y depth with the front at -Y, Z up) ----------
def obj_from(bm, name, material, bevel=0.0, segs=2):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    o.data.materials.append(material)
    if bevel > 0:
        md = o.modifiers.new('bevel', 'BEVEL'); md.width = bevel; md.segments = segs; md.limit_method = 'ANGLE'
        o.modifiers.new('wn', 'WEIGHTED_NORMAL').keep_sharp = True
    for p in o.data.polygons: p.use_smooth = bevel > 0
    return o

def box(name, w, d, h, x, y, z, material, bevel=0.0, segs=2):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts); bmesh.ops.translate(bm, vec=(x, y, z), verts=bm.verts)
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:   # box-project UVs at 1 tile per metre so the wear texture keeps its scale
        n = f.normal
        for l in f.loops:
            co = l.vert.co; l[uv].uv = (co.x, co.z) if abs(n.y) > 0.5 else (co.y, co.z) if abs(n.x) > 0.5 else (co.x, co.y)
    return obj_from(bm, name, material, bevel, segs)

def cyl(name, r, h, x, y, z, material, segs=24, axis='Z', bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h)
    if axis == 'Y': bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__('mathutils').Matrix.Rotation(math.pi / 2, 3, 'X'))
    bmesh.ops.translate(bm, vec=(x, y, z), verts=bm.verts); bm.loops.layers.uv.new()
    return obj_from(bm, name, material, bevel)

# ---------- the machine ----------
FRONT = -0.4   # front face of the cabinet (Blender -Y = game front)
box('plinth', 1.2, 0.9, 0.12, 0, 0, 0.06, M['dark'], bevel=0.015)
box('plinth_glow', 1.21, 0.91, 0.02, 0, 0, 0.125, M['glow'])
for sx in (-0.5, 0.5):
    for sy in (-0.35, 0.35): cyl(f'foot_{sx}_{sy}', 0.04, 0.03, sx, sy, 0.015, M['trim'], 16)
box('cabinet', 1.1, 0.8, 2.0, 0, 0, 1.12, M['body'], bevel=0.04, segs=3)
# inset front panel: a darker recessed frame around the window, with corner screws
box('front_panel', 0.98, 0.03, 1.5, 0, FRONT - 0.005, 1.28, M['dark'], bevel=0.01)
for sx in (-0.45, 0.45):
    for sz in (0.56, 2.0): cyl(f'screw_{sx}_{sz}', 0.012, 0.012, sx, FRONT - 0.024, sz, M['trim'], 12, 'Y')
# lightbox crown with chamfered edges and the sign face
box('crown', 1.16, 0.86, 0.4, 0, 0, 2.32, M['dark'], bevel=0.05, segs=3)
box('crown_lip', 1.2, 0.9, 0.03, 0, 0, 2.11, M['trim'], bevel=0.01)
box('sign', 1.06, 0.01, 0.33, 0, -0.436, 2.32, M['sign'])
# bottle window: dark interior, chrome frame, 3 shelves of 4 capped vials, glass pane
box('window_back', 0.84, 0.02, 0.98, 0, FRONT - 0.0, 1.32, M['dark'])
for (w, h, x, z) in ((0.9, 0.04, 0, 1.83), (0.9, 0.04, 0, 0.81), (0.04, 1.06, -0.45, 1.32), (0.04, 1.06, 0.45, 1.32)):
    box('frame', w, 0.05, h, x, FRONT - 0.03, z, M['trim'], bevel=0.008)
for s in range(3):
    z = 0.98 + s * 0.3; box(f'shelf_{s}', 0.8, 0.12, 0.02, 0, FRONT - 0.03, z, M['trim'], bevel=0.004)
    for i in range(4):
        x = -0.27 + i * 0.18
        cyl(f'vial_{s}_{i}', 0.032, 0.17, x, FRONT - 0.03, z + 0.095, M['glow'], 16, bevel=0.006)
        cyl(f'cap_{s}_{i}', 0.022, 0.04, x, FRONT - 0.03, z + 0.2, M['trim'], 12)
box('pane', 0.86, 0.004, 1.0, 0, FRONT - 0.06, 1.32, M['pane'])
# coin + button panel, dispenser tray, kick plate with a vent grille
box('coin_panel', 0.18, 0.04, 0.3, 0.36, FRONT - 0.01, 0.6, M['trim'], bevel=0.01)
box('coin_slot', 0.02, 0.05, 0.07, 0.36, FRONT - 0.02, 0.68, M['void'])
for i, z in enumerate((0.6, 0.54)): cyl(f'button_{i}', 0.022, 0.02, 0.36, FRONT - 0.035, z, M['glow'], 16, 'Y')
box('tray_frame', 0.56, 0.08, 0.2, -0.05, FRONT - 0.01, 0.46, M['trim'], bevel=0.012)
box('tray_void', 0.48, 0.06, 0.13, -0.05, FRONT - 0.03, 0.46, M['void'])
box('kick', 1.0, 0.03, 0.18, 0, FRONT - 0.005, 0.24, M['dark'], bevel=0.008)
for i in range(9): box(f'grille_{i}', 0.07, 0.035, 0.012, -0.4 + i * 0.1, FRONT - 0.012, 0.24, M['void'])
# side vents and rear fins with neon leading edges
for sx in (-1, 1):
    for i in range(6): box(f'vent_{sx}_{i}', 0.02, 0.5, 0.035, sx * 0.556, 0, 0.55 + i * 0.08, M['dark'])
    box(f'fin_{sx}', 0.04, 0.22, 1.7, sx * 0.6, 0.22, 1.25, M['dark'], bevel=0.01)
    box(f'fin_glow_{sx}', 0.045, 0.02, 1.7, sx * 0.6, 0.11, 1.25, M['glow'])
    box(f'corner_{sx}', 0.035, 0.035, 1.9, sx * 0.56, FRONT - 0.005, 1.15, M['glow'])
# holo emitter crown: chrome puck, glow disc, ring, spinning-top crystal
cyl('emitter', 0.16, 0.05, 0, 0, 2.545, M['trim'], 32, bevel=0.01)
cyl('emitter_glow', 0.1, 0.012, 0, 0, 2.575, M['glow'], 32)
bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.012, major_segments=48, minor_segments=8, location=(0, 0, 2.78))
ring = bpy.context.active_object; ring.name = 'ring'; ring.data.materials.append(M['glow'])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.07, location=(0, 0, 2.78)); cr = bpy.context.active_object; cr.name = 'crystal'
cr.scale = (1, 1, 1.5); cr.data.materials.append(M['glow'])
# rear cable conduit
cyl('conduit', 0.03, 1.6, 0.35, 0.42, 1.0, M['dark'], 12)

# ---------- export ----------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB', export_apply=True, export_yup=True, use_selection=True,
                          export_materials='EXPORT', export_image_format='AUTO')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, 'perk_kiosk.blend'))

# ---------- preview render (Eevee, three-quarter view) ----------
cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam); scene.camera = cam
cam.location = (2.4, -3.6, 2.0); cam.rotation_euler = (math.radians(78), 0, math.radians(34)); cam_d.lens = 40
for loc, e in (((3, -3, 4), 900), ((-3, -2, 3), 400), ((0, 3, 3), 300)):
    ld = bpy.data.lights.new('l', 'AREA'); ld.energy = e; ld.size = 2; lo = bpy.data.objects.new('l', ld); lo.location = loc; scene.collection.objects.link(lo)
    lo.rotation_euler = (0, 0, 0); lo.constraints.new('TRACK_TO').target = bpy.data.objects['cabinet']
M['glow'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 3.0   # preview powered on (not exported again)
scene.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE_NEXT'
scene.render.resolution_x, scene.render.resolution_y = 720, 900
scene.world = bpy.data.worlds.new('w'); scene.world.color = (0.02, 0.02, 0.025)
scene.render.filepath = os.path.join(OUT_DIR, 'preview.png'); bpy.ops.render.render(write_still=True)
print('PERK_KIOSK_OK', OUT_GLB, os.path.getsize(OUT_GLB))
