"""Makes a light, rigged GLB for an app or a game from a detailed model of Meshy or AssetFurnace and its rigged version.

blender -b --factory-startup -P scripts/prepare.py -- detailed.glb rigged.glb out.glb [triangles] [face.png] [hair color] [tail tip color] [face bottom,size] [clean face.png]

Also renders the face from the front (face.png), as a base for drawing expressions.
With a hair color such as b45537, long hair stops following the arms; - means it already does not.
With b45537@1.3 only hair above 1.3 meters counts, for clothes that have the color of the hair. With a tip color, a tail in
the color of the hair is added; - means no tail. It has bones of its own, named Tail1 to Tail6. The face picture normally goes from the start of the
head to its top. For heads with ears or hats, give its lower edge and its size in meters.
The clean face is face.png from an earlier run, repainted without changing any position. It is
painted back onto the head from the front. A third number after the size, such as 0.015, also paints what lies this far (meters)
behind something else, such as an eye behind its lashes.
"""
import math
import pathlib
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from hair import is_hair, wanted  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
detailed, rigged, out = args[:3]
triangles = int(args[3]) if len(args) > 3 else 45_000
TEXTURE = 2048


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def bounds(mesh):
    points = [mesh.matrix_world @ v.co for v in mesh.data.vertices]
    return [Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max)]


