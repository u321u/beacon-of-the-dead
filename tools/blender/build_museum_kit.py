# Blackwood Museum, second pass: pocket doors and doorcases, panelled walls, window casings, exhibits and furniture (all modelled here).
#   blender -b --factory-startup --python tools/blender/build_museum_kit.py -- <out_dir> [names...]
# Uses the shapes of build_terminal_kit.py. Files are hb_mk_*.glb; material names are HM entries in src/maps/terminal.js.
import os
_kit = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_terminal_kit.py')
exec(compile(open(_kit, encoding='utf-8').read().split('\nJOBS = {')[0], _kit, 'exec'))
TILE.update({'marble': 2, 'iron': 1.5})
R = random.Random
_rod = Geo.rod
def _taper(self, mat, a, b, r, seg=8, caps=True, r1=None):  # rod, or a cone from r to r1
    if r1 is None: return _rod(self, mat, a, b, r, seg, caps)
    a, b = Vector(a), Vector(b); d = b - a; L = d.length; M = xform(tuple(a), math.atan2(d.x, d.z), -math.atan2(d.y, math.hypot(d.x, d.z))) @ Matrix.Rotation(P2, 4, 'X')
    i0, i1 = (self.verts([(q * math.cos(2 * math.pi * i / seg), y, q * math.sin(2 * math.pi * i / seg)) for i in range(seg)], M) for q, y in ((r, 0), (r1, L)))
    for i in range(seg): j = (i + 1) % seg; self.face((i0 + i, i1 + i, i1 + j, i0 + j), mat)
Geo.rod = _taper
_rock = Geo.rock
Geo.rock = lambda self, mat, c, size, *a, **k: _rock(self, mat, c, tuple(v / 2 for v in size), *a, **k)  # sizes here are full width, not radius


def done(g, n, **k): return [g.build('mk_' + n, **{'maxlen': 0, 'ao_dist': .5, 'grime': .5, **k})]
def panel(g, c, w, h, s, m='mahog', d=.02):  # raised and fielded panel on a face at z, s = facing
    x, y, z = c; g.box(m, (x, y, z), (w, h, .012)); cbox(g, m, (x, y, z + s * d * .6), (w - .1, h - .1, d), .012)
    for o in (-1, 1): g.box('brass', (x + o * (w / 2 - .02), y, z + s * .012), (.014, h - .03, .016)); g.box('brass', (x, y + o * (h / 2 - .02), z + s * .012), (w - .03, .014, .016))


def door(w, n):  # pair of leaves that slide together into the wall pocket: everything inside z +-0.2
    g = Geo(); g.box('mahog', (0, 1.64, 0), (w - .02, 3.26, .1))
    for s in (-1, 1):
        for h in (-1, 1):
            x = h * w / 4; W = w / 2 - .34
            for y, H in ((.55, .7), (1.5, .95), (2.6, 1.0)): panel(g, (x, y, s * .055), W, H, s)
            g.box('brass', (x, .1, s * .058), (w / 2 - .08, .18, .012)); cbox(g, 'brass', (h * .12, 1.35, s * .06), (.07, .5, .02), .008); path(g, 'brass', [(h * .12, 1.15, s * .06), (h * .12, 1.18, s * .13), (h * .12, 1.52, s * .13), (h * .12, 1.55, s * .06)], .014)
        g.box('void', (0, 1.64, s * .051), (.012, 3.24, .003)); cbox(g, 'brass', (0, 1.64, s * .058), (.04, 3.2, .016), .006)
    return done(g, n, ao_dist=.2)


def case(w, n):  # moulded doorcase with a broken pediment, both faces of a 0.5 m wall
    g = Geo(); g.box('brass', (0, .008, 0), (w, .016, .5))
    for s in (-1, 1):
        for h in (-1, 1):
            x = h * (w / 2 + .2); cbox(g, 'marble', (x, 1.65, s * .31), (.4, 3.3, .14), .02); cbox(g, 'marble', (x, .2, s * .34), (.48, .4, .2), .03); cbox(g, 'marble', (x, 3.28, s * .34), (.5, .22, .22), .03)
            for k in range(4): g.box('marble', (x - .12 + k * .08, 1.75, s * .385), (.04, 2.5, .02))
        z = s * .34; cbox(g, 'marble', (0, 3.52, z), (w + .9, .3, .2), .02); cbox(g, 'marble', (0, 3.72, s * .39), (w + 1.1, .1, .3), .025)
        for k in range(int((w + .8) / .2)): g.box('marble', (-w / 2 - .35 + k * .2, 3.64, s * .45), (.1, .07, .08))
        if w > 4.5: cbox(g, "brass", (0, 3.52, s * .445), (1.5, .17, .016), .006); continue  # the hall banner hangs above this one
        for h in (-1, 1): g.beam('marble', (h * (w / 2 + .5), 3.82, s * .37), (h * .55, 4.45, s * .37), .22, .12)
        g.lathe('marble', (0, s * .37), [(.16, 3.77), (.2, 3.85), (.1, 3.95), (.2, 4.15), (.24, 4.32), (.14, 4.46), (.17, 4.52), (0, 4.62)], 14); cbox(g, 'brass', (0, 3.52, s * .445), (1.5, .17, .016), .006)
    return done(g, n, ao_dist=.6)


ART = [('navy', 'sand', 'umber'), ('umber', 'olive', 'coal'), ('sea', 'paper', 'navy'), ('olive', 'sand', 'umber')]
def painting(g, x, y, z, s, w, h, k):  # gilt frame and a simple landscape / ship / portrait built from flat shapes
    r = R(k); a, b, c = ART[k % 4]; q = lambda m, u, v, W, H, o: g.box(m, (x + u, y + v, z + s * (.02 + o * .002)), (W, H, .002))
    q(a, 0, h * .18, w, h * .64, 0); q(b, 0, h * -.02, w, h * .12, 1); q(c, 0, -h * .28, w, h * .44, 1)
    if k % 4 == 2: q('coal', 0, -.02 * h, w * .34, h * .07, 3); [q('paper', u * w, .14 * h, w * .07, h * (.24 - abs(u)), 3) for u in (-.1, 0, .1)]; q('coal', 0, .1 * h, .012, h * .34, 4)
    elif k % 4 == 1: q('coal', 0, -.16 * h, w * .52, h * .5, 3); g.rod('sand', (x, y + h * .18, z + s * .02), (x, y + h * .18, z + s * .03), h * .13, seg=14); q('paper', 0, .02 * h, w * .1, h * .12, 5); q('coal', 0, .31 * h, w * .3, h * .06, 6)
    else: [q('olive' if i % 2 else 'coal', r.uniform(-.42, .42) * w, r.uniform(-.1, .06) * h, w * r.uniform(.05, .16), h * r.uniform(.12, .34), 3 + i) for i in range(7)]; g.rod('paper', (x + w * .25, y + h * .33, z + s * .02), (x + w * .25, y + h * .33, z + s * .024), h * .05, seg=12)
    for o in (-1, 1):
        for d, t, m in ((.06, .12, .035), (.1, .05, .06)): cbox(g, 'brass', (x + o * (w / 2 + d), y, z + s * m), (t, h + 2 * d + t, m), .01); cbox(g, 'brass', (x, y + o * (h / 2 + d), z + s * m), (w + 2 * d + t, t, m), .01)
    cbox(g, 'brass', (x, y - h / 2 - .28, z + s * .02), (.3, .08, .012), .004); cbox(g, 'brass', (x, y + h / 2 + .3, z + s * .22), (w * .5, .05, .06), .01); path(g, 'brass', [(x, y + h / 2 + .12, z), (x, y + h / 2 + .34, z + s * .12), (x, y + h / 2 + .3, z + s * .22)], .01)


def bay(k):  # 3 m of wall on both faces (z +-0.25, 7 m high): skirting, panelled dado, picture rail, cornice, then a variant
    g = Geo()
    for s in (-1, 1):
        z = s * .25; cbox(g, 'mahog', (0, .13, z + s * .02), (3, .26, .07), .015); g.box('mahog', (0, .7, z + s * .008), (3, .9, .016)); cbox(g, 'mahog', (0, 1.2, z + s * .03), (3, .09, .09), .015)
        for i in range(3): cbox(g, 'mahog', (-1 + i, .7, z + s * .025), (.8, .66, .022), .012)
        cbox(g, 'brass', (0, 5.2, z + s * .02), (3, .05, .05), .01); g.prism if False else None
        for y, d, h in ((6.62, .05, .16), (6.76, .12, .12), (6.9, .22, .18)): g.box('marble', (0, y, z + s * d / 2), (3, h, d))
        for i in range(10): g.box('marble', (-1.35 + i * .3, 6.66, z + s * .09), (.13, .1, .08))
        j = k + (0 if s > 0 else 2)
        if k in (1, 2): w, h = ((1.9, 1.3) if k == 1 else (1.15, 1.55)); painting(g, 0, 2.75, z, s, w, h, j); [g.rod('brass', (u, 2.75 + h / 2, z + s * .02), (u, 5.2, z + s * .03), .005, seg=4, caps=False) for u in (-w * .4, w * .4)]
        if k == 3: g.box('wine', (0, 3.3, z + s * .04), (1.2, 3.2, .012)); [g.box('brass', (u, 3.3, z + s * .05), (.05, 3.2, .006)) for u in (-.5, .5)]; g.rod('brass', (-.75, 4.95, z + s * .06), (.75, 4.95, z + s * .06), .03, seg=8); ring(g, 'brass', (0, 3.7, z + s * .05), .3, .025, n=20, seg=4, axis='z'); [g.beam('brass', (0, 3.7, z + s * .05), (.3 * math.cos(a), 3.7 + .3 * math.sin(a), z + s * .05), .03, .01) for a in [i * math.pi / 4 for i in range(8)]]; [g.box('brass', (-.55 + i * .1, 1.64, z + s * .045), (.03, .14, .012)) for i in range(12)]
    return done(g, 'bay%d' % k, ao_dist=.35, grime=.7)


