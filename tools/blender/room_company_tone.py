"""Develop a float bake (tools/blender/room_company.py: cell; room_access.py: door) into the 8-bit light map its page loads.

    python -X utf8 tools/blender/room_company_tone.py <work dir with <piece>.npy> <site/assets/room-company> [cell|door]

The light is normalised to its own reference white (the texels an opening's green lights do not set it); anything brighter
is clipped with its hue kept. The cell is baked at twice its size and halved here, which takes its grain; the door is
blurred slightly. Prints the reference white: REF in site/assets/js/room-company.js, the gain in room-access.js.
"""
import sys, os
import numpy as np
from PIL import Image, ImageFilter

work, out, name = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'cell'
px = np.load(os.path.join(work, name + '.npy')).astype(np.float32)[::-1]      # Blender's rows run bottom-up
lum = px.max(axis=2); warm = (px[:, :, 0] > px[:, :, 1] * 0.95) & (lum > 1e-4); ref = float(np.percentile(lum[warm], 99.0 if name == 'cell' else 99.2))
v = px / ref; v = v / np.maximum(v.max(axis=2, keepdims=True), 1.0)
s = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)
im = Image.fromarray((s * 255 + 0.5).astype(np.uint8), 'RGB').filter(ImageFilter.GaussianBlur(1.1))
if name == 'cell': im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
to = os.path.join(out, name + '-lm.webp'); im.save(to, 'WEBP', quality=88 if name == 'cell' else 84, method=6)
print(name, im.size, 'reference white', round(ref, 4), os.path.getsize(to), 'bytes')
