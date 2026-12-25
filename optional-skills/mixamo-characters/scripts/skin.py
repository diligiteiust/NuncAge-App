"""Gives the skin around the neck the colors of the sharp head's own neck. Run after neck.py, for open shirts.

blender -b --factory-startup -P scripts/skin.py -- clean.glb out.glb low high

AssetFurnace paints the first body where the sharp head hid it, often in pink. All skin of the first body between the
heights "low" and "high" (meters) takes the color of the nearest place on the new neck. Below its edge this fades out.
"""
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

source, out, low, high = sys.argv[sys.argv.index("--") + 1:]
low, high = float(low), float(high)
FADE = 0.035  # Meters below the new neck until the chest has its own color again.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
data = mesh.data
points = np.array([mesh.matrix_world @ v.co for v in data.vertices])
seams = np.array([u.uv for u in data.uv_layers.active.data])


def picture(material):
    shader = next(n for n in data.materials[material].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    image = shader.inputs["Base Color"].links[0].from_node.image
    return image, np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)


def texels(polygon, shape):
    """The dots of the picture on this triangle, and their places in space."""
    height, width = shape[:2]
    corners = seams[list(polygon.loop_indices)] * (width, height) - 0.5
    low, high = np.floor(corners.min(0)).astype(int) - 1, np.ceil(corners.max(0)).astype(int) + 2
    x, y = (a.ravel() for a in np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1])))
    a, b, c = corners
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if abs(area) < 1e-9:
        return None
    v = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
    w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
    share = np.stack([1 - v - w, v, w], 1)
    edge = 1.5 / max(1.0, np.sqrt(abs(area)))  # A little over the edge, so that no line stays between parts.
    ok = share.min(1) > -edge
    return y[ok] % height, x[ok] % width, share[ok] @ points[list(polygon.vertices)]



def neck():
    """Places and colors on the new neck: skin only."""
    old = picture(1)[1]
    spots, colors = [], []
    for p in data.polygons:
        if p.material_index != 1 or min(points[v][2] for v in p.vertices) > high + 0.02:
            continue
        at = texels(p, old.shape)
        if at is None:
            continue
        rows, columns, places = at
        color = old[rows, columns, :3]
        ok = skin(color) & (places[:, 2] < high + 0.02)
        spots.append(places[ok][::7])
        colors.append(color[ok][::7])
    return np.concatenate(spots), np.concatenate(colors)


def skin(c):
    return (c[:, 0] > 0.42) & (c[:, 0] > c[:, 1] * 1.08) & (c[:, 1] > c[:, 0] * 0.45) & (c[:, 1] > c[:, 2] * 0.95) & (c[:, 2] > c[:, 0] * 0.3)


spots, colors = neck()
tree = KDTree(len(spots))
for i, s in enumerate(spots):
    tree.insert(Vector(s), i)
tree.balance()
image, old = picture(0)
count = 0
for p in data.polygons:
    zs = [points[v][2] for v in p.vertices]
    if p.material_index or max(zs) < low or min(zs) > high:
        continue
    at = texels(p, old.shape)
    if at is None:
        continue
    rows, columns, places = at
    ok = skin(old[rows, columns, :3]) & (places[:, 2] > low)
    for r, c, q in zip(rows[ok], columns[ok], places[ok]):
        near = tree.find_n(Vector(q), 12)
        tone = np.mean([colors[i] for _, i, _ in near], axis=0)
        under = max(0.0, near[0][0].z - q[2])
        share = max(0.0, 1 - max(0.0, under - 0.006) / FADE)
        old[r, c, :3] = tone * share + old[r, c, :3] * (1 - share)
        count += 1
print("SKIN", count, "dots from", len(spots))
image.pixels.foreach_set(old.ravel())
image.update()
image.pack()
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
