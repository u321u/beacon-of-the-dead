# Ashfall Depot, second pass: railway doors, window sheds, wall trim, the derelict engine and yard clutter (all modelled here).
#   blender -b --factory-startup --python tools/blender/build_depot_kit.py -- <out_dir> [names...]
# Uses the shapes of build_terminal_kit.py. Files are hb_dk_*.glb; material names are HM entries in src/maps/terminal.js.
import os
_kit = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_terminal_kit.py')
_src = open(_kit, encoding='utf-8').read().split('\nJOBS = {')[0]
exec(compile(_src, _kit, 'exec'))
TILE.update({'brick': 3, 'iron': 1.5, 'coal': 1, 'tin': 2.5})
R = random.Random


def done(g, n, **k): return [g.build('dk_' + n, **{'maxlen': 0, 'ao_dist': .6, 'grime': .6, **k})]


def wheel(g, c, r, w=.1, spokes=10, mat='iron'):  # spoked railway wheel, axle along z
    x, y, z = c; ring(g, mat, c, r - .05, .05, n=24, seg=6, axis='z'); g.rod(mat, (x, y, z - w * .7), (x, y, z + w * .7), r * .18, seg=12)
    for k in range(spokes): a = 2 * math.pi * k / spokes; g.beam(mat, (x + r * .15 * math.cos(a), y + r * .15 * math.sin(a), z), (x + (r - .06) * math.cos(a), y + (r - .06) * math.sin(a), z), .045, .04)


def door(w, n):  # sliding freight door, w x 3.25, centred on x, thickness along z
    g = Geo(); r = R(int(w * 10)); N = round(w / .24); p = w / N
    for k in range(N): g.box('plank' if r.random() < .75 else 'plankDark', (-w / 2 + p * (k + .5), 1.66, r.uniform(-.006, .006)), (p - .014, 3.16 - r.uniform(0, .05), .07))
    bays = 2 if w > 5 else 1
    for s in (-1, 1):
        for y in (.3, 1.66, 3.05): cbox(g, 'plankDark', (0, y, s * .06), (w - .02, .2, .06), .012)
        for b in range(bays + 1): cbox(g, 'plankDark', (-w / 2 + .1 + b * (w - .2) / bays, 1.66, s * .062), (.2, 2.9, .06), .012)
        for b in range(bays):
            x0 = -w / 2 + .2 + b * (w - .2) / bays; x1 = x0 + (w - .2) / bays - .2
            for y0, y1 in ((.4, 1.56), (2.95, 1.76)): g.beam('plankDark', (x0, y0, s * .058), (x1, y1, s * .058), .05, .16)
        for y in (.3, 3.05):
            g.box('iron', (0, y, s * .094), (w, .07, .012))
            for k in range(int(w / .4)): bolt(g, (-w / 2 + .2 + k * .4, y, s * .1), 'z' if s > 0 else '-z', .02, 'iron')
        cbox(g, 'iron', (-w / 2 + .35, 1.35, s * .13), (.05, .42, .05), .012)
    for s in (-1, 1): x = s * (w / 2 - .5); g.box('iron', (x, 3.3, 0), (.12, .4, .03)); g.rod('iron', (x, 3.46, -.05), (x, 3.46, .05), .11, seg=14)
    return done(g, n, ao_dist=.4)


def rail(w, n):  # fixed hardware: overhead track (runs to +x), jamb posts, floor guide
    g = Geo(); g.box('iron', (w / 2, 3.33, 0), (2 * w + .3, .05, .07)); cbox(g, 'iron', (w / 2, 3.62, 0), (2 * w + .3, .05, .16), .01)
    for k in range(int(2 * w / 1.5) + 1): x = -w / 2 + k * 1.5; g.box('iron', (x, 3.5, -.1), (.06, .3, .03)); bolt(g, (x, 3.56, -.08), 'z', .02, 'iron')
    for s in (-1, 1): cbox(g, 'plankDark', (s * (w / 2 + .08), 1.65, -.34), (.18, 3.3, .58), .02); cbox(g, 'concrete', (s * (w / 2 + .1), .2, -.34), (.3, .4, .68), .03)
    g.box('iron', (0, .012, -.34), (w, .024, .5)); cbox(g, 'iron', (1.5 * w + .12, 3.45, 0), (.08, .25, .14), .01)
    return done(g, n)


