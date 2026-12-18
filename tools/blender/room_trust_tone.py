"""Develop the Council chamber's float bakes (written by room_trust.py) into the 8-bit maps the Trust page loads.

    python tools/blender/room_trust_tone.py <work dir with chamber-lm.npy, chamber-floor.npy> <site/assets/room-trust>

As tools/blender/tone.py does for the hall: the room's reference white is taken from the warm (brass) texels only, so
the green of the ring and the opening cannot set the exposure; anything brighter is clipped with its hue kept. The
bakes are noisy (no denoiser on a bake): they are blurred here, the floor's more. Writes chamber-lm.webp (2048), chamber-lm-1k.webp
(phones) and chamber-floor.webp.
"""
import sys, os, subprocess
import numpy as np
from PIL import Image

work, out = sys.argv[1], sys.argv[2]

def srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)

def develop(name, ref, blur=0, w=None, to=None, q=80):
    px = np.load(os.path.join(work, name + '.npy')).astype(np.float32)[::-1]      # Blender's rows run bottom-up
    v = px / ref
    m = np.maximum(v.max(axis=2, keepdims=True), 1.0)
    v = v / m                                                                     # clip, hue kept
    im = Image.fromarray((srgb(v) * 255 + 0.5).astype(np.uint8), 'RGB')
    png = os.path.join(work, name + '.png'); im.save(png)
    vf = []
    if blur: vf.append('gblur=sigma=%g' % blur)
    if w: vf.append('scale=%d:-1:flags=lanczos' % w)
    dst = os.path.join(out, (to or name) + '.webp')
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-i', png] + (['-vf', ','.join(vf)] if vf else []) + ['-quality', str(q), dst]
    subprocess.check_call(cmd)
    print(to or name, 'ref', round(ref, 4), os.path.getsize(dst), 'bytes')

lm = np.load(os.path.join(work, 'chamber-lm.npy')).astype(np.float32)
warm = lm[(lm[:, :, 0] > lm[:, :, 1] * 1.15) & (lm.max(axis=2) > 1e-4)]
ref = float(np.percentile(warm.max(axis=1), 99.2))
print('warm texels', len(warm), 'p50', float(np.percentile(warm.max(axis=1), 50)), 'p99.2', ref)
develop('chamber-lm', ref, blur=1.4, q=72)                               # 40 samples a texel, no denoiser on a bake: a light blur takes the grain (and two thirds of the file)
develop('chamber-lm', ref, blur=1.4, w=1024, to='chamber-lm-1k', q=72)   # phones: a quarter of the texels to upload
fl = np.load(os.path.join(work, 'chamber-floor.npy')).astype(np.float32)
develop('chamber-floor', float(np.percentile(fl.max(axis=2), 99.0)), blur=2.4, q=80)
