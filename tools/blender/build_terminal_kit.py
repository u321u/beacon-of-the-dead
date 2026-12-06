# The Terminal, second pass: fences, gates, zombie windows, racks, checkpoint and yard dressing (all modelled here).
#   blender -b --factory-startup --python tools/blender/build_terminal_kit.py -- <out_dir> [names...]
# Uses the Geo toolkit, AO bake and exporter of build_terminal.py (everything above its container section).
# Game space: Y up, metres, origin at the base centre. Material names are HM entries in src/maps/terminal.js.
import os
_lib = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_terminal.py')
exec(compile(open(_lib, encoding='utf-8').read().split('\nCH, CW = ')[0], _lib, 'exec'))
TILE.update({'galv': 1.5, 'olive': 2, 'sand': 1, 'brass': 1, 'amber': 1, 'paper': 1, 'orange': 2, 'tarp': 1, 'navy': 2})
V3 = Vector


# ---- shared shapes ----
def poly(g, mat, pts, ref):  # one face, wound to point away from ref
    p = [V3(q) for q in pts]; n = V3((0, 0, 0))
    for i in range(1, len(p) - 1): n += (p[i] - p[0]).cross(p[i + 1] - p[0])
    if n.dot(sum(p, V3((0, 0, 0))) / len(p) - V3(ref)) < 0: p.reverse()
    i = g.verts(p); g.face(range(i, i + len(p)), mat)


def cbox(g, mat, c, size, b=0.015, ry=0, rx=0, rz=0):  # box with chamfered edges, so corners catch the light
    h = [s / 2 for s in size]; b = min(b, min(h) * 0.6); M = xform(c, ry, rx, rz); s = Geo()
    def P(sg, ax): return tuple(sg[k] * (h[k] if k == ax else h[k] - b) for k in range(3))
    S = (-1, 1)
    for ax in range(3):
        u, v = [k for k in range(3) if k != ax]
        for a in S:
            q = []
            for (cu, cv) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                sg = [0, 0, 0]; sg[ax] = a; sg[u] = cu; sg[v] = cv; q.append(P(sg, ax))
            poly(s, mat, q, (0, 0, 0))
        for cu in S:
            for cv in S:  # the edge running along ax
                q = []
                for (e, f) in ((-1, u), (-1, v), (1, v), (1, u)):
                    sg = [0, 0, 0]; sg[ax] = e; sg[u] = cu; sg[v] = cv; q.append(P(sg, f))
                poly(s, mat, q, (0, 0, 0))
    for x in S:
        for y in S:
            for z in S: poly(s, mat, [P((x, y, z), k) for k in range(3)], (0, 0, 0))
    merge(g, s, M)


def bag(g, c, ry, seed, size=(0.56, 0.2, 0.32), mat='sand'):  # sandbag: a slumped pillow with tied ends
    r = random.Random(seed); nu, nv = 10, 6; M = xform(c, ry, r.uniform(-.08, .08), r.uniform(-.08, .08)); pw = lambda t, e: math.copysign(abs(t) ** e, t)
    o = V3((r.random() * 40, r.random() * 40, 0)); rows = []
    for j in range(1, nv):
        a = -P2 + math.pi * j / nv; row = []
        for i in range(nu):
            t = 2 * math.pi * i / nu
            p = V3((pw(math.sin(a), 0.6), pw(math.cos(a), 0.5) * pw(math.sin(t), 0.6), pw(math.cos(a), 0.5) * pw(math.cos(t), 0.6)))
            p *= 1 + 0.13 * noise.noise(p * 1.6 + o); row.append((p.x * size[0] / 2, p.y * size[1] / 2, p.z * size[2] / 2))
        rows.append(g.verts(row, M))
    ends = [g.verts([(s * size[0] * 0.52, 0, 0)], M) for s in (-1, 1)]
    for j in range(nv - 2):
        for i in range(nu): k = (i + 1) % nu; g.face((rows[j] + i, rows[j] + k, rows[j + 1] + k, rows[j + 1] + i), mat)
    for i in range(nu): k = (i + 1) % nu; g.face((ends[0], rows[0] + k, rows[0] + i), mat); g.face((ends[1], rows[-1] + i, rows[-1] + k), mat)


def ribbed(g, mat, x0, x1, y0, y1, z, d=0.028, pitch=0.2):  # trapezoid sheet steel, seen from both sides
    n = max(1, round((x1 - x0) / pitch)); p = (x1 - x0) / n; pts = []
    for i in range(n): x = x0 + i * p; pts += [(x, -d), (x + p * .35, -d), (x + p * .5, d), (x + p * .85, d)]
    pts.append((x1, -d))
    for (a, za), (b, zb) in zip(pts, pts[1:]):
        for s in (1, -1): poly(g, mat, [(a, y0, z + za + s * .002), (b, y0, z + zb + s * .002), (b, y1, z + zb + s * .002), (a, y1, z + za + s * .002)], ((a + b) / 2, y0, z - s * 5))


def bolt(g, c, n='z', r=0.016, mat='steel'):
    c = V3(c); d = {'x': V3((.016, 0, 0)), 'y': V3((0, .016, 0)), 'z': V3((0, 0, .016)), '-z': V3((0, 0, -.016))}[n]; g.rod(mat, c, c + d, r, seg=6)


def path(g, mat, pts, r, seg=6):
    for a, b in zip(pts, pts[1:]): g.rod(mat, a, b, r, seg=seg)


def ring(g, mat, c, R, r, n=16, seg=6, axis='y'):  # torus
    f = {'y': lambda a, o, h: (c[0] + (R + o) * math.cos(a), c[1] + h, c[2] + (R + o) * math.sin(a)), 'z': lambda a, o, h: (c[0] + (R + o) * math.cos(a), c[1] + (R + o) * math.sin(a), c[2] + h),
         'x': lambda a, o, h: (c[0] + h, c[1] + (R + o) * math.cos(a), c[2] + (R + o) * math.sin(a))}[axis]
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for k in range(seg):
            t, u = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            poly(g, mat, [f(a, r * math.cos(t), r * math.sin(t)), f(b, r * math.cos(t), r * math.sin(t)), f(b, r * math.cos(u), r * math.sin(u)), f(a, r * math.cos(u), r * math.sin(u))], f((a + b) / 2, 0, 0))


def crate(g, c, size, ry=0, mat='plank'):  # framed timber crate
    w, h, d = size; s = Geo(); s.box(mat, (0, h / 2, 0), (w - .05, h - .04, d - .05)); t = .09
    for sz in (-1, 1):
        for y in (t / 2, h - t / 2): cbox(s, mat, (0, y, sz * (d / 2 - .012)), (w, t, .03), .006)
        for sx in (-1, 1): cbox(s, mat, (sx * (w / 2 - t / 2), h / 2, sz * (d / 2 - .012)), (t, h - 2 * t, .03), .006)
        L = math.hypot(w - 2 * t, h - 2 * t); s.box(mat, (0, h / 2, sz * (d / 2 - .016)), (L, t * .9, .022), rz=sz * math.atan2(h - 2 * t, w - 2 * t))
    for sx in (-1, 1):
        for y in (t / 2, h - t / 2): cbox(s, mat, (sx * (w / 2 - .012), y, 0), (.03, t, d - .03), .006)
    for k in range(5): s.box(mat, (0, h - .012, -d / 2 + d * (k + .5) / 5), (w - .03, .024, d / 5 - .012))
    merge(g, s, xform(c, ry))


def pallet(g, y, x=0, z=0, ry=0):
    s = Geo()
    for k in range(3): s.box('plank', (0, .06, -.45 + k * .45), (1.2, .09, .09))
    for k in range(6): s.box('plank', (-.54 + k * .216, .117, 0), (.14, .022, 1.0))
    for k in (-1, 0, 1): s.box('plank', (k * .53, .01, 0), (.12, .02, 1.0))
    merge(g, s, xform((x, y, z), ry))


def jag(w, h, seed):  # plank outline with split ends
    r = random.Random(seed); n = 4; e = lambda s: [(s * (w / 2 - r.uniform(0, .07)), -h / 2 + h * k / n) for k in range(n + 1)]
    return e(1) + e(-1)[::-1]


# ---- fence line ----
FH = 3.3
def post(g, x=0):
    g.cyl('concrete', (x, 0), 0, .05, .17, seg=10, r1=.14); g.lathe('galv', (x, 0), [(.04, .04), (.04, FH), (.026, FH + .03), (.0, FH + .04)], 8)
    g.beam('galv', (x, FH - .03, .02), (x, FH + .33, .34), .035)
    for y in (.15, .9, 1.65, 2.4, 3.1): g.box('galv', (x, y, .012), (.1, .035, .09))


