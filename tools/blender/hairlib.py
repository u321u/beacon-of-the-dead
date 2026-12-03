"""Hair cards for the game survivors. Fine strands bake as specks and a solid volume reads as a helmet, so the game's hair is
cards: strips along the hair's guide paths, textured from an atlas of strand clumps drawn here (colour + alpha), shaded with
normals that point out from the head, alpha-tested and double-sided in game (src/net/survivor.js), exported by
make_hank_mh.finish(..., cards=...) as a second skinned mesh named 'cards' on the same rig.
    atlas = strand_atlas(path, root_rgb, tip_rgb, ...)      # an RGBA PNG: `cols` card variants side by side, roots at the top
    obj = card_mesh('cards_x', paths, head_centre, atlas)   # one strip per path (root first)"""
import math
import numpy as np, bpy, bmesh
from mathutils import Vector

F32 = np.float32

def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def _box(a, r):
    """box blur of a 2-D (or H x W x C) array with radius r, separable, edge-clamped"""
    for ax in (0, 1):
        p = np.concatenate([np.repeat(np.take(a, [0], ax), r, ax), a, np.repeat(np.take(a, [-1], ax), r, ax)], ax)
        c = np.cumsum(p, ax, dtype=np.float64); z = np.zeros_like(np.take(c, [0], ax)); c = np.concatenate([z, c], ax)
        n = a.shape[ax]; a = ((np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, np.arange(0, n), ax)) / (2 * r + 1)).astype(F32)
    return a

def lin2srgb(c):
    c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)

def strand_atlas(path, root, tip, cols=8, size=1024, strands=110, wave=(0.0, 2.0), frizz=0.0, spread=0.25, thick=(0.7, 1.4),
                 shade=0.22, short=0.2, root_fade=0.12, seed=7):
    """an RGBA PNG of `cols` card variants side by side, each a clump of strands from the root (top) down to ragged tips.
    Drawn at 2x and box-filtered; colour is bled into the transparent areas so mipmaps do not darken the edges.
    root/tip: linear RGB; wave: (amplitude in px at 1x, waves per card length); frizz: a random-walk wander (px per row at 2x);
    spread: how much the clump fans out toward the tips; short: the share of short strands (frizz, broken ends);
    root_fade: strands start anywhere in the top share of the card, so a card's root edge is feathered, never a straight line."""
    rng = np.random.RandomState(seed); W = 2 * size // cols; Hh = 2 * size
    t = (np.arange(Hh) + 0.5) / Hh; X = np.arange(W, dtype=F32)[None, :] + 0.5
    root = np.array(root, F32); tip = np.array(tip, F32)
    P = np.zeros((Hh, 2 * size, 3), F32); A = np.zeros((Hh, 2 * size), F32)
    for c in range(cols):
        Pc = np.zeros((Hh, W, 3), F32); Ac = np.zeros((Hh, W), F32)
        for k in range(strands):
            x0 = W / 2 + np.clip(rng.normal(0, W * 0.2), -W * 0.38, W * 0.38)
            Lf = rng.uniform(0.3, 0.65) if rng.uniform() < short else rng.uniform(0.62, 1.0)
            amp = wave[0] * 2 * rng.uniform(0.5, 1.5); fq = wave[1] * rng.uniform(0.7, 1.3); ph = rng.uniform(0, 2 * np.pi)
            walk = np.cumsum(rng.normal(0, frizz, Hh)) if frizz > 0 else np.zeros(Hh)
            if frizz > 0: walk = np.convolve(walk, np.ones(41) / 41, 'same')
            x = x0 + (x0 - W / 2) * spread * t + amp * np.sin(2 * np.pi * fq * t + ph) * np.minimum(1, t * 4) + walk * np.minimum(1, t * 3)
            sig = rng.uniform(*thick); x = np.clip(x, 3 * sig + 1, W - 3 * sig - 1)
            s0 = rng.uniform(0, root_fade); a = rng.uniform(0.6, 1.0) * _ss(Lf, Lf - 0.1, t) * _ss(s0, s0 + 0.05, t)
            lo = int(max(0, np.floor(x.min() - 4 * sig))); hi = int(min(W, np.ceil(x.max() + 4 * sig)))
            cov = (a[:, None] * np.exp(-0.5 * ((X[:, lo:hi] - x[:, None]) / sig) ** 2)).astype(F32)
            col = ((root[None, :] + (tip - root)[None, :] * (t[:, None] ** 0.8)) * (1 + rng.uniform(-shade, shade))).astype(F32)
            Pc[:, lo:hi] = Pc[:, lo:hi] * (1 - cov[..., None]) + col[:, None, :] * cov[..., None]
            Ac[:, lo:hi] = Ac[:, lo:hi] * (1 - cov) + cov
        P[:, c * W:(c + 1) * W] = Pc; A[:, c * W:(c + 1) * W] = Ac
    P = P.reshape(size, 2, size, 2, 3).mean((1, 3)); A = A.reshape(size, 2, size, 2).mean((1, 3))   # 2x2 box filter (premultiplied)
    col = np.where(A[..., None] > 0.02, P / np.maximum(A[..., None], 1e-4), 0)
    bl = _box(P, 6) / np.maximum(_box(A, 6)[..., None], 1e-4)                                   # bleed colour outward
    fb = P.reshape(-1, 3).sum(0) / max(A.sum(), 1e-4)
    bl = np.where(_box(A, 6)[..., None] > 1e-3, bl, fb)
    col = np.where(A[..., None] > 0.02, col, bl)
    rgba = np.dstack([lin2srgb(col), np.clip(A, 0, 1)])[::-1]   # Blender's rows run bottom-up: roots end up at the top (v = 1)
    im = bpy.data.images.new(path.replace('\\', '/').split('/')[-1], size, size, alpha=True)
    im.pixels.foreach_set(rgba.astype(F32).ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)
    return dict(path=path, cols=cols)