def window():  # brick fuel shed against the perimeter wall; opening 1.5 x 1.95 in its front (z 0), body runs back to z -2.6
    g = Geo(); W, H = 2.7, 2.75; r = R(3)
    for s in (-1, 1): g.box('brick', (s * 1.06, H / 2, -.14), (.58, H, .3)); g.box('brick', (s * (W / 2 - .12), H / 2, -1.45), (.24, H, 2.4)); cbox(g, 'concrete', (s * 1.06, .14, -.1), (.64, .28, .34), .03)
    g.box('brick', (0, 2.5, -.14), (1.56, .5, .3)); g.box('void', (0, 1.1, -.6), (2.2, 2.2, .04)); cbox(g, 'concrete', (0, .08, .0), (1.7, .16, .4), .03)
    for k in range(9): a = math.pi * (.2 + .6 * k / 8); g.box('brick', (.98 * math.cos(a), 1.52 + .78 * math.sin(a) - .02, .03), (.17, .3, .08), rz=a - math.pi / 2)
    for s in (-1, 1): cbox(g, 'plankDark', (s * .79, 1.05, .03), (.13, 2.0, .14), .012); [bolt(g, (s * .79, y, .1), 'z', .016, 'iron') for y in (.3, 1.0, 1.8)]
    cbox(g, 'plankDark', (0, 2.08, .03), (1.76, .15, .15), .012)
    n = 14
    for k in range(n): g.box('tin' if k % 4 else 'rust', (-1.5 + 3.0 * (k + .5) / n, 2.98 + (.012 if k % 2 else 0), -1.25), (3.0 / n + .01, .03, 2.95 + r.uniform(-.08, .08)), rx=-.14)
    cbox(g, 'plankDark', (0, 2.78, .06), (3.0, .16, .1), .012); [g.box('plankDark', (s * 1.42, 2.9, -1.25), (.08, .16, 2.8), rx=-.14) for s in (-1, 1)]
    for k in range(26): cbox(g, 'brick' if k % 3 else 'coal', (r.choice((-1, 1)) * r.uniform(.85, 1.6), .04, r.uniform(.08, .6)), (.2, .07, .1), .012, ry=r.uniform(0, 3))
    cbox(g, 'iron', (1.12, 1.9, .05), (.2, .28, .06), .01); g.rod('iron', (1.12, 2.05, .05), (1.12, 2.1, .3), .015); cbox(g, 'iron', (1.12, 1.96, .3), (.14, .04, .14), .01); g.box('amber', (1.12, 1.87, .3), (.08, .13, .08))
    return done(g, 'window', maxlen=1.2, ao_dist=1.0, grime=1.0, extra=wear(21, .8, top=2.7, bot=.3, freq=2))


def pier():  # partition wall trim: a brick pier through the 0.5 m wall, plinth and cap; wall height 3.9
    g = Geo(); g.box('brick', (0, 1.98, 0), (.6, 3.96, .82)); cbox(g, 'concrete', (0, .22, 0), (.72, .44, .94), .04); cbox(g, 'concrete', (0, 4.04, 0), (.78, .16, 1.0), .03); g.lathe('concrete', (0, 0), [(.46, 4.12), (.12, 4.34), (0, 4.36)], 4, phase=math.pi / 4, uv='box')
    for s in (-1, 1): g.rod('iron', (0, 2.9, s * .41), (0, 2.9, s * .45), .17, seg=12); g.rod('iron', (0, 2.9, s * .45), (0, 2.9, s * .48), .05, seg=6)
    return done(g, 'pier', maxlen=1.2, grime=1.0, extra=wear(4, .7, top=4, bot=.4, freq=2))


def bay(k):  # 3 m of wall dressing on both faces (z +-0.25): plinth course, coping, then a variant
    g = Geo(); cbox(g, 'concrete', (0, 3.99, 0), (3.0, .16, .74), .025); r = R(60 + k)
    for s in (-1, 1):
        g.box('concrete', (0, .17, s * .29), (3.0, .34, .1)); g.box('brick', (0, 3.72, s * .28), (3.0, .12, .07))
        for i in range(12): g.box('brick', (-1.38 + i * .25, 3.6, s * .28), (.12, .12, .07))
    if k == 1:
        for s in (-1, 1): g.rod('rust', (-1.5, 2.75, s * .4), (1.5, 2.75, s * .4), .07, seg=10); g.rod('iron', (-1.5, 2.5, s * .36), (1.5, 2.5, s * .36), .035, seg=8); [cbox(g, 'iron', (x, 2.64, s * .32), (.06, .4, .16), .01) for x in (-.9, .9)]; g.rod('iron', (.1, 2.75, s * .4), (.2, 2.75, s * .4), .12, seg=10)
        path(g, 'rust', [(.5, 2.75, .4), (.5, .5, .4)], .05, 8); ring(g, 'red', (.5, 1.4, .52), .13, .018, n=14, seg=5, axis='z'); g.rod('iron', (.5, 1.4, .4), (.5, 1.4, .54), .03)
    if k == 2:
        for s in (-1, 1):
            cbox(g, 'plankDark', (0, 1.8, s * .3), (1.5, 1.0, .06), .01); z = s * .335
            for i in range(7): g.box('paper' if i % 3 else 'sand', (r.uniform(-.55, .55), r.uniform(1.5, 2.1), z + s * i * .0012), (r.uniform(.16, .3), r.uniform(.2, .34), .003), rz=r.uniform(-.12, .12))
            g.beam('plankDark', (-.8, 2.36, s * .4), (.8, 2.36, s * .4), .22, .03)
    if k == 3:
        for s in (-1, 1):
            g.beam('plankDark', (-.6, .05, s * 1.0), (-.6, 2.9, s * .3), .2, .2); cbox(g, 'plankDark', (-.6, 2.0, s * .3), (.26, 2.2, .07), .01)
            for i in range(3): x = .25 + i * .28; g.rod('plank', (x, .05, s * .62), (x + .04, 1.25, s * .34), .018, seg=6); [g.box('iron', (x, .16, s * .6), (.2, .26, .015), rx=-s * .25) if i % 2 else path(g, 'iron', [(x - .24, 1.14, s * .36), (x + .04, 1.24, s * .34), (x + .3, 1.14, s * .36)], .022)]
            g.box('plankDark', (.55, 1.05, s * .36), (1.0, .07, .08))
    return done(g, 'bay%d' % k, maxlen=1.5, grime=1.0, extra=wear(30 + k, .6, top=3.9, bot=.3, freq=2))


