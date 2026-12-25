"""Puts clothes that were drawn alone, not on a body, into a body's pose. Run it before fit.py.

blender -b --factory-startup -P scripts/tailor.py -- body.glb item.glb out.glb top bottom [wider] [sleeve] [--outside]

Such clothes lean, because the drawing shows them a little from above, and their sleeves hang
steeper than the body's arms. Top and bottom are heights on the body, in meters, `wider`
stretches the width. Sleeve is shoulder_x,z,armpit_x,z,gap_x,z,cuff_x,z in the item's own numbers after
straightening, with the middle at x = 0 and the floor at z = 0: the shoulder joint, the armpit,
a place lower down between sleeve and body, and the end of the sleeve. A ninth number says how
far down the arm the sleeve ends, 1 is the wrist. `wider` as x,y,z widens only what is below the height z.
--outside takes away the inside layer: where it touches the outside, fit.py would tear the cloth.
--flood tells sleeve and body apart by the way along the cloth, not by a straight line. For thick jackets.
Prints the box for fit.py.
"""
import heapq
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

outside, flood = "--outside" in sys.argv, "--flood" in sys.argv
args = [a for a in sys.argv[sys.argv.index("--") + 1:] if a not in ("--outside", "--flood")]
body_file, source, out, top, bottom = *args[:3], float(args[3]), float(args[4])
wider, deeper, below = (*map(float, args[5].split(",")), 1, 0)[:3] if len(args) > 5 else (1, 1, 0)
sleeve = list(map(float, args[6].split(","))) if len(args) > 6 else None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=body_file)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
joint = {b.name.removeprefix("mixamorig:"): np.array(rig.matrix_world @ b.head_local) for b in rig.data.bones}
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=source)
item = next(o for o in bpy.data.objects if o.type == "MESH")
item.data.transform(item.matrix_world)
item.parent = None
item.matrix_world = Matrix()
points = np.empty(len(item.data.vertices) * 3)
item.data.vertices.foreach_get("co", points)
points = points.reshape(-1, 3)

# --- Upright: the middle between front and back becomes a vertical line ---
for _ in range(3):
    size = np.ptp(points[:, 2])
    levels = np.linspace(points[:, 2].min() + size * 0.15, points[:, 2].max() - size * 0.2, 15)
    middle_x = (points[:, 0].min() + points[:, 0].max()) / 2
    found = []
    for z in levels:
        ys = points[(abs(points[:, 2] - z) < size * 0.02) & (abs(points[:, 0] - middle_x) < 0.07), 1]
        if len(ys) > 8:
            found.append((z, (ys.min() + ys.max()) / 2))
    slope = np.polyfit(*zip(*found), 1)[0]
    angle = np.arctan(slope)
    print("TAILOR leans", round(float(np.degrees(angle)), 1))
    c, s = np.cos(angle), np.sin(angle)
    points[:, 1:] = points[:, 1:] @ np.array([[c, s], [-s, c]])
points -= [(points[:, 0].min() + points[:, 0].max()) / 2, np.median(points[:, 1]), points[:, 2].min()]
high = points[:, 2].max()
print("TAILOR straight, width", round(float(np.ptp(points[:, 0])), 3), "height", round(float(high), 3))
size = (top - bottom) / high
middle = joint["Hips"][0]
fitted = points * size
if below:
    more, wider = np.array([wider, deeper]) - 1, 1

    def widen(some, center):
        share = np.clip((below - some[:, 2:]) / 0.25, 0, 1)
        return some[:, :2] + (some[:, :2] - center) * more * share * share * (3 - 2 * share)

    if not sleeve:
        fitted[:, :2] = widen(fitted + [0, 0, bottom], 0)
else:
    fitted[:, :2] *= [wider, deeper]
fitted += [middle, 0, bottom]