def pilaster():
    g = Geo()
    for s in (-1, 1):
        z = s * .33; cbox(g, 'marble', (0, 3.4, z), (.5, 6.2, .16), .02); cbox(g, 'marble', (0, .28, z + s * .03), (.62, .56, .24), .03); cbox(g, 'marble', (0, 6.35, z + s * .03), (.64, .14, .24), .02); cbox(g, 'marble', (0, 6.7, z + s * .06), (.7, .5, .32), .03)
        for k in range(5): g.box('marble', (-.18 + k * .09, 3.4, z + s * .085), (.045, 5.4, .02))
        for h in (-1, 1): g.rod('marble', (h * .27, 6.48, z - s * .02), (h * .27, 6.48, z + s * .18), .1, seg=14)
        cbox(g, 'brass', (0, 2.5, z + s * .1), (.14, .34, .04), .01); path(g, 'brass', [(0, 2.45, z + s * .1), (0, 2.38, z + s * .26), (0, 2.56, z + s * .28)], .016); g.lathe('paper', (0, z + s * .28), [(.05, 2.56), (.11, 2.66), (.12, 2.76), (.08, 2.86)], 12)
    return done(g, 'pilaster', ao_dist=.35)


def window():  # inner casing for the 1.8 x 2.3 openings; the wall's inner face is at z 0.4, boards hang at z 0.1
    g = Geo(); r = R(5)
    for s in (-1, 1): cbox(g, 'mahog', (s * 1.02, 1.25, .44), (.24, 2.5, .1), .015); g.box('mahog', (s * .89, 1.2, .2), (.04, 2.4, .42)); cbox(g, 'mahog', (s * 1.02, .18, .47), (.3, .36, .14), .02); [bolt(g, (s * .84, y, .16), 'z', .014, 'iron') for y in (.4, 1.2, 2.0)]; g.box('plankDark', (s * .82, 1.1, .05), (.12, 2.1, .12))
    cbox(g, 'mahog', (0, 2.55, .45), (2.4, .26, .12), .02); cbox(g, 'mahog', (0, 2.72, .5), (2.6, .09, .24), .02); g.box('plankDark', (0, 2.1, .05), (1.76, .14, .12)); cbox(g, 'marble', (0, .03, .34), (2.2, .06, .5), .012)
    for s in (-1, 1):
        g.rod('brass', (s * 1.5, 2.95, .55), (s * .2, 2.95, .55), .022, seg=8)
        for k in range(5): x = s * (1.12 + k * .08); z = .5 + (.04 if k % 2 else 0); g.box('wine', (x, 1.62 + .0 * k, z), (.085, 2.6 - r.uniform(0, .25), .03))
    for k in range(16): g.slab('galv', [(0, 0), (r.uniform(.05, .14), .01), (.04, r.uniform(.05, .12))], 0, .004) if False else g.box('galv', (r.uniform(-.9, .9), .012, r.uniform(.7, 1.3)), (r.uniform(.04, .12), .004, r.uniform(.03, .1)), ry=r.uniform(0, 3))
    return done(g, 'window', ao_dist=.5, grime=.9)


def plinth(g, w=.7, h=1.0): cbox(g, 'marble', (0, .06, 0), (w + .12, .12, w + .12), .02); cbox(g, 'marble', (0, h / 2, 0), (w, h, w), .02); cbox(g, 'marble', (0, h - .04, 0), (w + .1, .08, w + .1), .02); cbox(g, 'brass', (0, h * .62, w / 2 + .006), (.34, .14, .01), .004)


def bust():
    g = Geo(); plinth(g, .5, 1.1); M = 'marble'; B = lambda c, s, k=1, q=3, f=.03: g.rock(M, c, s, k, sub=q, rough=f, flat=False)
    g.lathe(M, (0, 0), [(.15, 1.1), (.15, 1.13), (.08, 1.17), (.09, 1.22)], 16); B((0, 1.36, 0), (.36, .34, .24)); [B((s * .17, 1.42, 0), (.2, .2, .2), 2) for s in (-1, 1)]; B((0, 1.47, 0), (.34, .14, .2), 3); g.rod(M, (0, 1.46, -.01), (0, 1.66, .01), .075, r1=.062, seg=14)
    B((0, 1.78, .01), (.175, .25, .21)); B((0, 1.69, .06), (.12, .1, .11), 4); cbox(g, M, (0, 1.765, .122), (.028, .065, .04), .009); g.box(M, (0, 1.815, .1), (.12, .02, .03)); [B((s * .04, 1.79, .1), (.035, .02, .02), 1, 1) for s in (-1, 1)]; g.box(M, (0, 1.71, .115), (.055, .014, .015)); [cbox(g, M, (s * .09, 1.77, 0), (.02, .06, .04), .006) for s in (-1, 1)]
    r = R(4)
    for k in range(34): a, b = r.uniform(0, 6.3), r.uniform(.25, 1.4); x, y, z = .095 * math.cos(b) * math.cos(a), 1.8 + .12 * math.sin(b), -.01 + .11 * math.cos(b) * math.sin(a); (B((x, y, z), (.055, .045, .055), k, 1, .15) if z < .06 or y > 1.87 else None)
    return done(g, 'bust', sharp=55, ao_dist=.2)


def urn():
    g = Geo(); plinth(g, .55, .9); g.lathe('umber', (0, 0), [(.12, .9), (.13, .94), (.07, 1.0), (.2, 1.15), (.28, 1.35), (.26, 1.5), (.12, 1.64), (.1, 1.75), (.17, 1.82), (.15, 1.82), (.08, 1.74)], 24); [g.lathe('coal', (0, 0), [(a + .002, y), (b + .002, y + .03)], 24) for y, a, b in ((1.2, .22, .231), (1.44, .268, .264), (1.52, .244, .22))]
    for s in (-1, 1): path(g, 'umber', [(s * .25, 1.5, 0), (s * .33, 1.62, 0), (s * .24, 1.76, 0), (s * .11, 1.74, 0)], .018)
    return done(g, 'urn', sharp=50)


def skull():  # horned dinosaur skull on a plinth, beak to +z, 1.9 m long
    g = Geo(); cbox(g, 'mahog', (0, .25, 0), (1.5, .5, 1.6), .03); cbox(g, 'brass', (0, .3, .81), (.5, .16, .012), .004); g.rod('iron', (0, .5, -.1), (0, .95, -.1), .03); B = lambda c, s, k, q=3, f=.06: g.rock('bone', c, s, k, sub=q, rough=f, flat=False)
    # frill: a solid swept shield with a scalloped rim
    N = 14; P = [(math.pi * (-.08 + 1.16 * k / N)) for k in range(N + 1)]; rim = [(.78 * math.cos(a), 1.2 + .8 * max(-.2, math.sin(a)), -.62 - .12 * math.sin(a)) for a in P]; mid = [(.4 * math.cos(a), 1.16 + .36 * max(-.2, math.sin(a)), -.28) for a in P]
    for q, z in ((1, .0), (0, -.05)):
        a0 = g.verts([(x, y, w + z) for x, y, w in rim], Matrix.Identity(4)); b0 = g.verts([(x, y, w + z) for x, y, w in mid], Matrix.Identity(4))
        for k in range(N): f = (a0 + k, a0 + k + 1, b0 + k + 1, b0 + k); g.face(f if q else f[::-1], 'bone')
    for x, y, z in rim: B((x, y, z - .02), (.17, .15, .1), 2, 2)
    B((0, 1.12, -.05), (.62, .56, .75), 1); B((0, 1.02, .4), (.38, .44, .7), 2); B((0, .9, .76), (.2, .36, .3), 3); B((0, .74, .3), (.34, .14, .9), 4)
    for s in (-1, 1): g.rod('bone', (s * .2, 1.3, .12), (s * .36, 1.78, .62), .07, r1=.01, seg=12); B((s * .3, 1.0, -.1), (.16, .3, .4), 6); g.rod('void', (s * .24, 1.2, .14), (s * .31, 1.2, .16), .075, seg=12); g.rod('void', (s * .14, 1.04, .62), (s * .19, 1.04, .62), .06, seg=10); [g.box('bone', (s * .13, .82, .1 + i * .06), (.03, .08, .035)) for i in range(8)]
    g.rod('bone', (0, 1.16, .6), (0, 1.46, .78), .07, r1=.012, seg=10); return done(g, 'skull', sharp=50, ao_dist=.35)


