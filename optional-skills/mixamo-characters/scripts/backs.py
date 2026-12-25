"""Fits the picture of a character's back to the one of the front, and draws the backs of the hands.

<AssetFurnace>/.venv/bin/python scripts/backs.py front.png back.png <folder> x,y x,y [hands.png] [--body 170]

FLUX draws palms on both sides, and arms a few pixels off. Both give extra fingers in 3D. Here the back gets exactly the
outline of the front, and its hands are the ones from the front without the palm. The two points are the wrists in the front
picture, left and right, in the middle of the edge of the sleeve. Hands from another picture in the same pose can be taken instead.
"--body" is half the width of the body with its shoulders, in pixels. Only what is farther out is moved like an arm.
Writes front60.png and back60.png on a plain background.
"""
import os
import pathlib
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.optimize import minimize

sys.path.insert(0, str(pathlib.Path(os.environ.get("ASSETFURNACE", pathlib.Path.home() / "image-to-3dlab")).expanduser()))
from image_to_3dlab import matte  # noqa: E402

args = sys.argv[1:]
body = 170
if "--body" in args:
    at = args.index("--body")
    body = int(args[at + 1])
    del args[at:at + 2]
front, back, folder, left, right, *other = args
GREY = np.array([222, 222, 224.])
y, x = np.mgrid[0:1024, 0:1024].astype(float)


def cut(path):
    """The colors, without the old background at the edges, and what belongs to the character."""
    picture = Image.open(path).convert("RGB")
    rgba = np.asarray(matte.cut_out(picture)[0]).astype(float)
    return rgba[..., :3], rgba[..., 3] / 255


def warp(a, place, order=1):
    if a.ndim == 2:
        return nd.map_coordinates(a, place, order=order, mode="nearest")
    return np.stack([nd.map_coordinates(a[..., c], place, order=order, mode="nearest") for c in range(3)], -1)


def beyond(wrist, side):
    """1 on the hand's side of the wrist. The arms hang down by about 25 degrees."""
    out = np.array([-.9, .43]) if side == 0 else np.array([.9, .43])
    return (x - wrist[0]) * out[0] + (y - wrist[1]) * out[1]


F, FA = cut(front)
B, BA = cut(back)
B, BA = B[:, ::-1], BA[:, ::-1]  # Worked on mirrored, as if seen through the body.
wrists = [np.array(list(map(float, p.split(",")))) for p in (left, right)]
if other:
    O, OA = cut(other[0])
    for side in (0, 1):
        take = (beyond(wrists[side], side) > 0) & (np.abs(x - 512) > 200)
        F[take], FA[take] = O[take], OA[take]

# The whole body first: size and place.
f, b = (nd.gaussian_filter(a, 3) for a in (FA, BA))
small = np.s_[::4, ::4]
place = lambda p: ((y - 512) * p[0] + 512 + p[1] * 10, (x - 512) * p[0] + 512 + p[2] * 10)
cost = lambda p: ((warp(b, [q[small] for q in place(p)]) - f[small]) ** 2).sum()
fit = minimize(cost, [1, 0, 0], method="Powell")
print("fit", fit.x.round(3), "rest", round(cost([1, 0, 0])), "->", round(fit.fun))
B, BA = warp(B, place(fit.x), 3).clip(0, 255), warp(BA, place(fit.x))

# Then column by column, so that the arms lie on each other. They are the only thing out there.
middle = lambda a: (a * y).sum(0) / np.maximum(a.sum(0), 1e-6)
seen = (FA.sum(0) > 6) & (BA.sum(0) > 6) & (np.abs(x[0] - 512) > body)
shift = np.where(seen, middle(BA) - middle(FA), 0)
shift = nd.gaussian_filter1d(shift, 12) * np.clip((np.abs(x[0] - 512) - body + 40) / 60, 0, 1)
B, BA = warp(B, [y + shift[None], x], 3).clip(0, 255), warp(BA, [y + shift[None], x])

# What the back lacks inside the outline of the front takes the nearest color of the back.
near = nd.distance_transform_edt(BA < .9, return_distances=False, return_indices=True)
B = B[near[0], near[1]]

for side in (0, 1):
    away = beyond(wrists[side], side)
    hand = (away > 0) & (np.abs(x - 512) > 200) & (FA > .5)
    inside = nd.binary_erosion(hand, iterations=4)
    color = np.median(F[inside], 0)
    # Round fingers: darker toward the edge. Soft knuckles where the fingers begin.
    depth = nd.distance_transform_edt(hand)
    round_ = np.sqrt(np.clip(1 - (1 - np.clip(depth / 7, 0, 1)) ** 2, 0, 1))
    light = .74 + .26 * nd.gaussian_filter(round_, 1.2)
    drawn = np.clip(color * light[..., None], 0, 255)
    soft = np.clip(away / 5, 0, 1)[..., None] * (np.abs(x - 512) > 200)[..., None]
    B = B * (1 - soft) + drawn * soft
    print("hand", side, "color", color.round(), "size", int(hand.sum()))

folder = pathlib.Path(folder)
FA = FA[..., None]
Image.fromarray((F * FA + GREY * (1 - FA)).astype(np.uint8)).save(folder / "front60.png")
Image.fromarray((B * FA + GREY * (1 - FA)).astype(np.uint8)[:, ::-1]).save(folder / "back60.png")
