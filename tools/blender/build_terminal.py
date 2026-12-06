"""The Terminal (map id 'harbor') hero pieces -> public/models/props/hb_<name>.glb
Run: blender -b --factory-startup --python tools/blender/build_terminal.py -- <out_dir> [names...]

Same pipeline as build_saltmarrow.py: modelled in GAME coordinates (Y up, metres) and converted to Blender Z-up on
output. Materials carry no textures; each is named after an entry of the HM table in src/maps/terminal.js, which swaps
in the shared Poly Haven PBR sets. UVs are projected here in metres / TILE[name]; ambient occlusion (plus ground grime
and, on containers, rust wear) is baked into the vertex colours with Cycles.
Containers are modelled centred on the origin (length along x, door end +x) because terminal.js instances them;
the crane, quay and pier are modelled at their map position; everything else is local (origin = base centre).
"""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Matrix, noise

A = sys.argv[sys.argv.index('--') + 1:]
OUT = A[0]
NAMES = A[1:]
# metres per texture repeat; must match the pbr(..., tile) values of HM in terminal.js
TILE = {'paint': 5, 'steel': 1.5, 'rust': 2.5, 'yellow': 2.5, 'concrete': 3, 'plank': 2.2, 'plankDark': 2.2, 'rubber': 1,
        'glass': 1, 'lamp': 1, 'win': 1, 'void': 1, 'hazard': 1, 'white': 3, 'tin': 2.5, 'hull': 6, 'hullRed': 6, 'deck': 4,
        'red': 3, 'algae': 2, 'drum': 1.2, 'grate': 0.6,
        'cA': 5, 'cB': 5, 'cC': 5, 'cD': 5, 'cE': 5, 'cF': 5}
P2 = math.pi / 2


def g2b(p):  # game (x, y up, z) -> Blender (x, -z, y): a proper rotation, so face winding survives
    return (p[0], -p[2], p[1])


def xform(c=(0, 0, 0), ry=0, rx=0, rz=0, s=(1, 1, 1)):
    return (Matrix.Translation(Vector(c)) @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X')
            @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Diagonal((s[0], s[1], s[2], 1)))


class Geo:
    """Accumulates polygons in game space. uv modes: ('box',) | ('cyl', cx, cz, r) | ('plan', u_axis, v_axis)."""
    def __init__(self):
        self.V, self.F = [], []

    def verts(self, pts, M=None):
        i = len(self.V)
        self.V.extend([tuple(M @ Vector(p)) if M else tuple(p) for p in pts])
        return i

    def face(self, idx, mat, uv=('box',)):
        self.F.append((tuple(idx), mat, uv))

    def box(self, mat, c, size, ry=0, rx=0, rz=0, uv=('box',)):
        w, h, d = size
        M = xform(c, ry, rx, rz, (w, h, d))
        i = self.verts([(x * 0.5, y * 0.5, z * 0.5) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)], M)
        for q in ((1, 3, 7, 5), (0, 4, 6, 2), (2, 6, 7, 3), (0, 1, 5, 4), (4, 5, 7, 6), (0, 2, 3, 1)):
            self.face([i + k for k in q], mat, uv)

    def beam(self, mat, a, b, w, h=None, uv=('box',)):  # box from point a to point b, w x h cross-section
        a, b = Vector(a), Vector(b); d = b - a; L = d.length
        ry = math.atan2(d.x, d.z); rx = -math.atan2(d.y, math.hypot(d.x, d.z))
        self.box(mat, tuple((a + b) / 2), (w, h or w, L), ry=ry, rx=rx, uv=uv)

    def lathe(self, mat, c, prof, seg=24, phase=0.0, uv='cyl', cap_bot=False, cap_top=False, jitter=None):
        """prof: [(r, y), ...] bottom -> top, revolved around the vertical axis at c=(cx, cz)."""
        cx, cz = c
        rings = []
        for k, (r, y) in enumerate(prof):
            pts = []
            for i in range(seg):
                a = phase + 2 * math.pi * i / seg
                rr = r + (jitter(a, y, k) if jitter else 0)
                pts.append((cx + rr * math.cos(a), y, cz + rr * math.sin(a)))
            rings.append(self.verts(pts))
        mode = ('cyl', cx, cz, max(p[0] for p in prof)) if uv == 'cyl' else ('box',)
        for k in range(len(prof) - 1):
            lo, hi = rings[k], rings[k + 1]
            for i in range(seg):
                j = (i + 1) % seg
                self.face((lo + i, hi + i, hi + j, lo + j), mat, mode)
        if cap_bot and prof[0][0] > 0:
            self.face([rings[0] + i for i in range(seg)], mat)
        if cap_top and prof[-1][0] > 0:
            self.face([rings[-1] + i for i in reversed(range(seg))], mat)

    def cyl(self, mat, c, y0, y1, r, seg=16, r1=None, caps=True, phase=0.0, uv='cyl'):
        self.lathe(mat, c, [(r, y0), (r1 if r1 is not None else r, y1)], seg, phase, uv, caps, caps)

    def rod(self, mat, a, b, r, seg=8, caps=True):  # cylinder between two points
        a, b = Vector(a), Vector(b); d = b - a; L = d.length
        ry = math.atan2(d.x, d.z); rx = -math.atan2(d.y, math.hypot(d.x, d.z))
        M = xform(tuple(a), ry, rx) @ Matrix.Rotation(P2, 4, 'X')  # local +y -> along d
        i0 = self.verts([(r * math.cos(2 * math.pi * i / seg), 0, r * math.sin(2 * math.pi * i / seg)) for i in range(seg)], M)
        i1 = self.verts([(r * math.cos(2 * math.pi * i / seg), L, r * math.sin(2 * math.pi * i / seg)) for i in range(seg)], M)
        for i in range(seg):
            j = (i + 1) % seg
            self.face((i0 + i, i1 + i, i1 + j, i0 + j), mat)
        if caps:
            self.face([i0 + i for i in range(seg)], mat); self.face([i1 + i for i in reversed(range(seg))], mat)

    def prism(self, mat, pts2, x0, x1, uv=('box',)):  # polygon in the (z, y) plane extruded along x (gable ends)
        n = len(pts2)
        if sum(pts2[i][0] * pts2[(i + 1) % n][1] - pts2[(i + 1) % n][0] * pts2[i][1] for i in range(n)) < 0: pts2 = pts2[::-1]
        a = self.verts([(x0, y, z) for z, y in pts2]); b = self.verts([(x1, y, z) for z, y in pts2])
        self.face([a + i for i in range(n)], mat, uv); self.face([b + i for i in reversed(range(n))], mat, uv)
        for i in range(n):
            j = (i + 1) % n
            self.face((a + i, b + i, b + j, a + j), mat, uv)

    def slab(self, mat, pts2, z0, z1, uv=('box',)):  # polygon in the (x, y) plane extruded along z (cladding)
        n = len(pts2)
        if sum(pts2[i][0] * pts2[(i + 1) % n][1] - pts2[(i + 1) % n][0] * pts2[i][1] for i in range(n)) < 0: pts2 = pts2[::-1]
        a = self.verts([(x, y, z0) for x, y in pts2]); b = self.verts([(x, y, z1) for x, y in pts2])
        self.face([b + i for i in range(n)], mat, uv); self.face([a + i for i in reversed(range(n))], mat, uv)
        for i in range(n):
            j = (i + 1) % n
            self.face((a + i, a + j, b + j, b + i), mat, uv)

    def rock(self, mat, c, size, seed, sub=2, rough=0.28, ry=0.0, flat=True):
        """Displaced icosphere for boulders / slabs (flat shaded by the sharp-angle pass)."""
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        rnd = random.Random(seed); o = Vector((rnd.random() * 50, rnd.random() * 50, rnd.random() * 50))
        M = xform(c, ry, 0, 0, size)
        base = len(self.V); idx = {}
        for v in bm.verts:
            p = v.co.copy()
            k = 1 + rough * noise.noise(p * 1.8 + o) + rough * 0.45 * noise.noise(p * 4.5 + o)
            q = p * k
            if flat and q.z < -0.35: q.z = -0.35 - (q.z + 0.35) * 0.25  # flattened underside: they sit, not balance
            idx[v.index] = len(self.V); self.V.append(tuple(M @ Vector((q.x, q.z, q.y))))
        for f in bm.faces:
            self.face([idx[v.index] for v in reversed(f.verts)], mat)  # y/z swap mirrors -> flip winding
        bm.free()

    # wall along x (face normal +/-z) or z, split around openings; returns nothing, openings stay hollow recesses
    def wall(self, mat, axis, c, length, h, t, openings=(), y0=0.0):
        """axis 'x': wall runs along x centred at c=(x,z); openings: (u0, u1, v0, v1) in wall-local metres."""
        cx, cz = c
        def put(u0, u1, v0, v1):
            if u1 - u0 < 1e-3 or v1 - v0 < 1e-3: return
            uc = (u0 + u1) / 2 - length / 2
            if axis == 'x': self.box(mat, (cx + uc, y0 + (v0 + v1) / 2, cz), (u1 - u0, v1 - v0, t))
            else: self.box(mat, (cx, y0 + (v0 + v1) / 2, cz + uc), (t, v1 - v0, u1 - u0))
        ops = sorted(openings); u = 0.0
        for (a, b, v0, v1) in ops:
            put(u, a, 0, h); put(a, b, 0, v0); put(a, b, v1, h); u = b
        put(u, length, 0, h)

    def build(self, name, maxlen=1.4, sharp=35, bake=True, ground=True, grime=1.2, ao_dist=2.2, extra=None, nosub=()):
        me = bpy.data.meshes.new(name)
        me.from_pydata([g2b(v) for v in self.V], [], [f[0] for f in self.F])
        mats = []
        for _, m, _ in self.F:
            if m not in mats: mats.append(m)
        for m in mats:
            mm = bpy.data.materials.get(m) or bpy.data.materials.new(m); me.materials.append(mm)
        for k, (_, m, _) in enumerate(self.F): me.polygons[k].material_index = mats.index(m)
        uvl = me.uv_layers.new(name='UVMap')
        for k, (_, m, uv) in enumerate(self.F):
            poly = me.polygons[k]; t = TILE.get(m, 2)
            P = [Vector(self.V[self.F[k][0][j]]) for j in range(len(poly.loop_indices))]
            n = Vector((poly.normal.x, poly.normal.z, -poly.normal.y))
            if uv[0] == 'cyl' and abs(n.y) < 0.7:
                cx, cz, rr = uv[1], uv[2], uv[3]
                ang = [math.atan2(p.z - cz, p.x - cx) for p in P]
                if max(ang) - min(ang) > math.pi: ang = [a + 2 * math.pi if a < 0 else a for a in ang]
                co = [(a * rr / t, p.y / t) for a, p in zip(ang, P)]
            elif uv[0] == 'plan':
                ua, va = Vector(uv[1]), Vector(uv[2]); co = [(p.dot(ua) / t, p.dot(va) / t) for p in P]
            else:
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                co = [((p.x, p.z) if ay >= ax and ay >= az else (p.z, p.y) if ax >= az else (p.x, p.y)) for p in P]
                co = [(a / t, b / t) for a, b in co]
            for li, c in zip(poly.loop_indices, co): uvl.data[li].uv = c
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        bm = bmesh.new(); bm.from_mesh(me)
        skip = {mats.index(m) for m in nosub if m in mats}
        if maxlen:  # AO lives in vertex colours: big faces need vertices to carry the gradient
            for _ in range(6):
                es = [e for e in bm.edges if e.calc_length() > maxlen and any(f.calc_area() > 1.5 and f.material_index not in skip and min(x.calc_length() for x in f.edges) > 0.45 for f in e.link_faces)]  # broad faces only: beams and rails stay lean
                if not es: break
                bmesh.ops.subdivide_edges(bm, edges=es, cuts=1, use_grid_fill=True)
        bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(sharp))
        if bake: bake_ao(ob, ground, ao_dist, grime)
        if extra: extra(ob)
        return ob


