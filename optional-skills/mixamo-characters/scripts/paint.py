"""Paints a part of the clean face picture straight onto everything that is seen there from the front, such as deep eyes.

blender -b --factory-startup -P scripts/paint.py -- model.glb out.glb face-clean.png middle,bottom,size left,top,right,lower

prepare.py paints whole areas that face the front. It leaves out what lies deep or turned away, like the eyes of some heads.
The first three numbers are the "MODEL face" line of prepare.py, the last four are pixels of the face picture.
Run it before prepare.py, on the output of shell.py.
"""
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

source, out, face, frame, box = sys.argv[sys.argv.index("--") + 1:]
middle, bottom, size = map(float, frame.split(","))
left, top, right, lower = map(int, box.split(","))
FINE = 4  # Rays for each pixel, in each direction.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
data = mesh.data
data.calc_loop_triangles()
points = [mesh.matrix_world @ v.co for v in data.vertices]
triangles = [tuple(t.vertices) for t in data.loop_triangles]
tree = BVHTree.FromPolygons(points, triangles)
seams = data.uv_layers.active.data


def picture(material):
    shader = next(n for n in data.materials[material].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    image = shader.inputs["Base Color"].links[0].from_node.image
    return image, np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)


clean = bpy.data.images.load(face)
width, height = clean.size
colors = np.empty(width * height * 4, np.float32)
clean.pixels.foreach_get(colors)
colors = colors.reshape(height, width, 4)[::-1, :, :3]
pictures = {m: picture(m) for m in range(len(data.materials))}
sums = {m: np.zeros((*p[1].shape[:2], 4)) for m, p in pictures.items()}
for row in range(top * FINE, lower * FINE):
    for column in range(left * FINE, right * FINE):
        x, y = (column + 0.5) / FINE, (row + 0.5) / FINE
        start = Vector((middle - size / 2 + x / width * size, -5, bottom + size - y / height * size))
        hit, _, index, _ = tree.ray_cast(start, Vector((0, 1, 0)))
        if hit is None:
            continue
        t = data.loop_triangles[index]
        uv = barycentric_transform(hit, *(points[v] for v in t.vertices), *(seams[i].uv.to_3d() for i in t.loops))
        old = sums[t.material_index]
        r, c = int(uv.y * old.shape[0]) % old.shape[0], int(uv.x * old.shape[1]) % old.shape[1]
        old[r, c, :3] += colors[int(y), int(x)]
        old[r, c, 3] += 1
for m, (image, old) in pictures.items():
    total = sums[m]
    for _ in range(3):  # Fills dots between the rays, and a little beyond the edges.
        empty = total[..., 3] == 0
        around = sum(np.roll(total, step, axis) for axis in (0, 1) for step in (1, -1))
        total[empty] = around[empty]
    done = total[..., 3] > 0
    old[done, :3] = total[done, :3] / total[done, 3:]
    print("PAINT", m, done.sum(), "dots")
    image.pixels.foreach_set(old.ravel())
    image.update()
    image.pack()
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