def loco():  # derelict 0-6-0 tank engine, 9.4 m along x, smokebox toward +x, rails at y 0.15
    g = Geo(); y0 = .15; bx = lambda a, b: ((a + b) / 2, b - a)
    for s in (-1, 1):
        for x in (-1.7, .1, 1.9): wheel(g, (x, y0 + .58, s * .76), .58, .12, 12, 'iron'); g.rod('steel', (x + .2, y0 + .42, s * .86), (x + .2, y0 + .42, s * .98), .07, seg=10)
        g.box('steel', (.3, y0 + .42, s * .95), (3.9, .11, .05)); g.rod('iron', (3.1, y0 + .6, s * .95), (4.1, y0 + .6, s * .95), .27, seg=16); g.rod('steel', (2.1, y0 + .45, s * .99), (3.2, y0 + .6, s * .99), .035, seg=8); cbox(g, 'iron', (3.6, y0 + .98, s * .95), (.8, .3, .4), .03)
        g.box('rust', (0, 1.0, s * .66), (8.6, .42, .05)); g.box('iron', (0, 1.28, s * 1.12), (8.9, .06, .62)); g.box('iron', (0, 1.18, s * 1.41), (8.9, .18, .03))
        cbox(g, 'olive', (.35, 1.98, s * 1.08), (3.9, 1.3, .56), .05)
        for x in [-1.5 + k * .28 for k in range(14)]: bolt(g, (x, 2.55, s * 1.365), 'z' if s > 0 else '-z', .016, 'olive'); bolt(g, (x, 1.42, s * 1.365), 'z' if s > 0 else '-z', .016, 'olive')
        g.box('brass', (.35, 2.02, s * 1.37), (.95, .2, .012)); g.box('iron', (.35, 2.02, s * 1.378), (.85, .12, .008)); path(g, 'steel', [(1.9, 2.95, s * .82), (4.2, 2.8, s * .82)], .02)
        for x in (-.9, 2.5): g.box('iron', (x, .72, s * 1.3), (.5, .03, .24)); g.box('iron', (x, .95, s * 1.4), (.46, .4, .02))
        g.rod('iron', (4.72, 1.08, s * .82), (5.0, 1.08, s * .82), .1, seg=10); g.rod('iron', (4.98, 1.08, s * .82), (5.03, 1.08, s * .82), .22, seg=14); g.rod('iron', (-4.75, 1.08, s * .82), (-5.0, 1.08, s * .82), .1, seg=10); g.rod('iron', (-4.98, 1.08, s * .82), (-5.03, 1.08, s * .82), .22, seg=14)
        # cab sides with window and door cut
        g.box('olive', (-2.35, 1.95, s * 1.3), (1.1, 1.3, .04)); g.box('olive', (-2.8, 2.95, s * 1.3), (.2, .9, .04)); g.box('olive', (-1.88, 2.95, s * 1.3), (.16, .9, .04)); g.box('olive', (-2.5, 3.42, s * 1.3), (2.3, .12, .04)); path(g, 'brass', [(-2.98, 1.4, s * 1.36), (-2.98, 2.7, s * 1.36)], .018)
        g.box('olive', (-4.05, 1.9, s * 1.3), (1.2, 1.2, .04)); g.box('olive', (-3.62, 2.95, s * 1.3), (.1, .9, .04)); [g.box('plank', (x, 1.02, s * 1.5), (.4, .03, .2)) for x in (-3.25,)]
    for x in (4.68, -4.68): cbox(g, 'red', (x, 1.08, 0), (.14, .5, 2.7), .02)
    path(g, 'iron', [(4.78, 1.0, 0), (4.95, .85, 0), (4.9, .6, 0), (4.95, .45, 0)], .035)
    g.rod('iron', (-1.8, 2.3, 0), (3.1, 2.3, 0), .72, seg=28); g.rod('rust', (3.1, 2.3, 0), (4.35, 2.3, 0), .77, seg=28); g.rod('iron', (4.35, 2.3, 0), (4.41, 2.3, 0), .62, seg=24)
    for x in (-1.2, -.1, 1.0, 2.1, 3.08): g.rod('brass' if x == 3.08 else 'iron', (x, 2.3, 0), (x + .06, 2.3, 0), .74 if x != 3.08 else .785, seg=28, caps=True)
    for k in range(16): a = k * math.pi / 8; g.rod('iron', (4.34, 2.3 + .7 * math.cos(a), .7 * math.sin(a)), (4.38, 2.3 + .7 * math.cos(a), .7 * math.sin(a)), .022, seg=6)
    ring(g, 'steel', (4.5, 2.3, 0), .14, .016, n=14, seg=5, axis='x'); g.rod('steel', (4.4, 2.3, 0), (4.52, 2.3, 0), .03); [g.box('iron', (4.425, 2.3 + o, .1), (.03, .06, .95)) for o in (-.28, .28)]
    cbox(g, 'iron', (3.7, 1.35, 0), (1.1, .5, 1.1), .04); g.lathe('iron', (3.7, 0), [(.34, 2.95), (.22, 3.1), (.2, 3.75), (.27, 3.8), (.28, 3.92), (.22, 3.94), (.2, 3.6)], 20)
    g.lathe('brass', (1.2, 0), [(.36, 2.92), (.3, 3.02), (.3, 3.3), (.24, 3.44), (.1, 3.52), (0, 3.53)], 20); g.lathe('iron', (-.5, 0), [(.3, 2.95), (.26, 3.05), (.26, 3.24), (.12, 3.34), (0, 3.35)], 16); g.cyl('brass', (-1.2, 0), 3.0, 3.35, .05, seg=8); g.cyl('brass', (-1.35, .2), 2.98, 3.25, .04, seg=8)
    for s in (-1, 1): g.rod('brass', (-1.82, 3.0, s * .75), (-1.8, 3.0, s * .75), .15, seg=14)
    g.box('olive', (-1.8, 2.2, 0), (.05, 1.75, 2.6)); g.box('olive', (-1.8, 3.35, 0), (.05, .25, 2.6)); g.box('olive', (-4.62, 1.9, 0), (.05, 1.2, 2.6)); [g.box('olive', (-3.6, 2.9, s * 1.2), (.06, 1.1, .2)) for s in (-1, 1)]
    for k in range(9): a = -.5 + k * .125; g.box('iron', (-2.75, 3.46 + .22 * math.cos(a * 2.4), a * 2.5), (2.1, .04, .34), rx=-a * .55 if False else a * .5)
    g.box('void', (-1.9, 2.0, 0), (.08, .6, .7)); g.box('amber', (-1.95, 1.9, 0), (.02, .2, .36)); g.box('iron', (-3.0, 1.3, 0), (3.2, .06, 2.4)); g.box('coal', (-4.2, 2.3, 0), (.8, .5, 2.3)); r = R(8)
    for k in range(34): g.rock('coal', (-4.2 + r.uniform(-.35, .35), 2.55 + r.uniform(0, .2), r.uniform(-1.05, 1.05)), (r.uniform(.14, .3),) * 3, k, sub=1)
    cbox(g, 'iron', (4.5, 1.62, .9), (.2, .3, .2), .02); g.rod('paper', (4.6, 1.62, .9), (4.63, 1.62, .9), .08, seg=12); path(g, 'steel', [(-1.6, 2.1, .75), (2.9, 2.1, .78)], .016)
    return done(g, 'loco', sharp=40, ao_dist=1.2, grime=1.4, extra=wear(17, 1.0, top=3.2, bot=.9, freq=1.6))