def fence_bay():  # 3 m: post at the left end; the mesh itself is an alpha-tested sheet in the game
    g = Geo(); post(g, -1.5)
    g.rod('galv', (-1.5, FH - .03, 0), (1.5, FH - .03, 0), .024, seg=6, caps=False); g.rod('galv', (-1.5, 1.65, -.02), (1.5, 1.65, -.02), .018, seg=6, caps=False)
    g.rod('galv', (-1.5, .08, .01), (1.5, .08, .01), .006, seg=3, caps=False); r = random.Random(4)
    for k in range(3):
        y, z = FH + .09 + k * .11, .12 + k * .1; g.rod('rust', (-1.5, y, z), (1.5, y, z), .005, seg=3, caps=False)
        for i in range(9):
            x = -1.35 + i * .335 + r.uniform(-.05, .05); a = r.uniform(0, 3.1); d = V3((.02, .042 * math.cos(a), .042 * math.sin(a)))
            for s in (-1, 1): e = V3((s * d.x, d.y, s * d.z)); p = V3((x, y, z)); n = V3((.008, 0, 0)); poly(g, 'rust', [p - e, p + n, p + e], (x, y + 1, z + 1)); poly(g, 'rust', [p - e, p + n, p + e], (x, y - 1, z - 1))
    return [g.build('fence_bay', maxlen=0, ao_dist=.5, grime=.5, extra=wear(2, .9, top=3.3, bot=0, freq=3))]


def fence_post():
    g = Geo(); post(g); return [g.build('fence_post', maxlen=0, ao_dist=.5, grime=.5, extra=wear(2, .9, top=3.3, bot=0, freq=3))]


# ---- sliding yard gate: moving leaf + fixed posts and ground track ----
def gate(w, name):
    g = Geo(); H = 3.2; n = round(w / 1.5)
    for y, t in ((.2, .16), (2.2, .09), (H - .05, .1)): cbox(g, 'steel', (0, y, 0), (w, t, .12), .014)
    for k in range(n + 1): cbox(g, 'steel', (-w / 2 + .05 + (w - .1) * k / n, 1.7, 0), (.1, 2.94, .11), .014)
    ribbed(g, 'cE', -w / 2 + .1, w / 2 - .1, .28, 2.16, 0)
    for k in range(n): a, b = -w / 2 + .1 + (w - .1) * k / n, -w / 2 + (w - .1) * (k + 1) / n; g.beam('steel', (a, .3, -.05), (b, 2.14, -.05), .05, .02)
    m = round(w / .16)
    for k in range(1, m): g.rod('steel', (-w / 2 + w * k / m, 2.24, 0), (-w / 2 + w * k / m, H - .09, 0), .012, seg=6, caps=False)
    for s in (-1, 1): g.box('hazard', (0, .2, s * .063), (w - .04, .13, .004))
    for s in (-1, 1): cbox(g, 'steel', (0, 1.7, s * .078), (1.74, .64, .03), .008); [bolt(g, (x, 1.7 + y, s * .093), 'z' if s > 0 else '-z', .02) for x in (-.83, .83) for y in (-.27, .27)]
    for x in (-w * .36, w * .36):  # V-groove wheels
        for s in (-1, 1): g.box('steel', (x, .11, s * .07), (.16, .16, .02))
        g.rod('steel', (x, .085, -.05), (x, .085, .05), .08, seg=12)
    ex = w / 2 - .05  # latch box, chain and padlock on the closing edge
    cbox(g, 'steel', (-ex, 1.15, .09), (.12, .3, .08), .012)
    for k in range(7): ring(g, 'galv', (-ex + .02 + .012 * (k % 2), 1.0 - k * .05, .14), .026, .007, n=8, seg=4, axis='z' if k % 2 else 'x')
    cbox(g, 'yellow', (-ex + .02, .6, .145), (.085, .075, .035), .008); ring(g, 'steel', (-ex + .02, .655, .145), .026, .007, n=10, seg=4, axis='z')
    cbox(g, 'white', (w * .5 - .85, 1.0, .05), (.5, .34, .01), .003); g.box('red', (w * .5 - .85, 1.11, .057), (.46, .08, .004))  # blank warning plate
    return [g.build(name, maxlen=.9, ao_dist=.5, grime=.8, extra=wear(len(name), 1.0, top=2.2, bot=.1, freq=2))]


def gate_posts(w, name):
    g = Geo()
    for s in (-1, 1):
        x = s * (w / 2 + .05); g.box('concrete', (x, .06, 0), (.42, .12, .36)); cbox(g, 'yellow', (x, 1.85, -.02), (.15, 3.6, .15), .014)
        for y in (.5, .78): g.box('void', (x, y, -.02), (.156, .13, .156))
        g.box('steel', (x, .14, -.02), (.28, .025, .28)); cbox(g, 'steel', (x, 3.68, -.02), (.2, .06, .2), .01)
        g.lathe('lamp', (x, -.02), [(.07, 3.71), (.07, 3.8), (.045, 3.86), (0, 3.875)], 10); [g.rod('steel', (x + .085 * math.cos(a), 3.7, -.02 + .085 * math.sin(a)), (x, 3.9, -.02), .007, seg=4) for a in (0, P2, 2 * P2, 3 * P2)]
    for z in (.15, .33): g.box('steel', (w / 2, .012, z), (w * 2, .024, .04))  # ground track, leaf slides toward +x
    g.box('rust', (w / 2, .01, .24), (w * 2, .02, .03))
    return [g.build(name, maxlen=0, ao_dist=.5, grime=.8, extra=wear(6, .9, top=3.6, bot=0, freq=3))]


# ---- zombie windows: a hole cut and torn through the container wall, shored up with timber ----
def window():
    g = Geo(); r = random.Random(12); W2, y0, y1 = .76, .1, 2.0; per = []
    n = 7
    for k in range(n): per.append(((-W2 + 2 * W2 * k / n, y1), (0, 1)))
    for k in range(n): per.append(((W2, y1 - (y1 - y0) * k / n), (1, 0)))
    for k in range(n): per.append(((W2 - 2 * W2 * k / n, y0), (0, -1)))
    for k in range(n): per.append(((-W2, y0 + (y1 - y0) * k / n), (-1, 0)))
    for (a, na), (b, _) in zip(per, per[1:] + per[:1]):  # torn flaps peeled toward the yard
        l = r.uniform(.24, .55) * (.3 if na[1] < 0 else 1); t = r.uniform(.3, .7); z = r.uniform(.05, .13); A, B = V3((a[0], a[1], -.12)), V3((b[0], b[1], -.12))
        T = A.lerp(B, t) + V3((na[0] * l, na[1] * l, 0)); T.z = z - .05; Tm1 = A.lerp(T, .55) + V3((0, 0, .045)); Tm2 = B.lerp(T, .55) + V3((0, 0, .045)); mid = (A + B + T) / 3
        for s in (1, -1):
            off = V3((0, 0, s * .003))
            for q in ([A, B, Tm2, Tm1], [Tm1, Tm2, T]): poly(g, 'rust', [p + off for p in q], mid - V3((0, 0, s * 3)))
    for s in (-1, 1):
        cbox(g, 'plank', (s * .86, 1.08, .0), (.15, 2.16, .12), .014); g.beam('plank', (s * .9, .06, .5), (s * .88, 1.25, .07), .09, .06)
        cbox(g, 'plank', (s * .9, .05, .5), (.16, .1, .24), .012)
        for y in (.35, 1.1, 1.85): g.box('steel', (s * .86, y, .064), (.17, .07, .008)); [bolt(g, (s * .86 + d, y, .066), r=.012) for d in (-.05, .05)]
    cbox(g, 'plank', (0, 2.2, .0), (2.0, .16, .14), .014); cbox(g, 'plank', (0, .05, .0), (1.6, .1, .14), .012)
    return [g.build('window', maxlen=0, ao_dist=.7, grime=.8)]


def window_water():  # railing gap over the water: two stub piles lashed with rope
    g = Geo()
    for s in (-1, 1):
        g.lathe('plankDark', (s * .84, 0), [(.1, 0), (.095, .6), (.1, 1.12), (.075, 1.17), (0, 1.18)], 10, uv='box')
        for k in range(5): ring(g, 'sand', (s * .84, .78 + k * .032, 0), .105, .017, n=12, seg=5)
        g.box('steel', (s * .84, .015, 0), (.3, .03, .3)); [bolt(g, (s * .84 + a, .03, b), 'y') for a in (-.11, .11) for b in (-.11, .11)]
    return [g.build('window_water', maxlen=0, ao_dist=.5, grime=.5)]


def board(k):  # loose barrier plank, centred (the game flies these on and off)
    g = Geo(); g.slab('plank', jag(1.78, .165 + .01 * k, 30 + k), -.022, .022)
    for s in (-1, 1):
        for y in (-.035, .04): g.rod('steel', (s * .82 + y * .3, y, .02), (s * .82 + y * .3, y, .03), .01, seg=6)
    return [g.build(f'board{k}', maxlen=0, bake=True, ground=False, ao_dist=.2, grime=0)]


