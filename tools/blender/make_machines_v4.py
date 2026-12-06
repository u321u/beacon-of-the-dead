"""Perk machines v4 and the ammo crate: make_perk_machines.py's eight shapes rebuilt with real bottles, lit marquee signs, doors,
hinges, locks, wiring, stickers, layered paint (primer, rust, dents) and a 2K bake.
    blender -b --factory-startup --python make_machines_v4.py -- <perk|ammo> [--size 2048] [--samples 6] [--preview [--views fcb]]
Art: make_perk_art.py -> perk_art/. Writes public/models/props/perk_<perk>.glb or ammo_crate.glb."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ART = os.path.join(HERE, 'perk_art')
src = open(os.path.join(HERE, 'make_perk_machines.py'), encoding='utf-8').read().replace("opt('--size', 1024)", "opt('--size', 2048)")
i = src.index('BUILD[PID]()'); j = src.index("print('FONT'"); j = src.index('\n', j)
LIB, FIN = src[:i], src[j:]
# ---- paint: a primer ring round each chip, shallow dents, rust bleeding from the chips, finer micro-scratches
def rep(s, a, b): assert s.count(a) == 1, (s.count(a), a[:70]); return s.replace(a, b)
LIB = rep(LIB, "    col = g.mixc(chips, col, bare)\n", """    if wear > 0:
        ring = g.math('MULTIPLY', g.smooth(g.math('ADD', g.math('MULTIPLY', edge, 1.4), g.math('MULTIPLY', g.math('SUBTRACT', n_chip, 0.5), 1.5)), 0.4, 0.47), min(1.0, wear * 1.2), clamp=True)
        col = g.mixc(g.math('MULTIPLY', ring, 0.85), col, (0.23, 0.11, 0.065))
        fade = g.smooth(g.noise(co, 1.3, 4, 0.6), 0.45, 0.8); col = g.mixc(g.math('MULTIPLY', fade, 0.16), col, (0.42, 0.38, 0.33))
    col = g.mixc(chips, col, bare)
    if wear > 0: col = g.mixc(g.math('MULTIPLY', g.math('MULTIPLY', chips, g.smooth(g.noise(co, 22, 4), 0.42, 0.6)), 0.75), col, (0.17, 0.06, 0.022))
""")
LIB = rep(LIB, "    h = g.math('SUBTRACT', h, g.math('MULTIPLY', chips, 0.6))", "    if wear > 0: h = g.math('ADD', h, g.math('MULTIPLY', g.noise(co, 5.5, 2, 0.4), 5.0))\n    h = g.math('SUBTRACT', h, g.math('MULTIPLY', chips, 1.1))")
exec(compile(LIB, 'lib', 'exec'))

def art(name, rough=0.7, worn=0.35):
    """printed paper / enamel: an image through the part's own UVs, scuffed and stained by the same noises as the paint"""
    m = bpy.data.materials.new('art_' + name); m.use_nodes = True; m['role'] = 'surface'; g = NT(m); b = g.n['Principled BSDF']
    t = g.n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ART, name + '.png')); u = g.n.new('ShaderNodeUVMap'); u.uv_map = 'art'; g.l.new(u.outputs[0], t.inputs[0])
    co = g.n.new('ShaderNodeTexCoord').outputs['Object']; sc_ = g.math('MULTIPLY', g.smooth(g.noise(co, 28, 6, 0.7), 0.58, 0.64), worn)
    col = g.mixc(sc_, t.outputs['Color'], (0.09, 0.07, 0.05)); g.set(b.inputs['Base Color'], col); b.inputs['Roughness'].default_value = rough
    SRC_SOCK[m.name] = (col, g.math('ADD', rough, 0.0), g.math('ADD', 0.0, 0.0)); return m
