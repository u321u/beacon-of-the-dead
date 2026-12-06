"""Hand-built models for the weapons that were still procedural (rocket launcher, Hailstorm .50, Arc Caster, Tidecaller,
Hornet, Spudbuster, Siren Can, knife, grenade). One weapon per Blender process:
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/model_weapons.py -- <id> [--preview <dir>]
writes tools/assets_src/weapons_raw/<id>.glb: geometry, box-projected UVs (the game's tiling textures), materials named
by their vmMats() key, and named nodes for the moving / glowing parts. Then the per-gun bake, as for the other guns:
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/upgrade_guns.py -- <id>
bakes AO, roughness, metalness, paint chips and the detail normal map and writes public/models/weapons/<id>.glb.
Everything is authored in the GAME frame (metres, +Y up, -Z toward the muzzle, the numbers the procedural builders in
src/weapons.js use for sights, muzzles and grips) and turned into Blender's frame (x, -z, y) at export.
--preview renders two Workbench views of the result into <dir> (a quick look before the bake).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitlib as K
from kitlib import box, cyl, lathe, sphere, torus, tube, cut, R
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
GID = argv[0]
PREVIEW = argv[argv.index('--preview') + 1] if '--preview' in argv else None
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
for mt in list(bpy.data.materials): mt.name = 'kit_' + mt.name   # kitlib's own materials must not take our key names

# ---- materials: names are vmMats() keys (the game swaps in its own material by name); colours here are for the
# preview and for keys the game does not define (they keep these values) --------------------------------------------
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
SPEC = {   # key: (sRGB hex, roughness, metalness[, emission hex, strength])
    'gun': ('#2a2b2d', 0.38, 0.8), 'gunDark': ('#141516', 0.45, 0.65), 'polymer': ('#3b3529', 0.68, 0.05),
    'fde': ('#8a7656', 0.62, 0.1), 'blade': ('#9a9a9a', 0.25, 0.95), 'brass': ('#b8893a', 0.3, 0.9),
    'rocketTube': ('#4a5038', 0.7, 0.0), 'warhead': ('#4c4a3e', 0.5, 0.5), 'orange': ('#c95a1a', 0.6, 0.0),
    'rubber': ('#1b1a19', 0.86, 0.0), 'decalY': ('#c9a227', 0.6, 0.0), 'decalW': ('#d6d0be', 0.62, 0.0),
    'bore': ('#0c0c0c', 0.6, 0.4), 'tritium': ('#0a2a14', 0.4, 0.0, '#6affa0', 1.6), 'shell': ('#8a1f16', 0.55, 0.0),
    'walnut': ('#4a3320', 0.5, 0.0), 'walnutDark': ('#2a1c10', 0.6, 0.0), 'steelCase': ('#6b665e', 0.34, 0.85),
    'copper': ('#b06a3a', 0.35, 0.9), 'tideGlow': ('#0a2a30', 0.3, 0.0, '#4ff0ff', 1.2),
    'ceramic': ('#dfe3e0', 0.28, 0.15), 'chromeV': ('#d0d4d8', 0.12, 1.0), 'rayGlow': ('#0a1a2c', 0.4, 0.0, '#4ab8ff', 1.6),
    'rayCell': ('#2a5a8a', 0.05, 0.0, '#4ab8ff', 0.9), 'rayBloom': ('#4ab8ff', 0.5, 0.0, '#4ab8ff', 1.0),
    'hornetBand': ('#e8b818', 0.45, 0.2), 'tin': ('#9aa0a4', 0.35, 0.8), 'hornM': ('#c8a020', 0.4, 0.6),
    'sirenLamp': ('#330000', 0.3, 0.0, '#ff2a1a', 3.0), 'tape': ('#5a6a72', 0.8, 0.2), 'pvc': ('#d8d4c8', 0.55, 0.05),
    'sparkGlow': ('#2a1a08', 0.5, 0.0, '#ffb04a', 1.4), 'spudSkin': ('#6e5232', 0.95, 0.0), 'spudFlesh': ('#efe0a0', 0.7, 0.0),
    'spudEye': ('#4a3018', 1.0, 0.0), 'spudSprout': ('#d8e0b0', 0.6, 0.0), 'potato': ('#a8804a', 0.9, 0.0),
}
MATS = {}
def M(key):
    if key in MATS: return MATS[key]
    s = SPEC[key]; mt = bpy.data.materials.new(key); mt.use_nodes = True
    b = next(n for n in mt.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*lin(s[0]), 1); b.inputs['Roughness'].default_value = s[1]; b.inputs['Metallic'].default_value = s[2]
    if len(s) > 3: b.inputs['Emission Color'].default_value = (*lin(s[3]), 1); b.inputs['Emission Strength'].default_value = s[4]
    mt.diffuse_color = (*lin(s[0]), 1); mt.roughness = s[1]; mt.metallic = s[2]
    MATS[key] = mt; return mt

# ---- shape helpers (game frame) ----------------------------------------------------------------------------------
def last(): return K.PARTS[-1]
def xf(o, rot=None, pos=(0, 0, 0)):
    """transform a part's mesh in place: rotation (3x3 Matrix) then translation"""
    if rot is not None: o.data.transform(rot.to_4x4())
    o.data.transform(Matrix.Translation(pos)); return o
def aim(d):
    """rotation taking local +Z to direction d"""
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix()
def rotx(a): return Matrix.Rotation(a, 3, 'X')
def roty(a): return Matrix.Rotation(a, 3, 'Y')
def rotz(a): return Matrix.Rotation(a, 3, 'Z')

def B(w, h, l, pos, mat, bev=0.0, segs=2, rot=None, anim=''):
    """box: w along x, h along y, l along z, centred at pos; rot (3x3) about its centre"""
    o = box(w, h, l, (0, 0, 0), M(mat), bev, segs, anim=anim); return xf(o, rot, pos)
def ring(prof, x, y, mat, seg=40, loop=False, cap=True, bev=0.0, segs=2, anim='', inward=False):
    """body of revolution along the barrel axis: prof = [(radius, game z)], axis through (x, y); inward: an open
    surface seen from inside (normals toward the axis)"""
    o = lathe(prof, (0, 0, 0), M(mat), seg, 'Z', bev, segs, anim=anim, cap=cap, loop=loop); xf(o, None, (x, y, 0))
    if inward:
        p = o.data.polygons[0]; c = Vector(p.center)
        if p.normal.dot(Vector((c.x - x, c.y - y, 0))) > 0: o.data.flip_normals()
    return o
def bore(r, z0, z1, x, y, mat='bore', seg=32, anim=''):
    """open cylinder facing its axis (the inside of a tube)"""
    o = lathe([(r, z0), (r, z1)], (0, 0, 0), M(mat), seg, 'Z', anim=anim, cap=False); xf(o, None, (x, y, 0))
    p = o.data.polygons[0]; c = Vector(p.center); d = Vector((c.x - x, c.y - y, 0))
    if p.normal.dot(d) > 0: o.data.flip_normals()
    return o
def spin(prof, pos, d, mat, seg=24, cap=True, bev=0.0, segs=2, anim=''):
    """body of revolution along direction d from pos: prof = [(radius, distance along d)]"""
    o = lathe(prof, (0, 0, 0), M(mat), seg, 'Z', bev, segs, anim=anim, cap=cap); return xf(o, aim(d), pos)