def handcar():  # pump trolley, 2 m along x
    g = Geo()
    for s in (-1, 1): [wheel(g, (x, .43, s * .72), .28, .08, 6) for x in (-.6, .6)]; cbox(g, 'plankDark', (0, .62, s * .55), (2.1, .14, .12), .015)
    for k in range(9): g.box('plank', (-.92 + k * .23, .71, 0), (.21, .04, 1.4))
    for s in (-1, 1): g.beam('iron', (-.3, .72, s * .18), (0, 1.25, s * .12), .05); g.beam('iron', (.3, .72, s * .18), (0, 1.25, s * .12), .05)
    g.beam('iron', (-.85, 1.42, 0), (.85, 1.08, 0), .07, .05); [g.rod('plank', (x, y, -.4), (x, y, .4), .025) for x, y in ((-.85, 1.42), (.85, 1.08))]; g.rod('iron', (.4, 1.16, .0), (.35, .5, 0), .02); cbox(g, 'red', (.75, .84, -.5), (.4, .22, .24), .02)
    return done(g, 'handcar')


def sleepers():
    g = Geo(); r = R(2)
    for l in range(4):
        for k in range(5 if l < 3 else 3): o = -.8 + k * .4; cbox(g, 'plankDark', (0 if l % 2 else o, .12 + l * .22, o if l % 2 else 0), (2.3, .2, .27) if l % 2 else (.27, .2, 2.3), .02, ry=r.uniform(-.05, .05))
    return done(g, 'sleepers')


