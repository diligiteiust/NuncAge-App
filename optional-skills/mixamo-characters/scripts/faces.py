"""Draws eye and mouth pictures for a character's painted face.

python3 scripts/faces.py face.png face.json out.png

`face.png` comes from prepare.py. `face.json` says where the eyes and the mouth are, in pixels
of that picture. The result is a sheet of 4 x 4 pictures, each as large as the face picture:
transparent, except where something is drawn. Order: see EYES and MOUTHS.
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

EYES = ["closed", "happy", "sad", "angry", "wide", "half"]
MOUTHS = ["small", "open", "round", "wide", "sad", "angry", "smile"]
FINE = 3  # Drawn larger, then reduced, for smooth lines.
TILE = 512

face_path, places_path, out_path = sys.argv[1:4]
face = Image.open(face_path).convert("RGB")
places = json.load(open(places_path))
size = face.width
rgb = np.asarray(face).astype(float)
LINE, LIP = tuple(places["line"]), tuple(places["lip"])
INSIDE, TONGUE, TEETH = (112, 38, 44), (226, 118, 112), (255, 250, 246)


def is_skin(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if "fur" in places:  # The darkest fur. An animal's nose and its lines are darker.
        return a.min(-1) > places["fur"]
    return (r > places.get("skinGreen", 185) + 40) & (g > places.get("skinGreen", 185)) & (b > places.get("skinGreen", 185) - 20) & (r > b + 6)


def is_hair(a):
    """Strands of hair. Thin lines of the same color are lashes and brows, so they don't count."""
    near = np.abs(a - np.array(places["hair"], float)).sum(-1) < places.get("hairRange", 110)
    mask = Image.fromarray((near * 255).astype(np.uint8))
    return np.asarray(mask.filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MaxFilter(17))) > 0


def ellipse(box, grow=0):
    x0, y0, x1, y1 = box
    y, x = np.mgrid[0:size, 0:size]
    rx, ry = (x1 - x0) / 2 + grow, (y1 - y0) / 2 + grow
    return ((x - (x0 + x1) / 2) / rx) ** 2 + ((y - (y0 + y1) / 2) / ry) ** 2 <= 1


def average(a, radius):
    """Mean of the square around each pixel."""
    n = 2 * radius + 1
    total = np.pad(a, radius + 1).cumsum(0).cumsum(1)
    total = total[n:, n:] - total[:-n, n:] - total[n:, :-n] + total[:-n, :-n]
    return total[:a.shape[0], :a.shape[1]] / n ** 2