def resample(pts, n):
    """a path resampled to n points evenly along its length"""
    P = np.array([tuple(p) for p in pts], float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if d[-1] < 1e-6: return [Vector(P[0])] * n
    s = np.linspace(0, d[-1], n); return [Vector([np.interp(x, d, P[:, k]) for k in range(3)]) for x in s]

def card_mesh(name, paths, centre, atlas, width=(0.03, 0.02), roll=0.35, normal_bias=0.6, seed=3, segs=6, rough=0.5, vspan=1.0, centres=None):
    """one strip per path (root first), turned to face away from `centre`, `width` (root, tip) in metres with some spread,
    a random roll about its own axis; uv u picks one of the atlas variants, v runs 1 at the root to 1 - vspan at the tip
    (vspan < 1: short strands that keep the darker root end). Vertex normals lean out from `centre` (normal_bias) for a soft,
    volumetric shading. centres: one centre per path instead (cards lying along a long body: a point under each root)."""
    rng = np.random.RandomState(seed); cols = atlas['cols']; c = Vector(centre)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); nrm = []
    for pi_, path in enumerate(paths):
        if centres is not None: c = Vector(centres[pi_])
        pts = resample(path, segs + 1); n = len(pts)
        if (pts[-1] - pts[0]).length < 0.004: continue
        var = rng.randint(cols); u0, u1 = (var + 0.03) / cols, (var + 0.97) / cols
        w0 = width[0] * rng.uniform(0.75, 1.25); w1 = width[1] * rng.uniform(0.75, 1.25); r = rng.uniform(-roll, roll)
        prev = None
        for i, p in enumerate(pts):
            tg = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized(); o = p - c; o = o - tg * o.dot(tg)
            o = o.normalized() if o.length > 1e-6 else Vector((0, 0, 1))
            sd = tg.cross(o).normalized(); sd = (sd * math.cos(r) + tg.cross(sd) * math.sin(r)).normalized()
            t = i / (n - 1); w = w0 + (w1 - w0) * t
            cur = (bm.verts.new(p - sd * (w / 2)), bm.verts.new(p + sd * (w / 2)))
            out = (p - c).normalized(); fn = sd.cross(tg).normalized()
            for v in cur: nrm.append((out * normal_bias + fn * (1 - normal_bias)).normalized())
            if prev:
                f = bm.faces.new((prev[0][0], prev[0][1], cur[1], cur[0]))
                for lp, uv in zip(f.loops, ((u0, 1 - prev[1] * vspan), (u1, 1 - prev[1] * vspan), (u1, 1 - t * vspan), (u0, 1 - t * vspan))): lp[uvl].uv = uv
            prev = (cur, t)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    me.normals_split_custom_set_from_vertices([tuple(v) for v in nrm])
    o.data.materials.append(card_material(atlas, rough))
    return o