def bake_ao(ob, ground=True, dist=2.2, grime=1.2, samples=40):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    if not sc.world: sc.world = bpy.data.worlds.new('W')
    sc.world.light_settings.distance = dist
    me = ob.data
    col = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
    me.color_attributes.active_color = col; me.color_attributes.render_color_index = me.color_attributes.active_color_index
    gp = None
    if ground:
        gm = bpy.data.meshes.new('_g'); gm.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)])
        gp = bpy.data.objects.new('_g', gm); sc.collection.objects.link(gp)
    for o in sc.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    if gp: bpy.data.objects.remove(gp); bpy.data.meshes.remove(gm)
    # soften the raw AO (direct sun still lights the faces) and add a damp grime line at the foot of everything
    for li, lp in enumerate(me.loops):
        z = me.vertices[lp.vertex_index].co.z
        ao = col.data[li].color[0]
        g = 1.0 if grime <= 0 else 0.72 + 0.28 * min(1.0, max(0.0, z / grime))
        v = (0.38 + 0.62 * ao) * g
        col.data[li].color = (v, v, v, 1.0)


def export(name, objs):
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    dst = os.path.join(OUT, f'hb_{name}.glb')
    bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True, export_apply=True,
                              export_vertex_color='ACTIVE', export_all_vertex_colors=False,
                              export_image_format='JPEG', export_jpeg_quality=85, export_yup=True)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    print(f'@@ hb_{name}: {tris} tris, {os.path.getsize(dst) // 1024} KB, materials {[m.name for m in ob.data.materials]}')


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for m in list(bpy.data.materials): bpy.data.materials.remove(m)



# ------------------------------------------------------------------------------------------------------------------
# small helpers on top of Geo
# ------------------------------------------------------------------------------------------------------------------
def merge(g, s, M):  # append Geo s to g through matrix M (rigid, so face winding survives)
    b = len(g.V); g.V.extend(tuple(M @ Vector(v)) for v in s.V)
    for idx, m, uv in s.F: g.F.append((tuple(i + b for i in idx), m, uv))


def grid(g, mat, o, U, V, nu, nv, disp=None):  # subdivided panel, normal = U x V; disp(u, v, p) pushes along it
    o, U, V = Vector(o), Vector(U), Vector(V); N = U.cross(V).normalized(); base = len(g.V)
    for j in range(nv + 1):
        for i in range(nu + 1):
            p = o + U * (i / nu) + V * (j / nv)
            if disp: p = p + N * disp(i / nu, j / nv, p)
            g.V.append(tuple(p))
    for j in range(nv):
        for i in range(nu):
            a = base + j * (nu + 1) + i
            g.face((a, a + 1, a + nu + 2, a + nu + 1), mat)


def quad(g, mat, c, U, V):  # one face centred at c spanning U x V (normal = U x V)
    c, U, V = Vector(c), Vector(U) / 2, Vector(V) / 2
    i = g.verts([c - U - V, c + U - V, c + U + V, c - U + V]); g.face((i, i + 1, i + 2, i + 3), mat)


def lift(g, dy):
    g.V = [(x, y + dy, z) for x, y, z in g.V]


def wear(seed, amt=1.0, top=None, bot=None, freq=1.0):
    """Rust/grime tint multiplied into the baked AO: streaks running down from `top`, a rusty band above `bot`,
    and broad patchy weathering. Game-space heights; colours stay <= 1 so it only ever darkens/browns."""
    def f(ob):
        me = ob.data; col = me.color_attributes['Col']; o = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
        for li, lp in enumerate(me.loops):
            v = me.vertices[lp.vertex_index].co; x, y, z = v.x, v.z, -v.y
            r = 0.0
            if top is not None:
                s = max(0.0, noise.noise(Vector((x * 1.1 * freq, z * 1.1 * freq, 0.5)) + o)) * 2.4
                reach = 0.5 + 1.4 * max(0.0, noise.noise(Vector((x * 0.35, z * 0.35, 3.0)) + o) + 0.3)
                r += s * max(0.0, 1 - (top - y) / reach)
            if bot is not None:
                r += max(0.0, 1 - (y - bot) / 0.4) * (0.45 + 0.55 * abs(noise.noise(Vector((x * 2.0, z * 2.0, 9.0)) + o)))
            r += 0.45 * max(0.0, noise.noise(Vector((x * 0.6, y * 0.6, z * 0.6)) + o))
            r = min(1.0, r * amt)
            c = col.data[li].color
            col.data[li].color = (c[0] * (1 - 0.1 * r), c[1] * (1 - 0.32 * r), c[2] * (1 - 0.5 * r), 1.0)
    return f


