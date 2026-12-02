"""MakeHuman (CC0) base body for the survivors: load the base mesh, apply macro morph targets, and read joint centres.
Files: tools/assets_src/makehuman/ (base.obj + targets/macrodetails/*.target from github.com/makehumancommunity/makehuman,
assets CC0 1.0, see LICENSE_makehuman.txt). Coordinates come out in Blender metres, z up, facing -y, feet at z 0."""
import os
import numpy as np

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets_src', 'makehuman')

def load_obj():
    """vertices (MakeHuman units), and faces per group name (vertex indices into the shared vertex list)"""
    V, groups, g = [], {}, None
    for ln in open(os.path.join(D, 'base.obj'), encoding='utf-8'):
        if ln.startswith('v '): V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('g '): g = ln.split()[1]; groups.setdefault(g, [])
        elif ln.startswith('f '): groups[g].append([int(t.split('/')[0]) - 1 for t in ln.split()[1:]])
    return np.array(V, np.float64), groups

def target(nv, name):
    T = np.zeros((nv, 3))
    for ln in open(os.path.join(D, 'targets', name + '.target'), encoding='utf-8'):
        p = ln.split()
        if len(p) == 4 and not ln.startswith('#'): T[int(p[0])] = [float(x) for x in p[1:]]
    return T

def morph(V, race, age, muscle, weight, sex='male'):
    """race: {'caucasian': w, 'african': w}; age: {'young': w, 'old': w}; muscle: {'averagemuscle': w, 'maxmuscle': w};
    weight: {'averageweight': w, 'maxweight': w}; sex 'male' or 'female' (MakeHuman's macro blending at gender 1 or 0)"""
    M = V.copy()
    for r, rw in race.items():
        for a, aw in age.items(): M += rw * aw * target(len(V), f'{r}-{sex}-{a}')
    for a, aw in age.items():
        for m, mw in muscle.items():
            for w, ww in weight.items():
                if a and m and w: M += aw * mw * ww * target(len(V), f'universal-{sex}-{a}-{m}-{w}')
    return M

def to_blender(M):
    """MakeHuman decimetres, y up, facing +z  ->  metres, z up, facing -y"""
    P = M * 0.1; return np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)

PACK = os.path.join(D, 'pack', 'x')   # makehuman_system_assets_cc0.zip (files.makehumancommunity.org), CC0 1.0

def read_obj(path):
    """vertices, uvs, faces (vertex index lists), face uv index lists, face group names"""
    V, VT, F, FT, G, g = [], [], [], [], [], 'default'
    for ln in open(path, encoding='utf-8', errors='ignore'):
        if ln.startswith('v '): V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('vt '): VT.append([float(x) for x in ln.split()[1:3]])
        elif ln.startswith('g '): p = ln.split(); g = p[1] if len(p) > 1 else 'default'
        elif ln.startswith('f '):
            vs, ts = [], []
            for t in ln.split()[1:]:
                q = t.split('/'); vs.append(int(q[0]) - 1); ts.append(int(q[1]) - 1 if len(q) > 1 and q[1] else 0)
            F.append(vs); FT.append(ts); G.append(g)
    return np.array(V, np.float64), np.array(VT if VT else [[0.0, 0.0]], np.float64), F, FT, G

class Proxy:
    """a MakeHuman .mhclo: each proxy vertex rides on three base-mesh vertices (barycentric weights + a scaled offset)"""
    def __init__(self, path):
        self.dir = os.path.dirname(path); self.refs, self.wts, self.offs, self.scl, self.delete = [], [], [], {}, set()
        mode = None
        for ln in open(path, encoding='utf-8', errors='ignore'):
            p = ln.split()
            if not p or p[0].startswith('#'): continue
            if p[0][0].isalpha():
                k = p[0]; mode = {'verts': 'v', 'delete_verts': 'd'}.get(k)
                if k == 'obj_file': self.obj = os.path.join(self.dir, p[1])
                elif k == 'material': self.material = os.path.join(self.dir, ' '.join(p[1:]))
                elif k in ('x_scale', 'y_scale', 'z_scale'): self.scl[k[0]] = (int(p[1]), int(p[2]), float(p[3]))
                continue
            if mode == 'v':
                if len(p) == 1: self.refs.append([int(p[0])] * 3); self.wts.append([1.0, 0, 0]); self.offs.append([0.0, 0, 0])
                else: self.refs.append([int(x) for x in p[:3]]); self.wts.append([float(x) for x in p[3:6]]); self.offs.append([float(x) for x in p[6:9]])
            elif mode == 'd':
                i = 0
                while i < len(p):
                    if i + 2 < len(p) and p[i + 1] == '-': self.delete.update(range(int(p[i]), int(p[i + 2]) + 1)); i += 3
                    else: self.delete.add(int(p[i])); i += 1
        self.refs, self.wts, self.offs = np.array(self.refs), np.array(self.wts), np.array(self.offs)
        self.V, self.VT, self.F, self.FT, self.G = read_obj(self.obj)
        assert len(self.V) == len(self.refs), (path, len(self.V), len(self.refs))
    def fit(self, M):
        """proxy vertex positions on the morphed base mesh M (MakeHuman units)"""
        s = np.array([abs(M[self.scl[a][0], i] - M[self.scl[a][1], i]) / self.scl[a][2] for i, a in enumerate('xyz')])
        return (M[self.refs] * self.wts[:, :, None]).sum(1) + self.offs * s
    def mhmat(self, key):
        for ln in open(self.material, encoding='utf-8', errors='ignore'):
            p = ln.split()
            if p and p[0] == key: return os.path.join(os.path.dirname(self.material), p[1])

def joints(P, groups):
    """centre of each joint-* helper cube"""
    return {g[6:]: P[np.unique(np.concatenate([np.array(f) for f in fs]))].mean(0) for g, fs in groups.items() if g.startswith('joint-') and fs}
