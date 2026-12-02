"""charlib: sculpt-style characters for Blender scripts (blender -b --factory-startup --python <script>).

A character is clay: an ordered list of signed-distance ops in Blender metres (Z up, front = -Y = game +Z):
  add (smooth union, with a material), sub (smooth carve), paint (recolour a volume), disp (push the surface in/out)
and garment solids (an offset of a loose "form" clipped to a region). Meshing is a sparse narrow-band evaluation into an
OpenVDB level set (Blender ships the openvdb module) and its quad mesher: the whole figure at 2 mm, head and hands at 1 mm.
Those dense meshes are baked onto a decimated game mesh (colour with AO, roughness/metal, tangent normal), skinned by
body part to the game's humanoid joints (characters.js buildHumanoid) and written as one GLB.
"""
import os, sys, math, time
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import openvdb as vdb

F32 = np.float32
def log(*a): print('[charlib %6.1fs]' % (time.time() - T0), *a, flush=True)
T0 = time.time()

# ------------------------------------------------------------------ noise
_rs = np.random.RandomState(1234)
_PERM = np.concatenate([_rs.permutation(256)] * 2).astype(np.int32)
_GRAD = np.array([[1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
                  [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1]], F32)
def perlin(P):
    """3D gradient noise, about -1..1, unit feature size."""
    P = np.asarray(P, F32); Pi = np.floor(P); f = (P - Pi).astype(F32); Pi = Pi.astype(np.int32) & 255
    u = f * f * f * (f * (f * 6 - 15) + 10)
    X, Y, Z = Pi[:, 0], Pi[:, 1], Pi[:, 2]; x, y, z = f[:, 0], f[:, 1], f[:, 2]
    def g(i, j, k):
        h = _PERM[_PERM[_PERM[X + i] + Y + j] + Z + k] % 12; G = _GRAD[h]
        return G[:, 0] * (x - i) + G[:, 1] * (y - j) + G[:, 2] * (z - k)
    l = lambda a, b, t: a + (b - a) * t
    return l(l(l(g(0, 0, 0), g(1, 0, 0), u[:, 0]), l(g(0, 1, 0), g(1, 1, 0), u[:, 0]), u[:, 1]),
             l(l(g(0, 0, 1), g(1, 0, 1), u[:, 0]), l(g(0, 1, 1), g(1, 1, 1), u[:, 0]), u[:, 1]), u[:, 2]) * 1.4
def fbm(P, scale, octaves=3, seed=0.0):
    P = np.asarray(P, F32) * scale + seed; s, a, t = 0.0, 1.0, 0.0
    for _ in range(octaves): s = s + a * perlin(P); t += a; P = P * 2.03 + 17.1; a *= 0.5
    return s / t

def ss(e0, e1, x):   # smoothstep
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
def rotm(rx=0.0, ry=0.0, rz=0.0):
    return np.array(Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_matrix(), F32)
def V3(v): return np.asarray(v, F32)
def nrm(v): v = V3(v); return v / np.linalg.norm(v)
BIG = 50.0

# ------------------------------------------------------------------ primitives (callable: P (N,3) -> signed distance)
class Prim:
    lo = V3((-BIG,) * 3); hi = V3((BIG,) * 3)
class Sph(Prim):
    def __init__(s, c, r): s.c, s.r = V3(c), F32(r); s.lo, s.hi = s.c - r, s.c + r
    def __call__(s, P): return np.sqrt(((P - s.c) ** 2).sum(1)) - s.r
class Ell(Prim):
    """ellipsoid, radii along its local axes; rot in degrees (XYZ)"""
    def __init__(s, c, r, rot=(0, 0, 0)):
        s.c, s.r, s.M = V3(c), V3(r), rotm(*rot); m = float(max(r)); s.lo, s.hi = s.c - m, s.c + m
    def __call__(s, P):
        q = (P - s.c) @ s.M; k0 = np.sqrt(((q / s.r) ** 2).sum(1)); k1 = np.sqrt(((q / (s.r * s.r)) ** 2).sum(1))
        return np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -float(s.r.min()))
class RCone(Prim):
    """round cone a->b, radii ra->rb; sq=(su, sv) squashes the cross-section (u = 'side' hint direction)"""
    def __init__(s, a, b, ra, rb, sq=(1.0, 1.0), side=(1, 0, 0)):
        s.a, s.b, s.ra, s.rb = V3(a), V3(b), F32(ra), F32(rb)
        w = s.b - s.a; L = float(np.linalg.norm(w)); w = w / max(L, 1e-9)
        u = V3(side) - w * float(np.dot(side, w)); u = u / max(np.linalg.norm(u), 1e-9); v = np.cross(w, u)
        s.sq = V3(sq); s.B = np.stack([u / s.sq[0], v / s.sq[1], w], 1).astype(F32); s.L = L; s.k = float(min(sq))
        m = max(ra, rb) * max(sq); s.lo = np.minimum(s.a, s.b) - m; s.hi = np.maximum(s.a, s.b) + m
        s.l2 = L * L; s.rr = s.ra - s.rb; s.a2 = s.l2 - s.rr * s.rr
    def __call__(s, P):
        q = (P - s.a) @ s.B                      # local: (u/su, v/sv, w)
        l2, rr, a2 = s.l2, s.rr, s.a2
        y = q[:, 2] * s.L; z = y - l2
        x2 = (q[:, 0] ** 2 + q[:, 1] ** 2) * l2 * l2
        y2, z2 = y * y * l2, z * z * l2; k = np.sign(rr) * rr * rr * x2
        d1 = np.sqrt(x2 + z2) / l2 - s.rb; d2 = np.sqrt(x2 + y2) / l2 - s.ra
        d3 = (np.sqrt(np.maximum(x2 * a2 / l2, 0)) + y * rr) / l2 - s.ra
        return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3)) * s.k
class RBox(Prim):
    def __init__(s, c, half, r=0.0, rot=(0, 0, 0)):
        s.c, s.h, s.r, s.M = V3(c), V3(half), F32(r), rotm(*rot); m = float(np.linalg.norm(half)); s.lo, s.hi = s.c - m, s.c + m
    def __call__(s, P):
        q = np.abs((P - s.c) @ s.M) - s.h + s.r
        return np.sqrt((np.maximum(q, 0) ** 2).sum(1)) + np.minimum(q.max(1), 0) - s.r
class Tor(Prim):
    """torus in its local XY plane (axis = local Z)"""
    def __init__(s, c, R, r, rot=(0, 0, 0), sq=(1, 1)):
        s.c, s.R, s.r, s.M, s.sq = V3(c), F32(R), F32(r), rotm(*rot), V3(sq); m = (R + r) * max(sq); s.lo, s.hi = s.c - m, s.c + m
    def __call__(s, P):
        q = (P - s.c) @ s.M; q = q / V3((s.sq[0], s.sq[1], 1))
        return np.sqrt((np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - s.R) ** 2 + q[:, 2] ** 2) - s.r