# ---- weapon rack and ammo locker ----
def rack():
    g = Geo()
    for s in (-1, 1): cbox(g, 'steel', (s * .92, 1.12, -.04), (.07, 2.24, .07), .01); g.box('steel', (s * .92, .012, .0), (.2, .024, .3)); g.beam('steel', (s * .92, .03, .2), (s * .92, .5, -.02), .03)
    for k in range(6): cbox(g, 'plank', (0, 1.09 + k * .176, -.015 + .004 * (k % 2)), (1.78, .168, .03), .006)
    for y in (.98, 2.09): cbox(g, 'steel', (0, y, .0), (1.86, .05, .07), .008)
    cbox(g, 'steel', (0, .84, .0), (1.3, .42, .05), .008)
    for x in (-.3, .42): path(g, 'steel', [(x, 1.5, 0), (x, 1.47, .13), (x, 1.53, .15)], .009, 6)  # gun hooks
    cbox(g, 'steel', (0, .5, .06), (1.84, .03, .3), .006)
    for x, m in ((-.68, 'olive'), (-.45, 'olive'), (.66, 'olive')):
        cbox(g, m, (x, .6, .06), (.15, .17, .26), .012); cbox(g, m, (x, .695, .06), (.16, .025, .27), .008); path(g, 'steel', [(x, .71, .0), (x, .735, .02), (x, .735, .1), (x, .71, .12)], .006, 5)
    for x in (.2, .34): cbox(g, 'paper', (x, .55, .08), (.12, .07, .16), .004, ry=x)
    for s in (-.5, .5): path(g, 'steel', [(s, 2.1, 0), (s, 2.3, .06), (s, 2.33, .24)], .012, 6)
    g.slab('galv', [(-.75, 2.34), (.75, 2.34), (.68, 2.4), (-.68, 2.4)], .14, .34); g.box('lamp', (0, 2.332, .24), (1.3, .016, .1))
    return [g.build('rack', maxlen=0, ao_dist=.6, grime=.5)]


def ammo():
    g = Geo()
    for s in (-1, 1): cbox(g, 'plank', (s * .42, .03, 0), (.12, .06, .56), .008)
    cbox(g, 'olive', (0, .33, 0), (1.2, .54, .56), .03); cbox(g, 'olive', (0, .655, 0), (1.22, .09, .59), .025)
    g.box('amber', (0, .607, 0), (1.205, .012, .572))
    for s in (-1, 1):
        for x in (-.54, .54): cbox(g, 'olive', (x, .33, s * .28), (.06, .5, .03), .008); g.box('amber', (x, .33, s * .297), (.018, .36, .004))
        for x in (-.36, .36): cbox(g, 'galv', (x, .6, s * .298), (.07, .11, .02), .006); g.rod('galv', (x - .03, .57, s * .312), (x + .03, .57, s * .312), .008, seg=6)
        path(g, 'galv', [(s * .6, .42, -.13), (s * .66, .4, -.12), (s * .66, .4, .12), (s * .6, .42, .13)], .011, 6)
        for x in (-.58, .58): cbox(g, 'steel', (x, .09, s * .27), (.07, .07, .05), .01)
    for k in range(4): g.box('olive', (-.42 + k * .28, .703, 0), (.05, .012, .5))
    for k in range(3): x = -.09 + k * .09; g.lathe('brass', (x, .05), [(.026, .7), (.026, .79), (.02, .81), (.018, .84), (.006, .885), (0, .888)], 8)
    return [g.build('ammo', maxlen=0, ao_dist=.5, grime=.4, extra=wear(5, .6, top=.7, bot=0, freq=4))]


# ---- scenes ----
def checkpoint():  # same local frame as the story scene: sandbags toward +z, sign board at z -2.6
    g = Geo(); r = random.Random(3); n = 8
    for row in range(4):
        for i in range(n - (row > 2) * 3):
            a = -.95 + 1.9 * (i + (row % 2) * .5) / (n - .5); R = 2.2 + r.uniform(-.03, .03); bag(g, (math.sin(a) * R, .1 + row * .165, math.cos(a) * R), a, row * 20 + i)
    for k in range(3): bag(g, (-1.9 + k * .2, .1, .35 - k * .5), .6 + k, 90 + k)
    s = Geo(); cbox(s, 'galv', (0, 0, 0), (1.5, .035, .72), .01); s.box('navy', (0, .019, 0), (1.42, .004, .64))  # folding table on its side
    for x in (-.6, .6): path(s, 'steel', [(x, -.02, -.28), (x, -.7, -.28), (x, -.7, .28), (x, -.02, .28)], .013, 6)
    merge(g, s, xform((.35, .38, -.6), .25, 1.42))
    s = Geo()  # riot shield, curved
    for i in range(6):
        a, b = -.5 + i / 6, -.5 + (i + 1) / 6; A, B = (math.sin(a) * .6, .6 - math.cos(a) * .6), (math.sin(b) * .6, .6 - math.cos(b) * .6)
        for sd in (1, -1): poly(s, 'navy', [(A[0], A[1] + sd * .004, -.48), (B[0], B[1] + sd * .004, -.48), (B[0], B[1] + sd * .004, .48), (A[0], A[1] + sd * .004, .48)], (0, -sd * 9, 0))
    path(s, 'steel', [(-.1, .02, -.1), (-.1, .07, -.08), (-.1, .07, .08), (-.1, .02, .1)], .012, 6); s.box('white', (0, -.008, -.2), (.3, .006, .1)); merge(g, s, xform((1.15, .03, .75), .4))
    for i in range(14): x, z, a = r.uniform(-1.4, 1.5), r.uniform(-1.6, 1.2), r.uniform(0, 6); quad(g, 'paper', (x, .006 + i * .0006, z), (.21 * math.cos(a), 0, -.21 * math.sin(a)), (-.29 * math.sin(a), 0, -.29 * math.cos(a)))
    cbox(g, 'olive', (-1.0, .13, -1.0), (.5, .26, .32), .015, ry=.5); cbox(g, 'olive', (-1.0, .275, -1.0), (.52, .04, .34), .01, ry=.5)
    cbox(g, 'olive', (-1.0, .4, -1.0), (.3, .2, .14), .012, ry=.7); g.rod('steel', (-.9, .5, -1.05), (-.86, 1.15, -1.1), .005, seg=4)  # field radio
    for x in (-1.5, 1.5):  # notice board on a braced steel frame, work lamps over it
        cbox(g, 'galv', (x, 1.35, -2.68), (.08, 2.7, .08), .01); g.box('concrete', (x, .07, -2.68), (.5, .14, .5)); g.beam('galv', (x, 1.5, -2.7), (x, .12, -3.25), .04); g.box('concrete', (x, .06, -3.25), (.35, .12, .3))
    for y in (.93, 2.6): cbox(g, 'galv', (0, y, -2.68), (3.0, .06, .06), .008)
    g.box('galv', (0, 1.76, -2.645), (2.92, 1.66, .02)); [g.box('steel', (x, 1.76, -2.67), (.05, 1.66, .03)) for x in (-.8, 0, .8)]
    for x in (-.8, .8): path(g, 'steel', [(x, 2.6, -2.68), (x, 2.85, -2.6), (x, 2.87, -2.3)], .014, 6); cbox(g, 'steel', (x, 2.84, -2.25), (.34, .07, .16), .012, rx=.5); g.box('lamp', (x, 2.803, -2.27), (.28, .012, .11), rx=.5)
    return [g.build('checkpoint', maxlen=0, ao_dist=.7, grime=.5)]


def coil(g, x0, x1, y, z, R, turns):
    n = turns * 9; path(g, 'galv', [(x0 + (x1 - x0) * i / n, y + R * math.sin(2 * math.pi * i / 9), z + R * math.cos(2 * math.pi * i / 9)) for i in range(n + 1)], .006, 3)


def barricade():  # 11.6 m across the pier head
    g = Geo(); r = random.Random(8)
    for i, (w, h) in enumerate(((2.0, 1.2), (2.2, 1.7), (2.1, 1.25), (2.2, 1.75), (2.0, 1.2))): crate(g, (-4.65 + i * 2.32, 0, r.uniform(-.1, .1)), (w, h, 1.15), r.uniform(-.1, .1))
    crate(g, (-4.4, 1.2, 0), (.95, .7, .8), .3); crate(g, (4.5, 1.2, .05), (1.1, .75, .8), -.25)
    for row in range(3):
        for i in range(17 - row): bag(g, (-4.7 + i * .58 + (row % 2) * .29, .1 + row * .165, .84), r.uniform(-.1, .1), 200 + row * 30 + i)
    cbox(g, 'hazard', (0, 2.05, .5), (11.2, .2, .07), .01); [cbox(g, 'steel', (x, 1.1, .56), (.09, 2.2, .07), .01) for x in (-5.2, -1.2, 1.2, 5.2)]
    coil(g, -5.5, 5.5, 2.35, .1, .3, 16)
    return [g.build('barricade', maxlen=1.0, ao_dist=.9, grime=.8)]