def free_hair(mesh, color, lowest):
    """Moves the hair's weights from the arms to the upper back."""
    like = wanted(color)
    shader = next(n for n in mesh.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    image = shader.inputs["Base Color"].links[0].from_node.image
    width, height = image.size
    pixels = image.pixels[:]
    uvs = mesh.data.uv_layers.active.data
    votes = {}
    for loop in mesh.data.loops:
        u, v = uvs[loop.index].uv
        at = (int(v % 1 * (height - 1)) * width + int(u % 1 * (width - 1))) * 4
        votes.setdefault(loop.vertex_index, []).append(is_hair(pixels[at:at + 3], like))
    hairy = {i for i, of in votes.items() if sum(of) * 2 > len(of)}
    # Points are stored twice along the seams of the texture. The same place counts as linked.
    links, first = {}, {}
    for v in mesh.data.vertices:
        twin = first.setdefault(tuple(round(c, 5) for c in v.co), v.index)
        if twin != v.index:
            links.setdefault(twin, []).append(v.index)
            links.setdefault(v.index, []).append(twin)
    for e in mesh.data.edges:
        for a, b in (e.vertices, reversed(e.vertices)):
            links.setdefault(a, []).append(b)
    for _ in range(4):  # Shaded strands have other colors. They lie between strands that were found.
        hairy |= {i for i, near in links.items() if i not in hairy and sum(n in hairy for n in near) * 2 > len(near)}
    left = set(hairy)
    while left:  # A few shaded points of a shirt can look like hair. Hair is a large area.
        group, todo = set(), [left.pop()]
        while todo:
            at = todo.pop()
            group.add(at)
            near = [i for i in links.get(at, []) if i in left]
            left.difference_update(near)
            todo += near
        if len(group) < 300:
            hairy -= group
    arms = {g.index for g in mesh.vertex_groups if any(n in g.name for n in ("Shoulder", "Arm", "Hand"))}
    back = mesh.vertex_groups["mixamorig:Spine2"]
    count = 0
    for v in mesh.data.vertices:
        if v.co.z < lowest or v.index not in hairy:
            continue
        moved = [(g.group, g.weight) for g in v.groups if g.group in arms and g.weight > 0]
        if moved:
            count += 1
            back.add([v.index], sum(w for _, w in moved), "ADD")
            for group, _ in moved:
                mesh.vertex_groups[group].remove([v.index])
    print("MODEL freed hair points", count)


def project_face(source, picture, bottom, size, head, near):
    """Shows `picture` on everything that can be seen from the front, inside the face picture's frame."""
    mesh = source.data
    tree = BVHTree.FromPolygons([v.co for v in mesh.vertices], [p.vertices for p in mesh.polygons])
    seen = mesh.color_attributes.new("seen", "FLOAT_COLOR", "POINT")
    values = np.zeros((len(mesh.vertices), 4), np.float32)
    front = Vector((0, -1, 0))
    for v in mesh.vertices:
        x, z = (v.co.x - head.x) / size, (v.co.z - bottom) / size - 0.5
        edge = 0.5 - max(abs(x), abs(z))
        facing = v.normal.dot(front)
        least, soft = (0.0, 0.12) if near else (0.15, 0.25)
        if edge <= 0 or facing <= least:
            continue
        *_, distance = tree.ray_cast(v.co + front * 0.002, front)
        if distance is None or distance < near:
            values[v.index] = min(1, edge / 0.06) * min(1, (facing - least) / soft)
    seen.data.foreach_set("color", values.ravel())

    for material in mesh.materials:
        show_picture(material.node_tree, picture, bottom, size, head)


def show_picture(nodes, picture, bottom, size, head):
    shader = next(n for n in nodes.nodes if n.type == "BSDF_PRINCIPLED")
    color = shader.inputs["Base Color"].links[0].from_socket
    place = nodes.nodes.new("ShaderNodeNewGeometry")
    turn = nodes.nodes.new("ShaderNodeSeparateXYZ")
    flat = nodes.nodes.new("ShaderNodeCombineXYZ")
    nodes.links.new(place.outputs["Position"], turn.inputs[0])
    for axis, start, to in (("X", head.x - size / 2, "X"), ("Z", bottom, "Y")):
        scale = nodes.nodes.new("ShaderNodeMapRange")
        scale.clamp = False
        scale.inputs["From Min"].default_value = start
        scale.inputs["From Max"].default_value = start + size
        nodes.links.new(turn.outputs[axis], scale.inputs["Value"])
        nodes.links.new(scale.outputs["Result"], flat.inputs[to])
    clean = nodes.nodes.new("ShaderNodeTexImage")
    clean.image = bpy.data.images.load(picture)
    clean.extension = "EXTEND"
    nodes.links.new(flat.outputs[0], clean.inputs["Vector"])
    share = nodes.nodes.new("ShaderNodeVertexColor")
    share.layer_name = "seen"
    mix = nodes.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nodes.links.new(share.outputs["Color"], mix.inputs["Factor"])
    nodes.links.new(color, mix.inputs["A"])
    nodes.links.new(clean.outputs["Color"], mix.inputs["B"])
    nodes.links.new(mix.outputs["Result"], shader.inputs["Base Color"])


# People look at the face, so it gets this many times more of the picture, in each direction.
FACE_DETAIL = 3


def unfold(mesh, layer, chosen):
    """Takes apart what lies on top of each other in the layout, such as a sleeve and the vest behind it."""
    fine = 1500
    uv = np.array([u.uv for u in layer.data])
    corners = [np.array(p.loop_indices) for p in mesh.polygons]
    ends = {}
    for p in mesh.polygons:
        loops = list(p.loop_indices)
        for a, b in zip(loops, loops[1:] + loops[:1]):
            key = tuple(sorted((mesh.loops[k].vertex_index, *uv[k].round(5)) for k in (a, b)))
            ends.setdefault(key, []).append(p.index)
    near = {}
    for of in ends.values():
        for a in of:
            near.setdefault(a, set()).update(b for b in of if b != a)

    def dots(i):
        found = []
        t = uv[corners[i]] * fine
        for b, c in zip(t[1:], t[2:]):
            a = t[0]
            area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(area) < 1e-9:
                continue
            low, high = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int) + 1
            x, y = (g.ravel() for g in np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1])))
            v = ((x + 0.5 - a[0]) * (c[1] - a[1]) - (y + 0.5 - a[1]) * (c[0] - a[0])) / area
            w = ((b[0] - a[0]) * (y + 0.5 - a[1]) - (b[1] - a[1]) * (x + 0.5 - a[0])) / area
            ok = (v > 0.02) & (w > 0.02) & (1 - v - w > 0.02)
            found.append((y[ok] % fine) * fine + x[ok] % fine)
        return np.concatenate(found) if found else np.zeros(0, int)

    moved = 0
    for part in (True, False):  # Each part has a layout of its own so far.
        left, sheet = [i for i in range(len(corners)) if chosen[i] == part], 0
        while left and sheet < 40:
            used = np.zeros(fine * fine, bool)
            waiting, again = set(left), []
            while waiting:
                queue = [min(waiting)]
                waiting.discard(queue[0])
                while queue:
                    i = queue.pop(0)
                    at = dots(i)
                    if used[at].any():
                        again.append(i)
                        continue
                    used[at] = True
                    uv[corners[i]] += (sheet * 2, 0)
                    fresh = near.get(i, set()) & waiting
                    waiting -= fresh
                    queue += sorted(fresh)
            left, sheet = sorted(again), sheet + 1
            moved += len(left)
    layer.data.foreach_set("uv", uv.ravel())
    print("MODEL took apart", moved, "triangles of the layout")