def armour():  # suit of plate on a base, 2.1 m, halberd in hand
    g = Geo(); cbox(g, 'mahog', (0, .1, 0), (.9, .2, .8), .02); T = 'steel'
    for s in (-1, 1): cbox(g, T, (s * .13, .25, .06), (.12, .1, .32), .03); g.rod(T, (s * .13, .28, 0), (s * .12, .68, 0), .062, r1=.075, seg=12); g.rod(T, (s * .12, .64, .0), (s * .12, .76, .02), .085, seg=10); g.rod(T, (s * .12, .74, 0), (s * .1, 1.1, 0), .08, r1=.1, seg=12); g.rock(T, (s * .27, 1.6, 0), (.22, .2, .24), 2, sub=2, rough=.02, flat=False); g.rod(T, (s * .3, 1.55, 0), (s * .33, 1.28, .04), .055, seg=10); g.rod(T, (s * .33, 1.28, .04), (s * .3, 1.12, .24), .05, r1=.06, seg=10); cbox(g, T, (s * .3, 1.12, .27), (.09, .11, .1), .03)
    g.lathe(T, (0, 0), [(.2, 1.02), (.17, 1.18), (.15, 1.24), (.2, 1.42), (.22, 1.56), (.14, 1.68), (.08, 1.72)], 18); [g.lathe('iron', (0, 0), [(a, y), (a + .02, y - .05)], 18) for y, a in ((1.2, .165), (1.13, .18), (1.06, .195))]; g.box('brass', (0, 1.45, .208), (.02, .34, .02))
    g.lathe(T, (0, 0), [(.1, 1.7), (.12, 1.8), (.125, 1.92), (.09, 2.02), (0, 2.06)], 16); cbox(g, 'void', (0, 1.89, .11), (.17, .018, .04), .004); g.beam(T, (0, 1.84, .1), (0, 1.8, .17), .14, .05); g.box(T, (0, 2.02, 0), (.015, .1, .24)); path(g, 'wine', [(0, 2.05, -.08), (0, 2.2, -.16), (0, 2.1, -.28), (0, 1.9, -.3)], .035)
    g.rod('plankDark', (.31, .2, .3), (.31, 2.35, .3), .018, seg=8); g.rod('steel', (.31, 2.35, .3), (.31, 2.7, .3), .025, r1=.003, seg=6); g.box('steel', (.42, 2.25, .3), (.2, .26, .012)); g.box('steel', (.22, 2.27, .3), (.14, .05, .02)); return done(g, 'armour', sharp=45, ao_dist=.25)


def globe():
    g = Geo(); r = R(4); ring(g, 'mahog', (0, .85, 0), .5, .035, n=28, seg=6); [path(g, 'mahog', [(.5 * math.cos(a), .84, .5 * math.sin(a)), (.42 * math.cos(a), .45, .42 * math.sin(a)), (.36 * math.cos(a), 0, .36 * math.sin(a))], .028) for a in (.8, 2.37, 3.94, 5.5)]; ring(g, 'mahog', (0, .25, 0), .37, .02, n=20, seg=5); ring(g, 'brass', (0, .85, 0), .46, .012, n=32, seg=5, axis='z')
    g.lathe('sea', (0, 0), [(.43 * math.sin(math.pi * k / 14), .85 - .43 * math.cos(math.pi * k / 14)) for k in range(15)], 24)
    for k in range(60): a, b = r.choice((.4, 1.8, 3.3, 4.6)) + r.gauss(0, .3), r.gauss(.15, .4); g.rock('sand' if k % 3 else 'olive', (.415 * math.cos(b) * math.cos(a), .85 + .415 * math.sin(b), .415 * math.cos(b) * math.sin(a)), (.13, .13, .13), k, sub=1, rough=.3) if False else g.rod('sand' if k % 3 else 'olive', (.4 * math.cos(b) * math.cos(a), .85 + .4 * math.sin(b), .4 * math.cos(b) * math.sin(a)), (.434 * math.cos(b) * math.cos(a), .85 + .434 * math.sin(b), .434 * math.cos(b) * math.sin(a)), r.uniform(.03, .075), seg=7)
    return done(g, 'globe', sharp=50)


def rope(w=2.0):  # two brass stanchions and a velvet rope, 2 m along x
    g = Geo(); [g.lathe('brass', (s * w / 2, 0), [(.17, 0), (.17, .02), (.05, .06), (.022, .1), (.022, .9), (.04, .93), (.04, .96), (.02, .98), (.035, 1.02), (0, 1.05)], 14) for s in (-1, 1)]; P = [(-w / 2 + w * t / 10, .92 - 1.1 * (t / 10) * (1 - t / 10), 0) for t in range(11)]; path(g, 'wine', P, .024, 8); return done(g, 'rope', ao_dist=.1)