def gatehouse():  # replaces the first-pass booth; same footprint and collider
    g = Geo(); bw, bd = 3.2, 2.4
    cbox(g, 'concrete', (.9, .06, 0), (7.4, .12, 3.8), .03)
    for sz in (-1, 1):
        for k in range(12): g.box('yellow' if k % 2 else 'void', (-2.48 + k * .615, .062, sz * 1.903), (.6, .085, .008))
    for sz in (-1, 1): ribbed(g, 'white', -bw / 2 + .06, bw / 2 - .06, .16, 1.12, sz * (bd / 2 - .03), .012, .16)
    g.box('white', (0, .62, 0), (bw - .08, .98, bd - .14))
    for s in (-1, 1): g.box('navy', (0, .98, s * (bd / 2 + .0)), (bw - .1, .16, .012)); g.box('navy', (s * (bw / 2 - .035), .98, 0), (.014, .16, bd - .1))
    for y in (.14, 1.15): cbox(g, 'steel', (0, y, 0), (bw + .08, .07, bd + .08), .012)
    for sx in (-1, 1):
        for sz in (-1, 1): cbox(g, 'steel', (sx * (bw / 2 - .04), 1.4, sz * (bd / 2 - .04)), (.11, 2.6, .11), .014)
    for sz in (-1, 1):
        g.box('glass', (0, 1.88, sz * (bd / 2 - .03)), (bw - .1, 1.4, .015))
        for x in (-.5, .42, 1.28): cbox(g, 'steel', (x, 1.88, sz * (bd / 2 - .03)), (.05, 1.42, .06), .008)
        cbox(g, 'steel', (0, 2.57, sz * (bd / 2 - .03)), (bw, .07, .08), .01)
    for sx in (-1, 1): g.box('glass', (sx * (bw / 2 - .03), 1.88, 0), (.015, 1.4, bd - .1)); cbox(g, 'steel', (sx * (bw / 2 - .03), 1.88, .1), (.06, 1.42, .05), .008)
    z = bd / 2 + .025; cbox(g, 'white', (.85, .72, z), (.84, 1.12, .045), .01); cbox(g, 'steel', (.85, .4, z + .02), (.7, .3, .012), .004)  # door, kick plate, handle, step
    for x in (.45, 1.25): cbox(g, 'white', (x, 1.9, z), (.07, 1.28, .045), .008)
    path(g, 'galv', [(.53, 1.0, z + .02), (.53, 1.02, z + .07), (.53, 1.22, z + .07), (.53, 1.24, z + .02)], .012, 6); [g.rod('steel', (1.28, y, z), (1.28, y + .12, z), .018, seg=6) for y in (.3, 1.1, 2.3)]
    g.box('grate', (.85, .14, bd / 2 + .3), (1.0, .05, .45))
    cbox(g, 'steel', (0, 2.76, 0), (bw + .9, .16, bd + .9), .03); ribbed(g, 'galv', -bw / 2 - .35, bw / 2 + .35, 2.845, 2.85, 0); g.box('white', (0, 2.655, 0), (bw + .8, .05, bd + .8))
    for s in (-1, 1): g.box('lamp', (s * .8, 2.625, 0), (.9, .016, .16)); g.box('lamp', (s * .9, 2.625, bd / 2 + .25), (.5, .016, .1))
    for s in (-1, 1): g.rod('galv', (s * (bw / 2 + .06), .15, -bd / 2 - .05), (s * (bw / 2 + .06), 2.66, -bd / 2 - .05), .035, seg=8)  # downpipes
    cbox(g, 'galv', (-.9, 3.05, -.3), (.9, .42, .7), .02); g.cyl('void', (-.9, -.3), 3.262, 3.268, .26, seg=14); [g.box('galv', (-.9, 3.275, -.3), (.56, .012, .02), ry=a) for a in (0, 1.05, 2.1)]
    g.rod('steel', (1.2, 2.84, -.8), (1.2, 4.6, -.8), .018, seg=6); [g.rod('steel', (1.2 - .3 + k * .05, 4.1 + k * .2, -.8), (1.5 - k * .05, 4.1 + k * .2, -.8), .006, seg=4) for k in range(3)]
    g.lathe('lamp', (.4, .7), [(.1, 2.84), (.1, 2.96), (.06, 3.03), (0, 3.04)], 12)
    cbox(g, 'steel', (0, 1.06, -bd / 2 + .38), (bw - .3, .05, .62), .01); cbox(g, 'void', (-.5, 1.32, -bd / 2 + .3), (.56, .36, .05), .01); g.box('win', (-.5, 1.32, -bd / 2 + .328), (.5, .3, .004)); g.box('void', (-.5, 1.1, -bd / 2 + .3), (.12, .1, .1))
    cbox(g, 'void', (-.45, 1.095, -bd / 2 + .55), (.42, .02, .15), .004); cbox(g, 'navy', (.45, 1.17, -bd / 2 + .35), (.25, .18, .2), .02); g.cyl('white', (.15, -bd / 2 + .5), 1.085, 1.18, .04, seg=10)
    cbox(g, 'rubber', (-.3, .62, .0), (.5, .1, .5), .03); cbox(g, 'rubber', (-.3, 1.28, .24), (.46, .55, .07), .03); g.rod('steel', (-.3, .15, 0), (-.3, .6, 0), .03, seg=8)
    cbox(g, 'yellow', (0, 3.15, bd / 2 + .3), (2.2, .5, .08), .012); g.box('void', (0, 3.15, bd / 2 + .343), (2.0, .34, .008))
    for s in (-1, 1): g.box('steel', (s * .8, 2.88, bd / 2 + .3), (.05, .2, .05))
    for k in range(3): g.box('yellow', (-.5 + k * .5, 3.15, bd / 2 + .349), (.3, .06, .004), rz=.8); g.box('yellow', (-.42 + k * .5, 3.15, bd / 2 + .349), (.3, .06, .004), rz=-.8)
    px = 3.4  # barrier machine, raised boom, counterweight
    cbox(g, 'yellow', (px, .62, -1.2), (.42, 1.0, .42), .025); cbox(g, 'steel', (px, 1.15, -1.2), (.47, .07, .47), .02); g.box('steel', (px, .6, -.985), (.3, .7, .012)); bolt(g, (px + .1, .62, -.98), r=.02)
    g.rod('steel', (px, 1.0, -1.02), (px, 1.0, -.86), .09, seg=12); A = V3((px, 1.0, -.92)); D = V3((math.cos(1.25), math.sin(1.25), 0)); g.beam('hazard', A - D * .1, A + D * 4.6, .05, .11); g.beam('steel', A - D * .75, A, .07, .13)
    cbox(g, 'steel', tuple(A - D * .75), (.22, .3, .2), .02, rz=-.32); g.rod('lamp', A + D * 4.6, A + D * 4.68, .05, seg=8)
    for x in (-2.0, 4.3): g.lathe('yellow', (x, 1.4), [(.11, .12), (.11, 1.08), (.085, 1.15), (0, 1.18)], 12); g.cyl('void', (x, 1.4), .8, .92, .113, seg=12, caps=False); g.cyl('steel', (x, 1.4), .12, .15, .18, seg=12)
    return [g.build('gatehouse', maxlen=1.0, ao_dist=1.4, grime=.8, extra=wear(9, .7, top=2.7, bot=.1, freq=2))]


def jersey():
    g = Geo(); prof = [(-.4, 0), (.4, 0), (.4, .07), (.38, .1), (.2, .33), (.14, 1.0), (.11, 1.05), (-.11, 1.05), (-.14, 1.0), (-.2, .33), (-.38, .1), (-.4, .07)]
    r = random.Random(5); n = 9; rows = []
    for i in range(n + 1):  # cast in sections so the edges can be chipped and worn
        x = -1.8 + 3.6 * i / n; rows.append(g.verts([(x, y - (r.uniform(0, .045) if y > .95 and 0 < i < n else 0) - (.05 if y > .95 and i in (0, n) else 0), z * (1 - (r.uniform(0, .09) if y > .9 else 0))) for z, y in prof]))
    m = len(prof)
    for i in range(n):
        for k in range(m): j = (k + 1) % m; a, b = rows[i], rows[i + 1]; poly(g, 'concrete', [g.V[a + k], g.V[b + k], g.V[b + j], g.V[a + j]], (-1.8 + 3.6 * (i + .5) / n, .25 if .3 > prof[k][1] else .6, 0))
    poly(g, 'concrete', [g.V[rows[0] + k] for k in range(m)], (0, .5, 0)); poly(g, 'concrete', [g.V[rows[-1] + k] for k in range(m)], (0, .5, 0))
    used = len(rows) * m; g.V = g.V[used:]; g.F = [(tuple(i - used for i in f), a, b) for f, a, b in g.F]
    for s in (-1, 1):
        for x in (-.9, .9): g.box('void', (x, .045, s * .395), (.42, .07, .02))
        path(g, 'rust', [(s * 1.1, 1.0, -.05), (s * 1.1, 1.13, -.04), (s * 1.1, 1.13, .04), (s * 1.1, 1.0, .05)], .011, 6)
        for x in (-1.5, 0, 1.5): cbox(g, 'orange', (x, .8, s * .168), (.16, .07, .02), .005)
        for y in (.3, .8): ring(g, 'rust', (s * 1.83, y, 0), .045, .01, n=10, seg=5)
    return [g.build('jersey', maxlen=0, sharp=50, ao_dist=.8, grime=.6, extra=wear(3, .5, bot=0., freq=3))]


# ---- stations ----
def breaker():  # main power: the lever is the game's
    g = Geo(); cbox(g, 'concrete', (0, .1, 0), (1.6, .2, .66), .02); cbox(g, 'olive', (0, 1.2, -.02), (1.4, 2.0, .46), .02); cbox(g, 'steel', (0, 2.24, 0), (1.5, .07, .58), .015)
    for s in (-1, 1):
        cbox(g, 'olive', (s * .345, 1.2, .215), (.66, 1.88, .03), .01); [g.rod('steel', (s * .69, y, .23), (s * .69, y + .14, .23), .017, seg=6) for y in (.45, 1.15, 1.85)]
        for k in range(5): g.box('void', (s * .345, .42 + k * .05, .231), (.4, .018, .006))
        for k in range(2): x = s * .345 + (k - .5) * .24; g.rod('galv', (x, 1.93, .225), (x, 1.93, .26), .08, seg=14); g.rod('paper', (x, 1.93, .258), (x, 1.93, .263), .066, seg=14); g.box('red', (x, 1.945, .266), (.006, .07, .003), rz=.5)
        g.rod('galv', (s * .45, 2.26, -.1), (s * .45, 3.4, -.1), .045, seg=8); ring(g, 'galv', (s * .45, 2.3, -.1), .05, .016, n=10, seg=5)
    cbox(g, 'steel', (0, 1.3, .25), (.34, .62, .05), .012); g.box('void', (0, 1.3, .277), (.1, .5, .006)); [bolt(g, (x, y, .275)) for x in (-.13, .13) for y in (1.05, 1.55)]
    g.box('hazard', (0, .75, .234), (1.2, .12, .006))
    for k, m in enumerate(('red', 'amber', 'lamp')): g.rod('steel', (.36 + k * .09, 1.62, .228), (.36 + k * .09, 1.62, .245), .03, seg=10); g.rod(m, (.36 + k * .09, 1.62, .245), (.36 + k * .09, 1.62, .262), .022, seg=10)
    return [g.build('breaker', maxlen=0, ao_dist=.6, grime=.7, extra=wear(4, .9, top=2.2, bot=.2, freq=2))]


