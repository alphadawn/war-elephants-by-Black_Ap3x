"""Put ENGINE_HUMAN itself into the compiled skeleton's basis, then re-pose it.

WHY THERE IS ONLY ONE RIG NOW
-----------------------------
This script used to import a second armature, CANON_HUMAN, built from the
compiled skeleton, retarget the pose onto that, and export from it. ENGINE_HUMAN
kept the mesh and CANON_HUMAN kept the correct bone axes, so the rig you could
SEE was never the rig that shipped. That cost a lot of time and produced two
specific bugs:

  * ENGINE_HUMAN's rest pelvis sat at (0, -0.878, 4.026), the elephant's seat
    height, because building the preview rig applied the placement into the rest
    data. Playing a clip that lifts the pelvis onto the seat therefore stacked
    4.026 + 3.4 and the rider previewed 7.3 m in the air, which made the
    animation impossible to judge by eye.
  * The two rests disagreed on 23 of 28 bone ORIENTATIONS by up to 180 degrees
    (head 180.0, neck 178.1, hands 173.9, calves 140-152), so nothing could be
    copied between them except through the retarget below.

So ENGINE_HUMAN's rest is now REBUILT from the compiled skeleton in place. It
keeps its name, its bone names, its vertex groups and its mesh, and it gains the
correct basis and a grounded root. One rig, which is the one you look at and the
one that ships.

THE MESH DOES NOT MOVE WHEN THE REST CHANGES
--------------------------------------------
Blender's armature deform is sum(w * pose * rest^-1 * v), which is the identity
at rest for ANY rest, so re-writing the rest data cannot disturb the mesh while
the pose matches it. Measured after the rebuild: worst vertex movement 1.8e-07 m.

Which is exactly why the MESH has to be moved by hand to follow it. The four
PREVIEW_* meshes hold their alignment to the rig in their own OBJECT transform,
and it is two things at once: the 3.1 m seat lift and a 180 degree turn about Z.
Resetting that matrix instead of translating it threw the turn away and left the
body facing the tail while the skeleton faced the head. The mesh is shifted by the
same translation the rest moved by, and an assert below checks that left bones
still drive left-side flesh.

WHAT TRANSFERS, AND WHAT DOES NOT
---------------------------------
Euler angles are meaningless across a change of basis, so the approved pose in
solved_angles.json cannot be copied onto the rebuilt rest. Nor can world
orientations: copying those forces the ROLL to match too, and that is what
arrived in game as flipped arms, legs and neck.

What defines the pose is where the bones GO. So the pre-rebuild rig is appended
from war_elephant_RIDER_ENGINE_RIG.blend as a transient source, posed from
solved_angles.json, and each bone of the rebuilt rig is AIMED at its child's
approved position. Worst bone position error 0.017 m, inside the 0.06 m the two
rests differ by anyway. Tip bones with nothing to aim at keep the rest-relative
bend D = rest^-1 . pose, which is the same anatomical quantity in both bases.

The source is transient and is deleted before saving. Do not leave a second human
in the file.

One deliberate change is made to the approved pose after all of that: the gaze is
lowered by LOOK_DOWN_DEG, because the pose as approved had him looking 23 degrees
ABOVE the horizon, over the elephant's head. It is applied after the proof so the
retarget is still measured against the pose that was signed off, and reported on
its own.

Usage:
  blender --background --factory-startup --python tools/rider/1_retarget_pose.py
"""
import json
import math
import os
import re

import bpy
from mathutils import Euler, Matrix, Vector

# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
HERE = ROOT + "/tools/rider"
SRC_BLEND = ROOT + "/art/elephant_glb/war_elephant_RIDER_ENGINE_RIG.blend"
BLEND = ROOT + "/art/elephant_glb/war_elephant_RIDER_CANON.blend"
SKEL_JSON = HERE + "/canonical_human_skeleton.json"
OUT_JSON = HERE + "/solved_angles_canonical.json"

