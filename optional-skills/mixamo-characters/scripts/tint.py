"""Gives a picture with new strands the old hair color again, because FLUX likes to change it. Used between furnace.py and strands.py.

python3 scripts/tint.py view0.png new0-2.png fine0.png kind [contrast]
The large shapes keep the old color. Only what is finer than them comes from the new picture. Transparent = not hair.
"kind" is one of KINDS in hair.py. Small patches of skin inside the hair become hair as well.
"""
import pathlib
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from hair import looks  # noqa: E402

LARGEST_HOLE = 2500  # Dots
before, after, out, kind, *contrast = sys.argv[1:]
contrast = float(contrast[0]) if contrast else 0.7
old, new = (np.asarray(Image.open(p).convert("RGB"), np.float32) / 255 for p in (before, after))
SKY = old[2, 2]


def soft(a, r):
    return nd.gaussian_filter(a, (r, r, 0), truncate=3)


sky = np.abs(old - SKY).max(-1) < 0.02
spots, _ = nd.label(nd.binary_opening(sky, iterations=2))  # Gray fur can have the color of the background.
sky = np.isin(spots, np.unique(np.concatenate([spots[0], spots[:, 0], spots[:, -1]]))[1:])
sky = nd.binary_dilation(sky, iterations=2) & (np.abs(old - SKY).max(-1) < 0.04)
certain = looks(kind, old) & ~sky
certain = nd.binary_opening(certain, iterations=1)
mask = nd.binary_closing(certain, iterations=3) & ~sky
# Pale patches and highlights that the new picture shows as hair. They get the color of the hair around them.
# Black hair has none, and there the new picture only moves the edge of the hair.
if kind != "black":
    more, _ = nd.label(mask | nd.binary_opening(looks(kind, new) & ~sky, iterations=3))
    mask |= np.isin(more, np.unique(more[mask])) & ~sky
holes, count = nd.label(nd.binary_fill_holes(mask) & ~mask)
sizes = nd.sum_labels(np.ones_like(holes), holes, range(1, count + 1))
hair_now = nd.binary_closing(looks(kind, new), iterations=4)  # A pale shine is hair in the new picture. An ear isn't.
share = nd.mean(hair_now, holes, range(1, count + 1)) if count else np.zeros(0)
mask |= np.isin(holes, 1 + np.flatnonzero((sizes < LARGEST_HOLE) | (np.asarray(share) > 0.6))) & ~sky
parts, count = nd.label(mask)
sizes = nd.sum_labels(np.ones_like(parts), parts, range(1, count + 1))
mask = np.isin(parts, 1 + np.flatnonzero(sizes > 1500))
mask = nd.binary_erosion(mask, iterations=2)
known = (certain & mask)[..., None].astype(np.float32)
color = soft(old * known, 45) / (soft(known, 45) + 1e-4)
share = mask[..., None].astype(np.float32)
light = soft(new, 0.6).mean(-1, keepdims=True)
around = soft(light * share, 45) / (soft(share, 45) + 1e-4)
result = np.clip(color * np.clip(light / (around + 1e-4), 0.2, 2.2) ** contrast, 0, 1)
Image.fromarray((np.concatenate([result, share], -1) * 255).astype(np.uint8), "RGBA").save(out)
print("TINT", int(mask.sum()), "dots")