item.data.vertices.foreach_set("co", fitted.ravel())
if outside:
    lines = [(joint["Hips"] - [0, 0, 1], joint["Neck"])]
    if sleeve:
        for side in (1, -1):
            a, b = (np.array([side * x * size * wider + middle, 0, z * size + bottom]) for x, z in (sleeve[:2], sleeve[6:8]))
            lines += [(joint["Neck"] * [1, 0, 1] - [0, 0, 0.06], a), (a, b)]
    # The cloth isn't centered on the bones yet, front to back, so each part gets its own middle.
    work = bmesh.new()
    work.from_mesh(item.data)
    centers = np.array([f.calc_center_median() for f in work.faces])
    normals = np.array([f.normal for f in work.faces])
    best, way = np.full(len(centers), np.inf), np.zeros_like(centers)
    middles, own = [], None
    if flood:  # Below the armpit the gap decides, so that the body's side isn't taken for the lining of a sleeve.
        (ax, az), (gx, gz) = ((x * size * wider, z * size + bottom) for x, z in (sleeve[2:4], sleeve[4:6]))
        line = ax + (gx - ax) * np.clip((az - centers[:, 2]) / (az - gz), 0, 2)
        own = np.where(centers[:, 2] < az, abs(centers[:, 0] - middle) - line, np.nan)
    for k, (a, b) in enumerate(lines):
        flat = (b - a) * [1, 0, 1]
        t = np.clip(((centers - a) * [1, 0, 1]) @ flat / (flat @ flat), 0, 1)
        near = a + np.outer(t, b - a)
        apart = np.linalg.norm((centers - near)[:, [0, 2]], axis=1) - (0.1 if k == 0 else 0)
        if own is not None:
            apart[(own > 0) if k == 0 else (own <= 0)] = 9
        take = apart < best
        best[take], way[take] = apart[take], (centers - near)[take]
        middles.append((take, t))
    owner = np.zeros(len(centers), int)
    for k, (take, _) in enumerate(middles):
        owner[take] = k
    for k in range(len(lines)):
        for z in np.arange(0, 1, 0.05):
            here = (owner == k) & (abs(middles[k][1] - z - 0.025) <= 0.0251)
            if here.any():
                ys = centers[here, 1]
                way[here, 1] = ys - (ys.min() + ys.max()) / 2
    way /= np.linalg.norm(way, axis=1)[:, None] + 1e-9
    # The skirt of a dress with sleeves is wide enough to keep its inside, and tears without it.
    kept = (owner == 0) & (centers[:, 2] < sleeve[7] * size + bottom - 0.03) if below and sleeve else np.zeros(len(centers), bool)
    inner = [f for f, d, k in zip(work.faces, (normals * way).sum(1), kept) if d < -0.15 and not k]
    print("TAILOR inside faces", len(inner), "of", len(work.faces))
    bmesh.ops.delete(work, geom=inner, context="FACES")
    work.to_mesh(item.data)
    work.free()
fitted = np.empty(len(item.data.vertices) * 3)
item.data.vertices.foreach_get("co", fitted)
fitted = fitted.reshape(-1, 3)