def cabinet():  # free-standing display case 1.6 x 0.8, sloped desk top with specimens under thin bars
    g = Geo(); r = R(9); [cbox(g, 'mahog', (x * .7, .35, z * .3), (.07, .7, .07), .01) for x in (-1, 1) for z in (-1, 1)]; cbox(g, 'mahog', (0, .76, 0), (1.6, .16, .8), .02); g.box('wine', (0, .85, 0), (1.5, .02, .7)); [cbox(g, 'brass', (x * .78, .98, z * .38), (.025, .28, .025), .004) for x in (-1, 1) for z in (-1, 1)]; [cbox(g, 'brass', (0, 1.12, z * .38), (1.58, .025, .025), .004) for z in (-1, 1)]; [cbox(g, 'brass', (x * .78, 1.12, 0), (.025, .025, .78), .004) for x in (-1, 1)]; g.box('glass', (0, 1.125, 0), (1.54, .006, .74))
    for k in range(9): x, z = -.6 + (k % 5) * .3, -.17 + (k // 5) * .34; g.box('paper', (x, .862, z + .12), (.12, .003, .05)); (g.rock('bone' if k % 2 else 'umber', (x, .92, z), (.14, .1, .1), k, sub=2, rough=.25) if k % 3 else ring(g, 'bone', (x, .885, z), .06, .022, n=14, seg=6))
    cbox(g, 'brass', (0, .76, .405), (.4, .07, .01), .004); return done(g, 'cabinet', ao_dist=.2)


def bench():
    g = Geo(); [g.lathe('mahog', (x * .95, z * .28), [(.035, 0), (.05, .06), (.03, .14), (.045, .3), (.04, .36)], 10) for x in (-1, 1) for z in (-1, 1)]; cbox(g, 'mahog', (0, .38, 0), (2.1, .08, .7), .015); r = R(2)
    for i in range(6):
        for j in range(2): cbox(g, 'wine', (-.86 + i * .345, .47, -.165 + j * .33), (.34, .12, .325), .04); g.rod('brass', (-.69 + i * .345, .52, 0), (-.69 + i * .345, .535, 0), .012, seg=6) if i < 5 and j else None
    return done(g, 'bench', ao_dist=.2)


def desk():  # reading desk with green-shaded lamp, books and a chair
    g = Geo(); r = R(6); cbox(g, 'mahog', (0, .76, 0), (1.8, .06, .85), .015); g.box('olive', (0, .793, 0), (1.5, .006, .6)); [cbox(g, 'mahog', (s * .68, .37, 0), (.4, .72, .75), .015) for s in (-1, 1)]
    for s in (-1, 1): [(cbox(g, 'mahog', (s * .68, .14 + k * .22, .385), (.34, .19, .02), .006), g.rod('brass', (s * .68, .14 + k * .22, .39), (s * .68, .14 + k * .22, .425), .016, seg=8)) for k in range(3)]
    g.lathe('brass', (-.5, -.15), [(.11, .79), (.1, .82), (.02, .84), (.015, 1.12)], 12); g.rod('green', (-.66, 1.16, -.15), (-.34, 1.16, -.15), .07, seg=12); g.box('lamp', (-.5, 1.09, -.15), (.26, .012, .07))
    for k in range(4): cbox(g, ('wine', 'navy', 'umber', 'olive')[k], (.5 + r.uniform(-.02, .02), .82 + k * .05, -.1), (.3, .045, .22), .005, ry=r.uniform(-.3, .3)); g.box('paper', (.5, .82 + k * .05, .012), (.26, .03, .006))
    [g.box('paper', (-.02 + s * .13, .81, .08), (.25, .012, .32), rz=s * .08) for s in (-1, 1)]; cbox(g, 'mahog', (.1, .45, .85), (.46, .05, .44), .015, ry=.3); [g.beam('mahog', (.1 + x * .18, 0, .85 + z * .18), (.1 + x * .18, .45, .85 + z * .18), .035) for x in (-1, 1) for z in (-1, 1)]; cbox(g, 'mahog', (.16, .82, 1.06), (.44, .16, .03), .01, ry=.3); [g.beam('mahog', (.16 + x * .19, .45, 1.06 - x * .06), (.16 + x * .19, .9, 1.07 - x * .06), .03) for x in (-1, 0, 1)]
    return done(g, 'desk', ao_dist=.3)


def ladder():  # rolling library ladder, leans toward -z
    g = Geo(); [g.beam('mahog', (s * .24, .08, .5), (s * .2, 2.5, -.12), .05, .07) for s in (-1, 1)]; [g.box('mahog', (0, .3 + k * .28, .45 - k * .0717), (.46, .03, .1)) for k in range(8)]; [g.rod('iron', (s * .24 - .02, .06, .5), (s * .24 + .02, .06, .5), .06, seg=12) for s in (-1, 1)]; g.rod('brass', (-.3, 2.5, -.13), (.3, 2.5, -.13), .02, seg=8); return done(g, 'ladder', ao_dist=.2)


def sarc():  # painted sarcophagus lying on trestles, 2.2 m along x, lid ajar
    g = Geo(); out = [(-1.1, -.24), (-1.0, -.32), (.45, -.4), (.72, -.3), (.95, -.26), (1.1, -.14), (1.1, .14), (.95, .26), (.72, .3), (.45, .4), (-1.0, .32), (-1.1, .24)]
    def lay(m, y0, y1, k=1, dz=0, ry=0): s = Geo(); s.slab(m, [(x * k, z * k) for x, z in out], y0, y1); merge(g, s, xform((0, 0, 0), ry, 0)) if False else None; n = len(out); [g.beam(m, (out[i][0] * k, (y0 + y1) / 2, out[i][1] * k + dz), (out[(i + 1) % n][0] * k, (y0 + y1) / 2, out[(i + 1) % n][1] * k + dz), .05, y1 - y0) for i in range(n)]
    [cbox(g, 'plankDark', (x, .22, 0), (.16, .44, .8), .02) for x in (-.7, .6)]; lay('umber', .44, .86); lay('brass', .84, .88); g.box('umber', (0, .47, 0), (2.0, .05, .54)); g.box('void', (0, .72, 0), (1.9, .02, .5))
    for k in range(13): cbox(g, ('brass', 'sea', 'wine')[k % 3] if k % 2 else 'umber', (-1.0 + k * .145, .95 + .03 * math.sin(k / 12 * 3.1), .12), (.14, .12, .5 + .24 * math.sin(min(1, k / 9) * 1.5)), .03, ry=.06)
    g.rock('brass', (.93, 1.02, .16), (.34, .24, .3), 3, sub=3, rough=.03, flat=False); [g.box('navy' if i % 2 else 'brass', (.78 + i * .05, 1.03, .16), (.045, .22 - .0 * i, .42 - i * .02)) for i in range(4)]; [g.rock('coal', (1.02, 1.125, .16 + s * .06), (.05, .03, .06), 1, sub=1, rough=0) for s in (-1, 1)]; return done(g, 'sarc', sharp=45, ao_dist=.4)


def dynamo():  # open-frame generator on a bed, 2.4 x 1.2
    g = Geo(); cbox(g, 'mahog', (0, .12, 0), (2.5, .24, 1.3), .03); cbox(g, 'iron', (0, .3, 0), (2.3, .12, 1.0), .02); ring(g, 'green', (-.35, .98, 0), .56, .13, n=28, seg=8, axis='x'); [g.rod('brass', (-.45, .98 + .4 * math.cos(a), .4 * math.sin(a)), (-.25, .98 + .4 * math.cos(a), .4 * math.sin(a)), .09, seg=10) for a in [k * math.pi / 3 for k in range(6)]]; g.rod('steel', (-1.1, .98, 0), (1.1, .98, 0), .05, seg=12); g.rod('brass', (-.55, .98, 0), (-.15, .98, 0), .27, seg=20); g.rod('brass', (.1, .98, 0), (.35, .98, 0), .15, seg=24); [g.box('iron', (x, .62, 0), (.14, .62, .3)) for x in (-.95, .62)]
    ring(g, 'iron', (1.0, .98, 0), .5, .06, n=28, seg=6, axis='x'); [g.beam('iron', (1.0, .98, 0), (1.0, .98 + .48 * math.cos(a), .48 * math.sin(a)), .05) for a in [k * math.pi / 3 for k in range(6)]]; [g.rod('brass', (x, 1.04, 0), (x, 1.2, 0), .03, seg=8) for x in (-.95, .62)]; cbox(g, 'brass', (0, .3, .51), (.5, .08, .01), .004); return done(g, 'dynamo', ao_dist=.3)


def diver():  # brass diving helmet and suit on a stand
    g = Geo(); cbox(g, 'mahog', (0, .1, 0), (.95, .2, .8), .02); [(cbox(g, 'iron', (s * .15, .27, .06), (.17, .14, .36), .03), g.rod('sand', (s * .15, .3, 0), (s * .13, 1.0, 0), .11, r1=.14, seg=12), g.rod('sand', (s * .28, 1.48, 0), (s * .42, 1.02, .08), .1, r1=.08, seg=12), g.rock('umber', (s * .43, .94, .1), (.13, .2, .13), 2, sub=2, rough=.1, flat=False)) for s in (-1, 1)]
    g.lathe('sand', (0, 0), [(.24, .92), (.27, 1.1), (.27, 1.35), (.22, 1.52)], 16); g.lathe('brass', (0, 0), [(.34, 1.42), (.33, 1.48), (.2, 1.58), (.19, 1.62), (.25, 1.72), (.27, 1.84), (.23, 1.98), (.12, 2.08), (0, 2.1)], 22); g.rod('brass', (0, 1.82, .22), (0, 1.82, .31), .12, seg=16); g.rod('coal', (0, 1.82, .3), (0, 1.82, .314), .095, seg=16); [g.rod('brass', (s * .22, 1.84, .06), (s * .31, 1.84, .09), .08, seg=12) for s in (-1, 1)]; [g.rod('brass', (.08 * 0 + .115 * math.cos(a), 1.82 + .115 * math.sin(a), .31), (.115 * math.cos(a), 1.82 + .115 * math.sin(a), .325), .012, seg=6) for a in [k * math.pi / 4 for k in range(8)]]; cbox(g, 'iron', (0, 1.25, .28), (.26, .2, .06), .03); path(g, 'rubber', [(.1, 2.0, -.16), (.3, 1.9, -.4), (.35, 1.0, -.38), (.3, .22, -.3)], .03); return done(g, 'diver', sharp=45, ao_dist=.3)


def crates():
    g = Geo(); crate(g, (-.4, 0, 0), (1.0, .8, .8), .1); crate(g, (.6, 0, .05), (.75, .6, .7), -.2, 'plankDark'); r = R(3); [g.beam('sand', (-.4 + r.uniform(-.4, .4), .8, r.uniform(-.3, .3)), (-.4 + r.uniform(-.6, .6), .84 + r.uniform(0, .07), r.uniform(-.45, .45)), .012) for k in range(40)]; g.lathe('umber', (-.45, 0), [(.1, .8), (.16, .9), (.14, 1.02), (.07, 1.08), (.1, 1.14), (.08, 1.14)], 14); return done(g, 'crates', ao_dist=.3)


def stand():  # brass claw stand and railing round the Meteorite (r 0.6, y 0.6-3.0)
    g = Geo(); cbox(g, 'marble', (0, .12, 0), (3.1, .24, 3.1), .04); g.lathe('marble', (0, 0), [(1.25, .24), (1.25, .4), (1.0, .46), (.95, .6), (0, .6)], 24)
    for k in range(6): a = k * math.pi / 3; c, s = math.cos(a), math.sin(a); path(g, 'brass', [(1.05 * c, .45, 1.05 * s), (1.0 * c, 1.3, 1.0 * s), (.95 * c, 2.2, .95 * s), (.7 * c, 2.9, .7 * s), (.45 * c, 3.12, .45 * s)], .05, 8); g.rock('brass', (1.05 * c, .48, 1.05 * s), (.2, .16, .2), k, sub=2, rough=.05, flat=False)
    for y, q in ((1.1, 1.0), (2.0, .96)): ring(g, 'brass', (0, y, 0), q, .025, n=28, seg=5)
    [g.lathe('brass', (x * 1.42, z * 1.42), [(.04, .24), (.03, 1.1), (.05, 1.14), (0, 1.2)], 10) for x in (-1, 1) for z in (-1, 1)]; [(g.rod('brass', (-1.42, 1.05, s * 1.42), (1.42, 1.05, s * 1.42), .018, seg=6), g.rod('brass', (s * 1.42, 1.05, -1.42), (s * 1.42, 1.05, 1.42), .018, seg=6)) for s in (-1, 1)]; cbox(g, 'brass', (0, .8, 1.46), (.7, .3, .02), .01); return done(g, 'stand', ao_dist=.6)


def flywheel():  # spins about z, centre at 0
    g = Geo(); ring(g, 'iron', (0, 0, 0), 1.4, .13, n=44, seg=8, axis='z'); g.rod('iron', (0, 0, -.2), (0, 0, .2), .22, seg=18); g.rod('steel', (0, 0, -.35), (0, 0, .35), .08, seg=12)
    for k in range(8): a = k * math.pi / 4; g.beam('iron', (.2 * math.cos(a), .2 * math.sin(a), 0), (1.32 * math.cos(a), 1.32 * math.sin(a), 0), .12, .07); bolt(g, (1.4 * math.cos(a), 1.4 * math.sin(a), .13), 'z', .03, 'steel')
    return done(g, 'flywheel', ground=False, grime=0)


def orrery():  # brass arms and planets, centre at 0, spins about y
    g = Geo(); g.lathe('brass', (0, 0), [(.17 * math.sin(math.pi * k / 10), -.17 * math.cos(math.pi * k / 10)) for k in range(11)], 20); g.rod('brass', (0, -1.0, 0), (0, -.15, 0), .03, seg=10)
    for k, (m, q) in enumerate((('sand', .05), ('umber', .07), ('sea', .085), ('wine', .065), ('bone', .14))): a = k * 2.1; d = .36 + k * .24; y = -.12 - k * .05; x, z = d * math.cos(a), d * math.sin(a); ring(g, 'brass', (0, y, 0), d, .008, n=40, seg=4); g.beam('brass', (0, y, 0), (x, y, z), .02, .012); g.rod('brass', (x, y, z), (x, 0, z), .006, seg=5); g.lathe(m, (x, z), [(q * math.sin(math.pi * i / 8), -q * math.cos(math.pi * i / 8)) for i in range(9)], 14)
    ring(g, 'bone', (.36 * 0 + 1.32 * math.cos(8.4), 0, 1.32 * math.sin(8.4)), .21, .012, n=24, seg=4); return done(g, 'orrery', ground=False, grime=0, sharp=50, ao_dist=.1)


def bits(k):
    g = Geo(); r = R(40 + k); U = r.uniform
    if k == 0: [g.box('paper', (U(-.6, .6), .006 + i * .001, U(-.4, .4)), (.15, .002, .21), ry=U(0, 3)) for i in range(11)]; cbox(g, 'wine', (.2, .025, .1), (.2, .045, .28), .006, ry=.7)
    if k == 1: [g.rock('marble', (r.gauss(0, .35), .025, r.gauss(0, .25)), (U(.05, .2), U(.04, .1), U(.05, .16)), i, sub=1) for i in range(18)]
    if k == 2: [g.box('galv', (r.gauss(0, .35), .006, r.gauss(0, .25)), (U(.03, .13), .004, U(.03, .1)), ry=U(0, 3)) for i in range(22)]; g.beam('brass', (-.4, .02, 0), (.3, .02, .25), .03); g.beam('brass', (.3, .02, .25), (.5, .02, -.2), .03)
    return done(g, 'bits%d' % k, ground=False, ao_dist=.15, grime=0)


# ---- third pass: centrepieces for the open floors, things hung from the ceiling, rugs and furniture ----
def S(k, n): return math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)
def ball(g, m, c, r, seg=14): g.lathe(m, (c[0], c[2]), [(r * math.sin(math.pi * k / 8), c[1] - r * math.cos(math.pi * k / 8)) for k in range(9)], seg)
def base(g, w, d, h=.34):  # low exhibit platform with a brass label
    cbox(g, 'mahog', (0, h / 2, 0), (w, h, d), .03); g.box('brass', (0, h - .03, 0), (w + .012, .025, d + .012)); g.box('sand', (0, h + .004, 0), (w - .16, .012, d - .16)); cbox(g, 'brass', (0, h * .48, d / 2 + .006), (.46, .13, .014), .004)