def bare_skin():
    """The face with eyes, brows, and mouth filled with the skin color around them."""
    hidden = np.zeros((size, size), bool)
    for box in [e["eye"] for e in places["eyes"]] + [e["brow"] for e in places["eyes"]] + [places["mouth"]]:
        hidden |= ellipse(box, places.get("browRoom", 6) + 2)
    known = is_skin(rgb) & ~hidden
    small = 4
    keep = known[::small, ::small].astype(float)
    values = rgb[::small, ::small] * keep[..., None]
    filled, weight = values.copy(), keep.copy()
    for radius in (2, 4, 8, 16, 32, 64):
        w = average(keep, radius)
        for c in range(3):
            layer = average(values[..., c], radius) / np.maximum(w, 1e-6)
            filled[..., c] = np.where((weight < 0.5) & (w > 0.02), layer, filled[..., c])
        weight = np.where(w > 0.02, 1, weight)
    picture = Image.fromarray(np.clip(filled, 0, 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
    return picture.filter(ImageFilter.GaussianBlur(5))


SKIN = bare_skin()
HAIR = is_hair(rgb)
HAIR &= ~ellipse(places["mouth"], (places["mouth"][2] - places["mouth"][0]) // 2)  # No hair hangs over the mouth.
if places.get("clearEyes"):  # The eyes have the color of the hair, and no hair in front.
    for e in places["eyes"]:
        HAIR &= ~ellipse(e["eye"], -4)


if places.get("clearBrows"):  # The same for brows.
    for e in places["eyes"]:
        HAIR &= ~ellipse(e["brow"], places["browRoom"] + 4)


def without_lines():
    """The face without its thin dark lines, so brows disappear from skin and from hair."""
    return face.filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.MinFilter(17)).filter(ImageFilter.GaussianBlur(2))


def patch(boxes, draw, over_hair=False, room=6):
    """Skin over `boxes`, then a drawing, both kept behind the hair, unless they lie over it."""
    cover = np.zeros((size, size), bool)
    for box in boxes:
        cover |= ellipse(box, room)
    if room > 6:  # A lot of room around the brows must not reach the lashes.
        for e in places["eyes"]:
            cover &= ~ellipse(e["eye"], 12)
    soft = Image.fromarray((cover * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))
    layer = Image.new("RGBA", (size * FINE, size * FINE), LINE + (0,))
    draw(ImageDraw.Draw(layer))
    layer = layer.resize((size, size), Image.LANCZOS)
    result = (without_lines() if over_hair else SKIN).convert("RGBA")
    result.putalpha(soft)
    result = Image.alpha_composite(result, layer)
    if over_hair:
        return result
    behind = Image.fromarray(((~HAIR) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))
    alpha = np.minimum(np.asarray(result)[..., 3], np.asarray(behind))
    result.putalpha(Image.fromarray(alpha))
    return result


def curve(d, points, width, color=None):
    """A line through three points, thin at the ends."""
    (x0, y0), (x1, y1), (x2, y2) = points
    cx, cy = 2 * x1 - (x0 + x2) / 2, 2 * y1 - (y0 + y2) / 2
    for i in range(241):
        t = i / 240
        x = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x2
        y = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * cy + t * t * y2
        r = width / 2 * (0.35 + 0.65 * np.sin(np.pi * t) ** 0.7)
        d.ellipse([(x - r) * FINE, (y - r) * FINE, (x + r) * FINE, (y + r) * FINE], fill=(color or LINE) + (255,))


def eyes(kind):
    boxes = []
    for e in places["eyes"]:
        if kind in ("closed", "happy", "half"):
            boxes.append(e["eye"])
        if kind in ("sad", "angry", "wide"):
            boxes.append(e["brow"])

    def draw(d):
        for e in places["eyes"]:
            x0, y0, x1, y1 = e["eye"]
            w, h, middle = x1 - x0, y1 - y0, (x0 + x1) / 2
            inner, outer = (x1, x0) if middle < size / 2 else (x0, x1)
            if kind == "closed":
                y = y0 + h * 0.7
                curve(d, [(x0 + w * 0.06, y - h * 0.06), (middle, y + h * 0.1), (x1 - w * 0.06, y - h * 0.06)], h * 0.09)
            if kind == "half":
                y = y0 + h * 0.64
                curve(d, [(x0 + w * 0.06, y), (middle, y - h * 0.04), (x1 - w * 0.06, y)], h * 0.1)
            if kind == "happy":
                y = y0 + h * 0.66
                curve(d, [(x0 + w * 0.08, y + h * 0.08), (middle, y - h * 0.2), (x1 - w * 0.08, y + h * 0.08)], h * 0.1)
            bx0, by0, bx1, by1 = e["brow"]
            bh = by1 - by0
            up, down = by0 + bh * 0.3, by1 - bh * 0.2
            ends = {"sad": (up - bh * 0.3, down), "angry": (down + bh * 0.25, up), "wide": (up - bh * 0.1, up)}.get(kind)
            if ends:
                near, far = (bx1, bx0) if inner == x1 else (bx0, bx1)
                bend = -bh * 0.25 if kind == "wide" else -bh * 0.08
                curve(d, [(near, ends[0]), ((bx0 + bx1) / 2, sum(ends) / 2 + bend), (far, ends[1])], bh * places.get("browThick", 0.17), tuple(places["browColor"]))

    over_hair = places.get("browsOverHair", False) and kind in ("sad", "angry", "wide")
    room = places.get("browRoom", 6) if kind in ("sad", "angry", "wide") else 6
    return patch(boxes, draw, over_hair, room)


def mouth(kind):
    x0, y0, x1, y1 = places["mouth"]
    w, x, y = x1 - x0, (x0 + x1) / 2, (y0 + y1) / 2

    def opening(d, wide, tall, flat):
        """A mouth with a flat upper edge, dark inside, with a tongue."""
        points = []
        for i in range(61):
            a = np.pi * i / 60
            points.append((x + wide / 2 * np.cos(a), y + tall * np.sin(a) ** 0.8))
        for i in range(61):
            a = np.pi * i / 60
            points.append((x - wide / 2 * np.cos(a), y - flat * np.sin(a)))
        shape = [(px * FINE, py * FINE) for px, py in points]
        mask = Image.new("L", (size * FINE, size * FINE), 0)
        ImageDraw.Draw(mask).polygon(shape, fill=255)
        inside = Image.new("RGBA", mask.size, INSIDE + (255,))
        di = ImageDraw.Draw(inside)
        box = lambda a, b, c, e: [a * FINE, b * FINE, c * FINE, e * FINE]
        di.ellipse(box(x - wide * 0.34, y + tall * 0.5, x + wide * 0.34, y + tall * 1.4), fill=TONGUE + (255,))
        if wide > w * 0.6:
            di.rectangle(box(x - wide, y - flat * 1.2, x + wide, y + tall * 0.12), fill=TEETH + (255,))
        d._image.paste(inside, (0, 0), mask)
        d.line(shape + shape[:1], fill=LIP + (255,), width=int(3.4 * FINE), joint="curve")

    def draw(d):
        if kind == "small":
            opening(d, w * 0.42, w * 0.13, w * 0.02)
        if kind == "open":
            opening(d, w * 0.56, w * 0.36, w * 0.05)
        if kind == "round":
            opening(d, w * 0.3, w * 0.24, w * 0.11)
        if kind == "wide":
            opening(d, w * 0.8, w * 0.42, -w * 0.03)
        if kind == "sad":
            curve(d, [(x - w * 0.26, y + w * 0.07), (x, y - w * 0.03), (x + w * 0.26, y + w * 0.07)], w * 0.045, LIP)
        if kind == "angry":
            curve(d, [(x - w * 0.24, y + w * 0.04), (x, y), (x + w * 0.24, y + w * 0.04)], w * 0.05, LIP)
        if kind == "smile":
            curve(d, [(x - w * 0.42, y - w * 0.07), (x, y + w * 0.1), (x + w * 0.42, y - w * 0.07)], w * 0.045, LIP)

    return patch([places["mouth"]], draw)


sheet = Image.new("RGBA", (TILE * 4, TILE * 4))
for i, picture in enumerate([eyes(k) for k in EYES] + [None, None] + [mouth(k) for k in MOUTHS]):
    if picture:
        sheet.paste(picture.resize((TILE, TILE), Image.LANCZOS), (i % 4 * TILE, i // 4 * TILE))
sheet.save(out_path, lossless=False, quality=92, exact=True)