def brow_paths(obj, n=150, length=(0.007, 0.011), seed=5, lift=0.0006, rise=1.0, jitter=0.12):
    """short strands over an eyebrow proxy where its texture (obj['tex']) has hair: rooted on the surface, combed out from
    the nose and up at the inner end, arching over the skin. Returns (paths, centre) for card_mesh; the cards then lie flat."""
    rng = np.random.RandomState(seed)
    img = bpy.data.images.load(obj['tex'], check_existing=True); w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); A = px.reshape(h, w, 4)[:, :, 3]
    me = obj.data; M = obj.matrix_world; me.calc_loop_triangles(); uvl = me.uv_layers.active.data
    V = np.array([tuple(M @ v.co) for v in me.vertices])
    tv = np.array([lt.vertices[:] for lt in me.loop_triangles]); tl = np.array([lt.loops[:] for lt in me.loop_triangles])
    P = V[tv]; UV = np.array([[uvl[l].uv[:] for l in t] for t in tl])
    cr = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); area = 0.5 * np.linalg.norm(cr, axis=1); nrm = cr / (2 * area[:, None] + 1e-12)
    centre = V.mean(0) + np.array((0, 0.07, -0.01))                       # inside the head, behind the brows
    cx = centre[0]; ax = np.abs(V[:, 0] - cx); a0, a1 = ax.min(), ax.max()
    cdf = np.cumsum(area) / area.sum(); paths = []; tries = 0
    while len(paths) < n and tries < n * 80:
        tries += 1; k = min(int(np.searchsorted(cdf, rng.rand())), len(P) - 1); r1, r2 = rng.rand(2)
        if r1 + r2 > 1: r1, r2 = 1 - r1, 1 - r2
        b = np.array((1 - r1 - r2, r1, r2)); p = b @ P[k]; uv = b @ UV[k]
        if rng.rand() > A[int(np.clip(uv[1], 0, 1) * (h - 1)), int(np.clip(uv[0], 0, 1) * (w - 1))] * 1.4 - 0.15: continue
        nn = nrm[k] if np.dot(nrm[k], p - centre) >= 0 else -nrm[k]
        s = 1.0 if p[0] >= cx else -1.0; inner = 1 - np.clip((abs(p[0] - cx) - a0) / (a1 - a0 + 1e-9), 0, 1)
        d = np.array((s * (1 - 0.6 * inner), 0.0, rise * (0.9 * inner + 0.12 - 0.35 * (1 - inner) ** 2))) + rng.normal(0, jitter, 3)   # up at the nose, out, then down the tail; jitter = how unruly
        d -= nn * np.dot(d, nn); d /= np.linalg.norm(d) + 1e-12
        L = rng.uniform(*length); p0 = p + nn * lift
        paths.append([Vector(p0), Vector(p0 + d * L * 0.5 + nn * L * 0.07), Vector(p0 + d * L + nn * L * 0.02)])
    return paths, Vector(centre)

def snap_to(obj, target, lift=0.0004):
    """lay a proxy (the brows) flat onto a surface, `lift` above it: the card strands, not a lump, give the brow its depth"""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); tree = BVHTree.FromObject(target, dg); Mi = obj.matrix_world.inverted(); M = obj.matrix_world
    for v in obj.data.vertices:
        hit = tree.find_nearest(M @ v.co)
        if hit[0] is not None: v.co = Mi @ (hit[0] + hit[1].normalized() * lift)
    obj.data.update()

def brow_cards(atlas, n=150, width=(0.0042, 0.0018), seed=5, rough=0.72, length=(0.007, 0.011), rise=1.0, vspan=0.6, jitter=0.12):
    """card brows over 'hi_brows' (the proxy stays under them, baked into the skin)"""
    paths, c = brow_paths(bpy.data.objects['hi_brows'], n, length, seed=seed, rise=rise, jitter=jitter)
    return card_mesh('brow_cards', paths, c, atlas, width=width, roll=0.15, normal_bias=0.4, seed=seed + 1, segs=2, rough=rough, vspan=vspan)

def card_material(atlas, rough=0.5):
    m = bpy.data.materials.get('hair_cards')
    if m: return m
    m = bpy.data.materials.new('hair_cards'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(atlas['path']); t.image.alpha_mode = 'STRAIGHT'
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    b.inputs['Roughness'].default_value = rough
    try: b.inputs['Specular IOR Level'].default_value = 0.3   # hair's sheen is narrow: a broad 0.5 greys dark strands
    except KeyError: pass
    if 'Specular Tint' in b.inputs: nt.links.new(t.outputs['Color'], b.inputs['Specular Tint'])   # and takes the hair's colour (no white rims)
    m.use_backface_culling = False
    try: m.surface_render_method = 'DITHERED'
    except AttributeError: pass
    return m
