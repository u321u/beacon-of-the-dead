"""Fit free, pro-made weapon models (CC0 / CC-BY only, listed in CREDITS.md) into the game. One weapon per Blender process:
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/fit_pro_weapons.py -- <mode> <id> [--preview <dir>]
modes:
    inspect  import the source as FIT[id] places it and print every object's game-frame bounds, materials and texture
             sizes; with --preview, orthographic side and top renders plus <id>_<view>.json (the pixel <-> game mapping)
    build    write public/models/weapons/<id>.glb: the source turned into the GAME frame (metres, +Y up, -Z toward the
             muzzle; the numbers src/weapons.js uses for grips, sights and muzzles), scaled and placed so its grip sits
             where the hands already are, unwanted bits removed (display stands, spare rounds, opaque scope glass), moving
             parts as named nodes (mag rests at y = -0.08, as the reload animation expects; warhead), empties
             muzzle_pt / sight_pt / eject_pt, its own PBR textures resized and saved as WebP, materials renamed
             pro_<id>_<n> with a `key` extra on the parts the reforge camo should cover, scene extras pro / adsZ.
             The Blender-built model it replaces is kept once in tools/blender/weapons_blender_backup/.
Sources live in tools/assets_src/weapons_pro/<name>/ (as downloaded: Sketchfab glTF archive or Poly Haven glTF).
"""
import os, sys, re, math, json, shutil
import bpy, bmesh
from mathutils import Matrix, Vector, Euler

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MODE, GID = argv[0], argv[1]
PREVIEW = argv[argv.index('--preview') + 1] if '--preview' in argv else None
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'tools', 'assets_src', 'weapons_pro')
OUT = os.path.join(ROOT, 'public', 'models', 'weapons')
C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # game (x, y, z) -> Blender (x, -z, y)
CI = C.inverted()
def G(v): return C @ Vector(v)                     # game point -> Blender
def B2G(v): return CI @ Vector(v)                  # Blender point -> game

# ---- per weapon --------------------------------------------------------------------------------------------------
# src        glTF / GLB under SRC
# rot        Euler degrees (game frame, XYZ) that turns the source so its muzzle points -Z and its top +Y
# scale      uniform scale after rot (sources are in metres unless noted)
# anchor     (source point, game point): after rot and scale, move the source point (game frame) onto the game point
# drop       regexes on object names / material names: removed (stands, spare rounds, scope glass ...)
# parts      {node: dict(objs=regex | box=((x0,y0,z0),(x1,y1,z1)) on loose pieces, pivot=(x,y,z))}, game frame
# keys       [(material regex, camo key)] -> material extra `key` (reforge camo covers gun / polymer / rocketTube / fde)
# tex        largest texture side kept
# pts        {'muzzle': (x,y,z), 'sight': ..., 'eject': ...} -> empties <name>_pt
# adsZ       aim distance override (scene extra)
# merge      a Blender-built GLB whose nodes / materials are kept (hybrid: pro body + game-built parts), keep_mats
FIT = {
    # Siren Can: the Poly Haven rusted can (CC0) as the tin, scaled to the old tin (r 0.046, 0.11 tall, centred); the
    # Blender-built horn, wind-up key, tape and caged lamp stay (their baked map too); the painted bands go with the old tin
    'siren': dict(src='siren_can_rusted/can_rusted_2k.gltf', scale=0.73, anchor=((0, 0.0745, 0), (0, 0, 0)), tex=1024,
                  body='can', merge=True, merge_drop={'tin', 'decalY', 'orange'}),
}

def fit(gid): return FIT[gid]

# ---- helpers --------------------------------------------------------------------------------------------------------
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for c in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights):
        for d in list(c): c.remove(d)

def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]

def bake_transforms(objs):
    """every mesh gets its world transform applied into its vertices, no parents; empties / cameras / lights go"""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); keep = []
    for o in objs:
        if o.type != 'MESH': continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0: me.flip_normals()
        n = bpy.data.objects.new(o.name, me); sc.collection.objects.link(n); keep.append(n)
    for o in objs: bpy.data.objects.remove(o)
    return keep

def game_bounds(objs):
    pts = [B2G(v.co) for o in objs for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi

def tris(objs): return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)

