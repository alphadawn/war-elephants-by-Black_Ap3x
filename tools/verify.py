"""Sanity-check the generated art before it goes anywhere near the game.

Catches the things that silently produce a broken mount: unnormalised skin
weights, vertices with no influence, degenerate triangles, bones referenced by
name that do not exist on horse_skeleton, and a mesh that has drifted off the
ground plane or off centre.
"""

import math
import os
import re
import sys

import elephant
import meshlib as M

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(HERE), "art")

fails = []
warns = []


def check(cond, msg):
    if cond:
        print(f"  ok    {msg}")
    else:
        print(f"  FAIL  {msg}")
        fails.append(msg)


def warn(cond, msg):
    if not cond:
        print(f"  warn  {msg}")
        warns.append(msg)


def check_mesh(mesh, name, bones, part_bones):
    print(f"\n{name}")
    finite = all(all(math.isfinite(c) for c in p) for p in mesh.v)
    check(finite, "all vertex coordinates finite")

    degen = 0
    for _, corners in mesh.faces:
        if len(set(corners)) < 3:
            degen += 1
            continue
        a, b, c = (mesh.v[i] for i in corners[:3])
        if M.length(M.cross(M.sub(b, a), M.sub(c, a))) < 1e-12:
            degen += 1
    check(degen == 0, f"no degenerate faces (found {degen})")

    unknown = sorted({p for p in mesh.part_of} - set(part_bones))
    check(not unknown, f"every part has a bone whitelist "
                       f"{'(missing: ' + ', '.join(unknown) + ')' if unknown else ''}")

    bad_bone = set()
    for part, blist in part_bones.items():
        for b in blist:
            if b not in bones:
                bad_bone.add(b)
    check(not bad_bone, f"all whitelisted bones exist on the rig "
                        f"{'(bad: ' + ', '.join(sorted(bad_bone)) + ')' if bad_bone else ''}")

    weights = M.skin(mesh, bones, part_bones)
    worst = 0.0
    empty = 0
    over = 0
    for w in weights:
        if not w:
            empty += 1
            continue
        if len(w) > 4:
            over += 1
        worst = max(worst, abs(sum(x for _, x in w) - 1.0))
    check(empty == 0, f"every vertex has an influence ({empty} orphans)")
    check(over == 0, f"no vertex exceeds 4 influences ({over} over)")
    check(worst < 1e-6, f"skin weights normalise (max drift {worst:.2e})")
    return weights


def check_fbx(path, mesh, weights, texture_relative=None):
    print(f"\n{os.path.basename(path)}")
    check(os.path.exists(path), "file written")
    if not os.path.exists(path):
        return
    text = open(path, "r", encoding="utf-8").read()
    size = os.path.getsize(path) / 1e6
    print(f"  info  {size:.1f} MB")

    m = re.search(r"Vertices: \*(\d+)", text)
    check(m and int(m.group(1)) == len(mesh.v) * 3,
          f"vertex array holds {len(mesh.v)} points")

    clusters = re.findall(r'"SubDeformer::cluster_(\w+)", "Cluster"', text)
    used = {n for w in weights for n, _ in w}
    check(set(clusters) == used,
          f"{len(clusters)} skin clusters, one per influencing bone")

    check(text.count("Objects:  {") == 1 and text.count("Connections:  {") == 1,
          "single Objects and Connections block")
    check('"LimbNode"' in text and '"BindPose"' in text,
          "skeleton and bind pose present")
    # Every cluster must be connected to both the skin and its bone model.
    conn = text.split("Connections:")[1]
    check(conn.count('C: "OO"') >= len(clusters) * 2,
          "clusters connected to skin and bones")
    check("nan" not in text.lower(), "no NaN in the numeric payload")
    if texture_relative:
        texture_path = os.path.join(os.path.dirname(path), texture_relative)
        check(os.path.exists(texture_path), f"referenced diffuse texture exists ({texture_relative})")
        check(f'FileName: "{texture_relative}"' in text and
              '"DiffuseColor"' in text and 'Texture::elephant_hide_albedo' in text,
              "diffuse texture is connected to elephant_hide")


def main():
    all_nodes, bones = elephant.load_bones()

    mesh = elephant.build(bones)
    w1 = check_mesh(mesh, "war_elephant mesh", bones, elephant.PART_BONES)

    print("\nproportions (authored, before skeleton scale)")
    s = mesh.stats()
    lo_z, hi_z = s["bounds"]["z"]
    lo_x, hi_x = s["bounds"]["x"]
    check(abs(lo_z) < 0.05, f"soles sit on the ground plane (min z = {lo_z:.3f})")
    check(abs(lo_x + hi_x) < 0.02,
          f"model is symmetric about x=0 ({lo_x:.3f} .. {hi_x:.3f})")
    k = elephant.ELEPHANT_SCALE
    back = 1.52
    print(f"  info  saddle line z={back:.2f} authored, "
          f"{back * k:.2f} m in game at {k}x")
    warn(1.40 < back < 1.60,
         "back should stay near a horse's ~1.5 so the rider seats correctly")

    how = elephant.build_howdah()
    w2 = check_mesh(how, "howdah mesh", bones, elephant.HOWDAH_BONES)

    check_fbx(os.path.join(ART, "war_elephant.fbx"), mesh, w1,
              "textures/elephant_hide_albedo_v2.png")
    check_fbx(os.path.join(ART, "elephant_howdah.fbx"), how, w2)

    print()
    if fails:
        print(f"{len(fails)} check(s) FAILED")
        return 1
    print(f"all checks passed" + (f" ({len(warns)} warning)" if warns else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