def raptor():  # running hunter skeleton, 3.2 m nose to tail along x, on a platform
    g = Geo(); base(g, 3.0, 1.2); b = lambda p, q, r, r1=None: g.rod('bone', p, q, r, seg=8, r1=r1 if r1 else r * .8); B = lambda c, s, k=1: g.rock('bone', c, s, k, sub=2, rough=.06, flat=False)
    sp = [(-1.7 + 2.7 * t, 1.42 + .12 * math.sin(t * 3) + max(0, t - .72) * 2.0, .05 * math.sin(t * 5)) for t in [i / 30 for i in range(31)]]
    for i, p in enumerate(sp): q = .05 + .07 * math.sin(math.pi * min(1, i / 24)); B(p, (.085, q + .02, q + .02), i); (g.beam('bone', p, (p[0] - .03, p[1] + q + .05, p[2]), .02, .03) if i > 5 else None)
    for i in range(14, 23):
        x, y, z = sp[i]; d = .2 + .15 * math.sin((i - 13) / 10 * math.pi)
        for s in (-1, 1): path(g, 'bone', [(x, y, z + s * .03), (x + .03, y - d * .3, z + s * d * .62), (x + .07, y - d * .9, z + s * d * .58), (x + .1, y - d * 1.45, z + s * d * .16)], .013, 5)
    x, y, z = sp[-1]; B((x + .1, y + .05, z), (.26, .2, .17), 3); B((x + .33, y + .03, z), (.34, .12, .11), 4); g.beam('bone', (x + .04, y - .05, z), (x + .46, y - .13, z), .09, .035)
    for s in (-1, 1): g.rod('void', (x + .13, y + .08, z + s * .07), (x + .13, y + .08, z + s * .092), .035, seg=10); [g.rod('paper', (x + .24 + i * .035, y - .015, z + s * .04), (x + .24 + i * .035, y - .065, z + s * .04), .009, seg=5, r1=.001) for i in range(7)]
    for s, a in ((-1, .35), (1, -.3)):
        h, k, n, t = (-.28, 1.36, s * .1), (-.28 + a * .8 + .2, 1.02, s * .17), (-.3 + a, .68, s * .17), (-.2 + a, .4, s * .17)
        b(h, k, .05); b(k, n, .04); b(n, t, .03); B(k, (.1, .1, .09), 5); B(n, (.08, .08, .07), 6); B((-.28, 1.4, s * .08), (.36, .22, .05), 7)
        for o in (-.06, 0, .06): b(t, (t[0] + .2, .37, t[2] + o * 1.5), .016, .006)
        e, w = (.5, 1.22, s * .2), (.66, 1.1, s * .2); b((.42, 1.45, s * .12), e, .026); b(e, w, .02); [b(w, (w[0] + .12, w[1] - .07, w[2] + o), .009, .003) for o in (-.03, 0, .03)]
    for x in (-.3, .62): g.rod('iron', (x, .34, 0), (x, 1.38, 0), .018)
    return done(g, 'raptor', sharp=50, ao_dist=.3)


def ptero():  # hanging flying reptile, 5 m span, origin at the body, cables up to y 1.6
    g = Geo(); b = lambda p, q, r, r1=None: g.rod('bone', p, q, r, seg=7, r1=r1 if r1 else r * .75); B = lambda c, s, k=1: g.rock('bone', c, s, k, sub=2, rough=.05, flat=False)
    for i in range(16): B((0, .02 * math.sin(i), -.6 + i * .085), (.09, .1, .075), i)
    for i in range(7):
        for s in (-1, 1): z = -.2 + i * .085; path(g, 'bone', [(0, 0, z), (s * .16, -.06, z), (s * .14, -.22, z + .04), (s * .02, -.28, z + .06)], .011, 5)
    B((0, .08, .86), (.16, .2, .3), 2); b((0, .06, .9), (0, -.08, 1.75), .06, .008); b((0, 0, .9), (0, -.13, 1.6), .035, .006); b((0, .14, .8), (0, .42, .2), .05, .008); [g.rod('void', (s * .07, .1, .9), (s * .085, .1, .9), .035, seg=8) for s in (-1, 1)]
    for s in (-1, 1):
        p = [(s * .1, .02, .35), (s * .55, .16, .12), (s * 1.0, .3, .42), (s * 1.75, .26, .25), (s * 2.5, .04, -.3)]
        for i in range(4): b(p[i], p[i + 1], .045 - i * .009); B(p[i + 1], (.08, .07, .07), i)
        for o in (0, .07, .14): b(p[2], (s * (1.1 + o * .5), .28, .6 - o * .4), .01, .003)
        m = [p[0], p[2], p[3], p[4], (s * 1.2, .06, -.42), (s * .35, -.02, -.66), (0, 0, -.6)]; i0 = g.verts(m, Matrix.Identity(4)); i1 = g.verts([(x, y - .012, z) for x, y, z in m], Matrix.Identity(4)); f = tuple(i0 + i for i in range(7))
        for q in range(1, 6): t = (f[0], f[q], f[q + 1]); g.face(t, 'sand'); g.face(tuple(v + i1 - i0 for v in t[::-1]), 'sand')
        b((s * .07, -.02, -.5), (s * .22, -.14, -.85), .025); b((s * .22, -.14, -.85), (s * .2, -.2, -1.2), .018, .006); g.rod('iron', (s * 1.0, .3, .4), (s * .7, 1.6, .2), .006, seg=4)
    g.rod('iron', (0, 0, -.4), (0, 1.6, -.2), .006, seg=4); return done(g, 'ptero', ground=False, grime=.2, sharp=50, ao_dist=.2)


def tusks():  # mammoth skull and tusks on a platform, 2 m wide, facing +z
    g = Geo(); base(g, 2.2, 1.7); B = lambda c, s, k=1: g.rock('bone', c, s, k, sub=3, rough=.07, flat=False)
    B((0, 1.55, -.35), (.95, .95, .8), 1); B((0, 2.0, -.38), (.6, .42, .6), 2); B((0, 1.15, -.1), (.5, .7, .5), 3); g.rod('iron', (0, .34, -.4), (0, 1.3, -.4), .05)
    for s in (-1, 1):
        B((s * .34, 1.35, .04), (.28, .46, .34), 4 + s); g.rod('void', (s * .3, 1.62, .0), (s * .37, 1.6, .075), .075, seg=14)
        p = [(s * (.28 + .62 * math.sin(t * 2.3)), 1.1 - .62 * math.sin(t * 1.9) + .95 * t * t, .12 + 1.0 * math.sin(t * 1.75)) for t in [i / 14 for i in range(15)]]
        for i in range(14): g.rod('paper' if i < 12 else 'bone', p[i], p[i + 1], .085 * (1 - i / 16), seg=12, r1=.085 * (1 - (i + 1) / 16) if i < 13 else .004)
    g.rod('void', (0, 1.72, -.05), (0, 1.72, .045), .085, seg=14); return done(g, 'tusks', sharp=50, ao_dist=.4)


