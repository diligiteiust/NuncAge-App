"""Gives a character the hands of another one. For models that AssetFurnace gave a second thumb.

blender -b --factory-startup -P scripts/graft.py -- body.glb donor.glb out.glb cuff donor_cuff [color] [inside] [back] [clean]

"cuff" is where the sleeve ends, measured from the finger tips along the arm, for someone 1.8 meters tall. Everything
beyond it is cut off, and the donor's hand is put there in the right size, turned like the old one. It reaches "inside"
(0.02) into the sleeve, and moves "back" (0) by some meters if it doesn't sit in the middle. Its skin gets the median color of the old hand, or "color", such as 7a7b79. Both have to stand with the arms
down and out, as AssetFurnace draws them. Run it on finished.glb, before the skeleton.
"""
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

body_path, donor_path, out, cuff, donor_cuff, *more = sys.argv[sys.argv.index("--") + 1:]
cuff, donor_cuff = float(cuff), float(donor_cuff)
color = more[0] if more and more[0] != "-" else None
inside = float(more[1]) if len(more) > 1 else 0.02
backwards = float(more[2]) if len(more) > 2 else 0
clean = float(more[3]) if len(more) > 3 else 0  # Within so many meters of the wrist's middle, nothing of the sleeve stays.
bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    mesh = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    mesh.data.transform(mesh.matrix_world)
    mesh.parent, mesh.matrix_world = None, Matrix()
    return mesh


def picture(material):
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node = shader.inputs["Base Color"].links[0].from_node
    image = node.image
    return node, np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)


def hand(mesh, side, reach, sleeve=0):
    """The place of the wrist, the way from it to the finger tips, and the size of the person."""
    points = np.array([v.co for v in mesh.data.vertices])
    size = np.ptp(points[:, 2]) / 1.8
    x = side * (points[:, 0] - (points[:, 0].min() + points[:, 0].max()) / 2)
    near = points[(x > x.max() - 0.17 * size) & (points[:, 2] > points[:, 2].min() + 0.35 * 1.8 * size)]
    way = np.array([side * 0.55, 0, -0.835])
    top = (near @ way).max()
    ok = points[(x > x.max() - 0.35 * size) & (points[:, 2] > near[:, 2].min() - 0.02 * size)]
    for _ in range(3):
        along = top - ok @ way
        tips = ok[(along > -0.01 * size) & (along < 0.05 * size)].mean(0)
        guess = tips - way * (reach - 0.03) * size
        ring = ok[(np.abs(along - reach * size) < 0.012 * size) & (np.linalg.norm(ok - guess, axis=1) < 0.075 * size)]
        wrist = (ring.min(0) + ring.max(0)) / 2
        way = (tips - wrist) / np.linalg.norm(tips - wrist)
        top = (ok[ok @ way > tips @ way - 0.05 * size] @ way).max()
    if sleeve:  # A thumb that begins at the wrist moves its middle. The sleeve above it does not.
        ring = ok[(np.abs(top - ok @ way - (reach + sleeve) * size) < 0.012 * size) & (np.linalg.norm(ok - wrist, axis=1) < 0.1 * size)]
        wrist = (np.percentile(ring, 3, axis=0) + np.percentile(ring, 97, axis=0)) / 2
    wrist = wrist + way * (top - reach * size - wrist @ way)
    return Vector(wrist), Vector(way), size


def cut(mesh, side, wrist, way, keep_hand):
    """Cuts at the wrist. Leaves either the hand or all the rest."""
    work = bmesh.new()
    work.from_mesh(mesh.data)
    # Only what hangs on the arm: a coat can also reach below that plane.
    middle = sum(v.co.x for v in work.verts) / len(work.verts)
    size = max(v.co.z for v in work.verts) - min(v.co.z for v in work.verts)
    def belongs(v):
        away = v.co - wrist
        along = away.dot(way)
        return side * (v.co.x - middle) > 0 and -0.02 * size < along and (away - way * along).length < 0.09 * size
    mine = {f for f in work.faces if all(belongs(v) for v in f.verts)}
    if keep_hand:
        bmesh.ops.delete(work, geom=[f for f in work.faces if f not in mine], context="FACES")
        mine = set(work.faces)
    parts = list(mine) + list({e for f in mine for e in f.edges}) + list({v for f in mine for v in f.verts})
    bmesh.ops.bisect_plane(work, geom=parts, plane_co=wrist, plane_no=-way if keep_hand else way, clear_outer=True)
    bmesh.ops.triangulate(work, faces=[f for f in work.faces if len(f.verts) > 3])
    work.to_mesh(mesh.data)
    work.free()


def tone(mesh, wrist, way, size, reach):
    """The median color of a hand."""
    layer, found = mesh.data.uv_layers.active.data, []
    pictures = [picture(m)[1] for m in mesh.data.materials]
    for p in mesh.data.polygons:
        away = p.center - wrist
        along = away.dot(way)
        if 0.02 * size < along < reach * size and (away - way * along).length < 0.12 * size:
            image = pictures[p.material_index]
            u, v = np.mean([layer[i].uv for i in p.loop_indices], 0)
            found.append(image[int(v % 1 * (image.shape[0] - 1)), int(u % 1 * (image.shape[1] - 1)), :3])
    return np.median(found, 0)


