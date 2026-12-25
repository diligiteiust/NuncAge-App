"""Prepares a thing that doesn't bend, such as a bow, for a character's hand or back.

blender -b --factory-startup -P scripts/gear.py -- item.glb out.glb height grip_x,grip_y,grip_z turn [cut]

Height is in meters. The grip, in the item's own numbers, becomes the middle of the new file.
Turn is in degrees around the upright axis. `cut` removes a stiff bow string: x,z means all
points further right than x and less than z away from the middle.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

TRIANGLES = 10_000

args = sys.argv[sys.argv.index("--") + 1:]
source, out, height = args[0], args[1], float(args[2])
grip = Vector(map(float, args[3].split(",")))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
item = next(o for o in bpy.data.objects if o.type == "MESH")
item.data.transform(item.matrix_world)
item.parent = None
item.matrix_world = Matrix()
if len(args) > 5:
    x, z = map(float, args[5].split(","))
    work = bmesh.new()
    work.from_mesh(item.data)
    away = [v for v in work.verts if v.co.x > x and abs(v.co.z) < z]
    print("GEAR cut points", len(away))
    bmesh.ops.delete(work, geom=away, context="VERTS")
    work.to_mesh(item.data)
    work.free()
tall = [v.co.z for v in item.data.vertices]
size = height / (max(tall) - min(tall))
item.data.transform(Matrix.Rotation(math.radians(float(args[4])), 4, "Z") @ Matrix.Scale(size, 4) @ Matrix.Translation(-grip))
for material in item.data.materials:
    nodes = material.node_tree
    shader = next(n for n in nodes.nodes if n.type == "BSDF_PRINCIPLED")
    for socket in shader.inputs:
        if socket.name != "Base Color":
            for link in list(socket.links):
                nodes.links.remove(link)
    shader.inputs["Metallic"].default_value = 0
    shader.inputs["Base Color"].links[0].from_node.image.scale(1024, 1024)
for o in list(bpy.data.objects):
    if o != item:
        bpy.data.objects.remove(o)
faces = len(item.data.loop_triangles) or sum(len(p.vertices) - 2 for p in item.data.polygons)
if faces > TRIANGLES:
    bpy.context.view_layer.objects.active = item
    # Meshy cuts the surface along the edges of its picture. Joined, the pieces can't come apart.
    work = bmesh.new()
    work.from_mesh(item.data)
    bmesh.ops.remove_doubles(work, verts=work.verts, dist=0.00001)
    work.to_mesh(item.data)
    work.free()
    lighter = item.modifiers.new("lighter", "DECIMATE")
    lighter.ratio = TRIANGLES / faces
    bpy.ops.object.modifier_apply(modifier="lighter")
points = [v.co for v in item.data.vertices]
print("GEAR triangles", faces, "to", len(item.data.polygons))
print("GEAR from", [round(min(p[i] for p in points), 3) for i in range(3)], "to", [round(max(p[i] for p in points), 3) for i in range(3)])
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="WEBP", export_image_quality=88)