def jaw():  # giant shark jaw on a stand, 1.9 m wide, facing +z: two gum arches with rows of teeth
    g = Geo(); base(g, 2.0, .9); n = 18; [g.rod('iron', (s * .55, .34, -.12), (s * .72, 1.35, -.12), .025) for s in (-1, 1)]
    for u, H in ((1, .62), (-1, .7)):
        P = [(-.84 * math.cos(math.pi * k / n), 1.42 + u * (.06 + H * math.sin(math.pi * k / n)), -.1 + .42 * math.sin(math.pi * k / n)) for k in range(n + 1)]
        for k in range(n): t = math.sin(math.pi * (k + .5) / n); g.rod('bone', P[k], P[k + 1], .075 + .055 * t, seg=10); g.rod('wine', (P[k][0] * .93, P[k][1] - u * .07, P[k][2] + .03), (P[k + 1][0] * .93, P[k + 1][1] - u * .07, P[k + 1][2] + .03), .05 + .03 * t, seg=7)
        for k in range(1, n * 2):
            a = math.pi * k / n / 2; t = math.sin(a); x, y, z = -.8 * math.cos(a), 1.42 + u * (.06 + H * t), -.1 + .42 * t
            for o, q in ((.05, 1), (-.03, .7)): g.rod('paper', (x * .95, y - u * .08, z + o), (x * .84, y - u * (.14 + .17 * t * q), z + o * .6), .036, seg=4, r1=.002)
    for s in (-1, 1): g.rock('bone', (s * .84, 1.42, -.12), (.22, .3, .22), 3, sub=2, rough=.08, flat=False)
    return done(g, 'jaw', sharp=50, ao_dist=.2)


def slabf():  # upright fossil slab: a big ammonite and small ones in split stone
    g = Geo(); base(g, 2.0, .8); g.slab('marble', [(-.85, .34), (.8, .34), (.9, 1.2), (.62, 2.02), (-.1, 2.2), (-.7, 1.95), (-.95, 1.1)], -.12, .08)
    def am(cx, cy, r, t): p = [(cx + r * math.exp(-a * .2) * math.cos(a), cy + r * math.exp(-a * .2) * math.sin(a), .1) for a in [i * .3 for i in range(t)]]; [g.rod('umber', p[i], p[i + 1], max(.012, r * .2 * math.exp(-i * .06)), seg=8) for i in range(t - 1)]
    am(-.05, 1.28, .5, 46); am(.55, .72, .16, 24); am(-.62, .7, .13, 22); am(.5, 1.75, .12, 22)
    for s in (-1, 1): g.beam('iron', (s * .5, .36, -.34), (s * .5, 1.6, -.12), .04)
    return done(g, 'slabf', sharp=45, ao_dist=.2)


def nest():  # dig-site diorama under rails: eggs, bones, brushes and grid strings
    g = Geo(); cbox(g, 'mahog', (0, .28, 0), (2.4, .56, 1.6), .03); g.box('brass', (0, .55, 0), (2.412, .025, 1.612)); g.rock('sand', (0, .48, 0), (2.5, .42, 1.6), 3, sub=3, rough=.25, flat=False); r = R(8)
    for k in range(9): x, z = S(k, 9); g.rock('bone', (-.45 + x * .3, .7, z * .27), (.17, .15, .25), k, sub=2, rough=.03, ry=k * .7, flat=False)
    for i in range(12): x, z, a = r.uniform(.1, 1.0), r.uniform(-.55, .55), r.uniform(0, 6); g.rod('bone', (x, .69, z), (x + .25 * math.cos(a), .68, z + .25 * math.sin(a)), .022, seg=6)
    for i in range(5): g.box('paper', (-1.0 + i * .5, .78, 0), (.006, .006, 1.5))
    for i in range(3): g.box('paper', (0, .78, -.6 + i * .6), (2.3, .006, .006))
    for s in (-1, 1):
        for h in (-1, 1): g.rod('brass', (s * 1.15, .56, h * .75), (s * 1.15, .98, h * .75), .016)
        g.rod('brass', (s * 1.15, .97, -.75), (s * 1.15, .97, .75), .014); g.rod('brass', (-1.15, .97, s * .75), (1.15, .97, s * .75), .014)
    return done(g, 'nest', sharp=45, ao_dist=.2)


def engine():  # vertical steam engine on a plate, 3 m tall
    g = Geo(); cbox(g, 'mahog', (0, .12, 0), (2.4, .24, 1.6), .03); cbox(g, 'iron', (0, .31, 0), (2.1, .14, 1.3), .02)
    for s in (-1, 1):
        for h in (-1, 1): g.rod('green', (s * .42, .38, h * .42), (s * .3, 1.85, h * .3), .07, seg=12, r1=.05)
    cbox(g, 'green', (0, 1.9, 0), (.95, .12, .95), .03); g.lathe('green', (0, 0), [(.36, 1.96), (.36, 2.02), (.31, 2.04), (.31, 2.66), (.36, 2.68), (.36, 2.76), (.12, 2.8), (.1, 2.94), (0, 2.96)], 22)
    for y in (2.1, 2.34, 2.58): ring(g, 'brass', (0, y, 0), .315, .014, n=22, seg=4)
    for k in range(10): x, z = S(k, 10); bolt(g, (x * .33, 2.775, z * .33), 'y', .02, 'brass')
    g.rod('steel', (0, 1.85, 0), (0, 1.3, 0), .035, seg=12); g.beam('steel', (0, 1.3, 0), (.14, .72, 0), .07, .05); g.rod('steel', (0, .72, -.95), (0, .72, .95), .05, seg=12); ring(g, 'iron', (0, .72, .78), .6, .06, n=32, seg=8, axis='z')
    for k in range(6): x, y = S(k, 6); g.beam('iron', (0, .72, .78), (x * .58, .72 + y * .58, .78), .05, .035)
    path(g, 'brass', [(.31, 2.5, 0), (.75, 2.5, 0), (.75, .4, 0)], .045, 10); path(g, 'brass', [(-.31, 2.2, 0), (-.7, 2.2, 0), (-.7, .4, 0)], .035, 10); ring(g, 'red', (.75, 1.5, .12), .13, .014, n=18, seg=5, axis='z'); g.rod('brass', (.75, 1.5, 0), (.75, 1.5, .12), .02)
    g.rod('brass', (-.7, 1.6, .03), (-.7, 1.6, .09), .11, seg=18); g.rod('paper', (-.7, 1.6, .09), (-.7, 1.6, .094), .095, seg=18); g.box('void', (-.68, 1.63, .097), (.01, .09, .003), rz=-.6); cbox(g, 'brass', (0, .12, .81), (.5, .12, .014), .004)
    return done(g, 'engine', ao_dist=.35)


def motor():  # early open motor carriage, 2.9 m along x
    g = Geo(); W = [(-.95, .46, .46), (.95, .4, .4)]
    for x, y, r in W:
        g.rod('iron', (x, y, -.66), (x, y, .66), .03)
        for s in (-1, 1):
            ring(g, 'rubber', (x, y, s * .64), r, .035, n=28, seg=6, axis='z'); ring(g, 'wine', (x, y, s * .64), r - .05, .022, n=28, seg=5, axis='z'); g.rod('brass', (x, y, s * .57), (x, y, s * .72), .06, seg=12)
            for k in range(12): a, b = S(k, 12); g.beam('wine', (x, y, s * .64), (x + a * (r - .05), y + b * (r - .05), s * .64), .022)
            path(g, 'coal', [(x + (r + .1) * math.cos(t), y + (r + .1) * math.sin(t), s * .64) for t in (.3, .8, 1.3, 1.8, 2.3, 2.8)], .03, 5)
    cbox(g, 'mahog', (0, .62, 0), (2.5, .1, .9), .02); cbox(g, 'wine', (-.65, .88, 0), (1.0, .42, .98), .05); cbox(g, 'wine', (.2, .72, 0), (.7, .1, .9), .02); cbox(g, 'wine', (.95, .92, 0), (.75, .5, .62), .06); cbox(g, 'brass', (1.34, .92, 0), (.05, .54, .6), .02); [g.box('void', (1.37, .72 + i * .05, 0), (.008, .025, .5)) for i in range(9)]
    cbox(g, 'umber', (-.6, 1.14, 0), (.6, .14, .9), .05); cbox(g, 'umber', (-.95, 1.42, 0), (.14, .55, .92), .05, rz=.12); cbox(g, 'wine', (.5, .98, 0), (.05, .5, .86), .015); g.rod('brass', (.45, 1.0, .2), (.12, 1.36, .2), .016); ring(g, 'mahog', (.11, 1.37, .2), .17, .016, n=20, seg=5)
    for s in (-1, 1): g.rod('brass', (1.25, 1.18, s * .4), (1.4, 1.18, s * .4), .1, seg=16); g.rod('paper', (1.4, 1.18, s * .4), (1.41, 1.18, s * .4), .085, seg=16); g.rod('brass', (1.3, .9, s * .34), (1.3, 1.1, s * .4), .014)
    path(g, 'brass', [(.45, 1.2, -.48), (.7, 1.25, -.5), (.9, 1.2, -.5)], .02, 8); g.rod('brass', (.9, 1.2, -.5), (1.02, 1.18, -.5), .025, seg=12, r1=.08); ball(g, 'rubber', (.4, 1.2, -.48), .05, 10)
    return done(g, 'motor', ao_dist=.35)