def lay_out(body, is_face):
    """Cuts the surface into flat parts and packs them, with larger parts for the face."""
    mesh = body.data
    layer = mesh.uv_layers.new(name="UVMap")
    chosen = np.array([is_face(p) for p in mesh.polygons])
    bpy.ops.object.mode_set(mode="EDIT")
    for part in (chosen, ~chosen):
        work = bmesh.from_edit_mesh(mesh)
        for f, on in zip(work.faces, part):
            f.select_set(bool(on))
        bmesh.update_edit_mesh(mesh)
        if part.any():
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    unfold(mesh, mesh.uv_layers["UVMap"], chosen)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    layer = mesh.uv_layers["UVMap"]
    for polygon, on in zip(mesh.polygons, chosen):
        if on:
            for loop in polygon.loop_indices:
                layer.data[loop].uv *= FACE_DETAIL
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")


def repaint(body, source, is_face):
    """Copies the colors of `source` to a new texture with room between its parts, so all colors are in one picture.

    Meshy packs the parts so tightly that a reduced model shows specks of their neighbors.
    """
    layers = body.data.uv_layers
    while layers:
        layers.remove(layers[0])
    # Blender edits every selected object, and the source must keep its layout.
    source.select_set(False)
    lay_out(body, is_face)

    for material in source.data.materials:
        tree = material.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        glow = tree.nodes.new("ShaderNodeEmission")
        tree.links.new(shader.inputs["Base Color"].links[0].from_socket, glow.inputs["Color"])
        output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
        tree.links.new(glow.outputs[0], output.inputs["Surface"])
    image = bpy.data.images.new("Colors", TEXTURE, TEXTURE)
    painted = bpy.data.materials.new("Painted")
    painted.use_nodes = True
    tree = painted.node_tree
    picture = tree.nodes.new("ShaderNodeTexImage")
    picture.image = image
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    tree.links.new(picture.outputs["Color"], shader.inputs["Base Color"])
    tree.nodes.active = picture
    body.data.materials.clear()
    body.data.materials.append(painted)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    bpy.ops.object.select_all(action="DESELECT")
    source.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=0.004,
                        max_ray_distance=0.012, margin=8, margin_type="EXTEND")
    image.pack()
    bpy.data.objects.remove(source)