class Tube(Prim):
    """a chain of round cones through points with per-point radii (hair strands, fingers, cables, brows)"""
    def __init__(s, pts, radii, sq=(1, 1), side=(1, 0, 0)):
        pts = [V3(p) for p in pts]; radii = list(radii) if hasattr(radii, '__len__') else [radii] * len(pts)
        s.parts = [RCone(pts[i], pts[i + 1], radii[i], radii[i + 1], sq, side) for i in range(len(pts) - 1)]
        s.lo = np.min([p.lo for p in s.parts], 0); s.hi = np.max([p.hi for p in s.parts], 0)
    def __call__(s, P):
        d = None
        for p in s.parts:
            x = p(P); d = x if d is None else np.minimum(d, x)
        return d
class Half(Prim):
    """half-space: inside where (P - o).n < 0 (n points out of the region)"""
    def __init__(s, o, n):
        s.o, s.n = V3(o), nrm(n); s.lo, s.hi = V3((-BIG,) * 3), V3((BIG,) * 3)
        for i in range(3):   # bound an axis-aligned side
            if abs(abs(s.n[i]) - 1) < 1e-6:
                if s.n[i] > 0: s.hi = s.hi.copy(); s.hi[i] = s.o[i]
                else: s.lo = s.lo.copy(); s.lo[i] = s.o[i]
    def __call__(s, P): return (P - s.o) @ s.n
def Above(z): return Half((0, 0, z), (0, 0, -1))
def Below(z): return Half((0, 0, z), (0, 0, 1))
class Op(Prim):
    """boolean of prims: 'u' union / 'i' intersection / 's' a minus b, smooth by k"""
    def __init__(s, kind, a, b, k=0.0):
        s.kind, s.a, s.b, s.k = kind, a, b, F32(k)
        if kind == 'u': s.lo, s.hi = np.minimum(a.lo, b.lo), np.maximum(a.hi, b.hi)
        elif kind == 'i': s.lo, s.hi = np.maximum(a.lo, b.lo), np.minimum(a.hi, b.hi)
        else: s.lo, s.hi = a.lo, a.hi
    def __call__(s, P):
        A = s.a(P); B = s.b(P)
        if s.kind == 'u': return smin(A, B, s.k)
        if s.kind == 'i': return smax(A, B, s.k)
        return smax(A, -B, s.k)
def U(*ps, k=0.0):
    o = ps[0]
    for p in ps[1:]: o = Op('u', o, p, k)
    return o
def I(*ps, k=0.0):
    o = ps[0]
    for p in ps[1:]: o = Op('i', o, p, k)
    return o
def Sub(a, b, k=0.0): return Op('s', a, b, k)
class Offset(Prim):
    def __init__(s, p, off): s.p, s.off = p, F32(off); s.lo, s.hi = p.lo - max(off, 0), p.hi + max(off, 0)
    def __call__(s, P): return s.p(P) - s.off
class Fn(Prim):
    def __init__(s, fn, lo, hi): s.fn, s.lo, s.hi = fn, V3(lo), V3(hi)
    def __call__(s, P): return s.fn(P)

def smin(a, b, k):
    if k <= 0: return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)

# ------------------------------------------------------------------ clay
class Clay(Prim):
    def __init__(s):
        s.ops = []; s.groups = {}; s.lo = V3((BIG,) * 3); s.hi = V3((-BIG,) * 3)
    def _grow(s, p, k):
        s.lo = np.minimum(s.lo, p.lo - k); s.hi = np.maximum(s.hi, p.hi + k)
    def add(s, p, mat=None, k=0.0, g=None):
        s.ops.append(('add', p, mat, k)); s._grow(p, k)
        if g: s.tag(p, g)
        return p
    def sub(s, p, k=0.0, mat=None): s.ops.append(('sub', p, mat, k)); return p
    def inter(s, p, k=0.0): s.ops.append(('int', p, None, k)); return p
    def paint(s, p, mat): s.ops.append(('paint', p, mat, 0.0)); return p
    def disp(s, region, fn): s.ops.append(('disp', region, fn, 0.0))
    def wear(s, form, off, mat, region=None, k=0.004, kr=0.003, disp=None, g=None):
        """a solid garment: the form inflated by off, clipped to region (inside < 0), smooth-added"""
        p = Garment(form, off, region, kr, disp); s.add(p, mat, k)
        if g: s.tag(form, g)
        return p
    def tag(s, p, g): s.groups.setdefault(g, []).append(p)
    def __call__(s, P): return s.eval(P)[0]
    def eval(s, P, mats=False, margin=0.05):
        N = len(P); d = np.full(N, 1.0, F32); m = np.zeros(N, np.int16) if mats else None
        if N == 0: return d, m
        plo, phi = P.min(0), P.max(0); cache = {}
        for kind, p, mat, k in s.ops:
            e = margin + k
            lo, hi = p.lo - e, p.hi + e
            if kind == 'disp': lo, hi = p.lo, p.hi
            if np.any(phi < lo) or np.any(plo > hi): continue
            idx = np.nonzero(np.all((P >= lo) & (P <= hi), 1))[0]
            if idx.size == 0: continue
            Q = P[idx]; dc = d[idx]
            if kind == 'disp': d[idx] = dc - mat(Q); continue
            if isinstance(p, Garment):          # garments share their form: evaluate it once per batch
                # look past the form's box by the garment's offset too: with the mesher's small margin a thick garment
                # (Fenwick's 16.5 mm cap brim) otherwise found no form there, which cut it flat and holed the mesh
                fm = margin + max(0.03, float(abs(p.off)) + 0.01); key = (id(p.form), fm)
                if key not in cache:
                    fv = np.full(N, 1.0, F32); fl, fh = p.form.lo - fm, p.form.hi + fm
                    j = np.nonzero(np.all((P >= fl) & (P <= fh), 1))[0]
                    if j.size: fv[j] = p.form.eval(P[j], margin=fm)[0] if isinstance(p.form, Clay) else p.form(P[j])
                    cache[key] = fv
                dv = None
                if p.disp is not None:           # and their fold displacement
                    dk = ('d', id(p.disp))
                    if dk not in cache:
                        dfull = np.zeros(N, F32); fl, fh = p.form.lo - fm - 0.02, p.form.hi + fm + 0.02
                        j = np.nonzero(np.all((P >= fl) & (P <= fh), 1))[0]
                        if j.size: dfull[j] = p.disp(P[j])
                        cache[dk] = dfull
                    dv = cache[dk][idx]
                dp = p.with_form(Q, cache[key][idx], dv).astype(F32)
            else: dp = p(Q).astype(F32)
            if kind == 'add':
                if mats and mat is not None:
                    mm = m[idx]; mm[dp < dc] = MAT.id(mat); m[idx] = mm
                d[idx] = smin(dc, dp, k)
            elif kind == 'sub':
                if mats and mat is not None:
                    mm = m[idx]; mm[-dp > dc - k * 0.25] = MAT.id(mat); m[idx] = mm
                d[idx] = smax(dc, -dp, k)
            elif kind == 'int':
                d[idx] = smax(dc, dp, k)
            elif kind == 'paint' and mats:
                mm = m[idx]; mm[dp < 0] = MAT.id(mat); m[idx] = mm
        return d, m
