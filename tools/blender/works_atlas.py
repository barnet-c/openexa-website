"""Tile the four baked pieces of tools/blender/works.py into one light atlas for the page.

    python -X utf8 tools/blender/works_atlas.py <work dir with portal/solid/wing/module .png> <site/assets/world>

Writes works-lm.webp (2048, desktop) and works-lm-1k.webp (1024, phones). Tiles, from the bottom left: portal (0,0),
solid (1,0), wing (0,1), module (1,1). Each tile keeps a 16 px (of 1024) border, so mip levels do not mix neighbours;
world.js maps a piece's uv into its tile the same way.
"""
import sys, os
from PIL import Image

work, out = sys.argv[1], sys.argv[2]
T, PAD = 1024, 16
atlas = Image.new('RGB', (2 * T, 2 * T), (0, 0, 0))
for name, (tx, ty) in {'portal': (0, 0), 'solid': (1, 0), 'wing': (0, 1), 'module': (1, 1)}.items():
    im = Image.open(os.path.join(work, name + '.png')).convert('RGB').resize((T - 2 * PAD, T - 2 * PAD), Image.LANCZOS)
    atlas.paste(im, (tx * T + PAD, (1 - ty) * T + PAD))
atlas.save(os.path.join(out, 'works-lm.webp'), 'WEBP', quality=86, method=6)
atlas.resize((T, T), Image.LANCZOS).save(os.path.join(out, 'works-lm-1k.webp'), 'WEBP', quality=84, method=6)
for n in ('works-lm.webp', 'works-lm-1k.webp'): print(n, os.path.getsize(os.path.join(out, n)))