ARTM = {}
def sticker(name, loc, w, h, face='F', tilt=0.0, thick=0.0015):
    """a flat printed plate on a face; `tilt` degrees in its own plane"""
    M = ARTM.get(name) or ARTM.setdefault(name, art(name)); bm = bmesh.new(); uv = bm.loops.layers.uv.new('art')
    f = bm.faces.new([bm.verts.new((x * w / 2, -thick, z * h / 2)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for l, t in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = t
    if tilt: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(R(tilt), 3, 'Y'))
    rz = {'F': 0, 'X': 90, '-X': -90, 'B': 180}[face]
    if rz: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(R(rz), 3, 'Z'))
    o = _fin(bm, M, 0, 0, loc, None, ''); return o
def wrap(name, x, y, z, r, h, arc=200, seg=14):
    """a paper label wrapped round a bottle, facing the front"""
    M = ARTM.get(name) or ARTM.setdefault(name, art(name)); bm = bmesh.new(); uv = bm.loops.layers.uv.new('art'); P_ = []
    for k in range(seg + 1): a = R(-90 - arc / 2 + arc * k / seg); P_.append([bm.verts.new((x + r * math.cos(a), y + r * math.sin(a), zz)) for zz in (z, z + h)])
    for k in range(seg):
        f = bm.faces.new((P_[k][0], P_[k + 1][0], P_[k + 1][1], P_[k][1]))
        for l, t in zip(f.loops, ((k / seg, 0), ((k + 1) / seg, 0), ((k + 1) / seg, 1), (k / seg, 1))): l[uv].uv = t
    return _fin(bm, M, 0, 0, (0, 0, 0), None, '')

BOT = []
def vial(x, y, z, h, r, cap=None, style=0):
    """a real bottle: lit liquid (front-projected art), glass foot and shoulder ring, paper label, crimped metal cap"""
    if style == 1: prof = [(0, 0), (r * .72, 0), (r * .86, h * .02), (r * 1.1, h * .16), (r * 1.17, h * .3), (r * 1.1, h * .45), (r * .84, h * .58), (r * .52, h * .68), (r * .42, h * .74), (r * .42, h * .9), (r * .5, h * .915), (r * .5, h * .94), (0, h * .94)]
    elif style == 2: prof = [(0, 0), (r * .96, 0), (r, h * .03), (r, h * .66), (r * .93, h * .74), (r * .72, h * .86), (r * .42, h * .96), (r * .16, h), (0, h)]
    else: prof = [(0, 0), (r * .86, 0), (r, h * .03), (r, h * .6), (r * .95, h * .66), (r * .74, h * .74), (r * .5, h * .8), (r * .42, h * .84), (r * .42, h * .91), (r * .5, h * .92), (r * .5, h * .945), (0, h * .945)]
    o = lathe(prof, (x, y, z), GLOW, 22); o['bot'] = (x, z, r * (1.17 if style == 1 else 1), h); BOT.append(o)
    cap = cap or STEEL
    if style == 2:
        cyl(r * 1.1, h * .2, (x, y, z + h * .1), cap, 22, bev=.002)
        for q in (.05, .15): torus(r * 1.1, r * .06, (x, y, z + h * q), cap, 'Z', 22, 6)
    else:
        n = 18; bm_r = [(r * .58, 0), (r * .62, h * .015), (r * .6, h * .075), (r * .5, h * .095), (0, h * .1)]
        lathe(bm_r, (x, y, z + h * .905), cap, n)
        for q in range(9): a = 2 * math.pi * q / 9; box(r * .08, r * .08, h * .05, (x + r * .6 * math.cos(a), y + r * .6 * math.sin(a), z + h * .94), cap)
        if PID != 'ammo': wrap(PID + '_label', x, y, z + h * (.17 if style == 1 else .14), r * (1.185 if style == 1 else 1.02), h * .3)
    torus(r * .8, r * .07, (x, y, z + r * .06), STEEL, 'Z', 22, 6)

_sign = sign
def sign(cx, cz, w, y, frame=None, tilt=0.0):
    """lit marquee: the art face sits in a deep stepped bezel with a row of little bulbs round it"""
    o = _sign(cx, cz, w, y, frame, tilt); h = w / 3.2
    if tilt: return o
    fr = frame or STEEL
    for dw, dy, t in ((.052, .018, .016), (.024, .03, .009)):
        for sx in (-1, 1): box(t, dy, h + dw, (cx + sx * (w / 2 + dw / 2 - t / 2), y - dy / 2, cz), fr, bev=.003, segs=2)
        for sz in (-1, 1): box(w + dw, dy, t, (cx, y - dy / 2, cz + sz * (h / 2 + dw / 2 - t / 2)), fr, bev=.003, segs=2)
    nb = int(w / .062)
    for sz in (-1, 1):
        for k in range(nb):
            p = (cx - w / 2 + w * (k + .5) / nb, y - .02, cz + sz * (h / 2 + .017)); lathe([(0, -.011), (.0055, -.008), (.0075, 0), (.0055, .008), (0, .011)], p, GLOW, 10, 'F'); torus(.0095, .0022, (p[0], p[1] + .002, p[2]), BRASS, 'F', 12, 5)
    return o

_coin = coin_unit
def coin_unit(x, z, yf, plate=CHROME):
    """coin door: slot with a brass mouth, return lever, two lit buttons in collars, barrel lock, price card"""
    _coin(x, z, yf, plate); box(.034, .012, .076, (x, yf - .031, z + .07), BRASS, bev=.004); box(.006, .014, .052, (x, yf - .0325, z + .07), VOID)
    for dz in (-.02, -.075): torus(.0235, .0045, (x, yf - .036, z + dz), BRASS, 'F', 24, 8)
    cyl(.012, .012, (x + .05, yf - .032, z - .03), BRASS, 20, 'F', bev=.002); box(.003, .004, .012, (x + .05, yf - .039, z - .03), VOID)
    tube([(x - .05, yf - .03, z + .075), (x - .05, yf - .05, z + .07), (x - .05, yf - .055, z + .03)], .0045, CHROME); sphere(.009, (x - .05, yf - .055, z + .026), RUBBER, 14, 8)
_tray = tray
def tray(x, z, yf, w, mat):
    """dispensing hatch: rolled lip, spring hinge, scuffed flap with a pull, a bottle left in the chute"""
    _tray(x, z, yf, w, mat); tube([(x - w / 2 + .03, yf - .055, z - .075), (x + w / 2 - .03, yf - .055, z - .075)], .008, CHROME, smooth=False)
    tube([(x - w / 2 + .035, yf - .052, z + .062), (x + w / 2 - .035, yf - .052, z + .062)], .006, STEEL, smooth=False)
    for k in range(5): cyl(.009, .03, (x - w / 2 + .07 + k * (w - .14) / 4, yf - .052, z + .062), STEEL, 12, 'X', bev=.0015)
    box(.12, .012, .014, (x, yf - .078, z + .028), CHROME, bev=.004)

# ---- everything a real cabinet has, fitted to each machine's body: (half width, front y, back y, z0, z1) -------------------------
def hull():
    """half width, front and back of the largest body part, measured from the built machine"""
    best = max((o for o in PARTS if o.data.materials[0].get('role') == 'surface' and not o['anim']), key=lambda o: np.prod(np.ptp(np.array([v.co[:] for v in o.data.vertices]), axis=0)))
    a = np.array([v.co[:] for v in best.data.vertices]); return a.min(0), a.max(0)
def dress():
    BB = [(a.min(0), a.max(0)) for a in (np.array([v.co[:] for v in o.data.vertices]) for o in PARTS if not o['anim'] and o.data.materials[0].get('role') == 'surface')]
    lo, hi = hull(); w, yb = hi[0], hi[1]; z0, z1 = max(.2, lo[2]), min(hi[2], 2.15); mid = (z0 + z1) / 2
    # back: access panel with louvres, gland, armoured conduit, data plate
    box(w * 1.5, .014, (z1 - z0) * .62, (0, yb + .006, mid + .1), DARK, bev=.006, segs=2); rivets([(sx * w * .7, yb + .013, z) for sx in (-1, 1) for z in np.linspace(mid - .4, mid + .6, 7)], STEEL, .009, 'B')
    for k in range(9): box(w * .9, .02, .012, (0, yb + .018, mid + .28 + k * .034), STEEL, bev=.003, rot=(35, 0, 0))
    sticker('volt', (-.12, yb + .0135, mid - .12), .24, .12, 'B'); sticker('plate', (.16, yb + .0135, mid - .13), .2, .092, 'B', 1)
    tube([(w * .6, yb + .02, .5), (w * .6, yb + .07, .42), (w * .62, yb + .075, .2), (w * .7, yb + .09, .03)], .02, RUBBER)
    for k in range(12): torus(.021, .003, (w * .61, yb + .0735, .2 + k * .016), STEEL, 'Z', 16, 5)
    # sides: drop handle, weld-on lifting eyes, inspection tag, hinge line of the service door
    for sx in (-1, 1):
        f = 'X' if sx > 0 else '-X'; X = w
        for lo_, hi_ in BB:   # the outermost flat side panel behind the handle
            if lo_[2] < .8 and hi_[2] > 1.1 and lo_[1] < -.12 and hi_[1] > .12: X = max(X, sx * (hi_[0] if sx > 0 else lo_[0]))
        tube([(sx * (X + .004), -.09, 1.06), (sx * (X + .045), -.085, 1.05), (sx * (X + .052), 0, 1.045), (sx * (X + .045), .085, 1.05), (sx * (X + .004), .09, 1.06)], .0095, CHROME)
        for y in (-.09, .09): box(.012, .045, .06, (sx * (X + .004), y, 1.06), STEEL, bev=.004); hexbolt((sx * (X + .01), y, 1.078), STEEL, .007, f, .006); hexbolt((sx * (X + .01), y, 1.042), STEEL, .007, f, .006)
        sticker('tag' if sx > 0 else 'volt', (sx * (X + .001), .0, .84), .13 if sx > 0 else .2, .13 if sx > 0 else .1, f, 4 * sx)
    # front: door hinges down one edge, cam lock, price card, scattered service stickers, corner guards on the plinth
    yf = lo[1]
    for z in (z0 + .32, mid, z1 - .22):
        cyl(.013, .12, (-w + .012, yf - .012, z), STEEL, 16, bev=.002); box(.05, .006, .1, (-w + .04, yf - .004, z), STEEL, bev=.002)
        for q in (-.03, .03): screw((-w + .045, yf - .008, z + q), STEEL, .006); torus(.0135, .0018, (-w + .012, yf - .012, z + q), DARK, 'Z', 16, 5)
    cyl(.019, .014, (w - .045, yf - .006, mid + .02), CHROME, 24, 'F', bev=.003); box(.004, .006, .017, (w - .045, yf - .0145, mid + .02), VOID)
    for sx in (-1, 1) if PID != 'secondwind' else ():   # that one stands on a trolley
        for sy in (-1, 1): box(.07, .07, .1, (sx * .568, sy * .418, .055), STEEL, bev=.01, segs=3); hexbolt((sx * .568, sy * .418 + sy * .036, .07), BRASS, .01, 'F' if sy < 0 else 'B')

def price_card(x, z, y, w=.17): box(w + .016, .008, w * .667 + .016, (x, y - .003, z), BRASS, bev=.003); sticker(PID + '_price', (x, y - .0075, z), w, w * .667)

def ammo():
    """open ammunition chest: olive boards in a steel frame, lid thrown back, belts, cartons, magazines and loose rounds inside"""
    OL = pmat('olive', (.085, .088, .04), .62, .0, wear=.75, bare=(.34, .23, .13), grime=.75, bump='wood', bstr=1.2, rust=.1)
    IN = pmat('rawwood', (.3, .19, .1), .75, 0, wear=.2, bare=(.4, .28, .16), grime=.8, bump='wood', pattern=wood((.36, .23, .12), (.2, .115, .055)), rust=0)
    IR = pmat('iron', (.1, .105, .1), .48, .85, wear=.6, bare=(.5, .5, .5), grime=.7, bump='cast'); ROPE = pmat('rope', (.4, .3, .17), .9, 0, grime=.7, bump='fabric', rust=0); LEAD = pmat('copperjack', (.74, .38, .2), .28, 1, grime=.35, bump=None); CB = pmat('card', (.36, .27, .16), .85, 0, grime=.6, bump='fabric', rust=0); MAG = pmat('magblack', (.04, .042, .045), .45, .6, wear=.6, grime=.4, bump='peel')
    W, D, H0, H1, T = 1.14, .54, .07, .62, .024
    for sx in (-.42, .42): box(.09, D + .02, .07, (sx, 0, .035), IN, bev=.008)
    n = 4; ph = (H1 - H0) / n
    for k in range(n):
        z = H0 + ph * (k + .5); j_ = .0015 * (-1) ** k
        for sy in (-1, 1): box(W, T, ph - .004, (0, sy * (D / 2 - T / 2 + j_), z), OL, bev=.004, segs=2)
        for sx in (-1, 1): box(T, D - 2 * T, ph - .004, (sx * (W / 2 - T / 2 + j_), 0, z), OL, bev=.004, segs=2)
    box(W - .04, D - .04, .02, (0, 0, H0 + .012), IN)
    # steel: corner angles, straps, bolts
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(.06, .006, H1 - H0 + .01, (sx * (W / 2 - .027), sy * (D / 2 + .003), (H0 + H1) / 2), IR, bev=.0015); box(.006, .06, H1 - H0 + .01, (sx * (W / 2 + .003), sy * (D / 2 - .027), (H0 + H1) / 2), IR, bev=.0015)
            for z in np.linspace(H0 + .05, H1 - .05, 5): rivets([(sx * (W / 2 - .03), sy * (D / 2 + .006), z)], STEEL, .0075, 'F' if sy < 0 else 'B'); rivets([(sx * (W / 2 + .006), sy * (D / 2 - .03), z)], STEEL, .0075, 'X' if sx > 0 else '-X')
        # rope handle through an iron bracket
        X = W / 2 + .006; box(.012, .3, .05, (sx * X, 0, .44), IR, bev=.004)
        for y in (-.12, .12): torus(.02, .007, (sx * (X + .02), y, .44), IR, 'X' if sx > 0 else '-X', 20, 8); hexbolt((sx * (X + .006), y * .62, .44), STEEL, .01, 'X' if sx > 0 else '-X')
        for ph_ in range(3): tube([(sx * (X + .022 + .03 * math.sin(math.pi * t) + .007 * math.cos(t * 26 + ph_ * 2.094)), -.12 + .24 * t, .44 - .1 * math.sin(math.pi * t) + .007 * math.sin(t * 26 + ph_ * 2.094)) for t in np.linspace(0, 1, 34)], .0075, ROPE, smooth=False)
        sticker('tag', (sx * (W / 2 + .0035), .0, .24), .12, .12, 'X' if sx > 0 else '-X', 3 * sx)
    # lit sign on the front, amber strip under the rim, latches
    s_ = _sign(0, .335, .74, -D / 2 - .022, frame=IR); box(.8, .012, .012, (0, -D / 2 - .012, H1 - .035), GLOW); box(.83, .016, .022, (0, -D / 2 - .004, H1 - .033), IR, bev=.003)
    for x in (-.47, .47):
        box(.055, .012, .09, (x, -D / 2 - .012, H1 - .06), IR, bev=.004); tube([(x - .016, -D / 2 - .02, H1 - .03), (x - .016, -D / 2 - .034, H1 + .012), (x + .016, -D / 2 - .034, H1 + .012), (x + .016, -D / 2 - .02, H1 - .03)], .0035, STEEL, smooth=False)
        for q in (-.085, -.045): screw((x, -D / 2 - .0185, H1 + q + .005), BRASS, .006)
    # lid, hinged at the back and leaning on a chain
    A = R(-104); piv = Vector((0, D / 2, H1)); n0 = len(PARTS)
    for k in range(4): box(W, D / 4 - .004, T, (0, -D / 4 * (k + .5), T / 2 + .03), OL, bev=.004)
    for sy in (-.012, -D + .012): box(W, .022, .05, (0, sy, .012), OL, bev=.004)
    for sx in (-1, 1): box(.022, D - .04, .05, (sx * (W / 2 - .011), -D / 2, .012), OL, bev=.004); box(.05, D, .006, (sx * .42, -D / 2, T + .033), IR, bev=.0015); box(.06, D - .06, .016, (sx * .3, -D / 2, .021), IN, bev=.003); rivets([(sx * .42, -y, T + .036) for y in np.linspace(.05, D - .05, 5)], STEEL, .0075, 'Z')
    st = sticker('carton', (0, 0, 0), .26, .195); st.data.transform(Matrix.Rotation(R(90), 4, 'X')); st.data.transform(Matrix.Translation((.0, -D / 2, .0285)))
    for o in PARTS[n0:]: o.data.transform(Matrix.Translation(piv) @ Matrix.Rotation(A, 4, 'X'))
    for x in (-.42, 0, .42): cyl(.011, .11, (x, D / 2 + .012, H1 + .004), STEEL, 14, 'X', bev=.002); box(.09, .005, .07, (x, D / 2 + .004, H1 - .04), IR, bev=.0015)
    for sx in (-1, 1):
        a, b = Vector((sx * (W / 2 - .04), .02, H1 - .02)), piv + Matrix.Rotation(A, 3, 'X') @ Vector((sx * (W / 2 - .04), -D * .62, .01))
        for k in range(22): p = a.lerp(b, (k + .5) / 22) - Vector((0, 0, .05 * math.sin(math.pi * (k + .5) / 22))); torus(.0085, .0022, p, STEEL, ('X', 'F')[k % 2], 12, 5)
    # inside: false floor, cartons, belt, magazines, standing and loose rounds
    zf = .4; box(W - .05, D - .05, .012, (0, 0, zf), IN)
    for x in (-.17, .2): box(.014, D - .05, .2, (x, 0, zf + .09), IN, bev=.003)
    def rnd(p, L=.072, r=.0085, rot=None):
        k0 = len(PARTS); lathe([(0, 0), (r * 1.02, 0), (r * 1.02, L * .03), (r * .86, L * .05), (r, L * .08), (r * .95, L * .6), (r * .64, L * .67), (r * .64, L * .74)], (0, 0, 0), BRASS, 12, cap=False); lathe([(r * .6, L * .72), (r * .6, L * .8), (r * .42, L * .92), (r * .14, L), (0, L)], (0, 0, 0), LEAD, 12, cap=False)
        M = Matrix.Translation(p) @ (Euler([R(q) for q in rot]).to_matrix().to_4x4() if rot else Matrix())
        for o in PARTS[k0:]: o.data.transform(M)
    import random; random.seed(7)
    for ix in range(3):
        for iy in range(2):
            for iz in range(2 if (ix + iy) % 3 else 1):
                p = (-.485 + ix * .115 + .0, -.115 + iy * .2, zf + .045 + iz * .078); box(.108, .185, .074, p, CB, bev=.003); t_ = sticker('carton', (0, 0, 0), .16, .1); t_.data.transform(Matrix.Rotation(R(-90), 4, 'X')); t_.data.transform(Matrix.Rotation(R(90), 4, 'Z')); t_.data.transform(Matrix.Translation((p[0], p[1], p[2] + .0385)))
                sticker('carton', (p[0], p[1] - .0935, p[2]), .1, .07)
    for k in range(40):   # a belt folded in layers
        t = k / 39; layer = int(t * 4); u = t * 4 - layer; u = u if layer % 2 == 0 else 1 - u
        p = Vector((-.04 + .0, -.2 + .36 * u, zf + .03 + layer * .036)); rnd(p - Vector((.0, 0, 0)), .085, .0095, (0, 90, 0)); box(.022, .03, .004, p + Vector((.03, 0, .0105)), IR, bev=.001)
    for k in range(4):
        z = zf + .1; x = .255 + k * .038; box(.028, .075, .2, (x, .13, z + .012), MAG, bev=.005, segs=2); [box(.03, .06, .004, (x, .13, z - .05 + q * .03), MAG, bev=.001) for q in range(5)]; rnd((x, .155, z + .12), .07, .0075, (90, 0, 0)); rnd((x + .004, .155, z + .132), .07, .0075, (90, 0, 0))
    for ix in range(8):
        for iy in range(5): rnd((.24 + ix * .036, -.215 + iy * .042, zf + .03 + (.0 if (ix * 3 + iy) % 7 else -.02)), .13, .0135)
    box(.31, .22, .06, (.366, -.13, zf + .035), IN, bev=.004)
    for k in range(9): rnd((random.uniform(-.5, .5), -D / 2 - random.uniform(.06, .17), .0095), .085, .0095, (90, 0, random.uniform(0, 360)))
    # a caged lamp on the inner lid so the load reads at night
    c = piv + Matrix.Rotation(A, 3, 'X') @ Vector((0, -D + .07, -.01)); cyl(.03, .02, c, IR, 24, 'F', bev=.003)
    lathe([(0, 0), (.018, .002), (.02, .02), (.012, .034), (0, .038)], c + Vector((0, -.01, 0)), GLOW, 16, 'F'); [tube([c + Vector((.027 * math.cos(a), -.008, .027 * math.sin(a))), c + Vector((.026 * math.cos(a), -.04, .026 * math.sin(a))), c + Vector((0, -.06, 0))], .0022, STEEL) for a in (0.4, 1.97, 3.54, 5.11)]

if PID == 'ammo': ammo()
else:
    BUILD[PID](); globals()['x_' + PID](); dress()
    price_card(*{'ironhide': (-.35, .56, -.437), 'quickhands': (-.27, 1.68, -.37, .13), 'hammerfall': (0, .43, -.21, .12), 'secondwind': (0, 1.9, -.36, .1), 'deadeye': (-.33, .85, -.37, .13),
                 'longstride': (.34, .93, -.4, .13), 'blastproof': (-.36, .4, -.42, .14), 'packmule': (-.33, 1.735, -.36, .12)}[PID])

# ---- glow and sign get their art; lit parts that are not bottles sample the white half
for o in PARTS:
    r_ = o.data.materials[0].get('role')
    if r_ != 'glow': continue
    o.data.uv_layers.new(name='UVMap') if not o.data.uv_layers else None; uv = o.data.uv_layers[0].data; b_ = o.get('bot')
    for l in o.data.loops:
        c = o.data.vertices[l.vertex_index].co; uv[l.index].uv = (.25 + .24 * max(-1, min(1, (c.x - b_[0]) / b_[2])), max(.004, min(.996, (c.z - b_[1]) / b_[3]))) if b_ else (.8, .5)
for m, f in ((GLOW, PID + '_glow'), (SIGN, PID + '_sign')):
    t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ART, f + '.png')); m.node_tree.links.new(t.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
if '--preview' in argv:   # shapes only: front and back three-quarter views, no bake, nothing exported
    for m in (GLOW, SIGN):
        b = m.node_tree.nodes['Principled BSDF']; t = b.inputs['Base Color'].links[0].from_socket; m.node_tree.links.new(t, b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = .8
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 12; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 560, 860
    sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.5, .52, .56, 1); sc.world.node_tree.nodes['Background'].inputs[1].default_value = .8
    L = bpy.data.lights.new('k', 'AREA'); L.energy = 260; L.size = 2; lo_ = bpy.data.objects.new('k', L); sc.collection.objects.link(lo_)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
    look = lambda o, t: setattr(o, 'rotation_euler', (Vector(t) - o.location).to_track_quat('-Z', 'Y').to_euler())
    tz = .5 if PID == 'ammo' else 1.45; k_ = .5 if PID == 'ammo' else 1
    for v, (x, y, z, t) in {k: q for k, q in {'f': (1.7, -5.2, 1.9, tz), 'c': (.7, -2.5, 1.5, 1.25), 'b': (-2.6, 4.6, 1.9, tz)}.items() if k in opt('--views', 'fcb')}.items():
        cam.location = (x * k_, y * k_, z); look(cam, (0, 0, t)); lo_.location = (x * k_ - 1.6, y * k_, z + 1.6); look(lo_, (0, 0, t)); sc.render.filepath = os.path.join(SRC, f'pv_{PID}_{v}.png'); bpy.ops.render.render(write_still=True)
    print('PREVIEW_OK', PID, len(PARTS)); sys.exit(0)
FIN = rep(FIN, "    while o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers[0])\n    o.data.uv_layers.new(name='UVMap')", "    for q in [u.name for u in o.data.uv_layers if u.name != 'art']: o.data.uv_layers.remove(o.data.uv_layers[q])\n    u = o.data.uv_layers.new(name='UVMap'); u.active = True; u.active_render = True; o.data.uv_layers.active = u")
FIN = rep(FIN, "margin=0.003, rotate=True", "margin=0.0012, rotate=True"); FIN = rep(FIN, "# ---- one baked material on every surface part", "for o in bake_objs:\n    if 'art' in o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers['art'])\n# ---- one baked material on every surface part")
FIN = rep(FIN, "sc.cycles.samples = max(32, SAMPLES * 2)", "sc.cycles.samples = 16")
FIN = rep(FIN, "    path = os.path.join(SRC, f'{PID}_{name}.webp')", "    if name == 'orm': im.scale(SIZE // 2, SIZE // 2)\n    path = os.path.join(SRC, f'{PID}_{name}.webp')")
if PID == 'ammo': FIN = FIN.replace("f'perk_{PID}.glb'", "'ammo_crate.glb'")
exec(compile(FIN, 'fin', 'exec'))