class Garment(Prim):
    def __init__(s, form, off, region, kr, disp):
        s.form, s.off, s.region, s.kr, s.disp = form, F32(off), region, F32(kr), disp
        s.lo, s.hi = form.lo - abs(off) - 0.03, form.hi + abs(off) + 0.03
        if region is not None: s.lo, s.hi = np.maximum(s.lo, region.lo - kr), np.minimum(s.hi, region.hi + kr)
    def __call__(s, P): return s.with_form(P, s.form(P))
    def with_form(s, P, fv, dv=None):
        d = fv - s.off
        if s.disp is not None: d = d - (s.disp(P) if dv is None else dv)
        if s.region is not None: d = smax(d, s.region(P), s.kr)
        return d

# ------------------------------------------------------------------ materials
class Mats:
    KINDS = ['skin', 'fabric', 'knit', 'rubber', 'leather', 'hair', 'plastic', 'metal', 'eye', 'tape', 'canvas', 'smooth']
    def __init__(s): s.names = ['none']; s.props = [dict(col=(0.5, 0.5, 0.5), rough=0.6, metal=0.0, kind='smooth')]
    def define(s, name, col, rough=0.7, metal=0.0, kind='fabric', **kw):
        if name in s.names: s.props[s.names.index(name)] = dict(col=col, rough=rough, metal=metal, kind=kind, **kw)
        else: s.names.append(name); s.props.append(dict(col=col, rough=rough, metal=metal, kind=kind, **kw))
        return name
    def id(s, name): return s.names.index(name)
MAT = Mats()

# ------------------------------------------------------------------ meshing
def mesh_clay(S, lo, hi, h, name, crop_out=None):
    """sparse narrow-band evaluation of clay S over the box lo..hi at voxel size h -> Blender mesh object (quads)"""
    lo, hi = V3(lo), V3(hi); n = np.ceil((hi - lo) / h).astype(int) + 1
    B = 8; C = 4                                   # blocks of 8 voxels, cells of 4x4x4 blocks
    nb = (n + B - 1) // B; nc = (nb + C - 1) // C
    band = 3 * h
    def centers(ijk, size): return lo + (ijk * size + size / 2.0) * h
    # level 1: cells
    cij = np.indices(nc).reshape(3, -1).T
    keep = []
    for s0 in range(0, len(cij), 200000):
        # an op farther than `margin` is skipped, so the margin must cover the whole keep threshold (else a cell whose
        # corner holds surface can be dropped: a rectangular hole after the flood fill)
        th = 0.866 * B * C * h * 1.6 + 0.012
        c = cij[s0:s0 + 200000]; dc = S.eval(centers(c, B * C).astype(F32), margin=th + 0.01)[0]
        keep.append(c[np.abs(dc) < th])
    cells = np.concatenate(keep)
    # level 2: blocks inside kept cells
    sub = np.indices((C, C, C)).reshape(3, -1).T
    blocks = (cells[:, None, :] * C + sub[None]).reshape(-1, 3); blocks = blocks[np.all(blocks < nb, 1)]
    keep = []
    for s0 in range(0, len(blocks), 200000):
        th = 0.866 * B * h * 1.6 + band + 0.002
        b = blocks[s0:s0 + 200000]; db = S.eval(centers(b, B).astype(F32), margin=th + 0.01)[0]
        keep.append(b[np.abs(db) < th])
    blocks = np.concatenate(keep)
    blocks = blocks[np.lexsort((blocks[:, 0], blocks[:, 1], blocks[:, 2]))]
    log(f'{name}: grid {tuple(n)}, {len(cells)} cells, {len(blocks)} blocks (h={h * 1000:.1f} mm)')
    grid = vdb.FloatGrid(float(band * 2)); grid.name = name   # background beyond the clamp: every evaluated voxel stays active
    vox = np.indices((B, B, B)).reshape(3, -1).T
    per = max(1, 1500000 // (B ** 3))
    for s0 in range(0, len(blocks), per):
        bl = blocks[s0:s0 + per]
        P = (lo + ((bl[:, None, :] * B + vox[None]).reshape(-1, 3)) * h).astype(F32)
        d = np.clip(S.eval(P, margin=band + 0.002)[0], -band, band).reshape(len(bl), B, B, B)
        for i, b in enumerate(bl):
            grid.copyFromArray(np.ascontiguousarray(d[i]), ijk=tuple(int(x) for x in b * B), tolerance=0.0)
    grid.gridClass = vdb.GridClass.LEVEL_SET
    grid.signedFloodFill()
    pts, quads = grid.convertToQuads(0.0)
    pts = lo + np.asarray(pts, F32) * h; quads = np.asarray(quads, np.int32)
    log(f'{name}: {len(pts)} verts, {len(quads)} quads')
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pts)); me.vertices.foreach_set('co', pts.ravel())
    me.loops.add(len(quads) * 4); me.loops.foreach_set('vertex_index', quads.ravel())
    me.polygons.add(len(quads)); me.polygons.foreach_set('loop_start', np.arange(0, len(quads) * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    # OpenVDB winds level-set quads inward-facing for our sign; make normals point out (top of the figure faces +Z)
    top = int(np.argmax(pts[:, 2])); vn = np.zeros(len(pts) * 3, F32); me.vertices.foreach_get('normal', vn)
    if vn.reshape(-1, 3)[top, 2] < 0: me.flip_normals()
    if crop_out is not None: crop(o, crop_out)
    me.shade_smooth()
    return o

def crop(o, keep_fn):
    """delete faces whose centre fails keep_fn(centres)->bool"""
    me = o.data; c = np.zeros(len(me.polygons) * 3, F32); me.polygons.foreach_get('center', c); c = c.reshape(-1, 3)
    kill = ~keep_fn(c)
    if not kill.any(): return
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(kill)[0]], context='FACES')
    bm.to_mesh(me); bm.free()
def in_box(c, lo, hi): return np.all((c >= V3(lo)) & (c <= V3(hi)), 1)