def scope():  # brass telescope on an iron pier, aimed up along +z
    g = Geo(); g.lathe('iron', (0, 0), [(.5, 0), (.5, .08), (.3, .16), (.16, .4), (.14, 1.2), (.22, 1.3), (.2, 1.4), (0, 1.4)], 18); d = Vector((0, .5, .87)); p = lambda t, o=0: tuple(Vector((0, 1.62 + o, 0)) + d * t)
    g.rod('iron', (0, 1.4, 0), (0, 1.62, 0), .07); g.rod('brass', p(-.8), p(1.1), .13, seg=20); g.rod('brass', p(1.1), p(1.42), .16, seg=20); g.rod('void', p(1.421), p(1.425), .14, seg=20); g.rod('brass', p(-1.05), p(-.8), .07, seg=14); g.rod('coal', p(-1.15), p(-1.05), .045, seg=12); g.rod('brass', p(-.7, .2), p(.1, .2), .03, seg=10)
    for t in (-.75, -.2, .4, 1.05): g.rod('mahog', p(t), p(t + .05), .145, seg=20)
    ring(g, 'brass', (.2, 1.62, 0), .26, .014, n=26, seg=5, axis='x'); [g.beam('brass', (.2, 1.62, 0), (.2, 1.62 + .26 * S(k, 6)[0], .26 * S(k, 6)[1]), .014) for k in range(6)]; g.rod('brass', (0, 1.62, 0), (.22, 1.62, 0), .03)
    return done(g, 'scope', ao_dist=.3)


def bench2():  # restorer's workbench: vice, tools, gears, oil can
    g = Geo(); cbox(g, 'plank', (0, .88, 0), (2.2, .09, .8), .015); r = R(12)
    for s in (-1, 1):
        for h in (-1, 1): cbox(g, 'plankDark', (s * .98, .42, h * .3), (.1, .84, .1), .01)
    cbox(g, 'plankDark', (0, .22, 0), (2.0, .05, .66), .01); cbox(g, 'plankDark', (0, 1.4, -.37), (2.2, .95, .04), .01)
    for i in range(9): x = -.95 + i * .23; h = r.uniform(.2, .42); g.beam('steel', (x, 1.7, -.33), (x, 1.7 - h, -.33), .03, .012); cbox(g, 'wine' if i % 2 else 'plank', (x, 1.7 - h - .05, -.33), (.045, .13, .035), .01)
    cbox(g, 'iron', (.75, 1.0, .22), (.16, .16, .3), .02); cbox(g, 'iron', (.75, 1.07, .44), (.2, .12, .06), .012); g.rod('steel', (.75, 1.0, .4), (.75, 1.0, .56), .02); g.rod('steel', (.62, 1.0, .56), (.88, 1.0, .56), .01)
    for i in range(5): x, z, q = -.8 + i * .24, r.uniform(-.1, .25), r.uniform(.05, .11); ring(g, 'brass', (x, .95, z), q, .02, n=14, seg=4); g.rod('brass', (x, .93, z), (x, .96, z), q * .35, seg=8)
    g.lathe('red', (.35, -.1), [(.07, .925), (.07, 1.03), (.015, 1.1), (.008, 1.24)], 12); cbox(g, 'galv', (-.4, .36, 0), (.6, .24, .4), .01); return done(g, 'bench2', ao_dist=.3)


