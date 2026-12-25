"""Finds a piece of clothing in its drawings: how large it is and where it sits on the body.

python3 scripts/measure.py front.png worn.png alone.png item.png

`front.png` is photo.py's picture of the body, `worn.png` the same with the piece on, and
`alone.png` the piece by itself. Prints left,bottom,right,top in meters for fit.py, taken from
what changed between the first two: drawn alone, pieces sometimes come out larger. Writes the
piece cut out and enlarged for Meshy. Also prints how much the shape differs from the worn one.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

HEIGHT, FLOOR = 2.0, 0.1  # The same as in photo.py.


def box(filled):
    """Left, top, right, bottom of the large parts. A pair, such as boots, has two."""
    parts, _ = ndimage.label(filled)
    sizes = np.bincount(parts.ravel())
    sizes[0] = 0
    filled = (sizes > sizes.max() * 0.4)[parts]
    rows, columns = np.where(filled.sum(1) > 1)[0], np.where(filled.sum(0) > 1)[0]
    return columns[0], rows[0], columns[-1] + 1, rows[-1] + 1


def soft(picture):
    return ndimage.gaussian_filter(np.asarray(picture).astype(float), (1, 1, 0))


front, worn, alone = (Image.open(p).convert("RGB") for p in sys.argv[1:4])
changed = np.abs(soft(worn) - soft(front.resize(worn.size, Image.LANCZOS))).max(-1) > 26
# Thin lines are edges that moved by a pixel.
x0, y0, x1, y1 = box(ndimage.binary_opening(ndimage.binary_closing(changed, iterations=3), iterations=3))
scale = HEIGHT / worn.height
numbers = ((x0 - worn.width / 2) * scale, HEIGHT - FLOOR - y1 * scale,
           (x1 - worn.width / 2) * scale, HEIGHT - FLOOR - y0 * scale)
print(",".join(f"{n:.4f}" for n in numbers))

a = np.asarray(alone).astype(int)
l, t, r, b = box((a.max(-1) - a.min(-1) > 18) | (a.max(-1) < 215))
print(f"MEASURE size {(b - t) / (y1 - y0):.2f}, shape {(r - l) / (b - t) / ((x1 - x0) / (y1 - y0)):.2f}", file=sys.stderr)
room = 40
item = alone.crop((l - room, t - room, r + room, b + room))
item.resize((item.width * 2, item.height * 2), Image.LANCZOS).save(sys.argv[4])
