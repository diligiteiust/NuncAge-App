"""Gives a character new finger bones, found from the shape of its hands.

python3 scripts/hands.py sayuri [more characters]

Meshy and AssetFurnace sometimes make too few finger bones or puts them into the wrong fingers. This finds the five
fingers in <PUBLIC_FOLDER>/characters/<name>/body.glb (PUBLIC_FOLDER is an environment variable, normally ./public), places three bones and an end in each, and shares out
the weights again. Points, colors, and all other bones stay. Clothes that hung on fingers hang on
the hand afterwards. Can be run again.
"""
import heapq
import json
import os
import pathlib
import struct
import sys

import numpy as np

PUBLIC = pathlib.Path(os.environ.get("PUBLIC_FOLDER", "public")).resolve()
PREFIX = "mixamorig:"
FINGERS = ["Thumb", "Index", "Middle", "Ring", "Pinky"]
TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
REACH = 0.28  # Meters from the wrist that can belong to a hand.
WIDE = 0.15  # Meters to each side of the line of the arm, for spread fingers.
SHORTEST = 0.02  # A finger sticks out at least this far.


class Glb:
    def __init__(self, path):
        self.path = path
        data = path.read_bytes()
        length = struct.unpack("<I", data[12:16])[0]
        self.json = json.loads(data[20:20 + length])
        self.data = bytearray(data[28 + length:])

    def view(self, index):
        """The numbers of an accessor. Changes to them change the file."""
        about = self.json["accessors"][index]
        part = self.json["bufferViews"][about["bufferView"]]
        kind, size = TYPES[about["componentType"]], SIZES[about["type"]]
        assert part.get("byteStride", size * kind().itemsize) == size * kind().itemsize, "mixed data"
        start = part.get("byteOffset", 0) + about.get("byteOffset", 0)
        return np.frombuffer(self.data, kind, about["count"] * size, start).reshape(-1, size)

    def add(self, numbers, kind):
        while len(self.data) % 4:
            self.data.append(0)
        raw = numbers.astype(np.float32).tobytes()
        self.json["bufferViews"].append({"buffer": 0, "byteOffset": len(self.data), "byteLength": len(raw)})
        self.data = self.data + raw
        self.json["accessors"].append({"bufferView": len(self.json["bufferViews"]) - 1, "componentType": 5126,
                                       "count": len(numbers), "type": kind})
        return len(self.json["accessors"]) - 1

    def save(self):
        while len(self.data) % 4:
            self.data.append(0)
        self.json["buffers"][0]["byteLength"] = len(self.data)
        text = json.dumps(self.json, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        size = 28 + len(text) + len(self.data)
        self.path.write_bytes(struct.pack("<4sII", b"glTF", 2, size) + struct.pack("<I4s", len(text), b"JSON") + text
                              + struct.pack("<I4s", len(self.data), b"BIN\0") + self.data)


def walk(points, links, starts):
    """How far each point is from the wrist, along the skin."""
    far = {int(s): 0.0 for s in starts}
    queue = [(0.0, s) for s in far]
    while queue:
        d, at = heapq.heappop(queue)
        if d > far[at]:
            continue
        for to in links.get(at, ()):
            new = d + float(np.linalg.norm(points[at] - points[to]))
            if new < far.get(to, np.inf):
                far[to] = new
                heapq.heappush(queue, (new, to))
    return far


def find_fingers(far, links):
    """Each finger as (web, tip, its points). Parts that meet only near the palm are fingers."""
    parent, members, tip, cut = {}, {}, {}, {}
    found = []

    def root(x):
        while parent[x] != x:
            x = parent[x]
        return x

    for at in sorted(far, key=far.get, reverse=True):
        parent[at], members[at], tip[at] = at, [at], far[at]
        for near in links.get(at, ()):
            if near not in parent:
                continue
            a, b = root(at), root(near)
            if a == b:
                continue
            if tip[a] < tip[b]:
                a, b = b, a
            if tip[b] - far[at] > SHORTEST:
                found.append((far[at], tip[b], list(members[b])))
                # The longest finger ends where the first other one joins it.
                cut.setdefault(a, (far[at], tip[a], list(members[a])))
            parent[b] = a
            members[a] += members[b]
    longest = max(cut.values(), key=lambda c: c[1])
    # Bumps at the wrist also stick out, but they end near it.
    fingers = [longest] + [f for f in found if f[1] > 0.6 * longest[1]]
    assert len(fingers) == 5, f"{len(fingers)} fingers found"
    return fingers


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def along(points, joints):
    """Place along a finger, counted from its first joint, and the distance from its middle."""
    place = np.zeros(len(points))
    best = np.full(len(points), np.inf)
    start = 0.0
    for i, (a, b) in enumerate(zip(joints, joints[1:])):
        length = np.linalg.norm(b - a)
        t = (points - a) @ (b - a) / length
        t = np.clip(t, -np.inf if i == 0 else 0, np.inf if i == len(joints) - 2 else length)
        away = np.linalg.norm(points - a - np.outer(t, (b - a) / length), axis=1)
        closer = away < best
        place[closer], best[closer] = start + t[closer], away[closer]
        start += length
    return place, best


def rebuild(name):
    glb = Glb(PUBLIC / "characters" / name / "body.glb")
    model = glb.json
    skin, primitive = model["skins"][0], model["meshes"][0]["primitives"][0]
    points = glb.view(primitive["attributes"]["POSITION"]).astype(float)
    triangles = glb.view(primitive["indices"]).reshape(-1, 3)
    joints, weights = (glb.view(primitive["attributes"][n]) for n in ("JOINTS_0", "WEIGHTS_0"))
    names = [model["nodes"][i]["name"] for i in skin["joints"]]
    bind = [m.reshape(4, 4).T.astype(float) for m in glb.view(skin["inverseBindMatrices"])]
    dense = np.zeros((len(points), len(names) + 40))
    for k in range(4):
        dense[np.arange(len(points)), joints[:, k]] += weights[:, k]

    # Points are stored twice along the seams of the texture.
    _, first, same = np.unique(points.round(5), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    q = points[first]
    links = {}
    for a, b, c in same[triangles]:
        for x, y in ((a, b), (b, c), (c, a)):
            links.setdefault(int(x), set()).add(int(y))
            links.setdefault(int(y), set()).add(int(x))

    changed = np.zeros(len(points), bool)
    for side in ("Left", "Right"):
        hand = names.index(f"{PREFIX}{side}Hand")
        world = np.linalg.inv(bind[hand])
        wrist = world[:3, 3]
        ahead = wrist - np.linalg.inv(bind[names.index(f"{PREFIX}{side}ForeArm")])[:3, 3]
        ahead /= np.linalg.norm(ahead)
        off = q - wrist
        front = off @ ahead
        near = (np.linalg.norm(off, axis=1) < REACH) & (front > -0.03) & (q[:, 0] * wrist[0] > 0)
        near &= np.linalg.norm(off - np.outer(front, ahead), axis=1) < WIDE
        inside = {int(i): [n for n in links.get(int(i), ()) if near[n]] for i in np.flatnonzero(near)}
        far = walk(q, inside, np.flatnonzero(near & (abs(front) < 0.008)))
        fingers = find_fingers(far, inside)
        # The thumb leaves the hand first. The others follow by how far they start from the thumb.
        thumb = min(fingers, key=lambda f: f[1])

        def start(finger):
            return np.mean([q[i] for i in finger[2] if far[i] < finger[0] + 0.3 * (finger[1] - finger[0])], 0)

        rest = sorted((f for f in fingers if f is not thumb), key=lambda f: np.linalg.norm(start(f) - start(thumb)))
        chains = []
        for finger, (web, tip, own) in zip(FINGERS, [thumb, *rest]):
            own = np.array(own)
            depth = np.array([far[i] for i in own])
            length = tip - web
            # The middle of the finger in slices, from the web to the tip.
            edges = np.linspace(web, tip, 6)
            slices = [(low <= depth) & (depth <= high) for low, high in zip(edges, edges[1:])]
            line = np.array([[(low + high) / 2, *((q[own[s]].min(0) + q[own[s]].max(0)) / 2)]
                             for low, high, s in zip(edges, edges[1:], slices) if s.any()])
            slope = np.polyfit(line[:, 0], line[:, 1:], 1)

            def middle(share):
                at = web + share * length
                straight = slope[0] * at + slope[1]
                bent = np.array([np.interp(at, line[:, 0], line[:, i]) for i in (1, 2, 3)])
                return bent if line[0, 0] <= at <= line[-1, 0] else straight

            if finger == "Thumb":
                knuckle = middle(-0.25)
                chain = [wrist + 0.35 * (knuckle - wrist), knuckle, middle(0.35), middle(1)]
            else:
                chain = [middle(-0.3), middle(0.3), middle(0.62), middle(1)]
            chains.append((finger, length, own, np.array(chain)))
            print(name, side, finger, f"{length * 100:.1f} cm", chain[0].round(3))

        # Bones: old ones are moved, missing ones are added.
        nodes = model["nodes"]
        hand_node = skin["joints"][hand]
        old = below(nodes, hand_node)
        ours = [i for i, n in enumerate(skin["joints"]) if n in old] + [hand]
        # Bones with other names lose their points, but clothes may still know them.
        keep = [n for n in sorted(old) if not nodes[n]["name"].startswith(PREFIX)]
        for n in keep:
            nodes[n].pop("children", None)
        back = np.linalg.inv(world)
        columns = {}
        for finger, _, _, chain in chains:
            above, place, turn = hand_node, back, True
            for number, at in enumerate(chain, 1):
                bone = f"{PREFIX}{side}Hand{finger}{number}"
                matrix = np.eye(4)
                matrix[:3, 3] = at
                local = place @ matrix
                if bone not in names:
                    names.append(bone)
                    bind.append(None)
                    nodes.append({"name": bone})
                    skin["joints"].append(len(nodes) - 1)
                column = names.index(bone)
                node = {"name": bone, "translation": local[:3, 3].tolist()}
                if turn:
                    node["rotation"] = quaternion(local[:3, :3])
                nodes[skin["joints"][column]] = node
                bind[column] = np.linalg.inv(matrix)
                if above == hand_node:
                    keep.append(skin["joints"][column])
                else:
                    nodes[above]["children"] = [skin["joints"][column]]
                above, place, turn = skin["joints"][column], np.linalg.inv(matrix), False
                columns[finger, number] = column
        nodes[hand_node]["children"] = keep

        # Weights of the hand are shared out again. What the forearm holds near the wrist stays.
        share = dense[first][:, ours].sum(1)
        for _, _, own, _ in chains:
            share[own] = 1
        area = np.flatnonzero(share > 0)
        new = np.zeros((len(q), len(FINGERS), 3))
        pull = np.zeros((len(q), len(FINGERS)))
        for f, (finger, length, own, chain) in enumerate(chains):
            place, away = along(q[area], chain)
            a, b, _ = np.linalg.norm(np.diff(chain, axis=0), axis=1)
            wide = (0.16 if finger != "Thumb" else 0.3) * length
            bend, end = smooth(a - wide, a + wide, place), smooth(a + b - wide, a + b + wide, place)
            begin = smooth(-0.1 * length, 0.5 * length, place) if finger != "Thumb" else smooth(0, a, place)
            new[area, f] = np.stack([begin * (1 - bend), begin * bend * (1 - end), begin * bend * end], 1)
            size = 0.009 if finger != "Thumb" else 0.013
            pull[area, f] = np.exp(-((np.maximum(away - size, 0) / 0.006) ** 2)) + 1e-9
        for f, (_, _, own, _) in enumerate(chains):
            pull[own] = 0
            pull[own, f] = 1
        pull /= np.maximum(pull.sum(1, keepdims=True), 1)
        new *= pull[:, :, None]
        # Fingers stay exact. The palm between them becomes soft.
        fixed = {int(i) for _, _, own, _ in chains for i in own}
        palm = [int(i) for i in area if int(i) not in fixed and links.get(int(i))]
        for _ in range(4):
            new[palm] = [new[i] / 2 + new[list(links[i])].mean(0) / 2 for i in palm]
        everything = dense[first]
        everything[:, ours] = 0
        everything[np.array(sorted(fixed))] = 0
        everything[:, hand] = share * (1 - new.sum((1, 2)))
        for f, finger in enumerate(FINGERS):
            for number in (1, 2, 3):
                everything[:, columns[finger, number]] = share * new[:, f, number - 1]
        touched = np.isin(same, area)
        dense[touched] = everything[same[touched]]
        changed |= touched

    order = np.argsort(-dense, axis=1)[:, :4]
    best = np.take_along_axis(dense, order, 1)
    best /= best.sum(1, keepdims=True)
    joints[changed], weights[changed] = np.where(best > 0, order, 0)[changed], best[changed]
    skin["inverseBindMatrices"] = glb.add(np.array([m.T.ravel() for m in bind]), "MAT4")
    glb.save()
    for path in sorted((PUBLIC / "wardrobe").glob(f"*/{name}.glb")):
        hang_on_hand(path)


def below(nodes, top):
    """All nodes under this one."""
    children = nodes[top].get("children", [])
    return set(children).union(*(below(nodes, c) for c in children))


def quaternion(m):
    """x, y, z, w of a turn."""
    w = np.sqrt(max(0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = np.copysign(np.sqrt(max(0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2, m[2, 1] - m[1, 2])
    y = np.copysign(np.sqrt(max(0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2, m[0, 2] - m[2, 0])
    z = np.copysign(np.sqrt(max(0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2, m[1, 0] - m[0, 1])
    return [float(v) for v in (x, y, z, w)]


def hang_on_hand(path):
    glb = Glb(path)
    nodes, bones = glb.json["nodes"], glb.json["skins"][0]["joints"]
    to = np.arange(256)
    for side in ("Left", "Right"):
        hand = next(i for i, n in enumerate(bones) if nodes[n]["name"] == f"{PREFIX}{side}Hand")
        fingers = below(nodes, bones[hand])
        to[[i for i, n in enumerate(bones) if n in fingers]] = hand
    count = 0
    for mesh in glb.json["meshes"]:
        for primitive in mesh["primitives"]:
            joints = glb.view(primitive["attributes"]["JOINTS_0"])
            count += int((to[joints] != joints).any(1).sum())
            joints[:] = to[joints]
    if count:
        glb.save()
        print(path.parent.name, count, "points moved to the hand")


for character in sys.argv[1:]:
    rebuild(character)
