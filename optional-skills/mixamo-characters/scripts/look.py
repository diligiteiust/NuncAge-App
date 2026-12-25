"""Takes pictures of a model at each step, without an app: from the front, both slanted sides, and the back.

blender -b --factory-startup -P scripts/look.py -- <picture name start> <middle height> <visible height> model.glb [width]

Heights in meters. Whole body: 0.95 2.1. Head: the "MODEL face" bottom + size / 2, and size * 1.7. Shows the colors without light.
Writes <start>0.png, 1, 2, 3 for 0, 50, 120 and 180 degrees.
"""
import math
import sys

import bpy

start, middle, tall, model, *width = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)
for o in bpy.data.objects:
    if o.type == "ARMATURE":
        o.data.pose_position = "REST"
        o.hide_render = True
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
shading = scene.display.shading
shading.light, shading.color_type, shading.background_type = "FLAT", "TEXTURE", "WORLD"
scene.view_settings.view_transform = "Standard"
scene.world = bpy.data.worlds.new("world")
scene.world.color = (0.3, 0.35, 0.45)
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type, camera.data.ortho_scale = "ORTHO", float(tall)
scene.render.resolution_x, scene.render.resolution_y = int(width[0]) if width else 700, 900
for i, turn in enumerate((0, 50, 120, 180)):
    a = math.radians(turn)
    camera.location = (math.sin(a) * 5, -math.cos(a) * 5, float(middle))
    camera.rotation_euler = (math.pi / 2, 0, a)
    scene.render.filepath = f"{start}{i}.png"
    bpy.ops.render.render(write_still=True)