# ------------------------------------------------------------------------------------------------------------------
# INTERMODAL CONTAINERS (ISO 40 ft 12.19 x 2.59 x 2.44 and 20 ft 6.06): base at y 0, centred, length along x,
# door end +x. Corrugation comes from the container_side normal map; geometry carries the frame, castings, doors,
# lock bars, cams, hinges. kind: closed | dent | open (doors swung wide, cargo inside) | lite (distant/upper tiers).
# ------------------------------------------------------------------------------------------------------------------
CH, CW = 2.59, 2.44


def container_far():  # beyond the LOD distance: a shell with rails, door slab and bar strokes as single faces
    g = Geo(); h, w, l = CH / 2, CW / 2, 12.19 / 2
    g.box('paint', (0, 0, 0), (12.19, CH, CW))
    for sz in (-1, 1):
        for y in (h - 0.07, -h + 0.08): quad(g, 'steel', (0, y, sz * (w + 0.004)), (sz * 12.19, 0, 0), (0, 0.12, 0))
    for z in (-0.78, -0.25, 0.25, 0.78): quad(g, 'steel', (l + 0.004, 0, z), (0, 0, -0.05), (0, CH - 0.5, 0))
    quad(g, 'steel', (l + 0.004, 0, 0), (0, 0, -0.03), (0, CH - 0.4, 0))
    lift(g, h)
    return [g.build('container_far', maxlen=0, ground=True, grime=0.6, ao_dist=1.4)]


