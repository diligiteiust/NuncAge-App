"""Gives the neck between a shirt's collar and the sharp head the color of the head. Run after neck.py with "lowest".

blender -b --factory-startup -P scripts/collar.py -- clean.glb out.glb front back [white]

"front" and "back" are the heights of the collar's edge there, in meters. Skin and hair of the first head above the line
between them get the color of the new neck. Skin color below it is a mistake on a white shirt: with "white" it turns white.
The throat often has a hole there, so a plain neck is put inside. It reaches from the new head into the shirt.
"""
import sys

import bpy
import numpy as np

source, out, front, back, *white = sys.argv[sys.argv.index("--") + 1:]
front, back = float(front), float(back)
bottom = front - 0.06
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
data = mesh.data
points = np.array([mesh.matrix_world @ v.co for v in data.vertices])
seams = np.array([u.uv for u in data.uv_layers.active.data])


def picture(material):
    shader = next(n for n in data.materials[material].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    image = shader.inputs["Base Color"].links[0].from_node.image
    return image, np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)


def texels(polygon, shape):
    """The dots of the picture on this triangle, and their places in space."""
    height, width = shape[:2]
    corners = seams[list(polygon.loop_indices)] * (width, height) - 0.5
    low, high = np.floor(corners.min(0)).astype(int) - 1, np.ceil(corners.max(0)).astype(int) + 2
    x, y = (a.ravel() for a in np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1])))
    a, b, c = corners
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if abs(area) < 1e-9:
        return None
    v = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
    w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
    share = np.stack([1 - v - w, v, w], 1)
    edge = 1.5 / max(1.0, np.sqrt(abs(area)))  # A little over the edge, so that no line stays between parts.
    ok = share.min(1) > -edge
    return y[ok] % height, x[ok] % width, share[ok] @ points[list(polygon.vertices)]


new_image, new = picture(1)
sharp = [p for p in data.polygons if p.material_index == 1]
low = min(points[v][2] for p in sharp for v in p.vertices)
rim = [p for p in sharp if max(points[v][2] for v in p.vertices) < low + 0.03]
cut = np.array([points[v][:2] for p in sharp for v in p.vertices if points[v][2] < low + 0.002])
middle, reach = (cut.min(0) + cut.max(0)) / 2, (cut.max(0) - cut.min(0)) / 2
found = [new[t[0], t[1], :3] for t in (texels(p, new.shape) for p in rim) if t is not None and len(t[0])]
colors = np.concatenate(found)
skin = colors[(colors[:, 0] > colors[:, 2] + 0.15) & (colors[:, 0] > 0.55)]
tone = np.median(skin, 0)
print("COLLAR head begins at", round(float(low), 3), "middle", middle.round(3), "half size", reach.round(3), "neck color", (tone * 255).round())
image, old = picture(0)
fade = np.ones(old.shape[:2], np.float32)
skins, marks = np.zeros(old.shape[:2], bool), np.zeros(old.shape[:2], bool)
for p in data.polygons:
    if p.material_index or max(points[v][2] for v in p.vertices) < bottom:
        continue
    at = texels(p, old.shape)
    if at is None:
        continue
    rows, columns, places = at
    c = old[rows, columns, :3]
    turn = np.clip(((places[:, 1] - middle[1]) / reach[1] + 1) / 2, 0, 1)
    above = places[:, 2] > front + (back - front) * turn
    blue = c[:, 2] > c[:, 0] + 0.02
    flesh = (c[:, 0] > 0.62) & (c[:, 0] > c[:, 2] + 0.08)
    hair = (c.max(1) < 0.62) & ~blue & (places[:, 2] > back)
    pale = flesh & (places[:, 2] > bottom)
    neck = (pale | hair) & above if white else pale | (hair & above)
    mark = pale & ~above if white else np.zeros(len(c), bool)
    skins[rows[neck], columns[neck]] = True
    marks[rows[mark], columns[mark]] = True
    if not white:  # An open shirt: the skin goes over into the chest's own color.
        fade[rows[neck], columns[neck]] = np.clip((places[neck, 2] - low + 0.09) / 0.08, 0, 1)
marks &= ~skins  # Some parts of the picture are used twice, also by faces that nobody sees.
share = fade[skins][:, None]
old[skins, :3] = tone * share + old[skins, :3] * (1 - share)
old[marks, :3] = (0.93, 0.93, 0.94)
print("COLLAR painted", skins.sum(), "dots of the neck and", marks.sum(), "of the shirt")
image.pixels.foreach_set(old.ravel())
image.update()
image.pack()

# The old neck just under the new head: its outline gives the size of the plain one.
ring = np.array([points[v] for p in data.polygons if not p.material_index for v in p.vertices if low - 0.02 < points[v][2] < low + 0.005])
ring = ring[np.abs(ring[:, :2] - middle).max(1) < 0.12]
small, large = np.percentile(ring[:, :2], 1, axis=0), np.percentile(ring[:, :2], 99, axis=0)
center, half = (small + large) / 2, (large - small) / 2 * 0.97
behind = min(center[1] + half[1], middle[1] + reach[1])
half = np.minimum(half, reach * 0.97)
center = np.array([middle[0], behind - half[1]])
print("COLLAR neck", center.round(3), half.round(3))
flat = new[..., :3].reshape(-1, 3)
dot = np.abs(flat - tone).sum(1).argmin()
spot = ((dot % new.shape[1] + 0.5) / new.shape[1], (dot // new.shape[1] + 0.5) / new.shape[0])
around, rows = 40, 6
places, faces = [], []
for r in range(rows):
    z = low + 0.004 - r / (rows - 1) * (low + 0.004 - front + 0.05)
    for k in range(around):
        angle = 2 * np.pi * k / around
        places.append((center[0] + half[0] * np.cos(angle), center[1] + 0.1 * (low - z) + half[1] * np.sin(angle), z))
        if r:
            a, b = (r - 1) * around + k, (r - 1) * around + (k + 1) % around
            faces += [(a, a + around, b + around), (a, b + around, b)]
tube = bpy.data.meshes.new("Neck")
tube.from_pydata(places, [], faces)
layer = tube.uv_layers.new(name=data.uv_layers.active.name)
layer.data.foreach_set("uv", np.tile(spot, len(tube.loops)))
for material in data.materials:
    tube.materials.append(material)
for p in tube.polygons:
    p.material_index, p.use_smooth = 1, True
neck = bpy.data.objects.new("Neck", tube)
bpy.context.scene.collection.objects.link(neck)
bpy.ops.object.select_all(action="DESELECT")
neck.select_set(True)
mesh.select_set(True)
bpy.context.view_layer.objects.active = mesh
bpy.ops.object.join()
# The old neck often stands out behind the new head. It goes down from the hairline in a slope.
turn = mesh.matrix_world
for v in data.vertices:
    place = turn @ v.co
    if back - 0.01 < place.z < low + 0.02 and abs(place.x - middle[0]) < reach[0] * 1.3:
        place.y = min(place.y, middle[1] + reach[1] + max(0, low - place.z) * 0.9)
        v.co = turn.inverted() @ place
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
