"""Closes empty eye sockets: sets a curved, painted eye into each, on the surface of the face around it.

blender -b --factory-startup -P scripts/eyes.py -- model.glb out.glb face-clean.png middle,bottom,size left,top,right,lower [another eye]

The eyes are cut from the clean face picture. Numbers as in paint.py: the frame of the face picture in meters, and boxes around the eyes in its pixels (1024 wide).
AssetFurnace sometimes makes holes where the eyes are. An eye painted at the bottom of one disappears from the side.
"""
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

source, out, face, frame, *boxes = sys.argv[sys.argv.index("--") + 1:]
middle, bottom, size = map(float, frame.split(","))
UNDER = 0.0012  # Meters behind the surface around it.
STEPS = 24
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
into = mesh.matrix_world.inverted()
points = [mesh.matrix_world @ v.co for v in mesh.data.vertices]
tree = BVHTree.FromPolygons(points, [tuple(p.vertices) for p in mesh.data.polygons])

paint = bpy.data.materials.new("eyes")
paint.use_nodes = True
shader = next(n for n in paint.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
shader.inputs["Roughness"].default_value = 0.5
picture = paint.node_tree.nodes.new("ShaderNodeTexImage")
picture.image = bpy.data.images.load(face)
paint.node_tree.links.new(picture.outputs["Color"], shader.inputs["Base Color"])
mesh.data.materials.append(paint)
work = bmesh.new()
work.from_mesh(mesh.data)
seams = work.loops.layers.uv.active


def terms(x, z):
    return np.stack([np.ones_like(x), x, z, x * x, z * z, x * z], -1)


for box in boxes:
    left, top, right, lower = map(int, box.split(","))
    x0, x1 = (middle + (v / 1024 - 0.5) * size for v in (left, right))
    z0, z1 = (bottom + (1 - v / 1024) * size for v in (lower, top))
    ring = []
    for x in np.linspace(x0, x1, 40):  # The face just below the eye and at its sides. Above it there may be hair.
        ring += [(x, z0 - d) for d in (0.0, 0.002, 0.004)]
    for z in np.linspace(z0, z1, 20):
        ring += [(x0 - 0.001, z), (x1 + 0.001, z)]
    for x in np.linspace(x0, x1, 40):
        ring.append((x, z1))
    hits = [(x, z, tree.ray_cast(Vector((x, -5, z)), Vector((0, 1, 0)))[0]) for x, z in ring]
    hits = np.array([(x, z, h.y) for x, z, h in hits if h])
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    ok = np.ones(len(hits), bool)
    for _ in range(5):  # Without strands of hair and points that already lie in the socket.
        fit = np.linalg.lstsq(terms((hits[ok, 0] - cx) * 100, (hits[ok, 1] - cz) * 100), hits[ok, 2], rcond=None)[0]
        off = np.abs(terms((hits[:, 0] - cx) * 100, (hits[:, 1] - cz) * 100) @ fit - hits[:, 2])
        ok = off < max(0.0015, 1.5 * np.median(off))
    grid = {}
    for i in range(STEPS + 1):
        for j in range(STEPS + 1):
            a, b = i / STEPS * 2 - 1, j / STEPS * 2 - 1
            if a * a + b * b > 1.08:  # An ellipse, so that no corner sticks out.
                continue
            x, z = cx + a * (x1 - x0) / 2, cz + b * (z1 - z0) / 2
            y = float((terms(np.array([(x - cx) * 100]), np.array([(z - cz) * 100])) @ fit)[0]) + UNDER
            grid[i, j] = work.verts.new(into @ Vector((x, y, z)))
    for i, j in list(grid):
        corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        if not all(c in grid for c in corners):
            continue
        new = work.faces.new([grid[c] for c in corners])
        new.material_index, new.smooth = len(mesh.data.materials) - 1, True
        for loop in new.loops:
            q = mesh.matrix_world @ loop.vert.co
            loop[seams].uv = ((q.x - middle) / size + 0.5, (q.z - bottom) / size)
    print("EYES", len(grid), "points; ring", ok.sum(), "of", len(ok))
work.to_mesh(mesh.data)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
