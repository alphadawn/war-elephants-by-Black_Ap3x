"""Verify the 60-bone elephant mesh and all 22 animation FBXs.

22 since 2026-09-13: the original 21 plus war_elephant_attack_run (tools/elephant_attack_run.py).
"""

from __future__ import annotations

import os
import sys

from fbx_read import read


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, "art", "bannerlord_export_reworked", "war_elephant")
MESH = os.path.join(PACKAGE, "mesh", "war_elephant_body.fbx")
ANIMATIONS = os.path.join(PACKAGE, "animations")

FEET = {
    "RigLFLegFoot_092",
    "RigRFLegFoot_093",
    "RigLBLegFoot_094",
    "RigRBLegFoot_095",
}
REMOVED_TRUNK = {
    "RigTrunk1_072",
    "RigTrunk5_076",
    "RigTrunk6_077",
    "RigTrunk8_079",
    "RigTrunk9_080",
}


def text(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return value.replace("\x00\x01", "|").split("|", 1)[0]


def walk(nodes):
    for node in nodes:
        yield node
        yield from walk(node.children)


def describe(path):
    _version, roots = read(path)
    models = []
    stacks = []
    geometries = []
    for node in walk(roots):
        if node.name == "Model" and len(node.props) >= 3:
            models.append((text(node.props[1]), text(node.props[2])))
        elif node.name == "AnimationStack" and len(node.props) >= 2:
            stacks.append(text(node.props[1]))
        elif node.name == "Geometry" and len(node.props) >= 3:
            geometries.append((text(node.props[1]), text(node.props[2])))
    bones = [name for name, kind in models if kind in {"LimbNode", "Limb"}]
    return {
        "bones": bones,
        "stacks": stacks,
        "geometries": geometries,
        "models": models,
    }


def main():
    failures = []
    mesh = describe(MESH)
    mesh_bones = mesh["bones"]

    def check(condition, message):
        if condition:
            print("  ok   " + message)
        else:
            print("  FAIL " + message)
            failures.append(message)

    print("war_elephant_body.fbx")
    check(len(mesh_bones) == 60, "mesh skeleton has 60 bones")
    check(FEET <= set(mesh_bones), "mesh skeleton contains all four foot bones")
    check(not (REMOVED_TRUNK & set(mesh_bones)),
          "mesh skeleton omits the approved five trunk bones")
    check(not mesh["stacks"], "mesh file has no animation take")

    files = sorted(name for name in os.listdir(ANIMATIONS)
                   if name.lower().endswith(".fbx"))
    check(len(files) == 22, "animation directory contains exactly 22 FBXs")
    seen_stacks = set()
    for filename in files:
        path = os.path.join(ANIMATIONS, filename)
        clip = os.path.splitext(filename)[0]
        info = describe(path)
        print("\n" + filename)
        check(info["bones"] == mesh_bones,
              "bone names and order exactly match the mesh skeleton")
        check(FEET <= set(info["bones"]), "all four foot bones are animated")
        check(not (REMOVED_TRUNK & set(info["bones"])),
              "removed trunk bones are absent")
        check(not info["geometries"], "animation FBX contains no mesh geometry")
        check(len(info["stacks"]) == 1, "file contains one animation take")
        if len(info["stacks"]) == 1:
            stack = info["stacks"][0]
            check(stack == clip, "take name matches %s" % clip)
            check(stack not in seen_stacks, "take name is unique")
            seen_stacks.add(stack)

    print("\n" + ("PASS" if not failures else "FAILED"))
    if failures:
        print("%d check(s) failed" % len(failures))
        return 1
    print("60-bone mesh and all 22 clips are structurally synchronized")
    return 0


if __name__ == "__main__":
    sys.exit(main())