if sleeve:
    place = lambda x, z: np.array([x * size * wider, z * size + bottom])
    shoulder, armpit, gap, cuff = (place(*sleeve[i:i + 2]) for i in range(0, 8, 2))
    ends = sleeve[8] if len(sleeve) > 8 else 1
    smooth = lambda t: (lambda c: c * c * (3 - 2 * c))(np.clip(t, 0, 1))
    # Where a sleeve touches the side of the body, the side looks outwards and the sleeve inwards.
    work = bmesh.new()
    work.from_mesh(item.data)
    line_at = lambda z: armpit[0] + (gap[0] - armpit[0]) * np.clip((armpit[1] - z) / (armpit[1] - gap[1]), 0, 3)

    gaps = {}
    if flood:  # The real gap on each side, wherever there is one.
        for side in (1, -1):
            table = []
            for z in np.linspace(cuff[1] + 0.02, armpit[1] - 0.04, 30):
                x = np.sort(side * (fitted[abs(fitted[:, 2] - z) < 0.012, 0] - middle))
                x = x[(x > armpit[0] * 0.5) & (x < armpit[0] * 2.2)]
                steps = np.diff(x)
                if len(steps) and steps.max() > 0.012:
                    k = steps.argmax()
                    here = (x[k] + x[k + 1]) / 2
                    if table and abs(here - table[-1][1]) > 0.015 + 0.3 * (z - table[-1][0]):
                        continue  # A hole inside the sleeve.
                    table.append((z, here))
            table.append((armpit[1], armpit[0]))
            gaps[side] = np.array(table).T
            print("TAILOR gap", side, [(round(float(z), 2), round(float(x), 3)) for z, x in table][::4])
        if min(len(g[0]) for g in gaps.values()) < 3:
            gaps = {}

    def beyond_line(c):
        side = 1 if c.x > middle else -1
        line = np.interp(c.z, *gaps[side]) if gaps else line_at(c.z)
        return side * (c.x - middle) - line

    def on_sleeve(f):
        c = f.calc_center_median()
        if c.z < cuff[1] - 0.03:
            return False  # A wide skirt.
        side = 1 if c.x > middle else -1
        beyond = beyond_line(c)
        if abs(beyond) < 0.025 and abs(f.normal.x) > 0.5:
            return f.normal.x * side < 0
        return beyond > 0

    bmesh.ops.remove_doubles(work, verts=work.verts, dist=0.00001)
    work.verts.index_update()
    work.faces.index_update()
    vote = np.array([1.0 if on_sleeve(f) else -1.0 for f in work.faces])
    beside = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in work.faces]
    for _ in range(25):  # One clean edge instead of crumbs.
        vote = np.array([0.5 * v + 0.5 * (np.mean(vote[n]) if n else v) for v, n in zip(vote, beside)])
    if flood:
        # Both grow from where there is no doubt. Folds between them, where they touch, are hard to cross.
        work.faces.ensure_lookup_table()
        spots = [f.calc_center_median() for f in work.faces]
        far, mine, queue = np.full(len(spots), np.inf), np.zeros(len(spots)), []
        for i, c in enumerate(spots):
            beyond = beyond_line(c)
            if beyond < -0.04 or (beyond > 0.04 and c.z < armpit[1] + 0.02):
                far[i], mine[i] = 0, 1 if beyond > 0 else -1
                queue.append((0.0, i))
        heapq.heapify(queue)
        while queue:
            d, i = heapq.heappop(queue)
            if d > far[i]:
                continue
            f = work.faces[i]
            for e in f.edges:
                for g in e.link_faces:
                    if g is f:
                        continue
                    way = spots[g.index] - spots[i]
                    hollow = max(0, (f.normal.dot(way) - g.normal.dot(way)) / (way.length + 1e-9)) if way.length else 0
                    to = d + way.length * (1 + 8 * min(1, hollow))
                    if to < far[g.index]:
                        far[g.index], mine[g.index] = to, mine[i]
                        heapq.heappush(queue, (to, g.index))
        vote = np.where(np.isfinite(far), mine, vote)
    arms = set(np.flatnonzero(vote > 0).tolist())
    label = work.faces.layers.int.new('sleeve')  # Cutting gives the triangles new numbers.
    for f in work.faces:
        f[label] = int(f.index in arms)
    bmesh.ops.split_edges(work, edges=[e for e in work.edges if len({f.index in arms for f in e.link_faces}) > 1 and max(v.co.z for v in e.verts) < armpit[1] - 0.03])
    work.faces.index_update()
    work.faces.ensure_lookup_table()
    arms = {f.index for f in work.faces if f[label]}
    # Where a sleeve lay on the skirt, a hole is left in the skirt.
    if below:
        layer = work.loops.layers.uv.active
        rim = [e for e in work.edges if len(e.link_faces) == 1 and e.link_faces[0].index not in arms and e.verts[0].co.z < armpit[1] - 0.1 and e.verts[0].co.z > cuff[1] - 0.15]
        filled = [] if flood else bmesh.ops.holes_fill(work, edges=rim, sides=0)["faces"]
        for f in filled:
            for loop in f.loops:
                near = [other[layer].uv.copy() for other in loop.vert.link_loops if other.face not in filled]
                if near:
                    loop[layer].uv = near[0]
        flat = {loop.vert: loop[layer].uv.copy() for f in filled for loop in f.loops}
        print("TAILOR filled", len(filled))
        for f in bmesh.ops.triangulate(work, faces=filled)["faces"]:
            one = flat[f.loops[0].vert]
            for loop in f.loops:
                loop[layer].uv = one
        work.faces.index_update()
        work.faces.ensure_lookup_table()
    # Crumbs that hang on nothing.
    seen, crumbs = set(), []
    for f in work.faces:
        if f.index in seen:
            continue
        group, todo = [f], [f]
        seen.add(f.index)
        while todo:
            for e in todo.pop().edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        group.append(g)
                        todo.append(g)
        if len(group) < 150:
            crumbs += group
    print("TAILOR crumbs", len(crumbs))
    kept = {f: bool(f[label]) for f in work.faces}
    bmesh.ops.delete(work, geom=crumbs, context="FACES")
    work.verts.index_update()
    part = np.array([bool(v.link_faces) and kept[v.link_faces[0]] for v in work.verts])
    work.to_mesh(item.data)
    work.free()
    fitted = np.empty(len(item.data.vertices) * 3)
    item.data.vertices.foreach_get("co", fitted)
    fitted = fitted.reshape(-1, 3)
    # The hem of a jacket often flares into a spike at the back.
    trunk = ~part & (abs(fitted[:, 0] - middle) < armpit[0] * (1.25 if flood else 1))
    if bottom > 0.5:
        hem = trunk & (fitted[:, 2] < bottom + 0.2)
        above = fitted[trunk & (fitted[:, 2] > bottom + 0.2) & (fitted[:, 2] < bottom + 0.24), 1]
        fitted[hem, 1] = np.clip(fitted[hem, 1], above.min() - 0.015, above.max() + 0.015)
    if below:
        fitted[~part, :2] = widen(fitted[~part], [middle, 0])
    for side, name in ((1, "Left"), (-1, "Right")):
        a = joint[name + "Arm"][[0, 2]] * [1, 1]
        wrist = joint[name + "Hand"][[0, 2]]
        a[0], wrist[0] = side * (a[0] - middle), side * (wrist[0] - middle)
        xz = np.stack([side * (fitted[:, 0] - middle), fitted[:, 2]], 1)
        # Fully with the arm below the armpit, blending in at the shoulder.
        share = smooth((xz[:, 0] - armpit[0] * 0.8) / (armpit[0] * 0.45))
        down = smooth((armpit[1] - xz[:, 1]) / 0.08)
        share = share * (1 - down) + (part & (xz[:, 0] > 0)) * down
        old, new = cuff - shoulder, wrist * ends + a * (1 - ends) - a
        turn = np.arctan2(new[1], new[0]) - np.arctan2(old[1], old[0])
        longer = np.linalg.norm(new) / np.linalg.norm(old)
        way = old / np.linalg.norm(old)
        off = xz - shoulder
        along = off @ way
        off = off + np.outer(along * (longer - 1) * smooth(along / 0.1), way)
        # Turning by a part of the angle keeps the sleeve's width, unlike mixing two places.
        angle = turn * share
        turned = np.stack([off[:, 0] * np.cos(angle) - off[:, 1] * np.sin(angle), off[:, 0] * np.sin(angle) + off[:, 1] * np.cos(angle)], 1)
        moved = turned + shoulder + (a - shoulder) * share[:, None]
        moved = np.where(share[:, None] > 0, moved, xz)
        print("TAILOR", name, "sleeve turns", round(float(np.degrees(turn))), "longer", round(float(longer), 2), "shoulder from", shoulder.round(3), "to", a.round(3))
        fitted[:, 0], fitted[:, 2] = side * moved[:, 0] + middle, moved[:, 1]
    item.data.vertices.foreach_set("co", fitted.ravel())
    if bottom > 0.5:
        work = bmesh.new()
        work.from_mesh(item.data)
        work.verts.ensure_lookup_table()
        ragged = fitted[trunk, 2].min() + 0.05
        around_hem = [work.verts[i] for i in np.flatnonzero(trunk & (fitted[:, 2] < ragged + 0.05))]
        edge = bmesh.ops.bisect_plane(work, geom=list({x for v in around_hem for x in (v, *v.link_edges, *v.link_faces)}), plane_co=(0, 0, ragged), plane_no=(0, 0, -1), clear_outer=True)
        work.to_mesh(item.data)
        work.free()
item.data.update()
low, up = fitted.min(0), fitted.max(0)
print("TAILOR box", ",".join(str(round(float(v), 4)) for v in (low[0], low[2], up[0], up[2])))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="AUTO")