# ------------------------------------------------------------------ per-vertex surface data
def verts(o):
    a = np.zeros(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get('co', a); return a.reshape(-1, 3)
def vnormals(o):
    a = np.zeros(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get('normal', a); return a.reshape(-1, 3)
def set_attr(o, name, data, kind='FLOAT_COLOR'):
    me = o.data
    if name in me.attributes: me.attributes.remove(me.attributes[name])
    a = me.attributes.new(name, kind, 'POINT')
    a.data.foreach_set('color' if kind == 'FLOAT_COLOR' else 'vector', np.asarray(data, F32).ravel())

def surface_attrs(o, S, colorize):
    """material ids from the clay, then the character's colour pass, then the bake masks"""
    P = verts(o); _, m = S.eval(P, mats=True, margin=0.01)
    names = np.array(MAT.names, dtype=object)
    col = np.zeros((len(P), 3), F32); rough = np.zeros(len(P), F32); metal = np.zeros(len(P), F32)
    kinds = np.zeros((len(P), 12), F32)
    for i, pr in enumerate(MAT.props):
        sel = m == i
        if not sel.any(): continue
        col[sel] = pr['col']; rough[sel] = pr['rough']; metal[sel] = pr['metal']; kinds[sel, Mats.KINDS.index(pr['kind'])] = 1
    col, rough = colorize(P, m, names, col, rough, vnormals(o))
    set_attr(o, 'col', np.c_[np.clip(col, 0, 1), np.ones(len(P))])
    set_attr(o, 'prm', np.c_[rough, metal, np.zeros(len(P)), np.ones(len(P))])
    for j in range(3): set_attr(o, f'mk{j}', kinds[:, j * 4:j * 4 + 4])
    return m

# ------------------------------------------------------------------ bake shader on the dense meshes
class NB:
    def __init__(s, mat): s.nt = mat.node_tree; s.N = s.nt.nodes; s.L = s.nt.links
    def n(s, t, **kw):
        x = s.N.new(t)
        for k, v in kw.items():
            if k.startswith('i_'):
                key = k[2:]; key = int(key) if key.isdigit() else key.replace('_', ' ')
                if isinstance(v, bpy.types.NodeSocket): s.L.new(v, x.inputs[key])
                else: x.inputs[key].default_value = v
            else: setattr(x, k, v)
        return x
    def math(s, op, a, b=0.0, clamp=False):
        x = s.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket): s.L.new(v, x.inputs[i])
            else: x.inputs[i].default_value = v
        return x.outputs[0]
    def vmath(s, op, a, b=(0, 0, 0)):
        x = s.n('ShaderNodeVectorMath', operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket): s.L.new(v, x.inputs[i])
            else: x.inputs[i].default_value = v
        return x.outputs[0] if op not in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else x.outputs['Value']
    def mix(s, a, b, f):
        x = s.n('ShaderNodeMix', data_type='RGBA')
        for key, v in (('Factor', f), ('A', a), ('B', b)):
            sock = x.inputs[key] if key == 'Factor' else x.inputs[6 if key == 'A' else 7]
            if isinstance(v, bpy.types.NodeSocket): s.L.new(v, sock)
            else: sock.default_value = v if key == 'Factor' else (*v, 1) if len(v) == 3 else v
        return x.outputs[2]
    def attr(s, name):
        x = s.n('ShaderNodeAttribute', attribute_name=name); return x
    def noise(s, vec, scale, detail=2.0, rough=0.5, dist=0.0, out='Fac'):
        x = s.n('ShaderNodeTexNoise', i_Scale=scale, i_Detail=detail, i_Roughness=rough, i_Distortion=dist); s.L.new(vec, x.inputs['Vector']); return x.outputs[out]
    def voronoi(s, vec, scale, feature='F1', out='Distance', rand=1.0):
        x = s.n('ShaderNodeTexVoronoi', feature=feature, i_Scale=scale, i_Randomness=rand); s.L.new(vec, x.inputs['Vector']); return x.outputs[out]
    def wave(s, vec, scale, axis='X', distort=0.0, profile='SIN', kind='BANDS'):
        x = s.n('ShaderNodeTexWave', wave_type=kind, bands_direction=axis, wave_profile=profile, i_Scale=scale, i_Distortion=distort, i_Detail=1.0)
        s.L.new(vec, x.inputs['Vector']); return x.outputs['Fac']

def bake_material(iris_col=(0.25, 0.17, 0.08), detail_scale=1.0):
    """one node material for every dense mesh: colour = attribute 'col' x per-kind surface detail; bump = per-kind relief"""
    mt = bpy.data.materials.new('clay_bake'); B = NB(mt); N, L = B.N, B.L
    for x in list(N): N.remove(x)
    out = B.n('ShaderNodeOutputMaterial'); bsdf = B.n('ShaderNodeBsdfPrincipled')
    tc = B.n('ShaderNodeTexCoord'); P = tc.outputs['Object']
    col = B.attr('col'); prm = B.attr('prm'); mk = [B.attr(f'mk{j}') for j in range(3)]
    sep = [B.n('ShaderNodeSeparateColor') for _ in range(3)]
    for j in range(3): L.new(mk[j].outputs['Color'], sep[j].inputs['Color'])
    M = {}
    for i, k in enumerate(Mats.KINDS):
        j, c = divmod(i, 4)
        M[k] = sep[j].outputs[c] if c < 3 else mk[j].outputs['Alpha']
    sc = detail_scale
    # relief per kind (0..1 heights, weighted)
    pores = B.math('SUBTRACT', 1.0, B.voronoi(P, 1800 * sc, rand=1.0))
    skin_h = B.math('ADD', B.math('MULTIPLY', B.noise(P, 420 * sc, 3.0, 0.6), 0.5), B.math('MULTIPLY', B.math('POWER', pores, 6.0), 0.35))
    weave = B.math('MULTIPLY', B.math('ADD', B.wave(P, 260 * sc, 'X'), B.wave(P, 260 * sc, 'Z')), 0.5)
    fabric_h = B.math('ADD', B.math('MULTIPLY', weave, 0.45), B.math('MULTIPLY', B.noise(P, 90 * sc, 4.0, 0.55), 0.55))
    knit_h = B.math('ADD', B.math('MULTIPLY', B.wave(P, 120 * sc, 'X', profile='SIN'), 0.6), B.math('MULTIPLY', B.wave(P, 160 * sc, 'Z', 2.0), 0.4))
    rubber_h = B.noise(P, 900 * sc, 2.0, 0.4)
    leather_h = B.math('ADD', B.math('MULTIPLY', B.voronoi(P, 380 * sc, 'F2', 'Distance'), 0.6), B.math('MULTIPLY', B.noise(P, 60 * sc, 3.0), 0.4))
    hair_v = B.vmath('MULTIPLY', P, (520 * sc, 520 * sc, 45 * sc))
    hair_h = B.noise(hair_v, 1.0, 3.0, 0.65)
    plastic_h = B.math('MULTIPLY', B.noise(P, 160 * sc, 2.0), 0.4)
    metal_h = B.noise(B.vmath('MULTIPLY', P, (900 * sc, 900 * sc, 40 * sc)), 1.0, 2.0)
    tape_h = B.math('SUBTRACT', 1.0, B.voronoi(P, 2600 * sc))
    canvas_h = B.math('ADD', B.math('MULTIPLY', B.noise(P, 140 * sc, 5.0, 0.6, 0.4), 0.7), B.math('MULTIPLY', weave, 0.3))
    H = {'skin': (skin_h, 0.12), 'fabric': (fabric_h, 0.55), 'knit': (knit_h, 1.0), 'rubber': (rubber_h, 0.25), 'leather': (leather_h, 0.5),
         'hair': (hair_h, 1.0), 'plastic': (plastic_h, 0.15), 'metal': (metal_h, 0.15), 'tape': (tape_h, 0.2), 'canvas': (canvas_h, 0.6)}
    h = None
    for k, (sock, amp) in H.items():
        t = B.math('MULTIPLY', B.math('MULTIPLY', sock, M[k]), amp); h = t if h is None else B.math('ADD', h, t)
    bump = B.n('ShaderNodeBump', i_Strength=1.0, i_Distance=0.0009); L.new(h, bump.inputs['Height'])
    # colour detail per kind (multiplier around 1)
    def cmul(sock, lo, hi): return B.math('ADD', lo, B.math('MULTIPLY', sock, hi - lo))
    tint = None
    for k, (sock, lo, hi) in {'skin': (B.noise(P, 55 * sc, 3.0), 0.9, 1.08), 'fabric': (fabric_h, 0.86, 1.1), 'knit': (knit_h, 0.78, 1.12),
                              'rubber': (rubber_h, 0.9, 1.06), 'leather': (leather_h, 0.82, 1.12), 'hair': (hair_h, 0.55, 1.35),
                              'canvas': (canvas_h, 0.85, 1.1), 'tape': (tape_h, 0.92, 1.05), 'plastic': (plastic_h, 0.95, 1.04), 'metal': (metal_h, 0.9, 1.08)}.items():
        t = B.math('MULTIPLY', cmul(sock, lo, hi), M[k]); tint = t if tint is None else B.math('ADD', tint, t)
    tint = B.math('ADD', tint, B.math('ADD', M['eye'], M['smooth']))
    tint = B.math('MAXIMUM', tint, 0.3)
    base = B.n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); base.inputs['Factor'].default_value = 1.0
    L.new(col.outputs['Color'], base.inputs[6]); cm = B.n('ShaderNodeCombineColor'); [L.new(tint, cm.inputs[i]) for i in range(3)]; L.new(cm.outputs[0], base.inputs[7])
    # eye: iris / pupil / limbus from the per-vertex direction out of the eyeball centre ('eyev', front = -Y)
    ev = B.attr('eyev').outputs['Vector']; sepv = B.n('ShaderNodeSeparateXYZ'); L.new(ev, sepv.inputs[0])
    cz = B.math('MULTIPLY', sepv.outputs['Y'], -1.0)
    ang = B.math('ARCCOSINE', B.math('MINIMUM', B.math('MAXIMUM', cz, -1.0), 1.0))
    phi = B.math('ARCTAN2', sepv.outputs['X'], sepv.outputs['Z'])
    fib_v = B.n('ShaderNodeCombineXYZ'); L.new(B.math('MULTIPLY', phi, 9.0), fib_v.inputs[0]); L.new(B.math('MULTIPLY', ang, 30.0), fib_v.inputs[1])
    fib = B.noise(fib_v.outputs[0], 1.0, 4.0, 0.6)
    iris = B.mix(tuple(c * 0.55 for c in iris_col), tuple(min(1, c * 1.9) for c in iris_col), fib)
    iris = B.mix(iris, tuple(min(1, c * 0.25 + 0.08) for c in iris_col), B.math('MULTIPLY', ss_node(B, 0.12, 0.2, ang), ss_node(B, 0.38, 0.2, ang)))  # collarette ring
    limbus = ss_node(B, 0.43, 0.53, ang)
    iris = B.mix(iris, (0.02, 0.018, 0.016), B.math('MULTIPLY', limbus, 0.85))
    sclera = B.mix((0.86, 0.83, 0.78), (0.78, 0.52, 0.48), ss_node(B, 0.9, 1.45, ang))
    eye_c = B.mix(iris, sclera, ss_node(B, 0.5, 0.56, ang))
    eye_c = B.mix(eye_c, (0.006, 0.006, 0.006), ss_node(B, 0.19, 0.155, ang))       # pupil
    color = B.mix(base.outputs[2], eye_c, M['eye'])
    sepr = B.n('ShaderNodeSeparateColor'); L.new(prm.outputs['Color'], sepr.inputs['Color'])
    L.new(color, bsdf.inputs['Base Color']); L.new(sepr.outputs['Red'], bsdf.inputs['Roughness']); L.new(sepr.outputs['Green'], bsdf.inputs['Metallic'])
    L.new(bump.outputs['Normal'], bsdf.inputs['Normal']); L.new(bsdf.outputs[0], out.inputs['Surface'])
    em = B.n('ShaderNodeEmission', i_Strength=1.0)
    return mt, dict(out=out, bsdf=bsdf, em=em, color=color, rough=sepr.outputs['Red'], metal=sepr.outputs['Green'])
