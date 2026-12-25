"""Finds what a piece of clothing covers of the pieces below it, so they can't poke through.

blender -b --factory-startup -P scripts/layers.py -- body.glb wardrobe_folder body_name outer:inner,inner ...

Run it after fit.py, for each body. Writes <outer>/<body>.<inner>.hide, one bit for each triangle
of the inner piece, in the order of its file.
"""
import json
import struct
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

body, folder, name, *pairs = sys.argv[sys.argv.index("--") + 1:]
EDGE = 0.02  # This much stays under the edge of the outer piece, in meters.
LOOSE = {"skirt": 0.06, "pleated": 0.06, "redskirt": 0.06}  # More for pieces that stand out from the body, or a gap opens at the hem.
FAR = 0.2


def triangles(path):
    """All corners in the order of the file, with z up."""
    data = open(path, "rb").read()
    length = struct.unpack("<I", data[12:16])[0]
    about, blob = json.loads(data[20:20 + length]), data[28 + length:]

    def read(index, kind, wide):
        a = about["accessors"][index]
        view = about["bufferViews"][a["bufferView"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(blob, kind, a["count"] * wide, start)

    parts = [p for m in about["meshes"] for p in m["primitives"]]
    assert len(parts) == 1, path
    points = read(parts[0]["attributes"]["POSITION"], "<f4", 3).reshape(-1, 3)
    kind = {5123: "<u2", 5125: "<u4"}[about["accessors"][parts[0]["indices"]]["componentType"]]
    corners = read(parts[0]["indices"], kind, 1).astype(int).reshape(-1, 3)
    return points[:, [0, 2, 1]] * (1, -1, 1), corners


def tree(path):
    points, corners = triangles(path)
    return BVHTree.FromPolygons([Vector(p) for p in points], corners.tolist())


skin = tree(body)
for pair in pairs:
    outer, inners = pair.split(":")
    wrap = tree(f"{folder}/{outer}/{name}.glb")
    for inner in inners.split(","):
        points, corners = triangles(f"{folder}/{inner}/{name}.glb")
        middles = points[corners].mean(1)
        covered = np.zeros(len(middles), bool)
        for i, m in enumerate(middles):
            at, normal, _, distance = skin.find_nearest(Vector(m), FAR)
            if at is None:
                continue
            way = Vector(m) - at
            # Outwards from the skin, through the inner piece.
            way = way.normalized() if distance > 0.004 and way.dot(normal) > 0 else normal
            covered[i] = wrap.ray_cast(at - way * 0.01, way, distance + 0.12)[0] is not None
        open_ones = np.where(~covered)[0]
        find = KDTree(max(1, len(open_ones)))
        for i in open_ones:
            find.insert(Vector(middles[i]), int(i))
        find.balance()
        for i in np.where(covered)[0]:
            near = [j for _, j, _ in find.find_range(Vector(middles[i]), LOOSE.get(inner, EDGE))]
            covered[i] = len(near) < 3  # Single ones are gaps in the search.
        np.packbits(covered, bitorder="little").tofile(f"{folder}/{outer}/{name}.{inner}.hide")
        print("LAYERS", outer, "over", inner, int(covered.sum()), "of", len(covered))