def rails():  # spare rails on two bearers, 5 m
    g = Geo(); [cbox(g, 'plankDark', (x, .08, 0), (.2, .16, 1.0), .015) for x in (-1.7, 1.7)]; r = R(6)
    for k in range(5): z = -.36 + k * .18; o = r.uniform(-.2, .2); g.box('rust', (o, .17, z), (5, .02, .13)); g.box('rust', (o, .24, z), (5, .12, .02)); g.box('steel', (o, .31, z), (5, .035, .065))
    for k in range(8): cbox(g, 'rust', (2.9 + r.uniform(-.3, .3), .03, r.uniform(-.4, .4)), (.2, .06, .05), .01, ry=r.uniform(0, 3))
    return done(g, 'rails')


def coalpile():
    g = Geo(); r = R(12); g.lathe('coal', (0, 0), [(1.45, 0), (1.1, .4), (.6, .85), (.15, 1.1), (0, 1.12)], 14, uv='box')
    for k in range(90): a, q = r.uniform(0, 6.3), r.uniform(0, 1.7); g.rock('coal', (q * math.cos(a), max(.04, 1.1 - q * .8), q * math.sin(a)), (r.uniform(.12, .32),) * 3, k, sub=1)
    g.rod('plank', (.9, .6, .7), (1.35, 1.35, 1.1), .02); g.box('iron', (.82, .45, .64), (.28, .34, .02), rx=.6, ry=.6)
    return done(g, 'coalpile', grime=.2)


def signal():  # lattice semaphore, 7.2 m; arm along +x
    g = Geo(); [g.beam('paper', (sx * .22, 0, sz * .22), (sx * .09, 6.8, sz * .09), .05) for sx in (-1, 1) for sz in (-1, 1)]
    for k in range(13): y, t = .3 + k * .5, .22 - .13 * (.3 + k * .5) / 6.8; s = 1 if k % 2 else -1; [g.beam('paper', (s * t, y, z * t), (-s * t, y + .5, z * t), .025) for z in (-1, 1)]; [g.beam('paper', (x * t, y, s * t), (x * t, y + .5, -s * t), .025) for x in (-1, 1)]
    cbox(g, 'concrete', (0, .12, 0), (.8, .24, .8), .04); g.cyl('iron', (0, 0), 6.8, 7.1, .05, seg=8, r1=.02)
    for y, a in ((6.2, -.12), (4.9, .6)): g.beam('red', (.1, y, .16), (.1 + 1.25 * math.cos(a), y + 1.25 * math.sin(a), .16), .03, .24); p = .95; g.beam('paper', (.1 + p * math.cos(a), y + p * math.sin(a), .178), (.1 + (p + .12) * math.cos(a), y + (p + .12) * math.sin(a), .178), .006, .24); cbox(g, 'iron', (-.22, y, .16), (.16, .24, .16), .02); g.rod('amber', (-.22, y, .24), (-.22, y, .26), .06, seg=10)
    for o in (-.15, .15): g.rod('iron', (o, .2, -.42), (o, 6.1, -.2), .016, seg=5)
    for k in range(18): y = .5 + k * .32; z = -.42 + .22 * y / 6; g.rod('iron', (-.15, y, z), (.15, y, z), .01, seg=4, caps=False)
    g.rod('iron', (.18, .5, .2), (.12, 6.2, .18), .01, seg=4); cbox(g, 'iron', (.55, .45, .1), (.12, .9, .12), .015); g.rod('red', (.55, .85, .1), (.8, 1.35, .1), .018)
    return done(g, 'signal')


def pole():  # telegraph pole with 20 m of sagging wire toward +x
    g = Geo(); g.cyl('plankDark', (0, 0), 0, 7.6, .15, seg=10, r1=.1, uv='box')
    for y, L in ((7.2, 1.8), (6.6, 1.5)):
        g.box('plankDark', (.1, y, 0), (.1, .13, L)); [g.beam('iron', (.14, y - .4, 0), (.14, y, s * L * .32), .02) for s in (-1, 1)]
        for z in (-L * .44, -L * .2, L * .2, L * .44):
            g.cyl('paper', (.1, z), y + .06, y + .2, .04, seg=8, r1=.025); P = [(.1 + 20 * t / 8, y + .17 - 2.2 * (t / 8) * (1 - t / 8), z) for t in range(9)]; [g.rod('rubber', a, b, .009, seg=3, caps=False) for a, b in zip(P, P[1:])]
    [g.rod('iron', (0, 2.4 + k * .4, (-.2 if k % 2 else .2)), (0, 2.4 + k * .4, 0), .012, seg=4) for k in range(9)]; g.box('paper', (.17, 1.8, 0), (.01, .3, .22)); return done(g, 'pole', ao_dist=.3)