def container(L, kind, name):
    g = Geo(); h, w, l = CH / 2, CW / 2, L / 2; lite = kind == 'lite'; rnd = random.Random(int(L * 7) + len(kind))
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.box('paint', (sx * (l - 0.09), 0, sz * (w - 0.08)), (0.17, CH - (0.0 if lite else 0.236), 0.15))  # corner post
            for sy in () if lite else (-1, 1):
                g.box('steel', (sx * (l - 0.089), sy * (h - 0.059), sz * (w - 0.081)), (0.178, 0.118, 0.162))  # corner casting
    for sz in (-1, 1):
        g.box('paint', (0, h - 0.07, sz * (w - 0.07)), (L - 0.34, 0.14, 0.14))                     # top side rail
        g.box('paint', (0, -h + 0.08, sz * (w - 0.08)), (L - 0.34, 0.16, 0.16))                    # bottom side rail
    for sx in (-1, 1):
        g.box('paint', (sx * (l - 0.08), h - 0.1, 0), (0.16, 0.2, CW - 0.32))                      # end header
        g.box('paint', (sx * (l - 0.08), -h + 0.09, 0), (0.16, 0.18, CW - 0.32))                   # end sill
    if not lite: g.box('steel', (0, -h + 0.05, 0), (L - 0.34, 0.03, CW - 0.3))                     # floor pan
    g.box('paint', (-(l - 0.05), 0, 0), (0.03, CH - 0.36, CW - 0.32))                             # front end wall
    if kind in ('closed', 'dent'):  # single-skin side walls and a sagging roof, subdivided for the AO and dents
        dents = [(rnd.uniform(0.15, 0.85), rnd.uniform(0.25, 0.7), rnd.uniform(0.05, 0.13)) for _ in range(3)] if kind == 'dent' else []
        for sz in (-1, 1):
            def disp(u, v, p, sz=sz):
                e = min(1.0, 10 * u, 10 * (1 - u), 6 * v, 6 * (1 - v)); d = 0.0
                for (du, dv, a) in (dents if sz > 0 else dents[:1]):
                    d -= a * math.exp(-(((u - du) * L) ** 2 / 2.2 + ((v - dv) * CH) ** 2 / 0.7))
                return e * (d + 0.006 * noise.noise(Vector((p.x * 0.8, p.y * 0.8, sz * 5.0))))
            o = (-sz * (l - 0.17), -h + 0.16, sz * (w - 0.03))
            grid(g, 'paint', o, (sz * (L - 0.34), 0, 0), (0, CH - 0.32, 0), max(6, int(L / (0.8 if dents else 1.25))), 4 if dents else 3, disp)
        grid(g, 'paint', (-(l - 0.17), h - 0.035, w - 0.14), (L - 0.34, 0, 0), (0, 0, -(CW - 0.28)), max(4, int(L / 1.2)), 2,
             lambda u, v, p: -0.035 * math.sin(math.pi * u) * math.sin(math.pi * v))
    else:
        for sz in (-1, 1): g.box('paint', (0, 0, sz * (w - 0.045)), (L - 0.34, CH - 0.3, 0.03))
        g.box('paint', (0, h - 0.05, 0), (L - 0.34, 0.03, CW - 0.28))
    # door end: two leaves, four lock bars with cams, guides and handles, hinges
    if lite:
        g.box('paint', (l - 0.035, 0, 0), (0.035, CH - 0.38, 2.1))
        for z in (-0.78, -0.25, 0.25, 0.78): quad(g, 'steel', (l + 0.004, 0, z), (0, 0, -0.05), (0, CH - 0.5, 0))
    for sz in () if lite else (-1, 1):
        d = Geo()
        d.box('paint', (l - 0.035, 0, sz * 0.53), (0.035, CH - 0.38, 1.04))
        for zz in (0.25, 0.78):
            z = sz * zz
            d.rod('steel', (l + 0.03, -h + 0.2, z), (l + 0.03, h - 0.2, z), 0.024, seg=4, caps=False)
            d.box('steel', (l + 0.012, 0.6, z), (0.04, 0.06, 0.09))
            for sy in (-1, 1): d.box('steel', (l + 0.015, sy * (h - 0.27), z), (0.05, 0.1, 0.13))
            d.box('steel', (l + 0.062, -0.3, z - sz * 0.16), (0.025, 0.05, 0.34))
        if not lite:
            for y in (-0.92, 0.0, 0.92): d.box('steel', (l + 0.008, y, sz * (w - 0.2)), (0.045, 0.12, 0.16))
            if sz < 0: d.box('steel', (l + 0.002, 0.55, -0.5), (0.01, 0.18, 0.26))                   # CSC plate
        M = Matrix.Identity(4)
        if kind == 'open':
            hz = Vector((l - 0.03, 0, sz * 1.06)); M = Matrix.Translation(hz) @ Matrix.Rotation(-sz * 1.78, 4, 'Y') @ Matrix.Translation(-hz)
        merge(g, d, M)
    if kind not in ('open', 'lite'): g.box('steel', (l - 0.016, 0, 0), (0.02, CH - 0.42, 0.024))               # leaf seal gap
    if kind == 'open':  # timber floor and a part-unloaded cargo of crates and sacks
        g.box('plank', (0, -h + 0.17, 0), (L - 0.36, 0.03, CW - 0.32))
        for (x, y0, z, s, hh) in ((-l + 0.8, 0, -0.4, 1.0, 1.1), (-l + 0.9, 0, 0.55, 0.9, 0.9), (-l + 1.9, 0, -0.3, 1.0, 1.0), (-l + 0.8, 1.1, -0.35, 0.9, 0.8)):
            g.box('plank', (x, -h + 0.19 + y0 + hh / 2, z), (s, hh, s * 0.95), ry=rnd.uniform(-0.1, 0.1))
        for k in range(5): g.box('drum', (-l + 2.9 + rnd.uniform(0, 0.8), -h + 0.32 + (k // 3) * 0.22, -0.6 + (k % 3) * 0.55), (0.6, 0.24, 0.42), ry=rnd.uniform(-0.3, 0.3))
    lift(g, h)
    return [g.build(name, maxlen=1.3 if kind == 'open' else 0, sharp=35, ground=True, grime=0.6, ao_dist=1.4, nosub=("steel",),
                    extra=None if lite else wear(len(name), 1.0, top=CH - 0.16, bot=0.16))]


# ------------------------------------------------------------------------------------------------------------------
# RTG GANTRY CRANE at its map spot (centre x 0, z 2; legs at x +-11.5, z 2 +-7; girders at y 19..20.6). The hanging
# container, spreader and cables are separate (World.cranePivot); the headblock carrier's sheaves sit at x -7 / 1.
# ------------------------------------------------------------------------------------------------------------------
def crane():
    g = Geo(); cx, cz, span, dp, Ht = 0.0, 2.0, 11.5, 7.0, 19.0
    for sx in (-1, 1):
        x = cx + sx * span
        for sz in (-1, 1):
            z = cz + sz * dp
            g.lathe('yellow', (x, z), [(0.80, 1.3), (0.72, 10.0), (0.64, Ht + 0.05)], 4, phase=math.pi / 4, uv='box')
            g.lathe('hazard', (x, z), [(0.815, 1.3), (0.815, 2.9)], 4, phase=math.pi / 4, uv='box')
            g.box('yellow', (x, 1.0, z), (1.1, 0.6, 2.9)); g.box('steel', (x, 0.62, z), (0.5, 0.25, 2.5))
            for wz in (-0.9, 0.9):
                g.rod('rubber', (x - 0.42, 0.75, z + wz), (x + 0.42, 0.75, z + wz), 0.74, seg=16)
                g.rod('steel', (x - 0.44, 0.75, z + wz), (x + 0.44, 0.75, z + wz), 0.34, seg=10)
            g.box('steel', (x, 1.55, z + sz * 1.55), (0.9, 0.45, 0.35))
        g.box('yellow', (x, 1.9, cz), (1.2, 1.2, dp * 2 + 1))
        for k in range(-4, 5): g.box('yellow', (x, 1.9, cz + k * 1.45), (1.28, 1.28, 0.07))
        for sz in (-1, 1): g.box('hazard', (x + sx * 0.645, 1.9, cz + sz * 6.9), (0.02, 0.7, 1.4))
        for sz in (-1, 1):
            g.beam('yellow', (x, 2.5, cz + sz * 0.7), (x, Ht * 0.62, cz + sz * (dp - 0.6)), 0.5)
        g.beam('yellow', (x, Ht * 0.62, cz - dp + 0.6), (x, Ht * 0.62, cz + dp - 0.6), 0.45)
        g.beam('yellow', (x, Ht * 0.62 + 0.3, cz), (x, Ht - 0.1, cz + 4.5), 0.35)
        g.beam('yellow', (x, Ht * 0.62 + 0.3, cz), (x, Ht - 0.1, cz - 4.5), 0.35)
        g.rod('steel', (x - sx * 0.7, 3.2, cz + dp - 0.4), (x - sx * 1.4, 3.2, cz + dp - 0.4), 0.85, seg=16)    # cable reel
    for sz in (-1, 1):
        z = cz + sz * dp
        g.box('yellow', (cx, Ht + 0.8, z), (span * 2 + 2.6, 1.6, 1.4))
        for k in range(-6, 7): g.box('yellow', (cx + k * 1.9, Ht + 0.8, z + sz * 0.72), (0.09, 1.5, 0.05))
        g.box('steel', (cx, Ht + 1.68, z), (span * 2 + 2.2, 0.16, 0.22))
        g.box('grate', (cx, Ht + 1.63, z + sz * 1.25), (span * 2 + 2.4, 0.05, 1.0))
        for k in range(-6, 7): g.box('yellow', (cx + k * 2.0, Ht + 2.15, z + sz * 1.72), (0.05, 1.05, 0.05))
        for yy in (Ht + 2.66, Ht + 2.15): g.box('yellow', (cx, yy, z + sz * 1.72), (span * 2 + 2.4, 0.05, 0.05))
    for sx in (-1, 1): g.box('yellow', (cx + sx * span, Ht + 0.8, cz), (1.6, 1.6, dp * 2 - 1.4))
    # trolley (x -3): end trucks on the rails, hoist house and drum, the headblock carrier hung beneath
    tx = cx - 3
    for sx in (-1, 1): g.box('yellow', (tx + sx * 4.3, Ht + 2.2, cz), (0.7, 0.8, dp * 2 + 1.0))
    for sz in (-1, 1):
        g.box('yellow', (tx, Ht + 2.2, cz + sz * dp), (9.3, 0.8, 1.2))
        for sx in (-1, 1): g.rod('steel', (tx + sx * 3.6, Ht + 1.98, cz + sz * dp - 0.3), (tx + sx * 3.6, Ht + 1.98, cz + sz * dp + 0.3), 0.32, seg=12)
    g.box('yellow', (tx + 1.3, Ht + 3.4, cz), (4.4, 1.6, 4.4)); g.box('yellow', (tx + 1.3, Ht + 4.26, cz), (4.6, 0.12, 4.6))
    for k in range(5): g.box('steel', (tx + 3.52, Ht + 3.4, cz - 1.6 + k * 0.8), (0.04, 1.0, 0.5))
    g.rod('steel', (tx - 2.0, Ht + 3.0, cz - 2.3), (tx - 2.0, Ht + 3.0, cz + 2.3), 0.62, seg=16)
    g.box('yellow', (tx, Ht - 0.15, cz), (9.6, 0.5, 1.4))
    for sx in (-1, 1):
        g.box('yellow', (tx + sx * 4.3, Ht + 0.95, cz), (0.3, 2.1, 0.3))
        g.rod('steel', (tx + sx * 4, Ht - 0.45, cz - 0.45), (tx + sx * 4, Ht - 0.45, cz + 0.45), 0.3, seg=12)
    # machinery house on the east end
    mx = cx + 8.3
    g.box('yellow', (mx, Ht + 1.75, cz), (4.8, 0.3, dp * 2 + 1.0))
    g.box('tin', (mx, Ht + 3.1, cz), (4.2, 2.4, 10.4)); g.box('yellow', (mx, Ht + 4.36, cz), (4.5, 0.14, 10.8))
    g.box('steel', (mx - 2.11, Ht + 2.85, cz + 3.4), (0.04, 1.9, 0.9))
    for k in range(6): g.box('steel', (mx + 2.12, Ht + 3.3, cz - 3.5 + k * 1.4), (0.04, 0.9, 0.9))
    for k in (-1, 1): g.rod('steel', (mx + 1.0, Ht + 4.4, cz + k * 2.5), (mx + 1.0, Ht + 5.6, cz + k * 2.5), 0.16, seg=8)
    # operator cab hung under the seaward girder
    kx, ky, kz = cx + 2.2, Ht - 1.35, cz - dp + 1.6
    g.box('yellow', (kx, ky + 1.15, kz), (2.4, 0.14, 2.2)); g.box('yellow', (kx, ky - 1.15, kz), (2.4, 0.16, 2.2))
    for sx in (-1, 1):
        for sz in (-1, 1): g.box('yellow', (kx + sx * 1.14, ky, kz + sz * 1.04), (0.1, 2.2, 0.1))
        g.box('yellow', (kx + sx * 0.9, ky + 1.5, kz - 0.9), (0.14, 0.6, 0.14))
    g.box('glass', (kx, ky + 0.15, kz - 1.07), (2.2, 1.9, 0.03))
    for sx in (-1, 1): g.box('glass', (kx + sx * 1.15, ky + 0.15, kz), (0.03, 1.9, 2.0))
    g.box('glass', (kx, ky - 1.0, kz), (2.1, 0.03, 1.9))
    g.box('yellow', (kx, ky, kz + 1.08), (2.3, 2.2, 0.05))
    g.box('steel', (kx, ky - 0.6, kz - 0.6), (1.6, 0.5, 0.4)); g.box('rubber', (kx, ky - 0.65, kz + 0.2), (0.6, 0.6, 0.6))
    # caged ladder up the south-east leg and a rest platform
    lx, lz = cx + span, cz - dp - 1.0
    for s in (-1, 1): g.box('yellow', (lx + s * 0.22, (2.6 + Ht + 1.6) / 2, lz), (0.05, Ht - 1.0, 0.05))
    y = 2.8
    while y < Ht + 1.5: g.box('steel', (lx, y, lz), (0.44, 0.03, 0.03)); y += 0.35
    y = 4.8
    while y < Ht + 1.5:
        g.box('yellow', (lx, y, lz - 0.75), (0.9, 0.04, 0.04))
        for s in (-1, 1): g.box('yellow', (lx + s * 0.45, y, lz - 0.38), (0.04, 0.04, 0.75))
        y += 1.2
    for s in (-1, 0, 1): g.box('yellow', (lx + s * 0.45, (4.8 + Ht + 1.4) / 2, lz - 0.75 + abs(s) * 0.37), (0.04, Ht - 3.4, 0.04))
    g.box('grate', (lx, 10.0, lz - 0.3), (1.8, 0.05, 1.4))
    for y2 in (10.55, 11.05): g.box('yellow', (lx, y2, lz - 1.0), (1.8, 0.04, 0.04))
    for sx in (-1, 1): g.cyl('lamp', (cx + sx * span, cz - dp), Ht + 1.62, Ht + 2.0, 0.18, seg=10)
    return [g.build('crane', maxlen=0, sharp=40, ao_dist=2.5, grime=1.0, extra=wear(4, 0.5, bot=1.0, freq=2.0))]


def spreader():  # centred at y 0; hoist sheaves at x +-4 line up with the cables
    g = Geo()
    g.box('yellow', (0, 0, 0), (3.2, 0.6, 2.5))
    for sz in (-1, 1): g.box('yellow', (0, 0.0, sz * 0.85), (12.0, 0.38, 0.36))
    for sx in (-1, 1):
        g.box('yellow', (sx * 5.95, 0, 0), (0.5, 0.45, 2.6))
        for sz in (-1, 1):
            g.box('steel', (sx * 5.95, -0.32, sz * 1.08), (0.36, 0.22, 0.36))
            g.box('hazard', (sx * 6.3, -0.3, sz * 1.08), (0.08, 0.55, 0.4), rz=sx * 0.35)
        g.box('yellow', (sx * 4, 0.42, 0), (0.6, 0.3, 1.9))
        g.rod('steel', (sx * 4, 0.55, -0.35), (sx * 4, 0.55, 0.35), 0.22, seg=10)
    g.box('steel', (0, 0.55, 0), (2.4, 0.5, 1.6))
    return [g.build('spreader', maxlen=0, ground=False, grime=0, ao_dist=1.0)]


# ------------------------------------------------------------------------------------------------------------------
# REACH STACKER (local: base centre, boom forward +z). Chassis fits the old 3.2 x 7.4 collider footprint.
# ------------------------------------------------------------------------------------------------------------------
def stacker():
    g = Geo()
    g.box('yellow', (0, 1.35, 0.2), (3.2, 1.3, 7.0)); g.box('steel', (0, 0.62, 0.2), (2.4, 0.3, 6.4))
    g.box('hazard', (0, 1.0, 3.71), (3.0, 0.35, 0.02)); g.box('steel', (0, 0.85, 3.75), (3.1, 0.3, 0.12))
    for sx in (-1, 1):
        for zz, xs in ((2.4, (1.25, 1.95)), (-2.2, (1.6,))):
            for x0 in xs:
                g.rod('rubber', (sx * x0 - 0.34, 0.9, zz), (sx * x0 + 0.34, 0.9, zz), 0.9, seg=18)
                g.rod('steel', (sx * x0 - 0.36, 0.9, zz), (sx * x0 + 0.36, 0.9, zz), 0.42, seg=10)
            g.box('yellow', (sx * 1.6, 1.95, zz), (1.5 if zz > 0 else 0.9, 0.08, 1.9))
    g.box('yellow', (0, 2.45, -2.75), (3.1, 1.3, 1.9)); g.box('yellow', (0, 3.16, -2.75), (2.9, 0.12, 1.7))
    g.box('steel', (0, 2.45, -3.71), (2.4, 0.9, 0.04))
    for k in range(6): g.box('steel', (0, 2.1 + k * 0.14, -3.74), (2.3, 0.04, 0.03))
    for sx in (-1, 1):
        for k in range(4): g.box('steel', (sx * 1.56, 2.6, -3.3 + k * 0.3), (0.02, 0.5, 0.12))
    g.rod('steel', (1.1, 3.1, -2.2), (1.1, 4.1, -2.2), 0.07, seg=8)
    g.box('red', (0, 2.0, -3.73), (2.9, 0.2, 0.03))
    cx, cz = -0.95, 0.7  # cab
    g.box('yellow', (cx, 2.15, cz), (1.5, 0.3, 2.0)); g.box('yellow', (cx, 4.27, cz), (1.7, 0.12, 2.2))
    for sx in (-1, 1):
        for sz in (-1, 1): g.box('yellow', (cx + sx * 0.7, 3.25, cz + sz * 0.95), (0.08, 1.95, 0.08))
    g.box('glass', (cx, 3.3, cz + 0.97), (1.35, 1.75, 0.03)); g.box('glass', (cx, 3.3, cz - 0.97), (1.35, 1.75, 0.03))
    g.box('glass', (cx - 0.72, 3.3, cz), (0.03, 1.75, 1.8)); g.box('glass', (cx + 0.72, 3.3, cz), (0.03, 1.75, 1.8))
    g.box('yellow', (cx, 2.55, cz), (1.44, 0.5, 1.86))
    g.box('rubber', (cx, 2.95, cz - 0.3), (0.55, 0.6, 0.55)); g.box('steel', (cx + 0.2, 3.0, cz + 0.6), (0.9, 0.35, 0.3))
    for k in range(3): g.box('steel', (cx - 0.78, 0.7 + k * 0.45, cz - 0.4), (0.35, 0.04, 0.45))
    g.rod('steel', (cx - 0.75, 3.8, cz + 0.95), (cx - 1.05, 3.6, cz + 1.15), 0.025, seg=4)
    g.box('steel', (cx - 1.08, 3.45, cz + 1.18), (0.06, 0.3, 0.18))
    g.cyl('lamp', (cx, cz), 4.33, 4.5, 0.09, seg=8)
    for sx in (-1, 1): g.box('lamp', (cx + sx * 0.5, 4.15, cz + 1.12), (0.18, 0.1, 0.04))
    # boom: outer box, telescopic inner, lift cylinders; spreader head with rotator
    a, b = Vector((0.55, 2.77, -1.9)), Vector((0.55, 6.43, 6.3))
    g.beam('yellow', tuple(a), tuple(a.lerp(b, 0.72)), 0.9, 0.95)
    g.beam('yellow', tuple(a.lerp(b, 0.6)), tuple(b), 0.7, 0.72)
    g.box('steel', (0.55, 2.5, -1.9), (1.1, 0.5, 0.6))
    for sx in (-1, 1):
        p0, p1 = Vector((0.55 + sx * 0.62, 1.95, 1.3)), a.lerp(b, 0.42) + Vector((sx * 0.62, -0.2, 0))
        g.rod('yellow', tuple(p0), tuple(p0.lerp(p1, 0.6)), 0.17, seg=10)
        g.rod('steel', tuple(p0.lerp(p1, 0.5)), tuple(p1), 0.1, seg=8)
    g.box('steel', (0.55, 6.1, 6.45), (0.8, 0.5, 0.8))
    g.box('yellow', (0.55, 5.75, 6.45), (6.0, 0.35, 0.55)); g.box('yellow', (0.55, 5.75, 6.45), (2.0, 0.5, 2.4))
    for sx in (-1, 1):
        g.box('yellow', (0.55 + sx * 2.95, 5.75, 6.45), (0.35, 0.4, 2.4))
        for sz in (-1, 1): g.box('steel', (0.55 + sx * 2.95, 5.45, 6.45 + sz * 1.08), (0.3, 0.2, 0.3))
    return [g.build('stacker', maxlen=0, sharp=40, ao_dist=1.6, grime=0.8, extra=wear(9, 0.6, bot=0.4, freq=2.0))]


# ------------------------------------------------------------------------------------------------------------------
# GATEHOUSE: check-in booth on a low traffic island, the barrier boom left raised (local: booth centre, door +z)
# ------------------------------------------------------------------------------------------------------------------
def gatehouse():
    g = Geo(); bw, bd = 3.2, 2.4
    g.box('concrete', (0.9, 0.05, 0), (7.4, 0.1, 3.8))
    for sz in (-1, 1): g.box('yellow', (0.9, 0.101, sz * 1.84), (7.4, 0.004, 0.12))
    g.box('white', (0, 0.62, 0), (bw, 1.0, bd)); g.box('steel', (0, 0.13, 0), (bw + 0.06, 0.06, bd + 0.06))
    g.box('steel', (0, 1.14, 0), (bw + 0.06, 0.06, bd + 0.06))
    for sx in (-1, 1):
        for sz in (-1, 1): g.box('steel', (sx * (bw / 2 - 0.04), 1.9, sz * (bd / 2 - 0.04)), (0.09, 1.55, 0.09))
    for sz in (-1, 1):
        g.box('glass', (0, 1.88, sz * (bd / 2 - 0.02)), (bw - 0.1, 1.45, 0.02))
        g.box('steel', (0, 1.88, sz * (bd / 2 - 0.02)), (0.06, 1.45, 0.05))
    for sx in (-1, 1): g.box('glass', (sx * (bw / 2 - 0.02), 1.88, 0), (0.02, 1.45, bd - 0.1))
    g.box('white', (0.85, 1.35, bd / 2 + 0.01), (0.86, 2.5, 0.04)); g.box('glass', (0.85, 1.9, bd / 2 + 0.035), (0.6, 0.9, 0.02))
    g.box('steel', (0.55, 1.15, bd / 2 + 0.06), (0.04, 0.04, 0.14))
    g.box('steel', (0, 2.74, 0), (bw + 0.9, 0.2, bd + 0.9)); g.box('white', (0, 2.62, 0), (bw + 0.92, 0.1, bd + 0.92))
    g.box('lamp', (0, 2.56, 0), (1.0, 0.02, 0.4))
    g.box('steel', (-bw / 2 - 0.25, 1.95, -0.3), (0.5, 0.55, 0.8))
    for k in range(5): g.box('void', (-bw / 2 - 0.505, 1.95, -0.6 + k * 0.15), (0.01, 0.45, 0.04))
    g.box('steel', (0, 1.05, -bd / 2 + 0.35), (bw - 0.3, 0.05, 0.6)); g.box('void', (-0.4, 1.3, -bd / 2 + 0.3), (0.5, 0.35, 0.05))
    g.box('rubber', (0.4, 0.65, -0.1), (0.5, 0.55, 0.5))
    g.box('yellow', (0, 3.15, bd / 2 + 0.3), (2.2, 0.55, 0.08)); g.box('void', (0, 3.15, bd / 2 + 0.345), (1.8, 0.3, 0.01))
    for s in (-1, 1): g.box('steel', (s * 0.8, 2.95, bd / 2 + 0.3), (0.05, 0.3, 0.05))
    px = 3.4  # barrier post and raised boom
    g.box('yellow', (px, 0.6, -1.2), (0.45, 1.0, 0.45)); g.box('steel', (px, 1.12, -1.2), (0.5, 0.06, 0.5))
    g.beam('hazard', (px, 1.05, -1.0), (px + 4.4 * math.cos(1.25), 1.05 + 4.4 * math.sin(1.25), -1.0), 0.1, 0.12)
    g.box('steel', (px - 0.25, 1.05, -1.0), (0.6, 0.2, 0.15))
    for x in (-2.0, 4.3):
        g.cyl('yellow', (x, 1.4), 0.1, 1.1, 0.1, seg=10); g.cyl('void', (x, 1.4), 0.85, 0.95, 0.105, seg=10)
    return [g.build('gatehouse', maxlen=1.0, ao_dist=1.6, grime=0.8)]


# ------------------------------------------------------------------------------------------------------------------
# QUAY EDGE (world): wall face down into the water, kerb coping painted yellow, fenders on chains, ladders, bollards.
# Broken at the pier mouth (x +-6.3). Bollard spots are mirrored in terminal.js colliders.
# ------------------------------------------------------------------------------------------------------------------
BOLLARDS = [x for x in range(-118, 119, 12) if abs(x) > 9 and abs(abs(x) - 30) > 5]


def quay():
    g = Geo()
    for a, b in ((-132, -6.3), (6.3, 132)):
        m, L = (a + b) / 2, b - a
        grid(g, 'concrete', (b, -4.4, -60.05), (a - b, 0, 0), (0, 4.4, 0), int(L / 4), 3)   # wall face (vertices carry the stains)
        g.box('concrete', (m, -2.21, -59.2), (L, 4.4, 1.5))
        g.box('concrete', (m, 0.11, -59.56), (L, 0.22, 0.9)); g.box('yellow', (m, 0.222, -59.56), (L, 0.004, 0.9))
        x = a + 4
        while x < b - 1:
            quad(g, 'void', (x, -2.0, -60.055), (-0.03, 0, 0), (0, 4.0, 0)); x += 8
    for x in range(-125, 126, 10):
        if abs(x) < 10 or abs(abs(x) - 30) < 5: continue
        g.rod('rubber', (x - 1.1, -0.75, -60.55), (x + 1.1, -0.75, -60.55), 0.45, seg=14)
        for s in (-1, 1): g.rod('steel', (x + s * 0.9, -0.32, -60.62), (x + s * 0.9, 0.05, -60.1), 0.03, seg=4, caps=False)
    for x in range(-120, 121, 10):
        if abs(x) < 10 or abs(abs(x) - 30) < 5: continue
        g.box('rubber', (x, -1.2, -60.2), (0.35, 2.0, 0.3))
    for x in (-90, -50, 50, 90):
        for s in (-1, 1):
            g.box('steel', (x + s * 0.22, -1.6, -60.15), (0.05, 3.6, 0.05)); g.rod('steel', (x + s * 0.22, 0.2, -60.15), (x + s * 0.22, 1.0, -59.6), 0.03, seg=6)
        for k in range(10): g.box('steel', (x, -3.2 + k * 0.33, -60.17), (0.44, 0.03, 0.03))
    for x in BOLLARDS:
        g.lathe('steel', (x, -58.75), [(0.36, 0.0), (0.36, 0.07), (0.21, 0.09), (0.19, 0.5), (0.27, 0.58), (0.27, 0.66), (0.0, 0.68)], 14, uv='box')
        g.lathe('yellow', (x, -58.75), [(0.275, 0.6), (0.275, 0.67), (0.0, 0.69)], 14, uv='box')
    return [g.build('quay', maxlen=0, ao_dist=2.0, grime=0.4, extra=wear(2, 0.7, top=0.0, freq=0.6))]


# ------------------------------------------------------------------------------------------------------------------
# PIER 9 (world): plank deck (top just under y 0) on stringers, pile caps and piles; railings broken at the two
# barrier spots (-5.9,-72) (5.9,-86); lamp posts; the reactor housing around (0,-92) - canopy, back wall,
# transformer cabinets, conduits - clear of the reactor's 3 m collider and its interact spot at z -89.8.
# ------------------------------------------------------------------------------------------------------------------
PIER_LAMPS = [(-5.75, -65.0), (5.75, -70.0), (-5.75, -80.0), (5.75, -78.0)]
REACTOR_CABS = [(-4.3, -92.5), (4.3, -92.5)]
REACTOR_COLS = [(sx * 2.7, z) for sx in (-1, 1) for z in (-94.6, -89.4)]


def pier():
    g = Geo(); rnd = random.Random(9); z0, z1 = -59.0, -95.9
    z = z0
    while z - 0.27 > z1:
        g.box('plank', (rnd.uniform(-0.04, 0.04), -0.045 + rnd.uniform(-0.008, 0.0), z - 0.13), (12.0 + rnd.uniform(-0.08, 0.08), 0.08, 0.255))
        z -= 0.28
    zm, zl = (z0 + z1) / 2, z0 - z1
    for x in (-5.4, -2.7, 0, 2.7, 5.4): g.box('plankDark', (x, -0.27, zm), (0.3, 0.36, zl))
    z = -61.0
    while z >= -95.5:
        g.box('plankDark', (0, -0.63, z), (12.8, 0.38, 0.4))
        for x in (-6.1, -2.0, 2.0, 6.1):
            g.cyl('plankDark', (x, z), -5.0, -0.44, 0.2, seg=8, caps=False)
            g.cyl('algae', (x, z), -2.3, -1.4, 0.215, seg=8, caps=False)
        if z > -93:
            for sx in (-1, 1): g.beam('plankDark', (sx * 6.32, -0.85, z), (sx * 6.32, -3.2, z - 3.6), 0.14)
        z -= 4.0
    for sx in (-1, 1): g.box('plankDark', (sx * 5.95, 0.08, zm), (0.26, 0.2, zl))
    gaps = {-1: [(-72, 1.5)], 1: [(-86, 1.5)]}  # railings as segments so the barrier gaps stay open
    for sx in (-1, 1):
        zs = [z for z in [-59.6 - 2.0 * k for k in range(19)] if all(abs(z - c) > r for c, r in gaps[sx])]
        x = sx * 5.95
        for z in zs: g.box('steel', (x, 0.66, z), (0.06, 0.92, 0.06))
        for a, b in zip(zs, zs[1:]):
            if abs(a - b) > 2.1: continue
            for yy in (1.1, 0.62): g.rod('steel', (x, yy, a), (x, yy, b), 0.03, seg=6, caps=False)
    for k in range(7): g.box('steel', (-5.4 + k * 1.8, 0.66, -95.55), (0.06, 0.92, 0.06))
    for yy in (1.1, 0.62): g.rod('steel', (-5.95, yy, -95.55), (5.95, yy, -95.55), 0.03, seg=6, caps=False)
    for (x, z) in PIER_LAMPS:
        s = 1 if x < 0 else -1
        g.cyl('steel', (x, z), 0.18, 5.2, 0.07, seg=8, r1=0.05); g.cyl('steel', (x, z), 0.18, 0.5, 0.12, seg=8)
        g.beam('steel', (x, 5.1, z), (x + s * 1.0, 5.25, z), 0.05)
        g.box('steel', (x + s * 1.1, 5.2, z), (0.5, 0.14, 0.26)); g.box('lamp', (x + s * 1.1, 5.12, z), (0.42, 0.02, 0.2))
    rx, rz = 0.0, -92.0  # reactor housing
    for (x, z) in REACTOR_COLS: g.box('yellow', (x, 2.25, z), (0.26, 4.5, 0.26)); g.box('hazard', (x, 0.6, z), (0.28, 1.0, 0.28))
    for sx in (-1, 1): g.box('yellow', (sx * 2.7, 4.6, rz), (0.3, 0.36, 5.7))
    for z in (-94.6, -89.4): g.box('yellow', (rx, 4.6, z), (5.8, 0.36, 0.3))
    for k in range(5): g.box('steel', (rx - 2.2 + k * 1.1, 4.86, rz), (0.12, 0.16, 5.6))
    g.box('tin', (rx, 4.97, rz - 0.1), (6.4, 0.05, 6.2), rx=0.04, uv=('plan', (1, 0, 0), (0, 0, 1)))
    g.box('tin', (rx, 2.25, -94.85), (5.4, 4.5, 0.06))
    for k in (-1.3, 0, 1.3): g.rod('rust', (rx + k, 0.3, -94.65), (rx + k, 4.5, -94.65), 0.09, seg=6)
    g.box('steel', (rx, 4.3, -94.6), (5.2, 0.12, 0.4))
    for (x, z) in REACTOR_CABS:
        s = 1 if x > 0 else -1
        g.box('steel', (x, 1.0, z), (1.1, 2.0, 1.8)); g.box('steel', (x, 2.04, z), (1.2, 0.08, 1.9))
        for k in range(7): g.box('steel', (x + s * 0.62, 1.0, z - 0.75 + k * 0.25), (0.14, 1.5, 0.04))
        g.box('hazard', (x - s * 0.56, 1.3, z), (0.02, 0.35, 0.5))
        g.rod('rust', (x - s * 0.55, 0.35, z + 0.2), (rx + s * 1.5, 0.35, z + 0.2), 0.13, seg=8)
        g.rod('rust', (x - s * 0.55, 1.6, z - 0.4), (rx + s * 1.3, 4.3, -94.3), 0.07, seg=6)
    for (c, sz) in (((rx, -94.3), (4.8, 0.25)), ((rx, -89.7), (4.8, 0.25)), ((-2.28, rz), (0.25, 4.6)), ((2.28, rz), (0.25, 4.6))):
        g.box('hazard', (c[0], 0.004, c[1]), (sz[0], 0.008, sz[1]))
    return [g.build('pier', maxlen=0, sharp=40, ao_dist=1.6, grime=0.5, extra=wear(6, 0.6, bot=-1.6, freq=1.5))]


# ------------------------------------------------------------------------------------------------------------------
# CONTAINER SHIP (local: waterline y 0, length 200 along x, bow +x). Lofted hull, hatch covers and container
# stacks, lashing bridges, accommodation block and funnel aft, forecastle breakwater. Scaled per instance.
# ------------------------------------------------------------------------------------------------------------------
def ship(far=False):
    g = Geo(); rnd = random.Random(21); L, B, D, T = 200.0, 32.0, 10.0, 9.0
    def half(t):
        if t > 0.78: return B / 2 * max(0.02, (1 - t) / 0.22) ** 0.55
        if t < 0.1: return B / 2 * (0.86 + 1.4 * t)
        return B / 2
    def fine(t):
        if t > 0.72: return 1 - min(1.0, (t - 0.72) / 0.28) * 0.8
        if t < 0.14: return 1 - (0.14 - t) / 0.14 * 0.55
        return 1.0
    prof = [(1.0, 1.0), (1.0, 0.55), (1.0, 0.25), (0.98, 0.12), (0.9, 0.04), (0.72, 0.008), (0.4, 0.0)]
    ts = [k / 30 for k in range(30)] + [0.985, 0.995]
    rings = []
    for t in ts:
        x = -L / 2 + t * L; b = half(t); f = fine(t)
        top = D + 3.2 * max(0.0, (t - 0.8) / 0.2) ** 2
        keel = -T + 5.5 * max(0.0, (t - 0.9) / 0.1) ** 2 + 6.0 * max(0.0, (0.05 - t) / 0.05)
        pts = [(b * bf * (f + (1 - f) * hf ** 1.4), keel + (top - keel) * hf) for bf, hf in prof]
        ring = [(x, y, -zz) for zz, y in pts] + [(x, y, zz) for zz, y in reversed(pts)]
        rings.append((g.verts(ring), len(ring)))
    def face_out(idx, ref):  # wind each face away from a reference point inside the hull
        P = [Vector(g.V[i]) for i in idx]; n = (P[1] - P[0]).cross(P[2] - P[0])
        if n.length < 1e-9 and len(P) > 3: n = (P[2] - P[0]).cross(P[3] - P[0])
        c = sum(P, Vector()) / len(P); return (idx if n.dot(c - ref) >= 0 else idx[::-1]), c
    for (a, n), (b, _) in zip(rings, rings[1:]):
        for j in range(n - 1):
            q, c = face_out((a + j, b + j, b + j + 1, a + j + 1), Vector((g.V[a + j][0], 0.5, 0)))
            g.face(q, 'hullRed' if c.y < 0.4 else 'hull')
        q, c = face_out((a, a + n - 1, b + n - 1, b), Vector((g.V[a][0], -5, 0)))
        g.face(q, 'deck')
    for (a, n), sgn in ((rings[0], -1), (rings[-1], 1)):
        q, c = face_out(tuple(range(a, a + n)), Vector((g.V[a][0] - sgn * 5, 0.5, 0)))
        g.face(q, 'hull')
    cols = ['cA', 'cB', 'cC', 'cD', 'cE', 'cF']
    x = -L / 2 + 40
    while x < L / 2 - 30:
        t = (x + L / 2) / L; hb = min(half(t + 6 / L), half(t)) - 1.2
        g.box('deck', (x, D + 0.35, 0), (12.8, 0.7, 2 * hb))
        mid = 1 - abs(t - 0.5) * 1.4
        for r in range(-6, 6):
            zc = (r + 0.5) * 2.5
            if abs(zc) + 1.25 > hb or rnd.random() < 0.06: continue
            tiers = max(1, int(2 + mid * 5 + rnd.uniform(-1.6, 1.6)))
            if far: g.box(rnd.choice(cols), (x, D + 0.7 + tiers * 1.3, zc), (12.19, tiers * 2.6 - 0.06, 2.42)); continue
            for k in range(tiers):
                g.box(rnd.choice(cols), (x, D + 0.7 + k * 2.6 + 1.27, zc), (12.19, 2.54, 2.42))
        g.box('steel', (x - 6.7, D + 3.2, 0), (0.35, 5.0, 2 * hb + 1)); g.box('steel', (x - 6.7, D + 5.6, 0), (1.6, 0.2, 2 * hb + 1))
        x += 13.4
    ax = -L / 2 + 22  # accommodation block, bridge, funnel, masts
    for k in range(6):
        y0 = D + k * 2.9; wdt = 26 - k * 0.8
        g.box('white', (ax, y0 + 1.45, 0), (14 - k * 0.3, 2.9, wdt))
        g.box('win', (ax + 7 - k * 0.15 + 0.01, y0 + 1.6, 0), (0.02, 0.9, wdt - 3))
        g.box('steel', (ax, y0 + 2.92, 0), (14.4 - k * 0.3, 0.08, wdt + 0.4))
    yb = D + 6 * 2.9
    g.box('white', (ax + 1, yb + 1.6, 0), (11, 3.2, 34)); g.box('win', (ax + 6.51, yb + 1.9, 0), (0.02, 1.3, 32))
    g.box('steel', (ax + 1, yb + 3.3, 0), (11.6, 0.2, 34.6))
    g.rod('steel', (ax - 2, yb + 3.4, 0), (ax - 2, yb + 11, 0), 0.25, seg=8); g.box('steel', (ax - 2, yb + 9, 0), (0.3, 0.3, 5))
    g.cyl('lamp', (ax - 2, 0), yb + 11, yb + 11.4, 0.2, seg=8)
    fx = -L / 2 + 9
    g.box('hull', (fx, D + 9, 0), (7, 18, 9)); g.box('red', (fx, D + 15.5, 0), (7.05, 2.4, 9.05))
    for s in (-1, 1): g.rod('steel', (fx + 1, D + 17, s * 1.4), (fx + 1, D + 20, s * 1.4), 0.5, seg=10)
    bx = L / 2 - 22
    for s in (-1, 1): g.beam('white', (bx, D + 4.4, s * 0.2), (bx - 4, D + 4.4, s * 12.5), 0.4, 3.0)
    for s in (-1, 1): g.cyl('steel', (L / 2 - 12, s * 4), D + 3.2, D + 4.4, 0.9, seg=12)
    g.rod('steel', (L / 2 - 8, D + 3.2, 0), (L / 2 - 8, D + 11, 0), 0.2, seg=6); g.cyl('lamp', (L / 2 - 8, 0), D + 11, D + 11.3, 0.18, seg=8)
    return [g.build('ship_far' if far else 'ship', maxlen=0, sharp=40, ground=False, grime=0, ao_dist=6.0)]


# ------------------------------------------------------------------------------------------------------------------
# SHIP-TO-SHORE CRANE (local: portal centre, boom out over the water toward -z). Distant dressing.
# ------------------------------------------------------------------------------------------------------------------
def sts():
    g = Geo()
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.lathe('red', (sx * 9, sz * 8), [(1.05, 1.5), (0.85, 44)], 4, phase=math.pi / 4, uv='box')
            g.box('steel', (sx * 9, 0.75, sz * 8), (1.6, 1.5, 3.6))
        for y in (14, 30): g.box('red', (sx * 9, y, 0), (1.2, 1.4, 15.6))
        for sz in (-1, 1): g.beam('white', (sx * 9, 14.5, -sz * 7.2), (sx * 9, 29.5, sz * 7.2), 0.55)
        g.beam('white', (sx * 9, 1.6, -7.2), (sx * 9, 13.5, 0), 0.5); g.beam('white', (sx * 9, 1.6, 7.2), (sx * 9, 13.5, 0), 0.5)
    for sz in (-1, 1): g.box('red', (0, 43.5, sz * 8), (19.6, 2.0, 1.7))
    for sx in (-1, 1):
        g.box('red', (sx * 3.2, 46.3, -26), (1.4, 2.6, 60)); g.box('red', (sx * 3.2, 46.3, 18), (1.4, 2.6, 28))
        g.beam('red', (sx * 8.6, 44.5, 7.5), (sx * 2.6, 70, 2), 1.2); g.beam('red', (sx * 8.6, 44.5, -7.5), (sx * 2.6, 70, 2), 1.2)
        g.rod('steel', (sx * 2.6, 70, 2), (sx * 3.2, 47.6, -55), 0.22, seg=6); g.rod('steel', (sx * 2.6, 70, 2), (sx * 3.2, 47.6, 31), 0.22, seg=6)
    for z in range(-54, 32, 6): g.box('white', (0, 45.3, z), (6.4, 0.35, 0.35))
    g.box('red', (0, 70.6, 2), (6.6, 1.2, 1.8)); g.box('white', (0, 50, 22), (9, 4.5, 10)); g.box('steel', (0, 52.3, 22), (9.4, 0.2, 10.4))
    g.box('white', (0, 48.6, -30), (8, 2.0, 6)); g.box('white', (2.6, 43.7, -27.5), (2.6, 2.6, 3)); g.box('win', (2.6, 43.9, -29.02), (2.2, 1.2, 0.02))
    for s in (-1, 1): g.rod('steel', (s * 1.5, 47.5, -30), (s * 1.5, 22, -30), 0.06, seg=4, caps=False)
    g.box('yellow', (0, 21.8, -30), (12, 0.5, 2.6))
    for p in ((0, 71.3, 2), (0, 47.8, -56)): g.cyl('lamp', (p[0], p[2]), p[1], p[1] + 0.5, 0.3, seg=8)
    return [g.build('sts', maxlen=0, sharp=40, ground=False, grime=0, ao_dist=4.0)]


def mast():  # high-mast flood light, 16 m (local base centre)
    g = Geo()
    g.box('concrete', (0, 0.15, 0), (1.0, 0.3, 1.0))
    g.lathe('steel', (0, 0), [(0.28, 0.3), (0.24, 0.5), (0.18, 4.0), (0.12, 16.0)], 10, uv='box', cap_top=True)
    g.box('steel', (0, 1.0, 0.22), (0.2, 0.45, 0.05))
    g.box('steel', (0, 16.05, 0), (3.0, 0.16, 0.3)); g.box('steel', (0, 16.05, 0), (0.3, 0.16, 1.6))
    for (x, z, ry) in ((-1.2, 0, 0), (-0.4, 0.2, 0), (0.4, -0.2, 0), (1.2, 0, 0), (0, 0.65, P2), (0, -0.65, -P2)):
        g.box('steel', (x, 15.75, z), (0.6, 0.32, 0.38), ry=ry, rx=0.35)
        g.box('lamp', (x, 15.57, z), (0.5, 0.02, 0.3), ry=ry, rx=0.35)
    return [g.build('mast', maxlen=0, ao_dist=1.0, grime=0.6)]


def jersey():  # 3.6 m concrete jersey barrier (local base centre, long along x)
    g = Geo()
    g.prism('concrete', [(-0.4, 0), (0.4, 0), (0.4, 0.08), (0.2, 0.32), (0.13, 1.05), (-0.13, 1.05), (-0.2, 0.32), (-0.4, 0.08)], -1.8, 1.8)
    for s in (-1, 1):
        for x in (-0.9, 0.9): quad(g, 'void', (x, 0.04, s * 0.402), (s * 0.45, 0, 0), (0, 0.06, 0))
        g.rod('steel', (s * 1.2, 1.05, -0.06), (s * 1.2, 1.05, 0.06), 0.06, seg=6)
        g.box('yellow', (s * 1.55, 0.75, 0.165), (0.2, 0.08, 0.03), rx=-0.07)
    return [g.build('jersey', maxlen=0.6, ao_dist=0.8, grime=0.5, extra=wear(3, 0.5, bot=0.0, freq=3.0))]


def drum():  # 200 l steel drum (local base centre)
    g = Geo()
    g.lathe('drum', (0, 0), [(0.0, 0.0), (0.29, 0.0), (0.3, 0.04), (0.3, 0.27), (0.315, 0.29), (0.3, 0.31), (0.3, 0.57),
                             (0.315, 0.59), (0.3, 0.61), (0.3, 0.85), (0.288, 0.88), (0.0, 0.88)], 12, uv='box')
    g.cyl('steel', (0.15, 0.1), 0.88, 0.9, 0.04, seg=8); g.cyl('steel', (-0.17, -0.05), 0.88, 0.895, 0.025, seg=6)
    return [g.build('drum', maxlen=0, ao_dist=0.6, grime=0.3, extra=wear(8, 0.9, top=0.9, bot=0.0, freq=4.0))]


JOBS = {'container': lambda: container(12.19, 'closed', 'container'), 'container_dent': lambda: container(12.19, 'dent', 'container_dent'),
        'container20': lambda: container(6.06, 'closed', 'container20'), 'container_open': lambda: container(6.06, 'open', 'container_open'),
        'container_lite': lambda: container(12.19, 'lite', 'container_lite'), 'container_far': container_far,
        'crane': crane, 'spreader': spreader, 'stacker': stacker, 'gatehouse': gatehouse, 'quay': quay, 'pier': pier,
        'ship': ship, 'ship_far': lambda: ship(True), 'sts': sts, 'mast': mast, 'jersey': jersey, 'drum': drum}
os.makedirs(OUT, exist_ok=True)
for n in (NAMES or list(JOBS)):
    reset()
    export(n, JOBS[n]())
