"""Takes pictures of a character's body, to draw clothes on.

blender -b --factory-startup -P scripts/photo.py -- body.glb folder

Writes front.png and back.png. Each shows exactly 2 meters of height, with the floor 0.1 meters
above the lower edge, so a place in the picture is a place on the body.
"""
import sys

import bpy

HEIGHT, FLOOR, SIZE = 2.0, 0.1, (1536, 2048)

body, folder = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=body)
for o in bpy.data.objects:
    if o.type == "ARMATURE":
        o.data.pose_position = "REST"
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "TEXTURE"
scene.display.shading.show_specular_highlight = False
scene.view_settings.view_transform = "Standard"
scene.view_settings.gamma = 1.5  # Workbench is too dark for a drawing.
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new("white")
scene.world.color = (1, 1, 1)
scene.display.shading.background_type = "WORLD"
scene.render.resolution_x, scene.render.resolution_y = SIZE
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = "ORTHO"
camera.data.ortho_scale = HEIGHT  # The longer side of the picture.
for name, y, turn in (("front", -5, 0), ("back", 5, 3.14159265)):
    camera.location = (0, y, HEIGHT / 2 - FLOOR)
    camera.rotation_euler = (1.57079633, 0, turn)
    scene.render.filepath = f"{folder}/{name}.png"
    bpy.ops.render.render(write_still=True)
