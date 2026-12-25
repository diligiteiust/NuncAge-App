"""Fits a piece of clothing from Meshy to a character's body.

blender -b --factory-startup -P scripts/fit.py -- body.glb item.glb left,bottom,right,top out_folder name hair_color[@lowest] [triangles]

The box is where the piece is on the body, in meters, read from the drawing on photo.py's
picture. Writes <name>.glb with the body's bones and <name>.hide, one bit for each of the
body's triangles that the piece covers. <name>.places holds the middles of these triangles.
"""
import heapq
import json
import pathlib
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from hair import is_hair, wanted  # noqa: E402

body_file, item_file, box, folder, name, hair = sys.argv[sys.argv.index("--") + 1:][:6]
rest = sys.argv[sys.argv.index("--") + 7:]
triangles = int(rest[0]) if rest and rest[0].isdigit() else 14_000
left, bottom, right, top = map(float, box.split(","))
TEXTURE = 1024
options = dict(a[2:].split("=") for a in sys.argv if a.startswith("--") and "=" in a)
# Between skin and cloth, in meters. Pieces worn over others need more: --gap=0.014
GAP = float(options.get("gap", 0.006))
# Skirts and coats: loose around the legs, and moving with them fully this far below the hips.
HANGS = float(options.get("hangs", 0))
# This much skin stays under the edge of the cloth.
EDGE = float(options.get("edge", 0.05 if HANGS else 0.03))


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def places(mesh):
    out = np.empty(len(mesh.data.vertices) * 3)
    mesh.data.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def place(mesh, points):
    mesh.data.vertices.foreach_set("co", points.ravel())
    mesh.data.update()


def alone(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def freeze(o):
    alone(o)
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
new = load(body_file)
rig = next(o for o in new if o.type == "ARMATURE")
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
body = next(o for o in new if o.type == "MESH" and o.vertex_groups)
skin = body.copy()  # Without hair and tail: clothes follow the skin.
skin.data = body.data.copy()
bpy.context.scene.collection.objects.link(skin)
skin.modifiers.clear()
freeze(skin)

cloth = next(o for o in load(item_file) if o.type == "MESH")
freeze(cloth)
alone(cloth)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.00001)
bpy.ops.object.mode_set(mode="OBJECT")

