"""Gives a finished character fine strands of hair instead of smooth, shiny clumps. Only the colors change.

blender -b --factory-startup -P scripts/strands.py -- look body.glb <folder> middle,bottom,size
    pictures of the head from the front, both sides and the back: view0.png, view90.png, view180.png, view270.png
furnace.py edit <folder>/view0.png <folder>/new0-.png "<finer hair>"      and the same for the other three
blender -b --factory-startup -P scripts/strands.py -- paint body.glb <folder> middle,bottom,size out.png hair.json
    takes <folder>/fine0.png and so on, and paints them onto the hair. Then put out.png into the model with recolor.py.

middle, bottom and size are the "MODEL face" line of prepare.py. hair.json is places.json of the character; its "eyes" and "mouth"
stay as they are. "strands" says {"kind": "red", "low": 1.55}: one of KINDS in hair.py, and the height where hair ends, in meters.
With "gaps": 1.62 skin above this height at the back of the head becomes hair, where holes in the hair show it.
With "ears": [0.24, 1.2, 1.3] skin stays skin farther than this from the middle (in parts of size)
between these two heights, also where a shadow gives it the color of red hair.
With "front": 0.0 only what lies behind the middle of the head gets new hair, for the fur of an animal's head.
"""
import json
import math
import pathlib
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from hair import looks  # noqa: E402

