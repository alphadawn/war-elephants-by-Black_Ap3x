"""Build a Blender armature from the engine's COMPILED human skeleton.

WHY THIS EXISTS
---------------
The rider's pose arrives in game twisted at the knees, spine and neck, and no
import flag fixes it, because the fault is per-bone.

Our rider rig was built from modding_resources/skeletons/human_skeleton.fbx.
That is an AUTHORING file and it is not in the same basis as the skeleton the
game actually runs. Comparing bone rest offsets against the compiled skeleton in
Native/AssetPackages/skeletons.tpac, 9 of 27 bones are permuted:

    bip01_l_thigh   compiled (0, 0, 0.1001)   authoring (0.1, 0, 0)    X<->Z
    bip01_spine     compiled (0.0944, 0, 0)   authoring (0, 0.094, 0)  X<->Y
    bip01_neck      compiled (0.1602, -0.017, 0)   authoring (0.161, 0, 0)

The mechanism is PreRotation. The authoring FBX stores joint orientation there on
all 31 nodes; Blender consumes it on import and bakes it into Lcl Rotation on
export, emitting PreRotation on 0 of 31. The joint-orientation bridge is lost, so
the Kit binds our rotations to its own skeleton around the wrong per-bone axes.

The elephant does not suffer this: its rig was built FROM its compiled skeleton,
and 9 of 9 bone offsets match exactly, which is why it animates correctly.

So build the rider rig the same way, from the compiled skeleton, and the basis
problem cannot arise. Preflight 6h is the check.

WHAT IT PRODUCES
----------------
An armature named CANON_HUMAN with the 28 bones the engine actually has, each
placed by the compiled skeleton's own rest_frame, parented as the compiled
skeleton parents them, and named with the _<index> suffix the Kit expects
(bip01_pelvis_0 ... bip01_r_finger0_27), because the trailing number IS the bone
index and the importer matches on it.

Usage:
  blender --background --factory-startup --python tools/rider/0_build_canonical_rig.py
"""
import json
import os
import sys

import bpy
from mathutils import Matrix, Vector

# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
SKEL = (r"C:\Program Files (x86)\Steam\steamapps\common"
        r"\Mount & Blade II Bannerlord\Modules\Native\AssetPackages\skeletons.tpac")
OUT = ROOT + "/art/elephant_glb/canonical_human.blend"

# Blender's Python has no lz4, so the skeleton is dumped to JSON first by
# system Python. Regenerate it with tools/rider/dump_canonical_skeleton.py.
_JSON = ROOT + "/tools/rider/canonical_human_skeleton.json"
_data = json.load(open(_JSON, encoding="utf-8"))
bones = [{"name": b["name"], "parent_idx": b["parent"], "rest_frame": b["rest"]}
         for b in _data["bones"]]
report = {"source": _data["source"], "bone_count": len(bones)}


def local_matrix(rest_frame):
    """The compiled rest_frame is 16 floats, row major, translation last row."""
    r = rest_frame
    m = Matrix(((r[0], r[4], r[8], r[12]),
                (r[1], r[5], r[9], r[13]),
                (r[2], r[6], r[10], r[14]),
                (0.0, 0.0, 0.0, 1.0)))
    return m


# world matrix per bone, by walking the parent chain the compiled skeleton gives
world = []
for b in bones:
    lm = local_matrix(b["rest_frame"])
    p = b["parent_idx"]
    world.append((world[p] @ lm) if p >= 0 else lm)

# a fresh file with nothing but the rig
bpy.ops.wm.read_factory_settings(use_empty=True)
arm = bpy.data.armatures.new("CANON_HUMAN")
rig = bpy.data.objects.new("CANON_HUMAN", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')

# children, so a bone can be given a length that points at its child
kids = {}
for i, b in enumerate(bones):
    kids.setdefault(b["parent_idx"], []).append(i)

ebs = []
for i, b in enumerate(bones):
    name = "%s_%d" % (b["name"], i)          # the suffix IS the bone index
    eb = arm.edit_bones.new(name)
    wm = world[i]
    head = wm.to_translation()
    # length: reach the first child if there is one, else a small stub
    ch = kids.get(i, [])
    if ch:
        length = max(0.02, (world[ch[0]].to_translation() - head).length)
    else:
        length = 0.05
    eb.head = head
    eb.tail = head + Vector((0.0, length, 0.0))
    eb.matrix = wm @ Matrix.Scale(1.0, 4)
    eb.length = length
    ebs.append(eb)

for i, b in enumerate(bones):
    if b["parent_idx"] >= 0:
        ebs[i].parent = ebs[b["parent_idx"]]
        ebs[i].use_connect = False

bpy.ops.object.mode_set(mode='OBJECT')

# prove it: every bone's rest offset must reproduce the compiled skeleton
worst = 0.0
rows = []
for i, b in enumerate(bones):
    name = "%s_%d" % (b["name"], i)
    bone = arm.bones[name]
    got = bone.matrix_local.to_translation()
    if b["parent_idx"] >= 0:
        parent = arm.bones["%s_%d" % (bones[b["parent_idx"]]["name"], b["parent_idx"])]
        got = (parent.matrix_local.inverted() @ bone.matrix_local).to_translation()
    want = Vector(local_matrix(b["rest_frame"]).to_translation())
    d = (got - want).length
    worst = max(worst, d)
    if d > 0.001:
        rows.append({"bone": name,
                     "want": [round(v, 4) for v in want],
                     "got": [round(v, 4) for v in got]})
report["worst_offset_error"] = round(worst, 6)
report["mismatched"] = rows
report["bones"] = ["%s_%d" % (b["name"], i) for i, b in enumerate(bones)]

os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
report["saved"] = OUT
print("###JSON###" + json.dumps(report, indent=1))
