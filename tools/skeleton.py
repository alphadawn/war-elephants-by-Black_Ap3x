"""Load the Bannerlord horse rig and resolve its true rest pose.

The reference FBX stores each joint as Lcl Translation + PreRotation (no Lcl
Rotation), so world transform = Parent * T * Rpre. Helper joints are suffixed
"_nub_notused"; real bones carry "_<index>", which is the engine's bone index.
"""

import json
import math
import os
import sys

import fbx_read

DEFAULT_FBX = (
    r"C:\Program Files (x86)\Steam\steamapps\common"
    r"\Mount & Blade II Bannerlord\modding_resources\skeletons\horse_skeleton.fbx"
)


def mat_ident():
    return [[1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]]


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def mat_vec(m, v):
    return [
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2] + m[0][3],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2] + m[1][3],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2] + m[2][3],
    ]


def euler_mat(deg, order="XYZ"):
    rx, ry, rz = (math.radians(v) for v in deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    mx = [[1, 0, 0, 0], [0, cx, -sx, 0], [0, sx, cx, 0], [0, 0, 0, 1]]
    my = [[cy, 0, sy, 0], [0, 1, 0, 0], [-sy, 0, cy, 0], [0, 0, 0, 1]]
    mz = [[cz, -sz, 0, 0], [sz, cz, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    m = mat_ident()
    for ch in order:
        m = mat_mul(m, {"X": mx, "Y": my, "Z": mz}[ch])
    return m


def translate_mat(t):
    return [[1, 0, 0, t[0]], [0, 1, 0, t[1]], [0, 0, 1, t[2]], [0, 0, 0, 1]]


def load(path=DEFAULT_FBX, order="XYZ"):
    version, top = fbx_read.read(path)
    objects = next(n for n in top if n.name == "Objects")
    connections = next(n for n in top if n.name == "Connections")

    nodes = {}
    for m in objects.find_all("Model"):
        uid = m.props[0]
        raw = m.props[1].split("\x00\x01")[0]
        t, pre = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
        p70 = m.find("Properties70")
        if p70:
            for p in p70.find_all("P"):
                if p.props[0] == "Lcl Translation":
                    t = [float(v) for v in p.props[4:7]]
                elif p.props[0] == "PreRotation":
                    pre = [float(v) for v in p.props[4:7]]
        nodes[uid] = {"uid": uid, "raw": raw, "t": t, "pre": pre,
                      "parent": None, "children": []}

    for c in connections.find_all("C"):
        if c.props[0] != "OO":
            continue
        child, parent = c.props[1], c.props[2]
        if child in nodes and parent in nodes:
            nodes[child]["parent"] = parent
            nodes[parent]["children"].append(child)

    def resolve(uid, pw):
        n = nodes[uid]
        local = mat_mul(translate_mat(n["t"]), euler_mat(n["pre"], order))
        w = mat_mul(pw, local)
        n["world"] = w
        n["pos"] = [w[0][3], w[1][3], w[2][3]]
        for ch in n["children"]:
            resolve(ch, w)

    for uid, n in nodes.items():
        if n["parent"] is None:
            resolve(uid, mat_ident())

    # Split engine bones (name_<index>) from helper nubs.
    bones = {}
    for n in nodes.values():
        raw = n["raw"]
        if raw.endswith("_notused"):
            continue
        idx = raw.rsplit("_", 1)
        if len(idx) == 2 and idx[1].isdigit():
            n["name"] = idx[0]
            n["index"] = int(idx[1])
            bones[idx[0]] = n

    # Nearest non-nub ancestor = the real parent in engine terms.
    for n in bones.values():
        p = n["parent"]
        while p is not None and "name" not in nodes[p]:
            p = nodes[p]["parent"]
        n["bone_parent"] = nodes[p]["name"] if p is not None else None

    return nodes, bones


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_FBX

    # Pick the Euler order that actually plants the hooves on the ground.
    best = None
    for order in ("XYZ", "ZYX"):
        _, bones = load(path, order)
        feet = [b["pos"][1] for n, b in bones.items() if "hoof" in n]
        err = sum(abs(y) for y in feet) / max(len(feet), 1)
        print(f"order {order}: mean |hoof Y| = {err:.4f}")
        if best is None or err < best[0]:
            best = (err, order)
    order = best[1]
    print(f"--> using {order}\n")

    nodes, bones = load(path, order)
    by_index = sorted(bones.values(), key=lambda b: b["index"])
    print(f"{'idx':>3}  {'bone':<22} {'parent':<22}        world (x, y, z)")
    for b in by_index:
        x, y, z = b["pos"]
        print(f"{b['index']:>3}  {b['name']:<22} {str(b['bone_parent']):<22} "
              f"({x:7.3f}, {y:7.3f}, {z:7.3f})")

    xs = [b["pos"][0] for b in by_index]
    ys = [b["pos"][1] for b in by_index]
    zs = [b["pos"][2] for b in by_index]
    print(f"\nbounds  X {min(xs):7.3f}..{max(xs):7.3f}   "
          f"Y {min(ys):7.3f}..{max(ys):7.3f}   Z {min(zs):7.3f}..{max(zs):7.3f}")

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "horse_rig.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(
            {b["name"]: {"index": b["index"], "parent": b["bone_parent"],
                         "pos": b["pos"], "local_t": b["t"], "pre": b["pre"]}
             for b in by_index},
            fh, indent=2)
    print(f"wrote {out}  ({len(by_index)} bones, euler order {order})")


if __name__ == "__main__":
    main()