def side(pts, width, x, mat, bev=0.0, segs=2, anim=''):
    """side-profile outline [(z, y)] extruded across x (width), centred at x"""
    bm = bmesh.new()
    lo = [bm.verts.new((x - width / 2, y, z)) for z, y in pts]; hi = [bm.verts.new((x + width / 2, y, z)) for z, y in pts]
    bm.faces.new(lo); bm.faces.new(list(reversed(hi)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return K._fin(bm, M(mat), bev, segs, (0, 0, 0), None, anim)
def plan(pts, depth, y, mat, bev=0.0, segs=2, anim=''):
    """top-view outline [(x, z)] extruded along y (depth), centred at y"""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y - depth / 2, z)) for x, z in pts]; hi = [bm.verts.new((x, y + depth / 2, z)) for x, z in pts]
    bm.faces.new(lo); bm.faces.new(list(reversed(hi)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return K._fin(bm, M(mat), bev, segs, (0, 0, 0), None, anim)
def front(pts, depth, z, mat, bev=0.0, segs=2, anim=''):
    """front-view outline [(x, y)] extruded along z (depth), centred at z"""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z - depth / 2)) for x, y in pts]; hi = [bm.verts.new((x, y, z + depth / 2)) for x, y in pts]
    bm.faces.new(lo); bm.faces.new(list(reversed(hi)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return K._fin(bm, M(mat), bev, segs, (0, 0, 0), None, anim)
def knurl(r, h, pos, d, mat, n=28, depth=0.08, anim=''):
    """knurled knob: a star outline (n ridges) extruded h along direction d, base at pos"""
    pts = [((r if i % 2 == 0 else r * (1 - depth)) * math.cos(math.pi * i / n), (r if i % 2 == 0 else r * (1 - depth)) * math.sin(math.pi * i / n)) for i in range(2 * n)]
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, 0)) for x, y in pts]; hi = [bm.verts.new((x, y, h)) for x, y in pts]
    bm.faces.new(lo); bm.faces.new(list(reversed(hi)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = K._fin(bm, M(mat), 0, 0, (0, 0, 0), None, anim); return xf(o, aim(d), pos)
def knurl_ring(ro, ri, h, pos, d, mat, n=36, depth=0.05, anim=''):
    """knurled ring (open in the middle: scopes stay see-through), base at pos, extruded h along d"""
    bm = bmesh.new(); k = 2 * n
    star = [((ro if i % 2 == 0 else ro * (1 - depth)) * math.cos(math.pi * i / n), (ro if i % 2 == 0 else ro * (1 - depth)) * math.sin(math.pi * i / n)) for i in range(k)]
    circ = [(ri * math.cos(math.pi * i / n), ri * math.sin(math.pi * i / n)) for i in range(k)]
    lo = [bm.verts.new((x, y, 0)) for x, y in star]; hi = [bm.verts.new((x, y, h)) for x, y in star]
    li = [bm.verts.new((x, y, 0)) for x, y in circ]; hj = [bm.verts.new((x, y, h)) for x, y in circ]
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((lo[i], lo[j], hi[j], hi[i])); bm.faces.new((li[j], li[i], hj[i], hj[j]))
        bm.faces.new((lo[j], lo[i], li[i], li[j])); bm.faces.new((hi[i], hi[j], hj[j], hj[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = K._fin(bm, M(mat), 0, 0, (0, 0, 0), None, anim); return xf(o, aim(d), pos)
def fluted(r, depth, n, z0, z1, x, y, mat, seg=96, anim=''):
    """fluted barrel section: n rounded grooves along z"""
    pts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; rr = r - depth * max(0.0, math.cos(n * a)) ** 3
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return front(pts, z1 - z0, (z0 + z1) / 2, mat, anim=anim)
def stadium(cu, cv, L, W, n=6):
    """capsule outline centred (cu, cv): length L along u, width W along v"""
    r = W / 2; h = L / 2 - r; pts = []
    for i in range(n + 1): a = -math.pi / 2 + math.pi * i / n; pts.append((cu + h + r * math.cos(a), cv + r * math.sin(a)))
    for i in range(n + 1): a = math.pi / 2 + math.pi * i / n; pts.append((cu - h + r * math.cos(a), cv + r * math.sin(a)))
    return pts
def cut_all(target, cutters):
    """boolean-subtract many cutter parts (joined into one cutter) from target"""
    bm = bmesh.new()
    for c in cutters: bm.from_mesh(c.data); K.PARTS.remove(c); bpy.data.objects.remove(c)
    me = bpy.data.meshes.new('cutter'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('cutter', me); K.sc.collection.objects.link(o); K.PARTS.append(o)
    cut(target, o); md = target.modifiers[-1]; md.use_self = True; md.use_hole_tolerant = True   # the joined cutters overlap
    return target
def rivet(pos, d, mat, r=0.0025, anim=''):
    """dome-head rivet on a surface facing d"""
    o = sphere(r, (0, 0, 0), M(mat), 12, 3, scale=(1, 1, 0.55), z0=0.0, anim=anim); return xf(o, aim(d), pos)
def disc(ro, ri, t, pos, d, mat, seg=40, anim=''):
    """flat washer / flange: outer ro, hole ri, thickness t, centred at pos, facing d"""
    o = lathe([(ri, -t / 2), (ro, -t / 2), (ro, t / 2), (ri, t / 2)], (0, 0, 0), M(mat), seg, 'Z', anim=anim, loop=True); return xf(o, aim(d), pos)
def group_xf(n0, c0, rot, pos):
    """move every part (and cutter) made since PARTS[n0] / CUTTERS[c0] by rot then pos (build a sub-assembly locally)"""
    for o in K.PARTS[n0:] + K.CUTTERS[c0:]: xf(o, rot, pos)
def lumpy(axes, pos, mat, sub=4, amp=0.07, seed=0.0, anim=''):
    """potato: an icosphere stretched to the semi-axes, with lumps"""
    from mathutils import noise
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized(); q = d * 2.3 + Vector((seed, seed * 0.7, seed * 1.3))
        n = 1 + amp * noise.noise(q) + amp * 0.45 * noise.noise(q * 2.6) + amp * 0.15 * noise.noise(q * 7.0)
        v.co = Vector((d.x * axes[0], d.y * axes[1], d.z * axes[2])) * n
    for f in bm.faces: f.smooth = True
    return K._fin(bm, M(mat), 0, 0, pos, None, anim)
def surf(o, p, toward):
    """point on part o's surface nearest the ray from `toward` through p (for eyes, sprouts)"""
    best, bd = None, 1e9
    for v in o.data.vertices:
        d = (v.co - Vector(p)).length
        if d < bd: best, bd = v, d
    return Vector(best.co), Vector(best.co - Vector(toward)).normalized()
def hexhead(pos, d, mat, r=0.0035, h=0.0025, anim=''):
    """hex bolt head standing on a surface, its axis along d"""
    o = cyl(r, h, (0, 0, h / 2), M(mat), 6, 'Z', bev=0.0005, segs=1, anim=anim); return xf(o, aim(d), pos)
def screwhead(pos, d, mat, r=0.003, anim=''):
    """domed slotted screw head on a surface facing d"""
    o = sphere(r, (0, 0, 0), M(mat), 14, 4, scale=(1, 1, 0.45), z0=0.0, anim=anim); xf(o, aim(d), pos)
    s = box(r * 1.7, r * 0.32, r * 0.5, (0, 0, r * 0.42), M('bore'), anim=anim); xf(s, aim(d), pos); return o
def radial(n, r, z, cx, cy, make, a0=0.0, arc=None):
    """call make(position, outward direction) at n points around the barrel axis"""
    for i in range(n):
        a = a0 + (arc if arc else 2 * math.pi) * i / (n if not arc else max(1, n - 1)); d = (math.cos(a), math.sin(a), 0)
        make((cx + d[0] * r, cy + d[1] * r, z), d)
def label(s, pos, size, mat, u, v, target=None, depth=0.0, lift=0.00035, anim=''):
    """painted lettering: real font geometry lying on a surface; u = reading direction, v = up (both game vectors).
    With a target it is subdivided and shrink-wrapped onto that surface (curved tubes)."""
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s; cu.size = size; cu.extrude = depth / 2 if depth else 0.0; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    tmp = bpy.data.objects.new('t', cu); K.sc.collection.objects.link(tmp); dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg)); bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    u = Vector(u).normalized(); v = Vector(v).normalized(); w = u.cross(v)
    me.transform(Matrix((u, v, w)).transposed().to_4x4()); me.transform(Matrix.Translation(pos))
    me.materials.clear(); o = K._obj(me, M(mat), 0, 0, anim)
    if target is not None:
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces)
        for _ in range(4):
            long = [e for e in bm.edges if e.calc_length() > size * 0.18]
            if not long: break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False); bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        sw = o.modifiers.new('sw', 'SHRINKWRAP'); sw.target = target; sw.wrap_method = 'NEAREST_SURFACEPOINT'; sw.offset = lift; o['decal'] = 1
    return o

# =====================================================================================================================
# the weapons
# =====================================================================================================================
PIVOTS = {}

def rl():
    """Rocket launcher: a reusable 84 mm shoulder tube. Olive painted tube over a ribbed composite heat shield, rubber
    shoulder rest, flared steel venturi, clamp-on trigger group, vertical fore grip, a 3x optic on a side bracket,
    folding iron sights, an igniter lead, stencils. The warhead rides in the muzzle (node 'warhead')."""
    TY = 0.04; RO, RI = 0.052, 0.0465
    tubeo = ring([(RO, -0.64), (RO, 0.27)], 0, TY, 'rocketTube', 48, cap=False)
    bore(RI, -0.64, 0.27, 0, TY)
    # muzzle ring: chamfered steel collar, notched lip
    ring([(RI, -0.695), (0.056, -0.695), (0.0605, -0.69), (0.0605, -0.632), (0.057, -0.625), (RO, -0.62), (RI, -0.62)], 0, TY, 'gunDark', 48, loop=True)
    for i in range(6):
        a = i * math.pi / 3 + math.pi / 6; B(0.006, 0.004, 0.006, (math.cos(a) * 0.058, TY + math.sin(a) * 0.058, -0.693), 'bore', rot=rotz(a + math.pi / 2))
    # yellow HE band behind the collar + stencils (on the left side: the side the player sees)
    ring([(RO + 0.0003, -0.6), (RO + 0.0003, -0.585)], 0, TY, 'decalY', 48, cap=False)
    label('HE  84MM', (-RO, TY + 0.014, -0.44), 0.017, 'decalY', (0, 0, 1), (0, 1, 0), tubeo)
    label('LAU-9  LOT 41-07', (-RO, TY - 0.009, -0.44), 0.0062, 'decalW', (0, 0, 1), (0, 1, 0), tubeo)
    label('DANGER\nBACKBLAST', (-RO, TY + 0.004, 0.045), 0.0058, 'decalW', (0, 0, 1), (0, 1, 0), tubeo)
    # ribbed composite heat shield behind the fore grip, a rubber shoulder rest at the back
    prof = [(RO, -0.272), (0.0566, -0.268)]
    for k in range(6):
        z = -0.255 + k * 0.034; prof += [(0.0566, z), (0.0552, z + 0.003), (0.0552, z + 0.009), (0.0566, z + 0.012)]
    prof += [(0.0566, -0.065), (RO, -0.061)]
    ring(prof, 0, TY, 'polymer', 48, cap=False)
    prof = [(RO, 0.115), (0.0585, 0.12)]
    for k in range(9):
        z = 0.125 + k * 0.0135; prof += [(0.0585, z), (0.0575, z + 0.004), (0.0585, z + 0.008)]
    prof += [(0.0585, 0.245), (RO, 0.25)]
    ring(prof, 0, TY, 'rubber', 48, cap=False)
    # rear venturi: flared steel bell, bolted flange, a converging-diverging throat inside
    ring([(0.06, 0.265), (0.0625, 0.268), (0.0625, 0.285), (0.06, 0.29), (0.064, 0.33), (0.072, 0.362), (0.0745, 0.366),
          (0.0745, 0.372), (0.069, 0.372), (0.061, 0.34), (0.05, 0.3), (0.05, 0.265)], 0, TY, 'gunDark', 48, loop=True)
    ring([(0.05, 0.27), (0.034, 0.3), (0.034, 0.31), (0.06, 0.37)], 0, TY, 'bore', 32, cap=False, inward=True)
    radial(8, 0.0625, 0.276, 0, TY, lambda p, d: hexhead(p, d, 'gun', 0.0032, 0.0022), a0=math.pi / 8)
    # trigger group: clamp bands, a saddle under the tube, housing, pistol grip, guard, trigger, safety, data plate
    for z in (-0.045, 0.1):
        ring([(RO, z - 0.008), (0.0552, z - 0.007), (0.0552, z + 0.007), (RO, z + 0.008)], 0, TY, 'gunDark', 48, cap=False)
    B(0.03, 0.026, 0.15, (0, TY - 0.06, 0.028), 'gunDark', 0.003, 2)                                     # housing
    B(0.034, 0.012, 0.16, (0, TY - 0.05, 0.028), 'gunDark', 0.002, 2)                                    # saddle
    B(0.0012, 0.016, 0.05, (-0.0156, TY - 0.06, 0.05), 'gun', 0.0003)                                     # data plate
    label('LAU-9', (-0.0163, TY - 0.056, 0.05), 0.006, 'decalW', (0, 0, 1), (0, 1, 0))
    label('SN 004417', (-0.0163, TY - 0.065, 0.05), 0.0035, 'decalW', (0, 0, 1), (0, 1, 0))
    for z in (0.03, 0.07): screwhead((-0.0158, TY - 0.06, z), (-1, 0, 0), 'gun', 0.0022)
    grip = [(0.0, -0.03), (0.052, -0.03), (0.058, -0.045), (0.07, -0.072), (0.082, -0.1), (0.086, -0.112), (0.078, -0.12),
            (0.05, -0.124), (0.044, -0.116), (0.04, -0.104), (0.033, -0.098), (0.031, -0.09), (0.027, -0.083), (0.022, -0.07),
            (0.019, -0.062), (0.014, -0.055), (0.008, -0.045)]
    side(grip, 0.031, 0, 'polymer', 0.006, 3)
    B(0.026, 0.004, 0.034, (0, -0.1235, 0.065), 'gunDark', 0.0015, rot=rotx(-0.15))                     # grip cap
    tube([(0, -0.036, -0.03), (0, -0.064, -0.03), (0, -0.074, -0.012), (0, -0.07, 0.012), (0, -0.064, 0.02)], 0.0032, M('gunDark'), res=10, ring=10)
    side([(-0.004, -0.034), (0.002, -0.034), (0.004, -0.044), (0.0, -0.056), (-0.006, -0.062), (-0.004, -0.052), (-0.002, -0.042)], 0.007, 0, 'gun', 0.001, 2)
    B(0.004, 0.012, 0.014, (-0.017, -0.026, 0.085), 'gun', 0.0015, rot=rotx(0.4))                         # safety lever
    cyl(0.004, 0.004, (0, 0, 0), M('gun'), 16, 'X'); xf(last(), None, (-0.0165, -0.022, 0.08))
    # sling swivels
    torus(0.0075, 0.0014, (0, 0, 0), M('gun'), 'X', 20, 6); xf(last(), None, (0, TY - 0.072, -0.65))
    B(0.006, 0.012, 0.01, (0, TY - 0.062, -0.65), 'gunDark', 0.002)
    torus(0.0075, 0.0014, (0, 0, 0), M('gun'), 'X', 20, 6); xf(last(), None, (0, TY - 0.078, 0.14))
    B(0.006, 0.012, 0.01, (0, TY - 0.066, 0.14), 'gunDark', 0.002)
    # vertical fore grip on its own clamp
    ring([(RO, -0.318), (0.0552, -0.317), (0.0552, -0.287), (RO, -0.286)], 0, TY, 'gunDark', 48, cap=False)
    B(0.022, 0.02, 0.03, (0, TY - 0.062, -0.302), 'gunDark', 0.003)
    hexhead((0.011, TY - 0.062, -0.302), (1, 0, 0), 'gun', 0.0034, 0.002)
    fg = [(0.0, 0.0175), (0.006, 0.018)]
    for k in range(4):
        t = 0.012 + k * 0.017; fg += [(t, 0.0172), (t + 0.006, 0.0178), (t + 0.012, 0.0172)]
    fg += [(0.082, 0.0175), (0.086, 0.0185), (0.093, 0.0185), (0.096, 0.014), (0.096, 0.0)]
    spin([(r, t) for t, r in fg], (0, TY - 0.07, -0.302), (0, -1, -0.1), 'polymer', 32)
    # 3x optic on a side bracket (hollow: you look through it when aiming; the lens itself stays procedural)
    SX, SY = -0.075, 0.07
    ring([(0.0145, -0.236), (0.0205, -0.236), (0.0212, -0.232), (0.0212, -0.214), (0.0178, -0.204), (0.0178, -0.146),
          (0.0145, -0.146)], SX, SY, 'gunDark', 40, loop=True)
    ring([(0.0148, -0.146), (0.0188, -0.146), (0.0198, -0.138), (0.02, -0.124), (0.0168, -0.12), (0.0148, -0.12)], SX, SY, 'rubber', 40, loop=True)
    knurl(0.0075, 0.009, (SX, SY + 0.0172, -0.18), (0, 1, 0), 'gunDark', 20)                            # elevation turret
    cyl(0.0055, 0.002, (0, 0, 0), M('gun'), 20, 'F'); xf(last(), None, (SX, SY + 0.0272, -0.18))
    knurl(0.0068, 0.008, (SX - 0.0172, SY, -0.18), (-1, 0, 0), 'gunDark', 20)                            # windage turret
    cyl(0.005, 0.002, (0, 0, 0), M('gun'), 20, 'X'); xf(last(), None, (SX - 0.0262, SY, -0.18))
    B(0.025, 0.008, 0.07, (-0.0625, SY - 0.02, -0.18), 'gunDark', 0.002)                                 # bracket
    B(0.006, 0.025, 0.07, (-0.053, TY + 0.0075, -0.18), 'gunDark', 0.002)                                # dovetail plate
    for z in (-0.205, -0.155): knurl(0.0042, 0.006, (-0.068, SY - 0.024, z), (0, -1, 0), 'gun', 12, 0.15)  # clamp knobs
    # folding iron sights: front post with ears, rear peep leaf
    B(0.012, 0.006, 0.018, (0, TY + RO + 0.002, -0.6), 'gunDark', 0.0015)
    side([(-0.604, TY + RO + 0.004), (-0.596, TY + RO + 0.004), (-0.5985, TY + RO + 0.02), (-0.6015, TY + RO + 0.02)], 0.0025, 0, 'gunDark', 0.0004, 1)
    for s in (-1, 1): side([(-0.604, TY + RO + 0.004), (-0.596, TY + RO + 0.004), (-0.598, TY + RO + 0.018), (-0.602, TY + RO + 0.018)], 0.0015, s * 0.005, 'gunDark', 0.0003, 1)
    B(0.016, 0.005, 0.02, (0, TY + RO + 0.0015, -0.03), 'gunDark', 0.0015)
    leaf = B(0.014, 0.016, 0.003, (0, TY + RO + 0.011, -0.03), 'gunDark', 0.0008)
    c = cyl(0.0022, 0.01, (0, 0, 0), M('gunDark'), 16, 'Z'); xf(c, None, (0, TY + RO + 0.014, -0.03)); cut(leaf, c)
    # igniter lead: from the housing round the belly to the venturi flange, two clips on the rubber
    tube([(0.004, -0.032, 0.095), (0.012, -0.024, 0.12), (0.0158, -0.019, 0.16), (0.0258, -0.0153, 0.22), (0.03, -0.012, 0.262)], 0.0024, M('rubber'), res=12, ring=8)
    for z, a in ((0.16, 0.26), (0.22, 0.44)): B(0.009, 0.0035, 0.006, (0.0611 * math.sin(a), TY - 0.0611 * math.cos(a), z), 'gun', 0.001, rot=rotz(a))
    # the warhead: steel crimp band, yellow ring, ogive nose, orange fuze with a steel probe
    PIVOTS['warhead'] = (0, TY, -0.7)
    og = [(0.0445, -0.62), (0.0445, -0.735)]
    for k in range(1, 13):
        t = k / 12; og.append((0.0445 * math.sqrt(max(0.0, 1 - t ** 1.6)) * (1 - 0.72 * t) + 0.0115 * t, -0.735 - 0.115 * t))
    ring(og + [(0.0, -0.85)], 0, TY, 'warhead', 40, anim='warhead')
    ring([(0.0448, -0.716), (0.0448, -0.73)], 0, TY, 'decalY', 40, cap=False, anim='warhead')
    ring([(0.0445, -0.6975), (0.0457, -0.6995), (0.0457, -0.7065), (0.0445, -0.7085)], 0, TY, 'gun', 40, cap=False, anim='warhead')
    ring([(0.0122, -0.846), (0.0122, -0.856), (0.009, -0.876), (0.0062, -0.88), (0.0, -0.88)], 0, TY, 'orange', 28, anim='warhead')
    ring([(0.0032, -0.879), (0.0032, -0.892), (0.0026, -0.896), (0.0, -0.897)], 0, TY, 'gun', 16, anim='warhead')

def fifty():
    """Hailstorm .50: an anti-materiel rifle somebody fitted with a full-auto switch. Pocketed upper with an ejection port
    (bolt inside), slotted octagonal handguard over a fluted barrel, double-port brake, folded bipod, steel box magazine
    (node 'mag'), skeleton stock with cheek riser, rubber pad and monopod, 5-25x56 scope (hollow: the lens and reticle
    stay procedural on its axis) in two rings; the bright orange auto-sear block with its brass
    lever on the left, where the player sees it."""
    SH, BY = 0.125, 0.008
    # upper receiver: lightening pockets both sides, ejection port right, the bolt showing through it
    up = side([(-0.24, -0.035), (0.12, -0.035), (0.12, 0.04), (-0.225, 0.04), (-0.24, 0.026)], 0.06, 0, 'gun', 0.003, 2)
    cs = [B(0.008, 0.044, z1 - z0, (s * 0.03, 0.002, (z0 + z1) / 2), 'gun') for z0, z1 in ((-0.215, -0.135), (-0.115, -0.07)) for s in (-1, 1)]
    cs.append(B(0.03, 0.024, 0.042, (0.028, 0.014, -0.04), 'gun'))
    cut_all(up, cs)
    ring([(0.011, -0.075), (0.011, -0.008)], 0, 0.014, 'gun', 24)
    label('HAILSTORM  .50 BMG', (-0.0303, 0.025, 0.045), 0.0058, 'decalW', (0, 0, 1), (0, 1, 0))
    label('SN HS-0071', (-0.0303, 0.016, 0.075), 0.0036, 'decalW', (0, 0, 1), (0, 1, 0))
    # lower: magwell, trigger guard, trigger, pistol grip
    side([(-0.155, -0.033), (0.1, -0.033), (0.1, -0.058), (0.03, -0.075), (-0.04, -0.075), (-0.05, -0.082), (-0.152, -0.082), (-0.158, -0.07)], 0.056, 0, 'gunDark', 0.003, 2)
    grip = [(0.042, -0.066), (0.098, -0.06), (0.104, -0.08), (0.114, -0.12), (0.124, -0.158), (0.126, -0.17), (0.118, -0.178),
            (0.088, -0.18), (0.082, -0.172), (0.078, -0.16), (0.07, -0.152), (0.068, -0.143), (0.064, -0.135), (0.06, -0.12),
            (0.057, -0.111), (0.052, -0.1), (0.046, -0.085)]
    side(grip, 0.034, 0, 'polymer', 0.006, 3)
    B(0.028, 0.004, 0.036, (0, -0.1815, 0.104), 'gunDark', 0.0015, rot=rotx(-0.1))
    tube([(0, -0.074, -0.032), (0, -0.1, -0.03), (0, -0.108, -0.006), (0, -0.104, 0.024), (0, -0.096, 0.05)], 0.0032, M('gunDark'), res=10, ring=10)
    side([(-0.002, -0.074), (0.004, -0.074), (0.006, -0.084), (0.002, -0.096), (-0.004, -0.101), (-0.002, -0.091), (0.0, -0.082)], 0.007, 0, 'gun', 0.001, 2)
    # barrel: chamber section, fluted run, muzzle shoulder
    ring([(0.021, -0.235), (0.021, -0.29), (0.0172, -0.3)], 0, BY, 'gunDark', 40)
    fluted(0.0168, 0.0028, 6, -0.7, -0.299, 0, BY, 'gunDark')
    ring([(0.0168, -0.7), (0.0168, -0.765), (0.0125, -0.77), (0.0125, -0.78)], 0, BY, 'gunDark', 40)
    # octagonal handguard, slotted sides and belly (the fluted barrel shows through)
    R8 = 0.03 / math.cos(math.pi / 8)
    hg = front([(R8 * math.cos(math.pi / 8 + k * math.pi / 4), BY + R8 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)], 0.235, -0.3525, 'gunDark', 0.002, 2)
    r8 = 0.026 / math.cos(math.pi / 8)
    cs = [front([(r8 * math.cos(math.pi / 8 + k * math.pi / 4), BY + r8 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)], 0.25, -0.3525, 'gunDark')]
    for z in (-0.29, -0.34, -0.39, -0.44):
        cs.append(side(stadium(z, BY, 0.032, 0.0075), 0.1, 0, 'gunDark')); cs.append(plan(stadium(0, z, 0.0075, 0.032), 0.02, BY - 0.028, 'gunDark'))
    cut_all(hg, cs)
    for z in (-0.25, -0.455):
        for s in (-1, 1): screwhead((s * 0.0302, BY - 0.012, z), (s, 0, 0), 'gun', 0.0024)
    # picatinny rail over receiver and handguard
    rp = [(-0.009, 0), (0.009, 0), (0.009, 0.003), (0.0105, 0.005), (0.0105, 0.0075), (0.0078, 0.0095), (-0.0078, 0.0095), (-0.0105, 0.0075), (-0.0105, 0.005), (-0.009, 0.003)]
    rail = front([(x, 0.039 + y) for x, y in rp], 0.585, -0.1775, 'gunDark', 0.0004, 1)
    cut_all(rail, [B(0.03, 0.006, 0.0052, (0, 0.0485 + 0.002, -0.46 + i * 0.01), 'gun') for i in range(58)])
    # muzzle brake: two big through ports, the bore through the middle
    mb = front([(x, BY + y) for x, y in ((-0.026, -0.012), (-0.02, -0.018), (0.02, -0.018), (0.026, -0.012), (0.026, 0.012), (0.02, 0.018), (-0.02, 0.018), (-0.026, 0.012))], 0.09, -0.82, 'gun', 0.003, 2)
    c = cyl(0.0085, 0.12, (0, 0, 0), M('gun'), 24, 'Z'); xf(c, None, (0, BY, -0.82))
    cut_all(mb, [B(0.07, 0.024, 0.018, (0, BY, -0.838), 'gun'), B(0.07, 0.024, 0.018, (0, BY, -0.806), 'gun'), c])
    # folded bipod: clamp yoke, two legs along the barrel, telescoping lowers, spiked feet
    ring([(0.0168, -0.512), (0.0225, -0.51), (0.0225, -0.49), (0.0168, -0.488)], 0, BY, 'gunDark', 40, cap=False)
    B(0.034, 0.014, 0.022, (0, BY - 0.028, -0.5), 'gunDark', 0.003)
    for s in (-1, 1):
        hexhead((s * 0.017, BY - 0.028, -0.5), (s, 0, 0), 'gun', 0.0034, 0.002)
        a = Vector((s * 0.013, BY - 0.032, -0.505)); b = Vector((s * 0.015, BY - 0.029, -0.64)); c2 = Vector((s * 0.016, BY - 0.028, -0.735))
        spin([(0.0055, 0), (0.0055, (b - a).length)], a, b - a, 'gunDark', 16)
        spin([(0.0042, 0), (0.0042, (c2 - b).length)], b, c2 - b, 'gun', 16)
        spin([(0.0065, 0), (0.0065, 0.008), (0.0, 0.022)], c2, c2 - b, 'gunDark', 16)
    # steel box magazine (node 'mag': the game drops it to reload; rest height y = -0.08)
    PIVOTS['mag'] = (0, -0.08, -0.1)
    B(0.044, 0.106, 0.086, (0, -0.124, -0.1), 'gunDark', 0.003, anim='mag')
    for s in (-1, 1):
        for y in (-0.112, -0.146): B(0.0012, 0.004, 0.068, (s * 0.0222, y, -0.1), 'gunDark', 0.0004, anim='mag')
    B(0.05, 0.01, 0.094, (0, -0.181, -0.1), 'polymer', 0.003, anim='mag')
    # skeleton stock, cheek riser, butt plate, rubber recoil pad, monopod
    st = side([(0.118, 0.032), (0.39, 0.026), (0.392, -0.094), (0.36, -0.094), (0.3, -0.062), (0.2, -0.05), (0.15, -0.05), (0.118, -0.035)], 0.046, 0, 'polymer', 0.006, 3)
    cut_all(st, [side(stadium(0.29, -0.025, 0.11, 0.034, 8), 0.1, 0, 'polymer')])
    B(0.036, 0.022, 0.13, (0, 0.04, 0.245), 'gunDark', 0.004)
    for z in (0.2, 0.29): knurl(0.0062, 0.007, (-0.023, 0.018, z), (-1, 0, 0), 'gun', 14, 0.15)
    B(0.05, 0.124, 0.008, (0, -0.034, 0.395), 'gunDark', 0.002)
    pad = B(0.054, 0.128, 0.024, (0, -0.034, 0.411), 'rubber', 0.006, 3)
    cut_all(pad, [B(0.07, 0.003, 0.006, (0, -0.034 + y, 0.424), 'rubber') for y in (-0.042, -0.014, 0.014, 0.042)])
    B(0.022, 0.012, 0.03, (0, -0.08, 0.33), 'gunDark', 0.002)
    spin([(0.0062, 0), (0.0062, 0.05)], (0, -0.084, 0.33), (0, -1, 0), 'gunDark', 20)
    knurl(0.0105, 0.012, (0, -0.094, 0.33), (0, -1, 0), 'gun', 20, 0.1)
    spin([(0.0095, 0), (0.0095, 0.008), (0.006, 0.012), (0.0, 0.012)], (0, -0.132, 0.33), (0, -1, 0), 'rubber', 20)
    # bolt handle (right)
    d = Vector((1, -0.5, 0.4)).normalized(); p0 = Vector((0.03, 0.01, 0.08))
    spin([(0.0045, 0), (0.0045, 0.03)], p0, d, 'gun', 16); sphere(0.0105, p0 + d * 0.03, M('gun'), 20, 10)
    # the switch: a bolted-on auto-sear block with a bright selector lever
    B(0.016, 0.026, 0.04, (-0.036, -0.01, 0.05), 'orange', 0.003)
    B(0.004, 0.026, 0.008, (-0.046, -0.002, 0.05), 'brass', 0.001, rot=rotx(0.6))
    for z in (0.036, 0.064): screwhead((-0.0441, 0.0, z), (-1, 0, 0), 'brass', 0.0028)
    label('FULL AUTO', (-0.0442, -0.0185, 0.05), 0.0034, 'decalW', (0, 0, 1), (0, 1, 0))
    # scope: objective bell + main tube (one hollow shell), saddle, turrets, power ring, eyepiece, eyecup
    sco = ring([(0.029, -0.27), (0.0335, -0.267), (0.0335, -0.245), (0.0315, -0.24), (0.0245, -0.205), (0.0235, -0.2), (0.0235, 0.02),
                (0.0215, 0.02), (0.0215, -0.2), (0.0275, -0.238), (0.0275, -0.27)], 0, SH, 'gunDark', 48, loop=True)
    ring([(0.0215, -0.1), (0.027, -0.098), (0.027, -0.062), (0.0215, -0.06)], 0, SH, 'gunDark', 48, loop=True)
    for d2, r, h in (((0, 1, 0), 0.0115, 0.015), ((1, 0, 0), 0.011, 0.012), ((-1, 0, 0), 0.0125, 0.011)):
        dv = Vector(d2); base = Vector((0, SH, -0.08)) + dv * 0.0265
        spin([(r * 0.8, 0), (r * 0.8, 0.005), (0, 0.005)], base, dv, 'gunDark', 24)
        knurl(r, h, base + dv * 0.005, dv, 'gunDark', 24, 0.07)
        cyl(r * 0.75, 0.0016, (0, 0, 0), M('gun'), 24, 'Z'); xf(last(), aim(dv), base + dv * (0.005 + h))
    knurl_ring(0.027, 0.0216, 0.014, (0, SH, 0.02), (0, 0, 1), 'gunDark', 36, 0.05)
    B(0.004, 0.012, 0.006, (-0.026, SH + 0.006, 0.027), 'gunDark', 0.001)
    ring([(0.0222, 0.034), (0.0265, 0.034), (0.0265, 0.07), (0.0255, 0.075), (0.0222, 0.075)], 0, SH, 'gunDark', 48, loop=True)
    knurl_ring(0.0276, 0.026, 0.01, (0, SH, 0.052), (0, 0, 1), 'gunDark', 36, 0.05)
    ring([(0.0225, 0.075), (0.027, 0.075), (0.0278, 0.08), (0.0262, 0.087), (0.0225, 0.087)], 0, SH, 'rubber', 48, loop=True)
    label('5-25x56', (-0.0236, SH + 0.004, -0.038), 0.0048, 'decalW', (0, 0, 1), (0, 1, 0), sco)
    # rings and mounts on the rail
    for z in (-0.145, -0.015):
        ring([(0.0234, z - 0.007), (0.0275, z - 0.006), (0.0275, z + 0.006), (0.0234, z + 0.007)], 0, SH, 'gun', 48, loop=True)
        B(0.014, 0.046, 0.012, (0, 0.079, z), 'gun', 0.002)
        B(0.03, 0.012, 0.016, (0, 0.054, z), 'gun', 0.002)
        hexhead((0.015, 0.054, z), (1, 0, 0), 'gunDark', 0.004, 0.003)
        for s in (-1, 1):
            for dz in (-0.0035, 0.0035): screwhead((s * 0.0276, SH + 0.006, z + dz), (s, 0.4, 0), 'gunDark', 0.0018)

def tide():
    """Tidecaller: a harbour-salvage coil gun. Riveted pressure housing with a valve wheel and a pressure gauge, five
    wound copper coil packs around the glowing sea-glass core (node 'core', it pulses), a three-rail cage to a brass
    muzzle crown, rubber-wrapped fore rail, notch sight and a glowing front bead."""
    CY, SH = 0.012, 0.07
    hou = ring([(0.0, -0.172), (0.036, -0.172), (0.042, -0.166), (0.042, 0.085), (0.04, 0.1), (0.032, 0.118), (0.018, 0.128), (0.0, 0.131)], 0, CY, 'gunDark', 48)
    for z, r in ((-0.162, 0.0455), (0.072, 0.0455)):
        ring([(0.042, z - 0.008), (r, z - 0.007), (r, z + 0.007), (0.042, z + 0.008)], 0, CY, 'brass', 48, cap=False)
        radial(10, r, z, 0, CY, lambda p, d: rivet(p, d, 'brass', 0.0024), a0=0.31)
    label('TIDECALLER', (-0.042, CY + 0.012, -0.045), 0.0085, 'decalW', (0, 0, 1), (0, 1, 0), hou)
    label('MK II  HARBOUR SALVAGE', (-0.042, CY + 0.0, -0.045), 0.0042, 'decalW', (0, 0, 1), (0, 1, 0), hou)
    # valve wheel (left) and a pressure gauge on the upper left, tilted back toward the shooter
    spin([(0.004, 0), (0.004, 0.01)], (-0.04, CY - 0.016, -0.05), (-1, 0, 0), 'brass', 12)
    torus(0.013, 0.0022, (0, 0, 0), M('brass'), 'X', 32, 8); xf(last(), None, (-0.052, CY - 0.016, -0.05))
    cyl(0.0042, 0.008, (0, 0, 0), M('brass'), 16, 'X'); xf(last(), None, (-0.052, CY - 0.016, -0.05))
    for k in range(5):
        a = k * 2 * math.pi / 5; d = Vector((0, math.cos(a), math.sin(a)))
        spin([(0.0016, 0), (0.0016, 0.011)], Vector((-0.052, CY - 0.016, -0.05)) + d * 0.003, d, 'brass', 8)
    gd = Vector((-0.55, 0.62, 0.56)).normalized(); gp = Vector((0, CY, 0.0)) + Vector((-0.707, 0.707, 0)) * 0.04
    spin([(0.0042, 0), (0.0042, 0.012)], gp, gd, 'brass', 16)
    gt = gp + gd * 0.012; Rg = aim(gd); gu, gv = Rg @ Vector((1, 0, 0)), Rg @ Vector((0, 1, 0))
    spin([(0.0145, 0), (0.0145, 0.008), (0.0128, 0.0095), (0.0122, 0.0095), (0.0122, 0.006), (0.0, 0.006)], gt, gd, 'brass', 32)
    spin([(0.0122, 0), (0.0122, 0.0002), (0.0, 0.0002)], gt + gd * 0.006, gd, 'decalW', 32)
    for k in range(9):
        a = math.radians(225 - k * 33.75); dd = gu * math.cos(a) + gv * math.sin(a)
        o = B(0.0009, 0.0028, 0.0004, (0, 0, 0), 'gunDark'); xf(o, Matrix((gu, gv, gd)).transposed() @ rotz(a - math.pi / 2), gt + gd * 0.0064 + dd * 0.0095)
    o = B(0.0011, 0.0095, 0.0005, (0, 0.0035, 0), 'orange'); xf(o, Matrix((gu, gv, gd)).transposed() @ rotz(-0.5), gt + gd * 0.0068)
    spin([(0.0016, 0), (0.0016, 0.0012), (0.0, 0.0012)], gt + gd * 0.0066, gd, 'gun', 12)
    label('BAR', gt + gd * 0.0063 - gv * 0.005, 0.0028, 'gunDark', gu, gv)
    tube([(-0.034, CY + 0.026, 0.004), (-0.04, CY + 0.026, -0.04), (-0.043, CY + 0.018, -0.1), (-0.043, CY + 0.012, -0.15), (-0.034, CY + 0.012, -0.178)], 0.0026, M('copper'), res=10, ring=8)
    # trigger housing, pistol grip, guard, trigger
    B(0.03, 0.03, 0.12, (0, -0.035, 0.04), 'gunDark', 0.003)
    grip = [(0.028, -0.048), (0.084, -0.046), (0.09, -0.064), (0.1, -0.1), (0.11, -0.138), (0.112, -0.15), (0.104, -0.158),
            (0.074, -0.16), (0.068, -0.152), (0.064, -0.14), (0.056, -0.132), (0.054, -0.123), (0.05, -0.115), (0.046, -0.1),
            (0.043, -0.091), (0.038, -0.08), (0.032, -0.065)]
    side(grip, 0.031, 0, 'polymer', 0.006, 3)
    tube([(0, -0.05, -0.012), (0, -0.074, -0.01), (0, -0.082, 0.008), (0, -0.078, 0.028), (0, -0.07, 0.04)], 0.003, M('gunDark'), res=10, ring=10)
    side([(0.006, -0.05), (0.012, -0.05), (0.014, -0.06), (0.01, -0.071), (0.004, -0.076), (0.006, -0.066), (0.008, -0.058)], 0.007, 0, 'gun', 0.001, 2)
    # stock with a brass butt plate
    side([(0.09, 0.03), (0.32, 0.014), (0.33, 0.002), (0.33, -0.07), (0.31, -0.076), (0.2, -0.052), (0.12, -0.047), (0.09, -0.032)], 0.044, 0, 'polymer', 0.006, 3)
    B(0.046, 0.078, 0.006, (0, -0.031, 0.333), 'brass', 0.002)
    for y in (-0.06, -0.002): screwhead((0, CY - 0.043 + y + 0.031 + 0.0, 0.3365), (0, 0, 1), 'brass', 0.0022)
    # the core: sea-glass tube from the housing to the crown (node 'core', it pulses)
    PIVOTS['core'] = (0, CY, -0.37)
    ring([(0.021, -0.16), (0.022, -0.165), (0.022, -0.58), (0.021, -0.585)], 0, CY, 'tideGlow', 32, anim='core')
    # five wound coil packs between steel flanges
    for i in range(5):
        zc = -0.205 - i * 0.048
        K.helix((0, CY), 0.0305, zc - 0.017, zc + 0.017, 6.5, 0.0027, M('copper'))
        ring([(0.0275, zc - 0.018), (0.0275, zc + 0.018)], 0, CY, 'gunDark', 32, cap=False)
        for dz in (-0.0205, 0.0205): disc(0.0445, 0.0235, 0.003, (0, CY, zc + dz), (0, 0, 1), 'gunDark', 40)
    # three-rail cage (two above, one below), spacer rings, brass muzzle crown with bolts, front bead
    for a in (math.radians(30), math.radians(150), math.radians(270)):
        B(0.009, 0.009, 0.43, (math.cos(a) * 0.0485, CY + math.sin(a) * 0.0485, -0.385), 'gun', 0.002, rot=rotz(a))
    for z in (-0.47, -0.535): disc(0.053, 0.024, 0.006, (0, CY, z), (0, 0, 1), 'brass', 48)
    ring([(0.024, -0.584), (0.052, -0.584), (0.054, -0.588), (0.054, -0.612), (0.05, -0.62), (0.026, -0.62), (0.024, -0.616)], 0, CY, 'brass', 48, loop=True)
    radial(6, 0.04, -0.6215, 0, CY, lambda p, d: hexhead(p, (0, 0, -1), 'gunDark', 0.0034, 0.0025), a0=0.52)
    B(0.004, 0.012, 0.005, (0, CY + 0.06, -0.6), 'gunDark', 0.001)
    sphere(0.004, (0, SH, -0.6), M('tideGlow'), 14, 8)
    # rubber-wrapped fore rail for the left hand
    fr = [(0.0105, 0.0)]
    for k in range(7): t = 0.006 + k * 0.016; fr += [(0.0105, t), (0.0098, t + 0.004), (0.0098, t + 0.01), (0.0105, t + 0.014)]
    fr += [(0.0105, 0.12)]
    spin(fr, (0, CY - 0.0485, -0.24), (0, 0, -1), 'rubber', 24, cap=True)
    # rear notch sight
    B(0.03, 0.012, 0.02, (0, CY + 0.047, 0.05), 'gunDark', 0.002)
    for s2 in (-1, 1): B(0.006, 0.02, 0.008, (s2 * 0.0095, SH - 0.004, 0.05), 'gunDark', 0.001)

def ray():
    """Arc Caster (Nova-9): a white ceramic shell with panel grooves over a dark frame, recessed glowing vents, a glass
    plasma cell on top with a coiled filament (node 'core', it pulses), a finned emitter with three curved chrome prongs
    round a glowing tip and its halo, swept fins, a holo-ring sight."""
    SH = 0.074
    sh = side([(0.03, -0.013), (0.03, 0.016), (0.016, 0.027), (-0.12, 0.027), (-0.158, 0.019), (-0.172, 0.006), (-0.172, -0.013)], 0.044, 0, 'ceramic', 0.009, 4)
    cs = [B(0.06, 0.08, 0.0014, (0, 0.01, z), 'ceramic') for z in (-0.052, -0.128)]
    for s2 in (-1, 1):
        cs.append(B(0.006, 0.0014, 0.13, (s2 * 0.022, -0.004, -0.09), 'ceramic'))
        for i in range(4): cs.append(B(0.008, 0.017, 0.0075, (s2 * 0.022, 0.008, -0.02 - i * 0.0135), 'ceramic'))
    cut_all(sh, cs)
    for s2 in (-1, 1):
        for i in range(4): B(0.002, 0.016, 0.0065, (s2 * 0.0195, 0.008, -0.02 - i * 0.0135), 'rayGlow')
    label('NOVA-9', (-0.0222, 0.016, -0.1), 0.0075, 'rubber', (0, 0, 1), (0, 1, 0))
    label('ARC CASTER', (-0.0222, -0.0085, -0.1), 0.0034, 'rubber', (0, 0, 1), (0, 1, 0))
    B(0.036, 0.026, 0.19, (0, -0.026, -0.065), 'gunDark', 0.004, 2)
    B(0.047, 0.042, 0.03, (0, 0.004, 0.036), 'gunDark', 0.011, 4)
    for s2 in (-1, 1): screwhead((s2 * 0.0234, 0.004, 0.036), (s2, 0, 0), 'chromeV', 0.003)
    # plasma cell: glass tube, coiled filament inside, chrome end caps, a cradle
    PIVOTS['core'] = (0, 0.04, -0.05)
    ring([(0.013, -0.1), (0.013, 0.0)], 0, 0.04, 'rayCell', 32, cap=False)
    ring([(0.0035, -0.098), (0.0035, -0.002)], 0, 0.04, 'rayGlow', 12, anim='core')
    K.helix((0, 0.04), 0.0075, -0.094, -0.006, 9, 0.0007, M('rayGlow')); last()['anim'] = 'core'
    for z, dz in ((-0.1, -1), (0.0, 1)):
        ring([(0.0, z - dz * 0.004), (0.0165, z - dz * 0.004), (0.0165, z + dz * 0.006), (0.012, z + dz * 0.009), (0.0, z + dz * 0.009)], 0, 0.04, 'chromeV', 32)
        radial(4, 0.0165, z + dz * 0.001, 0, 0.04, lambda p, d: hexhead(p, d, 'gunDark', 0.0018, 0.0012), a0=math.pi / 4)
    B(0.014, 0.008, 0.096, (0, 0.03, -0.05), 'gunDark', 0.002)
    # emitter: finned barrel, rings, curved prongs, glowing tip and its halo
    ring([(0.0, -0.15), (0.0185, -0.15), (0.0185, -0.158), (0.016, -0.162), (0.014, -0.245), (0.0, -0.245)], 0, 0, 'gunDark', 32)
    for z in (-0.163, -0.168): disc(0.021, 0.015, 0.0018, (0, 0, z), (0, 0, 1), 'gunDark', 32)
    for i, mk in enumerate(('chromeV', 'rayGlow', 'chromeV')):
        torus(0.024 - i * 0.002, 0.0045, (0, 0, -0.178 - i * 0.022), M(mk), 'Z', 32, 10)
    for a in (math.pi / 2, math.pi / 2 + 2.094, math.pi / 2 + 4.189):
        c, s2 = math.cos(a), math.sin(a)
        tube([(c * 0.014, s2 * 0.014, -0.232), (c * 0.022, s2 * 0.022, -0.245), (c * 0.019, s2 * 0.019, -0.262), (c * 0.011, s2 * 0.011, -0.274)], 0.0026, M('chromeV'), res=12, ring=10)
    sphere(0.009, (0, 0, -0.252), M('rayGlow'), 20, 12)
    sphere(0.02, (0, 0, -0.252), M('rayBloom'), 20, 12)
    for s2 in (-1, 1):
        o = side([(-0.13, 0.0), (-0.162, 0.0), (-0.178, 0.024), (-0.158, 0.024)], 0.003, 0, 'ceramic', 0.001, 2)
        xf(o, rotz(-s2 * 0.32), (s2 * 0.019, 0.006, 0))
    # grip with a glowing inlay, guard, trigger
    grip = [(-0.022, -0.038), (0.03, -0.038), (0.034, -0.05), (0.042, -0.08), (0.05, -0.112), (0.052, -0.125), (0.044, -0.132),
            (0.014, -0.134), (0.01, -0.126), (0.006, -0.115), (-0.001, -0.108), (-0.003, -0.1), (-0.007, -0.093), (-0.011, -0.08),
            (-0.014, -0.071), (-0.018, -0.06), (-0.021, -0.048)]
    side(grip, 0.031, 0, 'polymer', 0.007, 3)
    tube([(0, -0.0365, -0.03), (0.0, -0.0375, -0.042), (0.0, -0.054, -0.044)][:0] + [(0, -0.037, -0.05), (0, -0.056, -0.048), (0, -0.062, -0.03), (0, -0.058, -0.012), (0, -0.05, -0.016)], 0.0028, M('gunDark'), res=10, ring=10)
    side([(-0.035, -0.038), (-0.029, -0.038), (-0.027, -0.047), (-0.031, -0.057), (-0.037, -0.061), (-0.035, -0.052), (-0.033, -0.045)], 0.006, 0, 'chromeV', 0.001, 2)
    tube([(0, -0.046, 0.034), (0, -0.08, 0.043), (0, -0.112, 0.052)], 0.0014, M('rayGlow'), res=6, ring=6)
    # holo-ring sight on a chrome post
    B(0.006, 0.016, 0.006, (0, SH - 0.015, -0.005), 'chromeV', 0.002)
    torus(0.008, 0.0012, (0, SH, -0.005), M('rayGlow'), 'Z', 32, 8)

def hornet():
    """Hornet add-ons for the modelled sidearm (the game puts them on pistol.glb): an extended magazine with witness
    holes onto brass and a yellow band, a ported compensator past the muzzle, and the fire-selector switch."""
    n0, c0 = len(K.PARTS), len(K.CUTTERS)                   # magazine, built in its own frame (pivot, tilted 0.26)
    body = B(0.025, 0.07, 0.03, (0, -0.03, 0), 'polymer', 0.003, 2)
    cs = [cyl(0.0019, 0.008, (0, 0, 0), M('polymer'), 12, 'X') for _ in range(3)]
    for c, y in zip(cs, (-0.034, -0.045, -0.056)): xf(c, None, (-0.0125, y, 0.006))
    cs += [B(0.03, 0.0016, 0.032, (0, y, 0), 'polymer') for y in (-0.006, -0.01)]
    cut_all(body, cs)
    B(0.019, 0.066, 0.02, (0, -0.032, 0.003), 'brass', 0.002)
    B(0.0258, 0.012, 0.0305, (0, -0.02, 0), 'hornetBand', 0.001)
    label('HORNET', (-0.0131, -0.02, 0.0), 0.0052, 'gunDark', (0, 0, 1), (0, 1, 0))
    B(0.03, 0.009, 0.036, (0, -0.068, 0.001), 'gunDark', 0.003, 2)
    B(0.03, 0.006, 0.006, (0, -0.0655, -0.019), 'gunDark', 0.002)
    for z in (-0.008, 0.01): screwhead((0, -0.0726, z), (0, -1, 0), 'gun', 0.0018)
    group_xf(n0, c0, rotx(0.26), (0, -0.118, 0.032))
    n0, c0 = len(K.PARTS), len(K.CUTTERS)                   # compensator, its own frame
    cp = front([(-0.015, -0.011), (-0.011, -0.014), (0.011, -0.014), (0.015, -0.011), (0.015, 0.01), (0.011, 0.014), (-0.011, 0.014), (-0.015, 0.01)], 0.034, 0, 'gunDark', 0.002, 2)
    c = cyl(0.0045, 0.05, (0, 0, 0), M('gunDark'), 20, 'Z')
    cs = [c] + [B(0.012, 0.012, 0.006, (0, 0.012, z), 'gunDark') for z in (-0.008, 0.004)] + [B(0.04, 0.005, 0.0035, (0, 0.002, z), 'gunDark') for z in (-0.012, -0.003, 0.006)]
    cut_all(cp, cs)
    B(0.0305, 0.006, 0.026, (0, -0.0105, 0.002), 'hornetBand', 0.001)
    for s2 in (-1, 1): screwhead((s2 * 0.0151, -0.004, 0.011), (s2, 0, 0), 'gun', 0.0016)
    group_xf(n0, c0, None, (0, 0.002, -0.214))
    ring([(0.0066, -0.18), (0.0066, -0.2), (0.0046, -0.2), (0.0046, -0.18)], 0, 0, 'gunDark', 24, loop=True)   # threaded barrel between slide and compensator
    for i in range(5): disc(0.0071, 0.006, 0.0012, (0, 0, -0.1862 - i * 0.0024), (0, 0, 1), 'gun', 24)
    B(0.004, 0.006, 0.014, (0.0155, 0.012, 0.012), 'hornetBand', 0.001, rot=rotx(-0.3))   # selector
    cyl(0.0036, 0.002, (0, 0, 0), M('gun'), 16, 'X'); xf(last(), None, (0.0146, 0.012, 0.012))
    label('A', (0.0146, 0.0175, 0.019), 0.003, 'decalW', (0, 0, -1), (0, 1, 0))

def spud():
    """Spudbuster: a giant spud hollowed into a cannon. Lumpy skin with eyes and sprouts (one is the front sight), a
    peeled lip round a PVC barrel with a coupling, hose clamp, wrinkled duct tape, a PVC cleanout cap at the breech,
    a coat-hanger rear sight, a BBQ igniter trigger wired to a spark gap (node 'glow'), a spud loaded (node 'spud')."""
    SH = 0.15
    body = lumpy((0.112, 0.093, 0.272), (0, 0.015, -0.25), 'spudSkin', 4, 0.07, 0.0)
    lumpy((0.07, 0.066, 0.095), (0.016, -0.03, -0.06), 'spudSkin', 3, 0.09, 3.1)
    eyes = [(0.11, 0.04, -0.2), (-0.11, 0.0, -0.32), (0.08, 0.08, -0.4), (-0.07, 0.09, -0.12), (0.1, -0.06, -0.1), (-0.1, -0.06, -0.42), (0.02, 0.105, -0.28), (-0.04, -0.07, -0.25), (0.06, 0.06, -0.06)]
    ctr = Vector((0, 0.015, -0.25))
    for p in eyes:
        q, n = surf(body, p, ctr)
        o = sphere(0.009, (0, 0, 0), M('spudEye'), 12, 6, scale=(1, 1, 0.35)); xf(o, aim(n), q - n * 0.0015)
    for p, bend in (((-0.07, 0.1, -0.12), (-0.3, 0.4)), ((0.11, 0.05, -0.2), (0.6, 0.2)), ((0.08, 0.08, -0.4), (0.2, -0.5))):
        q, n = surf(body, p, ctr); t = Vector((bend[0], 0, bend[1]))
        tube([q - n * 0.002, q + n * 0.02, q + n * 0.038 + t * 0.012, q + n * 0.05 + t * 0.03], 0.0032, M('spudSprout'), res=8, ring=8)
        sphere(0.0045, q + n * 0.05 + t * 0.03, M('spudSprout'), 10, 6)
    q, n = surf(body, (0, 0.11, -0.46), ctr)                # the front sight: a sprout standing straight up
    tube([q - Vector((0, 0.004, 0)), Vector((0, (q.y + SH) / 2, -0.46)), Vector((0, SH - 0.004, -0.46))], 0.0034, M('spudSprout'), res=6, ring=8)
    sphere(0.0048, (0, SH - 0.002, -0.46), M('spudSprout'), 10, 6)
    # peeled lip, PVC barrel, coupling, hose clamp, tape
    ring([(0.024, -0.5), (0.046, -0.497), (0.06, -0.485), (0.064, -0.47), (0.024, -0.47)], 0, 0.02, 'spudFlesh', 40)
    pipe = ring([(0.0245, -0.45), (0.0245, -0.66)], 0, 0.02, 'pvc', 40, cap=False)
    bore(0.0212, -0.45, -0.66, 0, 0.02)
    ring([(0.0212, -0.66), (0.0245, -0.66)], 0, 0.02, 'pvc', 40, cap=False, inward=False)
    ring([(0.0212, -0.66), (0.0245, -0.66)], 0, 0.02, 'pvc', 40, cap=False, inward=True)
    ring([(0.0245, -0.596), (0.0282, -0.594), (0.0282, -0.632), (0.0245, -0.634)], 0, 0.02, 'pvc', 40, cap=False)
    label('SCH 40 PVC  1-1/2"  NSF', (-0.0245, 0.02, -0.545), 0.0042, 'rubber', (0, 0, 1), (0, 1, 0), pipe)
    ring([(0.0245, -0.574), (0.0256, -0.573), (0.0256, -0.565), (0.0245, -0.564)], 0, 0.02, 'gun', 40, cap=False)
    B(0.007, 0.006, 0.012, (0.027, 0.02, -0.569), 'gun', 0.001); spin([(0.0022, 0), (0.0022, 0.012)], (0.03, 0.02, -0.576), (0, 0, 1), 'gun', 6)
    from mathutils import noise
    for z0, z1, r in ((-0.512, -0.538, 0.026), (0.008, 0.03, 0.034)):
        t = ring([(r, z0), (r + 0.0012, z0 + 0.002), (r + 0.0012, z1 - 0.002), (r, z1)], 0, 0.02 if z0 < 0 else -0.012, 'tape', 48, cap=False)
        for v in t.data.vertices:
            k = 1 + 0.06 * noise.noise(Vector((v.co.x * 90, v.co.y * 90, v.co.z * 40)))
            cy0 = 0.02 if z0 < 0 else -0.012; v.co.x *= k; v.co.y = cy0 + (v.co.y - cy0) * k
    side([(-0.53, 0.02 - 0.027), (-0.522, 0.02 - 0.027), (-0.516, -0.03), (-0.524, -0.034)], 0.012, 0.004, 'tape', 0.0005, 1)
    # breech: PVC cleanout cap with a square nub
    ring([(0.0, -0.02), (0.033, -0.02), (0.034, 0.03), (0.032, 0.04), (0.026, 0.046), (0.0, 0.047)], 0, -0.012, 'pvc', 40)
    B(0.018, 0.018, 0.008, (0, -0.012, 0.05), 'pvc', 0.002)
    # coat-hanger rear sight taped to the cap
    tube([(0.012, -0.012, 0.03), (0.012, 0.04, 0.034), (0.012, 0.12, 0.05), (0.008, SH + 0.006, 0.06), (0.003, SH - 0.004, 0.06), (-0.003, SH - 0.004, 0.06), (-0.008, SH + 0.006, 0.06), (-0.012, 0.12, 0.05), (-0.012, 0.04, 0.034), (-0.012, -0.012, 0.03)], 0.0016, M('gun'), smooth=False, ring=8)
    ring([(0.0345, 0.024), (0.0355, 0.025), (0.0355, 0.036), (0.0345, 0.037)], 0, -0.012, 'tape', 40, cap=False)
    # mount plate screwed into the spud, grip, BBQ igniter as the trigger, wires to a spark gap
    B(0.032, 0.008, 0.09, (0, -0.074, 0.03), 'gunDark', 0.002)
    for z in (-0.006, 0.066): screwhead((0, -0.0782, z), (0, -1, 0), 'gun', 0.0028)
    grip = [(0.022, -0.078), (0.082, -0.076), (0.088, -0.094), (0.098, -0.13), (0.108, -0.168), (0.11, -0.18), (0.102, -0.188),
            (0.072, -0.19), (0.066, -0.182), (0.062, -0.17), (0.054, -0.162), (0.052, -0.153), (0.048, -0.145), (0.044, -0.13),
            (0.041, -0.121), (0.036, -0.11), (0.03, -0.095)]
    side(grip, 0.031, 0, 'polymer', 0.006, 3)
    spin([(0.0115, 0), (0.0115, 0.034), (0.009, 0.038), (0.0, 0.038)], (0, -0.096, -0.03), (0, 0, 1), 'orange', 24)
    spin([(0.0075, 0), (0.0075, 0.012), (0.006, 0.014), (0.0, 0.014)], (0, -0.096, 0.006), (0, 0, 1), 'rubber', 20)
    B(0.012, 0.018, 0.01, (0, -0.084, -0.012), 'gunDark', 0.002)
    for mk, dx in (('orange', 0.004), ('rubber', -0.004)):
        tube([(dx, -0.1, -0.03), (0.01 + dx, -0.108, -0.045), (0.024 + dx, -0.094, -0.035), (0.028 + dx * 0.5, -0.078, -0.012), (0.03 + dx * 0.4, -0.07, 0.0)], 0.0018, M(mk), res=10, ring=8)
    for z in (-0.006, 0.006): hexhead((0.03, -0.068, z), (0.3, -1, 0), 'brass', 0.0024, 0.003)
    PIVOTS['glow'] = (0.03, -0.075, 0.0)
    sphere(0.0045, (0.031, -0.074, 0.0), M('sparkGlow'), 12, 8, anim='glow')
    # a spud loaded in the muzzle
    PIVOTS['spud'] = (0, 0.02, -0.64)
    lumpy((0.05, 0.036, 0.038), (0, 0.02, -0.64), 'potato', 3, 0.08, 7.7, anim='spud')

def siren():
    """Siren Can: a ribbed tin can with rolled rims and a paper label, a wind-up key, a brass horn with a grille, a red
    beacon lamp (node 'lamp') in a wire cage taped to the side. The crate shows three; the throw uses one."""
    def vring(prof, mat, seg=40, cap=True, x=0.0, z=0.0, inward=False):
        o = spin(prof, (x, 0, z), (0, 1, 0), mat, seg, cap=cap)
        if inward:
            p = o.data.polygons[0]; c = Vector(p.center)
            if p.normal.dot(Vector((c.x - x, 0, c.z - z))) > 0: o.data.flip_normals()
        return o
    prof = [(0.0, -0.055), (0.043, -0.055)]
    for y in (-0.03, -0.0, 0.03): prof += [(0.045, y - 0.012), (0.0438, y - 0.006), (0.045, y)]
    prof += [(0.045, 0.05), (0.043, 0.055), (0.0, 0.055)]
    can = vring(prof, 'tin', 48)
    for y in (-0.054, 0.054): torus(0.0445, 0.0025, (0, 0, 0), M('tin'), 'F', 48, 8); xf(last(), None, (0, y, 0))
    lab = vring([(0.0453, -0.024), (0.0453, 0.022)], 'decalY', 48, cap=False)
    label('SIREN', (0, 0.006, -0.0455), 0.012, 'rubber', (1, 0, 0), (0, 1, 0), lab)
    label('LOUD  *  MAKES THEM COME', (0, -0.01, -0.0455), 0.0042, 'rubber', (1, 0, 0), (0, 1, 0), lab)
    for y in (0.018, -0.02): vring([(0.0456, y), (0.0456, y + 0.0025)], 'orange', 48, cap=False)
    vring([(0.012, 0.054), (0.012, 0.07), (0.016, 0.08), (0.028, 0.1), (0.04, 0.118), (0.043, 0.124)], 'hornM', 40, cap=False)
    torus(0.0425, 0.002, (0, 0, 0), M('hornM'), 'F', 40, 8); xf(last(), None, (0, 0.124, 0))
    for k in range(6):
        a = k * math.pi / 6; B(0.07, 0.0015, 0.0015, (0, 0.121, 0), 'gunDark', rot=roty(a))
    vring([(0.0, 0.1), (0.008, 0.1), (0.008, 0.106), (0.0, 0.11)], 'gunDark', 16)
    # wind-up key on the back
    spin([(0.003, 0), (0.003, 0.012)], (0, -0.01, 0.044), (0, 0, 1), 'gun', 10)
    B(0.03, 0.012, 0.003, (0, -0.01, 0.057), 'gun', 0.004)
    for s2 in (-1, 1): sphere(0.006, (s2 * 0.013, -0.01, 0.057), M('gun'), 12, 6, scale=(1, 0.8, 0.35))
    # beacon lamp in a wire cage, taped on
    B(0.008, 0.03, 0.022, (0.047, 0.012, 0), 'gunDark', 0.002)
    spin([(0.011, 0), (0.011, 0.006)], (0.05, 0.012, 0), (1, 0, 0), 'gun', 20)
    PIVOTS['lamp'] = (0.062, 0.012, 0)
    sphere(0.011, (0.056, 0.012, 0), M('sirenLamp'), 20, 10, scale=(1.0, 1.0, 1.0), anim='lamp')
    for k in range(4):
        a = k * math.pi / 4; c, s2 = math.cos(a), math.sin(a)
        tube([(0.056, 0.012 + c * 0.012, s2 * 0.012), (0.0675, 0.012 + c * 0.006, s2 * 0.006), (0.07, 0.012, 0)], 0.0008, M('gun'), res=6, ring=6)
    vring([(0.0458, 0.004), (0.0458, 0.02)], 'tape', 48, cap=False)

def knife():
    """Combat knife, laid out like the procedural one the melee poses were tuned on: a moulded grip along z with finger
    grooves and a lanyard pommel, a crossguard at the front, the blade at a right angle off the guard (it shows past
    the fist as a slashing blade): flat-ground, clip point, spine teeth, an etched mark."""
    hd = side([(-0.055, 0.012), (0.05, 0.012), (0.056, 0.008), (0.056, -0.009), (0.05, -0.013), (0.034, -0.015), (0.027, -0.011),
               (0.019, -0.015), (0.011, -0.011), (0.003, -0.015), (-0.005, -0.011), (-0.013, -0.015), (-0.021, -0.011), (-0.029, -0.015),
               (-0.045, -0.014), (-0.055, -0.01)], 0.022, 0, 'rubber', 0.007, 3)
    for z in (-0.03, 0.0, 0.03): B(0.0225, 0.0016, 0.004, (0, 0.006, z), 'gunDark', 0.0005)
    pm = spin([(0.012, 0), (0.0125, 0.004), (0.011, 0.012), (0.0, 0.013)], (0, 0, 0.054), (0, 0, 1), 'gunDark', 24)
    c = cyl(0.0032, 0.04, (0, 0, 0), M('gunDark'), 12, 'X'); xf(c, None, (0, 0, 0.061)); cut(pm, c)
    front([(-0.025, -0.004), (-0.02, -0.006), (0.02, -0.006), (0.025, -0.004), (0.026, 0.003), (0.022, 0.006), (-0.022, 0.006), (-0.026, 0.003)], 0.01, -0.06, 'gunDark', 0.002, 2)
    bl = side([(-0.0645, 0.008), (-0.0335, 0.008), (-0.0335, -0.1), (-0.038, -0.148), (-0.048, -0.172), (-0.058, -0.184), (-0.06, -0.17),
               (-0.068, -0.15), (-0.0665, -0.11), (-0.0655, 0.0)], 0.0042, 0, 'blade', 0.0003, 1)
    for v in bl.data.vertices:   # flat grind: thin toward the edge (z near -0.034) and the clip
        t = max(0.0, min(1.0, (v.co.z + 0.06) / 0.026)) if v.co.y < -0.004 else 0.0
        tip = max(0.0, min(1.0, (-0.15 - v.co.y) / 0.03))
        v.co.x *= 1 - 0.88 * max(t ** 1.5, tip * 0.8)
    cut_all(bl, [B(0.02, 0.004, 0.006, (0, -0.012 - k * 0.0065, -0.0665), 'blade', rot=rotx(0.6)) for k in range(6)])
    label('BEACON  DFX-7', (-0.0012, -0.06, -0.052), 0.0038, 'gunDark', (0, -1, 0), (0, 0, -1))

def nade():
    """Frag grenade: an egg-shaped olive body with a weld seam, yellow HE band and stencil, threaded fuze, curved spoon,
    pin and pull ring. The same model is thrown."""
    prof = [(0.0, -0.035)]
    for k in range(1, 16):
        a = -math.pi / 2 + math.pi * k / 16; r = 0.034 * math.cos(a) * (1 - 0.1 * max(0.0, math.sin(a))); prof.append((r, 0.034 * math.sin(a) * (1.0 + 0.02 * math.sin(a))))
    prof += [(0.012, 0.032), (0.0, 0.032)]
    body = spin(prof, (0, 0, 0), (0, 1, 0), 'rocketTube', 40)
    torus(0.0342, 0.0011, (0, 0, 0), M('rocketTube'), 'F', 48, 6)
    spin([(0.0343, 0), (0.0343, 0.005)], (0, 0.006, 0), (0, 1, 0), 'decalY', 40, cap=False)
    label('M-34 FRAG', (0, -0.012, -0.034), 0.0048, 'decalY', (1, 0, 0), (0, 1, 0), body)
    spin([(0.0135, 0), (0.0135, 0.004), (0.0125, 0.0045), (0.0125, 0.008), (0.0135, 0.0085), (0.0135, 0.012), (0.011, 0.013), (0.011, 0.02), (0.008, 0.023), (0.0, 0.023)], (0, 0.029, 0), (0, 1, 0), 'gunDark', 24)
    outer = [(0.0376 * math.cos(math.radians(a)), 0.0376 * math.sin(math.radians(a))) for a in range(72, 6, -6)]
    inner = [(0.0358 * math.cos(math.radians(a)), 0.0358 * math.sin(math.radians(a))) for a in range(72, 6, -6)]
    sp = [(-0.006, 0.0525), (0.009, 0.0525), (0.0135, 0.048)] + outer + inner[::-1] + [(0.0118, 0.0462), (0.0085, 0.0505), (-0.006, 0.0505)]
    front(sp, 0.011, 0, 'gunDark', 0.0004, 1)
    spin([(0.0016, 0), (0.0016, 0.03)], (-0.004, 0.046, -0.015), (0, 0, 1), 'gun', 10)
    torus(0.0095, 0.0016, (0, 0, 0), M('gun'), 'X', 28, 8); xf(last(), None, (-0.004, 0.046, 0.024))
    torus(0.004, 0.0009, (0, 0, 0), M('gun'), 'X', 16, 6); xf(last(), None, (-0.004, 0.046, 0.0155))

def loft(secs, mat, n=28, p=3.2, axis='Y', anim='', cx=0.0):
    """hand-shaped solid (grips, stocks): a rounded-box section at each station. axis Y: (y, z front, z back, half width);
    axis Z: (z, y bottom, y top, half width). p: 2 = ellipse, higher = squarer"""
    bm = bmesh.new(); rings = []
    for t, a, b, w in secs:
        r = []
        for i in range(n):
            q = 2 * math.pi * i / n; c, d = math.cos(q), math.sin(q)
            x = cx + w * math.copysign(abs(c) ** (2 / p), c); v = (a + b) / 2 + (b - a) / 2 * math.copysign(abs(d) ** (2 / p), d)
            r.append(bm.verts.new((x, t, v) if axis == 'Y' else (x, v, t)))
        rings.append(r)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n): j = (i + 1) % n; bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return K._fin(bm, M(mat), 0, 0, (0, 0, 0), None, anim)
def studs(pts, d, mat, r=0.0011, h=0.0007, anim=''):
    """grip texture: a field of small pyramids standing on a surface facing d, one mesh"""
    d = Vector(d).normalized(); u = d.orthogonal().normalized(); v = d.cross(u); bm = bmesh.new()
    for p in pts:
        p = Vector(p); b = [bm.verts.new(p + u * r * math.cos(a) + v * r * math.sin(a) - d * 0.0006) for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
        t = bm.verts.new(p + d * h)
        for i in range(4): bm.faces.new((b[i], b[(i + 1) % 4], t))
    return K._fin(bm, M(mat), 0, 0, (0, 0, 0), None, anim)

def pistol():
    """Sidearm: hammer-fired service pistol. Sight line y 0.03, barrel axis y 0, same grip as before so the hands fit."""
    SH = 0.03
    sl = front([(-0.015, -0.014), (0.015, -0.014), (0.015, 0.0075), (0.0105, 0.0165), (0.0085, 0.0175), (-0.0085, 0.0175), (-0.0105, 0.0165), (-0.015, 0.0075)], 0.195, -0.0805, 'gun', 0.0009, 2)
    cs = [B(0.016, 0.02, 0.041, (0.0075, 0.0135, -0.0605), 'gun')]                                  # ejection port
    cs += [B(0.004, 0.03, 0.0022, (s * 0.0162, 0.001, 0.0095 - i * 0.0052), 'gun', rot=rotx(0.22)) for i in range(7) for s in (-1, 1)]
    cs += [B(0.004, 0.022, 0.0022, (s * 0.0162, -0.001, -0.138 - i * 0.0052), 'gun', rot=rotx(0.22)) for i in range(5) for s in (-1, 1)]
    c = cyl(0.0078, 0.02, (0, 0, 0), M('gun'), 28, 'Z'); xf(c, None, (0, 0, -0.176)); cs.append(c)    # muzzle opening
    c = cyl(0.0040, 0.02, (0, 0, 0), M('gun'), 18, 'Z'); xf(c, None, (0, -0.0098, -0.176)); cs.append(c)
    cs += [B(0.012, 0.02, 0.012, (s * 0.0205, -0.004, -0.178), 'gun', rot=roty(s * 0.5)) for s in (-1, 1)]   # holster bevels at the nose
    cs += [B(0.0075, 0.02, 0.01, (0, 0.0135, 0.0165), 'gun')]                                         # hammer slot
    cut_all(sl, cs)
    for i in range(16): B(0.011, 0.0006, 0.0012, (0, 0.0176, -0.09 - i * 0.0042), 'gunDark')          # glare ribs on top
    # barrel: crowned muzzle, hood in the port, guide rod
    ring([(0.0070, -0.15), (0.0070, -0.1835), (0.0064, -0.1845), (0.0052, -0.1845), (0.0046, -0.1832), (0.0046, -0.15)], 0, 0, 'gunDark', 32, loop=True)
    bore(0.0046, -0.183, -0.14, 0, 0); disc(0.0046, 0.0, 0.001, (0, 0, -0.145), (0, 0, -1), 'bore', 20)
    B(0.0165, 0.013, 0.039, (0.0012, 0.0078, -0.0605), 'gunDark', 0.0016, 2); B(0.0025, 0.0012, 0.009, (0.004, 0.0148, -0.044), 'gun', 0.0003)
    spin([(0.0034, 0), (0.0034, 0.012), (0.0026, 0.0128), (0.0012, 0.0128), (0.0010, 0.011)], (0, -0.0098, -0.168), (0, 0, -1), 'gun', 18)
    B(0.0024, 0.0042, 0.027, (0.0149, 0.0066, -0.0275), 'gunDark', 0.0006); cyl(0.0011, 0.002, (0, 0, 0), M('gun'), 10, 'X'); xf(last(), None, (0.0156, 0.0066, -0.0215))
    # frame: dust cover with a slotted rail
    fr = side([(0.016, -0.0145), (-0.172, -0.0145), (-0.1745, -0.018), (-0.1735, -0.0275), (-0.171, -0.0295), (-0.072, -0.0315), (-0.056, -0.030), (0.0, -0.030), (0.021, -0.026), (0.022, -0.018)], 0.0285, 0, 'polymer', 0.0018, 3)
    cut_all(fr, [B(0.04, 0.004, 0.0052, (0, -0.0305, -0.095 - i * 0.0165), 'polymer') for i in range(4)] + [B(0.004, 0.0026, 0.085, (s * 0.0148, -0.0245, -0.128), 'polymer') for s in (-1, 1)])
    B(0.0292, 0.0007, 0.186, (0, -0.0143, -0.077), 'bore')
    # trigger guard: one solid loop with a squared, grooved front
    tg = side([(-0.066, -0.028), (-0.0665, -0.05), (-0.063, -0.0605), (-0.054, -0.0645), (-0.012, -0.0645), (-0.002, -0.060), (0.004, -0.046), (0.004, -0.028)], 0.0125, 0, 'polymer', 0.0016, 3)
    cut_all(tg, [side([(-0.0605, -0.02), (-0.061, -0.05), (-0.0585, -0.0565), (-0.0525, -0.0595), (-0.014, -0.0595), (-0.0065, -0.0555), (-0.003, -0.046), (-0.003, -0.02)], 0.03, 0, 'polymer')])
    for i in range(4): B(0.0115, 0.0012, 0.0012, (0, -0.037 - i * 0.0048, -0.0667), 'polymer', 0.0004, 1)
    side([(-0.0325, -0.028), (-0.0335, -0.036), (-0.0325, -0.044), (-0.0285, -0.0525), (-0.0255, -0.0535), (-0.0245, -0.0505), (-0.0275, -0.043), (-0.0275, -0.036), (-0.0235, -0.028)], 0.0072, 0, 'gunDark', 0.0011, 3)
    side([(-0.0342, -0.036), (-0.0334, -0.0445), (-0.0302, -0.0505), (-0.027, -0.046), (-0.029, -0.036)], 0.0024, 0, 'gun', 0.0005)
    # grip: palm swell, beavertail, studded panels, front and back strap grooves
    gr = loft([(-0.0185, 0.004, 0.026, 0.0125), (-0.0215, -0.003, 0.0375, 0.0136), (-0.027, -0.0045, 0.0385, 0.0142), (-0.036, -0.0045, 0.0372, 0.0146), (-0.048, -0.0055, 0.0405, 0.0150), (-0.062, -0.006, 0.0445, 0.0156),
               (-0.078, -0.003, 0.0482, 0.0160), (-0.094, 0.0005, 0.0512, 0.0160), (-0.112, 0.0035, 0.0533, 0.0156), (-0.128, 0.0062, 0.0540, 0.0153), (-0.1345, 0.006, 0.0525, 0.0158), (-0.1385, 0.0075, 0.0490, 0.0156)], 'polymer', 36, 3.0)
    for s in (-1, 1):
        pl = loft([(-0.050, 0.0075, 0.0285, 0.0012), (-0.054, 0.0045, 0.0335, 0.0022), (-0.074, 0.0075, 0.0385, 0.0024), (-0.096, 0.0125, 0.0425, 0.0024), (-0.116, 0.0165, 0.0435, 0.0022), (-0.121, 0.0205, 0.0395, 0.0012)], 'gunDark', 24, 4.0, cx=s * 0.0150)
        studs([(s * 0.01725, -0.0565 - j * 0.0037, 0.0075 + j * 0.00078 + (0.0016 if j % 2 else 0) + i * 0.0033) for j in range(17) for i in range(8) if not (6 < j < 11 and 2 < i < 6)], (s, 0, 0), 'gunDark')
        spin([(0.0056, 0), (0.0056, 0.0007), (0.0048, 0.0010), (0.0, 0.0010)], (s * 0.0171, -0.0883, 0.0265), (s, 0, 0), 'brass', 28)   # medallion
        for y, z in ((-0.0535, 0.018), (-0.1175, 0.030)): screwhead((s * 0.0168, y, z), (s, 0, 0), 'gun', 0.0026)
    label('9', (-0.0183, -0.0883, 0.0265), 0.0075, 'gunDark', (0, 0, 1), (0, 1, 0))
    for i in range(9): y = -0.056 - i * 0.0075; B(0.014, 0.0015, 0.0016, (0, y, 0.0430 + (-0.056 - y) * 0.165), 'gunDark', 0.0004, 1)
    for i in range(7): y = -0.074 - i * 0.0075; B(0.013, 0.0015, 0.0016, (0, y, -0.0038 + (-0.074 - y) * 0.2), 'gunDark', 0.0004, 1)
    # magazine floorplate with a finger lip
    side([(0.0055, -0.1385), (0.0025, -0.1415), (0.0, -0.1475), (0.003, -0.1505), (0.050, -0.1465), (0.0535, -0.1425), (0.0515, -0.1375)], 0.0318, 0, 'gunDark', 0.0018, 3)
    # controls
    side([(-0.054, -0.0115), (-0.02, -0.0105), (-0.013, -0.0075), (-0.006, -0.0075), (-0.006, -0.0125), (-0.02, -0.0155), (-0.054, -0.0155)], 0.0026, -0.0158, 'gunDark', 0.0007)   # slide stop
    for i in range(4): B(0.0012, 0.0045, 0.0009, (-0.0173, -0.0100, -0.0072 - i * 0.0019), 'gun')
    side([(0.004, -0.0165), (0.017, -0.0105), (0.0195, -0.0125), (0.0185, -0.0155), (0.009, -0.0205), (0.004, -0.0205)], 0.0028, -0.0155, 'gunDark', 0.0007)                       # safety
    spin([(0.0032, 0), (0.0032, 0.0012), (0.0022, 0.0017), (0, 0.0017)], (-0.0163, -0.0183, 0.0068), (-1, 0, 0), 'gun', 18); rivet((-0.0144, -0.0205, 0.0145), (-1, 0, 0), 'shell', 0.0011)
    spin([(0.0042, 0), (0.0042, 0.0022), (0.0034, 0.0030), (0, 0.0030)], (-0.0137, -0.0385, 0.0005), (-1, 0, 0), 'gunDark', 24)                                                     # magazine release
    knurl(0.0030, 0.0004, (-0.0166, -0.0385, 0.0005), (-1, 0, 0), 'gun', 12)
    side([(-0.079, -0.0165), (-0.066, -0.0165), (-0.064, -0.0185), (-0.066, -0.0215), (-0.072, -0.0215), (-0.079, -0.0195)], 0.0024, -0.0150, 'gun', 0.0006)                          # takedown lever
    for y, z in ((-0.0225, -0.0265), (-0.0215, 0.0115), (-0.0235, -0.050)):
        for s in (-1, 1): spin([(0.0017, 0), (0.0017, 0.0004), (0.0011, 0.0008), (0, 0.0008)], (s * 0.0141, y, z), (s, 0, 0), 'gun', 14)
    # hammer: ring spur
    hm = side([(0.010, -0.004), (0.0135, 0.012), (0.019, 0.0195), (0.0245, 0.0215), (0.0285, 0.0195), (0.0285, 0.0155), (0.0245, 0.0105), (0.021, -0.004)], 0.0062, 0, 'gunDark', 0.0009, 2)
    c = cyl(0.0025, 0.02, (0, 0, 0), M('gunDark'), 18, 'X'); xf(c, None, (0, 0.0148, 0.0222)); cut_all(hm, [c])
    for i in range(4): B(0.0056, 0.0009, 0.0009, (0, 0.0214 - i * 0.0003, 0.0222 + i * 0.0017), 'gun')
    # sights: dovetailed rear notch, ramped front post
    rs = side([(-0.003, 0.0165), (-0.0025, 0.0235), (0.001, SH), (0.0085, SH), (0.0085, 0.0165)], 0.0225, 0, 'gunDark', 0.0006); cut_all(rs, [B(0.0042, 0.0095, 0.03, (0, SH - 0.0015, 0.003), 'gunDark')])
    side([(-0.1735, 0.0165), (-0.1715, SH), (-0.1655, SH), (-0.158, 0.0165)], 0.0036, 0, 'gunDark', 0.0004)
    for x, y, z in ((0, SH - 0.0032, -0.1648), (-0.0062, SH - 0.0042, 0.0086), (0.0062, SH - 0.0042, 0.0086)): spin([(0.0013, 0), (0.0013, 0.0004), (0, 0.0004)], (x, y, z), (0, 0, 1), 'tritium', 14)
    # markings
    label('HARBOR ARMS', (-0.0152, -0.0005, -0.094), 0.0066, 'decalW', (0, 0, 1), (0, 1, 0)); label('SERVICE 9', (-0.0152, -0.0072, -0.094), 0.0038, 'decalW', (0, 0, 1), (0, 1, 0))
    label('HA 04719', (0.0152, -0.0075, -0.108), 0.0040, 'decalW', (0, 0, -1), (0, 1, 0)); label('9 MM', (0.0097, 0.0150, -0.0605), 0.0040, 'decalW', (0, 0, -1), (0, 1, 0))

def guard(outer, inner, w, mat, bev=0.0014):
    """trigger guard: a solid side outline with the inside cut out"""
    return cut_all(side(outer, w, 0, mat, bev, 3), [side(inner, w * 3, 0, mat)])
def curve_trigger(z, y, mat='gunDark', w=0.007, k=1.0):
    """curved trigger blade hanging from (z, y)"""
    return side([(z + a * k, y + b * k) for a, b in ((-0.004, 0.002), (-0.0052, -0.007), (-0.0045, -0.014), (-0.0012, -0.021), (0.0018, -0.022), (0.0024, -0.0195), (-0.0002, -0.013), (-0.0004, -0.007), (0.004, 0.002))], w, 0, mat, 0.001, 3)
def on(secs, p, axis='Y'):
    """surface half width of a loft at (y, z), so checkering sits on the curve"""
    S = sorted(secs)
    def f(y, z):
        t, v = (y, z) if axis == 'Y' else (z, y); t = min(max(t, S[0][0]), S[-1][0])
        q0, q1 = next((a, b) for a, b in zip(S, S[1:]) if t <= b[0]); k = (t - q0[0]) / (q1[0] - q0[0]); lo, hi, w = (q0[i] + (q1[i] - q0[i]) * k for i in (1, 2, 3))
        u = min(0.98, abs(v - (lo + hi) / 2) / ((hi - lo) / 2)); return w * (1 - u ** p) ** (1 / p) - 0.0001
    return f
def checker(x, s, y0, y1, z0, z1, mat, skew=0.0, step=0.0036, bulge=None):
    """checkered panel: pyramids in a diamond lattice on a side face; skew moves z with y; bulge(y, z) gives the surface x"""
    pts = []; j = 0; y = y0
    while y < y1:
        z = z0 + (step / 2 if j % 2 else 0)
        while z < z1: zz = z + (y - y0) * skew; pts.append((s * (bulge(y, zz) if bulge else x), y, zz)); z += step
        y += step / 2 * 1.1; j += 1
    return studs(pts, (s, 0, 0), mat, step * 0.42, step * 0.24)

def revolver():
    """Ironwood .44: heavy double-action revolver, full underlug, ventilated rib, walnut grips. Sight y 0.036, bore y 0.012"""
    SH, BY, CZ = 0.036, 0.012, -0.055
    fr = side([(0.024, 0.0295), (0.016, 0.033), (-0.088, 0.033), (-0.0905, 0.030), (-0.0905, -0.024), (-0.086, -0.029), (-0.004, -0.031), (0.012, -0.031), (0.022, -0.022), (0.030, 0.002), (0.031, 0.018)], 0.028, 0, 'gun', 0.0022, 3)
    cut_all(fr, [B(0.06, 0.0545, 0.0535, (0, 0.0015, CZ), 'gun'), B(0.0088, 0.04, 0.022, (0, 0.026, 0.026), 'gun')])
    cyl_ = ring([(0.0245, -0.0302), (0.0262, -0.032), (0.0262, -0.076), (0.0236, -0.0795), (0.0, -0.0795), (0.0, -0.0302)], 0, 0.0015, 'gun', 72, cap=False)
    cs = []
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3; c = cyl(0.0062, 0.036, (0, 0, 0), M('gun'), 18, 'Z'); xf(c, None, (math.cos(a) * 0.0292, 0.0015 + math.sin(a) * 0.0292, -0.068)); cs.append(c)
        b = i * math.pi / 3 + math.pi / 2; c = cyl(0.0056, 0.012, (0, 0, 0), M('gun'), 20, 'Z'); xf(c, None, (math.cos(b) * 0.0158, 0.0015 + math.sin(b) * 0.0158, -0.0795)); cs.append(c)
        c = B(0.0035, 0.0028, 0.0055, (0, 0, 0), 'gun', rot=rotz(b)); xf(c, None, (math.cos(b) * 0.0262, 0.0015 + math.sin(b) * 0.0262, -0.039)); cs.append(c)
    cut_all(cyl_, cs)
    for i in range(6):
        b = i * math.pi / 3 + math.pi / 2; x, y = math.cos(b) * 0.0158, 0.0015 + math.sin(b) * 0.0158
        spin([(0.0053, 0), (0.0050, 0.001), (0.0030, 0.0045), (0, 0.005)], (x, y, -0.0738), (0, 0, -1), 'brass', 16)                 # bullet noses in the chambers
        spin([(0.0070, 0), (0.0070, 0.0012), (0.0062, 0.0015), (0, 0.0015)], (x, y, -0.0306), (0, 0, 1), 'brass', 18)                # case rims behind
    # barrel, underlug with the ejector rod, ventilated rib
    ring([(0.0098, -0.088), (0.0098, -0.2475), (0.0088, -0.2505), (0.0070, -0.2505), (0.0056, -0.2485), (0.0056, -0.088)], 0, BY, 'gun', 40, loop=True)
    bore(0.0056, -0.2485, -0.17, 0, BY); disc(0.0056, 0.0, 0.001, (0, BY, -0.175), (0, 0, -1), 'bore', 20)
    lg = side([(-0.089, 0.010), (-0.2465, 0.010), (-0.2465, -0.006), (-0.238, -0.0155), (-0.089, -0.0155)], 0.0168, 0, 'gun', 0.0028, 3)
    cut_all(lg, [side(stadium(-0.128, -0.0125, 0.066, 0.010), 0.04, 0, 'gun')]); cyl(0.0028, 0.07, (0, 0, 0), M('gunDark'), 16, 'Z'); xf(last(), None, (0, -0.0105, -0.126)); knurl(0.0040, 0.008, (0, -0.0105, -0.153), (0, 0, -1), 'gunDark', 12)
    rb = side([(-0.086, 0.018), (-0.246, 0.018), (-0.246, 0.0285), (-0.086, 0.0325)], 0.0092, 0, 'gun', 0.0008, 2)
    cut_all(rb, [side(stadium(-0.112 - i * 0.0255, 0.0245, 0.016, 0.0046), 0.03, 0, 'gun') for i in range(5)])
    for i in range(26): B(0.0070, 0.0005, 0.0012, (0, 0.0326 - i * 0.00011, -0.093 - i * 0.0043), 'gunDark')
    # sights
    side([(-0.210, 0.0285), (-0.2415, SH), (-0.2445, SH), (-0.2455, 0.0275)], 0.0038, 0, 'gunDark', 0.0004); B(0.0040, 0.0032, 0.006, (0, SH - 0.0036, -0.2345), 'shell', rot=rotx(-0.23))
    rs = side([(-0.028, 0.0325), (-0.028, 0.0342), (0.004, 0.0348), (0.004, SH), (0.0085, SH), (0.0085, 0.0325)], 0.0172, 0, 'gunDark', 0.0005); cut_all(rs, [B(0.0040, 0.0068, 0.05, (0, SH, -0.004), 'gunDark')])
    screwhead((0.0088, 0.0345, 0.0062), (1, 0, 0), 'gun', 0.0016); screwhead((0.0052, 0.0344, -0.022), (0, 1, 0), 'gun', 0.0016)
    # hammer, trigger, guard
    side([(0.015, 0.006), (0.0165, 0.024), (0.0225, 0.0375), (0.0315, 0.0455), (0.0405, 0.0468), (0.0425, 0.0435), (0.0365, 0.0395), (0.031, 0.031), (0.0285, 0.006)], 0.0078, 0, 'gunDark', 0.0011, 2)
    B(0.0105, 0.0032, 0.0115, (0, 0.0452, 0.0372), 'gunDark', 0.0009, 2, rot=rotx(-0.2))
    for i in range(5): B(0.0098, 0.0008, 0.0009, (0, 0.0463 + i * 0.0004, 0.0333 + i * 0.002), 'gun')
    curve_trigger(-0.010, -0.029, k=0.95, w=0.0078)
    guard([(-0.042, -0.027), (-0.0425, -0.038), (-0.036, -0.051), (-0.022, -0.0585), (-0.006, -0.0585), (0.006, -0.052), (0.0125, -0.040), (0.0145, -0.027)], [(-0.037, -0.02), (-0.0375, -0.038), (-0.032, -0.0475), (-0.020, -0.0542), (-0.007, -0.0542), (0.0025, -0.0485), (0.0075, -0.039), (0.009, -0.02)], 0.0105, 'gun')
    # crane, latch, side plate
    side([(-0.090, -0.0225), (-0.090, -0.006), (-0.0825, -0.004), (-0.0825, -0.0225)], 0.0034, -0.0138, 'gun', 0.0007); B(0.0300, 0.0005, 0.010, (0, -0.0232, -0.086), 'bore')
    side([(-0.0255, 0.0035), (-0.0255, 0.0125), (-0.012, 0.0145), (-0.0085, 0.0105), (-0.0105, 0.0035)], 0.0034, -0.0152, 'gunDark', 0.001, 2)
    for i in range(5): B(0.0012, 0.0078, 0.0009, (-0.0172, 0.0082, -0.0232 + i * 0.0022), 'gun')
    for y, z in ((0.018, 0.010), (-0.014, 0.018), (-0.025, -0.020)): screwhead((0.0140, y, z), (1, 0, 0), 'gunDark', 0.0026)
    rivet((-0.0140, -0.017, 0.010), (-1, 0, 0), 'gunDark', 0.0019)
    # walnut grips over a steel backstrap
    G = [(-0.0215, 0.012, 0.0290, 0.0110), (-0.027, 0.0060, 0.0345, 0.0136), (-0.036, 0.0020, 0.0410, 0.0148), (-0.050, 0.0055, 0.0468, 0.0158), (-0.062, 0.0058, 0.0500, 0.0166), (-0.078, 0.0120, 0.0548, 0.0172), (-0.094, 0.0142, 0.0600, 0.0172), (-0.110, 0.0205, 0.0645, 0.0178), (-0.120, 0.0225, 0.0655, 0.0184), (-0.1265, 0.0265, 0.0620, 0.0166)]
    loft(G, 'walnut', 40, 2.5); side([(0.0305, -0.018), (0.0365, -0.0275), (0.0435, -0.036), (0.0485, -0.050), (0.0568, -0.078), (0.0665, -0.110), (0.0670, -0.121), (0.0600, -0.1275), (0.056, -0.124), (0.056, -0.105), (0.044, -0.070), (0.034, -0.040), (0.024, -0.022)], 0.0062, 0, 'gun', 0.0012, 2)
    for s in (-1, 1):
        checker(0, s, -0.113, -0.063, 0.031, 0.053, 'walnutDark', -0.3, 0.0030, on(G, 2.5))
        spin([(0.0066, 0), (0.0066, 0.0011), (0.0056, 0.0016), (0, 0.0016)], (s * 0.0146, -0.047, 0.0268), (s, 0, 0), 'brass', 30); screwhead((s * 0.0160, -0.047, 0.0268), (s, 0, 0), 'brass', 0.0022)
    label('IRONWOOD .44', (-0.0086, -0.0025, -0.205), 0.0058, 'decalW', (0, 0, 1), (0, 1, 0)); label('HARBOR ARMS', (0.0086, -0.0025, -0.205), 0.0052, 'decalW', (0, 0, -1), (0, 1, 0)); label('HA 1944', (0.0142, 0.0235, -0.012), 0.0038, 'decalW', (0, 0, -1), (0, 1, 0))

def coach():
    """Coach Gun: side-by-side with exposed hammers, case-hardened locks, checkered walnut. Bores y 0.012, bead y 0.03"""
    SH, BY, BX = 0.03, 0.012, 0.0135
    rc = side([(0.004, 0.0215), (-0.018, 0.0265), (-0.112, 0.0265), (-0.112, -0.020), (-0.104, -0.026), (-0.030, -0.0305), (0.004, -0.0305), (0.014, -0.015)], 0.045, 0, 'steelCase', 0.0045, 4)
    for s in (-1, 1):
        ring([(0.0142, -0.108), (0.0128, -0.20), (0.0119, -0.36), (0.0119, -0.600), (0.0126, -0.604), (0.0124, -0.6102), (0.0104, -0.6110), (0.0094, -0.6085), (0.0094, -0.108)], s * BX, BY, 'gunDark', 44, loop=True)
        bore(0.0094, -0.608, -0.50, s * BX, BY); disc(0.0094, 0.0, 0.001, (s * BX, BY, -0.505), (0, 0, -1), 'bore', 24)
        # lock plate, hammer, screws
        side([(0.030, 0.003), (0.012, 0.0115), (-0.034, 0.0165), (-0.082, 0.0125), (-0.092, 0.002), (-0.082, -0.0095), (-0.030, -0.0150), (0.012, -0.0105)], 0.0030, s * 0.0232, 'steelCase', 0.001, 2)
        side([(-0.034, -0.0055), (-0.046, 0.001), (-0.046, 0.012), (-0.037, 0.0215), (-0.036, 0.0335), (-0.027, 0.0405), (-0.0125, 0.0425), (-0.0105, 0.0390), (-0.0215, 0.0345), (-0.0265, 0.0270), (-0.0245, 0.015), (-0.0225, 0.002)], 0.0066, s * 0.0276, 'gunDark', 0.0014, 3)
        for i in range(4): B(0.0062, 0.0008, 0.0009, (s * 0.0276, 0.0412 + i * 0.0004, -0.0245 + i * 0.0028), 'gun')
        spin([(0.0052, 0), (0.0052, 0.0012), (0.0040, 0.0020), (0, 0.0020)], (s * 0.0306, 0.0025, -0.0335), (s, 0, 0), 'gun', 22); screwhead((s * 0.0322, 0.0025, -0.0335), (s, 0, 0), 'gunDark', 0.0027)
        for y, z in ((0.0, 0.014), (0.0015, -0.078), (-0.009, -0.055)): screwhead((s * 0.0246, y, z), (s, 0, 0), 'gun', 0.0026)
        spin([(0.0034, 0), (0.0034, 0.003), (0.0026, 0.0036), (0, 0.0036)], (s * 0.0150, 0.0235, -0.048), (0, 0.8, 0.6), 'gun', 14)                                                          # firing-pin nipple
        for k in range(3):                                                                                                                                                                # scroll engraving
            c0 = -0.066 + k * 0.019; tube([(s * 0.0249, 0.0035 + 0.0042 * (1 - t / 14) * math.sin(t * 0.75 + k), c0 + 0.0052 * (1 - t / 14) * math.cos(t * 0.75 + k)) for t in range(13)], 0.00035, M('gunDark'), ring=5)
    spin([(0.0062, -0.0245), (0.0070, -0.0235), (0.0070, 0.0235), (0.0062, 0.0245)], (0, -0.013, -0.103), (1, 0, 0), 'gun', 28)
    # ribs: top rib dips between the barrels and is file-cut; bead
    side([(-0.110, 0.0255), (-0.606, 0.0215), (-0.606, 0.012), (-0.110, 0.012)], 0.0092, 0, 'gun', 0.0006); side([(-0.35, 0.006), (-0.604, 0.006), (-0.604, 0.000), (-0.35, 0.000)], 0.007, 0, 'gun', 0.0006)
    for i in range(60): B(0.0074, 0.0005, 0.0016, (0, 0.0257 - i * 0.0000645, -0.118 - i * 0.0080), 'gunDark')
    spin([(0.0017, 0), (0.0017, SH - 0.0235), (0.0026, SH - 0.0232), (0.0026, SH - 0.0212), (0.0012, SH - 0.0202), (0, SH - 0.0202)], (0, 0.0208, -0.5985), (0, 1, 0), 'brass', 16)
    # top lever and tang, with a shallow sighting groove
    lv = side([(-0.030, 0.0262), (-0.030, 0.0292), (0.010, 0.0276), (0.030, 0.0262), (0.033, 0.0230), (0.010, 0.0222)], 0.0085, 0, 'gun', 0.0014, 3); xf(lv, roty(0.08), (0, 0, 0)); spin([(0.0075, 0), (0.0075, 0.0030), (0.0062, 0.0040), (0, 0.0040)], (0, 0.0255, -0.030), (0, 1, 0), 'gun', 26)
    for i in range(5): B(0.0084, 0.0010, 0.0010, (0.0020, 0.0272 - i * 0.0003, 0.020 + i * 0.0024), 'gunDark')
    side([(0.0, 0.0215), (0.070, 0.0186), (0.070, 0.0160), (0.0, 0.0180)], 0.0095, 0, 'steelCase', 0.001, 2); B(0.0060, 0.0024, 0.010, (0, 0.0202, 0.048), 'gunDark', 0.0008); screwhead((0, 0.0190, 0.063), (0, 1, 0), 'gun', 0.0026)
    # forend with a schnabel tip and checkering
    FE = [(-0.114, -0.0300, 0.0060, 0.0215), (-0.130, -0.0320, 0.0070, 0.0235), (-0.20, -0.0300, 0.0070, 0.0238), (-0.28, -0.0245, 0.0060, 0.0228), (-0.325, -0.0195, 0.0050, 0.0212), (-0.342, -0.0215, 0.0040, 0.0206), (-0.350, -0.0190, 0.0020, 0.0180)]; loft(FE, 'walnut', 40, 2.6, 'Z')
    B(0.013, 0.005, 0.030, (0, -0.0292, -0.205), 'gun', 0.0014, 2); screwhead((0, -0.0320, -0.205), (0, -1, 0), 'gunDark', 0.0028)
    # stock: slim wrist, pistol-grip swell for the hand, comb, butt
    loft([(-0.002, -0.0285, 0.0205, 0.0215), (0.012, -0.0300, 0.0205, 0.0208), (0.035, -0.0330, 0.0192, 0.0180), (0.065, -0.0400, 0.0165, 0.0165), (0.100, -0.0480, 0.0135, 0.0165), (0.135, -0.0560, 0.0125, 0.0175), (0.160, -0.0640, 0.0120, 0.0186), (0.220, -0.0850, 0.0070, 0.0205), (0.290, -0.1080, 0.0015, 0.0215), (0.330, -0.1180, -0.0020, 0.0212)], 'walnut', 44, 2.35, 'Z')
    PG = [(-0.020, 0.012, 0.150, 0.0120), (-0.034, 0.026, 0.138, 0.0158), (-0.046, 0.038, 0.122, 0.0172), (-0.060, 0.050, 0.112, 0.0172), (-0.080, 0.061, 0.106, 0.0170), (-0.094, 0.067, 0.102, 0.0162), (-0.101, 0.071, 0.098, 0.0130)]; loft(PG, 'walnut', 44, 2.4)
    spin([(0.0125, 0), (0.0130, 0.0015), (0.0110, 0.0032), (0, 0.0036)], (0, -0.1000, 0.0845), (0, -1, 0), 'gunDark', 26)
    for s in (-1, 1):
        checker(0, s, -0.092, -0.048, 0.073, 0.098, 'walnutDark', -0.12, 0.0034, on(PG, 2.4))
        checker(0, s, -0.0225, -0.0045, -0.300, -0.145, 'walnutDark', 0.0, 0.0044, on(FE, 2.6, 'Z'))
    side([(0.328, -0.001), (0.343, -0.0035), (0.339, -0.060), (0.345, -0.1175), (0.328, -0.1195)], 0.0435, 0, 'rubber', 0.0045, 3); B(0.0432, 0.116, 0.002, (0, -0.0605, 0.3285), 'gunDark', rot=None)
    for y in (-0.030, -0.092): screwhead((0, y, 0.3425), (0, 0, 1), 'gun', 0.0034)
    torus(0.009, 0.0016, (0, 0, 0), M('gun'), 'X', 28, 8); xf(last(), None, (0, -0.1060, 0.246))
    # triggers and guard
    for z in (-0.030, -0.010): curve_trigger(z, -0.0295, 'gun', 0.0062, 0.95)
    guard([(-0.060, -0.027), (-0.0595, -0.042), (-0.050, -0.0555), (-0.034, -0.0605), (0.004, -0.0605), (0.018, -0.054), (0.030, -0.043), (0.044, -0.036), (0.044, -0.030)], [(-0.0555, -0.020), (-0.055, -0.042), (-0.047, -0.0520), (-0.033, -0.0568), (0.003, -0.0568), (0.0155, -0.050), (0.0235, -0.038), (0.024, -0.020)], 0.0105, 'gunDark')
    label('TIDEWATER COACH 12 GA', (-0.0262, 0.0152, -0.19), 0.0066, 'decalW', (0, 0, 1), (0, 1, 0))

# ---- shared long-gun parts ------------------------------------------------------------------------------------------
def pgrip(z, y, w=0.0155, mat='polymer'):
    """pistol grip, top-front corner at (z, y): palm swell, finger groove, checkered sides, strap grooves, floor cap"""
    G = [(y + 0.004, z - 0.002, z + 0.038, w * 0.88), (y - 0.012, z - 0.004, z + 0.0415, w * 0.94), (y - 0.026, z + 0.0035, z + 0.0455, w), (y - 0.040, z + 0.0050, z + 0.0500, w * 1.03), (y - 0.052, z + 0.0020, z + 0.0535, w * 1.04),
         (y - 0.072, z + 0.0075, z + 0.0600, w * 1.03), (y - 0.095, z + 0.0130, z + 0.0665, w), (y - 0.112, z + 0.0185, z + 0.0700, w * 1.02), (y - 0.120, z + 0.0225, z + 0.0680, w * 0.98)]
    loft(G, mat, 36, 2.9)
    for s in (-1, 1): checker(0, s, y - 0.106, y - 0.032, z + 0.0235, z + 0.056, 'gunDark', -0.27, 0.0034, on(G, 2.9)); screwhead((s * (w * 0.985), y - 0.014, z + 0.018), (s, 0, 0), 'gun', 0.0026)
    for i in range(10): t = y - 0.040 - i * 0.0072; B(0.013, 0.0015, 0.0018, (0, t, z + 0.0502 + (y - 0.040 - t) * 0.284), 'gunDark', 0.0004, 1)
    B(w * 1.9, 0.0045, 0.043, (0, y - 0.1215, z + 0.0458), 'gunDark', 0.0016, 2)
def prail(z0, z1, y, w=0.021):
    """picatinny rail from z0 forward to z1, base at y: dovetail section with slots cut between the teeth, T-numbers"""
    h = w / 2; r = front([(-h * 0.72, y), (h * 0.72, y), (h * 0.72, y + 0.0035), (h, y + 0.0058), (h, y + 0.0070), (h * 0.76, y + 0.0095), (-h * 0.76, y + 0.0095), (-h, y + 0.0070), (-h, y + 0.0058), (-h * 0.72, y + 0.0035)], z0 - z1, (z0 + z1) / 2, 'gunDark')
    n = int((z0 - z1 - 0.004) / 0.01); cut_all(r, [B(w * 1.3, 0.0040, 0.0050, (0, y + 0.0086, z0 - 0.0075 - i * 0.01), 'gunDark') for i in range(n)])
    for i in range(1, n, 4): label(str(i + 1), (0, y + 0.0097, z0 - 0.0025 - i * 0.01), 0.0034, 'decalW', (1, 0, 0), (0, 0, -1))
def reddot(z, SH, ro, ri, L, my):
    """red-dot sight: tube with bells and knurled rings, capped turrets, battery housing, clamped riser. The glass and the dot stay the game's own"""
    ring([(ro, z - L / 2 + 0.012), (ro + 0.0022, z - L / 2 + 0.008), (ro + 0.0030, z - L / 2), (ri, z - L / 2), (ri, z + L / 2), (ro + 0.0030, z + L / 2), (ro + 0.0022, z + L / 2 - 0.008), (ro, z + L / 2 - 0.012)], 0, SH, 'gunDark', 44, loop=True)
    for q in (z - L / 2 + 0.005, z + L / 2 - 0.009): knurl_ring(ro + 0.0036, ri + 0.0015, 0.004, (0, SH, q), (0, 0, 1), 'gunDark', 40, 0.03)
    for d, p in (((0, 1, 0), (0, SH + ro - 0.001, z)), ((1, 0, 0), (ro - 0.001, SH, z))): q = Vector(p); spin([(0.0075, 0), (0.0075, 0.0045), (0.0066, 0.0050)], q, d, 'gunDark', 24); knurl(0.0066, 0.0065, q + Vector(d) * 0.0048, d, 'gunDark', 18); screwhead(q + Vector(d) * 0.0112, d, 'gun', 0.0030)
    spin([(0.0085, 0), (0.0085, 0.0075), (0.0075, 0.0085), (0, 0.0085)], (-ro + 0.002, SH - 0.004, z + 0.006), (-1, 0, 0), 'gunDark', 26); label('AUTO', (-ro - 0.0067, SH - 0.004, z + 0.006), 0.0034, 'decalW', (0, 0, 1), (0, 1, 0))
    t = SH - ro + 0.003; side([(z - 0.026, my), (z - 0.016, t), (z + 0.016, t), (z + 0.026, my)], 0.0155, 0, 'gunDark', 0.0014, 2); B(0.0275, 0.0085, 0.050, (0, my - 0.001, z), 'gunDark', 0.0016, 2)
    for q in (z - 0.015, z + 0.015): hexhead((0.0136, my - 0.001, q), (1, 0, 0), 'gun', 0.0042, 0.0032); hexhead((-0.0136, my - 0.001, q), (-1, 0, 0), 'gun', 0.0030, 0.0016)
def tguard(z0, z1, y, d=0.026, mat='gunDark', w=0.0115):
    """long-gun trigger guard from z0 (front) to z1 (grip), hanging d below y"""
    o = [(z0, y + 0.004), (z0 + 0.001, y - d * 0.7), (z0 + 0.008, y - d), (z1 - 0.010, y - d), (z1, y - d * 0.65), (z1 + 0.003, y + 0.004)]
    return guard(o, [(z0 + 0.0042, y + 0.02), (z0 + 0.005, y - d * 0.62), (z0 + 0.0105, y - d + 0.0042), (z1 - 0.012, y - d + 0.0042), (z1 - 0.0045, y - d * 0.58), (z1 - 0.003, y + 0.02)], w, mat, 0.0012)
def pins(w, *yz):
    for y, z in yz:
        for s in (-1, 1): spin([(0.0036, 0), (0.0036, 0.0006), (0.0027, 0.0012), (0.0014, 0.0012), (0.0010, 0.0006), (0, 0.0006)], (s * (w / 2 - 0.0002), y, z), (s, 0, 0), 'gunDark', 18)
def buttpad(z, y0, y1, w):
    """ribbed rubber recoil pad"""
    o = side([(z, y1), (z + 0.013, y1 - 0.004), (z + 0.0105, (y0 + y1) / 2), (z + 0.014, y0 + 0.005), (z, y0)], w, 0, 'rubber', 0.0035, 3)
    cut_all(o, [B(w * 0.72, 0.0026, 0.005, (0, y0 + 0.014 + i * (y1 - y0 - 0.028) / 9, z + 0.0135), 'rubber') for i in range(10)]); B(w * 0.99, (y1 - y0) * 0.985, 0.0022, (0, (y0 + y1) / 2, z - 0.0005), 'gunDark', 0.0006, 1)
def muzzle(r0, r1, z0, z1, y, rb, slots=0, mat='gun', sw=0.003, sl=0.03, arc=None, a0=0.0):
    """muzzle device z0 -> z1 (front), slots cut through its wall"""
    m = ring([(r0, z0), (r1, z0 - 0.004), (r1, z1 + 0.002), (r1 - 0.0018, z1), (rb, z1), (rb, z0)], 0, y, mat, 40, loop=True); cs = []
    radial(slots, r1, (z0 + z1) / 2 - 0.004, 0, y, lambda p, d: cs.append(B(r1 * 1.1, sw, sl, p, mat, rot=rotz(math.atan2(d[1], d[0])))), a0, arc)
    if cs: cut_all(m, cs)
    for i in range(3): disc(r0 + 0.0008, r0 - 0.002, 0.0012, (0, y, z0 + 0.003 + i * 0.0022), (0, 0, 1), 'gunDark', 28)
    disc(rb + 0.0005, 0, 0.001, (0, y, z0 - 0.001), (0, 0, -1), 'bore', 20)
def barrel(r, z0, z1, y, mat='gunDark'): return ring([(r, z0), (r, z1)], 0, y, mat, 32)
def port(x, y, z, h, l, carrier='gun'):
    """ejection port dressing on a receiver's right face: bolt carrier, open dust cover, hinge rod"""
    B(0.002, h, l, (x - 0.0012, y, z), carrier, 0.0006, 1); B(0.0022, h * 0.5, 0.006, (x - 0.0001, y, z - l * 0.28), 'gunDark', 0.0004, 1)
    for i in range(6): B(0.0024, h * 0.62, 0.0010, (x - 0.0003, y, z + l * 0.1 + i * 0.0028), 'bore')
    B(0.0016, 0.0105, l * 1.02, (x + 0.0042, y - h / 2 - 0.0062, z), 'gunDark', 0.0005, 1, rot=rotz(0.5)); cyl(0.0013, l * 1.1, (0, 0, 0), M('gun'), 10, 'Z'); xf(last(), None, (x + 0.0012, y - h / 2 - 0.0012, z))
def selector(x, y, z, words=('SAFE', 'SEMI', 'AUTO')):
    spin([(0.0052, 0), (0.0052, 0.0014), (0.0044, 0.0020), (0, 0.0020)], (x, y, z), (-1, 0, 0), 'gunDark', 22); side([(z - 0.016, y - 0.0006), (z - 0.015, y - 0.0040), (z, y - 0.0036), (z, y + 0.0036), (z - 0.012, y + 0.0026)], 0.0032, x - 0.0030, 'gunDark', 0.0008, 2)
    for w, (a, b) in zip(words, ((-0.0085, 0.0080), (0.0090, 0.0050), (0.0100, -0.0050))): label(w, (x - 0.0003, y + b, z + a), 0.0036, 'decalW', (0, 0, 1), (0, 1, 0))

def ar(dmr=False):
    """Assault Rifle; dmr: the Longshot DMR on the same receiver (long fluted barrel, scope, fixed stock)"""
    hg, BY = ('fde' if dmr else 'gunDark'), 0.005; PIVOTS['mag'] = (0, -0.08, -0.08)
    up = front([(-0.019, -0.0240), (0.019, -0.0240), (0.0220, -0.0200), (0.0220, 0.0130), (0.0150, 0.0270), (0.0105, 0.0325), (-0.0105, 0.0325), (-0.0150, 0.0270), (-0.0220, 0.0130), (-0.0220, -0.0200)], 0.255, -0.0625, 'gun', 0.0010, 2)
    cut_all(up, [B(0.006, 0.0170, 0.056, (0.0222, 0.0030, -0.030), 'gun'), B(0.05, 0.0012, 0.30, (0, -0.0238, -0.06), 'gun')]); port(0.0212, 0.0030, -0.030, 0.0165, 0.0555)
    lo = side([(0.066, -0.0245), (-0.1260, -0.0245), (-0.1300, -0.0300), (-0.1345, -0.0960), (-0.1310, -0.1000), (-0.0420, -0.0985), (-0.0385, -0.0930), (-0.0360, -0.0570), (0.0400, -0.0565), (0.0640, -0.0420), (0.0680, -0.0300)], 0.0395, 0, 'gun', 0.0022, 3)
    cut_all(lo, [B(0.0285, 0.05, 0.0700, (0, -0.0950, -0.0855), 'gun')] + [side(stadium(-0.0850, -0.0800 + i * 0.0105, 0.066 - i * 0.004, 0.0036), 0.004, s * 0.0205, 'gun') for i in range(3) for s in (-1, 1)])
    spin([(0.0075, 0), (0.0075, 0.015), (0.0064, 0.0165), (0, 0.0165)], (0.0185, 0.0110, 0.0400), (0.72, 0, 0.69), 'gun', 22); side([(0.0020, 0.0170), (0.0020, -0.0040), (0.0090, -0.0040), (0.0190, 0.0100), (0.0120, 0.0170)], 0.0085, 0.0245, 'gun', 0.0015, 2)
    ch = plan([(-0.0205, 0.0640), (-0.0230, 0.0690), (-0.0200, 0.0780), (0.0200, 0.0780), (0.0230, 0.0690), (0.0205, 0.0640)], 0.0070, 0.0255, 'gunDark', 0.0012, 2)
    for s in (-1, 1):
        for i in range(4): B(0.0010, 0.0060, 0.0090, (s * (0.0195 - i * 0.0020), 0.0255, 0.0745), 'gun')
    selector(-0.0197, -0.0375, 0.0200); pins(0.0395, (-0.0335, 0.0500), (-0.0365, -0.1120), (-0.0460, -0.0020), (-0.0460, 0.0180))
    side([(-0.0230, -0.0380), (-0.0170, -0.0180), (-0.0090, -0.0150), (-0.0090, -0.0260), (-0.0150, -0.0400)], 0.0034, -0.0212, 'gunDark', 0.0009, 2); spin([(0.0048, 0), (0.0048, 0.0026), (0.0040, 0.0032), (0, 0.0032)], (0.0197, -0.0440, -0.0290), (1, 0, 0), 'gunDark', 22)
    label('LONGSHOT 7.62' if dmr else 'HARBOR ARMS HR-5', (-0.0199, -0.0625, -0.0850), 0.0066 if dmr else 0.0058, 'decalW', (0, 0, 1), (0, 1, 0)); label('HA 22817', (0.0199, -0.0625, -0.0850), 0.0046, 'decalW', (0, 0, -1), (0, 1, 0))
    tguard(-0.0380, 0.0360, -0.0560, 0.0260); curve_trigger(-0.0030, -0.0550); pgrip(0.0350, -0.0500)
    # buffer tube, castle nut, stock
    ring([(0.0150, 0.0660), (0.0150, 0.2600), (0, 0.2600)], 0, -0.0060, 'gunDark', 32, cap=False); knurl_ring(0.0200, 0.0150, 0.0080, (0, -0.0060, 0.0700), (0, 0, 1), 'gunDark', 8, 0.10); B(0.0380, 0.0420, 0.0036, (0, -0.0100, 0.0675), 'gunDark', 0.0016, 2)
    if not dmr:
        st = side([(0.1500, 0.0100), (0.1560, 0.0135), (0.3000, 0.0145), (0.3300, 0.0200), (0.3450, 0.0200), (0.3450, -0.0900), (0.3320, -0.0945), (0.3000, -0.0620), (0.2300, -0.0300), (0.1560, -0.0290), (0.1500, -0.0240)], 0.0420, 0, 'polymer', 0.0050, 4)
        cut_all(st, [side([(0.2650, -0.0310), (0.3250, -0.0310), (0.3250, -0.0680), (0.3050, -0.0520)], 0.08, 0, 'polymer')] + [side(stadium(0.2150 + i * 0.0300, -0.0030, 0.0220, 0.0060), 0.0040, s * 0.0215, 'polymer') for i in range(4) for s in (-1, 1)])
        side([(0.1880, -0.0280), (0.2350, -0.0300), (0.2300, -0.0400), (0.2000, -0.0380)], 0.0130, 0, 'gunDark', 0.0016, 2)
    else:
        ST = [(0.1050, -0.0300, 0.0150, 0.0205), (0.1200, -0.0330, 0.0165, 0.0220), (0.1900, -0.0350, 0.0165, 0.0222), (0.2500, -0.0560, 0.0165, 0.0220), (0.3000, -0.0800, 0.0165, 0.0220), (0.3450, -0.0920, 0.0160, 0.0218)]; loft(ST, 'fde', 44, 4.2, 'Z')
        loft([(0.1700, 0.0150, 0.0260, 0.0110), (0.1780, 0.0130, 0.0375, 0.0145), (0.2750, 0.0130, 0.0375, 0.0145), (0.2830, 0.0150, 0.0280, 0.0110)], 'polymer', 32, 3.0, 'Z')
        for z in (0.2000, 0.2550): knurl(0.0075, 0.0060, (0.0215, 0.0020, z), (1, 0, 0), 'gunDark', 16); screwhead((-0.0220, 0.0020, z), (-1, 0, 0), 'gun', 0.0032)
        for i in range(8): B(0.0220, 0.0010, 0.0020, (0, 0.0374, 0.1900 + i * 0.0110), 'gunDark', 0.0003, 1)
    spin([(0.0062, 0), (0.0062, 0.0030), (0.0038, 0.0030), (0.0034, 0.0006), (0, 0.0006)], (-0.0212, -0.0180, 0.2900), (-1, 0, 0), 'gun', 22); buttpad(0.3450, -0.0920, 0.0200, 0.0440)
    # free-float handguard: a real hollow octagon with slots cut through
    L = 0.33 if dmr else 0.31; z1 = -0.19 - L; oc = lambda r: [(r * math.cos(math.pi / 8 + i * math.pi / 4), 0.003 + r * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]
    h = front(oc(0.0300), L, -0.19 - L / 2, hg, 0.0014, 2); n = 7 if dmr else 6; cs = [front(oc(0.0262), L + 0.02, -0.19 - L / 2, hg)]
    for i in range(n):
        z = -0.2250 - i * 0.0440; cs += [side(stadium(z, 0.0030, 0.0320, 0.0078), 0.08, 0, hg)]
        for s in (-1, 1): c = side(stadium(z, 0, 0.0320, 0.0070), 0.0120, 0, hg); cs.append(xf(c, rotz(s * math.pi / 4), (s * -0.0196, 0.0030 - 0.0196, 0)) if s > 0 else xf(c, rotz(s * math.pi / 4), (0.0196, 0.0030 + -0.0196, 0)))
    cut_all(h, cs); ring([(0.0262, -0.2000), (0.0262, -0.1880), (0.0120, -0.1880), (0.0120, -0.2000)], 0, 0.0030, 'gunDark', 32, loop=True)
    for s in (-1, 1): hexhead((s * 0.0277, -0.0060, -0.2000), (s, 0, 0), 'gun', 0.0032, 0.0016); hexhead((s * 0.0277, 0.0120, -0.2000), (s, 0, 0), 'gun', 0.0032, 0.0016)
    prail(0.0600, z1 + 0.002, 0.0315); barrel(0.0108, -0.1800, z1 + 0.02, BY, 'gun'); barrel(0.0045, -0.2000, z1 + 0.06, 0.0185, 'gunDark'); B(0.0200, 0.0260, 0.0220, (0, 0.0110, z1 + 0.050), 'gunDark', 0.002, 2)
    if dmr:
        fluted(0.0105, 0.0022, 6, -0.7950, z1 + 0.03, 0, BY, 'gunDark', 72); muzzle(0.0105, 0.0135, -0.7950, -0.8600, BY, 0.0050)
        br = K.PARTS[-5]; cut_all(br, [B(0.05, 0.0100, 0.0085, (0, BY + 0.0040, -0.8120 - i * 0.0150), 'gun', rot=roty(0)) for i in range(3)])
        mg = side([(-0.0520, -0.0620), (-0.1080, -0.0620), (-0.1125, -0.1690), (-0.0560, -0.1690)], 0.0275, 0, 'polymer', 0.0030, 3, anim='mag')
        for s in (-1, 1):
            for y in (-0.1120, -0.1260, -0.1400, -0.1540): B(0.0024, 0.0050, 0.0480, (s * 0.0137, y, -0.0835), 'polymer', 0.0008, 1, anim='mag')
        B(0.0330, 0.0105, 0.0630, (0, -0.1735, -0.0845), 'gunDark', 0.0026, 3, anim='mag'); label('7.62', (-0.0168, -0.1735, -0.0845), 0.0056, 'decalW', (0, 0, 1), (0, 1, 0), anim='mag')
        SH, z = 0.1, -0.1   # scope on the sight axis: one turned tube, hollow all the way through
        ring([(0.0205, 0.0220), (0.0232, 0.0180), (0.0232, -0.0060), (0.0215, -0.0180), (0.0195, -0.0260), (0.0195, -0.1600), (0.0268, -0.1800), (0.0275, -0.2200), (0.0262, -0.2230), (0.0238, -0.2230), (0.0235, -0.1800), (0.0176, -0.1600), (0.0176, -0.0260), (0.0190, -0.0180), (0.0192, 0.0220)], 0, SH, 'gunDark', 56, loop=True)
        knurl_ring(0.0245, 0.0200, 0.0120, (0, SH, -0.0060), (0, 0, 1), 'gunDark', 44, 0.035); knurl_ring(0.0286, 0.0245, 0.0060, (0, SH, -0.2180), (0, 0, 1), 'gunDark', 52, 0.025)
        B(0.0430, 0.0300, 0.0300, (0, 0, 0), 'gunDark', 0.004, 2); bx = xf(last(), None, (0, SH, z)); c = cyl(0.0178, 0.08, (0, 0, 0), M('gunDark'), 40, 'Z'); xf(c, None, (0, SH, z)); cut_all(bx, [c])
        for d in ((0, 1, 0), (1, 0, 0), (-1, 0, 0)):
            q = Vector((0, SH, z)) + Vector(d) * (0.0145 if d[1] else 0.0205); spin([(0.0095, 0), (0.0095, 0.0050), (0.0085, 0.0055)], q, d, 'gunDark', 28); knurl(0.0088, 0.0090, q + Vector(d) * 0.0054, d, 'gunDark', 24); spin([(0.0070, 0), (0.0062, 0.0010), (0, 0.0010)], q + Vector(d) * 0.0144, d, 'gun', 24)
        for zz in (-0.0500, -0.1500):
            ring([(0.0232, zz - 0.0075), (0.0232, zz + 0.0075), (0.0194, zz + 0.0075), (0.0194, zz - 0.0075)], 0, SH, 'gun', 40, loop=True); side([(zz - 0.0095, 0.0360), (zz - 0.0075, 0.0800), (zz + 0.0075, 0.0800), (zz + 0.0095, 0.0360)], 0.0180, 0, 'gun', 0.0012, 2); B(0.0280, 0.0090, 0.0190, (0, 0.0380, zz), 'gun', 0.0014, 2)
            for s in (-1, 1): B(0.0060, 0.0100, 0.0130, (s * 0.0245, SH, zz), 'gun', 0.001, 1); hexhead((s * 0.0245, SH + 0.0050, zz), (0, 1, 0), 'gunDark', 0.0022, 0.0016); hexhead((s * 0.0140, 0.0380, zz), (s, 0, 0), 'gunDark', 0.0038, 0.0024)
    else:
        barrel(0.0092, z1 + 0.03, -0.6530, BY); muzzle(0.0100, 0.0125, -0.6530, -0.7100, BY, 0.0055, 5, sl=0.0340, a0=math.pi / 2 * 0.2)
        FG = [(-0.0260, -0.3620, -0.3080, 0.0130), (-0.0360, -0.3590, -0.3110, 0.0135), (-0.0600, -0.3500, -0.3140, 0.0140), (-0.0820, -0.3450, -0.3170, 0.0140), (-0.0885, -0.3420, -0.3200, 0.0120)]; loft(FG, 'polymer', 32, 2.9)
        for s in (-1, 1): checker(0, s, -0.0800, -0.0430, -0.3380, -0.3200, 'gunDark', -0.1, 0.0036, on(FG, 2.9))
        O = [(-0.0500, -0.0620), (-0.1120, -0.0620), (-0.1160, -0.1200), (-0.1280, -0.1800), (-0.1415, -0.2180), (-0.0835, -0.2300), (-0.0720, -0.1800), (-0.0580, -0.1200)]; side(O, 0.0240, 0, 'polymer', 0.0030, 3, anim='mag')
        for i in range(7): k = i / 6; y = -0.1120 - k * 0.0950; zc = -0.0860 - 0.0035 * k - 0.0220 * k * k; B(0.0268, 0.0048, 0.0430, (0, y, zc), 'polymer', 0.0010, 1, rot=rotx(0.04 + 0.22 * k), anim='mag')
        B(0.0300, 0.0110, 0.0660, (0, -0.2275, -0.1125), 'gunDark', 0.0026, 3, rot=rotx(0.2), anim='mag'); B(0.0040, 0.0600, 0.0040, (-0.0110, -0.1450, -0.0700), 'bore', rot=rotx(0.13), anim='mag')
        label('5.56', (-0.01215, -0.1050, -0.0700), 0.0058, 'decalW', (0, 0, 1), (0, 1, 0), anim='mag'); reddot(-0.1000, 0.0880, 0.0260, 0.0225, 0.0700, 0.0430)

def smg():
    """SMG-9: stamped receiver, vented handguard, fat suppressor, folding stock, aperture sights on y 0.055"""
    SH, BY = 0.055, 0.005; PIVOTS['mag'] = (0, -0.08, -0.13)
    rc = front([(-0.0180, -0.0320), (0.0180, -0.0320), (0.0220, -0.0270), (0.0220, 0.0180), (0.0160, 0.0300), (0.0110, 0.0325), (-0.0110, 0.0325), (-0.0160, 0.0300), (-0.0220, 0.0180), (-0.0220, -0.0270)], 0.2700, -0.0700, 'gun', 0.0012, 2)
    cut_all(rc, [B(0.006, 0.0170, 0.0520, (0.0222, 0.0060, -0.0500), 'gun'), side(stadium(-0.1600, 0.0160, 0.0750, 0.0062), 0.006, -0.0215, 'gun')] + [side(stadium(-0.1450, -0.0130, 0.0800, 0.0060), 0.003, s * 0.0222, 'gun') for s in (-1, 1)]); port(0.0212, 0.0060, -0.0500, 0.0165, 0.0515)
    B(0.0008, 0.0056, 0.0740, (-0.0192, 0.0160, -0.1600), 'bore'); spin([(0.0046, 0), (0.0046, 0.0120), (0.0078, 0.0145), (0.0085, 0.0230), (0.0072, 0.0265), (0, 0.0270)], (-0.0195, 0.0180, -0.1700), (-1, 0, 0), 'gun', 24)
    hg = front([(-0.0180, -0.0290), (0.0180, -0.0290), (0.0230, -0.0230), (0.0230, 0.0160), (0.0170, 0.0265), (-0.0170, 0.0265), (-0.0230, 0.0160), (-0.0230, -0.0230)], 0.1400, -0.2750, 'gunDark', 0.0016, 2)
    cut_all(hg, [B(0.0380, 0.0450, 0.1280, (0, -0.0015, -0.2730), 'gunDark')] + [side([(z + 0.0110 + 0.004, 0.0095), (z - 0.0070 + 0.004, 0.0095), (z - 0.0110 - 0.004, -0.0125), (z + 0.0070 - 0.004, -0.0125)], 0.08, 0, 'gunDark') for z in (-0.2280, -0.2560, -0.2840, -0.3120)])
    barrel(0.0110, -0.2000, -0.3350, BY, 'gun'); barrel(0.0090, -0.3400, -0.4050, BY)
    for i in range(8): disc(0.0140, 0.0100, 0.0024, (0, BY, -0.2150 - i * 0.0150), (0, 0, 1), 'gun', 24)
    sp = ring([(0.0120, -0.3980), (0.0155, -0.4020), (0.0160, -0.4060), (0.0160, -0.4750), (0.0145, -0.4790), (0.0070, -0.4805), (0.0050, -0.4780), (0.0050, -0.3980)], 0, BY, 'gunDark', 44, loop=True); disc(0.0054, 0, 0.001, (0, BY, -0.4600), (0, 0, -1), 'bore', 18)
    knurl_ring(0.0166, 0.0150, 0.0130, (0, BY, -0.4190), (0, 0, 1), 'gunDark', 40, 0.03)
    for z in (-0.4350, -0.4450, -0.4550): disc(0.0163, 0.0150, 0.0016, (0, BY, z), (0, 0, 1), 'gun', 40)
    label('9 MM  WET OK', (-0.0165, BY, -0.4650 + 0.0), 0.0040, 'decalW', (0, 0, 1), (0, 1, 0), target=sp)
    mw = side([(-0.0960, -0.0290), (-0.1640, -0.0290), (-0.1660, -0.0820), (-0.1625, -0.0850), (-0.0975, -0.0850), (-0.0940, -0.0810)], 0.0320, 0, 'gunDark', 0.0024, 3); cut_all(mw, [B(0.0255, 0.04, 0.0450, (0, -0.0880, -0.1300), 'gunDark')] + [side(stadium(-0.1300, -0.0480 - i * 0.0090, 0.0460, 0.0036), 0.003, s * 0.0165, 'gunDark') for i in range(3) for s in (-1, 1)])
    side([(-0.1110, -0.0500), (-0.1490, -0.0500), (-0.1585, -0.2180), (-0.1235, -0.2180)], 0.0235, 0, 'gunDark', 0.0022, 2, anim='mag')
    for s in (-1, 1):
        B(0.0016, 0.1100, 0.0050, (s * 0.0118, -0.1500, -0.1475), 'gun', 0.0005, 1, rot=rotx(0.055), anim='mag')
        for i in range(5): spin([(0.0022, 0), (0.0022, 0.0003), (0, 0.0003)], (s * 0.0117, -0.1120 - i * 0.0200, -0.1330 - i * 0.0011), (s, 0, 0), 'brass', 12, anim='mag')
    B(0.0290, 0.0110, 0.0420, (0, -0.2215, -0.1415), 'polymer', 0.0026, 3, rot=rotx(0.05), anim='mag')
    tguard(-0.0320, 0.0280, -0.0320, 0.0280); curve_trigger(-0.0040, -0.0320); pgrip(0.0250, -0.0300, 0.0152); selector(-0.0222, -0.0150, 0.0280, ('S', '1', 'F')); pins(0.0440, (-0.0220, 0.0500), (-0.0230, -0.1300), (-0.0230, 0.0030))
    # folding stock
    B(0.0450, 0.0320, 0.0180, (0, -0.0120, 0.0710), 'gunDark', 0.0030, 3); spin([(0.0042, -0.0200), (0.0042, 0.0200)], (-0.0235, -0.0120, 0.0740), (0, 1, 0), 'gun', 18); spin([(0.0050, 0), (0.0050, 0.0040), (0, 0.0045)], (0.0220, -0.0120, 0.0710), (1, 0, 0), 'gun', 20)
    for s in (-1, 1): cyl(0.0060, 0.1850, (0, 0, 0), M('gunDark'), 20, 'Z'); xf(last(), None, (s * 0.0180, -0.0120, 0.1700)); ring([(0.0078, 0.1700), (0.0078, 0.2100), (0.0060, 0.2120), (0.0060, 0.1680)], s * 0.0180, -0.0120, 'rubber', 20, loop=True)
    bp = side([(0.2520, 0.0200), (0.2640, 0.0215), (0.2640, -0.0900), (0.2520, -0.0820)], 0.0480, 0, 'polymer', 0.0035, 3); cut_all(bp, [side(stadium(0.2580, -0.0550, 0.08, 0.0340), 0.0240, 0, 'polymer')]); buttpad(0.2640, -0.0895, 0.0210, 0.0470)
    # sights: hooded aperture and protected post
    prail(0.0500, -0.3000, 0.0315); side([(0.0120, 0.0400), (0.0150, 0.0480), (0.0250, 0.0480), (0.0280, 0.0400)], 0.0240, 0, 'gunDark', 0.0012, 2); ring([(0.0098, 0.0170), (0.0098, 0.0230), (0.0060, 0.0230), (0.0052, 0.0200), (0.0060, 0.0170)], 0, SH, 'gunDark', 36, loop=True); knurl(0.0050, 0.0040, (0.0118, 0.0440, 0.0200), (1, 0, 0), 'gun', 14)
    side([(-0.3420, 0.0250), (-0.3380, 0.0410), (-0.3220, 0.0410), (-0.3180, 0.0250)], 0.0220, 0, 'gunDark', 0.0012, 2); spin([(0.0022, 0), (0.0015, 0.0020), (0.0015, SH - 0.0410), (0, SH - 0.0410)], (0, 0.0410, -0.3300), (0, 1, 0), 'gunDark', 14)
    for s in (-1, 1): side([(-0.3380, 0.0400), (-0.3350, 0.0590), (-0.3250, 0.0590), (-0.3220, 0.0400)], 0.0026, s * 0.0092, 'gunDark', 0.0008, 2)
    spin([(0.0013, 0), (0.0013, 0.0004), (0, 0.0004)], (0, SH - 0.0020, -0.3284), (0, 0, 1), 'tritium', 14)
    FG = [(-0.0240, -0.3130, -0.2680, 0.0120), (-0.0400, -0.3110, -0.2730, 0.0132), (-0.0620, -0.3120, -0.2780, 0.0134), (-0.0720, -0.3110, -0.2800, 0.0120)]; loft(FG, 'polymer', 32, 2.7)
    for i in range(4): y = -0.0380 - i * 0.0075; B(0.0268, 0.0018, 0.0230, (0, y, -0.2945), 'gunDark', 0.0006, 1)
    label('SMG-9', (-0.0223, 0.0040, -0.0620), 0.0088, 'decalW', (0, 0, 1), (0, 1, 0)); label('HARBOR ARMS', (-0.0223, -0.0050, -0.0620), 0.0044, 'decalW', (0, 0, 1), (0, 1, 0))

def sg():
    """Combat Shotgun: pump action, ghost ring, vented rib, side saddle. Bore y 0.018, sight y 0.062"""
    SH, BY, TY = 0.062, 0.018, -0.022; PIVOTS['pump'] = (0, TY, -0.32)
    rc = side([(0.0850, 0.0280), (0.0700, 0.0335), (-0.1680, 0.0345), (-0.1710, 0.0310), (-0.1710, -0.0345), (-0.1660, -0.0385), (-0.0400, -0.0420), (0.0600, -0.0420), (0.0850, -0.0270)], 0.0490, 0, 'gun', 0.0048, 4)
    cut_all(rc, [B(0.010, 0.0230, 0.0700, (0.0235, 0.0130, -0.1150), 'gun'), B(0.0240, 0.0120, 0.0860, (0, -0.0400, -0.0850), 'gun')]); B(0.0020, 0.0220, 0.0690, (0.0198, 0.0130, -0.1150), 'gunDark', 0.0006, 1); B(0.0028, 0.0060, 0.0300, (0.0200, 0.0180, -0.1280), 'gun', 0.0008, 1); B(0.0235, 0.0016, 0.0840, (0, -0.0350, -0.0850), 'gunDark', 0.0004, 1)
    ring([(0.0135, -0.1680), (0.0125, -0.2000), (0.0120, -0.6550), (0.0132, -0.6590), (0.0132, -0.6680), (0.0115, -0.6705), (0.0098, -0.6690), (0.0090, -0.6650), (0.0090, -0.1680)], 0, BY, 'gunDark', 44, loop=True); bore(0.0090, -0.6650, -0.5600, 0, BY); disc(0.0092, 0, 0.001, (0, BY, -0.5650), (0, 0, -1), 'bore', 24)
    ring([(0.0118, -0.1680), (0.0118, -0.5900)], 0, TY, 'gun', 36); knurl_ring(0.0142, 0.0050, 0.0180, (0, TY, -0.6080), (0, 0, 1), 'gunDark', 30, 0.05); spin([(0.0125, 0), (0.0110, 0.0045), (0.0050, 0.0055), (0, 0.0055)], (0, TY, -0.6080), (0, 0, -1), 'gunDark', 30)
    cl = front([(-0.0130, 0.0300), (0.0130, 0.0300), (0.0155, 0.0180), (0.0085, -0.0020), (0.0150, -0.0220), (0.0110, -0.0355), (-0.0110, -0.0355), (-0.0150, -0.0220), (-0.0085, -0.0020), (-0.0155, 0.0180)], 0.0140, -0.5750, 'gunDark', 0.0016, 2); hexhead((0.0086, -0.0020, -0.5750), (1, 0, 0), 'gun', 0.0038, 0.0030); torus(0.0075, 0.0015, (0, 0, 0), M('gun'), 'X', 24, 8); xf(last(), None, (-0.0180, -0.0240, -0.5750))
    side([(-0.1700, 0.0335), (-0.6200, 0.0335), (-0.6200, 0.0358), (-0.1700, 0.0358)], 0.0078, 0, 'gun', 0.0005, 1)
    for i in range(12): side([(-0.1790 - i * 0.0395, 0.0290), (-0.1860 - i * 0.0395, 0.0290), (-0.1845 - i * 0.0395, 0.0340), (-0.1805 - i * 0.0395, 0.0340)], 0.0048, 0, 'gunDark')
    for i in range(50): B(0.0064, 0.0004, 0.0014, (0, 0.0359, -0.1760 - i * 0.0088), 'gunDark')
    # pump: ribbed forend and its twin action bars
    PF = [(-0.2340, -0.0440, -0.0090, 0.0180), (-0.2400, -0.0500, -0.0070, 0.0240), (-0.2900, -0.0520, -0.0060, 0.0262), (-0.3500, -0.0520, -0.0060, 0.0262), (-0.4000, -0.0500, -0.0070, 0.0245), (-0.4060, -0.0440, -0.0090, 0.0185)]
    fo = loft(PF, 'polymer', 44, 3.0, 'Z', anim='pump'); cut_all(fo, [B(0.08, 0.0600, 0.0034, (0, -0.0560, -0.2560 - i * 0.0107), 'polymer') for i in range(13)] + [B(0.08, 0.0034, 0.0034, (0, -0.0075, -0.6), 'polymer')]); ring([(0.0205, -0.2420), (0.0205, -0.3980)], 0, -0.0285, 'gunDark', 32, anim='pump')
    for s in (-1, 1): B(0.0026, 0.0080, 0.1200, (s * 0.0165, TY + 0.0040, -0.2000), 'gun', 0.0006, 1, anim='pump')
    tguard(-0.0020, 0.0540, -0.0420, 0.0260); curve_trigger(0.0220, -0.0415); pgrip(0.0450, -0.0400, 0.0160); pins(0.0490, (-0.0270, 0.0320), (-0.0290, -0.1300)); spin([(0.0044, -0.0268), (0.0044, 0.0268), (0.0036, 0.0274), (0, 0.0274)], (0, -0.0340, 0.0600), (1, 0, 0), 'gunDark', 20); disc(0.0048, 0.0042, 0.0008, (-0.0262, -0.0340, 0.0600), (1, 0, 0), 'shell', 20)
    loft([(0.0840, -0.0380, 0.0270, 0.0225), (0.1000, -0.0430, 0.0255, 0.0212), (0.1400, -0.0500, 0.0232, 0.0200), (0.2100, -0.0640, 0.0192, 0.0208), (0.3000, -0.0910, 0.0140, 0.0218), (0.3780, -0.1120, 0.0090, 0.0220)], 'polymer', 44, 3.0, 'Z'); buttpad(0.3780, -0.1120, 0.0095, 0.0440)
    # side saddle (left of the port) with four shells
    B(0.0035, 0.0320, 0.1100, (0.0260, 0.0000, -0.0240), 'gunDark', 0.0010, 2)
    for i in range(4):
        z = -0.0600 + i * 0.0240; spin([(0.0095, 0), (0.0095, 0.0440), (0.0088, 0.0470), (0.0040, 0.0460), (0, 0.0455)], (0.0365, -0.0180, z), (0, 1, 0), 'shell', 26); spin([(0.0104, 0), (0.0104, 0.0014), (0.0098, 0.0020), (0.0098, 0.0125), (0.0092, 0.0130)], (0.0365, -0.0310, z), (0, 1, 0), 'brass', 26); spin([(0.0030, 0), (0.0030, 0.0005), (0, 0.0005)], (0.0365, -0.0308, z), (0, -1, 0), 'gun', 14)
        o = lathe([(0.0100, -0.0080), (0.0116, -0.0080), (0.0116, 0.0080), (0.0100, 0.0080)], (0, 0, 0), M('rubber'), 26, 'Z', loop=True); xf(o, aim((0, 1, 0)), (0.0365, 0.0020, z))
    for z in (-0.0750, 0.0270): hexhead((0.0277, 0.0000, z), (1, 0, 0), 'gun', 0.0030, 0.0018)
    # ghost ring and front post
    B(0.0240, 0.0070, 0.0420, (0, 0.0365, 0.0520), 'gunDark', 0.0012, 2); side([(0.0500, 0.0380), (0.0530, 0.0520), (0.0670, 0.0520), (0.0700, 0.0380)], 0.0380, 0, 'gunDark', 0.0014, 2); ring([(0.0115, 0.0570), (0.0115, 0.0630), (0.0066, 0.0630), (0.0058, 0.0600), (0.0066, 0.0570)], 0, SH, 'gunDark', 40, loop=True)
    for s in (-1, 1): side([(0.0520, 0.0500), (0.0550, 0.0720), (0.0650, 0.0720), (0.0680, 0.0500)], 0.0042, s * 0.0168, 'gunDark', 0.0010, 2); knurl(0.0045, 0.0030, (s * 0.0189, 0.0460, 0.0600), (s, 0, 0), 'gun', 14)
    side([(-0.6250, 0.0280), (-0.6320, 0.0420), (-0.6480, 0.0420), (-0.6550, 0.0280)], 0.0150, 0, 'gunDark', 0.0012, 2); side([(-0.6320, 0.0400), (-0.6370, SH), (-0.6430, SH), (-0.6460, 0.0400)], 0.0042, 0, 'gunDark', 0.0006, 1); spin([(0.0020, 0), (0.0020, 0.0005), (0, 0.0005)], (0, SH - 0.0026, -0.6368), (0, 0, 1), 'tritium', 16)
    label('BREAKWATER 12', (-0.0247, 0.0060, -0.0900), 0.0105, 'decalW', (0, 0, 1), (0, 1, 0)); label('HARBOR ARMS', (-0.0247, -0.0050, -0.0900), 0.0050, 'decalW', (0, 0, 1), (0, 1, 0))

def lmg():
    """LMG-80: belt-fed, pierced heat shield, carry handle, folded bipod, ammo box with a real linked belt"""
    SH, BY = 0.11, 0.005; PIVOTS['mag'] = (0, -0.08, -0.08)
    rc = side([(0.1200, 0.0440), (0.1160, 0.0465), (-0.2070, 0.0465), (-0.2110, 0.0420), (-0.2110, -0.0400), (-0.2060, -0.0445), (-0.1300, -0.0500), (0.0400, -0.0500), (0.1200, -0.0310)], 0.0590, 0, 'gun', 0.0026, 3)
    cut_all(rc, [B(0.012, 0.0200, 0.0560, (0.0300, -0.0140, -0.0400), 'gun'), side(stadium(-0.0500, 0.0130, 0.1700, 0.0070), 0.004, 0.0295, 'gun'), B(0.012, 0.0200, 0.1150, (-0.0290, 0.0370, -0.0800), 'gun')] + [side(stadium(0.0450 - i * 0.0600, 0.0020 - 0.0120, 0.0440, 0.0120), 0.003, -0.0297, 'gun') for i in range(4)])
    B(0.0020, 0.0190, 0.0550, (0.0252, -0.0140, -0.0400), 'bore'); side([(-0.1120, 0.0060), (-0.1120, 0.0200), (-0.0900, 0.0200), (-0.0860, 0.0130), (-0.0900, 0.0060)], 0.0050, 0.0310, 'gunDark', 0.0012, 2); spin([(0.0060, 0), (0.0068, 0.0060), (0.0060, 0.0150), (0, 0.0160)], (0.0330, 0.0130, -0.1000), (1, 0, 0), 'gun', 22)
    fc = side([(0.1000, 0.0460), (0.1000, 0.0600), (0.0820, 0.0690), (-0.1220, 0.0690), (-0.1500, 0.0620), (-0.1500, 0.0460)], 0.0610, 0, 'gunDark', 0.0030, 3); cut_all(fc, [side(stadium(0.0500 - i * 0.0480, 0.0570, 0.0340, 0.0050), 0.003, s * 0.0307, 'gunDark') for i in range(4) for s in (-1, 1)])
    cyl(0.0045, 0.0680, (0, 0, 0), M('gun'), 20, 'X'); xf(last(), None, (0, 0.0600, -0.1500)); B(0.0300, 0.0060, 0.0120, (0, 0.0640, 0.1000), 'gun', 0.0014, 2); prail(0.0600, -0.1200, 0.0680); reddot(-0.0600, SH, 0.0240, 0.0205, 0.0600, 0.0800)
    for z in (0.0880, -0.1350):
        for s in (-1, 1): rivet((s * 0.0305, 0.0520, z), (s, 0, 0), 'gun', 0.0030)
    # pierced heat shield over the barrel
    hs = ring([(0.0300, -0.2100), (0.0300, -0.5060), (0.0284, -0.5100), (0.0265, -0.5100), (0.0265, -0.2100)], 0, 0, 'gunDark', 48, loop=True); cs = []
    for i in range(9):
        for k in range(8): a = math.pi / 8 + k * math.pi / 4 + (math.pi / 8 if i % 2 else 0); c = cyl(0.0068, 0.0120, (0, 0, 0), M('gunDark'), 14, 'Z'); cs.append(xf(c, aim((math.cos(a), math.sin(a), 0)), (math.cos(a) * 0.0285, math.sin(a) * 0.0285, -0.2350 - i * 0.0305)))
    cut_all(hs, cs); barrel(0.0150, -0.2000, -0.5150, BY, 'gun'); ring([(0.0270, -0.5080), (0.0200, -0.5140), (0.0130, -0.5140), (0.0130, -0.5080)], 0, 0.0020, 'gunDark', 32, loop=True); barrel(0.0130, -0.5100, -0.7750, BY)
    for i in range(7): disc(0.0152, 0.0120, 0.0026, (0, BY, -0.5400 - i * 0.0130), (0, 0, 1), 'gunDark', 28)
    ring([(0.0140, -0.7680), (0.0165, -0.7720), (0.0160, -0.7850), (0.0200, -0.8380), (0.0188, -0.8405), (0.0165, -0.8400), (0.0090, -0.7900), (0.0090, -0.7680)], 0, BY, 'gun', 44, loop=True); disc(0.0094, 0, 0.001, (0, BY, -0.7850), (0, 0, -1), 'bore', 22)
    ring([(0.0070, -0.4950), (0.0070, -0.7000), (0.0095, -0.7030), (0.0095, -0.7200), (0.0070, -0.7230), (0, -0.7230)], 0, -0.0320, 'gunDark', 26); side([(-0.6900, -0.0400), (-0.6900, 0.0200), (-0.7100, 0.0200), (-0.7200, -0.0400)], 0.0150, 0, 'gunDark', 0.0016, 2); knurl(0.0090, 0.0060, (0, -0.0320, -0.7220), (0, 0, -1), 'gun', 16)
    # carry handle, clear of the sight line
    for z in (-0.2500, -0.3900): side([(z + 0.0080, 0.0270), (z + 0.0060, 0.0720), (z - 0.0060, 0.0720), (z - 0.0080, 0.0270)], 0.0120, 0, 'gun', 0.0012, 2); hexhead((0.0061, 0.0400, z), (1, 0, 0), 'gunDark', 0.0034, 0.0020)
    cyl(0.0088, 0.1500, (0, 0, 0), M('polymer'), 28, 'Z', 0.002, 2); xf(last(), None, (0, 0.0730, -0.3200))
    for i in range(11): disc(0.0094, 0.0080, 0.0030, (0, 0.0730, -0.2600 - i * 0.0120), (0, 0, 1), 'rubber', 28)
    # folded bipod
    B(0.0480, 0.0160, 0.0240, (0, -0.0420, -0.4700), 'gunDark', 0.0030, 2)
    for s in (-1, 1): cyl(0.0062, 0.1300, (0, 0, 0), M('gunDark'), 20, 'Z'); xf(last(), None, (s * 0.0165, -0.0450, -0.5400)); cyl(0.0046, 0.0800, (0, 0, 0), M('gun'), 16, 'Z'); xf(last(), None, (s * 0.0165, -0.0450, -0.6400)); knurl(0.0076, 0.0100, (s * 0.0165, -0.0450, -0.6000), (0, 0, -1), 'gunDark', 16); side([(-0.6720, -0.0380), (-0.7000, -0.0390), (-0.7040, -0.0520), (-0.6720, -0.0510)], 0.0170, s * 0.0165, 'rubber', 0.0025, 3); hexhead((s * 0.0240, -0.0420, -0.4700), (s, 0, 0), 'gun', 0.0046, 0.0030)
    tguard(-0.0420, 0.0360, -0.0500, 0.0290); curve_trigger(-0.0040, -0.0500); pgrip(0.0350, -0.0500, 0.0160); pins(0.0590, (-0.0240, 0.0850), (-0.0340, -0.1800), (-0.0380, 0.0100)); selector(-0.0297, -0.0330, 0.0300, ('S', 'F', ''))
    st = loft([(0.1180, -0.0300, 0.0400, 0.0260), (0.1300, -0.0360, 0.0400, 0.0240), (0.2000, -0.0470, 0.0345, 0.0225), (0.2700, -0.0720, 0.0295, 0.0232), (0.3340, -0.0920, 0.0250, 0.0238)], 'polymer', 44, 3.6, 'Z'); cut_all(st, [side([(0.1900, -0.0100), (0.2950, -0.0150), (0.2950, -0.0500), (0.2450, -0.0350), (0.1950, -0.0240)], 0.1, 0, 'polymer')]); buttpad(0.3340, -0.0930, 0.0255, 0.0480)
    # ammo box
    bx = B(0.0960, 0.0980, 0.1080, (-0.0300, -0.1120, -0.0800), 'rocketTube', 0.0040, 3, anim='mag'); cut_all(bx, [B(0.0700, 0.0520, 0.004, (-0.0300, -0.1180, -0.0800 + s * 0.0545), 'rocketTube') for s in (-1, 1)] + [B(0.004, 0.0520, 0.0780, (-0.0300 + s * 0.0485, -0.1180, -0.0800), 'rocketTube') for s in (-1, 1)])
    ld = B(0.1010, 0.0110, 0.1130, (-0.0300, -0.0610, -0.0800), 'rocketTube', 0.0022, 2, anim='mag'); label('100 RDS', (-0.0764, -0.1120, -0.0800), 0.0130, 'decalY', (0, 0, 1), (0, 1, 0), anim='mag'); label('7.62 LINKED', (-0.0764, -0.1260, -0.0800), 0.0080, 'decalY', (0, 0, 1), (0, 1, 0), anim='mag')
    tube([(-0.0790, -0.0720, -0.0500), (-0.0880, -0.0800, -0.0520), (-0.0880, -0.0800, -0.1080), (-0.0790, -0.0720, -0.1100)], 0.0020, M('gun'), anim='mag'); B(0.0040, 0.0240, 0.0160, (0.0205, -0.0700, -0.0800), 'gun', 0.0010, 2, anim='mag'); B(0.0160, 0.0240, 0.0040, (-0.0300, -0.0700, -0.1372), 'gun', 0.0010, 2, anim='mag')
    for i in range(9):                                                                         # the belt: out of the lid, up and into the feed tray
        k = i / 8; x, y = -0.0560 + 0.0180 * math.sin(k * 3.0) * -1 + 0.0250 * k, -0.0500 + 0.0840 * k; d = (0, 0, -1)
        spin([(0.0046, -0.0250), (0.0054, -0.0245), (0.0054, -0.0232), (0.0048, -0.0225), (0.0054, -0.0215), (0.0052, 0.0130), (0.0036, 0.0170), (0.0035, 0.0240)], (x, y, -0.0800), d, 'brass', 14, anim='mag'); spin([(0.0036, 0.0235), (0.0032, 0.0320), (0.0010, 0.0400), (0, 0.0402)], (x, y, -0.0800), d, 'copper', 14, anim='mag')
        for z in (-0.0680, -0.0880): disc(0.0061, 0.0050, 0.0070, (x, y, z), (0, 0, 1), 'gunDark', 14, anim='mag')
    label('LMG-80', (-0.0299, 0.0170, 0.0850), 0.0120, 'decalW', (0, 0, 1), (0, 1, 0)); label('HARBOR ARMS', (-0.0299, 0.0070, 0.0850), 0.0056, 'decalW', (0, 0, 1), (0, 1, 0))


BUILD = {'ar': ar, 'dmr': lambda: ar(True), 'smg': smg, 'sg': sg, 'lmg': lmg, 'pistol': pistol, 'revolver': revolver, 'coach': coach, 'rl': rl, 'fifty': fifty, 'tide': tide, 'ray': ray, 'hornet': hornet, 'spud': spud, 'siren': siren, 'knife': knife, 'nade': nade}

# =====================================================================================================================
# export
# =====================================================================================================================
C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))    # game (x, y, z) -> Blender (x, -z, y)

def bake_mods(o):
    mat = o.material_slots[0].material; dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
    me.materials.clear(); me.materials.append(mat)

def export():
    BUILD[GID]()
    for o in K.PARTS:
        if not o.get('decal'): bake_mods(o)
    for o in K.PARTS:
        if o.get('decal'): bake_mods(o)
    for c in K.CUTTERS: bpy.data.objects.remove(c)
    groups = {}
    for o in K.PARTS: groups.setdefault((o['anim'] or 'body', o.material_slots[0].material.name), []).append(o)
    nodes = {}
    for anim in sorted({a for a, _ in groups}):
        e = bpy.data.objects.new(anim, None); K.sc.collection.objects.link(e)
        e.location = C @ Vector(PIVOTS.get(anim, (0, 0, 0))); nodes[anim] = e
    tris = 0
    for (anim, mk), objs in sorted(groups.items()):
        bm = bmesh.new()
        for o in objs: bm.from_mesh(o.data)
        piv = Vector(PIVOTS.get(anim, (0, 0, 0)))
        bmesh.ops.translate(bm, vec=-piv, verts=bm.verts); bm.normal_update()
        uvl = bm.loops.layers.uv.new('UVMap')
        for f in bm.faces:   # box projection at 8 repeats per metre, like tools/build_weapons.mjs
            n = f.normal; ax = max(range(3), key=lambda i: abs(n[i])); u, w = ((1, 2), (0, 2), (0, 1))[ax]
            for lp in f.loops:
                co = lp.vert.co + piv; lp[uvl].uv = (co[u] * 8, co[w] * 8)
        bmesh.ops.transform(bm, matrix=C, verts=bm.verts)
        tris += sum(len(f.verts) - 2 for f in bm.faces)
        me = bpy.data.meshes.new(f'{anim}_{mk}'); bm.to_mesh(me); bm.free(); me.materials.append(M(mk))
        ob = bpy.data.objects.new(f'{anim}_{mk}', me); K.sc.collection.objects.link(ob); ob.parent = nodes[anim]
    want = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in K.PARTS)
    assert want == tris, ('join lost faces', want, tris)
    for o in K.PARTS: bpy.data.objects.remove(o)
    out = os.path.join(ROOT, 'tools', 'assets_src', 'weapons_raw', GID + '.glb')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=False, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials='EXPORT', export_image_format='NONE', export_apply=True,
                              export_animations=False)
    print('MODELLED', GID, 'tris', tris, 'objects', len(groups), 'nodes', sorted(nodes), 'KB', os.path.getsize(out) // 1024)
    if PREVIEW: preview()

def preview():
    """two Workbench views (left 3/4 from the front, left side) for a quick look"""
    sc = K.sc; os.makedirs(PREVIEW, exist_ok=True)
    try: sc.render.engine = 'BLENDER_WORKBENCH'
    except TypeError: return
    sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.cavity_type = 'BOTH'
    sh.show_specular_highlight = True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900; sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    if not sc.world: sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.03, 0.033, 0.04)
    pts = [o.matrix_world @ Vector(c) for o in sc.objects if o.type == 'MESH' for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (lo + hi) / 2; span = max(hi - lo)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 70
    for name, d in (('three', (-0.75, 0.62, 0.42)), ('side', (-1, 0.0, 0.04))):   # Blender frame: -X = the gun's left, +Y = muzzle
        dv = Vector(d).normalized(); cam.location = ctr + dv * span * 2.3
        cam.rotation_euler = (-dv).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(PREVIEW, f'{GID}_{name}.png'); bpy.ops.render.render(write_still=True)
    print('PREVIEW', PREVIEW)

export()