def ss_node(B, e0, e1, x):
    m = B.n('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
    B.L.new(x, m.inputs['Value']); m.inputs['From Min'].default_value = e0; m.inputs['From Max'].default_value = e1
    return m.outputs['Result']

# ------------------------------------------------------------------ skin weights (game humanoid joints)
JOINTS = ['hips', 'spine', 'chest', 'neck', 'head', 'lUpper', 'lFore', 'lHand', 'rUpper', 'rFore', 'rHand',
          'lThigh', 'lShin', 'lFoot', 'rThigh', 'rShin', 'rFoot']
JPOS = {'hips': (0, 0, 0.98), 'spine': (0, 0, 1.08), 'chest': (0, 0, 1.34), 'neck': (0, 0, 1.61), 'head': (0, 0, 1.71),
        'lUpper': (-0.25, 0, 1.56), 'lFore': (-0.25, 0, 1.28), 'lHand': (-0.25, 0, 1.02),
        'rUpper': (0.25, 0, 1.56), 'rFore': (0.25, 0, 1.28), 'rHand': (0.25, 0, 1.02),
        'lThigh': (-0.1, 0, 0.92), 'lShin': (-0.1, 0, 0.48), 'lFoot': (-0.1, 0, 0.05),
        'rThigh': (0.1, 0, 0.92), 'rShin': (0.1, 0, 0.48), 'rFoot': (0.1, 0, 0.05)}
JPARENT = {'hips': None, 'spine': 'hips', 'chest': 'spine', 'neck': 'chest', 'head': 'neck', 'lUpper': 'chest', 'lFore': 'lUpper',
           'lHand': 'lFore', 'rUpper': 'chest', 'rFore': 'rUpper', 'rHand': 'rFore', 'lThigh': 'hips', 'lShin': 'lThigh',
           'lFoot': 'lShin', 'rThigh': 'hips', 'rShin': 'rThigh', 'rFoot': 'rShin'}

def chain(z, cuts, names):
    """weights along a vertical chain: cuts = [(z_lo, z_hi) blend between names[i] (above) and names[i+1] (below)]"""
    W = {nm: np.zeros(len(z), F32) for nm in names}; up = np.ones(len(z), F32)
    for (a, b), top, low in zip(cuts, names[:-1], names[1:]):
        t = ss(a, b, z)            # 1 above the blend
        W[top] += up * t; up = up * (1 - t)
    W[names[-1]] += up
    return W
def skin_weights(P, S, rigid_mask, tau=0.007, edges=None):
    """group by the nearest tagged body part (soft), then blend along each group's chain by height"""
    G = list(S.groups); D = np.stack([np.min(np.stack([p(P) for p in S.groups[g]]), 0) for g in G], 1)
    E = np.exp(-(D - D.min(1, keepdims=True)) / tau); E[E < 0.04] = 0
    z, x = P[:, 2], P[:, 0]
    # below the armpits nothing blends between an arm and the body: the hanging hands are only ~2 cm from the hips, and any share
    # of arm weight on the body (or body weight on a cuff) stretched strands from the hands to the hips when the arms lift.
    # Nearest-tag distance cannot settle the waist between the hanging forearms, so the mesh decides: below z 1.2 the sculpt
    # leaves air between arm and body (Hank: >= 11 mm), so each connected piece there is wholly one arm or wholly body.
    ai = [i for i, g in enumerate(G) if g in ('AL', 'AR')]
    if ai:
        near = np.argmin(D, 1); low = z < 1.2; allow = np.ones(E.shape, bool)
        if edges is not None:
            par = np.arange(len(P))
            def root(i):
                while par[i] != i: par[i] = par[par[i]]; i = par[i]
                return i
            for a, b in edges:
                if low[a] and low[b]:
                    ra, rb = root(a), root(b)
                    if ra != rb: par[ra] = rb
            comp = np.array([root(i) for i in range(len(P))]); narm = 0; sizes = []
            for c in np.unique(comp[low]):
                m = low & (comp == c); votes = np.bincount(near[m], minlength=len(G))
                arm = max(ai, key=lambda i: votes[i]) if votes[ai].sum() * 2 > m.sum() else None
                narm += arm is not None; sizes.append(int(m.sum()))
                for gi in range(len(G)):
                    if (gi != arm) if arm is not None else (gi in ai): allow[m, gi] = False
            log(f'skin split below z 1.2: {len(sizes)} pieces, {narm} on the arms; largest {sorted(sizes)[-3:]}')
        else:
            arm_near = np.isin(near, ai)
            for gi in range(len(G)): allow[low & (arm_near != (gi in ai)), gi] = False
        E[~allow] = 0
        empty = np.nonzero(E.sum(1) == 0)[0]   # every group it had was cut: the nearest allowed group, outright
        if len(empty): E[empty, np.argmin(np.where(allow[empty], D[empty], np.inf), 1)] = 1
    E /= E.sum(1, keepdims=True)
    W = {j: np.zeros(len(P), F32) for j in JOINTS}
    for gi, g in enumerate(G):
        e = E[:, gi]
        if not e.any(): continue
        if g == 'H': parts = {'head': np.ones(len(P), F32)}
        elif g == 'N': parts = chain(z, [(1.56, 1.62)], ['neck', 'chest'])
        elif g == 'T': parts = chain(z, [(1.27, 1.39), (1.0, 1.1)], ['chest', 'spine', 'hips'])
        elif g in ('AL', 'AR'):
            s = 'l' if g == 'AL' else 'r'; parts = chain(z, [(1.245, 1.315), (0.995, 1.06)], [s + 'Upper', s + 'Fore', s + 'Hand'])
        elif g in ('LL', 'LR'):
            s = 'l' if g == 'LL' else 'r'; parts = chain(z, [(0.43, 0.53), (0.025, 0.1)], [s + 'Thigh', s + 'Shin', s + 'Foot'])
        elif g == 'SK':   # coat skirt: hips at the waist, more and more the thigh on its side toward the hem
            a = 0.75 * ss(0.98, 0.62, z); side = ss(-0.05, 0.05, x)   # 1 on +x (r)
            parts = {'hips': 1 - a, 'rThigh': a * side, 'lThigh': a * (1 - side)}
        else: raise ValueError(g)
        for j, w in parts.items(): W[j] += e * w
    if rigid_mask is not None:
        for j in JOINTS: W[j] = np.where(rigid_mask, 1.0 if j == 'head' else 0.0, W[j])
    A = np.stack([W[j] for j in JOINTS], 1)
    order = np.argsort(-A, 1)[:, :4]; top = np.take_along_axis(A, order, 1); top[top < 0.02] = 0
    top /= np.maximum(top.sum(1, keepdims=True), 1e-6)
    return order, top

# ------------------------------------------------------------------ the whole build
# Collapse decimation treats a vertex-group weight as "how freely this may collapse", and it is very sensitive (Hank, 2 mm
# mesh: 1 - 0.008 on the face put 26 % of the game vertices there, 1 - 0.03 put 40 %). So the face weight is searched per
# build: decimate plainly, then find the weight that gives the face DETAIL_GAIN times its plain vertex count.
DETAIL_GAIN = 2.5
def decimate(src, tris, detail=None):
    """decimated copy of src's mesh (a new Mesh) at about tris triangles; with detail(P)->0..1, denser where it is ~1"""
    ntri = 2 * len(src.data.polygons); V = verts(src); fw = None if detail is None else np.clip(detail(V), 0, 1)
    def run(keep):
        x = src.copy(); x.data = src.data.copy(); bpy.context.scene.collection.objects.link(x)
        m = x.modifiers.new('dec', 'DECIMATE'); m.ratio = min(1.0, tris / ntri); m.use_collapse_triangulate = True
        if keep > 0:
            w = 1.0 - keep * fw; g = x.vertex_groups.new(name='detail')
            for val in np.unique(np.round(w, 5)): g.add(np.nonzero(np.round(w, 5) == val)[0].tolist(), float(val), 'REPLACE')
            m.vertex_group = 'detail'; m.vertex_group_factor = 1.0
        dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(x.evaluated_get(dg))
        old = x.data; bpy.data.objects.remove(x); bpy.data.meshes.remove(old)
        n = np.zeros(len(me.vertices) * 3, F32); me.vertices.foreach_get('co', n)
        return me, int((detail(n.reshape(-1, 3)) > 0.5).sum()) if detail is not None else 0
    me0, f0 = run(0.0)
    if detail is None or f0 == 0: return me0
    goal = DETAIL_GAIN * f0; lo, hi = 0.0, 0.03; best = (abs(f0 - goal), me0, 0.0, f0)
    for _ in range(7):                       # bisection on the weight: the face count grows with it
        k = (lo + hi) / 2; m2, f = run(k)
        if abs(f - goal) < best[0]: bpy.data.meshes.remove(best[1]); best = (abs(f - goal), m2, k, f)
        else: bpy.data.meshes.remove(m2)
        if abs(f - goal) < 0.12 * goal: break
        lo, hi = (k, hi) if f < goal else (lo, k)
    log(f'face detail: plain {f0} face verts, weight {best[2]:.5f} -> {best[3]} (goal {goal:.0f})')
    return best[1]
def build(tag, S, colorize, out_glb, src_dir, fine_boxes, body_box, h_body=0.002, h_fine=0.001, tris=36000,
          size=2048, samples=16, rigid_mats=(), iris=(0.25, 0.17, 0.08), quick=None, eyes=(), detail=None):
    os.makedirs(src_dir, exist_ok=True)
    sc = bpy.context.scene
    if quick == 'head':      # fast look at the face: the fine head mesh with vertex colours only
        lo, hi = fine_boxes[0]; o = mesh_clay(S, lo, hi, h_fine, 'hi_head')
        surface_attrs(o, S, colorize); eye_attr(o, eyes); preview_mat(o, iris); return o
    if quick == 'body':
        o = mesh_clay(S, body_box[0], body_box[1], 0.004, 'hi_body'); surface_attrs(o, S, colorize); eye_attr(o, eyes); preview_mat(o, iris); return o
    shrink = lambda b, e: (V3(b[0]) + e, V3(b[1]) - e)
    his = []
    for i, (lo, hi) in enumerate(fine_boxes):
        a, b = shrink((lo, hi), 0.002)
        his.append(mesh_clay(S, lo, hi, h_fine, f'hi_fine{i}', crop_out=lambda c, a=a, b=b: in_box(c, a, b)))
    coarse = mesh_clay(S, body_box[0], body_box[1], h_body, 'hi_body')
    # the game mesh: a decimated copy of the 2 mm figure
    low = coarse.copy(); low.data = coarse.data.copy(); low.name = 'survivor'; sc.collection.objects.link(low)
    ntri = 2 * len(coarse.data.polygons)
    me = decimate(low, tris, detail); old = low.data; low.data = me; bpy.data.meshes.remove(old)
    me.shade_smooth()
    log('game mesh', len(me.polygons), 'tris')
    inner = [shrink(b, 0.004) for b in fine_boxes]
    crop(coarse, lambda c: ~np.any([in_box(c, a, b) for a, b in inner], 0))
    for o in his + [coarse]: surface_attrs(o, S, colorize); eye_attr(o, eyes)
    # material ids on the game mesh: rigid (head-carried) parts and the face/hands UV boost
    Pl = verts(low); _, ml = S.eval(Pl, mats=True, margin=0.01)
    rigid = np.isin(np.array(MAT.names, dtype=object)[ml], list(rigid_mats))
    unwrap(low, fine_boxes)
    mt, socks = bake_material(iris)
    for o in his + [coarse]: o.data.materials.clear(); o.data.materials.append(mt)
    maps = bake(low, his + [coarse], mt, socks, size, samples)
    finish_glb(low, maps, src_dir, tag, out_glb, S, rigid)
    return low

def eye_attr(o, eyes):
    """direction from the nearest eyeball centre, for the iris shader (zero away from the eyes)"""
    P = verts(o); v = np.zeros_like(P)
    for c, r in eyes:
        q = P - V3(c); dist = np.sqrt((q ** 2).sum(1)); near = dist < r * 1.25
        v[near] = q[near] / np.maximum(dist[near, None], 1e-9)
    set_attr(o, 'eyev', v, 'FLOAT_VECTOR')

def preview_mat(o, iris):
    mt, s = bake_material(iris); o.data.materials.clear(); o.data.materials.append(mt)

def unwrap(low, fine_boxes, boost=1.9, angle=62):
    me = low.data; c = np.zeros(len(me.polygons) * 3, F32); me.polygons.foreach_get('center', c); c = c.reshape(-1, 3)
    fine = np.any([in_box(c, a, b) for a, b in fine_boxes], 0)
    bpy.ops.object.select_all(action='DESELECT'); low.select_set(True); bpy.context.view_layer.objects.active = low
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name='UVMap')
    for grp in (fine, ~fine):
        me.polygons.foreach_set('select', grp)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.002, area_weight=0.0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.zeros(len(me.loops) * 2, F32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    li = np.zeros(len(me.loops), np.int32)
    ls = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', ls); lt = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
    for f in np.nonzero(fine)[0]: li[ls[f]:ls[f] + lt[f]] = 1
    uv[li == 1] *= boost; me.uv_layers[0].data.foreach_set('uv', uv.ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True); bpy.ops.object.mode_set(mode='OBJECT')

# Bake rays start BAKE_CAGE outside the game mesh. The decimated game mesh lies at most ~3 mm inside the sculpt (measured on
# Hank), so 5 mm clears it; the old 12 mm made rays start under the jaw and inside the eye corners near the collar rim and
# lids, which baked dark skin spots onto the collar and smears into the eye corners.
BAKE_CAGE, BAKE_RAY = 0.005, 0.012
def bake(low, his, mt, socks, size, samples):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = False
    sc.render.bake.margin = 8; sc.render.bake.margin_type = 'EXTEND'
    sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = BAKE_CAGE; sc.render.bake.max_ray_distance = BAKE_RAY
    sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = 0.08
    img = bpy.data.images.new('bake', size, size, alpha=False, float_buffer=True)
    lm = bpy.data.materials.new('low_target'); lm.use_nodes = True
    t = lm.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; lm.node_tree.nodes.active = t
    low.data.materials.clear(); low.data.materials.append(lm)
    for a in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'): setattr(low, a, False)
    bpy.ops.object.select_all(action='DESELECT')
    for o in his: o.select_set(True)
    low.select_set(True); bpy.context.view_layer.objects.active = low
    nt = mt.node_tree; out, bsdf, em = socks['out'], socks['bsdf'], socks['em']
    def grab():
        a = np.empty(size * size * 4, F32); img.pixels.foreach_get(a); return a.reshape(size, size, 4)[:, :, :3].copy()
    def emit(sock):
        if isinstance(sock, tuple):
            cc = nt.nodes.new('ShaderNodeCombineColor'); nt.links.new(sock[0], cc.inputs[0]); nt.links.new(sock[1], cc.inputs[1]); sock = cc.outputs[0]
        nt.links.new(sock, em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface'])
    sc.cycles.samples = 4
    emit(socks['color']); bpy.ops.object.bake(type='EMIT', use_clear=True); col = grab(); log('baked colour')
    emit((socks['rough'], socks['metal'])); bpy.ops.object.bake(type='EMIT', use_clear=True); rm = grab(); log('baked rough/metal')
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    sc.render.bake.normal_space = 'TANGENT'; bpy.ops.object.bake(type='NORMAL', use_clear=True); nr = grab(); log('baked normal')
    sc.cycles.samples = max(24, samples * 2); bpy.ops.object.bake(type='AO', use_clear=True); ao = grab()[:, :, 0]; log('baked AO, mean %.2f' % ao.mean())
    return dict(col=col, rm=rm, nrm=nr, ao=ao)

def lin2srgb(x): x = np.clip(x, 0, 1); return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)
def save_img(rgb, path, colorspace, q=88):
    s = rgb.shape[0]; im = bpy.data.images.new(os.path.basename(path), s, s, alpha=False); im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(np.dstack([np.clip(rgb, 0, 1), np.ones((s, s, 1))]).astype(F32).ravel())
    im.filepath_raw = path; im.file_format = 'WEBP'
    try: im.save(quality=q)
    except TypeError: im.save()
    return path

def reskin(tag, S, src_dir, out_glb, rigid_mats=()):
    """skin weights and export again from <src_dir>/<tag>.blend (no bake, ~1 min): for skinning changes"""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(src_dir, f'{tag}.blend'))
    low = bpy.data.objects['survivor']
    for o in [o for o in bpy.data.objects if o.type == 'ARMATURE']: bpy.data.objects.remove(o)
    low.parent = None; low.modifiers.clear(); low.vertex_groups.clear(); low.hide_set(False); low.hide_render = False
    Pl = verts(low); _, ml = S.eval(Pl, mats=True, margin=0.01)
    rigid = np.isin(np.array(MAT.names, dtype=object)[ml], list(rigid_mats))
    rig_and_export(low, src_dir, tag, out_glb, S, rigid)
    return low