RIG = "ENGINE_HUMAN"
PELVIS = "bip01_pelvis_0"
NECK, HEAD = "bip01_neck_12", "bip01_head_13"
# The game's mount frame is Blender's elephant turned 180 degrees about Z. See
# section 5, and ENGINE_FROM_BLENDER in 4_export_anim_clips.py.
ENGINE_FROM_BLENDER = Matrix.Rotation(math.pi, 4, 'Z')

# HOW FAR BELOW THE HORIZON THE RIDER LOOKS.
#
# Art direction, not a measurement: the approved pose left him staring over the
# elephant's head. Degrees down from wherever the retargeted pose put his gaze,
# applied after the proof below so the retarget is still checked against the pose
# that was actually approved. Split between the neck and the head, because a real
# nod bends both and hinging the skull alone reads as a chin tuck.
LOOK_DOWN_DEG = 40.0
LOOK_DOWN_SPLIT = ((NECK, 0.4), (HEAD, 0.6))
BASE = json.load(open(HERE + "/solved_angles.json", encoding="utf-8"))["idle"]["angles"]
report = {"source_pose": "solved_angles.json : idle"}

# Reuse the open session when it is already this file, so interactive viewport
# work is not thrown away. Background runs open it themselves.
LIVE = (not bpy.app.background
        and bpy.data.filepath
        and os.path.normcase(os.path.abspath(bpy.data.filepath))
        == os.path.normcase(os.path.abspath(BLEND)))
if not LIVE:
    bpy.ops.wm.open_mainfile(filepath=BLEND if os.path.exists(BLEND) else SRC_BLEND)
report["live_interactive"] = bool(LIVE)


# ---------------------------------------------------------------------------
# 1. the compiled skeleton's rest, as world matrices
def _local(r):
    """A compiled rest_frame (column major, 16 floats) as a Blender matrix."""
    return Matrix(((r[0], r[4], r[8], r[12]),
                   (r[1], r[5], r[9], r[13]),
                   (r[2], r[6], r[10], r[14]),
                   (0.0, 0.0, 0.0, 1.0)))


skel = json.load(open(SKEL_JSON, encoding="utf-8"))["bones"]
# The trailing _<N> in human_skeleton.fbx IS the bone index, and all 28 line up
# in order with the compiled skeleton, whose names carry no suffix.
names = ["%s_%d" % (b["name"], i) for i, b in enumerate(skel)]
world = []
for b in skel:
    m = _local(b["rest"])
    world.append((world[b["parent"]] @ m) if b["parent"] >= 0 else m)
target = dict(zip(names, world))
kids = {}
for i, b in enumerate(skel):
    kids.setdefault(b["parent"], []).append(i)
report["canonical_bones"] = len(skel)

# ---------------------------------------------------------------------------
# 2. the approved pose, off the PRE-REBUILD rig, appended transiently
def purge_source():
    """Remove the transient source rig, however it came to be left behind.

    An assert firing between the append and the delete leaves a second 31-bone
    human in the file, and it does not always land under the name it was given:
    appending an object called ENGINE_HUMAN next to one that already exists gets
    it renamed ENGINE_HUMAN.001, and a copy orphaned that way belongs to no
    collection at all, so it is invisible in the outliner while still being the
    second human this script exists to abolish. Sweep by SHAPE, not by name, and
    call it at both ends.
    """
    gone = []
    for o in list(bpy.data.objects):
        if o.type != 'ARMATURE' or o.name == RIG:
            continue
        orphan = not o.users_collection and PELVIS in o.data.bones
        if o.name == "SRC_POSE" or re.match(r"^%s\.\d+$" % re.escape(RIG), o.name) \
                or orphan:
            arm = o.data
            gone.append(o.name)
            bpy.data.objects.remove(o, do_unlink=True)
            if arm.users == 0:
                bpy.data.armatures.remove(arm)
    return gone