def place(objs, F):
    """rot, scale, anchor, all in the game frame, applied to the vertices"""
    M = Matrix.Identity(4)
    if F.get('rot'): M = Euler([math.radians(a) for a in F['rot']], 'XYZ').to_matrix().to_4x4() @ M
    if F.get('scale'): M = Matrix.Scale(F['scale'], 4) @ M
    if F.get('anchor'):
        src, dst = F['anchor']; M = Matrix.Translation(Vector(dst) - (M @ Vector(src))) @ M
    BM = C @ M @ CI
    for o in objs:
        o.data.transform(BM)
        if BM.determinant() < 0: o.data.flip_normals()
    return objs

def drop(objs, pats):
    out = []
    for o in objs:
        mats = [m.name for m in o.data.materials if m]
        if any(re.search(p, o.name) or any(re.search(p, mn) for mn in mats) for p in pats):
            # a matching material on a mixed object: drop only those faces
            if not re.search('|'.join(pats), o.name) and len(mats) > 1:
                bm = bmesh.new(); bm.from_mesh(o.data)
                gone = [f for f in bm.faces if o.data.materials[f.material_index] and any(re.search(p, o.data.materials[f.material_index].name) for p in pats)]
                bmesh.ops.delete(bm, geom=gone, context='FACES'); bm.to_mesh(o.data); bm.free(); out.append(o); continue
            bpy.data.objects.remove(o); continue
        out.append(o)
    return out

def split_loose(objs):
    """loose pieces as their own objects (for picking moving parts by box)"""
    bpy.ops.object.select_all(action='DESELECT'); out = []
    for o in objs:
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.mesh.separate(type='LOOSE'); out += list(bpy.context.selected_objects); bpy.ops.object.select_all(action='DESELECT')
    return out

def centre(o):
    lo, hi = game_bounds([o]); return (lo + hi) / 2

def inside(p, box): return all(box[0][i] <= p[i] <= box[1][i] for i in range(3))

def join(objs, name):
    objs = [o for o in objs if o.name in bpy.data.objects]
    if not objs: return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name; return o

def report(objs, label):
    print(f'--- {label}: {len(objs)} objects, {tris(objs)} tris')
    for o in sorted(objs, key=lambda o: o.name):
        lo, hi = game_bounds([o]); mats = ','.join(m.name for m in o.data.materials if m)
        print(f'  {o.name[:38]:38s} {tris([o]):7d}t  lo=({lo.x:+.3f},{lo.y:+.3f},{lo.z:+.3f}) hi=({hi.x:+.3f},{hi.y:+.3f},{hi.z:+.3f})  [{mats[:90]}]')
    if objs:
        lo, hi = game_bounds(objs); print(f'  ALL lo=({lo.x:+.3f},{lo.y:+.3f},{lo.z:+.3f}) hi=({hi.x:+.3f},{hi.y:+.3f},{hi.z:+.3f}) size=({hi.x-lo.x:.3f},{hi.y-lo.y:.3f},{hi.z-lo.z:.3f})')
    for im in bpy.data.images:
        if im.size[0]: print(f'  image {im.name[:50]:50s} {im.size[0]}x{im.size[1]}')

def preview(objs):
    """orthographic left side (muzzle to the left) and top (muzzle left, the gun's right side up), Workbench, textured"""
    sc = bpy.context.scene; os.makedirs(PREVIEW, exist_ok=True)
    try: sc.render.engine = 'BLENDER_WORKBENCH'
    except TypeError as e: print('no workbench', e); return
    sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900; sc.view_settings.view_transform = 'Standard'
    if not sc.world: sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.05, 0.055, 0.06)
    lo, hi = game_bounds(objs); ctr = (lo + hi) / 2; size = hi - lo
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.data.clip_start = 0.001; cam.data.clip_end = 50
    for view, loc, rot, horiz, vert in (('side', (-3, 0, 0), (90, 0, -90), 'z', 'y'), ('top', (0, 3, 0), (0, 0, -90), 'z', 'x')):
        span = max(getattr(size, horiz), getattr(size, vert) * 16 / 9) * 1.08
        cam.data.ortho_scale = span
        cam.location = G(ctr + Vector(loc)); cam.rotation_euler = [math.radians(a) for a in rot]
        sc.render.filepath = os.path.join(PREVIEW, f'{GID}_{view}.png'); bpy.ops.render.render(write_still=True)
        json.dump(dict(view=view, centre=list(ctr), span=span, w=1600, h=900, horiz=horiz, vert=vert), open(os.path.join(PREVIEW, f'{GID}_{view}.json'), 'w'))
    print('PREVIEW', PREVIEW)