def panel():  # trap control box on a post; front +z, centred on the old 1.3 m panel
    g = Geo(); cbox(g, 'galv', (0, .6, -.06), (.09, 1.2, .07), .01); g.box('steel', (0, .012, -.06), (.3, .024, .24)); cbox(g, 'yellow', (0, 1.3, 0), (.5, .8, .17), .02); cbox(g, 'steel', (0, 1.73, .02), (.56, .05, .26), .012)
    cbox(g, 'steel', (0, 1.32, .09), (.4, .58, .02), .006); g.box('hazard', (0, .955, .087), (.46, .07, .004))
    for x in (-.1, .1): g.rod('void', (x, 1.45, .1), (x, 1.45, .115), .055, seg=12)
    g.rod('red', (-.1, 1.45, .115), (-.1, 1.45, .14), .045, seg=12); g.rod('lamp', (.1, 1.45, .115), (.1, 1.45, .13), .035, seg=12); cbox(g, 'void', (0, 1.2, .105), (.07, .2, .015), .004); g.rod('steel', (0, 1.18, .11), (0, 1.27, .19), .013, seg=6); g.rod('red', (0, 1.265, .187), (0, 1.3, .22), .024, seg=8)
    path(g, 'rubber', [(.15, .9, 0), (.17, .5, -.02), (.2, .05, 0), (.5, .02, .05)], .016, 6)
    return [g.build('panel', maxlen=0, ao_dist=.5, grime=.5, extra=wear(7, .7, top=1.7, bot=0, freq=4))]


def coilpost():  # electrified gate pole; the glowing ball at 2.7 m is the game's
    g = Geo(); g.box('concrete', (0, .08, 0), (.45, .16, .45)); cbox(g, 'steel', (0, 1.0, 0), (.2, 1.7, .2), .02); g.box('hazard', (0, .5, 0), (.206, .3, .206)); g.cyl('white', (0, 0), 1.85, 2.5, .06, seg=10)
    for k in range(5): g.lathe('white', (0, 0), [(.06, 1.88 + k * .12), (.13, 1.9 + k * .12), (.12, 1.93 + k * .12), (.06, 1.95 + k * .12)], 12)
    for k in range(6): ring(g, 'brass', (0, .95 + k * .1, 0), .155, .016, n=12, seg=5)
    g.cyl('brass', (0, 0), 2.5, 2.58, .1, seg=12); path(g, 'rubber', [(.1, .3, 0), (.24, .12, .02), (.5, .02, .1)], .02, 6)
    return [g.build('coilpost', maxlen=0, ao_dist=.5, grime=.5)]


def reactor():  # frame round the game's glowing core (r 0.6, y 0.6-3.0)
    g = Geo(); cbox(g, 'steel', (0, .12, 0), (3, .24, 3), .03); cbox(g, 'olive', (0, .42, 0), (2.5, .38, 2.5), .05); g.lathe('steel', (0, 0), [(1.1, .6), (1.05, .72), (.75, .74)], 20)
    for s in (-1, 1): g.box('hazard', (0, .12, s * 1.503), (2.9, .14, .006)); g.box('hazard', (s * 1.503, .12, 0), (.006, .14, 2.9))
    for k in range(4):
        a = math.pi / 4 + k * P2; c, s = math.cos(a), math.sin(a); cbox(g, 'steel', (c * .98, 1.9, s * .98), (.12, 2.5, .2), .02, ry=-a); g.rod('brass', (c * 1.35, .3, s * 1.35), (c * 1.35, 1.5, s * 1.35), .07, seg=10); path(g, 'brass', [(c * 1.35, 1.5, s * 1.35), (c * 1.2, 1.7, s * 1.2), (c * .98, 1.75, s * .98)], .05, 8)
        for y in (.75, 1.35): ring(g, 'steel', (c * 1.35, y, s * 1.35), .075, .02, n=10, seg=5)
    for y in (1.0, 1.8, 2.6): ring(g, 'steel', (0, y, 0), .86, .07, n=24, seg=8); ring(g, 'brass', (0, y + .1, 0), .84, .02, n=24, seg=5)
    g.lathe('steel', (0, 0), [(.7, 3.0), (1.1, 3.04), (1.1, 3.16), (.7, 3.3), (.3, 3.36), (0, 3.36)], 20, cap_bot=True)
    return [g.build('reactor', maxlen=0, ao_dist=.8, grime=.5)]


# ---- yard dressing ----
def lighttower():  # towable work lights, 5.4 m
    g = Geo(); cbox(g, 'yellow', (0, .78, 0), (1.5, .75, .95), .05); cbox(g, 'steel', (0, .36, 0), (1.9, .1, .8), .015); g.beam('steel', (-.9, .36, 0), (-1.9, .42, 0), .08); g.rod('steel', (-1.75, .42, .06), (-1.75, .03, .06), .025, seg=8)
    for s in (-1, 1):
        g.rod('rubber', (.1, .3, s * .48), (.1, .3, s * .66), .3, seg=18); g.rod('galv', (.1, .3, s * .655), (.1, .3, s * .67), .16, seg=12); cbox(g, 'steel', (.1, .64, s * .57), (.75, .03, .22), .01)
        for k in range(6): g.box('void', (.45, .6 + k * .055, s * .478), (.4, .025, .006))
        cbox(g, 'yellow', (-.35, .8, s * .478), (.5, .5, .02), .008); g.rod('steel', (.85, .36, s * .4), (.95, .03, s * .75), .025, seg=6); g.box('steel', (.95, .02, s * .75), (.2, .03, .2))
    for y0, y1, t in ((.4, 2.3, .13), (2.2, 3.9, .1), (3.8, 5.2, .07)): cbox(g, 'galv', (.5, (y0 + y1) / 2 + .3, 0), (t, y1 - y0, t), .01)
    cbox(g, 'galv', (.5, 5.5, 0), (.08, .08, 1.7), .01); g.rod('steel', (.3, 1.16, .25), (.3, 1.5, .25), .03, seg=8)
    for z in (-.7, -.24, .24, .7): cbox(g, 'steel', (.36, 5.46, z), (.16, .34, .4), .02, rz=-.45); g.box('lamp', (.278, 5.42, z), (.012, .28, .34), rz=-.45)
    return [g.build('lighttower', maxlen=0, ao_dist=.8, grime=.7, extra=wear(11, .7, top=1.1, bot=.1, freq=3))]


def pallets():
    g = Geo(); r = random.Random(2)
    for k in range(6): pallet(g, k * .132, r.uniform(-.03, .03), r.uniform(-.03, .03), r.uniform(-.05, .05))
    s = Geo(); pallet(s, 0); merge(g, s, xform((.95, .56, .1), .05, 0, 1.36))
    return [g.build('pallets', maxlen=0, ao_dist=.5, grime=.6)]


def reel():  # cable drum standing on its rim, axle along z
    g = Geo(); R = .7
    for s in (-1, 1):
        g.rod('plank', (0, R, s * .36), (0, R, s * .42), R, seg=22); ring(g, 'steel', (0, R, s * .39), R - .004, .016, n=22, seg=5, axis='z')
        g.rod('steel', (0, R, s * .41), (0, R, s * .43), .13, seg=12); g.rod('void', (0, R, s * .425), (0, R, s * .435), .05, seg=10); [bolt(g, (.3 * math.cos(a), R + .3 * math.sin(a), s * .42), 'z' if s > 0 else '-z', .02) for a in (0, 1.57, 3.14, 4.71)]
        for x in (-.42, .42): g.prism('plank', [(s * .3, 0), (s * .48, 0), (s * .48, .14)], x - .05, x + .05)
    for k in range(9): ring(g, 'rubber', (0, R, -.31 + k * .0775), .45 + .012 * (k % 2), .04, n=20, seg=6, axis='z')
    path(g, 'rubber', [(.46, R, .2), (.6, .3, .3), (.85, .05, .5), (1.3, .04, .6)], .035, 6)
    return [g.build('reel', maxlen=0, ao_dist=.6, grime=.6)]


