"""Removes all of a model that nobody can see from outside. AssetFurnace sometimes makes a second skin just under the first.

blender -b --factory-startup -P scripts/shell.py -- model.glb out.glb

Run it before the skeleton. A triangle stays if somebody outside can see its front. The app
doesn't draw a triangle from behind, so one that shows its back hides nothing.
"""
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

source, out = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
data = mesh.data
points = [mesh.matrix_world @ v.co for v in data.vertices]
size = max(p.z for p in points) - min(p.z for p in points)
faces = [tuple(p.vertices) for p in data.polygons]
tree = BVHTree.FromPolygons(points, faces)
count = 80  # Directions spread evenly over a ball.
turn = np.pi * (3 - np.sqrt(5))
ways = [Vector((np.sqrt(1 - z * z) * np.cos(turn * i), np.sqrt(1 - z * z) * np.sin(turn * i), z))
        for i, z in ((i, 1 - (2 * i + 1) / count) for i in range(count))]
seen = set()
for i, corners in enumerate(faces):
    a, b, c = (points[k] for k in corners)
    normal = (b - a).cross(c - a)
    if normal.length < 1e-14:
        continue
    normal.normalize()
    for place in ((a + b + c) / 3, a * 0.8 + b * 0.1 + c * 0.1, a * 0.1 + b * 0.8 + c * 0.1, a * 0.1 + b * 0.1 + c * 0.8):
        for way in ways:
            if way.dot(normal) < 0.12:
                continue
            start = place + normal * (0.00003 * size)
            for _ in range(12):
                hit, front, _, _ = tree.ray_cast(start, way)
                if hit is None or front.dot(way) > 0:
                    break
                start = hit + way * (0.00003 * size)
            if hit is None:
                seen.add(i)
                break
        if i in seen:
            break
work = bmesh.new()
work.from_mesh(data)
work.faces.ensure_lookup_table()
bmesh.ops.delete(work, geom=[f for f in work.faces if f.index not in seen], context="FACES")
work.to_mesh(data)
print("SHELL kept", len(seen), "of", len(faces), "triangles")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