def barrels():
    g = Geo()
    def brl(c, rx=0, ry=0, m='plank'):
        s = Geo(); s.lathe(m, (0, 0), [(.24, 0), (.29, .2), (.31, .44), (.29, .68), (.24, .88)], 14, uv='box'); s.cyl(m, (0, 0), .03, .85, .235, seg=14); [s.lathe('iron', (0, 0), [(a, y), (b, y + .05)], 14) for y, a, b in ((.08, .267, .28), (.28, .308, .312), (.56, .312, .308), (.76, .28, .267))]; merge(g, s, xform(c, ry, rx))
    brl((-.35, 0, 0)); brl((.32, 0, -.12), 0, 1, 'plankDark'); brl((.05, .3, .62), 1.57, .5); g.lathe('rust', (-.35, 0), [(.0, .89), (.2, .89)], 12); return done(g, 'barrels')


def crates():
    g = Geo(); crate(g, (-.4, 0, 0), (.95, .7, .75), .1); crate(g, (.55, 0, .1), (.7, .6, .7), -.25, 'plankDark'); crate(g, (-.35, .7, 0), (.6, .4, .5), .4); g.box('paper', (-.4, .38, .39), (.3, .16, .004), ry=.1); r = R(1)
    for k in range(4): g.rod('red', (.45 + k * .07, .64, .1), (.45 + k * .07, .64, .36), .028, seg=8)
    return done(g, 'crates')


def orecart():  # tipped ore tub, 1.5 m along x
    g = Geo(); s = Geo(); [s.slab('rust', [(-.6, .0), (.6, .0), (.75, .75), (-.75, .75)], z - .015, z + .015) for z in (-.42, .42)]; [s.beam('rust', (x * .6, 0, 0), (x * .75, .75, 0), .86, .03) for x in (-1, 1)]; s.box('rust', (0, .01, 0), (1.2, .03, .86)); [cbox(s, 'iron', (0, .74, z), (1.56, .06, .05), .01) for z in (-.44, .44)]; [cbox(s, 'iron', (x, .74, 0), (.05, .06, .9), .01) for x in (-.76, .76)]; r = R(5)
    for k in range(30): s.rock('coal' if k % 4 else 'sand', (r.uniform(-.55, .55), .6 + r.uniform(0, .2), r.uniform(-.32, .32)), (r.uniform(.14, .3),) * 3, k, sub=1)
    [bolt(s, (-.5 + k * .25, .4, z), 'z' if z > 0 else '-z', .018, 'iron') for k in range(5) for z in (-.435, .435)]; merge(g, s, xform((0, .42, 0))); cbox(g, 'iron', (0, .38, 0), (1.3, .08, .5), .015); [wheel(g, (x, .2, z), .2, .07, 6) for x in (-.4, .4) for z in (-.36, .36)]; return done(g, 'orecart')


def baggage():  # platform luggage barrow
    g = Geo(); [g.box('plank', (-.7 + k * .2, .5, 0), (.18, .04, .85)) for k in range(8)]; [cbox(g, 'green' if False else 'olive', (0, .44, z), (1.7, .08, .07), .01) for z in (-.38, .38)]; [wheel(g, (x, .24, z), .24 if x > 0 else .18, .05, 8, 'red') for x in (-.55, .5) for z in (-.46, .46)]
    path(g, 'iron', [(-.85, .5, -.38), (-.95, 1.15, -.38), (-.95, 1.15, .38), (-.85, .5, .38)], .02); cbox(g, 'navy', (-.35, .68, 0), (.7, .3, .45), .03, ry=.1); cbox(g, 'sand', (-.3, .93, .02), (.55, .18, .38), .03, ry=-.2); cbox(g, 'red', (.4, .64, -.1), (.5, .24, .36), .03, ry=.3); [g.lathe('galv', (.45, z), [(.1, .52), (.12, .56), (.12, .86), (.06, .96), (.08, 1.02), (0, 1.03)], 12) for z in (.26,)]
    return done(g, 'baggage')


def forge():  # anvil on a stump, grindstone, quench tub
    g = Geo(); g.cyl('plankDark', (0, 0), 0, .5, .24, seg=12, uv='box'); cbox(g, 'iron', (0, .54, 0), (.34, .08, .22), .02); cbox(g, 'iron', (0, .63, 0), (.18, .14, .12), .02); cbox(g, 'iron', (0, .75, 0), (.46, .13, .16), .02); g.lathe('iron', (0, 0), [(0, 0), (0, .001)], 4); g.rod('iron', (.2, .76, 0), (.46, .78, 0), .04, seg=8)
    g.rod('concrete', (.95, .62, -.05), (.95, .62, .07), .34, seg=20); [g.beam('plankDark', (.95 + o, 0, z), (.95, .62, z), .07) for o in (-.35, .35) for z in (-.16, .18)]; path(g, 'iron', [(.95, .62, .2), (.95, .62, .28), (1.05, .5, .28), (1.05, .5, .42)], .016)
    g.lathe('plank', (-.7, .15), [(.3, 0), (.34, .45), (.3, .45), (.28, .36), (0, .36)], 14, uv='box'); [g.lathe('iron', (-.7, .15), [(a, y), (a + .006, y + .05)], 14) for y, a in ((.08, .312), (.34, .334))]; g.rod('plank', (-.1, .84, .02), (.22, .86, .14), .014); cbox(g, 'iron', (-.12, .85, 0), (.07, .06, .13), .01, ry=.3); return done(g, 'forge')