def dumpster():
    g = Geo(); w, d = 1.9, 1.15
    for z, s in ((d / 2, 1), (-d / 2, -1)): g.slab('navy', [(-w / 2, .2), (w / 2, .2), (w / 2 + .12, 1.25 - .0), (-w / 2 - .12, 1.25)], z - .02, z + .02)
    for s in (-1, 1): g.beam('navy', (s * w / 2, .2, 0), (s * (w / 2 + .12), 1.25, 0), d, .03)
    g.box('navy', (0, .22, 0), (w, .04, d)); g.box('void', (0, .95, 0), (w - .02, .02, d - .05)); [cbox(g, 'navy', (x, .72, s * (d / 2 + .04)), (.07, 1.0, .06), .012) for x in (-.6, 0, .6) for s in (-1, 1)]
    for s in (-1, 1): cbox(g, 'navy', (0, 1.25, s * (d / 2 + .02)), (w + .34, .08, .08), .015); cbox(g, 'steel', (s * (w / 2 + .14), .9, 0), (.1, .14, d * .7), .015)
    cbox(g, 'rubber', (-.52, 1.32, 0), (1.02, .04, d + .12), .012, rx=.0); cbox(g, 'rubber', (.55, 1.62, -d / 2 + .1), (1.0, .04, .95), .012, rx=-1.1); bag(g, (.5, 1.08, .1), .4, 5, (.7, .4, .55), 'rubber'); bag(g, (.2, 1.05, -.2), 1.4, 6, (.6, .4, .5), 'tarp')
    for x in (-.75, .75):
        for z in (-.4, .4): g.rod('rubber', (x - .03, .09, z), (x + .03, .09, z), .09, seg=10); g.box('steel', (x, .17, z), (.1, .06, .1))
    return [g.build('dumpster', maxlen=.8, ao_dist=.7, grime=.8, extra=wear(13, 1.0, top=1.25, bot=.15, freq=3))]


def lashbin():  # open steel bin of container lashing rods and twistlocks
    g = Geo(); w, d, h = 1.7, .8, .75; [cbox(g, 'orange', (sx * w / 2, h / 2 + .1, sz * d / 2), (.07, h + .2, .07), .01) for sx in (-1, 1) for sz in (-1, 1)]
    for y in (.16, .5, h + .1): [cbox(g, 'orange', (0, y, s * d / 2), (w, .05, .04), .008) for s in (-1, 1)]; [cbox(g, 'orange', (s * w / 2, y, 0), (.04, .05, d), .008) for s in (-1, 1)]
    for s in (-1, 1): g.box('grate', (0, .33, s * (d / 2 - .02)), (w - .05, .32, .012)); g.box('grate', (s * (w / 2 - .02), .33, 0), (.012, .32, d - .05))
    g.box('grate', (0, .15, 0), (w, .03, d)); r = random.Random(7)
    for k in range(16): z, y = r.uniform(-.3, .3), .3 + r.uniform(0, .42); a = r.uniform(-.1, .1); g.rod('rust' if k % 3 else 'galv', (-1.1 + r.uniform(0, .3), y + a, z), (.85 + r.uniform(0, .4), y - a, z + r.uniform(-.06, .06)), .016, seg=6)
    for k in range(9): cbox(g, 'rust', (r.uniform(-.7, .7), .25 + r.uniform(0, .35), r.uniform(-.3, .3)), (.13, .1, .1), .02, ry=r.uniform(0, 3), rx=r.uniform(0, 1))
    return [g.build('lashbin', maxlen=0, ao_dist=.5, grime=.6, extra=wear(15, .9, top=.85, bot=.05, freq=4))]


def tyres():
    g = Geo(); r = random.Random(9)
    def tyre(c, rx=0, ry=0):
        s = Geo(); s.lathe('rubber', (0, 0), [(.3, .03), (.36, .0), (.5, .0), (.56, .05), (.57, .12), (.57, .18), (.56, .25), (.5, .3), (.36, .3), (.3, .27), (.33, .15), (.3, .03)], 20, uv='box')
        for k in range(20): a = k * math.pi / 10; s.box('rubber', (.57 * math.cos(a), .15, .57 * math.sin(a)), (.025, .2, .07), ry=-a + .0)
        merge(g, s, xform(c, ry, rx))
    for k in range(3): tyre((r.uniform(-.05, .05), k * .3, r.uniform(-.05, .05)), 0, k)
    tyre((.98, .06, .1), 0, .4); tyre((.55, .6, .62), 1.25, .4)
    return [g.build('tyres', maxlen=0, sharp=40, ao_dist=.5, grime=.4)]


def cone():
    g = Geo(); cbox(g, 'rubber', (0, .02, 0), (.38, .04, .38), .012); g.lathe('orange', (0, 0), [(.135, .04), (.095, .3)], 14); g.lathe('paper', (0, 0), [(.0955, .3), (.07, .46)], 14); g.lathe('orange', (0, 0), [(.07, .46), (.035, .7), (.02, .71), (0, .71)], 14)
    return [g.build('cone', maxlen=0, ao_dist=.3, grime=.4)]


def tarp():  # strapped cargo under a tarpaulin, 2.4 x 1.5 x 1.6
    g = Geo(); pallet(g, 0, -.6); pallet(g, 0, .6); w, d, h = 2.3, 1.35, 1.35; o = V3((3, 7, 1)); y0 = .14
    def D(u, v, p): e = min(u, 1 - u, 1); return .05 * noise.noise(p * 2.2 + o) + .025 * noise.noise(p * 6 + o) + (.05 * math.sin(p.x * 9 + p.z * 9) * (1 - v) if v < .35 else 0)
    c = [(-w / 2, d / 2), (w / 2, d / 2), (w / 2, -d / 2), (-w / 2, -d / 2)]
    nb = (10, 6, 10, 6); rings = []
    for j in range(8):
        v = j / 7; y = y0 + (h if j == 7 else h * v); ins = (0, 0, 0, 0, 0, .01, .04, .12)[j]; row = []
        for k in range(4):
            a, b = V3((c[k][0], 0, c[k][1])), V3((c[(k + 1) % 4][0], 0, c[(k + 1) % 4][1]))
            for i in range(nb[k]):
                p = a.lerp(b, i / nb[k]); q = V3((p.x * (1 - ins), y, p.z * (1 - ins * 1.4))); n = V3((p.x / w, 0, p.z / d)).normalized(); q += n * (D(i / nb[k], v, q) + .06 * (1 - v)); q.y += .05 * noise.noise(q * 1.7 + o) if j > 4 else 0; row.append(tuple(q))
        rings.append(row)
    N = len(rings[0])
    b = g.verts([p for row in rings for p in row])
    for j in range(7):
        for i in range(N): k = (i + 1) % N; g.face((b + j * N + i, b + j * N + k, b + (j + 1) * N + k, b + (j + 1) * N + i), 'tarp')
    top = rings[-1]; cy = sum(p[1] for p in top) / N + .04; t = g.verts([(0, cy, 0)])
    for i in range(N): g.face((b + 7 * N + i, b + 7 * N + (i + 1) % N, t), 'tarp')
    for x in (-.6, .6): path(g, 'orange', [(x, .1, d / 2 + .09), (x, y0 + h * .9, d / 2 + .05), (x, y0 + h + .05, d / 2 - .1), (x, y0 + h + .07, 0), (x, y0 + h + .05, -d / 2 + .1), (x, y0 + h * .9, -d / 2 - .05), (x, .1, -d / 2 - .09)], .022, 4)
    return [g.build('tarp', maxlen=0, sharp=60, ao_dist=.6, grime=.8)]


def drain():  # 3 m trench drain, flush with the concrete
    g = Geo(); g.box('void', (0, .002, 0), (3.0, .004, .4))
    for s in (-1, 1): g.box('steel', (0, .008, s * .215), (3.04, .016, .03)); g.box('steel', (s * 1.51, .008, 0), (.03, .016, .46))
    for k in range(50): g.box('rust', (-1.47 + k * .06, .007, 0), (.018, .012, .4))
    for k in (-.5, .5): g.box('steel', (k, .008, 0), (.04, .016, .4))
    return [g.build('drain', maxlen=0, ground=False, ao_dist=.1, grime=0)]