def clear(mesh, wrist, way, size, skin):
    """Removes what is left of the old hand above the cut, such as a thumb that begins there."""
    layer = mesh.data.uv_layers.active.data
    pictures = [picture(m)[1] for m in mesh.data.materials]
    gone = set()
    for p in mesh.data.polygons:
        away = p.center - wrist
        along = away.dot(way)
        if -0.045 * size < along < 0.15 * size and (away - way * along).length < clean * size:
            gone.add(p.index)
        if -0.07 * size < along < 0.15 * size and (away - way * along).length < 0.17 * size:
            image = pictures[p.material_index]
            u, v = np.mean([layer[i].uv for i in p.loop_indices], 0)
            here = image[int(v % 1 * (image.shape[0] - 1)), int(u % 1 * (image.shape[1] - 1)), :3]
            if np.abs(here - skin).sum() < 0.5 and here.sum() > skin.sum() * 0.65:
                gone.add(p.index)
    work = bmesh.new()
    work.from_mesh(mesh.data)
    work.faces.ensure_lookup_table()
    bmesh.ops.delete(work, geom=[work.faces[i] for i in gone], context="FACES")
    # Crumbs between them.
    around = {}  # The model is cut apart along the seams of its picture, so what touches counts, not what is joined.
    for f in work.faces:
        for v in f.verts:
            around.setdefault(tuple(round(c / size * 5000) for c in v.co), []).append(f)
    left = {f for f in work.faces if (f.calc_center_median() - wrist).length < 0.2 * size}
    seen = set()
    for f in left:
        if f in seen:
            continue
        group, todo = {f}, [f]
        while todo and len(group) < 60:
            for v in todo.pop().verts:
                for g in around[tuple(round(c / size * 5000) for c in v.co)]:
                    if g not in group:
                        group.add(g)
                        todo.append(g)
        seen |= group
        if len(group) < 25:
            for g in group:
                g.tag = True
    bmesh.ops.delete(work, geom=[f for f in work.faces if f.tag], context="FACES")
    work.to_mesh(mesh.data)
    work.free()
    print("GRAFT cleared", len(gone))


body = load(body_path)
for side in (1, -1):
    donor = load(donor_path)
    wrist, way, size = hand(body, side, cuff, 0.035)
    their_wrist, their_way, their_size = hand(donor, side, donor_cuff)
    old = np.array([int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]) if color else tone(body, wrist, way, size, cuff)
    theirs = tone(donor, their_wrist, their_way, their_size, donor_cuff)
    scale = cuff * size / (donor_cuff * their_size)
    print("GRAFT", "left" if side > 0 else "right", "scale", round(scale, 2), "color", (old * 255).round(), "was", (theirs * 255).round(),
          "arm", [round(c, 2) for c in way], "donor's", [round(c, 2) for c in their_way])
    cut(donor, side, their_wrist, their_way, True)
    cut(body, side, wrist, way, False)
    clear(body, wrist, way, size, old)
    shift = Vector((0, backwards * size, 0))
    wrist = wrist + shift - way * shift.dot(way)
    turn = their_way.rotation_difference(way).to_matrix().to_4x4()
    donor.data.transform(Matrix.Translation(wrist) @ turn @ Matrix.Scale(scale, 4) @ Matrix.Translation(-their_wrist))
    # The end of the hand goes on into the sleeve.
    work = bmesh.new()
    work.from_mesh(donor.data)
    layer = work.loops.layers.uv.active
    bmesh.ops.remove_doubles(work, verts=work.verts, dist=0.00002)
    rim = [e for e in work.edges if len(e.link_faces) == 1 and all(abs((v.co - wrist).dot(way)) < 0.002 * size for v in e.verts)]
    if rim:
        spot = {v: next(loop[layer].uv.copy() for loop in v.link_loops) for e in rim for v in e.verts}
        made = bmesh.ops.extrude_edge_only(work, edges=rim)["geom"]
        fresh = [v for v in made if isinstance(v, bmesh.types.BMVert)]
        some = next(iter(spot.values()))
        for f in {f for v in fresh for f in v.link_faces}:
            f.smooth = True
            dot = next((spot[v] for v in f.verts if v in spot), some)
            for loop in f.loops:
                loop[layer].uv = dot
        for v in fresh:
            v.co = wrist + (v.co - wrist) * 0.75 - way * inside * size
    bmesh.ops.recalc_face_normals(work, faces=work.faces)
    work.to_mesh(donor.data)
    work.free()
    skins = [p.material_index for p in donor.data.polygons]
    material = donor.data.materials[max(set(skins), key=skins.count)].copy()
    node, pixels = picture(material)
    pixels[..., :3] = np.clip(pixels[..., :3] * (old / theirs), 0, 1)
    image = node.image.copy()
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pack()
    node.image = image
    donor.data.materials.clear()
    donor.data.materials.append(material)
    donor.data.uv_layers.active.name = body.data.uv_layers.active.name
    for p in donor.data.polygons:
        p.material_index = 0
    bpy.ops.object.select_all(action="DESELECT")
    donor.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True)
