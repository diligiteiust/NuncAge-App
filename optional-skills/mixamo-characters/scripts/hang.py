"""Lets things on the belt follow the hips. The automatic skeleton sometimes hangs a pouch on the hand beside it.

blender -b --factory-startup -P scripts/hang.py -- rigged.glb out.glb side top

Everything closer to the middle than "side" and lower than "top" (meters, with the arms stretched out) lets go of the arms
and hands, and follows the hips instead. Run it on the output of bones.py, before prepare.py.
"""
import sys

import bpy

source, out, side, top = sys.argv[sys.argv.index("--") + 1:]
side, top = float(side), float(top)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
moved = 0
for mesh in (o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups):
    names = {g.index: g.name for g in mesh.vertex_groups}
    hips = next(g for g in mesh.vertex_groups if g.name.endswith("Hips"))
    for v in mesh.data.vertices:
        place = mesh.matrix_world @ v.co
        if abs(place.x) > side or place.z > top:
            continue
        arm = [(g.group, g.weight) for g in v.groups if g.weight and any(w in names[g.group] for w in ("Arm", "Hand", "Shoulder"))]
        for group, _ in arm:
            mesh.vertex_groups[group].remove([v.index])
        if arm:
            hips.add([v.index], sum(w for _, w in arm), "ADD")
            moved += 1
rig.data.pose_position = "POSE"
print("HANG", moved, "points")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
