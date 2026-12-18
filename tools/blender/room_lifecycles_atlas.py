"""Tile the four baked pieces of tools/blender/room_lifecycles.py into one light atlas for the Lifecycles room.

    python -X utf8 tools/blender/room_lifecycles_atlas.py <work dir with gantry/hoop/sled/stele .png> <site/assets/room-lifecycles>

Writes lm.webp (1024, desktop) and lm-512.webp (phones). Tiles, from the bottom left: gantry (0,0), hoop (1,0),
sled (0,1), stele (1,1). Each tile keeps a border of 1/64 of its width, so mip levels do not mix neighbours;
room-lifecycles.js maps a piece's uv into its tile the same way.
"""
import sys, os
from PIL import Image

work, out = sys.argv[1], sys.argv[2]
T, PAD = 512, 8
atlas = Image.new('RGB', (2 * T, 2 * T), (0, 0, 0))
for name, (tx, ty) in {'gantry': (0, 0), 'hoop': (1, 0), 'sled': (0, 1), 'stele': (1, 1)}.items():
    im = Image.open(os.path.join(work, name + '.png')).convert('RGB').resize((T - 2 * PAD, T - 2 * PAD), Image.LANCZOS)
    atlas.paste(im, (tx * T + PAD, (1 - ty) * T + PAD))
atlas.save(os.path.join(out, 'lm.webp'), 'WEBP', quality=86, method=6)
atlas.resize((T, T), Image.LANCZOS).save(os.path.join(out, 'lm-512.webp'), 'WEBP', quality=84, method=6)
for n in ('lm.webp', 'lm-512.webp'): print(n, os.path.getsize(os.path.join(out, n)))
