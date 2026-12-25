"""Closes holes at the throat, where AssetFurnace joined two heads, with a patch just behind the surface.

blender -b --factory-startup -P scripts/plug.py -- model.glb out.glb left right low high x z share

The patch covers this area seen from the front (meters). It takes the color found at x, z on the front. "share" (0 to 100)
says how deep it lies among the places around it: 80 is behind most of them.
"""
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

source, out, *numbers = sys.argv[sys.argv.index("--") + 1:]
left, right, low, high, px, pz, share = map(float, numbers)
STEP, BEHIND, AROUND = 0.006, 0.008, 5
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
into = mesh.matrix_world.inverted()
work = bmesh.new()
work.from_mesh(mesh.data)
work.transform(mesh.matrix_world)
work.faces.ensure_lookup_table()
tree = BVHTree.FromBMesh(work)
seams = work.loops.layers.uv.active


def front(x, z):
    return tree.ray_cast(Vector((x, -5, z)), Vector((0, 1, 0)))


spot, _, index, _ = front(px, pz)
face = work.faces[index]
uv = sum((loop[seams].uv for loop in face.loops), Vector((0, 0))) / len(face.loops)
xs, zs = np.arange(left, right, STEP), np.arange(low, high, STEP)
depth = np.array([[(front(x, z)[0] or Vector((0, 9, 0))).y for x in xs] for z in zs])
work_depth = np.zeros_like(depth)
for i in range(len(zs)):
    for j in range(len(xs)):  # The middle of the places around it, so that a hole doesn't pull the patch in.
        near = depth[max(0, i - AROUND):i + AROUND + 1, max(0, j - AROUND):j + AROUND + 1]
        work_depth[i, j] = np.percentile(near, share)
grid = [[work.verts.new((x, work_depth[i, j] + BEHIND, z)) for j, x in enumerate(xs)] for i, z in enumerate(zs)]
for i in range(len(zs) - 1):
    for j in range(len(xs) - 1):
        new = work.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
        new.material_index, new.smooth = face.material_index, True
        for loop in new.loops:
            loop[seams].uv = uv
work.transform(into)
work.to_mesh(mesh.data)
print("PLUG", len(grid) * len(grid[0]), "points, color from", tuple(round(v, 3) for v in spot))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