# ---- third pass: fittings for the big machines, and small clutter the game only draws close up ----
def stackfit():  # bolts onto the reach stacker (same local frame)
    g = Geo()
    for sx in (-1, 1):
        for zz, x0 in ((2.4, 1.95), (-2.2, 1.6)):
            X = sx * (x0 + .35)
            g.rod('steel', (X, .9, zz), (X + sx * .07, .9, zz), .2, seg=12)
            for k in range(10): a = k * math.pi / 5; g.rod('galv', (X, .9 + .31 * math.cos(a), zz + .31 * math.sin(a)), (X + sx * .05, .9 + .31 * math.cos(a), zz + .31 * math.sin(a)), .024, seg=6)
            for k in range(24): a = k * math.pi / 12; g.box('rubber', (sx * (x0 + .17), .9 + .9 * math.cos(a), zz + .9 * math.sin(a)), (.3, .05, .09), rx=a)
        path(g, 'yellow', [(sx * 1.5, 2.0, -1.6), (sx * 1.5, 2.95, -1.6), (sx * 1.5, 2.95, -.5), (sx * 1.5, 2.0, -.5)], .022); g.rod('yellow', (sx * 1.5, 2.5, -1.6), (sx * 1.5, 2.5, -.5), .018, seg=6)
        for k in range(5): g.box('rubber', (sx * 1.605, 1.1 + k * .18, .2), (.012, .07, 1.5 - k * .1))
        cbox(g, 'red', (sx * 1.35, 1.75, -3.76), (.22, .12, .05), .01); cbox(g, 'orange', (sx * 1.35, 1.6, -3.76), (.22, .1, .05), .01)
        cbox(g, 'steel', (sx * 1.2, 2.12, 3.6), (.26, .22, .16), .02); g.box('lamp', (sx * 1.2, 2.12, 3.685), (.2, .16, .012))
        cbox(g, 'steel', (sx * 1.63, 1.45, -.75), (.08, .5, .75), .02); bolt(g, (sx * 1.67, 1.6, -.5), 'x')
    a, b = V3((.55, 2.77, -1.9)), V3((.55, 6.43, 6.3)); u = V3((0, .913, -.407)) * .52
    for o in (-.28, -.16, -.04): g.rod('rubber', tuple(a.lerp(b, .08) + u + V3((o, 0, 0))), tuple(a.lerp(b, .7) + u + V3((o, 0, 0))), .028, seg=6)
    for k in range(6): g.beam('steel', tuple(a.lerp(b, .12 + k * .11) + u + V3((-.4, .03, 0))), tuple(a.lerp(b, .12 + k * .11) + u + V3((.1, .03, 0))), .05, .05)
    for o in (-.3, .3): path(g, 'rubber', [(.55 + o, 6.2, 6.0), (.55 + o * 1.3, 5.6, 5.5), (.55 + o * 1.6, 5.35, 5.8), (.55 + o * 1.4, 5.75, 6.2)], .03)
    for z in (-3.3, -2.3): path(g, 'steel', [(-.9, 3.22, z), (-.9, 3.34, z), (-.5, 3.34, z), (-.5, 3.22, z)], .016)
    g.cyl('rust', (1.1, -2.2), 3.5, 3.95, .11, seg=10); g.rod('steel', (1.1, 4.08, -2.2), (1.2, 4.25, -2.28), .07, seg=8)
    g.box('paper', (-1.612, 1.75, 2.0), (.01, .3, .9)); g.box('paper', (1.612, 1.75, 2.0), (.01, .3, .9)); path(g, 'rubber', [(-1.4, 2.52, 1.69), (-.8, 3.5, 1.7)], .014)
    return [g.build('stackfit', maxlen=0, sharp=40, ao_dist=.5, grime=.8)]


def cranefit():  # ladders, cabinets and cables on the yard crane's legs (same frame as hb_crane: legs at x +-11.5, z -5 and 9)
    g = Geo()
    for sx in (-1, 1):
        x, z = sx * 11.5, 9; zf = z + .72
        for o in (-.22, .22): g.rod('galv', (x + o, 2.9, zf), (x + o, 19.2, zf - .12), .025, seg=6)
        for k in range(46): y = 3.0 + k * .35; g.rod('galv', (x - .22, y, zf - .007 * (y - 2.9)), (x + .22, y, zf - .007 * (y - 2.9)), .014, seg=4, caps=False)
        for k in range(13):
            y = 5.2 + k * 1.1; pts = [(x + .36 * math.cos(t), y, zf + .36 * math.sin(t) + .05) for t in [i * math.pi / 6 for i in range(7)]]
            for p, q in zip(pts, pts[1:]): g.beam('yellow', p, q, .012, .05)
        for t in (.5, 1.57, 2.64): g.beam('yellow', (x + .36 * math.cos(t), 5.2, zf + .36 * math.sin(t) + .05), (x + .36 * math.cos(t), 18.4, zf + .36 * math.sin(t) + .05), .035, .01)
        for zz in (-5, 9):
            xi = x - sx * .6
            cbox(g, 'galv', (xi - sx * .1, 3.75, zz), (.24, .9, .6), .02); cbox(g, 'steel', (xi - sx * .225, 3.75, zz), (.02, .8, .5), .006); g.box('yellow', (xi - sx * .238, 3.95, zz), (.006, .16, .18))
            for o in (-.18, 0, .18): g.rod('rubber', (xi - sx * .02, 4.2, zz + o), (xi + sx * .06, 18.6, zz + o), .025, seg=5, caps=False)
            for k in range(8): g.box('galv', (xi + sx * .005 * k, 5 + k * 1.8, zz), (.07, .05, .52))
            cbox(g, 'steel', (xi - sx * .16, 6.2, zz + .35), (.2, .3, .42), .03); g.box('lamp', (xi - sx * .27, 6.17, zz + .35), (.012, .22, .34))
            path(g, 'rubber', [(xi - sx * .1, 3.3, zz + .1), (xi - sx * .25, 2.7, zz + .3), (xi, 2.3, zz + .6)], .03); g.box('paper', (x, 3.3, zz + (.62 if zz < 0 else -.62)), (.6, .4, .012))
    return [g.build('cranefit', maxlen=0, sharp=40, ground=False, ao_dist=.5, grime=0)]


def litter(k):
    g = Geo(); r = random.Random(40 + k)
    for i in range(4): a = r.uniform(0, 6.3); c = V3((r.uniform(-.6, .6), .034, r.uniform(-.35, .35))); d = V3((math.cos(a) * .06, 0, math.sin(a) * .06)); g.rod(('red', 'galv', 'navy', 'orange')[(i + k) % 4], c - d, c + d, .033, seg=8)
    for i in range(2): a = r.uniform(0, 6.3); c = V3((r.uniform(-.6, .6), .036, r.uniform(-.35, .35))); d = V3((math.cos(a), 0, math.sin(a))); g.rod('olive', c - d * .1, c + d * .06, .035, seg=8); g.rod('olive', c + d * .06, c + d * .15, .015, seg=6)
    for i in range(5): g.box('paper', (r.uniform(-.8, .8), .006 + i * .002, r.uniform(-.5, .5)), (.21, .003, .29), ry=r.uniform(0, 6), rz=r.uniform(-.05, .05))
    if k == 0: cbox(g, 'plank', (.25, .16, -.2), (.5, .3, .36), .01, ry=.5); g.box('plank', (.02, .34, -.06), (.3, .008, .34), ry=.5, rz=-.7); g.box('plank', (-.35, .012, .15), (.8, .012, .5), ry=1.1)
    if k == 1: bag(g, (.2, .18, -.15), .6, 3, (.6, .36, .5), 'void'); bag(g, (-.3, .15, -.1), 1.9, 4, (.5, .3, .42), 'rubber')
    if k == 2: path(g, 'rubber', [(-.8, .02, -.2), (-.3, .02, .1), (.1, .02, -.15), (.6, .02, .05), (.9, .02, -.2)], .018); cbox(g, 'orange', (-.1, .1, -.25), (.3, .2, .22), .02, ry=.3); g.rod('brass', (.4, .012, .2), (.46, .012, .23), .012, seg=6)
    return [g.build('litter%d' % k, maxlen=0, ground=False, ao_dist=.25, grime=0)]


def weeds():
    g = Geo(); r = random.Random(77)
    for t in range(6):
        cx, cz = r.uniform(-.8, .8), r.uniform(-.1, .1)
        for i in range(9):
            a, h, l = r.uniform(0, 6.3), r.uniform(.12, .42), r.uniform(.05, .2); w = .012; p = V3((-math.sin(a) * w, 0, math.cos(a) * w)); b = V3((cx, 0, cz)); m = b + V3((math.cos(a) * l * .4, h * .65, math.sin(a) * l * .4)); e = b + V3((math.cos(a) * l, h, math.sin(a) * l))
            for s in (1, -1): poly(g, 'olive', [tuple(b - p), tuple(b + p), tuple(m + p * .8), tuple(m - p * .8)], tuple(m + V3((math.cos(a), -.2, math.sin(a))) * s)); poly(g, 'olive' if i % 3 else 'sand', [tuple(m - p * .8), tuple(m + p * .8), tuple(e)], tuple(m + V3((math.cos(a), -.2, math.sin(a))) * s))
    return [g.build('weeds', maxlen=0, ground=False, ao_dist=.15, grime=.1)]


