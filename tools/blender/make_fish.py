"""The Fish: the Salvage Crate's joke pull. A fat, goofy harbor fish with huge eyes and even bigger lips, held by the
tail like a gun. Useless on purpose.
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_fish.py [-- --size 512 --samples 16]
Writes public/models/weapons/fish.glb, authored in the viewmodel frame: tail grip at the origin, the head pointing
forward (Blender +Y = game -Z, toward the "muzzle"), Z up. One baked material, like the other kit props.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitlib as K
from kitlib import lathe, sphere, torus, prism, tube, pmat, R, band
from mathutils import Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

# glossy orange back fading to a pale belly, scaly bump; candy-pink lips; wet white eyes
SKIN = pmat('fish_skin', (0.85, 0.42, 0.1), 0.32, 0.0, grime=0.25, bump='cast', bstr=0.6, dust=0.0, pattern=band(-1.0, -0.035, (0.88, 0.4, 0.08), (0.96, 0.86, 0.64)))   # pale belly under an orange back
FIN = pmat('fish_fin', (0.92, 0.3, 0.12), 0.4, 0.0, grime=0.2, bump='fabric', bstr=0.6, dust=0.0)
LIPS = pmat('fish_lips', (0.95, 0.32, 0.5), 0.2, 0.0, grime=0.1, bump=None, dust=0.0)
EYEW = pmat('fish_eye', (0.95, 0.95, 0.92), 0.08, 0.0, grime=0.05, bump=None, dust=0.0)
PUPIL = pmat('fish_pupil', (0.01, 0.01, 0.012), 0.05, 0.0, grime=0.0, bump=None, dust=0.0)

L = 0.40   # nose to tail root, metres
def tr(o, *m):
    for x in m: o.data.transform(x)
    return o

# ---- body: a lathe along +Y, squashed flat side to side, a little hump on the back ----
prof = [(0.0, 0.0), (0.03, 0.01), (0.075, 0.06), (0.1, 0.13), (0.108, 0.2), (0.1, 0.27), (0.08, 0.33), (0.05, 0.37), (0.02, 0.395), (0.0, 0.4)]
body = lathe([(r, L - y) for r, y in prof][::-1], (0, 0, 0), SKIN, 28, axis='Z')
tr(body, Matrix.Rotation(R(-90), 4, 'X'))                    # lathe Z axis -> +Y
tr(body, Matrix.Diagonal((0.72, 1.0, 1.0, 1.0)))             # flat sides
tr(body, Matrix.Translation((0, 0.06, 0.0)))                 # tail root sits a bit in front of the grip

# ---- tail: a big forked fan behind the grip ----
prism([(0.04, 0.02), (-0.13, 0.12), (-0.09, 0.0), (-0.13, -0.12), (0.04, -0.02)], 0.014, (0, 0.04, 0), FIN, 'YZ')
# ---- fins: dorsal sail, two pectoral flappers, a belly fin ----
prism([(0.14, 0.09), (0.2, 0.17), (0.3, 0.155), (0.34, 0.095)], 0.01, (0, 0, 0), FIN, 'YZ')
for s in (-1, 1):
    o = prism([(0.0, 0.0), (-0.07, -0.045), (-0.05, 0.005)], 0.008, (0, 0, 0), FIN, 'YZ')
    tr(o, Matrix.Rotation(R(s * 35), 4, 'Y'), Matrix.Translation((s * 0.072, 0.34, -0.03)))
prism([(0.17, -0.09), (0.21, -0.14), (0.27, -0.09)], 0.01, (0, 0, 0), FIN, 'YZ')

# ---- huge eyes: wet white globes bulging out of the head, big pupils looking slightly cross-eyed ----
for s in (-1, 1):
    sphere(0.058, (s * 0.068, 0.385, 0.045), EYEW, 24, 14)
    sphere(0.03, (s * 0.098, 0.41, 0.05), PUPIL, 18, 10)
    sphere(0.009, (s * 0.118, 0.418, 0.067), EYEW, 10, 6)      # catch-light
    torus(0.056, 0.007, (0, 0, 0), SKIN, 'Z', 28, 8, arc=0.5)   # droopy upper eyelid
    tr(K.PARTS[-1], Matrix.Rotation(R(90), 4, 'Y'), Matrix.Rotation(R(-25), 4, 'X'), Matrix.Translation((s * 0.071, 0.385, 0.062)))

# ---- even bigger lips: two fat glossy sausages pouting forward ----
tube([(-0.075, 0.46, 0.012), (-0.035, 0.5, 0.035), (0.0, 0.508, 0.04), (0.035, 0.5, 0.035), (0.075, 0.46, 0.012)], 0.034, LIPS, res=16, ring=28)
tube([(-0.072, 0.46, -0.016), (-0.033, 0.497, -0.042), (0.0, 0.505, -0.048), (0.033, 0.497, -0.042), (0.072, 0.46, -0.016)], 0.036, LIPS, res=16, ring=28)
for s in (-1, 1): sphere(0.03, (s * 0.075, 0.458, -0.002), LIPS, 16, 10)    # puffy corners
sphere(0.02, (0, 0.5, -0.004), PUPIL, 12, 8, scale=(1.6, 0.6, 0.5))          # the dark gap of the pout

K.finish('fish', os.path.join(ROOT, 'public', 'models', 'weapons', 'fish.glb'), os.path.join(ROOT, 'tools', 'blender', 'fish'),
         opt('--size', 512), opt('--samples', 16))
