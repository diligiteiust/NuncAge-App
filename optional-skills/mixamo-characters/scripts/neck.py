"""Removes what AssetFurnace leaves of the first head after it put a sharper one on.

blender -b --factory-startup -P scripts/neck.py -- finished.glb out.glb height [lowest]

The first head is cut off straight at this height, in meters. The best place is the edge of the collar.
With "lowest", the sharp head is cut off below that height: for shirts, whose own collar is better than the torn one that
comes with the head.
"""
import sys

import bmesh
import bpy
from mathutils import Vector

source, out, height, *lowest = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
into = mesh.matrix_world.inverted()
work = bmesh.new()
work.from_mesh(mesh.data)
faces = [f for f in work.faces if f.material_index == 0]  # The new head has the second material.
parts = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
up = (into.to_3x3() @ Vector((0, 0, 1))).normalized()
before = len(work.faces)
bmesh.ops.bisect_plane(work, geom=parts, plane_co=into @ Vector((0, 0, float(height))), plane_no=up, clear_outer=True)
if lowest:
    faces = [f for f in work.faces if f.material_index == 1]
    parts = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
    bmesh.ops.bisect_plane(work, geom=parts, plane_co=into @ Vector((0, 0, float(lowest[0]))), plane_no=up, clear_inner=True)
print("MODEL removed", before - len(work.faces), "triangles")
bmesh.ops.triangulate(work, faces=[f for f in work.faces if len(f.verts) > 3])
work.to_mesh(mesh.data)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
