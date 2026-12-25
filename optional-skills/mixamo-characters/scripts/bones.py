"""Gives the skeleton made by AssetFurnace the names of Mixamo's bones, so all our moves play on it.

blender -b --factory-startup -P scripts/bones.py -- rigged.glb out.glb
"""
import os
import pathlib
import sys

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(os.environ.get("ASSETFURNACE", pathlib.Path.home() / "image-to-3dlab")).expanduser() / "scripts"))
from kimodo_retarget import Z_UP, map_skintokens_to_soma  # noqa: E402

NAMES = {"Hips": "Hips", "Spine1": "Spine", "Spine2": "Spine1", "Chest": "Spine2", "Neck1": "Neck", "Neck2": "Neck", "Head": "Head"}
for side in ("Left", "Right"):
    for theirs, ours in (("Shoulder", "Shoulder"), ("Arm", "Arm"), ("ForeArm", "ForeArm"), ("Hand", "Hand"),
                         ("Leg", "UpLeg"), ("Shin", "Leg"), ("Foot", "Foot"), ("ToeBase", "ToeBase")):
        NAMES[side + theirs] = side + ours
    for i in (1, 2, 3):
        NAMES[f"{side}HandThumb{i}"] = f"{side}HandThumb{i}"
        for finger in ("Index", "Middle", "Ring", "Pinky"):  # Theirs begin inside the palm.
            NAMES[f"{side}Hand{finger}{i + 1}"] = f"{side}Hand{finger}{i}"

source, out = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for action in list(bpy.data.actions):
    bpy.data.actions.remove(action)
bones = rig.data.bones
parents = {b.name: b.parent.name if b.parent else None for b in bones}
heads = {b.name: np.array(rig.matrix_world @ b.head_local) for b in bones}
found, _ = map_skintokens_to_soma(parents, heads, Z_UP)
for bone in list(bones):  # Parents come before their children.
    name = NAMES.get(found.get(bone.name))
    if name and f"mixamorig:{name}" not in bones:
        bone.name = f"mixamorig:{name}"
missing = [n for n in NAMES.values() if f"mixamorig:{n}" not in bones]
print("BONES", len(bones), "missing", missing, "others", [(b.name, b.parent and b.parent.name) for b in bones if ":" not in b.name])
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=False)