def find_color(mesh, color):
    """A place on the texture that has this color, away from other colors."""
    wanted = np.array([int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    shader = next(n for n in mesh.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    image = shader.inputs["Base Color"].links[0].from_node.image
    width, height = image.size
    pixels = np.array(image.pixels[:]).reshape(height, width, 4)[..., :3]
    off = np.abs(pixels - wanted).sum(-1)
    cell = 16
    off = off[:height // cell * cell, :width // cell * cell].reshape(height // cell, cell, width // cell, cell).max((1, 3))
    row, column = np.unravel_index(off.argmin(), off.shape)
    print("MODEL color", color, "is off by", round(float(off.min()), 3))
    return (column + 0.5) * cell / width, (row + 0.5) * cell / height


# The middle of the tail from her back: to her left, backwards, up. In meters.
TAIL = [(0, -0.03, 0), (0.02, 0.06, -0.03), (0.08, 0.13, -0.11), (0.17, 0.18, -0.15),
        (0.26, 0.19, -0.10), (0.32, 0.17, 0.02), (0.33, 0.14, 0.14), (0.28, 0.11, 0.24)]
TAIL_BONES = 6


def add_tail(rig, body, color, tip):
    hips = rig.matrix_world @ rig.data.bones["mixamorig:Hips"].head_local
    near = [v.co.y for v in body.data.vertices if abs(v.co.x - hips.x) < 0.03 and abs(v.co.z - hips.z) < 0.03]
    base = Vector((hips.x, max(near), hips.z))
    points = [base + Vector(p) for p in TAIL]

    def middle(t):
        """A smooth line through the points. `t` goes from 0 to 1."""
        at = t * (len(points) - 1)
        i = min(int(at), len(points) - 2)
        a, b, c, d = (points[max(0, min(len(points) - 1, i + k))] for k in (-1, 0, 1, 2))
        u = at - i
        return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)

    rings, around, white_from = 40, 14, 31
    fur, white = find_color(body, color), find_color(body, tip)
    corners, faces, spots = [], [], []
    side = Vector((0, 0, 1))
    for r in range(rings):
        t = r / (rings - 1)
        ahead = (middle(min(1, t + 0.01)) - middle(max(0, t - 0.01))).normalized()
        side = (side - ahead * side.dot(ahead)).normalized()
        other = ahead.cross(side)
        width = (0.019 + 0.008 * math.sin(math.pi * t)) * min(1, math.sqrt(max(0, 1 - t) * 6)) + 0.0005
        for k in range(around):
            # The white of the tip begins in points, like fur.
            jag = 0.02 * (k % 2) if r == white_from else 0
            angle = 2 * math.pi * k / around
            corners.append(middle(max(0, t - jag)) + (side * math.cos(angle) + other * math.sin(angle)) * width)
            if r:
                a, b = (r - 1) * around + k, (r - 1) * around + (k + 1) % around
                faces.append((a, b, b + around, a + around))
                spots.append(white if r > white_from else fur)
    mesh = bpy.data.meshes.new("Tail")
    mesh.from_pydata(corners, [], faces)
    layer = mesh.uv_layers.new(name=body.data.uv_layers.active.name)
    for polygon, spot in zip(mesh.polygons, spots):
        polygon.use_smooth = True
        for loop in polygon.loop_indices:
            layer.data[loop].uv = spot
    mesh.materials.append(body.data.materials[0])
    tail = bpy.data.objects.new("Tail", mesh)
    bpy.context.scene.collection.objects.link(tail)

    into = rig.matrix_world.inverted()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    parent = rig.data.edit_bones["mixamorig:Hips"]
    for i in range(TAIL_BONES):
        bone = rig.data.edit_bones.new(f"Tail{i + 1}")
        bone.head, bone.tail = (into @ middle((i + k) / TAIL_BONES) for k in (0, 1))
        bone.parent = parent
        parent = bone
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = [tail.vertex_groups.new(name=f"Tail{i + 1}") for i in range(TAIL_BONES)]
    for v in range(len(corners)):
        at = (v // around) / (rings - 1) * TAIL_BONES - 0.5
        i = max(0, min(TAIL_BONES - 1, math.floor(at)))
        share = max(0, min(1, at - i))
        groups[i].add([v], 1 - share, "REPLACE")
        if i + 1 < TAIL_BONES:
            groups[i + 1].add([v], share, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    tail.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()


bpy.ops.wm.read_factory_settings(use_empty=True)
new = load(rigged)
rig = next(o for o in new if o.type == "ARMATURE")
light = next(o for o in new if o.type == "MESH" and o.vertex_groups)
for o in new:
    if o not in (rig, light):
        bpy.data.objects.remove(o)
for action in list(bpy.data.actions):
    bpy.data.actions.remove(action)
rig.animation_data_clear()
rig.data.pose_position = "REST"
bpy.context.view_layer.update()

body = next(o for o in load(detailed) if o.type == "MESH")
body.name = "Body"
bpy.context.view_layer.objects.active = body
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
low, high = bounds(light)
low_body, high_body = bounds(body)
size = (high.z - low.z) / (high_body.z - low_body.z)
body.matrix_world = (
    Matrix.Translation((low + high) / 2)
    @ Matrix.Scale(size, 4)
    @ Matrix.Translation(-(low_body + high_body) / 2)
    @ body.matrix_world
)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# The file stores points twice along texture seams. Left like that, cracks would open there.
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.00001)
bpy.ops.object.mode_set(mode="OBJECT")

source = body.copy()
source.data = body.data.copy()
for i, material in enumerate(body.data.materials):  # AssetFurnace gives the head one of its own.
    source.data.materials[i] = material.copy()
bpy.context.scene.collection.objects.link(source)

# People look at the face, so its front keeps more points.
head = rig.matrix_world @ rig.data.bones["mixamorig:Head"].head_local
face_bottom, face_size, *near = map(float, args[7].split(",")) if len(args) > 7 else (head.z, high.z - head.z)
rest = body.vertex_groups.new(name="rest")
for v in body.data.vertices:
    face = face_bottom < v.co.z < face_bottom + face_size and v.co.y < head.y and abs(v.co.x - head.x) < 0.09
    rest.add([v.index], 0.15 if face else 1, "REPLACE")
smaller = body.modifiers.new("smaller", "DECIMATE")
smaller.vertex_group = rest.name
smaller.ratio = min(1, triangles / len(body.data.polygons))
bpy.ops.object.modifier_apply(modifier=smaller.name)

body.vertex_groups.remove(body.vertex_groups["rest"])
if len(args) > 8:
    project_face(source, args[8], face_bottom, face_size, head, near[0] if near else 0)


def is_face(polygon):
    at = polygon.center
    return (face_bottom < at.z < face_bottom + face_size and at.y < head.y and polygon.normal.y < -0.2
            and abs(at.x - head.x) < face_size / 2)


repaint(body, source, is_face)
for group in light.vertex_groups:
    body.vertex_groups.new(name=group.name)
weights = body.modifiers.new("weights", "DATA_TRANSFER")
weights.object = light
weights.use_vert_data = True
weights.data_types_verts = {"VGROUP_WEIGHTS"}
weights.vert_mapping = "POLYINTERP_NEAREST"
bpy.ops.object.modifier_apply(modifier=weights.name)
if len(args) > 5 and args[5] != "-":
    hair, _, lowest = args[5].partition("@")
    free_hair(body, hair, float(lowest or 0))
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
bpy.data.objects.remove(light)
if len(args) > 6 and args[6] != "-":
    add_tail(rig, body, hair, args[6])
body.parent = rig
body.matrix_parent_inverse = rig.matrix_world.inverted()
body.modifiers.new("rig", "ARMATURE").object = rig

# Only the color is needed: metal and bump maps fight with the painted anime look.
for material in body.data.materials:
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    for name in ("Metallic", "Roughness", "Normal", "Emission Color"):
        for link in list(shader.inputs[name].links):
            tree.links.remove(link)
    shader.inputs["Metallic"].default_value = 0
    shader.inputs["Roughness"].default_value = 1
    image = shader.inputs["Base Color"].links[0].from_node.image
    image.scale(TEXTURE, TEXTURE)

print("MODEL triangles", len(body.data.polygons), "without weights",
      sum(1 for v in body.data.vertices if not v.groups))

if len(args) > 4:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "FLAT"
    scene.display.shading.color_type = "TEXTURE"
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = True
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = face_size
    camera.location = (head.x, -5, face_bottom + face_size / 2)
    camera.rotation_euler = (1.5707963, 0, 0)
    scene.render.resolution_x = scene.render.resolution_y = 1024
    scene.render.filepath = args[4]
    bpy.ops.render.render(write_still=True)
    print("MODEL face", [round(v, 4) for v in (head.x, face_bottom, face_size)])
    bpy.data.objects.remove(camera)

rig.data.pose_position = "POSE"
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="WEBP",
                          export_image_quality=88, export_animations=False)
