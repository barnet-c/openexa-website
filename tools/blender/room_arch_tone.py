"""Develop the section's float bake (room_arch.py) into the 8-bit maps the page loads.

    python -X utf8 tools/blender/room_arch_tone.py <work dir with arch-lm.npy> <site/assets/room-arch>

The reference white comes from the warm (brass) texels only, so the green of the openings cannot set the exposure;
what is brighter is clipped with its hue kept. Prints the reference: room-arch.js's gain is tuned to this file.
"""
import sys, os, subprocess
import numpy as np
from PIL import Image

work, out = sys.argv[1], sys.argv[2]
q = sys.argv[3] if len(sys.argv) > 3 else '80'

def srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)

lm = np.load(os.path.join(work, 'arch-lm.npy')).astype(np.float32)
warm = lm[(lm[:, :, 0] > lm[:, :, 1] * 1.15) & (lm.max(axis=2) > 1e-4)]
ref = float(np.percentile(warm.max(axis=1), 99.2))
print('warm texels', len(warm), 'p50', float(np.percentile(warm.max(axis=1), 50)), 'p99.2 (ref)', ref)
v = lm[::-1] / ref                                                               # Blender's rows run bottom-up
v = v / np.maximum(v.max(axis=2, keepdims=True), 1.0)
png = os.path.join(work, 'arch-lm.png')
Image.fromarray((srgb(v) * 255 + 0.5).astype(np.uint8), 'RGB').save(png)
for name, w in (('arch-lm', None), ('arch-lm-1k', 1024)):
    vf = ['gblur=sigma=0.7'] + (['scale=%d:-1:flags=lanczos' % w] if w else [])
    dst = os.path.join(out, name + '.webp')
    subprocess.check_call(['ffmpeg', '-loglevel', 'error', '-y', '-i', png, '-vf', ','.join(vf), '-quality', q, dst])
    print(name, os.path.getsize(dst), 'bytes')