def rebake(tag, S, src_dir, out_glb, size=2048, samples=16, rigid_mats=(), iris=(0.25, 0.17, 0.08), colorize=None, eyes=()):
    """bake and export again from the meshes saved in <src_dir>/<tag>.blend (no remeshing): for bake, material and colour
    changes that leave the clay's shape alone (the materials and colours are evaluated again from S)"""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(src_dir, f'{tag}.blend'))
    low = bpy.data.objects['survivor']
    his = sorted((o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('hi_')), key=lambda o: o.name)
    for o in [o for o in bpy.data.objects if o.type == 'ARMATURE']: bpy.data.objects.remove(o)
    low.parent = None; low.modifiers.clear(); low.vertex_groups.clear()
    for o in his + [low]: o.hide_set(False); o.hide_render = False
    log('rebake', tag, [o.name for o in his])
    if colorize is not None:
        for o in his: surface_attrs(o, S, colorize); eye_attr(o, eyes)
        log('materials and colours evaluated again')
    Pl = verts(low); _, ml = S.eval(Pl, mats=True, margin=0.01)
    rigid = np.isin(np.array(MAT.names, dtype=object)[ml], list(rigid_mats))
    mt, socks = bake_material(iris)
    for o in his: o.data.materials.clear(); o.data.materials.append(mt)
    maps = bake(low, his, mt, socks, size, samples)
    finish_glb(low, maps, src_dir, tag, out_glb, S, rigid)
    return low