def locks():  # twistlocks and lashing rods dropped in a heap
    g = Geo(); r = random.Random(5)
    for k in range(11): cbox(g, 'rust' if k % 3 else 'yellow', (r.gauss(0, .22), .05 + (k // 6) * .08, r.gauss(0, .16)), (.15, .09, .1), .018, ry=r.uniform(0, 3), rx=r.uniform(-.3, .3))
    for k in range(4): a = r.uniform(-.4, .4); g.rod('rust', (-.9, .02 + k * .012, a), (.9, .02 + k * .012, -a * .5), .015, seg=6)
    return [g.build('locks', maxlen=0, ao_dist=.3, grime=.3)]


def rope():
    g = Geo(); [ring(g, 'sand', (0, .035 + k * .055, 0), .34 - .015 * (k % 2), .032, n=16, seg=5) for k in range(4)]; ring(g, 'sand', (.02, .03, 0), .22, .03, n=14, seg=5)
    path(g, 'sand', [(.34, .03, 0), (.6, .03, .25), (.95, .03, .15), (1.2, .03, .4)], .03); return [g.build('rope', maxlen=0, ao_dist=.2, grime=.2)]


def luggage():  # dropped in the evacuation
    g = Geo()
    def case(c, size, mat, ry=0, rx=0):
        s = Geo(); w, h, d = size; cbox(s, mat, (0, h / 2, 0), size, .03)
        for o in (-.28, .28): s.box('rubber', (o * w, h / 2, 0), (.035, h + .008, d + .008))
        path(s, 'rubber', [(-.08, h, 0), (-.07, h + .05, 0), (.07, h + .05, 0), (.08, h, 0)], .011); [s.box('brass', (o * w, h * .8, d / 2 + .006), (.05, .04, .012)) for o in (-.28, .28)]
        merge(g, s, xform(c, ry, rx))
    case((0, 0, 0), (.62, .42, .2), 'red', .2); case((.15, .2, .42), (.7, .46, .22), 'olive', -.4, 1.5); case((-.62, 0, .15), (.45, .62, .24), 'navy', 1.2)
    bag(g, (.75, .13, .1), .9, 8, (.6, .26, .34), 'tarp'); bag(g, (-.35, .06, .62), .2, 9, (.45, .1, .3), 'orange'); cbox(g, 'sand', (-.1, .1, .72), (.12, .16, .08), .03, ry=.6); ring(g, 'sand', (-.1, .22, .72), .0, .055, n=6, seg=5)
    return [g.build('luggage', maxlen=0, ao_dist=.4, grime=.3)]


def shroud():  # two of the dead, laid out under sheets
    g = Geo()
    for i, x in enumerate((-.45, .45)):
        prof = [(-.95, .02, .16), (-.85, .2, .2), (-.6, .2, .24), (-.45, .24, .32), (0, .2, .3), (.4, .16, .27), (.75, .17, .24), (.9, .26, .18), (1.0, .02, .16)]; mat = 'paper' if i else 'tarp'
        S = [[(x + w * 1.15 * c + .02 * math.sin(z * 9 + k), max(.006, h * s), z) for k, (c, s) in enumerate(((-1, 0), (-.8, .55), (-.4, .95), (0, 1.05), (.4, .95), (.8, .55), (1, 0)))] for z, h, w in prof]
        for a, b in zip(S, S[1:]):
            for k in range(6): poly(g, mat, [a[k], a[k + 1], b[k + 1]], (x, -.5, (a[0][2] + b[0][2]) / 2)); poly(g, mat, [a[k], b[k + 1], b[k]], (x, -.5, (a[0][2] + b[0][2]) / 2))
        for z in (-.5, .25, .65): path(g, 'sand', [(x - .33, .02, z), (x - .2, .23, z), (x + .2, .23, z), (x + .33, .02, z)], .012)
        g.box('paper', (x, .02, 1.1), (.07, .004, .12), ry=.4)
    return [g.build('shroud', maxlen=0, sharp=60, ao_dist=.3, grime=.2)]


def gascage():  # cylinders in a mesh cage, 1.35 x 1.3 x .7
    g = Geo(); w, d, h = 1.3, .65, 1.3
    for sx in (-1, 1):
        for sz in (-1, 1): cbox(g, 'galv', (sx * w / 2, h / 2, sz * d / 2), (.04, h, .04), .006)
    for y in (.06, h / 2, h - .02):
        for s in (-1, 1): g.box('galv', (0, y, s * d / 2), (w, .03, .03)); g.box('galv', (s * w / 2, y, 0), (.03, .03, d))
    for k in range(13): g.rod('galv', (-.6 + k * .1, .06, d / 2), (-.6 + k * .1, h, d / 2), .005, seg=4, caps=False)
    for k, (x, z) in enumerate(((-.45, 0), (-.15, .12), (.15, -.08), (.45, .06))):
        m = ('red', 'olive', 'orange', 'navy')[k]; g.lathe(m, (x, z), [(.11, .06), (.115, .1), (.115, .92), (.09, 1.02), (.035, 1.08)], 12, cap_bot=True); g.cyl('brass', (x, z), 1.08, 1.17, .025, seg=6); g.rod('steel', (x - .05, 1.15, z), (x + .05, 1.15, z), .02, seg=6)
    g.box('paper', (0, .95, d / 2 + .02), (.3, .3, .008)); g.box('red', (0, .95, d / 2 + .026), (.2, .05, .006), rz=.78); g.box('grate', (0, .05, 0), (w, .02, d)); g.box('galv', (0, h, 0), (w + .06, .025, d + .06))
    return [g.build('gascage', maxlen=0, ao_dist=.5, grime=.6)]


def hydrant():
    g = Geo(); g.lathe('red', (0, 0), [(.17, 0), (.17, .04), (.1, .06), (.1, .5), (.13, .52), (.13, .56), (.11, .64), (.05, .72), (.03, .78), (0, .78)], 14)
    for s in (-1, 1): g.rod('red', (0, .42, 0), (s * .18, .42, 0), .055, seg=10); g.rod('galv', (s * .16, .42, 0), (s * .2, .42, 0), .065, seg=8)
    for k in range(8): a = k * math.pi / 4; bolt(g, (.14 * math.cos(a), .04, .14 * math.sin(a)), 'y', .014)
    for s in (-1, 1): g.cyl('yellow', (s * .42, .2), 0, .8, .055, seg=10); g.cyl('paper', (s * .42, .2), .55, .65, .057, seg=10, caps=False)
    return [g.build('hydrant', maxlen=0, ao_dist=.4, grime=.5)]


def signpost():  # yard rules board on a post, front +z
    g = Geo(); g.cyl('galv', (0, 0), 0, 2.5, .035, seg=8); cbox(g, 'concrete', (0, .08, 0), (.4, .16, .4), .03)
    cbox(g, 'yellow', (0, 2.1, .05), (.62, .72, .02), .008); g.box('rubber', (0, 2.33, .062), (.52, .14, .004)); g.box('paper', (0, 2.33, .065), (.4, .04, .004))
    for k in range(3): g.rod(('navy', 'red', 'navy')[k], (-.19, 2.15 - k * .14, .058), (-.19, 2.15 - k * .14, .066), .05, seg=12); g.box('rubber', (.08, 2.165 - k * .14, .062), (.34, .022, .004)); g.box('rubber', (.04, 2.125 - k * .14, .062), (.26, .016, .004))
    for y in (1.85, 2.35): g.box('galv', (0, y, .03), (.12, .04, .03))
    return [g.build('signpost', maxlen=0, ao_dist=.3, grime=.4)]


def lifering():  # quay rescue point, front +z
    g = Geo(); g.cyl('galv', (0, 0), 0, 1.75, .035, seg=8); cbox(g, 'red', (0, 1.35, .05), (.8, .85, .05), .02); ring(g, 'orange', (0, 1.33, .13), .27, .055, n=20, seg=6, axis='z')
    for k in range(4): a = k * math.pi / 2 + .78; cbox(g, 'paper', (.27 * math.cos(a), 1.33 + .27 * math.sin(a), .13), (.12, .12, .12), .02, rz=a)
    g.box('paper', (0, 1.7, .08), (.6, .08, .006)); path(g, 'sand', [(.2, 1.1, .16), (.28, .8, .1), (.2, .45, .08), (.3, .2, .1)], .012); return [g.build('lifering', maxlen=0, ao_dist=.3, grime=.4)]


def handtruck():  # sack truck with two boxes, leaning back
    s = Geo(); g = Geo()
    for o in (-.2, .2): path(s, 'red', [(o, .08, 0), (o, 1.15, 0), (o * .8, 1.3, -.08)], .016)
    for y in (.3, .6, .9): s.box('red', (0, y, 0), (.4, .035, .012))
    s.box('galv', (0, .06, .14), (.44, .012, .28)); [s.rod('rubber', (o - .03, .12, -.1), (o + .03, .12, -.1), .12, seg=12) for o in (-.25, .25)]; s.rod('steel', (-.25, .12, -.1), (.25, .12, -.1), .012, seg=6)
    cbox(s, 'plank', (0, .25, .17), (.42, .36, .3), .01); cbox(s, 'plank', (.02, .56, .16), (.36, .25, .28), .01, ry=.12); s.box('paper', (0, .28, .325), (.14, .1, .004)); merge(g, s, xform((0, 0, 0), 0, -.12))
    return [g.build('handtruck', maxlen=0, ao_dist=.4, grime=.4)]


JOBS = {'fence_bay': fence_bay, 'fence_post': fence_post, 'gate6': lambda: gate(6, 'gate6'), 'gate36': lambda: gate(3.6, 'gate36'),
        'gate6_posts': lambda: gate_posts(6, 'gate6_posts'), 'gate36_posts': lambda: gate_posts(3.6, 'gate36_posts'), 'window': window, 'window_water': window_water,
        'board0': lambda: board(0), 'board1': lambda: board(1), 'board2': lambda: board(2), 'rack': rack, 'ammo': ammo, 'checkpoint': checkpoint, 'barricade': barricade,
        'gatehouse': gatehouse, 'jersey': jersey, 'breaker': breaker, 'panel': panel, 'coilpost': coilpost, 'reactor': reactor, 'lighttower': lighttower, 'pallets': pallets,
        'reel': reel, 'dumpster': dumpster, 'lashbin': lashbin, 'tyres': tyres, 'cone': cone, 'tarp': tarp, 'drain': drain,
        'stackfit': stackfit, 'cranefit': cranefit, 'litter0': lambda: litter(0), 'litter1': lambda: litter(1), 'litter2': lambda: litter(2), 'weeds': weeds, 'locks': locks, 'rope': rope,
        'luggage': luggage, 'shroud': shroud, 'gascage': gascage, 'hydrant': hydrant, 'signpost': signpost, 'lifering': lifering, 'handtruck': handtruck}
os.makedirs(OUT, exist_ok=True)
for n in (NAMES or list(JOBS)):
    reset(); export(n, JOBS[n]())
