"""Develop the float bakes of tools/blender/room_company.py into the 8-bit light maps the pages load.

    python -X utf8 tools/blender/room_company_tone.py <work dir with <piece>.npy> <site/assets/room-company>

Each piece is normalised to its own reference white, taken from its texels that are not lit by the door's green (so the
green cannot set the exposure); anything brighter is clipped with its hue kept. A bake has no denoiser: a slight blur
takes its grain. Prints the reference whites: they are REFS in site/assets/js/room-company.js.
"""
import sys, os, json
import numpy as np
from PIL import Image, ImageFilter

work, out = sys.argv[1], sys.argv[2]
BLUR = {'door': 1.1, 'corr': 1.4, 'upper': 0.9, 'tower': 0.9, 'post': 0.6}
QUAL = {'door': 84, 'corr': 82, 'upper': 82, 'tower': 82, 'post': 82}

def srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)

refs = {}
for name in ('door', 'corr', 'upper', 'tower', 'post'):
    f = os.path.join(work, name + '.npy')
    if not os.path.exists(f): continue
    px = np.load(f).astype(np.float32)[::-1]                      # Blender's rows run bottom-up
    warm = px[(px[:, :, 0] > px[:, :, 1] * 0.95) & (px.max(axis=2) > 1e-4)]
    ref = float(np.percentile(warm.max(axis=1), 99.2))
    v = px / ref
    v = v / np.maximum(v.max(axis=2, keepdims=True), 1.0)         # clip, hue kept
    im = Image.fromarray((srgb(v) * 255 + 0.5).astype(np.uint8), 'RGB').filter(ImageFilter.GaussianBlur(BLUR[name]))
    to = os.path.join(out, name + '-lm.webp')
    im.save(to, 'WEBP', quality=QUAL[name], method=6)
    refs[name] = round(ref, 4)
    print(name, im.size, 'ref', refs[name], 'p50', round(float(np.percentile(warm.max(axis=1), 50)), 4), os.path.getsize(to), 'bytes')
print('REFS =', json.dumps(refs))