def ingots():
    g = Geo(); pallet(g, 0)
    for l in range(4):
        for k in range(4 if l % 2 else 5): z = -.4 + k * .2; x = -.4 + k * .26; cbox(g, 'rust' if (k + l) % 3 else 'steel', (0, .18 + l * .11, z) if l % 2 == 0 else (x, .18 + l * .11, 0), (1.0, .1, .15) if l % 2 == 0 else (.15, .1, .9), .025)
    return done(g, 'ingots')


def heart():  # the Furnace Heart: riveted boiler frame round the game's glowing core (r 0.6, y 0.6-3.0)
    g = Geo(); cbox(g, 'concrete', (0, .12, 0), (3.1, .24, 3.1), .05); g.lathe('iron', (0, 0), [(1.3, .24), (1.3, .46), (1.0, .5), (.95, .62), (.0, .62)], 24); g.lathe('iron', (0, 0), [(0, 3.0), (.95, 3.0), (1.02, 3.1), (1.02, 3.3), (.6, 3.55), (.34, 3.65), (.34, 4.6), (.42, 4.65), (.42, 4.75), (.3, 4.76)], 24)
    for k in range(8):
        a = (k + .5) * math.pi / 4; x, z = .92 * math.cos(a), .92 * math.sin(a); g.beam('rust', (x, .6, z), (x, 3.05, z), .09, .09); [g.rod('iron', (1.02 * x / .92, y, 1.02 * z / .92), (1.06 * x / .92, y, 1.06 * z / .92), .03, seg=6) for y in (.75, 1.8, 2.9)]
    for y in (1.2, 1.8, 2.4): ring(g, 'iron', (0, y, 0), .93, .035, n=24, seg=5)
    for k in range(24): a = k * math.pi / 12; g.rod('iron', (1.2 * math.cos(a), .46, 1.2 * math.sin(a)), (1.2 * math.cos(a), .5, 1.2 * math.sin(a)), .03, seg=6)
    for s in (-1, 1): path(g, 'rust', [(s * 1.0, 3.2, 0), (s * 1.35, 3.2, 0), (s * 1.35, .3, 0)], .09, 10); ring(g, 'red', (s * 1.35, 1.5, .16), .16, .02, n=16, seg=5, axis='z'); g.rod('brass', (s * 1.35, 2.3, .08), (s * 1.35, 2.3, .14), .12, seg=14); g.rod('paper', (s * 1.35, 2.3, .14), (s * 1.35, 2.3, .146), .1, seg=14)
    return done(g, 'heart', ao_dist=1.0)


def bits(k):  # small clutter: offcuts, bricks, spikes, rags
    g = Geo(); r = R(90 + k)
    if k == 0: [cbox(g, 'brick', (r.gauss(0, .4), .04 + (i % 4 == 0) * .06, r.gauss(0, .22)), (.21, .07, .1), .01, ry=r.uniform(0, 3), rx=r.uniform(-.2, .2)) for i in range(16)]; [g.rock('concrete', (r.gauss(0, .4), .03, r.gauss(0, .25)), (r.uniform(.06, .16),) * 3, i, sub=1) for i in range(8)]
    if k == 1: [g.box('plank' if i % 2 else 'plankDark', (r.uniform(-.5, .5), .02 + i * .02, r.uniform(-.2, .2)), (r.uniform(.5, 1.3), .025, .13), ry=r.uniform(-.7, .7)) for i in range(7)]; [g.rod('rust', (r.uniform(-.6, .6), .012, r.uniform(-.3, .3)), (r.uniform(-.6, .6), .012, r.uniform(-.3, .3)), .008, seg=4) for i in range(5)]
    if k == 2: [g.rock('coal', (r.gauss(0, .4), .03, r.gauss(0, .25)), (r.uniform(.07, .2),) * 3, i, sub=1) for i in range(22)]; g.lathe('galv', (.4, .3), [(.1, 0), (.14, .24), (.13, .24), (.09, .03), (0, .03)], 12); path(g, 'iron', [(.27, .24, .3), (.3, .12, .46), (.5, .12, .46), (.53, .24, .3)], .006)
    return done(g, 'bits%d' % k, ground=False, ao_dist=.25, grime=0)