def cards():  # library card catalogue, drawers on the front (+z), books on top
    g = Geo(); cbox(g, 'mahog', (0, .78, 0), (1.5, 1.2, .55), .02); cbox(g, 'mahog', (0, .09, 0), (1.56, .18, .6), .02); cbox(g, 'mahog', (0, 1.4, 0), (1.6, .05, .64), .015); r = R(9)
    for i in range(6):
        for j in range(7): x, y = -.6 + i * .24, .28 + j * .165; o = .2 if (i, j) in ((1, 4), (4, 2)) else 0; cbox(g, 'mahog', (x, y, .28 + o / 2), (.22, .145, .02 + o), .006); g.box('paper', (x, y + .025, .292 + o), (.09, .04, .004)); cbox(g, 'brass', (x, y - .03, .297 + o), (.05, .02, .02), .005)
    for i in range(7): cbox(g, ('wine', 'navy', 'umber', 'olive')[i % 4], (-.5 + (i // 3) * .45, 1.45 + (i % 3) * .055, 0), (.3, .05, .22), .006, ry=r.uniform(-.5, .5))
    return done(g, 'cards', ao_dist=.2)


def trolley():  # book trolley, two sloped shelves
    g = Geo(); r = R(21)
    for s in (-1, 1): cbox(g, 'mahog', (s * .5, .62, 0), (.04, .95, .46), .01); [g.rod('rubber', (s * .42, .06, h * .18 - .015), (s * .42, .06, h * .18 + .015), .06, seg=12) for h in (-1, 1)]
    for y in (.3, .72):
        cbox(g, 'mahog', (0, y, 0), (.98, .03, .44), .008); x = -.46
        while x < .4: w, h = r.uniform(.03, .065), r.uniform(.2, .31); cbox(g, r.choice(('wine', 'navy', 'umber', 'olive', 'mahog', 'sand')), (x + w / 2, y + .015 + h / 2, 0), (w - .003, h, .2), .004); g.box('brass', (x + w / 2, y + h * .75, .101), (w * .7, .012, .003)); x += w
    g.rod('brass', (-.5, 1.1, .2), (.5, 1.1, .2), .014); return done(g, 'trolley', ao_dist=.15)


def books():  # toppled piles of books and loose pages
    g = Geo(); r = R(31)
    for x, z, n in ((-.4, 0, 8), (.12, .2, 5), (.4, -.2, 3)):
        for i in range(n): cbox(g, r.choice(('wine', 'navy', 'umber', 'olive', 'mahog')), (x + r.uniform(-.03, .03), .03 + i * .058, z), (.31, .05, .23), .006, ry=r.uniform(-.5, .5)); g.box('paper', (x, .03 + i * .058, z), (.27, .036, .2))
    for i in range(9): g.box('paper', (r.uniform(-.8, .8), .005 + i * .001, r.uniform(-.6, .6)), (.15, .002, .21), ry=r.uniform(0, 3))
    return done(g, 'books', ao_dist=.15)


def clock():  # long-case clock, 2.4 m, front +z
    g = Geo(); cbox(g, 'mahog', (0, .25, 0), (.62, .5, .42), .025); cbox(g, 'mahog', (0, 1.05, 0), (.44, 1.15, .32), .015); cbox(g, 'mahog', (0, 1.92, 0), (.6, .62, .4), .02); cbox(g, 'mahog', (0, 2.26, 0), (.7, .08, .48), .02); g.box('void', (0, 1.08, .162), (.28, .9, .004))
    g.rod('brass', (0, 1.45, .175), (0, .8, .175), .008); g.rod('brass', (.03, .78, .17), (.03, .78, .185), .08, seg=18); [g.rod('brass', (s * .07, 1.2 + s * .1, .18), (s * .07, .98 + s * .1, .18), .022, seg=10) for s in (-1, 1)]
    ring(g, 'brass', (0, 1.93, .21), .21, .016, n=28, seg=5, axis='z'); g.rod('paper', (0, 1.93, .2), (0, 1.93, .208), .2, seg=28)
    for k in range(12): a, b = S(k, 12); g.box('void', (a * .165, 1.93 + b * .165, .21), (.01, .035, .003), rz=-2 * math.pi * k / 12)
    g.beam('void', (0, 1.93, .214), (.07, 2.02, .214), .014, .004); g.beam('void', (0, 1.93, .216), (-.05, 1.79, .216), .01, .004); [ball(g, 'brass', (x, 2.37, 0), .05, 10) for x in (-.28, 0, .28)]; return done(g, 'clock', ao_dist=.25)


def palm():  # potted palm, 2.2 m
    g = Geo(); r = R(6); g.lathe('brass', (0, 0), [(.2, 0), (.28, .1), (.32, .38), (.36, .46), (.3, .46), (.28, .4), (0, .4)], 18); g.rock('umber', (0, .4, 0), (.5, .1, .5), 1, sub=1)
    for s in range(3): g.rod('umber', (s * .06 - .06, .4, .04 * s), (s * .12 - .12, .95 + s * .12, .08 * s - .08), .03, r1=.02)
    for k in range(15):
        a = k * 2.4; L = r.uniform(.6, .95); y0 = .95 + (k % 3) * .12; d = (math.cos(a), math.sin(a)); p = [(d[0] * L * t, y0 + 1.15 * t * (1.15 - t) * (1.5 - k % 4 * .2), d[1] * L * t) for t in (0, .25, .5, .75, 1)]
        for i in range(4):
            w0, w1 = (.02, .13, .15, .1, .005)[i:i + 2]; n = Vector((-d[1], 0, d[0])); A, B = Vector(p[i]), Vector(p[i + 1]); u = Vector((0, .03, 0)); Q = [A - n * w0 - u, A, A + n * w0 - u, B - n * w1 - u, B, B + n * w1 - u]; i0 = g.verts([tuple(v) for v in Q], Matrix.Identity(4)); g.verts([(v.x, v.y - .008, v.z) for v in Q], Matrix.Identity(4))
            for f in ((0, 1, 4, 3), (1, 2, 5, 4)): f = tuple(i0 + v for v in f); g.face(f, 'olive'); g.face(tuple(v + 6 for v in f[::-1]), 'olive')
    return done(g, 'palm', sharp=60, ao_dist=.25)


def statue():  # draped marble figure holding a lantern, 2.9 m with its pedestal
    g = Geo(); plinth(g, .85, .95); M = 'marble'; B = lambda c, s, k=1, q=3: g.rock(M, c, s, k, sub=q, rough=.05, flat=False); n = 40; rows = [(.95, .36), (1.25, .3), (1.6, .25), (1.9, .2), (2.05, .17), (2.3, .22), (2.42, .17), (2.48, .07)]; idx = []
    for j, (y, q) in enumerate(rows): f = .16 * max(0, 1 - j / 4.5); idx.append(g.verts([((q * (1 + f * math.sin(k * math.pi * 2 * 9 / n + j * .35))) * S(k, n)[0] * 1.1, y, (q * (1 + f * math.sin(k * math.pi * 2 * 9 / n + j * .35))) * S(k, n)[1] * .85) for k in range(n)], Matrix.Identity(4)))
    for a, b in zip(idx, idx[1:]): [g.face((a + k, a + (k + 1) % n, b + (k + 1) % n, b + k), M) for k in range(n)]
    g.rod(M, (0, 2.44, 0), (0, 2.58, .01), .06, seg=12); B((0, 2.7, .01), (.18, .25, .21)); B((0, 2.73, -.05), (.24, .28, .2), 3); cbox(g, M, (0, 2.69, .115), (.025, .06, .03), .008)
    path(g, M, [(.2, 2.36, 0), (.36, 2.2, .1), (.34, 2.3, .38)], .055, 10); path(g, M, [(-.2, 2.36, 0), (-.32, 2.08, .04), (-.14, 1.95, .22)], .055, 10); B((.34, 2.3, .4), (.09, .1, .1), 5, 2); g.rod('brass', (.34, 2.28, .42), (.34, 2.12, .42), .008); cbox(g, 'brass', (.34, 2.1, .42), (.16, .03, .16), .008); cbox(g, 'brass', (.34, 1.86, .42), (.16, .03, .16), .008); g.box('paper', (.34, 1.98, .42), (.1, .2, .1)); [g.rod('brass', (.34 + a * .065, 1.86, .42 + b * .065), (.34 + a * .065, 2.1, .42 + b * .065), .008) for a in (-1, 1) for b in (-1, 1)]
    return done(g, 'statue', sharp=55, ao_dist=.3)


def rug(w, d, n, m='wine', c='navy'):  # woven carpet, flat, bordered and fringed
    g = Geo(); q = lambda k, x, z, W, D, o: g.box(k, (x, .006 + o * .002, z), (W, .004, D)); q(m, 0, 0, w, d, 0); q('sand', 0, 0, w - .24, d - .24, 1); q(c, 0, 0, w - .3, d - .3, 2); q('sand', 0, 0, w - .7, d - .7, 3); q(m, 0, 0, w - .76, d - .76, 4); L = max(1, round((d - 1.2) / 1.3))
    for i in range(L):
        z = (i - (L - 1) / 2) * (d - 1.2) / L
        for k, (s, o) in enumerate(((.95, 5), (.8, 6), (.45, 7), (.2, 8))): g.box(('sand', c, 'sand', m)[k], (0, .006 + o * .002, z), (s * .75, .004, s * .75), ry=math.pi / 4)
    for s in (-1, 1): [g.box('sand', (-w / 2 + .05 + i * .1, .005, s * (d / 2 + .05)), (.03, .004, .1)) for i in range(int(w / .1))]
    for s in (-1, 1): [g.box('sand', (s * (w / 2 - .25), .0125, -d / 2 + .4 + i * .3), (.09, .004, .09), ry=math.pi / 4) for i in range(int((d - .6) / .3))]
    return done(g, n, ground=False, grime=0, ao_dist=.05)


def medal():  # inlaid floor compass, 5 m across
    g = Geo(); n = 48; y = .006
    def disc(m, a, b, o):
        i0 = g.verts([(q * S(k, n)[0], y + o * .0015, q * S(k, n)[1]) for q in (a, b) for k in range(n)], Matrix.Identity(4)); [g.face((i0 + k, i0 + n + k, i0 + n + (k + 1) % n, i0 + (k + 1) % n), m) for k in range(n)]
    disc('brass', 2.42, 2.5, 1); disc('coal', 2.1, 2.42, 0); disc('brass', 2.04, 2.1, 1); disc('marble', .02, 2.04, 0); disc('brass', 1.0, 1.04, 1)
    for k in range(16):
        L = (2.0, .95, 1.4, .95)[k % 4]; a = 2 * math.pi * k / 16; w = .22 if k % 4 == 0 else .15; p = lambda r, t: (r * math.sin(t), y + (.006 if k % 4 == 0 else .004 if k % 2 == 0 else .002), r * math.cos(t)); i0 = g.verts([p(0, 0), p(w * 1.6, a - .39), p(L, a), p(w * 1.6, a + .39)], Matrix.Identity(4)); g.face((i0, i0 + 1, i0 + 2), 'coal'); g.face((i0, i0 + 2, i0 + 3), 'brass' if k % 2 == 0 else 'umber')
    return done(g, 'medal', ground=False, grime=0, ao_dist=.05)


def pendant():  # hanging brass lamp with milk-glass globes, hook at y 0, 2 m drop
    g = Geo(); g.lathe('brass', (0, 0), [(.2, 0), (.18, -.05), (.04, -.12)], 14); g.rod('brass', (0, -.1, 0), (0, -1.5, 0), .018); g.lathe('brass', (0, 0), [(0, -1.85), (.06, -1.78), (.13, -1.62), (.06, -1.5), (.02, -1.4)], 14)
    for k in range(5): x, z = S(k, 5); path(g, 'brass', [(x * .08, -1.62, z * .08), (x * .35, -1.75, z * .35), (x * .58, -1.6, z * .58), (x * .58, -1.5, z * .58)], .016, 6); g.lathe('brass', (x * .58, z * .58), [(.04, -1.5), (.09, -1.47), (.07, -1.44)], 10); ball(g, 'paper', (x * .58, -1.33, z * .58), .13, 12)
    return done(g, 'pendant', ground=False, grime=0, sharp=50, ao_dist=.1)


def flag():  # tall exhibition banner on a ceiling rail, hook at y 0, both faces
    g = Geo(); g.rod('brass', (-.75, -.3, 0), (.75, -.3, 0), .025); [g.rod('iron', (s * .6, 0, 0), (s * .6, -.3, 0), .006, seg=4) for s in (-1, 1)]; g.slab('wine', [(-.65, -.3), (-.65, -2.5), (0, -2.95), (.65, -2.5), (.65, -.3)], -.008, .008)
    for s in (-1, 1): g.box('sand', (0, -.55, s * .011), (1.2, .04, .004)); g.box('sand', (0, -2.35, s * .011), (1.2, .04, .004)); ring(g, 'sand', (0, -1.4, s * .008), .36, .012, n=26, seg=4, axis='z'); g.box('sand', (0, -1.4, s * .011), (.34, .34, .004), rz=math.pi / 4); g.box('wine', (0, -1.4, s * .014), (.2, .2, .004), rz=math.pi / 4)
    return done(g, 'flag', ground=False, grime=0, ao_dist=.1)


JOBS = {'door5': lambda: door(5, 'door5'), 'door4': lambda: door(4, 'door4'), 'case5': lambda: case(5, 'case5'), 'case4': lambda: case(4, 'case4'), 'pilaster': pilaster, 'window': window, 'bust': bust, 'urn': urn, 'skull': skull, 'armour': armour, 'globe': globe, 'rope': rope,
        'cabinet': cabinet, 'bench': bench, 'desk': desk, 'ladder': ladder, 'sarc': sarc, 'dynamo': dynamo, 'diver': diver, 'crates': crates, 'stand': stand, 'flywheel': flywheel, 'orrery': orrery}
for k in range(4): JOBS['bay%d' % k] = lambda k=k: bay(k)
for k in range(3): JOBS['bits%d' % k] = lambda k=k: bits(k)
JOBS.update({f.__name__: f for f in (raptor, ptero, tusks, jaw, slabf, nest, engine, motor, scope, bench2, cards, trolley, books, clock, palm, statue, medal, pendant, flag)}); JOBS.update({'rug': lambda: rug(3, 5.6, 'rug'), 'runner': lambda: rug(2.2, 9, 'runner', 'navy', 'wine')})
os.makedirs(OUT, exist_ok=True)
for n in (NAMES or list(JOBS)):
    reset(); export('mk_' + n, JOBS[n]())
