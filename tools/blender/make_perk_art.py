"""Sign, bottle and sticker art for the v4 perk machines and ammo crate. python make_perk_art.py -> perk_art/*.png (original art, OFL fonts)"""
import os, math, random
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(H, 'perk_art'); F = os.path.join(H, '..', '..', 'public', 'fonts')
for n in ('ChakraPetch-700', 'BarlowCondensed-600', 'BarlowCondensed-700'):
    if not os.path.exists(f'{O}/{n}.ttf'): t = TTFont(f'{F}/{n}.woff2'); t.flavor = None; t.save(f'{O}/{n}.ttf')
font = lambda n, s: ImageFont.truetype(f'{O}/{n}.ttf', s)
HEAD, BODY, BOLD = 'ChakraPetch-700', 'BarlowCondensed-600', 'BarlowCondensed-700'
P = {'ironhide': ('IRONHIDE', '+100 ARMOR, +50 HEALTH', 2500, '#d8452a', '#2a0705'), 'quickhands': ('QUICKHANDS', 'RELOAD TWICE AS FAST', 3000, '#3fbf5a', '#04200c'),
     'hammerfall': ('HAMMERFALL', '+33% FIRE RATE', 2000, '#e8a51e', '#2a1603'), 'secondwind': ('SECOND WIND', 'GET BACK UP ONCE WHEN DOWNED', 500, '#3a8ef0', '#05152c'),
     'deadeye': ('STEADY EYE', 'TIGHTER AIM, +50% HEADSHOT DAMAGE', 1500, '#e8e0c8', '#24190c'), 'longstride': ('LONGSTRIDE', '+14% MOVE AND SPRINT SPEED', 2000, '#ffd23a', '#2b1a02'),
     'blastproof': ('BLASTPROOF', "YOUR OWN EXPLOSIONS CAN'T HURT YOU", 2000, '#a050e8', '#17062a'), 'packmule': ('LOADBEARER', 'CARRY A THIRD WEAPON', 4000, '#3fbf9a', '#03211a')}
rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)); mix = lambda a, b, t: tuple(round(x + (y - x) * t) for x, y in zip(a, b))
def fit(d, s, n, size, w):
    while d.textlength(s, font=font(n, size)) > w: size -= 2
    return font(n, size)
