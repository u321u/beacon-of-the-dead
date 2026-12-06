# Saltmarrow Lighthouse, second pass: gates, stone wall dressing, boat sheds, fishing gear, cannery, ice yard, cottage garden,
# rock arches and the signal station (all modelled here).
#   blender -b --factory-startup --python tools/blender/build_saltmarrow_kit.py -- <out_dir> [names...]
# Uses the shapes of build_terminal_kit.py / build_museum_kit.py. Files are hb_sk_*.glb; material names are HM entries in src/maps/terminal.js.
import os
_mk = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_museum_kit.py')
exec(compile(open(_mk, encoding='utf-8').read().split('\ndef done(')[0], _mk, 'exec'))
TILE.update({'stone': 3})
I4 = Matrix.Identity(4)


def done(g, n, **k): return [g.build('sk_' + n, **{'maxlen': 0, 'ao_dist': .5, 'grime': .8, **k})]
def S(k, n): return math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)
def ball(g, m, c, r, seg=10): g.lathe(m, (c[0], c[2]), [(r * math.sin(math.pi * k / 6), c[1] - r * math.cos(math.pi * k / 6)) for k in range(7)], seg)
def coil(g, c, R0, n=4, r=.025): [ring(g, 'sand', (c[0], c[1] + r + i * r * 1.8, c[2]), R0 - (i % 2) * r, r, n=14, seg=5) for i in range(n)]
def stone(g, c, s, k, q=2, f=.22): g.rock('stone', c, s, k, sub=q, rough=f, flat=False)
def net(g, f, nu, nv, m='sand', w=.012):  # f(u, v) -> point, drawn as crossing cords
    P = [[f(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    for i in range(nu + 1):
        for j in range(nv + 1):
            if i < nu: g.rod(m, P[i][j], P[i + 1][j], w * .6, seg=3, caps=False)
            if j < nv: g.rod(m, P[i][j], P[i][j + 1], w * .6, seg=3, caps=False)
def buoy(g, x, y, z, q):  # ring lifebuoy facing +-z
    ring(g, 'orange', (x, y, z), q, q * .21, n=20, seg=7, axis='z')
    for a, b in [S(i + .5, 4) for i in range(4)]: g.rod('paper', (x + a * q * .76, y + b * q * .76, z), (x + a * q * 1.24, y + b * q * 1.24, z), q * .235, seg=8)


# ---- walls, gates and the places the Drowned climb in ----
def door(w, n):  # sliding gate of old ship's planking, w x 3.25, thickness along z
    g = Geo(); r = R(int(w * 7))
    for k in range(13): g.box(r.choice(('plank', 'plankDark', 'plank', 'sea')), (0, .14 + k * .25, r.uniform(-.008, .008)), (w - r.uniform(0, .05), .236, .08))
    for s in (-1, 1):
        nz = 'z' if s > 0 else '-z'
        for x in [-w / 2 + .14 + i * (w - .28) / 3 for i in range(4)]:
            cbox(g, 'plankDark', (x, 1.65, s * .07), (.2, 3.2, .07), .014)
            for k in range(7): bolt(g, (x, .14 + k * .5, s * .11), nz, .02, 'iron')
        ring(g, 'brass', (-w / 3, 2.35, s * .06), .26, .035, n=20, seg=6, axis='z'); g.rod('void', (-w / 3, 2.35, s * .05), (-w / 3, 2.35, s * .062), .24, seg=20)
        for a, b in [S(i, 6) for i in range(6)]: bolt(g, (-w / 3 + a * .26, 2.35 + b * .26, s * .095), nz, .016, 'brass')
        buoy(g, w / 3, 2.3, s * .13, .3)
        path(g, 'sand', [(-.5, 1.15, s * .12), (-.25, .95, s * .15), (0, .9, s * .16), (.25, .95, s * .15), (.5, 1.15, s * .12)], .028, 6); g.box('iron', (0, .42, s * .1), (w - .06, .08, .014))
    for s in (-1, 1): x = s * (w / 2 - .5); g.box('iron', (x, 3.3, 0), (.12, .4, .03)); g.rod('iron', (x, 3.46, -.05), (x, 3.46, .05), .11, seg=12)
    return done(g, n, ao_dist=.35)


def rail(w, n):  # overhead track (runs to +x), driftwood jambs, sill
    g = Geo(); g.box('rust', (w / 2, 3.33, 0), (2 * w + .3, .05, .07)); cbox(g, 'plankDark', (w / 2, 3.62, 0), (2 * w + .3, .16, .2), .02)
    for k in range(int(2 * w / 1.5) + 1): g.box('rust', (-w / 2 + k * 1.5, 3.46, -.1), (.07, .3, .03))
    for s in (-1, 1):
        g.rod('plankDark', (s * (w / 2 + .14), 0, -.34), (s * (w / 2 + .12), 4.3, -.34), .2, seg=10, r1=.16); stone(g, (s * (w / 2 + .3), .1, -.34), (.6, .5, .9), 3 + s)
        for y in (2.9, 2.96): ring(g, 'sand', (s * (w / 2 + .13), y, -.34), .2, .03, n=14, seg=5)
    g.box('plankDark', (0, .012, -.34), (w, .024, .5)); return done(g, n)


def bay(k):  # 3 m of wall dressing on both faces (z +-0.25), wall 3.9 high: rough coping, footing stones, then a variant
    g = Geo(); r = R(80 + k); x = -1.5
    while x < 1.4: w = min(r.uniform(.4, .75), 1.5 - x); stone(g, (x + w / 2, 3.98, 0), (w * 1.12, r.uniform(.26, .42), .86), r.randrange(999), 1, .16); x += w
    for s in (-1, 1):
        for i in range(6): stone(g, (-1.3 + i * .52, .08, s * .36), (r.uniform(.45, .7), r.uniform(.25, .6), .34), r.randrange(999), 1)
        for i in range(2): stone(g, (r.uniform(-1.3, 1.3), r.uniform(.7, 3.5), s * .24), (r.uniform(.3, .6), r.uniform(.18, .34), .2), r.randrange(999), 1, .12)
    for s in (-1, 1):
        if k == 1:  # net hung to dry, with floats
            g.rod('plankDark', (-1.3, 3.3, s * .42), (1.3, 3.22, s * .42), .035)
            net(g, lambda u, v: (-1.2 + 2.4 * u, 3.26 - v * (1.5 + .5 * math.sin(u * 7)) - .18 * math.sin(u * math.pi), s * (.42 + .07 * math.sin(u * 15) * v)), 8, 4)
            for i in range(7): x = -1.1 + i * .37; ball(g, ('orange', 'paper', 'sea')[i % 3], (x, 1.66 - .5 * math.sin((x + 1.2) / 2.4 * 7), s * .46), .085, 8)
        if k == 2:  # oars, lifebuoy and a name board off a wreck
            for x in (-.95, -.65): g.rod('plank', (x, .1, s * .62), (x + .12, 2.6, s * .34), .028, seg=7); g.beam('plank', (x + .1, 2.2, s * .38), (x + .14, 2.95, s * .32), .15, .025)
            cbox(g, 'navy', (.45, 2.75, s * .34), (1.6, .3, .05), .012); buoy(g, .5, 1.75, s * .4, .34)
            for i in range(8): g.box('paper', (-.15 + i * .17, 2.75, s * .37), (.1 if i % 3 else .05, .15, .004))
        if k == 3:  # timber buttress, hanging weed and a storm lamp that lights with the power
            g.beam('plankDark', (-.7, .05, s * 1.0), (-.7, 3.1, s * .34), .2, .2); cbox(g, 'plankDark', (-.7, 2.1, s * .33), (.26, 2.4, .08), .012); g.beam('iron', (.6, 2.9, s * .25), (.6, 2.9, s * .7), .03)
            cbox(g, 'iron', (.6, 2.72, s * .68), (.17, .03, .17), .006); g.box('lamp', (.6, 2.58, s * .68), (.1, .2, .1)); cbox(g, 'iron', (.6, 2.45, s * .68), (.17, .04, .17), .006)
            for i in range(9): x = r.uniform(-.3, 1.4); g.beam('algae', (x, 3.8, s * .42), (x + r.uniform(-.1, .1), 3.8 - r.uniform(.5, 1.5), s * .34), r.uniform(.04, .1), .012)
    return done(g, 'bay%d' % k, maxlen=1.5, ao_dist=.4)


def pier():  # rough stone pillar through the wall with a capstone
    g = Geo(); r = R(5); y = 0
    while y < 3.9: h = r.uniform(.5, .75); stone(g, (r.uniform(-.04, .04), y + h / 2, 0), (.95 + r.uniform(-.08, .08), h * 1.3, 1.1 + r.uniform(-.08, .08)), r.randrange(999), 2, .14); y += h
    stone(g, (0, 4.22, 0), (1.15, .34, 1.25), 9, 2, .1); stone(g, (0, 4.46, 0), (.55, .36, .55), 4, 2, .1); return done(g, 'pier', maxlen=1.2)


def window():  # shed roofed with an upturned hull; opening 1.5 x 1.95 at z 0, body runs back to z -2.6
    g = Geo(); r = R(14); n, m = 9, 12
    for k in range(14): x = -1.4 + k * .215; e = abs(x) > .85; g.box(r.choice(('plank', 'plankDark', 'sea')), (x, 1.35 if e else 2.35, -.12), (.205, 2.7 if e else .7, .07))
    for s in (-1, 1): g.box('plankDark', (s * 1.38, 1.2, -1.4), (.08, 2.4, 2.5)); cbox(g, 'plankDark', (s * .8, 1.05, .02), (.14, 2.1, .16), .014); stone(g, (s * 1.5, .1, .1), (.8, .6, .7), 6 + s); stone(g, (s * 1.6, .1, -1.2), (.7, .5, 1.6), 9 + s)
    cbox(g, 'plankDark', (0, 2.08, .03), (1.8, .15, .16), .012); g.box('void', (0, 1.1, -.6), (2.6, 2.2, .04))
    def P(i, j): t, a = j / m, math.pi * i / n; return Vector((1.75 * math.cos(a) * (1 - .5 * max(0, t - .3) ** 2), 2.25 + 1.1 * math.sin(a) * (1 - .25 * t), .45 - 3.2 * t))
    up = Vector((0, .05, 0))
    for i in range(n):
        for j in range(m):
            a, b, c, d = P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1); i0 = g.verts([tuple(v) for v in (a + up, b, c, d + up, a - up, b - up, c - up, d - up)], I4)
            g.face((i0, i0 + 3, i0 + 2, i0 + 1), 'hullRed' if i in (3, 4, 5) else 'plankDark' if i % 2 else 'plank'); g.face((i0 + 4, i0 + 5, i0 + 6, i0 + 7), 'plankDark')
    g.beam('plankDark', (0, 3.36, .5), (0, 3.1, -2.75), .1, .16); cbox(g, 'plankDark', (0, 2.62, .02), (2.7, .14, .1), .012); coil(g, (1.25, 0, .55), .26)
    g.rod('iron', (-1.1, 2.3, 0), (-1.1, 2.3, .3), .015); cbox(g, 'iron', (-1.1, 2.2, .3), (.15, .03, .15), .006); g.box('amber', (-1.1, 2.09, .3), (.08, .15, .08)); return done(g, 'window', ao_dist=.9)


def slip():  # groyne of tarred posts where they wade ashore, opening 1.7 at z 0
    g = Geo(); r = R(17)
    for s in (-1, 1):
        for i in range(6): x = s * (.95 + i * .3); g.rod('plankDark', (x, -.6, r.uniform(-.06, .06)), (x + r.uniform(-.05, .05), 1.35 - i * .07 + r.uniform(-.12, .12), r.uniform(-.1, .1)), .13, seg=8, r1=.11); ring(g, 'algae', (x, .22, 0), .13, .03, n=10, seg=4)
        g.beam('plankDark', (s * .85, .95, .16), (s * 2.6, .8, .16), .06, .18); path(g, 'sand', [(s * .95, 1.1, .12), (s * 1.6, .75, .22), (s * 2.3, .95, .12)], .03, 6); stone(g, (s * 2.9, 0, .1), (1.1, .9, 1), 4 + s); ball(g, 'orange', (s * 1.5, .6, .28), .13)
    return done(g, 'slip')


# ---- Wreck Beach and fishing gear ----
def hull(g, L, W, H, up=True, y0=0, m=('plank', 'sea', 'paper'), th=.04):  # clinker rowing boat along x, keel down (or up)
    n, k = 16, 5; sg = 1 if up else -1
    def P(i, j, o, s):
        t = abs(2 * i / n - 1); a = j / k * P2; w = (W / 2 - o) * max(0, 1 - t ** 2.4) ** .8
        return (-L / 2 + L * i / n, y0 + (0 if up else H) + sg * (o + (H - o) * (1 - math.cos(a)) * (1 + .25 * t * t) + .18 * t ** 4 * (1 - j / k)), s * w * math.sin(a))
    for s in (-1, 1):
        fl = (s > 0) == up
        for i in range(n):
            for j in range(k):
                a = g.verts([P(i, j, 0, s), P(i + 1, j, 0, s), P(i + 1, j + 1, 0, s), P(i, j + 1, 0, s)], I4); b = g.verts([P(i, j, th, s), P(i + 1, j, th, s), P(i + 1, j + 1, th, s), P(i, j + 1, th, s)], I4)
                F = (a, a + 1, a + 2, a + 3); B = (b + 3, b + 2, b + 1, b); g.face(F if fl else F[::-1], m[2] if j == k - 1 else m[1] if j > 1 else 'hullRed'); g.face(B if fl else B[::-1], m[0])
            g.beam('plankDark', P(i, k, 0, s), P(i + 1, k, 0, s), .07, .05)
    for i in range(n): a, b = P(i, 0, 0, 1), P(i + 1, 0, 0, 1); g.beam('plankDark', (a[0], a[1] - sg * .03, 0), (b[0], b[1] - sg * .03, 0), .05, .09)


def dory():  # beached rowing boat, 3.8 m along x, oars and net inside
    g = Geo(); hull(g, 3.8, 1.45, .62, y0=.06)
    for x, w in ((-.95, 1.1), (0, 1.32), (.95, 1.1)): cbox(g, 'plank', (x, .46, 0), (.26, .04, w), .01)
    for s in (-1, 1):
        g.rod('plank', (-1.3, .62, s * .3), (1.2, .68, s * .42), .026, seg=7); g.beam('plank', (1.1, .68, s * .42), (1.7, .72, s * .46), .15, .025)
        for x in (-.8, .9): stone(g, (x, 0, s * .6), (.4, .3, .3), int(x * 9) + s)
    coil(g, (-1.3, .3, 0), .2); net(g, lambda u, v: (.2 + u * .7, .34 + .16 * math.sin(u * 3.1) * math.sin(v * 3.1), -.4 + v * .8), 7, 7); return done(g, 'dory', sharp=45)


def upboat():  # boat upturned on trestles, being tarred
    g = Geo(); hull(g, 3.6, 1.4, .62, up=False, y0=.62, m=('plankDark', 'plank', 'navy'))
    for x in (-.95, .95):
        cbox(g, 'plank', (x, .6, 0), (.1, .1, 1.5), .01)
        for s in (-1, 1): g.beam('plank', (x - .22, 0, s * .62), (x, .58, s * .55), .07); g.beam('plank', (x + .22, 0, s * .62), (x, .58, s * .55), .07)
    g.lathe('iron', (1.5, .75), [(.13, 0), (.15, .24), (.14, .24), (.12, .04)], 12); g.rod('coal', (1.5, .04, .75), (1.5, .18, .75), .12, seg=12); g.rod('plank', (1.5, .1, .75), (1.62, .5, .82), .014); return done(g, 'upboat', sharp=45)


def pot(g, c, ry=0):  # lobster pot, 0.8 x 0.5 x 0.45
    M = xform(c, ry); T = lambda *p: tuple(M @ Vector(p)); A = [(-.25 * math.cos(math.pi * i / 6), .05 + .4 * math.sin(math.pi * i / 6)) for i in range(7)]
    for x in (-.38, 0, .38):
        g.beam('plankDark', T(x, .03, -.27), T(x, .03, .27), .05)
        for i in range(6): g.beam('plankDark', T(x, A[i][1], A[i][0]), T(x, A[i + 1][1], A[i + 1][0]), .03)
    for z, y in A: g.beam('plank', T(-.42, y, z), T(.42, y, z), .035, .015)
    for i in range(4):
        for j in range(6): g.rod('sand', T(-.38 + i * .19, A[j][1] - .01, A[j][0]), T(-.19 + i * .19, A[j + 1][1] - .01, A[j + 1][0]), .006, seg=3, caps=False)


def pots():  # stack of lobster pots with marker floats
    g = Geo()
    for x, y, z, a in ((-.45, 0, 0, .05), (.46, 0, .05, -.1), (-.02, .46, 0, .12), (-.42, 0, .62, 1.4)): pot(g, (x, y, z), a)
    coil(g, (.5, 0, .7), .2)
    for m, x, z in (('orange', .85, .5), ('paper', .7, .95)): ball(g, m, (x, .14, z), .14); g.rod('plank', (x, .14, z), (x + .3, .3, z + .1), .016)
    return done(g, 'pots', ao_dist=.25)


def netrack():  # drying rack, 4 m along x, nets and floats
    g = Geo()
    for x in (-1.9, 0, 1.9): g.rod('plankDark', (x, 0, 0), (x, 2.15, 0), .06, seg=7); g.beam('plankDark', (x, 0, -.55), (x, 1.2, 0), .06); g.beam('plankDark', (x, 0, .55), (x, 1.2, 0), .06)
    g.rod('plankDark', (-2.05, 2.15, 0), (2.05, 2.1, 0), .05, seg=7)
    for s, m in ((-1, 'sand'), (1, 'olive')): net(g, lambda u, v: (s - .85 + 1.7 * u, 2.14 - v * (1.55 + .25 * math.sin(u * 9 + s)), .08 * s + .16 * v * math.sin(u * 13)), 9, 7, m)
    for i in range(10): ball(g, ('orange', 'paper', 'sea')[i % 3], (-1.8 + i * .4, .5 + .12 * (i % 2), .12), .08, 8)
    return done(g, 'netrack', ao_dist=.25)


def fish(g, c, ry, k=0, L=.34):
    M = xform(c, ry); p = lambda x: tuple(M @ Vector((x, 0, 0)))
    g.rod('galv' if k % 3 else 'sea', p(0), p(-L * .5), L * .14, seg=6, r1=.012); g.rod('galv', p(0), p(L * .4), L * .14, seg=6, r1=.02); g.beam('galv', p(-L * .48), p(-L * .64), .012, L * .26)


def fishbox():  # boxes of catch
    g = Geo(); r = R(19)
    for x, y, z, a, f in ((-.5, 0, 0, .05, 1), (.5, 0, .04, -.08, 0), (.46, .32, 0, .06, 1), (-.1, 0, .72, .5, 1)):
        M = xform((x, y, z), a); q = lambda c, s: cbox(g, 'plank', tuple(M @ Vector(c)), s, .006, ry=a); q((0, .03, 0), (.84, .03, .52))
        for s in (-1, 1): q((0, .1, s * .26), (.86, .11, .025)); q((0, .23, s * .26), (.86, .11, .025)); q((s * .42, .16, 0), (.03, .26, .52))
        for i in range(11 * f): fish(g, tuple(M @ Vector((r.uniform(-.22, .22), .2 + .04 * (i % 3), r.uniform(-.18, .18)))), r.uniform(0, 6), i)
    return done(g, 'fishbox', ao_dist=.2)


def anchor():  # old stock anchor half sunk, chain trailing
    g = Geo(); g.beam('rust', (0, .1, 0), (.35, 2.1, 0), .16); g.rod('plankDark', (.33, 1.85, -.85), (.33, 1.85, .85), .09, seg=8); ring(g, 'rust', (.39, 2.3, 0), .18, .035, n=16, seg=6, axis='z'); P = [(math.sin(a), .95 - math.cos(a), 0) for a in [-1.15 + i * .23 for i in range(11)]]
    for i in range(10): g.beam('rust', P[i], P[i + 1], .15, .15)
    for e, s in ((P[0], -1), (P[-1], 1)): g.beam('rust', e, (e[0] - s * .35, e[1] + .12, 0), .32, .05)
    for i in range(16): ring(g, 'rust', (.8 + i * .15, .04 + (.02 if i % 2 else 0), .25 * math.sin(i * .6)), .075, .02, n=8, seg=4, axis='y' if i % 2 else 'z')
    stone(g, (-.1, 0, .25), (.9, .5, .7), 3); return done(g, 'anchor', sharp=45)


def ribs():  # whale skeleton in the sand, 8 m along x, ribs up to 2.5 m
    g = Geo(); B = lambda c, s, k: g.rock('bone', c, s, k, sub=2, rough=.12, flat=False)
    for i in range(9):
        x = -2.8 + i * .7; h = 1.0 + 1.5 * math.sin(math.pi * (i + 1.2) / 11); B((x, .12, 0), (.5, .4, .46), i)
        for s in (-1, 1):
            if (i, s) in ((2, 1), (6, -1)): continue
            p = [(x + .3 * t * t, h * math.sin(t * 1.6), s * (.15 + 1.15 * math.sin(t * 2.9) * h / 2.5)) for t in [q / 8 for q in range(9)]]
            for j in range(8): g.rod('bone', p[j], p[j + 1], .15 - j * .015, seg=8, r1=.135 - j * .015)
    B((3.7, .3, 0), (1.5, .8, 1.1), 20); g.rod('bone', (4.1, .2, .3), (5.2, .12, .15), .14, seg=8, r1=.05); g.rod('bone', (4.1, .2, -.3), (5.0, .1, -.4), .14, seg=8, r1=.05); return done(g, 'ribs', sharp=50)


def drift():  # bleached driftwood tangle with kelp
    g = Geo(); r = R(23); g.rod('plank', (-1.6, .16, 0), (1.5, .3, .2), .2, seg=9, r1=.13)
    for i in range(9): x = r.uniform(-1.4, 1.3); a = r.uniform(0, 6); g.rod('plank', (x, .2, .05), (x + .7 * math.cos(a), r.uniform(.15, .9), .05 + .6 * math.sin(a)), .06, seg=6, r1=.015)
    for i in range(26): x, z, a = r.gauss(0, .8), r.gauss(.1, .4), r.uniform(0, 6); g.beam('algae', (x, .03 + i * .002, z), (x + .45 * math.cos(a), .02, z + .45 * math.sin(a)), .07, .014)
    return done(g, 'drift')


def capstan():  # boat-hauling capstan with bars and rope
    g = Geo(); cbox(g, 'plankDark', (0, .1, 0), (1.5, .2, 1.5), .03); g.lathe('plank', (0, 0), [(.36, .2), (.24, .4), (.2, .7), (.3, .95), (.36, 1.0), (.36, 1.16), (0, 1.18)], 14)
    for i in range(6): ring(g, 'sand', (0, .42 + i * .055, 0), .25, .03, n=16, seg=5)
    for k in range(4): a, b = S(k, 4); g.rod('plank', (a * .3, 1.08, b * .3), (a * 1.15, 1.08, b * 1.15), .04, seg=7)
    path(g, 'sand', [(.25, .5, 0), (.9, .1, .5), (1.5, .03, .9), (2.0, .03, .8)], .03, 6); return done(g, 'capstan')


# ---- Cannery ----
def retort():  # riveted steam cooker, door swung open
    g = Geo(); g.rod('rust', (-1.2, 1.0, 0), (.9, 1.0, 0), .72, seg=22); g.rod('void', (.9, 1.0, 0), (.906, 1.0, 0), .62, seg=20)
    for x in (-1.1, -.5, .1, .8): ring(g, 'iron', (x, 1.0, 0), .73, .035, n=24, seg=5, axis='x')
    for x in (-.8, -.2, .45):
        for k in range(14): a, b = S(k, 14); bolt(g, (x, 1.0 + .74 * a, .74 * b), 'y', .025, 'iron')
    for x in (-.85, .55): cbox(g, 'iron', (x, .22, 0), (.2, .44, 1.2), .02)
    M = xform((1.35, 1.0, 1.05), .85); g.rod('rust', (1.0, 1.0, .78), (1.4, 1.0, 1.05), .04); g.rod('rust', tuple(M @ Vector((0, 0, -.04))), tuple(M @ Vector((0, 0, .04))), .7, seg=20)
    path(g, 'iron', [(-.3, 1.7, 0), (-.3, 2.5, 0), (-.9, 2.5, 0), (-.9, 4.2, 0)], .07, 8); ring(g, 'red', (-.3, 2.1, .14), .15, .018, n=16, seg=5, axis='z'); g.rod('brass', (.3, 1.7, 0), (.3, 1.95, 0), .03); g.rod('brass', (.3, 2.03, -.03), (.3, 2.03, .03), .11, seg=14); g.rod('paper', (.3, 2.03, .03), (.3, 2.03, .034), .09, seg=14); return done(g, 'retort')


def tins():  # pallet of stacked tins, some spilled
    g = Geo(); r = R(27)
    for i in range(5): g.box('plank', (0, .12, -.42 + i * .21), (1.15, .025, .15))
    for x in (-.5, 0, .5): g.box('plankDark', (x, .055, 0), (.09, .1, .98))
    def tin(c, ax, m): q = lambda t: tuple(c[i] + ax[i] * t for i in range(3)); g.rod('galv', c, q(.12), .078, seg=8); g.rod(m, q(.015), q(.105), .0795, seg=8, caps=False)
    for y in range(5):
        for i in range(7):
            for j in range(5):
                if (i in (0, 6) or j in (0, 4) or y == 4) and not (y > 2 and i > 7 - y): tin((-.49 + i * .163, .135 + y * .122, -.33 + j * .163), (0, 1, 0), ('red', 'red', 'navy', 'sand')[(i + y) % 4])
    for i in range(9): a = r.uniform(0, 6); tin((r.uniform(.6, 1.0), .08, r.uniform(-.5, .6)), (math.cos(a), 0, math.sin(a)), 'red')
    return done(g, 'tins', ao_dist=.2, grime=.5)


def gut():  # gutting table with fish, knife, scales, offal tub
    g = Geo(); r = R(29); cbox(g, 'galv', (0, .9, 0), (2.3, .05, .85), .01); cbox(g, 'galv', (0, .25, 0), (2.1, .03, .7), .006)
    for s in (-1, 1): cbox(g, 'galv', (0, .95, s * .42), (2.3, .09, .02), .005)
    for x in (-1.05, 0, 1.05): cbox(g, 'iron', (x, .44, -.35), (.06, .88, .06), .008); cbox(g, 'iron', (x, .44, .35), (.06, .88, .06), .008)
    for i in range(12): fish(g, (r.uniform(-.95, .5), .97, r.uniform(-.28, .28)), r.uniform(-.5, .5), i)
    cbox(g, 'plank', (.2, .94, 0), (.5, .03, .36), .006); g.beam('steel', (.1, .97, .1), (.34, .97, .14), .03, .006); g.beam('plankDark', (.34, .97, .14), (.45, .97, .16), .03)
    cbox(g, 'green', (.85, 1.1, 0), (.26, .3, .24), .03); g.rod('paper', (.85, 1.16, .12), (.85, 1.16, .126), .1, seg=16); g.box('void', (.87, 1.18, .13), (.012, .09, .003), rz=-.5); g.lathe('galv', (.85, 0), [(.04, 1.25), (.05, 1.32), (.2, 1.36), (.22, 1.41), (.19, 1.37), (0, 1.35)], 16); g.lathe('drum', (-.7, 0), [(.2, .27), (.24, .6), (.22, .6), (.18, .3)], 14); return done(g, 'gut', ao_dist=.3)


def labels():  # stacked shipping crates with a tarp over the back
    g = Geo(); crate(g, (-.55, .4, 0), (.95, .8, .8), .04); crate(g, (.5, .4, .05), (.95, .8, .8), -.06); crate(g, (-.1, 1.2, 0), (.95, .8, .8), .1)
    g.box('navy', (-.06, 1.2, .425), (.4, .25, .02), ry=.1); g.box('paper', (-.06, 1.2, .44), (.3, .05, .004), ry=.1); cbox(g, 'tarp', (-.1, 1.63, -.05), (1.1, .03, .95), .01, ry=.1); cbox(g, 'tarp', (-.15, 1.2, -.48), (1.1, .9, .03), .01, rx=.06); return done(g, 'labels', ao_dist=.4)


# ---- Ice House ----
def ice():  # sawn ice blocks on a sledge, tongs, sawdust
    g = Geo()
    for s in (-1, 1): g.beam('plankDark', (-1.0, .06, s * .4), (1.1, .06, s * .4), .08, .12)
    for i in range(8): g.box('plank', (-.85 + i * .24, .14, 0), (.18, .03, 1.0))
    for x, y, z, a in ((-.5, .4, -.22, .03), (-.5, .4, .26, -.05), (.25, .4, -.22, .06), (.22, .4, .26, 0), (-.15, .88, 0, .2)): cbox(g, 'iceb', (x, y, z), (.68, .46, .44), .045, ry=a)
    g.rock('sand', (0, 0, 0), (2.8, .12, 1.7), 3, sub=2); path(g, 'iron', [(-.35, 1.13, .1), (-.2, 1.35, .05), (0, 1.45, 0), (.2, 1.35, -.05), (.1, 1.12, -.1)], .016, 6); path(g, 'sand', [(1.1, .1, .4), (1.6, .05, .2), (1.6, .05, -.2), (1.1, .1, -.4)], .025, 6); return done(g, 'ice', grime=.2, sharp=40)


def compr():  # ice-plant compressor: flywheel, twin cylinders, frosted pipes
    g = Geo(); cbox(g, 'concrete', (0, .14, 0), (2.4, .28, 1.3), .03); cbox(g, 'green', (-.2, .55, 0), (1.3, .55, .7), .05)
    for x in (-.55, .15):
        g.lathe('green', (x, 0), [(.24, .8), (.22, .9), (.22, 1.3), (.27, 1.34), (.27, 1.42), (0, 1.46)], 16)
        for i in range(5): ring(g, 'iron', (x, .95 + i * .075, 0), .23, .016, n=16, seg=4)
    ring(g, 'iron', (.95, .85, 0), .6, .07, n=28, seg=7, axis='x'); g.rod('steel', (.3, .85, 0), (1.05, .85, 0), .05)
    for k in range(6): a, b = S(k, 6); g.beam('iron', (.95, .85, 0), (.95, .85 + a * .58, b * .58), .05)
    path(g, 'paper', [(-.55, 1.45, 0), (-.55, 1.8, 0), (-1.0, 1.8, 0), (-1.0, .4, 0)], .06, 8); path(g, 'paper', [(.15, 1.45, 0), (.15, 1.95, 0), (-1.0, 1.95, -.3), (-1.0, .4, -.3)], .05, 8); return done(g, 'compr', ao_dist=.35)


def sled():  # hand truck of frozen sacks
    g = Geo(); g.rod('iron', (-.3, .22, -.45), (-.3, .22, .45), .025)
    for s in (-1, 1): g.beam('plankDark', (-.6, .3, s * .3), (1.0, .62, s * .3), .06); g.rod('rubber', (-.3, .22, s * .42), (-.3, .22, s * .48), .22, seg=14)
    for i in range(4): g.box('plank', (-.4 + i * .3, .37 + i * .06, 0), (.16, .03, .7), rz=.2)
    for i, c in enumerate(((-.1, .55, 0), (.35, .68, .05), (.1, .82, 0))): g.rock('sand', c, (.75, .34, .5), i, sub=2, rough=.12, flat=False)
    return done(g, 'sled')


# ---- Keeper's Cottage ----
def picket():  # 3 m of weathered fence
    g = Geo(); r = R(37)
    for y in (.3, .75): g.box('plank', (0, y, 0), (3.0, .07, .035))
    for i in range(15):
        if i != 9: h = .93 + r.uniform(-.05, .05); x = -1.4 + i * .2; g.slab('white', [(x - .045, 0), (x + .045, 0), (x + .045, h), (x, h + .1), (x - .045, h)], .02, .042)
    for x in (-1.45, 1.45): cbox(g, 'plankDark', (x, .55, -.03), (.09, 1.1, .09), .01)
    return done(g, 'picket', ao_dist=.2)


def garden():  # raised beds: cabbages, dead stalks, spade, scarecrow
    g = Geo(); r = R(39)
    for z in (-.6, .6):
        for s in (-1, 1): g.box('plankDark', (0, .13, z + s * .42), (2.4, .26, .05)); g.box('plankDark', (s * 1.2, .13, z), (.05, .26, .84))
        g.rock('sand', (0, .17, z), (2.4, .26, .86), 2, sub=2, rough=.1, flat=False)
        for i in range(6):
            x = -1 + i * .4
            if (i + (z > 0)) % 3:
                g.rock('green', (x, .38, z), (.17, .16, .17), i, sub=1)
                for k in range(4): a, b = S(k, 4); g.rock('olive', (x + a * .07, .34, z + b * .07), (.2, .14, .2), k + i, sub=1, rough=.2)
            else:
                for k in range(4): g.rod('sand', (x, .25, z), (x + r.uniform(-.15, .15), r.uniform(.6, .9), z + r.uniform(-.15, .15)), .008, seg=4)
    g.rod('plank', (1.0, .2, 0), (1.1, 1.2, .05), .018); g.box('iron', (.98, .2, 0), (.2, .3, .02)); g.rod('plankDark', (-.9, 0, 0), (-.9, 1.9, 0), .035); g.rod('plankDark', (-.9, 1.4, -.65), (-.9, 1.45, .65), .028); cbox(g, 'navy', (-.9, 1.12, 0), (.24, .76, .42), .05)
    for s in (-1, 1): g.beam('navy', (-.9, 1.42, s * .1), (-.9, 1.4, s * .6), .16, .14)
    g.rock('sand', (-.9, 1.72, 0), (.28, .32, .28), 5, sub=2, rough=.08, flat=False); g.lathe('coal', (-.9, 0), [(.28, 1.83), (.28, 1.85), (.14, 1.87), (.12, 2.02), (0, 2.04)], 12); return done(g, 'garden', ao_dist=.3)


def graves():  # the keepers before him: three stones, a driftwood cross, a spade
    g = Geo(); r = R(41)
    for i, x in enumerate((-1.3, -.2, .9)):
        a = r.uniform(-.1, .1); g.slab('stone', [(x - .28, 0), (x + .28, 0), (x + .28 + a, .75), (x + .16 + a, .95), (x - .14 + a, .97), (x - .28 + a, .75)], -.07, .07); g.rock('sand', (x, .03, .75), (.7, .28, 1.3), i, sub=2, rough=.1, flat=False)
        for k in range(4): g.box('coal', (x + a * .8, .7 - k * .13, .073), (.3 - k * .05, .025, .004))
    g.beam('plank', (1.85, 0, 0), (1.95, 1.2, 0), .1, .08); g.beam('plank', (1.6, .88, .06), (2.25, .82, .06), .09, .06); ring(g, 'sand', (1.92, .85, .1), .1, .02, n=10, seg=4, axis='z'); g.rock('sand', (1.9, .03, .75), (.7, .34, 1.3), 8, sub=2, rough=.1, flat=False); g.rod('plankDark', (2.4, 0, .9), (2.25, 1.15, .75), .02); g.box('iron', (2.41, .1, .91), (.2, .28, .02)); return done(g, 'graves', ao_dist=.3)


def well():
    g = Geo(); r = R(43)
    for j in range(3):
        for k in range(12): a, b = S(k + j * .5, 12); stone(g, (a * .68, .16 + j * .27, b * .68), (.4, .3, .36), r.randrange(999), 1, .14)
    g.lathe('void', (0, 0), [(.56, .62), (0, .6)], 14); g.rod('plank', (-.9, 1.5, 0), (.98, 1.5, 0), .07, seg=10); path(g, 'iron', [(.95, 1.5, 0), (1.08, 1.5, 0), (1.08, 1.25, 0), (1.25, 1.25, 0)], .016, 5); g.rod('sand', (0, 1.5, .07), (0, .95, .07), .014); g.lathe('plank', (0, .07), [(.12, .68), (.15, .95), (.13, .95), (.1, .7)], 12)
    for s in (-1, 1): cbox(g, 'plankDark', (s * .8, 1.1, 0), (.11, 2.2, .11), .012); g.box('plankDark', (0, 2.28, s * .36), (2.0, .04, .85), rx=s * .6)
    return done(g, 'well')


def wash():  # washing line, 4 m
    g = Geo(); p = lambda t: (-1.95 + 3.9 * t, 2.1 - .28 * math.sin(math.pi * t), 0); N = 6
    for s in (-1, 1): g.rod('plankDark', (s * 2, 0, 0), (s * 1.95, 2.2, 0), .05, seg=7); g.beam('plankDark', (s * 1.95, 2.1, -.4), (s * 1.95, 2.1, .4), .06)
    for i in range(10): g.beam('sand', p(i / 10), p((i + 1) / 10), .012)
    for m, t, w, h in (('paper', .12, .75, 1.1), ('navy', .36, .5, .75), ('wine', .52, .42, .7), ('paper', .72, .85, 1.0), ('umber', .9, .3, .6)):
        x, y, _ = p(t); A, B = (g.verts([(x - w / 2 + w * i / N, y - h * j, .1 * j * math.sin(i * 1.7 + x * 3) + o) for i in range(N + 1) for j in (0, .5, 1)], I4) for o in (.006, -.006))
        for i in range(N):
            for j in range(2): a = i * 3 + j; f = (a, a + 1, a + 4, a + 3); g.face(tuple(A + v for v in f), m); g.face(tuple(B + v for v in f[::-1]), m)
    return done(g, 'wash', ao_dist=.2, grime=.3)


def logs():  # woodpile under a little roof, axe in the block
    g = Geo(); r = R(47); g.box('tin', (0, 1.55, 0), (2.5, .03, 1.1), rx=.12)
    for s in (-1, 1): cbox(g, 'plankDark', (s * 1.05, .75, -.3), (.09, 1.5, .09), .01); cbox(g, 'plankDark', (s * 1.05, .75, .3), (.09, 1.5, .09), .01)
    for j in range(7):
        for i in range(11): x, y, o = -.9 + i * .165 + (j % 2) * .08, .1 + j * .148, r.uniform(-.04, .04); g.rod('plank' if (i + j) % 3 else 'plankDark', (x, y, -.36 + o), (x, y, .36 + o), .08, seg=7)
    g.rod('plankDark', (1.6, 0, .3), (1.6, .45, .3), .26, seg=12); g.beam('plank', (1.6, .5, .3), (2.0, .95, .4), .035); cbox(g, 'steel', (1.6, .5, .3), (.06, .16, .22), .01, rz=.4); return done(g, 'logs', ao_dist=.25)


# ---- Tidal Caves ----
def arch(k):  # natural rock arch you walk under: legs at x +-4, about 3.6 m clear in the middle
    g = Geo(); r = R(90 + k); H = 5.0 + k * .5
    for i in range(13): a = math.pi * i / 12; t = abs(i - 6) / 6; stone(g, (4.1 * math.cos(a), H * abs(math.sin(a)) ** .8, r.uniform(-.25, .25)), (2.0 + t * .7, 1.5 + t * 1.2, 2.2 + t * .9), r.randrange(999), 3, .34)
    for i in range(8): stone(g, ((1 if i % 2 else -1) * r.uniform(3.4, 5.0), .1, r.uniform(-1.3, 1.3)), (r.uniform(.6, 1.2), r.uniform(.4, .9), r.uniform(.6, 1.1)), r.randrange(999), 2)
    for i in range(18):
        a = r.uniform(.5, 2.6); x, y, z = 3.7 * math.cos(a), (H - .8) * math.sin(a) ** .8, r.uniform(-.8, .8)
        if i % 2: g.rod('stone', (x, y + .2, z), (x, y - r.uniform(.2, .6), z), .09, seg=6, r1=.01)
        else: g.beam('algae', (x, y + .2, z), (x, y - r.uniform(.4, 1.0), z), .08, .012)
    return done(g, 'arch%d' % k, sharp=55, ao_dist=1.2)


def outcrop():  # low weathered rocks with weed, limpets and grass, 3 m across
    g = Geo(); r = R(58)
    for i in range(9): stone(g, (r.gauss(0, .7), r.uniform(0, .25), r.gauss(0, .5)), (r.uniform(.7, 1.6), r.uniform(.5, 1.3), r.uniform(.7, 1.3)), r.randrange(999), 2, .34)
    for i in range(14): x, z, a = r.gauss(0, 1), r.gauss(0, .8), r.uniform(0, 6); g.beam('algae', (x, .03, z), (x + .4 * math.cos(a), .02, z + .4 * math.sin(a)), .07, .014)
    return done(g, 'outcrop', sharp=55, ao_dist=.8)


def spikes():  # stalagmites and pale sea growths
    g = Geo(); r = R(51)
    for i in range(9): x, z = r.gauss(0, .5), r.gauss(0, .4); h = r.uniform(.5, 1.7); g.rod('stone', (x, -.05, z), (x + r.uniform(-.08, .08), h, z), .12 + h * .12, seg=9, r1=.02)
    for i in range(5): stone(g, (r.gauss(0, .6), 0, r.gauss(0, .5)), (.7, .35, .6), i)
    for i in range(8): g.lathe('sea', (r.gauss(0, .7), r.gauss(.3, .5)), [(.03, 0), (.025, .14), (.11, .17), (.07, .24), (0, .26)], 9)
    return done(g, 'spikes', sharp=50)


def pool():  # rock pool rim with urchins and weed, still water inside
    g = Geo(); r = R(53); g.lathe('pool', (0, 0), [(1.05, .1), (0, .1)], 18)
    for k in range(13): a, b = S(k, 13); stone(g, (a * 1.1 * r.uniform(.9, 1.1), .03, b * .8 * r.uniform(.9, 1.1)), (.6, .34, .5), r.randrange(999), 2)
    for i in range(5):
        x, z = r.uniform(-.7, .7), r.uniform(-.5, .5)
        for k in range(9): a, b = S(k, 9); g.rod('wine', (x, .11, z), (x + a * .1, .13 + r.uniform(.02, .1), z + b * .1), .008, seg=4, r1=.001)
    for i in range(8): x, z = r.uniform(-.8, .6), r.uniform(-.5, .5); g.beam('algae', (x, .12, z), (x + .3, .14, z + .1), .05, .01)
    return done(g, 'pool', sharp=50)


def chest():  # smugglers' cache: chest of coins, kegs, lantern
    g = Geo(); r = R(55); cbox(g, 'plankDark', (0, .25, 0), (.95, .5, .55), .02); cbox(g, 'plankDark', (0, .74, -.36), (.95, .5, .14), .05, rx=-.35)
    for x in (-.36, .36): cbox(g, 'brass', (x, .25, 0), (.06, .52, .57), .006); cbox(g, 'brass', (x, .74, -.355), (.06, .52, .16), .006, rx=-.35)
    for i in range(34): x, z = r.uniform(-.38, .38), r.uniform(-.2, .2); g.rod('brass', (x, .5, z), (x, .512 + r.uniform(0, .02), z), .035, seg=8)
    for x, z in ((.95, .1), (1.4, -.2)):
        g.lathe('plank', (x, z), [(.2, 0), (.25, .2), (.25, .36), (.2, .56), (0, .56)], 14)
        for y in (.1, .46): ring(g, 'iron', (x, y, z), .225, .014, n=16, seg=4)
    cbox(g, 'iron', (.95, .58, .1), (.16, .03, .16), .006); g.box('amber', (.95, .68, .1), (.09, .16, .09)); cbox(g, 'iron', (.95, .78, .1), (.14, .03, .14), .006); return done(g, 'chest', ao_dist=.25)


# ---- Lighthouse ----
def mast():  # signal mast with yard and flags, 8 m
    g = Geo(); g.rod('white', (0, 0, 0), (0, 8, 0), .11, seg=12, r1=.05); cbox(g, 'concrete', (0, .2, 0), (.8, .4, .8), .04); g.rod('white', (-1.7, 6.2, 0), (1.7, 6.2, 0), .045, seg=8); ball(g, 'brass', (0, 8.05, 0), .1)
    for s in (-1, 1): g.beam('iron', (s * 1.6, 6.2, 0), (s * .15, .9, 0), .012); g.beam('iron', (0, 7.4, 0), (s * 1.65, 6.2, 0), .01)
    for i, (m, q) in enumerate((('red', 'paper'), ('navy', 'sand'), ('paper', 'navy'), ('red', 'sand'))): x = (-1 if i < 2 else 1) * (1.2 - (i % 2) * .25) + .2; y = 5.5 - (i % 2) * .9; g.box(m, (x, y, 0), (.72, .6, .012), ry=.2); g.box(q, (x, y, 0), (.3, .26, .036), ry=.2)
    return done(g, 'mast', ao_dist=.3)


def horn():  # fog signal: compressed-air tanks and a red trumpet
    g = Geo(); cbox(g, 'concrete', (0, .12, 0), (2.2, .24, 1.6), .03)
    for s in (-1, 1): g.rod('galv', (-.9, .72, s * .42), (.5, .72, s * .42), .36, seg=18); ring(g, 'iron', (-.6, .72, s * .42), .37, .02, n=18, seg=4, axis='x'); ring(g, 'iron', (.2, .72, s * .42), .37, .02, n=18, seg=4, axis='x')
    path(g, 'brass', [(-.2, 1.05, -.42), (-.2, 1.35, -.2), (-.2, 1.5, 0)], .05, 8); g.rod('red', (-.5, 1.6, 0), (.5, 1.7, 0), .08, seg=14, r1=.14); g.rod('red', (.5, 1.7, 0), (1.2, 1.8, 0), .14, seg=18, r1=.46); g.rod('void', (1.17, 1.796, 0), (1.19, 1.799, 0), .43, seg=18); g.beam('iron', (.6, .24, 0), (.6, 1.6, 0), .07); g.beam('iron', (-.3, .9, 0), (-.3, 1.55, 0), .07); return done(g, 'horn', ao_dist=.35)


def oil():  # lamp-oil drums, funnel and cans
    g = Geo()
    for m, x, z in (('drum', -.5, 0), ('red', .15, .1), ('drum', -.15, .62)):
        g.rod(m, (x, .02, z), (x, .9, z), .29, seg=16); g.rod('iron', (x + .15, .9, z), (x + .15, .92, z), .035)
        for y in (.03, .32, .61, .89): ring(g, 'iron', (x, y, z), .292, .014, n=16, seg=4)
    g.lathe('brass', (.15, .1), [(.03, .92), (.03, 1.0), (.15, 1.14), (.14, 1.14)], 12)
    for i in range(3): g.lathe('galv', (.75 + i * .02, -.1 + i * .3), [(.1, 0), (.1, .24), (.03, .33), (.03, .38)], 10)
    return done(g, 'oil', ao_dist=.25)


def lens():  # spare lamp lens in a brass cage on a crate cradle
    g = Geo(); cbox(g, 'plank', (0, .34, 0), (1.2, .06, 1.1), .01); cbox(g, 'sand', (.1, .4, .45), (.5, .1, .2), .03)
    for s in (-1, 1): cbox(g, 'plank', (s * .5, .18, 0), (.1, .36, 1.1), .01)
    for y, q in ((.45, .3), (.62, .42), (.82, .5), (1.05, .53), (1.28, .5), (1.48, .42), (1.65, .3)): ring(g, 'brass', (0, y, 0), q, .018, n=22, seg=5); g.lathe('glass', (0, 0), [(q * .97, y - .07), (q * 1.02, y), (q * .97, y + .07)], 18)
    for k in range(8): a, b = S(k, 8); path(g, 'brass', [(a * .3, .4, b * .3), (a * .5, .82, b * .5), (a * .53, 1.05, b * .53), (a * .5, 1.28, b * .5), (a * .3, 1.7, b * .3)], .014, 5)
    return done(g, 'lens', ao_dist=.2)


def signal():  # caged signal lantern round the game's glowing core (r 0.6, y 0.6-3.0)
    g = Geo()
    for k in range(11): a, b = S(k, 11); stone(g, (a * 1.2, .12, b * 1.2), (.85, .5, .7), k, 2, .14)
    g.lathe('stone', (0, 0), [(1.25, 0), (1.15, .4), (.95, .45), (.95, .58), (0, .6)], 16); g.lathe('iron', (0, 0), [(.85, .58), (.85, .68), (.7, .7)], 18); g.lathe('iron', (0, 0), [(.7, 3.02), (.95, 3.0), (.9, 3.12), (.45, 3.5), (.15, 3.62), (.12, 3.85), (0, 3.9)], 18)
    for k in range(8): a, b = S(k, 8); c, d = S(k + 1, 8); g.beam('iron', (a * .76, .66, b * .76), (a * .76, 3.02, b * .76), .05); g.beam('brass', (a * .76, 1.8, b * .76), (c * .76, 1.8, d * .76), .03)
    ball(g, 'brass', (0, 3.95, 0), .1); ring(g, 'brass', (0, 1.1, 0), .78, .016, n=24, seg=4); ring(g, 'brass', (0, 2.5, 0), .78, .016, n=24, seg=4); return done(g, 'signal')


# ---- everywhere ----
def lantern():  # driftwood post with a lit storm lantern on an arm along +x
    g = Geo(); g.rod('plankDark', (0, -.1, 0), (.03, 2.2, 0), .075, seg=8, r1=.055); g.beam('plankDark', (0, 2.0, 0), (.48, 2.08, 0), .05); g.beam('plankDark', (.02, 1.65, 0), (.32, 2.03, 0), .035); g.rod('iron', (.4, 2.05, 0), (.4, 1.82, 0), .008, seg=4); cbox(g, 'iron', (.4, 1.8, 0), (.17, .04, .17), .008); g.box('work', (.4, 1.67, 0), (.09, .18, .09)); cbox(g, 'iron', (.4, 1.55, 0), (.17, .04, .17), .008)
    for a in (-1, 1):
        for b in (-1, 1): g.rod('iron', (.4 + a * .07, 1.55, b * .07), (.4 + a * .07, 1.8, b * .07), .006, seg=4)
    ring(g, 'sand', (.01, 1.1, 0), .075, .018, n=10, seg=4); ring(g, 'sand', (.01, 1.14, 0), .075, .018, n=10, seg=4); stone(g, (0, 0, 0), (.5, .3, .5), 2); return done(g, 'lantern', ao_dist=.2)


def walk():  # boardwalk, 4 m along x, flat enough to walk over
    g = Geo(); r = R(61)
    for z in (-.5, .5): g.box('plankDark', (0, .012, z), (4.0, .02, .1))
    for i in range(17):
        if i not in (6, 13): g.box('plank' if r.random() < .7 else 'plankDark', (-1.9 + i * .238, .034, r.uniform(-.04, .04)), (.2, .024, 1.4 + r.uniform(-.1, .1)), ry=r.uniform(-.03, .03))
    return done(g, 'walk', ground=False, ao_dist=.08)


def tuft(k):  # marram grass clump
    g = Geo(); r = R(70 + k)
    for i in range(34):
        a = r.uniform(0, 6.3); h = r.uniform(.3, .75); l = h * r.uniform(.2, .6); d = Vector((math.cos(a), 0, math.sin(a))); n = Vector((-d.z, 0, d.x)) * .012; b = Vector((r.gauss(0, .22), 0, r.gauss(0, .14))); m = b + d * l * .35 + Vector((0, h * .65, 0)); t = b + d * l + Vector((0, h, 0)); Q = [b - n, b + n, m + n, m - n, t]
        o = g.verts([tuple(v) for v in Q] + [tuple(v + d * .004) for v in Q], I4); c = 'sand' if r.random() < .6 else 'olive'
        for f in ((0, 1, 2, 3), (3, 2, 4), (8, 7, 6, 5), (9, 7, 8)): g.face(tuple(o + v for v in f), c)
    return done(g, 'tuft%d' % k, ground=False, ao_dist=.1, grime=0, sharp=80)


def bits(k):  # shells and pebbles / kelp / rope, a float and broken slats
    g = Geo(); r = R(66 + k); U = r.uniform
    if k == 0:
        for i in range(20): g.rock('stone' if i % 3 else 'paper', (r.gauss(0, .4), .02, r.gauss(0, .25)), (U(.06, .2), U(.04, .1), U(.05, .16)), i, sub=1)
    if k == 1:
        for i in range(20): x, z, a = r.gauss(0, .4), r.gauss(0, .2), U(0, 6); g.beam('algae', (x, .012 + i * .001, z), (x + .4 * math.cos(a), .012, z + .4 * math.sin(a)), U(.03, .09), .01)
    if k == 2:
        coil(g, (-.2, 0, 0), .17, 3); ball(g, 'orange', (.25, .09, .1), .09)
        for i in range(5): g.box('plank', (U(-.5, .6), .02 + i * .006, U(-.3, .3)), (U(.3, .7), .02, .08), ry=U(0, 3))
    return done(g, 'bits%d' % k, ground=False, ao_dist=.12, grime=0)


JOBS = {f.__name__: f for f in (pier, window, slip, dory, upboat, pots, netrack, fishbox, anchor, ribs, drift, capstan, retort, tins, gut, labels, ice, compr, sled, picket, garden, graves, well, wash, logs, outcrop, spikes, pool, chest, mast, horn, oil, lens, signal, lantern, walk)}
for w in (6, 5, 4): JOBS['door%d' % w] = lambda w=w: door(w, 'door%d' % w); JOBS['rail%d' % w] = lambda w=w: rail(w, 'rail%d' % w)
for k in range(4): JOBS['bay%d' % k] = lambda k=k: bay(k)
for k in range(2): JOBS['arch%d' % k] = lambda k=k: arch(k); JOBS['tuft%d' % k] = lambda k=k: tuft(k)
for k in range(3): JOBS['bits%d' % k] = lambda k=k: bits(k)
os.makedirs(OUT, exist_ok=True)
for n in (NAMES or list(JOBS)):
    reset(); export('sk_' + n, JOBS[n]())