report["purged_before"] = purge_source()
with bpy.data.libraries.load(SRC_BLEND, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == RIG]
old = dst.objects[0]
old.name = "SRC_POSE"
bpy.context.collection.objects.link(old)
for c in [c for c in old.constraints if c.type == 'CHILD_OF']:
    old.constraints.remove(c)
old.animation_data_clear()
old.matrix_world = Matrix.Identity(4)
for pb in old.pose.bones:
    pb.rotation_mode = 'XYZ'
    rx, ry, rz = BASE.get(pb.name) or (0.0, 0.0, 0.0)
    pb.rotation_euler = Euler((math.radians(rx), math.radians(ry),
                               math.radians(rz)), 'XYZ')
    pb.location = (0.0, 0.0, 0.0)
bpy.context.view_layer.update()

# D = rest^-1 . pose, the bend in the bone's own frame. This is the only thing
# that survives a change of basis; the raw orientation does not.
delta, approved_head = {}, {}
for pb in old.pose.bones:
    rest = (old.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
    pose = (old.matrix_world @ pb.matrix).to_3x3().normalized()
    delta[pb.name] = rest.inverted() @ pose
    approved_head[pb.name] = (old.matrix_world @ pb.matrix).to_translation()
approved_pelvis = approved_head[PELVIS]
report["source_bones"] = len(delta)

# ---------------------------------------------------------------------------
# 3. rebuild ENGINE_HUMAN's rest from the compiled skeleton, in place
rig = bpy.data.objects[RIG]
rig.animation_data_clear()
for c in [c for c in rig.constraints if c.type == 'CHILD_OF']:
    rig.constraints.remove(c)
rig.matrix_world = Matrix.Identity(4)
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
rest_was = {b.name: b.matrix_local.to_translation().copy() for b in rig.data.bones}

bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
arm = rig.data
# The three _nub_notused helpers are not bones in the compiled skeleton, and a
# track for a bone the skeleton does not have shifts every later track onto the
# wrong bone if the engine binds by index. No vertex group references them.
report["dropped"] = [eb.name for eb in arm.edit_bones if eb.name not in target]
for nm in report["dropped"]:
    arm.edit_bones.remove(arm.edit_bones[nm])
for i, nm in enumerate(names):
    eb = arm.edit_bones.get(nm) or arm.edit_bones.new(nm)
    head = target[nm].to_translation()
    ch = kids.get(i, [])
    length = (max(0.02, (target[names[ch[0]]].to_translation() - head).length)
              if ch else 0.05)
    # head/tail first so the bone has a length, then matrix for the exact axes:
    # setting eb.matrix on a zero length bone is discarded.
    eb.head = head
    eb.tail = head + Vector((0.0, length, 0.0))
    eb.matrix = target[nm]
    eb.length = length
for i, b in enumerate(skel):
    eb = arm.edit_bones[names[i]]
    eb.parent = arm.edit_bones[names[b["parent"]]] if b["parent"] >= 0 else None
    eb.use_connect = False
bpy.ops.object.mode_set(mode='OBJECT')

# THE MESH MOVES WITH THE REST, BY THE SAME TRANSLATION. IT IS NEVER ZEROED.
#
# The preview meshes carry their alignment to the rig in their OBJECT transform,
# and it is TWO things: a 3.11 m lift onto the elephant and a 180 degree turn
# about Z. An earlier version reset that whole matrix, because the lift was
# plainly visible in the translation and the scale read (1, 1, 1). That threw the
# turn away with it: the body faced the tail while the skeleton faced the head,
# every left bone drove right-side flesh, and the hands sat 1.40 m from their own
# vertex groups.
#
# A 180 degree yaw hides in a matrix that looks unit-scaled and axis-aligned, so
# never reset a transform you have not decomposed. The rest moved by a pure
# translation, so the mesh moves by the same one and KEEPS its rotation.
_shift = rig.data.bones[PELVIS].matrix_local.to_translation() - rest_was[PELVIS]
for o in rig.children:
    if o.type == 'MESH':
        _m = o.matrix_world.copy()
        o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_world = Matrix.Translation(_shift) @ _m
bpy.context.view_layer.update()
report["mesh_shift"] = [round(v, 4) for v in _shift]

# PROVE THE MESH AND THE SKELETON STILL AGREE. A left bone must drive left-side
# flesh. At rest the deform is the identity, so the vertex data IS the deformed
# mesh and the weighted centre of each vertex group should sit on its own bone.
# This is the check that would have caught the reset in the same second it
# happened, instead of leaving a rider whose body faced backwards.
_cent = {}
for o in rig.children:
    if o.type != 'MESH':
        continue
    _gi = {g.index: g.name for g in o.vertex_groups}
    _acc = {}
    for v in o.data.vertices:
        co = o.matrix_world @ v.co
        for g in v.groups:
            nm = _gi.get(g.group)
            if nm and g.weight > 0.0:
                a = _acc.setdefault(nm, [Vector((0.0, 0.0, 0.0)), 0.0])
                a[0] += co * g.weight
                a[1] += g.weight
    for nm, (s, w) in _acc.items():
        if w > 1e-6:
            _cent[nm] = s / w if nm not in _cent else (_cent[nm] + s / w) / 2.0

_pairs, _worst, _worst_bone = 0, 0.0, None
for nm, c in _cent.items():
    b = rig.data.bones.get(nm)
    if b is None:
        continue
    h = b.matrix_local.to_translation()
    if (c - h).length > _worst:
        _worst, _worst_bone = (c - h).length, nm
    if abs(h.x) > 0.05:                     # a bone clearly on one side or other
        _pairs += 1
        assert c.x * h.x > 0, (
            "%s sits at x %+.3f but the flesh weighted to it is at x %+.3f: the "
            "mesh is turned around relative to the skeleton" % (nm, h.x, c.x))
report["mesh_bone_sides_checked"] = _pairs
report["worst_group_to_bone"] = [_worst_bone, round(_worst, 4)]
assert _pairs >= 8, "only %d sided bones to check the mesh against" % _pairs

# and the mesh must FACE the way the skeleton faces. Sides alone cannot see a
# mirror, and a mirrored bind would pass the test above unnoticed; toes ahead of
# ankles is a direction, and it is the one that was wrong.
def _fwd(a, b, get):
    v = get(a) - get(b)
    v.z = 0.0
    return v.normalized() if v.length > 1e-6 else Vector((0.0, 0.0, 0.0))


_mf = _fwd("bip01_l_toe0_4", "bip01_l_foot_3", lambda n: _cent[n])
_bf = _fwd("bip01_l_toe0_4", "bip01_l_foot_3",
           lambda n: rig.data.bones[n].matrix_local.to_translation())
report["mesh_faces_the_skeleton"] = round(_mf.dot(_bf), 3)
assert _mf.dot(_bf) > 0.5, (
    "the mesh's toes point %s and the skeleton's point %s: the mesh is turned "
    "around relative to the rig" % ([round(v, 2) for v in _mf],
                                    [round(v, 2) for v in _bf]))

worst_or = worst_pos = 0.0
for nm in names:
    got = rig.data.bones[nm].matrix_local
    q = (got.to_3x3().normalized().inverted()
         @ target[nm].to_3x3().normalized()).to_quaternion()
    worst_or = max(worst_or, abs(math.degrees(q.angle)))
    worst_pos = max(worst_pos, (got.to_translation()
                                - target[nm].to_translation()).length)
report["rest_orientation_error_deg"] = round(worst_or, 6)
report["rest_position_error_m"] = round(worst_pos, 8)
report["rest_pelvis"] = [round(v, 4) for v in
                         rig.data.bones[PELVIS].matrix_local.to_translation()]
report["rest_pelvis_was"] = [round(v, 4) for v in rest_was[PELVIS]]
assert worst_or < 1e-3 and worst_pos < 1e-5, "rest did not land on the compiled skeleton"

# the mesh must be untouched at rest, whatever the rest data says
dg = bpy.context.evaluated_depsgraph_get()
worst_def = 0.0
for o in rig.children:
    if o.type != 'MESH':
        continue
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    for i, v in enumerate(me.vertices):
        worst_def = max(worst_def, (v.co - o.data.vertices[i].co).length)
    ev.to_mesh_clear()
report["mesh_deform_at_rest_m"] = round(worst_def, 8)
assert worst_def < 1e-4, "the rest rebuild moved the mesh"

# ---------------------------------------------------------------------------
# 4. solve the pose, parent first, so each bone sees a settled parent
order = []


def walk(bone):
    order.append(bone.name)
    for c in bone.children:
        walk(c)


for b in rig.data.bones:
    if b.parent is None:
        walk(b)
for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'

missing, solved = [], 0
for name in order:
    if name not in delta:
        missing.append(name)
        continue
    pb = rig.pose.bones[name]
    if name == PELVIS:
        # the root has no child direction that defines it, so it keeps the
        # rest-relative bend, which measured best for it
        rest = (rig.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
        m = pb.matrix.copy()
        pb.matrix = (Matrix.Translation(m.to_translation())
                     @ (rest @ delta[name]).to_4x4())
    else:
        # AIM EACH BONE AT WHERE ITS CHILD BELONGS. Copying the world
        # orientation instead forces the roll to match, and these two rests
        # deliberately have different bone axes, so every limb whose roll
        # differs comes out twisted: 0.140 m error against 0.017 m for the aim.
        kid = [c.name for c in pb.bone.children if c.name in approved_head]
        aimed = False
        if kid and name in approved_head:
            here = pb.matrix.to_translation()
            have = rig.pose.bones[kid[0]].matrix.to_translation() - here
            want = approved_head[kid[0]] - approved_head[name]
            if have.length > 1e-6 and want.length > 1e-6:
                q = have.normalized().rotation_difference(want.normalized())
                m = pb.matrix.copy()
                pb.matrix = (Matrix.Translation(m.to_translation())
                             @ (q.to_matrix() @ m.to_3x3().normalized()).to_4x4())
                aimed = True
        if not aimed:
            # A tip bone, or a child sitting on top of this one. Keep the
            # transferred bend, NOT the old rig's absolute world orientation:
            # that pins the bone to a fixed world direction whichever way the
            # body faces, which is how the hands and head once ended up
            # front-facing while the torso pointed the other way.
            rest = (rig.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
            pb.matrix = (Matrix.Translation(pb.matrix.to_translation())
                         @ (rest @ delta[name]).to_4x4())
    bpy.context.view_layer.update()
    solved += 1
report["solved"] = solved
report["not_in_source"] = missing

# ---------------------------------------------------------------------------
# 5. FACE THE WAY THE ELEPHANT FACES -- IN THE ENGINE'S FRAME, NOT BLENDER'S.
#
# The clip is played in the game's mount frame, which is Blender's elephant turned
# 180 degrees about Z: Blender's elephant faces -Y, the compiled one faces +Y. The
# handoff already said "Blender +Y is backward; the engine's is forward."
#
# This used to measure against Blender's -Y, found the approved pose's hands
# pointing +Y, and yawed the rider 180 degrees to "fix" it. In game that sat him
# facing the tail. The clip the user confirmed in game, b8c5b36, carried a 0
# degree turn. Measured against the engine's forward the approved pose already
# faces the right way, and the yaw below comes out near zero, which is the check.
# The angle is still MEASURED, so a pose that genuinely faced wrong would still be
# corrected.
_yaw = Matrix.Identity(3)
ele = bpy.data.objects.get("__CLEAN60_Rig")


def _flat(v):
    w = v.copy()
    w.z = 0.0
    return w.normalized() if w.length > 1e-6 else None


def _h(o, b):
    pb = o.pose.bones.get(b)
    return (o.matrix_world @ pb.matrix).to_translation() if pb else None


def _rest(o, b):
    """Where a bone sits in the REST pose, whatever frame the scene is on."""
    bone = o.data.bones.get(b)
    return (o.matrix_world @ bone.matrix_local).to_translation() if bone else None


if ele is not None:
    # MEASURE THE ELEPHANT AT REST, NOT AT WHATEVER FRAME IS LOADED.
    #
    # Reading its POSED head and pelvis made this script's output depend on the
    # scene's current frame: run with the walk parked at frame 20 and the animal
    # is mid-stride, so the yaw came out 175.34 instead of 179.39 and the base
    # pose the exporter then builds every clip on quietly moved four degrees. The
    # rider's facing belongs to the animal's body, not to one frame of its gait.
    fwd = _flat(ENGINE_FROM_BLENDER.to_3x3()
                @ (_rest(ele, "RigHead_039") - _rest(ele, "RigPelvis_03")))
    assert fwd.y > 0.9, "the elephant's head should be at engine +Y, got %s" % fwd
    hands = (_h(rig, "bip01_l_hand_19") + _h(rig, "bip01_r_hand_26")) / 2.0
    hd = _flat(hands - _h(rig, PELVIS))
    if fwd and hd:
        ang = math.atan2(hd.x * fwd.y - hd.y * fwd.x, hd.x * fwd.x + hd.y * fwd.y)
        pb = rig.pose.bones[PELVIS]
        m = pb.matrix.copy()
        R = Matrix.Rotation(-ang, 4, 'Z')
        _yaw = R.to_3x3()
        pb.matrix = (Matrix.Translation(m.to_translation())
                     @ (R.to_3x3() @ m.to_3x3().normalized()).to_4x4())
        bpy.context.view_layer.update()
        hd2 = _flat(((_h(rig, "bip01_l_hand_19")
                      + _h(rig, "bip01_r_hand_26")) / 2.0) - _h(rig, PELVIS))
        report["yaw_applied_deg"] = round(math.degrees(-ang), 2)
        report["hands_vs_elephant_forward_before"] = round(hd.dot(fwd), 3)
        report["hands_vs_elephant_forward_after"] = round(hd2.dot(fwd), 3)

# ---------------------------------------------------------------------------
# 6. prove it. GEOMETRY is basis independent: every bone must sit in the same
# place relative to the pelvis as it does in the approved pose, yawed with it.
worst, offenders = 0.0, []
gp = (rig.matrix_world @ rig.pose.bones[PELVIS].matrix).to_translation()
for name in order:
    if name not in approved_head:
        continue
    got = (rig.matrix_world @ rig.pose.bones[name].matrix).to_translation() - gp
    d = (got - _yaw @ (approved_head[name] - approved_pelvis)).length
    worst = max(worst, d)
    if d > 0.01:
        offenders.append({"bone": name, "off_by_m": round(d, 4)})
report["worst_bone_position_error_m"] = round(worst, 5)
report["offenders"] = offenders

# ---------------------------------------------------------------------------
# 6b. LOWER THE GAZE.
#
# Deliberately AFTER the proof above: that check exists to show the retarget did
# not alter the approved pose, and this does alter it, so it is applied and
# reported separately rather than being folded into the same number.
#
# Which euler component pitches the head is MEASURED, not assumed. These bones'
# local axes are not anatomical -- the compiled skeleton does not point a bone at
# its own child -- so the axis is found by nudging each component 5 degrees and
# keeping whichever moves the gaze most.
_rm = rig.data.bones[HEAD].matrix_local.to_3x3().normalized()
_rf = (rig.data.bones["bip01_l_toe0_4"].matrix_local.to_translation()
       - rig.data.bones["bip01_l_foot_3"].matrix_local.to_translation())
_rf.z = 0.0
_rf.normalize()
# the head's own axis that points out of the face, taken at REST where the
# skeleton is neutral and its forward is unambiguous
_gaze_col, _gaze_sgn = max(((c, s) for c in range(3) for s in (1.0, -1.0)),
                           key=lambda cs: (_rm.col[cs[0]] * cs[1]).dot(_rf))


def _pitch():
    """Degrees the gaze sits above the horizon."""
    m = (rig.matrix_world @ rig.pose.bones[HEAD].matrix).to_3x3().normalized()
    g = (m.col[_gaze_col] * _gaze_sgn).normalized()
    return math.degrees(math.asin(max(-1.0, min(1.0, g.z))))


def _pitch_gain(bone, idx, step=5.0):
    pb = rig.pose.bones[bone]
    was = _pitch()
    e = list(pb.rotation_euler)
    e[idx] += math.radians(step)
    pb.rotation_euler = Euler(e, 'XYZ')
    bpy.context.view_layer.update()
    got = _pitch()
    e[idx] -= math.radians(step)
    pb.rotation_euler = Euler(e, 'XYZ')
    bpy.context.view_layer.update()
    return (got - was) / step


_levers = []
for _bone, _share in LOOK_DOWN_SPLIT:
    _g = [_pitch_gain(_bone, i) for i in range(3)]
    _i = max(range(3), key=lambda k: abs(_g[k]))
    _levers.append((_bone, _share, _i, _g[_i]))
report["gaze_levers"] = [[b, i, round(g, 3)] for b, _s, i, g in _levers]

_before = _pitch()
_target = _before - LOOK_DOWN_DEG
for _step in range(4):
    _err = _target - _pitch()
    if abs(_err) < 0.05:
        break
    for _bone, _share, _i, _g in _levers:
        if abs(_g) > 1e-3:
            pb = rig.pose.bones[_bone]
            e = list(pb.rotation_euler)
            e[_i] += math.radians(_share * _err / _g)
            pb.rotation_euler = Euler(e, 'XYZ')
    bpy.context.view_layer.update()
report["gaze_pitch_before"] = round(_before, 2)
report["gaze_pitch_after"] = round(_pitch(), 2)
report["looked_down_deg"] = round(_before - _pitch(), 2)
assert abs((_before - _pitch()) - LOOK_DOWN_DEG) < 1.0, (
    "asked for %.1f degrees of look down, got %.1f"
    % (LOOK_DOWN_DEG, _before - _pitch()))

# ---------------------------------------------------------------------------
# 7. write the pose in the exporter's own format
angles = {}
for name in order:
    if name in delta:
        e = rig.pose.bones[name].rotation_euler
        angles[name] = [round(math.degrees(e.x), 4), round(math.degrees(e.y), 4),
                        round(math.degrees(e.z), 4)]
json.dump({"idle": {"angles": angles,
                    "note": "the approved pose retargeted onto ENGINE_HUMAN in "
                            "the compiled-skeleton basis by "
                            "tools/rider/1_retarget_pose.py; do not hand edit"}},
          open(OUT_JSON, "w", encoding="utf-8"), indent=1)
report["wrote"] = OUT_JSON

report["purged_after"] = purge_source()
for a in list(bpy.data.armatures):
    if a.users == 0:
        bpy.data.armatures.remove(a)
report["armatures_left"] = sorted(o.name for o in bpy.data.objects
                                  if o.type == 'ARMATURE')
assert not [n for n in report["armatures_left"]
            if PELVIS in bpy.data.objects[n].data.bones and n != RIG], (
    "a second human rig survived: %s" % report["armatures_left"])
# PREVIEW ONLY: the pose is authored in the engine's frame, so turn the rider
# object into Blender's elephant frame to draw him on the Blender elephant. The
# exporter sets the rig back to identity before writing anything.
rig.matrix_world = ENGINE_FROM_BLENDER.inverted()
bpy.context.view_layer.update()
if not LIVE:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    report["saved"] = BLEND
print("###JSON###" + json.dumps(report, indent=1))
