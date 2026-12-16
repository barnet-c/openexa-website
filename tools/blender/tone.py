"""Develop the hall's float bakes (written by hall.py) into the two 8-bit maps the page loads.

    python tools/blender/tone.py <work dir with hall-lm.npy, hall-floor.npy> <site/assets/world>

The wall's reference white is taken from the warm (brass) texels only, so the green of the gate cannot set the exposure;
anything brighter is clipped with its hue kept. The floor's bake is noisy (no denoiser on a bake): it is blurred here.
"""
import sys, os, subprocess
import numpy as np
from PIL import Image

work, out = sys.argv[1], sys.argv[2]

def srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)

def develop(name, ref, blur=0, w=None, to=None):
    px = np.load(os.path.join(work, name + '.npy')).astype(np.float32)[::-1]      # Blender's rows run bottom-up
    v = px / ref
    m = np.maximum(v.max(axis=2, keepdims=True), 1.0)
    v = v / m                                                                     # clip, hue kept
    im = Image.fromarray((srgb(v) * 255 + 0.5).astype(np.uint8), 'RGB')
    png = os.path.join(work, name + '.png'); im.save(png)
    vf = []
    if blur: vf.append('gblur=sigma=%g' % blur)
    if w: vf.append('scale=%d:-1:flags=lanczos' % w)
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-i', png] + (['-vf', ','.join(vf)] if vf else []) + ['-quality', '82', os.path.join(out, (to or name) + '.webp')]
    subprocess.check_call(cmd)
    print(to or name, 'ref', ref, os.path.getsize(os.path.join(out, (to or name) + '.webp')), 'bytes')

lm = np.load(os.path.join(work, 'hall-lm.npy')).astype(np.float32)
warm = lm[(lm[:, :, 0] > lm[:, :, 1] * 1.15) & (lm.max(axis=2) > 1e-4)]
ref = float(np.percentile(warm.max(axis=1), 99.2))
print('warm texels', len(warm), 'p50', float(np.percentile(warm.max(axis=1), 50)), 'p99.2', ref)
develop('hall-lm', ref)
develop('hall-lm', ref, w=1024, to='hall-lm-1k')        # phones: a quarter of the texels to upload
fl = np.load(os.path.join(work, 'hall-floor.npy')).astype(np.float32)
develop('hall-floor', float(np.percentile(fl.max(axis=2), 99.0)), blur=3.2, w=768)