def load_source(F):
    clear()
    objs = bake_transforms(imp(os.path.join(SRC, F['src'])))
    for o in objs:   # imported names can collide with game node names (mag, warhead ...): prefix them
        o.name = 'src_' + o.name
    objs = place(objs, F)
    if F.get('drop'): objs = drop(objs, F['drop'])
    return objs

def shrink_textures(limit):
    for im in bpy.data.images:
        if not im.size[0]: continue
        w, h = im.size; k = limit / max(w, h)
        if k < 1: im.scale(max(1, round(w * k)), max(1, round(h * k)))
        im.pack()

def build():
    F = fit(GID)
    bak = os.path.join(ROOT, 'tools', 'blender', 'weapons_blender_backup'); os.makedirs(bak, exist_ok=True)
    out = os.path.join(OUT, GID + '.glb'); old = os.path.join(bak, GID + '.glb')
    if os.path.exists(out) and not os.path.exists(old): shutil.copy2(out, bak)   # the Blender-built model, kept once
    objs = load_source(F)
    pro_mats = {m for o in objs for m in o.data.materials if m}
    nodes = {}
    for name, P in (F.get('parts') or {}).items():
        if 'objs' in P: pick = [o for o in objs if re.search(P['objs'], o.name)]
        else:
            loose = split_loose([o for o in objs]); objs = loose
            pick = [o for o in loose if inside(centre(o), P['box'])]
        assert pick, ('no objects for part', name)
        objs = [o for o in objs if o not in pick]
        e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); e.location = G(P['pivot']); nodes[name] = e
        o = join(pick, name + '_mesh'); o.data.transform(Matrix.Translation(-G(P['pivot']))); o.parent = e
    body = join(objs, F.get('body', 'body'))
    if F.get('merge'):   # hybrid: the Blender-built model's other parts stay as they are (materials by game key, baked-map UVs)
        for o in imp(old):
            if o.type == 'MESH' and any(m and m.name.split('.')[0] in F['merge_drop'] for m in o.data.materials): bpy.data.objects.remove(o)
    # materials: their own textures, new names (no clash with the game's shared material keys), camo keys
    for i, m in enumerate(sorted(pro_mats, key=lambda m: m.name)):
        old = m.name; m.name = f'pro_{GID}_{i}'
        for pat, key in F.get('keys', []):
            if re.search(pat, old): m['key'] = key; break
        print('  material', old, '->', m.name, m.get('key', ''))
    shrink_textures(F.get('tex', 2048))
    for k, p in (F.get('pts') or {}).items():
        e = bpy.data.objects.new(k + '_pt', None); bpy.context.scene.collection.objects.link(e); e.location = G(p)
    sc = bpy.context.scene
    if not F.get('merge'): sc['pro'] = 1   # a hybrid keeps loading its baked map for the game-built parts
    if 'adsZ' in F: sc['adsZ'] = F['adsZ']
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    report(meshes, 'built')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=False, export_yup=True, export_apply=True,
                              export_texcoords=True, export_normals=True, export_tangents=False, export_materials='EXPORT',
                              export_image_format='WEBP', export_image_quality=88, export_extras=True, export_animations=False,
                              export_cameras=False, export_lights=False)
    print('BUILT', GID, 'tris', tris(meshes), 'nodes', sorted(nodes), 'KB', os.path.getsize(out) // 1024)
    if PREVIEW: preview(meshes)

def inspect():
    F = FIT.get(GID) or {'src': argv[2]}   # inspect <id> [<src under SRC> when <id> has no FIT entry yet]
    objs = load_source(F); report(objs, 'source as placed')
    if PREVIEW: preview(objs)

{'inspect': inspect, 'build': build}[MODE]()
