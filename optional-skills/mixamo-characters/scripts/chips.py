"""Paints over bits of bare skin on a collar, where AssetFurnace joined two heads.

blender -b --factory-startup -P scripts/chips.py -- finished.glb out.glb tip slope top color

Skin is only wanted in the open V at the front. It begins at the height "tip" and gets wider by "slope" meters on each side
per meter. All other skin of the first body between the tip and "top" gets the color, such as 1c2350.
"""
import sys

import bpy
import numpy as np

source, out, tip, slope, top, color = sys.argv[sys.argv.index("--") + 1:]
tip, slope, top = float(tip), float(slope), float(top)
paint = np.array([int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)])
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


image, old = picture(0)
high = points[points[:, 2] > tip]
middle = (high.min(0) + high.max(0)) / 2
wrong = np.zeros(old.shape[:2], bool)
for p in data.polygons:
    heights = [points[v][2] for v in p.vertices]
    if p.material_index or max(heights) < tip - 0.05 or min(heights) > top:
        continue
    at = texels(p, old.shape)
    if at is None:
        continue
    rows, columns, places = at
    c = old[rows, columns, :3]
    flesh = (c[:, 0] > 0.42) & (c[:, 0] > c[:, 2] + 0.08) & (c[:, 1] > c[:, 0] * 0.5)
    open_v = (places[:, 1] < middle[1]) & (np.abs(places[:, 0] - middle[0]) < 0.006 + slope * (places[:, 2] - tip))
    bad = flesh & ~open_v & (places[:, 2] < top) & (places[:, 2] > tip - 0.005)
    wrong[rows[bad], columns[bad]] = True
for _ in range(2):  # Also the soft edge around it.
    wrong[1:-1, 1:-1] |= wrong[2:, 1:-1] | wrong[:-2, 1:-1] | wrong[1:-1, 2:] | wrong[1:-1, :-2]
old[wrong, :3] = paint
image.pixels.foreach_set(old.ravel())
image.update()
image.pack()
print("CHIPS painted", int(wrong.sum()), "dots")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