def winch():  # steam winch on skids, 2.6 x 1.35 x 1.5
    g = Geo(); [cbox(g, 'plankDark', (0, .1, z), (2.7, .2, .22), .02) for z in (-.55, .55)]; g.lathe('rust', (-.85, 0), [(.42, .2), (.42, 1.15), (.3, 1.3), (.1, 1.34), (.1, 1.35)], 18); [g.lathe('iron', (-.85, 0), [(.428, y), (.428, y + .05)], 18) for y in (.3, .7, 1.08)]; g.box('void', (-.85, .42, .415), (.3, .22, .03)); g.box('amber', (-.85, .4, .433), (.2, .08, .01))
    g.rod('plank', (.55, .68, -.5), (.55, .68, .5), .2, seg=16); [g.rod('iron', (.55, .68, z - .025), (.55, .68, z + .025), .46, seg=22) for z in (-.5, .5)]
    for k in range(13): ring(g, 'sand', (.55, .68, -.42 + k * .07), .225, .03, n=14, seg=4, axis='z')
    [g.beam('iron', (.55 + o, .2, z), (.55, .7, z), .07) for o in (-.4, .4) for z in (-.62, .62)]; wheel(g, (.0, .68, .72), .4, .07, 6, 'red'); [g.rod('iron', (-.3, .5, z), (.2, .5, z), .1, seg=10) for z in (-.3, .3)]; path(g, 'brass', [(-.6, 1.1, .3), (-.2, 1.1, .3), (-.2, .55, .3)], .025); [g.rod('iron', (1.0, .3, z), (1.12, 1.1, z), .016) for z in (-.1, .1)]; path(g, 'sand', [(.75, .6, .1), (1.5, .06, .2), (2.2, .03, .5)], .025)
    return done(g, 'winch')


def props():  # pit props stacked between stakes, 2.6 m logs along x
    g = Geo(); r = R(15)
    for l, n in enumerate((6, 5, 4, 3)):
        for k in range(n): q = r.uniform(.1, .125); z = (k - (n - 1) / 2) * .25; g.rod('plankDark', (-1.3 + r.uniform(-.1, .1), .13 + l * .22, z), (1.3 + r.uniform(-.1, .1), .13 + l * .22, z), q, seg=9)
    [g.rod('plank', (x, 0, z), (x, 1.0, z * 1.06), .045, seg=6) for x in (-.8, .8) for z in (-.82, .82)]; return done(g, 'props')


def sluice():  # ore washing trough on trestles, 4.4 m
    g = Geo(); s = Geo(); s.box('plank', (0, 0, 0), (4.4, .05, .7)); [s.box('plank', (0, .16, z), (4.4, .34, .05)) for z in (-.36, .36)]; [s.box('iron', (-2 + k * .36, .05, 0), (.03, .06, .66)) for k in range(12)]; r = R(3); [s.rock('sand' if k % 2 else 'coal', (r.uniform(-2, 2), .07, r.uniform(-.28, .28)), (r.uniform(.08, .18),) * 3, k, sub=1) for k in range(26)]; merge(g, s, xform((0, .85, 0), 0, 0, .07))
    for x in (-1.7, 0, 1.7): [g.beam('plankDark', (x, 0, z * .6), (x, .82 + x * .07, z * .36), .09) for z in (-1, 1)]; g.box('plankDark', (x, .4, 0), (.06, .1, .95))
    g.lathe('galv', (-2.45, .1), [(.16, 0), (.2, .3), (.19, .3), (.15, .04), (0, .04)], 12); return done(g, 'sluice')


def lantern():  # short post with a lit oil lantern
    g = Geo(); cbox(g, 'plankDark', (0, 1.05, 0), (.13, 2.1, .13), .015); g.beam('plankDark', (0, 1.95, 0), (.45, 1.95, 0), .08); g.beam('plankDark', (.02, 1.6, 0), (.3, 1.92, 0), .05); g.rod('iron', (.4, 1.92, 0), (.4, 1.8, 0), .008, seg=4)
    g.lathe('iron', (.4, 0), [(.0, 1.8), (.05, 1.78), (.1, 1.72), (.07, 1.71)], 10); g.cyl('amber', (.4, 0), 1.54, 1.71, .055, seg=10); g.lathe('iron', (.4, 0), [(.0, 1.44), (.09, 1.44), (.09, 1.52), (.06, 1.54)], 10); [g.rod('iron', (.4 + .08 * math.cos(a), 1.5, .08 * math.sin(a)), (.4 + .08 * math.cos(a), 1.73, .08 * math.sin(a)), .006, seg=4) for a in (0, 1.57, 3.14, 4.71)]; return done(g, 'lantern', ao_dist=.2)


JOBS = {'winch': winch, 'props': props, 'sluice': sluice, 'lantern': lantern, 'door6': lambda: door(6, 'door6'), 'door4': lambda: door(4, 'door4'), 'rail6': lambda: rail(6, 'rail6'), 'rail4': lambda: rail(4, 'rail4'), 'window': window, 'pier': pier, **{'bay%d' % k: (lambda k=k: bay(k)) for k in range(4)},
        'loco': loco, 'handcar': handcar, 'sleepers': sleepers, 'rails': rails, 'coalpile': coalpile, 'signal': signal, 'pole': pole, 'barrels': barrels, 'crates': crates, 'orecart': orecart, 'baggage': baggage, 'forge': forge, 'ingots': ingots,
        'heart': heart, **{'bits%d' % k: (lambda k=k: bits(k)) for k in range(3)}}
os.makedirs(OUT, exist_ok=True)
for n in (NAMES or list(JOBS)):
    reset(); export('dk_' + n, JOBS[n]())
