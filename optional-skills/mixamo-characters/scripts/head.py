"""Puts the sharp head of one AssetFurnace build on the body of another build of the same character.

blender -b --factory-startup -P scripts/head.py -- body.glb head.glb out.glb cut [forward] [up]

For when one build has the better body and another one the better head. The first head of the body is cut off at "cut"
(meters), as in neck.py. "forward" and "up" move the head, in meters.
"""
import sys

import bmesh
import bpy
from mathutils import Vector

body_path, head_path, out, cut, *move = sys.argv[sys.argv.index("--") + 1:]
forward, up = (list(map(float, move)) + [0, 0])[:2]
bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    mesh = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    mesh.data.transform(mesh.matrix_world)
    mesh.parent, mesh.matrix_world = None, mesh.matrix_world.Identity(4)
    return mesh


def keep(mesh, material):
    """Leaves only the faces of one material. The second one is the sharp head."""
    work = bmesh.new()
    work.from_mesh(mesh.data)
    places = [v.co.copy() for f in work.faces if f.material_index == 1 for v in f.verts]
    bmesh.ops.delete(work, geom=[f for f in work.faces if f.material_index != material], context="FACES")
    if material == 0:
        everything = list(work.verts) + list(work.edges) + list(work.faces)
        bmesh.ops.bisect_plane(work, geom=everything, plane_co=(0, 0, float(cut)), plane_no=(0, 0, 1), clear_outer=True)
        bmesh.ops.triangulate(work, faces=[f for f in work.faces if len(f.verts) > 3])
    work.to_mesh(mesh.data)
    return [Vector(f(p[i] for p in places) for i in range(3)) for f in (min, max)]


body, head = load(body_path), load(head_path)
low, high = keep(body, 0)
head_low, head_high = keep(head, 1)
# The same middle from the sides, the same top, and the face at the same depth (the front is -y).
shift = Vector(((low.x + high.x - head_low.x - head_high.x) / 2, low.y - head_low.y - forward, high.z - head_high.z + up))
head.data.transform(head.matrix_world.Translation(shift))
print("MODEL head moved by", tuple(round(x, 4) for x in shift))
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
head.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
bpy.ops.object.material_slot_remove_unused()
print("MODEL materials", [m.name for m in body.data.materials])
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True)