# --- Where are hair and tail? ---
color, _, lowest = hair.partition("@")
like = wanted(color)
shader = next(n for n in skin.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
image = shader.inputs["Base Color"].links[0].from_node.image
width, height = image.size
pixels = np.array(image.pixels[:]).reshape(height, width, 4)
uvs = skin.data.uv_layers.active.data
names = [g.name for g in skin.vertex_groups]
other = np.zeros(len(skin.data.vertices), bool)
arm = np.zeros(len(skin.data.vertices), bool)  # prepare.py freed the hair from the arms.
for v in skin.data.vertices:
    main = max(v.groups, key=lambda g: g.weight, default=None)
    other[v.index] = main is not None and (names[main.group].startswith("Tail") or names[main.group] == "mixamorig:Head")
    arm[v.index] = main is not None and "Arm" in names[main.group]
for loop in skin.data.loops:
    if skin.data.vertices[loop.vertex_index].co.z > float(lowest or 0) and not arm[loop.vertex_index]:
        u, v = uvs[loop.index].uv
        if is_hair(pixels[int(v % 1 * (height - 1)), int(u % 1 * (width - 1)), :3], like):
            other[loop.vertex_index] = True
corners = places(skin)
faces = [tuple(p.vertices) for p in skin.data.polygons]
skin_faces = [f for f in faces if not any(other[i] for i in f)]
print("FIT skin triangles", len(skin_faces), "of", len(faces))
if "--check" in sys.argv:  # A picture of what counts as skin.
    for part, keep_part, away in (("skin", skin_faces, 0), ("other", [f for f in faces if any(other[i] for i in f)], 1)):
        m = bpy.data.meshes.new(part)
        m.from_pydata([tuple(c) for c in corners], [], keep_part)
        o = bpy.data.objects.new(part, m)
        o.location.x = away
        bpy.context.scene.collection.objects.link(o)
    for o in (body, skin, cloth):
        o.hide_render = True
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(scene.camera)
    scene.camera.data.type, scene.camera.data.ortho_scale = "ORTHO", 2
    scene.camera.location, scene.camera.rotation_euler = (0.5, -5, 0.9), (1.5708, 0, 0)
    scene.render.resolution_x = scene.render.resolution_y = 1000
    scene.render.filepath = f"{folder}/check.png"
    bpy.ops.render.render(write_still=True)
    sys.exit()

# --- Size and place, from the drawing ---
points = places(cloth)
low, high = points.min(0), points.max(0)
size = (right - left) / (high[0] - low[0])
by_height = (top - bottom) / (high[2] - low[2])
print("FIT size", round(size, 4), "by height it would be", round(by_height, 4))
if HANGS and abs(by_height / size - 1) > 0.05:  # Meshy made the skirt wider or narrower than drawn.
    size = by_height
points = (points - (low + high) / 2) * size + ((left + right) / 2, 0, (bottom + top) / 2)
if "cut" in options:  # Leaves out all above this height, such as loose straps.
    place(cloth, points)
    work = bmesh.new()
    work.from_mesh(cloth.data)
    bmesh.ops.delete(work, geom=[v for v in work.verts if v.co.z > float(options["cut"])], context="VERTS")
    work.to_mesh(cloth.data)
    work.free()
    points = places(cloth)

joint = {b.name.removeprefix("mixamorig:"): np.array(rig.matrix_world @ b.head_local) for b in rig.data.bones}
used = corners[np.unique(np.array(skin_faces))]


def follow(points, line, reach):
    """Shifts a tube of cloth, front to back only, until it is centered on the body part inside it.

    `line` gives the part's joints. Returns the shift and how much each point belongs to it.
    """
    shift, share = np.zeros(len(points)), np.zeros(len(points))
    centers, along_all = [], []
    total = 0
    for a, b in zip(line, line[1:]):
        axis = b - a
        length = np.linalg.norm(axis[[0, 2]])
        axis = axis[[0, 2]] / length
        for part in np.linspace(0, 1, 7)[:-1] if b is not line[-1] else np.linspace(0, 1, 7):
            at = a[[0, 2]] + axis * length * part

            def slice_middle(cloud):
                off = cloud[:, [0, 2]] - at
                near = (np.abs(off @ axis) < 0.02) & (np.abs(off @ [-axis[1], axis[0]]) < reach)
                ys = cloud[near, 1]
                return (ys.min() + ys.max()) / 2 if len(ys) > 8 else None

            cloth_y, skin_y = slice_middle(points), slice_middle(used)
            if cloth_y is not None and skin_y is not None:
                centers.append(skin_y - cloth_y)
                along_all.append((total + length * part, at))
        total += length
    if not centers:
        return None
    spots = np.array([at for _, at in along_all])
    apart = np.linalg.norm(points[:, None][:, :, [0, 2]] - spots[None], axis=2)
    near = np.exp(-(apart / 0.04) ** 2) + 1e-12
    return (near * np.array(centers)).sum(1) / near.sum(1), apart.min(1)


def sides(*names):
    return [[joint[f"{s}{n}"] for n in names] for s in ("Left", "Right")]


if top < joint["LeftLeg"][2] + 0.1:  # Boots and shoes.
    chains, reaches = sides("UpLeg", "Leg", "Foot"), (0.09, 0.09)
else:
    chains = [[joint["Neck"], joint["Hips"]], *sides("Arm", "ForeArm", "Hand")]
    reaches = (0.2, 0.08, 0.08)
results = [follow(points, line, reach) for line, reach in zip(chains, reaches)]
apart = np.array([np.full(len(points), 9.0) if r is None else r[1] for r in results])
if len(chains) == 3 and results[0]:
    apart[0] = np.maximum(0, np.abs(points[:, 0] - joint["Hips"][0]) - 0.10)  # The torso is wide.
results = [r or (np.zeros(len(points)), None) for r in results]
near = np.exp(-(apart / 0.05) ** 2) + 1e-12
move = (near * np.array([r[0] for r in results])).sum(0) / near.sum(0)
print("FIT front to back", move.min().round(3), "to", move.max().round(3))
points[:, 1] += move
place(cloth, points)

if "--open" in sys.argv:  # Meshy closes long skirts below with a lid. It lies inside the ring of the hem.
    work = bmesh.new()
    work.from_mesh(cloth.data)
    work.normal_update()
    lowest_point = points[:, 2].min()
    hem = points[(points[:, 2] < lowest_point + 0.08) & (np.abs(points[:, 0] - joint["Hips"][0]) < 0.4)]
    middle_xy = (hem[:, :2].min(0) + hem[:, :2].max(0)) / 2
    parts_of = lambda xy: (np.degrees(np.arctan2(xy[:, 1] - middle_xy[1], xy[:, 0] - middle_xy[0])) // 10).astype(int) + 18
    rim = np.zeros(37)
    np.maximum.at(rim, parts_of(hem[:, :2]), np.linalg.norm(hem[:, :2] - middle_xy, axis=1))
    lid = []
    for f in work.faces:
        c = f.calc_center_median()
        if c.z < lowest_point + 0.08 and abs(f.normal.z) > 0.6:
            xy = np.array([[c.x, c.y]])
            if np.linalg.norm(xy - middle_xy) < rim[parts_of(xy)[0]] - 0.02:
                lid.append(f)
    print("FIT lid", len(lid), "of", len(work.faces))
    bmesh.ops.delete(work, geom=lid, context="FACES")
    work.to_mesh(cloth.data)
    work.free()

# --- Colors past the edges of each part of the texture, or white lines show along the seams ---
shader = next(n for n in cloth.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
paint = shader.inputs["Base Color"].links[0].from_node.image
wide, tall = paint.size
colors = np.array(paint.pixels[:], np.float32).reshape(tall, wide, 4)
cloth.data.calc_loop_triangles()
uv = np.zeros(len(cloth.data.loops) * 2, np.float32)
cloth.data.uv_layers.active.data.foreach_get("uv", uv)
three = np.zeros(len(cloth.data.loop_triangles) * 3, np.int32)
cloth.data.loop_triangles.foreach_get("loops", three)
three = uv.reshape(-1, 2)[three].reshape(-1, 3, 2)
painted = np.zeros((tall, wide), bool)
STEPS = 8
for a in range(STEPS + 1):
    for b in range(STEPS + 1 - a):
        spot = (three * np.array([a, b, STEPS - a - b])[None, :, None] / STEPS).sum(1) % 1
        painted[(spot[:, 1] * (tall - 1)).astype(int), (spot[:, 0] * (wide - 1)).astype(int)] = True
# The outermost dots of a part are often mixed with the white around it, so they count as free,
# except in parts so small that nothing else would be left.
def spread(mask, times, join):
    for _ in range(times):
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            mask = join(mask, np.roll(mask, step, axis))
    return mask


inner = spread(painted, 3, np.logical_and)
painted = inner | painted & ~spread(inner, 5, np.logical_or)
# Every free dot gets the color of the closest part: fewer triangles means that some reach far out.
row, column = np.where(painted, np.arange(tall)[:, None], -1), np.where(painted, np.arange(wide)[None], -1)
far = np.where(painted, 0.0, np.inf)
step = max(wide, tall) // 2
ys, xs = np.mgrid[0:tall, 0:wide]
while step:
    for dy in (-step, 0, step):
        for dx in (-step, 0, step):
            r, c = np.roll(row, (dy, dx), (0, 1)), np.roll(column, (dy, dx), (0, 1))
            distance = np.where(r < 0, np.inf, (r - ys) ** 2.0 + (c - xs) ** 2.0)
            nearer = distance < far
            row[nearer], column[nearer], far[nearer] = r[nearer], c[nearer], distance[nearer]
    step //= 2
colors = colors[row, column]
paint.pixels[:] = colors.ravel()
paint.update()

# --- Fewer triangles ---
alone(cloth)
less = cloth.modifiers.new("less", "DECIMATE")
less.ratio = min(1, triangles / len(cloth.data.polygons))
bpy.ops.object.modifier_apply(modifier=less.name)

# --- No cloth inside the body ---
tree = BVHTree.FromPolygons([Vector(c) for c in corners], skin_faces)
# Meshy closes the openings with walls inside. They cross the body and have cloth around them.
# Cloth that is only too tight is the outermost layer: it stays, and is moved out below.
part_at = KDTree(len(used_index := [i for i in range(len(corners)) if not other[i]]))
for i in used_index:
    part_at.insert(Vector(corners[i]), i)
part_at.balance()
near_part = lambda p: names[max(skin.data.vertices[part_at.find(p)[1]].groups, key=lambda g: g.weight).group]
around = BVHTree.FromObject(cloth, bpy.context.evaluated_depsgraph_get())
walls, below = set(), {}
for i, p in enumerate(places(cloth)):
    at, normal, _, distance = tree.find_nearest(Vector(p), 0.3)
    below[i] = -(Vector(p) - at).dot(normal) if at is not None else 0
    if below[i] > 0.004 and around.ray_cast(Vector(p) + normal * 0.008, normal, 0.3)[0] is None:
        below[i] = 0
    # With --folds, such as a hood on a cape: cloth along the skin is no wall, even with cloth over it.
    if "--folds" in sys.argv and at is not None and abs(cloth.data.vertices[i].normal.dot(normal)) > 0.6:
        below[i] = 0
    if "--open" in sys.argv and p[2] < joint["Hips"][2] - 0.08:
        below[i] = 0  # A long skirt that a leg goes through. The leg is hidden anyway.
    if distance is not None and distance > 0.025 and below[i] > 0.02:
        walls.add(i)
work = bmesh.new()
work.from_mesh(cloth.data)
work.verts.ensure_lookup_table()
if "--folds" in sys.argv:  # Walls are broad. A narrow strip is the rim of a sash or a collar.
    for _ in range(2):
        walls = {i for i in walls if sum(e.other_vert(work.verts[i]).index in walls for e in work.verts[i].link_edges) > 0.7 * len(work.verts[i].link_edges)}
    # The lids of a collar and of wide sleeves are what lies deep inside the neck and the wrists.
    for i, p in enumerate(places(cloth)):
        at, normal, _, _ = tree.find_nearest(Vector(p), 0.05)
        if at is not None:
            deep, part = -(Vector(p) - at).dot(normal), near_part(Vector(p))
            throat = abs(p[0] - joint["Neck"][0]) < 0.045 and p[2] > joint["Neck"][2] - 0.02 and p[1] < joint["Neck"][1]
            if deep > (0.002 if p[1] < joint["Neck"][1] else 0.012) and ("Neck" in part or throat) or deep > 0.012 and ("Hand" in part or "ForeArm" in part):
                walls.add(i)
                below[i] = 0  # Ends here.
        out = Vector((p[0] - joint["Neck"][0], p[1] - joint["Neck"][1], 0))
        if abs(p[2] - joint["Neck"][2]) < 0.06 and 0.001 < out.length < 0.045 and p[1] < joint["Neck"][1] and cloth.data.vertices[i].normal.z > 0.3:
            # A floor with the collar standing around it.
            if around.ray_cast(Vector(p) + Vector((0, 0, 0.006)) + out.normalized() * 0.002, out.normalized(), 0.05)[0] is not None:
                walls.add(i)
                below[i] = 0
todo = [i for i in walls if below[i] > 0]
while todo:  # The rest of each wall, up to the skin.
    for e in work.verts[todo.pop()].link_edges:
        for v in e.verts:
            if v.index not in walls and below[v.index] > 0.004:
                walls.add(v.index)
                todo.append(v.index)
wall_points = [work.verts[i] for i in walls]
bmesh.ops.delete(work, geom=wall_points, context="VERTS")
work.to_mesh(cloth.data)
work.free()
print("FIT removed points of inner walls", len(walls))

# Fitted pieces that this one is worn over, such as --over=blouse/wren.glb,sweater/wren.glb
layers = [(tree, GAP)]
for path in filter(None, options.get("over", "").split(",")):
    under = next(o for o in load(path) if o.type == "MESH" and o.vertex_groups)
    freeze(under)
    layers.append((BVHTree.FromObject(under, bpy.context.evaluated_depsgraph_get()), 0.005))
    bpy.data.objects.remove(under)
REACH = 0.03
hips = joint["Hips"]
limb = [any(part in names[max(v.groups, key=lambda g: g.weight).group] for part in ("Arm", "Hand")) for v in skin.data.vertices]
torso = BVHTree.FromPolygons([Vector(c) for c in corners], [f for f in skin_faces if not any(limb[i] for i in f)])


def beside_hips(p):
    """Skin around the hips lies this way and this far out. The hem of a shirt there points in all directions."""
    if not HANGS or not -0.12 < p[2] - hips[2] < 0.16 or abs(p[0] - hips[0]) > 0.24:
        return None
    way = Vector((p[0] - hips[0], p[1] - hips[1], 0))
    far = way.length
    if far < 0.01:
        return None
    way.normalize()
    hit = torso.ray_cast(Vector((hips[0], hips[1], p[2])) + way * 0.26, -way, 0.26)[0]
    return None if hit is None else (way, 0.26 - (Vector((hips[0], hips[1], p[2])) + way * 0.26 - hit).length - far)


for turn in range(12):
    points = places(cloth)
    push, outward = np.zeros_like(points), np.zeros_like(points)
    for i, p in enumerate(points):
        beside = beside_hips(p)
        if beside:
            outward[i] = beside[0]
            push[i] = np.array(beside[0]) * max(0, beside[1] + GAP)
            continue
        for layer, gap in layers:
            at, normal, _, _ = layer.find_nearest(Vector(p), 0.06)
            if at is None or (layer is not tree and outward[i].any() and normal.dot(Vector(outward[i])) < 0.2):
                continue  # The inner side of the cloth below.
            if not outward[i].any():
                outward[i] = normal
            missing = gap - (Vector(p) - at).dot(normal)
            if missing > np.linalg.norm(push[i]):
                push[i] = np.array(normal) * missing
    deep = np.linalg.norm(push, axis=1)
    print("FIT inside the body", int((deep > GAP).sum()), "of", len(points), "deepest", round(float(deep.max()), 3))
    inside = np.where(deep > 0.0005)[0]
    if not len(inside):
        break
    # Everything near moves along, so the inner and outer side of the cloth keep their distance.
    find = KDTree(len(inside))
    for i in inside:
        find.insert(Vector(points[i]), int(i))
    find.balance()
    moved = np.zeros_like(points)
    for i, p in enumerate(points):
        best = 0
        for _, j, distance in find.find_range(Vector(p), REACH):
            strength = deep[j] * (1 - (distance / REACH) ** 2) ** 2
            if strength > best and (outward[i] @ outward[j] > 0.3 or not outward[i].any()):
                best, moved[i] = strength, push[j] / deep[j] * strength
    place(cloth, points + moved)

if "close" in options:  # Skirts lie close around the hips down to this height, so tops fit over them.
    level = float(options["close"])
    points = places(cloth)
    for i, p in enumerate(points):
        share = max(0, min(1, (p[2] - level + 0.09) / 0.09))
        at, normal, _, distance = torso.find_nearest(Vector(p), 0.2)
        if share and at is not None and (Vector(p) - at).dot(normal) > GAP + 0.002:
            points[i] += (np.array(at + (Vector(p) - at).normalized() * (GAP + 0.002)) - p) * share * share * (3 - 2 * share)
    place(cloth, points)

if "patch" in options:  # Cloth under the arms, where sleeves that were drawn hanging down leave a gap.
    clothed = places(cloth)
    uv_of = {}
    for loop in cloth.data.loops:
        uv_of.setdefault(loop.vertex_index, tuple(cloth.data.uv_layers.active.data[loop.index].uv))
    closest = KDTree(len(clothed))
    for i in uv_of:
        closest.insert(Vector(clothed[i]), i)
    closest.balance()
    pits = [joint[side + "Arm"] * [1, 1, 1] - [0, 0, 0.07] for side in ("Left", "Right")]
    work = bmesh.new()
    work.from_mesh(cloth.data)
    layer = work.loops.layers.uv.active
    made, count = {}, 0
    for f in skin_faces:
        center = corners[list(f)].mean(0)
        if min(np.linalg.norm(center - pit) for pit in pits) > float(options["patch"]) or center[2] > pits[0][2] + 0.05:
            continue
        for i in f:
            if i not in made:
                made[i] = work.verts.new(Vector(corners[i]) + skin.data.vertices[i].normal * min(GAP, 0.006))
        new = work.faces.new([made[i] for i in f])
        new.smooth = True
        color_at = uv_of[closest.find(Vector(center))[1]]
        for loop in new.loops:
            loop[layer].uv = color_at
        count += 1
    work.to_mesh(cloth.data)
    work.free()
    print("FIT patch under the arms", count)

# --- Bones ---
keep = bpy.data.meshes.new("skin")
keep.from_pydata([tuple(c) for c in corners], [], skin_faces)
source = bpy.data.objects.new("source", keep)
bpy.context.scene.collection.objects.link(source)
for g in skin.vertex_groups:
    source.vertex_groups.new(name=g.name)
for v in skin.data.vertices:
    for g in v.groups:
        source.vertex_groups[g.group].add([v.index], g.weight, "REPLACE")
cloth.vertex_groups.clear()
for g in skin.vertex_groups:
    cloth.vertex_groups.new(name=g.name)
alone(cloth)
copy = cloth.modifiers.new("weights", "DATA_TRANSFER")
copy.object = source
copy.use_vert_data = True
copy.data_types_verts = {"VGROUP_WEIGHTS"}
copy.vert_mapping = "POLYINTERP_NEAREST"
bpy.ops.object.modifier_apply(modifier=copy.name)
bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=6)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
sleeve = set()
if HANGS:  # Wide sleeves follow the forearm, never the fingers, nor the hip that they hang next to.
    index = {g.name: g.index for g in cloth.vertex_groups}
    share_of = lambda v, *parts: sum(g.weight for g in v.groups if any(p in cloth.vertex_groups[g.group].name for p in parts))
    links_of = [[] for _ in cloth.data.vertices]
    for e in cloth.data.edges:
        links_of[e.vertices[0]].append(e.vertices[1])
        links_of[e.vertices[1]].append(e.vertices[0])
    for side_name in ("Left", "Right"):
        elbow = joint[side_name + "ForeArm"][0] - hips[0]
        beyond = lambda v: (v.co.x - hips[0]) / elbow > 0.75
        todo = [v.index for v in cloth.data.vertices if beyond(v) and share_of(v, side_name + "ForeArm", side_name + "Hand") > 0.6]
        found_now = set(todo)
        while todo:
            for j in links_of[todo.pop()]:
                if j not in found_now and beyond(cloth.data.vertices[j]):
                    found_now.add(j)
                    todo.append(j)
        # Below the elbow nothing joins a sleeve to the rest, so its lower corner may reach far in.
        level = joint[side_name + "ForeArm"][2] - 0.03
        todo = [i for i in found_now if cloth.data.vertices[i].co.z < level]
        while todo:
            for j in links_of[todo.pop()]:
                v = cloth.data.vertices[j]
                if j not in found_now and v.co.z < level and (v.co.x - hips[0]) / elbow > 0.3:
                    found_now.add(j)
                    todo.append(j)
        for i in found_now:
            v = cloth.data.vertices[i]
            upper = sum(g.weight for g in v.groups if cloth.vertex_groups[g.group].name == f"mixamorig:{side_name}Arm")
            for g in list(v.groups):
                cloth.vertex_groups[g.group].add([i], 0, "REPLACE")
            cloth.vertex_groups[index[f"mixamorig:{side_name}Arm"]].add([i], upper, "REPLACE")
            cloth.vertex_groups[index[f"mixamorig:{side_name}ForeArm"]].add([i], 1 - upper, "REPLACE")
        sleeve |= found_now
    print("FIT sleeve points", len(sleeve))
if HANGS:  # Below the hips, skirts hang around both legs instead of following each.
    index = {g.name: g.index for g in cloth.vertex_groups}
    start = joint["LeftUpLeg"][2] + 0.04
    middle, side = joint["Hips"][0], abs(joint["LeftUpLeg"][0] - joint["Hips"][0])
    smooth = lambda t: (lambda c: c * c * (3 - 2 * c))(max(0, min(1, t)))
    knee = joint["LeftLeg"][2]
    for v in cloth.data.vertices:
        names_of = [cloth.vertex_groups[g.group].name for g in v.groups if g.weight > 0.3]
        if v.co.z > start or v.index in sleeve or any("Arm" in n or "Hand" in n for n in names_of):
            continue
        down = smooth((start - v.co.z) / HANGS)
        left_share = smooth((v.co.x - middle) / (side * 4) + 0.5)
        calf = 0.8 * smooth((knee + 0.05 - v.co.z) / 0.25)  # Long skirts follow the lower legs when knees bend.
        wanted_now = {"Hips": 1 - 0.9 * down}
        for name_of, share in (("Left", left_share), ("Right", 1 - left_share)):
            wanted_now[name_of + "UpLeg"] = 0.9 * down * share * (1 - calf)
            wanted_now[name_of + "Leg"] = 0.9 * down * share * calf
        blend = smooth((start - v.co.z) / 0.08)
        now = {g.group: g.weight * (1 - blend) for g in v.groups}
        for bone, weight in wanted_now.items():
            i = index["mixamorig:" + bone]
            now[i] = now.get(i, 0) + weight * blend
        for i, weight in now.items():
            cloth.vertex_groups[i].add([v.index], weight, "REPLACE")
    alone(cloth)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
print("FIT without weights", sum(1 for v in cloth.data.vertices if not v.groups))

# --- Skin under the cloth ---
wrap = BVHTree.FromObject(cloth, bpy.context.evaluated_depsgraph_get())
covered = ~other
ends = {}
for b in rig.data.bones:
    tip = b.children[0].head_local if b.children else b.tail_local
    ends[b.name] = (rig.matrix_world @ b.head_local, rig.matrix_world @ tip)
for i in np.where(~other)[0]:
    # From the middle of the arm, leg, or torso outwards. Cloth on the way covers this skin.
    main = max(skin.data.vertices[int(i)].groups, key=lambda g: g.weight)
    a, b = ends[names[main.group]]
    point = Vector(corners[i])
    along = max(0, min(1, (point - a).dot(b - a) / max(1e-9, (b - a).length_squared)))
    out = point - (a + (b - a) * along)
    part = names[main.group]
    loose = 0.02 if "Neck" in part or "Head" in part else 0.3 if HANGS and ("Leg" in part or "Hips" in part) else 0.07
    if point.z > joint["Neck"][2] - 0.05 and abs(point.x - joint["Neck"][0]) < 0.06:
        loose = 0.02  # A collar stands off the throat, which can be seen from above.
    covered[i] = wrap.ray_cast(point - out, out.normalized(), out.length + loose)[0] is not None
if "--open" in sys.argv:  # Moving legs never show through a long skirt.
    legs = [("Leg" in names[max(v.groups, key=lambda g: g.weight).group]) for v in skin.data.vertices]
    covered |= np.array(legs) & (corners[:, 2] > places(cloth)[:, 2].min() + 0.02) & ~other
# Skin close to an opening stays too: it can be seen from below or from the side.
# The file stores points twice along texture seams. They count as one here.
_, first, same = np.unique(corners.round(5), axis=0, return_index=True, return_inverse=True)
same = first[same.ravel()]
for flags, joined in ((covered, np.logical_and), (other, np.logical_or)):
    joined.at(flags, same, flags.copy())
    flags[:] = flags[same]
links = [[] for _ in corners]
at_head = np.zeros(len(corners), bool)
for e in skin.data.edges:
    a, b = (int(same[i]) for i in e.vertices)
    at_head[[a, b]] |= other[a] != other[b]
    if not other[a] and not other[b]:
        length = float(np.linalg.norm(corners[a] - corners[b]))
        links[a].append((b, length))
        links[b].append((a, length))
seen = np.zeros(len(corners), bool)
start = []
for i in np.unique(same[~covered & ~other]):
    if seen[i]:
        continue
    group, todo = [], [int(i)]
    seen[i] = True
    while todo:
        at = todo.pop()
        group.append(at)
        for b, _ in links[at]:
            if not seen[b] and not covered[b]:
                seen[b] = True
                todo.append(b)
    if len(group) < 100 and not at_head[group].any():  # A gap in the search, not an opening.
        covered[group] = True
    else:
        start += group
apart = np.full(len(corners), np.inf)
apart[start] = 0
queue = [(0.0, i) for i in start]
heapq.heapify(queue)
while queue:
    distance, at = heapq.heappop(queue)
    if distance > apart[at] or distance > EDGE:
        continue
    for b, length in links[at]:
        if distance + length < apart[b]:
            apart[b] = distance + length
            heapq.heappush(queue, (apart[b], b))
covered = covered[same] & (apart[same] > EDGE)
hidden = np.array([all(covered[i] for i in f) for f in faces])

data = open(body_file, "rb").read()
length = struct.unpack("<I", data[12:16])[0]
about, blob = json.loads(data[20:20 + length]), data[28 + length:]


def read(index, kind):
    a = about["accessors"][index]
    view = about["bufferViews"][a["bufferView"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(blob, kind, a["count"] * {"VEC3": 3, "SCALAR": 1}[a["type"]], start).reshape(-1, 3)


parts = [p for m in about["meshes"] for p in m["primitives"]]
assert len(parts) == 1, "The body must be one mesh with one material."
raw = read(parts[0]["attributes"]["POSITION"], "<f4")
kind = {5123: "<u2", 5125: "<u4"}[about["accessors"][parts[0]["indices"]]["componentType"]]
centers = raw[read(parts[0]["indices"], kind).astype(int)].mean(1)
middles = centers[:, [0, 2, 1]] * (1, -1, 1)
find = KDTree(len(faces))
for i, f in enumerate(faces):
    find.insert(Vector(corners[list(f)].mean(0)), i)
find.balance()
found = [find.find(Vector(m)) for m in middles]
print("FIT triangles matched within", max(f[2] for f in found))
mask = np.array([hidden[f[1]] for f in found])
print("FIT hidden", int(mask.sum()), "of", len(mask))
np.packbits(mask, bitorder="little").tofile(f"{folder}/{name}.hide")
# The same as places, for engines that sort the triangles again, such as Godot.
centers[mask].astype("<f4").tofile(f"{folder}/{name}.places")

# --- Save ---
for material in cloth.data.materials:
    nodes = material.node_tree
    shader = next(n for n in nodes.nodes if n.type == "BSDF_PRINCIPLED")
    for socket in shader.inputs:
        if socket.name != "Base Color":
            for link in list(socket.links):
                nodes.links.remove(link)
    shader.inputs["Metallic"].default_value = 0
    image = shader.inputs["Base Color"].links[0].from_node.image
    image.scale(TEXTURE, TEXTURE)
    if "light" in options:  # Red, green, and blue times these, when Meshy made it too dark.
        dots = np.array(image.pixels[:]).reshape(-1, 4)
        dots[:, :3] = np.minimum(1, dots[:, :3] * list(map(float, options["light"].split(","))))
        image.pixels[:] = dots.ravel()
        image.pack()
cloth.name = name
cloth.parent = rig
cloth.matrix_parent_inverse = rig.matrix_world.inverted()
cloth.modifiers.new("rig", "ARMATURE").object = rig
for o in (body, skin, source):
    bpy.data.objects.remove(o)
rig.data.pose_position = "POSE"
print("FIT triangles", len(cloth.data.polygons))
bpy.ops.export_scene.gltf(filepath=f"{folder}/{name}.glb", export_format="GLB", export_image_format="WEBP",
                          export_image_quality=88, export_animations=False)