def grime(im, k, seed):
    random.seed(seed); n = Image.effect_noise(im.size, 70).filter(ImageFilter.GaussianBlur(3)); n2 = Image.blend(Image.effect_noise((im.width // 64 + 2, im.height // 64 + 2), 110).resize(im.size, Image.BICUBIC), Image.effect_noise((im.width // 8, im.height // 8), 60).resize(im.size, Image.BICUBIC), .4)
    m = ImageChops.multiply(n.point(lambda v: min(255, 150 + v)), n2.point(lambda v: min(255, 130 + v))); return Image.blend(im, ImageChops.multiply(im, Image.merge('RGB', (m, m, m))), k)
def burst(d, c, r, n, col, a0=0.0):
    for i in range(n):
        a = a0 + 2 * math.pi * i / n; w = math.pi / n / 1.0
        d.polygon([c, (c[0] + r * math.cos(a), c[1] + r * math.sin(a)), (c[0] + r * math.cos(a + w), c[1] + r * math.sin(a + w))], fill=col)
def sign(k, name, tag, cost, col, dark):
    W, Hh = 2048, 640; c, dk = rgb(col), rgb(dark); im = Image.new('RGB', (W, Hh), dk); d = ImageDraw.Draw(im)
    burst(d, (W // 2, Hh + 60), 1500, 26, mix(dk, c, .3)); glow = Image.new('L', (W, Hh), 0); ImageDraw.Draw(glow).ellipse((200, -60, W - 200, Hh + 60), fill=150)
    im = Image.composite(Image.new('RGB', (W, Hh), mix(dk, c, .62)), im, glow.filter(ImageFilter.GaussianBlur(170))); d = ImageDraw.Draw(im)
    for w, cc in ((26, mix(c, (255, 250, 235), .65)), (38, dk), (48, c)): d.rounded_rectangle((w, w, W - w, Hh - w), 46, outline=cc, width=10)
    f = fit(d, name, HEAD, 330, W - 260); y = 250
    for i in range(22, 0, -1): d.text((W // 2 + i * .7, y + i), name, font=f, fill=mix(dk, (0, 0, 0), .55), anchor='mm')
    d.text((W // 2, y), name, font=f, fill=(255, 246, 226), anchor='mm', stroke_width=10, stroke_fill=mix(c, dk, .45))
    m = Image.new('L', (W, Hh), 0); ImageDraw.Draw(m).text((W // 2, y), name, font=f, fill=255, anchor='mm'); g = Image.linear_gradient('L').resize((W, 300)); gg = Image.new('L', (W, Hh), 0); gg.paste(g, (0, 120)); im.paste(Image.new('RGB', (W, Hh), mix(c, (255, 236, 190), .35)), (0, 0), ImageChops.multiply(m, gg))
    d = ImageDraw.Draw(im); d.polygon([(190, 426), (W - 190, 426), (W - 240, 492), (W - 190, 558), (190, 558), (240, 492)], fill=mix(dk, (0, 0, 0), .35)); d.text((W // 2, 490), tag, font=fit(d, tag, BOLD, 108, W - 560), fill=mix(c, (255, 255, 255), .6), anchor='mm')
    grime(im, .42, k).resize((1024, 320), Image.LANCZOS).save(f'{O}/{k}_sign.png')
def bottle(k, name, tag, cost, col, dark):
    """front view of the lit liquid: brighter core, dark glass edges, meniscus, bubbles. The perk colour comes from the game, so grey here."""
    im = Image.new('L', (512, 512), 255); B = Image.new('L', (256, 512), 0); px = B.load(); random.seed(k)
    for x in range(256):
        u = abs(x - 127.5) / 127.5; e = max(0, 1 - u ** 2.4)
        for y in range(512):
            v = 1 - y / 512; liquid = v < .66
            b = (.2 + .62 * e) * (.62 + .5 * (1 - v)) if liquid else .1 + .12 * e
            if .645 < v < .66: b = .95 * e + .1
            if .16 < (x / 256) < .22: b = min(1, b + .22)
            px[x, y] = int(255 * min(1, b))
    d = ImageDraw.Draw(B)
    for _ in range(46): x, y, r = random.randint(40, 215), random.randint(185, 500), random.choice((2, 2, 3, 4, 6)); d.ellipse((x - r, y - r, x + r, y + r), outline=245, width=1 if r < 4 else 2)
    im.paste(B.filter(ImageFilter.GaussianBlur(.8)), (0, 0)); ImageDraw.Draw(im).rectangle((256, 0, 511, 511), fill=255); im.convert('RGB').save(f'{O}/{k}_glow.png')
def paper(size, bg, fn, out, seed, k=.45):
    im = Image.new('RGB', size, bg); fn(ImageDraw.Draw(im), *size); grime(im, k, seed).save(f'{O}/{out}.png')
for k, v in P.items():
    name, tag, cost, col, dark = v; sign(k, *v); bottle(k, *v); c, dk = rgb(col), rgb(dark)
    def lab(d, w, h): d.rectangle((0, 0, w, h * .3), fill=mix(c, dk, .35)); d.text((w / 2, h * .15), name, font=fit(d, name, HEAD, 60, w - 16), fill=(250, 240, 220), anchor='mm'); d.text((w / 2, h * .5), 'SERUM', font=font(BOLD, 64), fill=dk, anchor='mm'); d.line((16, h * .68, w - 16, h * .68), fill=dk, width=4); d.text((w / 2, h * .83), '250 ML  SHAKE WELL', font=font(BODY, 28), fill=dk, anchor='mm')
    paper((256, 256), (226, 214, 184), lab, k + '_label', 1)
    def price(d, w, h): d.rounded_rectangle((8, 8, w - 8, h - 8), 14, outline=(40, 30, 22), width=6); d.text((w / 2, h * .3), 'INSERT POINTS', font=font(BOLD, 44), fill=(50, 36, 26), anchor='mm'); d.text((w / 2, h * .66), f'{cost}', font=font(HEAD, 108), fill=mix(c, dk, .55), anchor='mm')
    paper((384, 256), (222, 208, 172), price, k + '_price', 2)
def tagf(d, w, h):
    d.rectangle((0, 0, w, 54), fill=(150, 40, 26)); d.text((w / 2, 27), 'INSPECTED', font=font(BOLD, 44), fill=(240, 230, 210), anchor='mm')
    for i, t in enumerate(('SERVICE  03 / 14', 'SEAL  OK', 'VALVE  OK', 'SIGNED  H. MARSH')): d.text((18, 82 + i * 42), t, font=font(BODY, 36), fill=(50, 42, 36), anchor='lm'); d.line((18, 102 + i * 42, w - 18, 102 + i * 42), fill=(150, 140, 120), width=2)
paper((256, 256), (214, 203, 170), tagf, 'tag', 3)
def volt(d, w, h): d.rectangle((8, 8, w - 8, h - 8), outline=(20, 18, 16), width=8); d.polygon([(70, 30), (30, 110), (66, 110), (48, 168), (112, 84), (76, 84), (100, 30)], fill=(20, 18, 16)); d.text((250, 66), 'DANGER', font=font(HEAD, 54), fill=(20, 18, 16), anchor='mm'); d.text((250, 128), '415 VOLTS INSIDE', font=font(BOLD, 36), fill=(20, 18, 16), anchor='mm')
paper((384, 192), (226, 168, 28), volt, 'volt', 4)
def plate(d, w, h): d.rectangle((6, 6, w - 6, h - 6), outline=(70, 66, 58), width=4); d.text((w / 2, 40), 'DREDGE & SONS', font=font(HEAD, 40), fill=(36, 33, 28), anchor='mm'); d.text((w / 2, 92), 'STIMULANT DISPENSER', font=font(BODY, 34), fill=(36, 33, 28), anchor='mm'); d.text((w / 2, 140), 'No. 0417   TYPE B', font=font(BODY, 34), fill=(36, 33, 28), anchor='mm')
paper((384, 176), (150, 144, 126), plate, 'plate', 5, .4)
def ammo(d, w, h):
    d.rectangle((14, 14, w - 14, h - 14), outline=(238, 178, 62), width=10); d.text((w / 2, h * .42), 'AMMO', font=font(HEAD, 210), fill=(255, 200, 92), anchor='mm'); d.text((w / 2, h * .82), 'REFILLS EVERY GUN', font=font(BOLD, 66), fill=(236, 214, 170), anchor='mm')
paper((1024, 320), (20, 16, 11), ammo, 'ammo_sign', 6, .35)
def cart(d, w, h): d.rectangle((0, 0, w, 50), fill=(120, 34, 24)); d.text((w / 2, 25), 'DREDGE ARMS', font=font(HEAD, 32), fill=(240, 226, 196), anchor='mm'); d.text((w / 2, 100), '7.62', font=font(HEAD, 82), fill=(48, 38, 28), anchor='mm'); d.text((w / 2, 164), '20 CARTRIDGES', font=font(BOLD, 36), fill=(48, 38, 28), anchor='mm')
paper((256, 192), (186, 158, 108), cart, 'carton', 7, .75)
bottle('ammo', '', '', 0, '#ffb03a', '#000000')
