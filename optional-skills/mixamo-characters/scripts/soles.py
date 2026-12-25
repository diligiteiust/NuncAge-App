"""Makes thick soles thinner. AssetFurnace often draws platforms under flat boots.

blender -b --factory-startup -P scripts/soles.py -- rigged.glb out.glb top thickness height

Everything below "top" (meters) is pressed to "thickness", and the rest of the body comes down with it. Then the whole
character is made "height" tall again. The bones move with the skin.
"""
import sys

import bpy
from mathutils import Vector

source, out, *numbers = sys.argv[sys.argv.index("--") + 1:]
top, thickness, height = map(float, numbers)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
places = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
floor = min(p.z for p in places)
tall = max(p.z for p in places) - floor
size = height / (tall - top + thickness)


def move(place):
    z = place.z - floor
    z = z * thickness / top if z < top else z - top + thickness
    return Vector((place.x * size, place.y * size, z * size))


for o in meshes:
    back = o.matrix_world.inverted()
    for v in o.data.vertices:
        v.co = back @ move(o.matrix_world @ v.co)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
back = rig.matrix_world.inverted()
for bone, head, tail, roll in [(b, b.head.copy(), b.tail.copy(), b.roll) for b in rig.data.edit_bones]:
    bone.use_connect = False
    # Only the place of a joint moves. Its direction stays, because the moves count on it.
    new = back @ move(rig.matrix_world @ head)
    bone.head, bone.tail, bone.roll = new, new + (tail - head), roll
bpy.ops.object.mode_set(mode="OBJECT")
rig.data.pose_position = "POSE"
print("MODEL soles", round(top, 3), "->", thickness, "size", round(size, 3))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