task, source, folder, frame, *rest = sys.argv[sys.argv.index("--") + 1:]
middle, bottom, size = map(float, frame.split(","))
VIEWS, TILT, DOTS = (0, 90, 180, 270), math.radians(22), 1024
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
data = mesh.data
points = np.array([mesh.matrix_world @ v.co for v in data.vertices])
head = points[points[:, 2] > bottom + size * 0.45]
center = Vector((middle, (head[:, 1].min() + head[:, 1].max()) / 2, bottom + size * 0.52))
wide = size * 1.25
image = next(n for n in data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE").image


def axes(turn):
    """Where a view looks from, and its right and up."""
    a = math.radians(turn)
    back = Vector((math.sin(a) * math.cos(TILT), -math.cos(a) * math.cos(TILT), math.sin(TILT)))
    right = Vector((math.cos(a), math.sin(a), 0))
    return back, right, back.cross(right)


if task == "look":
    for material in data.materials:
        nodes = material.node_tree
        glow = nodes.nodes.new("ShaderNodeEmission")
        nodes.links.new(next(n for n in nodes.nodes if n.type == "TEX_IMAGE").outputs[0], glow.inputs[0])
        nodes.links.new(glow.outputs[0], next(n for n in nodes.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    scene = bpy.context.scene
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale = "ORTHO", wide
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.world = bpy.data.worlds.new("dark")
    scene.world.color = (0, 0, 0)
    scene.render.resolution_x = scene.render.resolution_y = DOTS
    scene.view_settings.view_transform = "Standard"
    for turn in VIEWS:
        back, _, _ = axes(turn)
        camera.location = center + back * 3
        camera.rotation_euler = back.to_track_quat("Z", "Y").to_euler()
        scene.render.filepath = f"{folder}/view{turn}.png"
        bpy.ops.render.render(write_still=True)
    sys.exit()

out, places = rest
places = json.load(open(places))
hair = {"kind": "brown", "low": bottom, **places.get("strands", {})}
scale = 2  # Strands are finer than the dots of the first picture.
image.scale(image.size[0] * scale, image.size[1] * scale)
width, height = image.size
colors = np.empty(width * height * 4, np.float32)
image.pixels.foreach_get(colors)
colors = colors.reshape(height, width, 4)
fine = []
for turn in VIEWS:
    picture = bpy.data.images.load(f"{folder}/fine{turn}.png")
    fine.append(np.array(picture.pixels[:], np.float32).reshape(DOTS, DOTS, 4))
data.calc_loop_triangles()
triangles = [tuple(t.vertices) for t in data.loop_triangles]
tree = BVHTree.FromPolygons([Vector(p) for p in points], triangles)
layer = data.uv_layers.active.data
seams = np.empty(len(layer) * 2, np.float32)
layer.foreach_get("uv", seams)
seams = seams.reshape(-1, 2)
turned = np.array(mesh.matrix_world.to_3x3())
normals = np.array([n.vector for n in data.corner_normals]) @ turned.T
views = [tuple(np.array(v) for v in axes(turn)) for turn in VIEWS]
boxes = [b for eye in places["eyes"] for b in eye.values()] + [places["mouth"]]
shade = np.concatenate([f[f[:, :, 3] > 0.98][:, :3] for f in fine]).mean(0) * 0.75
painted = 0
for t in data.loop_triangles:
    at = points[list(t.vertices)]
    if at[:, 2].max() < hair["low"]:
        continue
    corners = seams[list(t.loops)] * (width, height) - 0.5
    low, high = np.floor(corners.min(0)).astype(int) - 2, np.ceil(corners.max(0)).astype(int) + 3
    x, y = (g.ravel() for g in np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1])))
    a, b, c = corners
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if abs(area) < 1e-9:
        continue
    v = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
    w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
    share = np.stack([1 - v - w, v, w], 1)
    ok = share.min(1) > -2.0 / max(1.0, math.sqrt(abs(area)))
    if not ok.any():
        continue
    x, y, share = x[ok] % width, y[ok] % height, share[ok]
    where, facing = share @ at, share @ normals[list(t.loops)]
    middle_of = at.mean(0)
    flat = np.cross(at[1] - at[0], at[2] - at[0])
    flat = flat / (np.linalg.norm(flat) + 1e-12)
    # Skin that shows between strands at the back of the skull is a gap, and gets hair. Not the ears or the neck.
    high = (middle_of[2] - center.z) / size
    behind = middle_of[2] > hair.get("gaps", 99) and middle_of[1] > center.y + size * (0.05 if high < 0.15 else -0.12 if high < 0.22 else -0.25)
    behind = behind and abs(middle_of[0] - middle) < size * 0.26
    total, weight, open_ = np.zeros((len(x), 3)), np.zeros(len(x)), np.zeros(len(x), bool)
    for (back, right, up), picture in zip(views, fine):
        side = 1 if flat @ back > 0 else -1
        # All of the triangle, because a loose strand may hide a part of the skin below it.
        spots = [middle_of, *(middle_of + (at - middle_of) * 0.9)]
        seen_from_here = [tree.ray_cast(Vector(p + flat * side * 0.001 + back * 0.001), Vector(back))[0] is None for p in spots]
        front, clear = np.clip(facing @ back, 0, 1), all(seen_from_here)
        if clear:  # Some pieces are turned inside out.
            front = np.maximum(front, abs(flat @ back) * 0.5)
        if front.max() < 0.12:
            continue
        if not seen_from_here[0]:
            front = front * 0.02  # Hidden here: only if no other view sees it.
        off = where - np.array(center)
        px, py = (off @ right / wide + 0.5) * DOTS - 0.5, (off @ up / wide + 0.5) * DOTS - 0.5
        px, py = np.clip(px, 0, DOTS - 1.001), np.clip(py, 0, DOTS - 1.001)
        ix, iy = px.astype(int), py.astype(int)
        fx, fy = (px - ix)[:, None], (py - iy)[:, None]
        seen = (picture[iy, ix] * (1 - fx) + picture[iy, ix + 1] * fx) * (1 - fy) + (picture[iy + 1, ix] * (1 - fx) + picture[iy + 1, ix + 1] * fx) * fy
        much = front ** 6 * (seen[:, 3] > 0.98)  # Sharp borders, so that strands of two views don't blur.
        total += seen[:, :3] * much[:, None]
        weight += much
        if clear:
            open_ |= much > 1e-4
    # Where a view shows the place, its picture knows best. Hidden places have to look like hair already.
    is_hair = (where[:, 2] > hair["low"]) & (open_ | looks(hair["kind"], colors[y, x]))
    if hair["kind"] == "navy":  # Light that glows next to the hair.
        is_hair &= colors[y, x, 1] < 0.6
    if hair["kind"] == "silver":  # Headphones and a dark collar next to it.
        is_hair &= colors[y, x, :3].max(-1) > 0.36
    if behind:
        is_hair |= ~looks(hair["kind"], colors[y, x])
    if "ears" in hair:
        side, from_, to = hair["ears"]
        is_hair &= ~((np.abs(where[:, 0] - middle) > side * size) & (where[:, 2] > from_) & (where[:, 2] < to) & (colors[y, x, 2] > colors[y, x, 1] * 0.62))
    fade = np.ones(len(x))
    if "front" in hair:  # Slowly from the old fur into the new one, and never over black ears.
        is_hair &= looks(hair["kind"], colors[y, x])
        fade = np.clip((where[:, 1] - center.y - hair["front"]) / (size * 0.2), 0, 1)
    if flat @ np.array((0, -1, 0)) > 0.1:
        px, py = ((where[:, 0] - middle) / size + 0.5) * 1024, (1 - (where[:, 2] - bottom) / size) * 1024
        for left, top, right_, lower in boxes:
            is_hair &= ~((px > left) & (px < right_) & (py > top) & (py < lower) & (where[:, 1] < center.y))
    deep = is_hair & (weight <= 1e-9) & behind  # No view reaches it, so it gets the plain color of the hair in the dark.
    total[deep], weight[deep] = shade, 1
    good = is_hair & (weight > 1e-9)
    much = fade[good, None]
    colors[y[good], x[good], :3] = total[good] / weight[good, None] * much + colors[y[good], x[good], :3] * (1 - much)
    painted += good.sum()
print("STRANDS painted", painted, "dots of", width, "x", height)
image.pixels.foreach_set(colors.ravel())
image.filepath_raw, image.file_format = out, "PNG"
image.save()