def finish_glb(low, maps, src_dir, tag, out_glb, S, rigid):
    ao = 0.35 + 0.65 * np.clip(maps['ao'], 0, 1) ** 0.8
    p_col = save_img(lin2srgb(maps['col'] * ao[:, :, None]), os.path.join(src_dir, f'{tag}_col.webp'), 'sRGB')
    p_orm = save_img(np.dstack([np.ones_like(ao), np.clip(maps['rm'][:, :, 0], 0.05, 1), np.clip(maps['rm'][:, :, 1], 0, 1)]), os.path.join(src_dir, f'{tag}_orm.webp'), 'Non-Color')
    p_nrm = save_img(maps['nrm'], os.path.join(src_dir, f'{tag}_nrm.webp'), 'Non-Color', 92)
    fm = bpy.data.materials.new(tag); fm.use_nodes = True; nt = fm.node_tree; b = nt.nodes['Principled BSDF']; fm.use_backface_culling = True
    def tex(p, cs):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = cs; return t
    tc, to, tn = tex(p_col, 'sRGB'), tex(p_orm, 'Non-Color'), tex(p_nrm, 'Non-Color')
    nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
    sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs['Color'])
    nt.links.new(sp.outputs['Green'], b.inputs['Roughness']); nt.links.new(sp.outputs['Blue'], b.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    low.data.materials.clear(); low.data.materials.append(fm)
    for a in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'): setattr(low, a, True)
    rig_and_export(low, src_dir, tag, out_glb, S, rigid)

def rig_and_export(low, src_dir, tag, out_glb, S, rigid):
    """skeleton: one bone per game joint, the game mesh weighted by body part; export the GLB and save the .blend"""
    arm = bpy.data.armatures.new('rig'); ao_ = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(ao_)
    bpy.ops.object.select_all(action='DESELECT'); ao_.select_set(True); bpy.context.view_layer.objects.active = ao_
    bpy.ops.object.mode_set(mode='EDIT')
    for j in JOINTS:
        eb = arm.edit_bones.new(j); p = Vector(JPOS[j]); eb.head = p; eb.tail = p + Vector((0, 0, 0.06 if j in ('hips', 'spine', 'chest', 'neck', 'head') else -0.06))
    for j in JOINTS:
        if JPARENT[j]: arm.edit_bones[j].parent = arm.edit_bones[JPARENT[j]]
    bpy.ops.object.mode_set(mode='OBJECT')
    P = verts(low); ed = np.empty(len(low.data.edges) * 2, np.int32); low.data.edges.foreach_get('vertices', ed)
    order, w = skin_weights(P, S, rigid, edges=ed.reshape(-1, 2))
    for j in JOINTS: low.vertex_groups.new(name=j)
    for jx in range(len(JOINTS)):
        g = low.vertex_groups[JOINTS[jx]]
        for slot in range(4):
            sel = np.nonzero((order[:, slot] == jx) & (w[:, slot] > 0))[0]
            for wv in np.unique(np.round(w[sel, slot], 3)):
                ids = sel[np.round(w[sel, slot], 3) == wv]; g.add(ids.tolist(), float(wv), 'REPLACE')
    low.parent = ao_; md = low.modifiers.new('rig', 'ARMATURE'); md.object = ao_
    for o in list(bpy.context.scene.objects):
        if o not in (low, ao_): o.hide_set(True); o.hide_render = True
    bpy.ops.object.select_all(action='DESELECT'); low.select_set(True); ao_.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out_glb, export_format='GLB', use_selection=True, export_apply=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=True, export_materials='EXPORT',
                              export_image_format='AUTO', export_animations=False, export_skins=True, export_morph=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(src_dir, f'{tag}.blend'))
    log('CHAR_OK', tag, 'tris', len(low.data.polygons), 'glb KB', os.path.getsize(out_glb) // 1024)

# ------------------------------------------------------------------ preview renders (EEVEE)
VIEWS = {'body': ((1.05, -3.3, 1.3), (0, 0, 0.97), 46, (720, 960)), 'back': ((-1.25, 3.1, 1.35), (0, 0, 0.97), 46, (720, 960)),
         'face': ((0.0, -0.66, 1.73), (0, 0, 1.715), 75, (720, 720)), 'face34': ((0.44, -0.5, 1.75), (0, -0.02, 1.715), 75, (720, 720)),
         'torso': ((0.55, -1.45, 1.3), (0, 0, 1.18), 50, (720, 720)), 'legs': ((0.45, -1.5, 0.5), (0, 0, 0.45), 50, (720, 720))}
def render_views(out_prefix, views=('body', 'back', 'face', 'face34'), hide=()):
    sc = bpy.context.scene
    eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    sc.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in eng else 'BLENDER_EEVEE'
    try: sc.view_settings.view_transform = 'Filmic'; sc.view_settings.look = 'Medium High Contrast'
    except Exception: pass
    w = bpy.data.worlds.new('pw'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.24, 0.27, 0.32, 1); bg.inputs[1].default_value = 0.55
    for nm, loc, e, size, col in (('key', (1.6, -2.2, 2.6), 260, 1.6, (1.0, 0.95, 0.88)), ('fill', (-2.4, -1.6, 1.5), 90, 2.5, (0.8, 0.88, 1.0)),
                                  ('rim', (-0.8, 2.6, 2.4), 320, 1.2, (0.9, 0.95, 1.0))):
        l = bpy.data.lights.new(nm, 'AREA'); l.energy = e; l.size = size; l.color = col
        o = bpy.data.objects.new(nm, l); o.location = loc; sc.collection.objects.link(o)
        o.rotation_euler = (Vector((0, 0, 1.2)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam = bpy.data.cameras.new('pc'); co = bpy.data.objects.new('pc', cam); sc.collection.objects.link(co); sc.camera = co
    outs = []
    for v in views:
        loc, tgt, lens, (rx, ry) = VIEWS[v]
        co.location = loc; cam.lens = lens; co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.filepath = f'{out_prefix}_{v}.png'; bpy.ops.render.render(write_still=True); outs.append(sc.render.filepath)
    return outs
