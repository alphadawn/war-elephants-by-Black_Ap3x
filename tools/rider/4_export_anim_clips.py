"""Export rider_elephant_idle / _walk / _run as animated FBX clips.

Rebuilds the three actions from solved_angles.json if they are not in the file,
so it does not matter whether the live Blender session was saved: the pose data
lives in JSON, and the sway is derived from the elephant's own clips.

WHAT THE CLIPS CONTAIN
  base posture   the approved seated pose, retargeted onto the compiled skeleton's
                 basis by 1_retarget_pose.py (solved_angles_canonical.json)
  the pelvis     WELDED to RigSeat, position and rotation, every frame, no lag
  the body       resisting that seat: the chest keeps only part of the lean, the
                 sway travels up the spine a frame per vertebra, the head is held
                 level, and the hands hold their height while the saddle drops
  frame 0        the neutral bind pose, which the engine differences against

Nothing above is a guessed rotation amount. The seat's real motion is measured off
the elephant's own clips and every correction is divided by a gain measured on the
rig, so the numbers in SPEC are fractions of a motion the animal really has.

Lengths match the elephant's own clips exactly, at 24 fps:
  idle  Clean60_Idle_FIX    41 frames
  walk  Clean60_Walk_FIX    61 frames
  run   Clean60_Charge_FIX  43 frames

Usage:
  blender --background --factory-startup --python tools/rider/4_export_anim_clips.py
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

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
# RIDER_BLEND / RIDER_OUT: try a change on a copy without touching the project's own files
BLEND = os.environ.get("RIDER_BLEND") or (
    ROOT + "/art/elephant_glb/war_elephant_RIDER_CANON.blend")
OUT = os.environ.get("RIDER_OUT") or (
    ROOT + "/art/bannerlord_export_reworked/war_elephant/rider")

# HOW MUCH THE BODY RESISTS THE RIDE, PER CLIP.
#
# The seat is not gentle. Measured off the elephant's own clips, RigSeat's motion
# relative to the animal, as amplitudes (so double them for peak to peak):
#
#   idle     z  0.4 cm    roll 0.0 deg   pitch 2.0 deg   yaw 0.0 deg   x  0.0 cm
#   walk     z 13.5 cm    roll 6.1 deg   pitch 4.3 deg   yaw 5.1 deg   x  4.5 cm
#   charge   z 15.9 cm    roll 9.5 deg   pitch 3.7 deg   yaw 6.3 deg   x 10.1 cm
#
# The pelvis takes ALL of it, because it is bolted to RigSeat. What actually sells
# the ride is that the REST of him does not: at walk the hips roll 12 degrees peak
# to peak, the shoulders roll five, the head stays level, and the hands hold their
# height while 27 cm of saddle drops away underneath. Those contrasts are what
# these four numbers set, and nothing here is a rotation amount: they are all
# fractions of a motion the elephant really has.
#
#   lag          frames the body trails the seat, growing one per vertebra
#   keep_lat     fraction of the chest's sideways lean that survives
#   keep_fwd     fraction of its fore and aft lean that survives
#   head_level   fraction of the head's tilt that is cancelled
#   head_absorb  fraction of the head's rise and fall the spine soaks up
#   head_yaw     fraction of the seat's left/right swing the head does not follow
#   still_legs   one leg opening for the whole clip: he does not fidget on a standing animal
#   left, right  what each hand does: "thigh" rests on it, "neck" is planted on the
#                elephant's neck in front of him, "ready" is carried low at his side
#   ref          the clip whose first frame is "sitting straight": a turn clip is banked
#                from its first frame on, and that bank must not be taken for his posture
#   look         degrees he turns his head into a turn, left positive
#   torso        how far he folds forward, as a fraction of the old crouch (36 deg)
#
# head_absorb is deliberately small. The elephant really does lift the saddle 27 cm
# at a walk, and the rider is supposed to GO with it: that is the movement you are
# meant to see. An upright back also has little to give: folding is what lowers the
# head, and near vertical it takes many degrees to buy a centimetre.
#
# REWORKED 2026-12-25. He used to lie forward at 36 degrees with his arms stretched
# to a point in the air: at a walk the hands went 12 cm into the elephant's head, at
# a run they hovered 32 cm over it, and his shins were 7-9 cm inside its sides. Now
# he sits up, his hands rest on his own thighs (so they cannot leave them, whatever
# the elephant's neck does), and the legs are opened to the skin frame by frame.
SPEC = {
    "rider_elephant_idle": {"el": "Clean60_Idle_FIX", "lag": 2, "keep_lat": 0.90,
                            "keep_fwd": 0.90, "head_level": 0.50,
                            "head_absorb": 0.0, "head_yaw": 0.5, "torso": 0.72,
                            "left": "neck", "right": "neck",
                            "still_legs": True},
    "rider_elephant_walk": {"el": "Clean60_Walk_FIX", "lag": 4, "keep_lat": 0.45,
                            "keep_fwd": 0.55, "head_level": 0.85,
                            "head_absorb": 0.08, "head_yaw": 0.7, "torso": 0.78,
                            "left": "neck", "right": "neck"},
    "rider_elephant_run": {"el": "Clean60_Charge_FIX", "lag": 3, "keep_lat": 0.35,
                           "keep_fwd": 0.45, "head_level": 0.90,
                           "head_absorb": 0.12, "head_yaw": 0.7, "torso": 0.86,
                           "left": "neck", "right": "neck"},
}
for _side, _look in (("left", 12.0), ("right", -12.0)):
    SPEC["rider_elephant_run_turn_" + _side] = dict(
        SPEC["rider_elephant_run"], el="Clean60_Charge_Turn" + _side.capitalize(),
        ref="Clean60_Charge_FIX", look=_look)
# the neck drops away from him on the inside of a turn: he follows it down
SPEC["rider_elephant_run_turn_left"]["torso"] = 0.98
SPEC["rider_elephant_run_turn_right"]["torso"] = 0.98
# RIDER_ONLY=clip,clip builds just those, for trying things out
if os.environ.get("RIDER_ONLY"):
    SPEC = {k: v for k, v in SPEC.items() if k in os.environ["RIDER_ONLY"].split(",")}
# HOW FAR THE SEAT IS RAISED FOR THE ARMOUR, PER CLIP, IN METRES.
#
# With war_elephant_lamellar_armour on (2026-09-14) the rider sank into the plates
# while running: the armour's top rides higher on the back during the gait than the
# bare seat does. This lifts every seat sample the pelvis is welded to straight up
# in the elephant's space, so the weld, the body's resistance to the seat and the
# pelvis-on-seat check below all move together. 0.0 reproduces the clips as they
# were before the armour. Amounts are measured with the armour on, not guessed.
#
# Measured with the armour on (rider_sink_probe, 2026-09-14): the rider's seat and
# thighs sat 9.8 cm into the armour in idle, 13.5 in walk, 10.1 in run, because the
# armour adds ~5.5 cm over the skin under the pelvis. A lift of walk 0.115 / run
# 0.081 fixed it with the armour on, but these clips are shared by the bare elephant
# and the howdah, where the same lift looks wrong (user, 2026-09-14). So the shared
# clips stay at 0.0; an armour fix must not change them.
SEAT_LIFT = {"rider_elephant_idle": 0.0, "rider_elephant_walk": 0.0, "rider_elephant_run": 0.0}
PELVIS = "bip01_pelvis_0"

# WHICH LOCAL AXIS BENDS WHICH WAY. MEASURED, NOT ASSUMED.
#
# These bones' local axes have nothing to do with their anatomy. The compiled
# skeleton's rest frames do not point a bone at its own child, so Blender's usual
# "Y runs along the limb" does not hold on this rig. Probed 2026-09-09 by
# rotating each bone +10 deg and watching a distal marker:
#
#   spine_9    x ->  2.1 cm (its own axis)  y -> 9.5 sideways  z -> 6.6 fwd, 7.2 down
#   spine1_10  x ->  0.3                    y -> 7.1 sideways  z -> 4.4 fwd, 5.6 down
#   spine2_11  x ->  0.8                    y -> 4.6 sideways  z -> 3.0 fwd, 3.6 down
#   neck_12    x ->  0.3                    y -> 1.9 sideways  z -> 1.3 fwd, 1.4 down
#   foretwist  x ->  0.0                    y -> lifts the hand   z -> swings it out
#
# So Y leans sideways, Z leans forward and X turns, on the whole spine chain. The SIGNS are not assumed either: every correction below is
# divided by a gain measured on this rig at run time, so a flipped axis cannot
# quietly invert the motion.
LAT_I, FWD_I, YAW_I = 1, 2, 0
SPINE = ("bip01_spine_9", "bip01_spine1_10", "bip01_spine2_11")
SPINE_W = (0.45, 0.35, 0.20)
NECK, HEAD = "bip01_neck_12", "bip01_head_13"

# THE ARMS: HANDS ON THE THIGHS, SOLVED AS TWO BONES AND A HINGE.
#
# On both arms, measured from the rest frames: X runs down the limb, the elbow is a
# hinge about the forearm's Z and bends toward -Z, the fingers point along the
# hand's X and the palm faces the hand's +Y.
ARMS = {
    -1.0: ("bip01_l_upperarm_twist_15", "bip01_l_foretwist_17", "bip01_l_foretwist1_18",
               "bip01_l_hand_19", "bip01_l_finger0_20", "bip01_l_thigh_1", "bip01_l_calf_2"),
    1.0: ("bip01_r_upperarm_twist_22", "bip01_r_foretwist_24", "bip01_r_foretwist1_25",
          "bip01_r_hand_26", "bip01_r_finger0_27", "bip01_r_thigh_5", "bip01_r_calf_6"),
}   # keyed by side: -1 is his left, which is rig -X
PALM_ALONG_THIGH = 0.56     # where the palm rests, hip 0 to knee 1
PALM_REACH = 0.090          # wrist to the middle of the palm
CLAVICLES = {-1.0: "bip01_l_clavicle_14", 1.0: "bip01_r_clavicle_21"}
NECK_SHOULDER = (20.0, 20.0)    # degrees the shoulder drops and comes forward to reach the neck
NECK_FINGERS = (0.70, 0.70)     # forward, outward: the hand lies over the side of the neck
PALM_THICK = 0.022          # wrist's height over what the palm lies on
# THE LEGS: opened by two angles per frame, about the hip and about the thigh's own
# length, until shin and foot rest against the skin instead of inside it.
LEGS = {-1.0: ("bip01_l_thigh_1", "bip01_l_calf_2", "bip01_l_foot_3", "bip01_l_toe0_4"),
        1.0: ("bip01_r_thigh_5", "bip01_r_calf_6", "bip01_r_foot_7", "bip01_r_toe0_8")}
LEG_PRESS = 0.008           # metres of contact left in, so he grips rather than floats
MAX_OFFSET_DEG = 20.0
UP = Vector((0.0, 0.0, 1.0))

# THE CLIP MUST CARRY EXACTLY 28 TRACKS.
#
# The engine's rider skeleton, dumped straight out of Native's skeletons.tpac,
# is 28 bones and is stored under the name of its root node, bip01_notused:
#
#     0 bip01_pelvis   9 bip01_spine    19 bip01_l_hand
#     1 bip01_l_thigh 10 bip01_spine1   20 bip01_l_finger0
#     ...                               27 bip01_r_finger0
#
# The names carry no suffix there. In the reference FBX the same bones are
# bip01_pelvis_0, bip01_l_thigh_1, ... bip01_r_finger0_27: the trailing _N IS
# the bone index, and all 28 line up in order. The three _nub_notused helpers
# are not bones at all, and bip01_notused is the skeleton's NAME, not a bone.
#
# Our cooked clip held 29 tracks: the 28 real bones plus one for the armature
# object, which the export renames to bip01_notused. 32 FBX nodes minus the 3
# nubs is exactly that 29. A track for a bone the skeleton does not have shifts
# every later track onto the wrong bone if the engine binds by index, which is
# a body that is both twisted and misplaced.
#
# So key only the real bones and stop the exporter forcing keys onto everything
# else. A real bone is one whose name ends in _<index>; the nubs do not.
def is_engine_bone(name):
    tail = name.rsplit("_", 1)[-1]
    return tail.isdigit()


def _add(pb, idx, deg):
    """Add degrees to one euler component of a pose bone."""
    e = list(pb.rotation_euler)
    e[idx] += math.radians(deg)
    pb.rotation_euler = Euler(e, 'XYZ')


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)

# In an interactive MCP session the canonical file is already open and may
# contain unsaved viewport work.  Reuse it instead of re-opening the file (which
# would discard that work), and leave saving to the user.  Background pipeline
# runs retain their old open/rebuild/save behaviour.
LIVE_INTERACTIVE = (
    not bpy.app.background
    and os.path.normcase(os.path.abspath(bpy.data.filepath))
    == os.path.normcase(os.path.abspath(BLEND))
)
if not LIVE_INTERACTIVE:
    bpy.ops.wm.open_mainfile(filepath=BLEND)
os.makedirs(OUT, exist_ok=True)
# The pose retargeted onto the compiled-skeleton basis by
# tools/rider/1_retarget_pose.py. solved_angles.json is the OLD rig's
# version and its Euler angles are meaningless on this one.
BASE = json.load(open(HERE + "/solved_angles_canonical.json",
                      encoding="utf-8"))["idle"]["angles"]

# ENGINE_HUMAN IS THE ONLY HUMAN RIG, AND IT IS THE ONE THAT SHIPS.
#
# This used to export from CANON_HUMAN, a second armature built from the compiled
# skeleton, while ENGINE_HUMAN kept the mesh. The rig you could SEE was therefore
# never the rig that shipped, and ENGINE_HUMAN's rest pelvis sat at
# (0, -0.878, 4.026) so a clip that lifts the pelvis onto the seat previewed the
# rider 7.3 m in the air. 1_retarget_pose.py now rebuilds ENGINE_HUMAN's own rest
# from the compiled skeleton and grounds it at (0, -0.0202, 0.9145), so there is
# one rig, it wears the mesh, and it plays these clips where you can judge them.
rig = bpy.data.objects["ENGINE_HUMAN"]
el = bpy.data.objects["__CLEAN60_Rig"]
scn = bpy.context.scene
report = {"rebuilt": [], "exported": {}, "live_interactive": LIVE_INTERACTIVE}

# Lean is measured against the ELEPHANT's axes, not the rider's own, because the
# question is how far he tips relative to the animal carrying him. His own frame
# turns with him, which would report a rider tipping over as perfectly upright.
#
# THE CLIP LIVES IN THE ENGINE'S MOUNT FRAME, WHICH IS BLENDER'S ELEPHANT TURNED
# 180 DEGREES ABOUT Z.
#
# Blender's elephant faces -Y. The game's faces +Y: the Kit's Y-up to Z-up
# conversion turns it round, and the compiled elephant_skeleton.001 proves it,
# with its head at +Y and its left legs at -X (Blender has them at -Y and +X).
# The handoff already said so: "Blender +Y is backward; the engine's is forward."
#
# The clips from 2026-09-07 to 2026-09-11 were built in BLENDER's frame instead:
# the seat read straight off RigSeat at y -0.58, and the rider yawed 180 degrees
# to face Blender's -Y. In game both flips landed together and he sat over the
# REAR of the animal facing the tail. The clip the user confirmed in game,
# b8c5b36, had the seat at y +0.933 and a 0 degree turn: engine frame, both.
#
# So every seat sample is carried into the engine frame before the pelvis is
# welded to it, and the rider faces +Y, his own bind facing, with no yaw at all.
ENGINE_FROM_BLENDER = Matrix.Rotation(math.pi, 4, 'Z')
_ef = ((el.matrix_world @ el.data.bones["RigHead_039"].head_local)
       - (el.matrix_world @ el.data.bones["RigPelvis_03"].head_local))
_ef.z = 0.0
EL_FWD = (ENGINE_FROM_BLENDER.to_3x3() @ _ef).normalized()
EL_RIGHT = EL_FWD.cross(UP).normalized()
assert EL_FWD.y > 0.9, "the elephant's head should be at engine +Y, got %s" % EL_FWD

_state = {
    "frame": scn.frame_current,
    "frame_start": scn.frame_start,
    "frame_end": scn.frame_end,
    "active": bpy.context.view_layer.objects.active,
    "selected": [obj for obj in bpy.context.selected_objects],
    "rig_action": (rig.animation_data.action
                   if rig.animation_data else None),
    "rig_slot": (rig.animation_data.action_slot
                 if rig.animation_data and rig.animation_data.action else None),
    "elephant_action": (el.animation_data.action
                        if el.animation_data else None),
    "elephant_slot": (el.animation_data.action_slot
                      if el.animation_data and el.animation_data.action else None),
}

# export from the REST transform: the ride constraint and the parked placement
# are preview only and must not leak into the clip
# REMEMBER the ride constraint before dropping it. This script ends with
# save_mainfile, so anything removed here is removed from the .blend FOREVER.
# It used to just delete the CHILD_OF that parents the rider to the elephant's
# RigSeat, which is why the rider came unstuck from the seat in the viewport
# after an export and had to be re-rigged by hand.
_saved_constraints = []
for c in [c for c in rig.constraints if c.type == 'CHILD_OF']:
    _saved_constraints.append({
        'name': c.name,
        'target': c.target,
        'subtarget': c.subtarget,
        'influence': c.influence,
        'mute': c.mute,
        'inverse_matrix': c.inverse_matrix.copy(),
    })
    rig.constraints.remove(c)
rig.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.update()
d = (rig.matrix_world @ rig.data.bones["bip01_head_13"].head_local) - \
    (rig.matrix_world @ rig.data.bones[PELVIS].head_local)
assert d.z > 0.8 * d.length, "rig is not upright before export"

# ---------------------------------------------------------------------------
# PUT THE ROOT BONE BACK ON THE GROUND.
#
# Building the preview rig normalised it onto male_body and applied the
# transform, which BAKED the elephant's seat position into the armature's rest
# data. Every clip exported before this carried a root bone 3.2 m in the air:
#
#     engine human_skeleton.fbx   bip01_pelvis_0 Lcl Translation  0.000  0.915  0.000
#     our exported clips          bip01_pelvis_0 Lcl Translation  0.000 -0.878  4.026
#
# The engine binds the clip to its own human_skeleton, so a root that far off is
# exactly the null the campaign map party icon died on. Bone LENGTHS were always
# right (l_calf 0.4188 against the reference 0.4183); only the root was wrong.
#
# Shift the rest pose onto the reference position, export, then shift back so
# the preview placement still works.
# WHERE THE REST POSE GOES, and why this is the last native lever.
#
# The rider is drawn at 0.915 above the mount's origin, which is our clip's
# REST pelvis height, no matter what the animated root says. Setting the
# animated root to 4.16 changed nothing. So the engine takes the rider's
# placement from the clip's REST pose, exactly as "the seat offset is baked
# into the animation" implied all along.
#
# Rest at the seat height was tried once and crashed, but that was with the
# WRONG BONE BASIS, which is now fixed and verified against the reference. This
# is the combination that has never been tried: correct basis AND the rest pose
# on the seat.
#
# SETTLED 2026-09-06 by the official guide plus a dump of the real skeleton.
#
# "The engine parents the rider to the mount's rider_sit_bone." Our sit bone is
# correct and in range: the compiled elephant skeleton has 61 bones and RigSeat
# is index 60, exactly the RiderSitBoneIndex the game logged, and every other
# bone index we logged reconciles too. The documented failure, a name that does
# not match resolving to -1 and seating the rider at the WORLD origin, is not
# our case.
#
# So the seat offset does NOT belong in this clip. The rest pose goes back onto
# the engine reference and the clip carries rotations only, which is what this
# file's docstring said before the seat hunt started.
REST_AT_SEAT = False

# the seat, in the pre-bake frame: 0.955 forward of the mount's origin, 4.160 up
SEAT_IN_BLENDER = Vector((0.0, 0.955, 4.160))
REST_TARGET = SEAT_IN_BLENDER if REST_AT_SEAT else Vector((0.0, 0.0, 0.915))
# NO REST SHIFT. THE REST IS ALREADY WHERE IT BELONGS.
#
# ENGINE_HUMAN's bone rest data reproduces the compiled skeleton exactly, worst
# offset error 2e-07, and its root is grounded at (0, -0.0202, 0.9145). Moving it
# to a rounder number would put it back out of that basis and re-break the pose,
# so the shift is zero and the seat lives entirely in the animation.
_pelvis_before = (rig.matrix_world @ rig.data.bones[PELVIS].head_local).copy()
REST_TARGET = _pelvis_before.copy()
_shift = Vector((0.0, 0.0, 0.0))


def _apply_shift(vec):
    rig.location = vec
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    bpy.context.view_layer.update()


_apply_shift(_shift)
_pelvis_after = (rig.matrix_world @ rig.data.bones[PELVIS].head_local).copy()
assert (_pelvis_after - REST_TARGET).length < 1e-4, (
    "rest pelvis did not land on the reference: %s"
    % [round(c, 4) for c in _pelvis_after])
report["rest_pelvis_before"] = [round(c, 4) for c in _pelvis_before]
report["rest_pelvis_after"] = [round(c, 4) for c in _pelvis_after]

# ---------------------------------------------------------------------------
# MATCH THE ENGINE REFERENCE'S BONE BASIS.
#
# Blender writes bone data in ITS OWN space whatever the axis flags say, and
# compensates by putting Lcl Rotation -90 X on the armature NODE:
#
#   engine human_skeleton.fbx   pelvis [0, 0.915, 0]   node rotation none
#   our earlier exports         pelvis [0, 0, 0.915]   node rotation -90 X
#
# Mathematically the same, but only if the reader honours that node rotation.
# If the Kit imports the bone hierarchy alone, our whole skeleton arrives 90
# degrees out: the pose comes in twisted AND the root translation pushes the
# rider along the wrong axis. Both symptoms, one cause.
#
# Baking the -90 X into the bone data and exporting with no further conversion
# reproduces the reference exactly, node rotation and all. Verified against it.
# SWITCHED OFF 2026-09-06. The compiled skeletons are Z-UP: dumping the engine's
# own human skeleton out of skeletons.tpac gives bip01_pelvis a rest translation
# of (0, -0.020, 0.9145), height in Z. Our elephant clips are exported Z-up with
# no bake at all and animate correctly. The rider clip was the only thing we
# baked, which left its bone data Y-up while the exporter still declared Z-up,
# so the Kit read the whole rig 90 degrees out. That is the same mistake the
# translation had, and fixing the translation is what put the rider on the
# animal instead of in front of it.
#
# Set True to restore the old behaviour, which reproduces the reference FBX's
# own Y-up bone layout but mangles the pose in game.
BAKE_BASIS = False
_bake = math.radians(-90) if BAKE_BASIS else 0.0
rig.rotation_mode = 'XYZ'
rig.rotation_euler = (_bake, 0.0, 0.0)
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
bpy.context.view_layer.update()
_baked_pelvis = (rig.matrix_world @ rig.data.bones[PELVIS].head_local).copy()
# the -90 X bake maps (x, y, z) -> (x, z, -y); with no bake it is the identity
_expect_baked = (Vector((REST_TARGET.x, REST_TARGET.z, -REST_TARGET.y))
                 if BAKE_BASIS else REST_TARGET.copy())
assert (_baked_pelvis - _expect_baked).length < 1e-4, (
    "bone basis bake landed at %s, expected %s"
    % ([round(c, 4) for c in _baked_pelvis], [round(c, 4) for c in _expect_baked]))
report["rest_pelvis_baked"] = [round(c, 4) for c in _baked_pelvis]

for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'
ad_el = el.animation_data or el.animation_data_create()
ad_rig = rig.animation_data or rig.animation_data_create()


def _region_points(bones, step=1):
    """Points of the preview body that move with each bone, in that bone's own frame."""
    out = {b: [] for b in bones}
    inv = {b: rig.data.bones[b].matrix_local.inverted() for b in bones}
    for name in ("PREVIEW_body_male_a", "PREVIEW_feet_male_a"):
        o = bpy.data.objects[name]
        groups = [g.name for g in o.vertex_groups]
        m = rig.matrix_world.inverted() @ o.matrix_world
        for v in o.data.vertices:
            if v.groups:
                b = groups[max(v.groups, key=lambda g: g.weight).group]
                if b in out:
                    out[b].append(inv[b] @ (m @ v.co))
    return {b: v[::step] for b, v in out.items()}


LEG_POINTS = {side: _region_points(b[1:]) for side, b in LEGS.items()}
THIGH_POINTS = {side: _region_points(b[:1])[b[0]] for side, b in LEGS.items()}
for _s in LEGS:
    assert all(LEG_POINTS[_s][b] for b in LEGS[_s][1:3]), "no leg points on side %s" % _s


def _frame(x, z):
    """Rotation whose X is x and whose Z is as near z as it can be."""
    x = x.normalized()
    z = (z - x * z.dot(x)).normalized()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def _set_rot(name, rot):
    """Turn a bone to a rig-space rotation, where it stands."""
    pb = rig.pose.bones[name]
    was = pb.rotation_euler.copy()
    pb.matrix = Matrix.Translation(pb.head) @ rot.to_4x4()
    pb.rotation_euler = pb.matrix_basis.to_euler('XYZ', was)
    bpy.context.view_layer.update()


def _smooth_loop(vals, sigma):
    """Gaussian smoothing round a loop: the last sample is followed by the first."""
    a, n = np.asarray(vals, float), len(vals)
    k = np.arange(-3 * int(math.ceil(sigma)), 3 * int(math.ceil(sigma)) + 1)
    w = np.exp(-0.5 * (k / sigma) ** 2)
    w /= w.sum()
    return np.array([sum(wj * a[(i + kj) % n] for kj, wj in zip(k, w)) for i in range(n)])


def build(clip, p):
    """Recreate the action from the elephant's own gait.

    The pelvis is welded to RigSeat. Everything above it is solved so the body
    RESISTS the seat by the fractions in SPEC, which is what makes it read as a
    man being carried rather than a statue bolted to a saddle.
    """
    el_name, lag = p["el"], p["lag"]
    el_act = bpy.data.actions[el_name]
    ad_el.action = el_act
    if el_act.slots:
        ad_el.action_slot = el_act.slots[0]
    f0, f1 = int(el_act.frame_range[0]), int(el_act.frame_range[1])
    # THE RIDER FOLLOWS RigSeat, IN THE ELEPHANT'S OWN SPACE.
    #
    # Not world space: the engine already carries the rider with the mount, so
    # baking world motion would apply the elephant's movement twice and slide
    # him off on every turn. The seat's matrix in the elephant's object space is
    # its motion RELATIVE to the animal, which is what a rider absorbs.
    #
    # This replaces a hardcoded seat that was simply wrong:
    #     SEAT_IN_BLENDER (0, 0.955, 4.160)   vs   RigSeat (-0.028, -0.577, 3.916)
    # 1.5 m out in Y, on the wrong side of centre, which is why the rider
    # appeared to fly above and behind the animal when the clip was played.
    seat_mats = []
    skin_v, skin_t = [], None
    skins = []       # the elephant's skin per frame, in the engine frame
    skin_ob = bpy.data.objects["__CLEAN60_Mesh"]
    # one metre straight up in the world, carried into the elephant's armature space
    # and then into the engine frame (a turn about Z, so it stays up)
    _lift_up = ENGINE_FROM_BLENDER.to_3x3() @ (el.matrix_world.to_3x3().inverted() @ Vector((0.0, 0.0, 1.0)))
    _lift = SEAT_LIFT.get(clip, 0.0)
    for f in range(f0, f1 + 1):
        scn.frame_set(f)
        bpy.context.view_layer.update()
        _sm = ENGINE_FROM_BLENDER @ el.pose.bones["RigSeat"].matrix
        _sm.translation += _lift_up * _lift
        seat_mats.append(_sm)
        _ev = skin_ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        _me = _ev.to_mesh()
        _mw = ENGINE_FROM_BLENDER @ _ev.matrix_world
        if skin_t is None:
            _me.calc_loop_triangles()
            # without the ears: his legs hang BEHIND them, and solving against a flapping
            # ear as if it were the body threw the leg up over it in the left turn
            _g = [g.name.lower() for g in skin_ob.vertex_groups]
            _ear = {v.index for v in skin_ob.data.vertices if v.groups and
                    "ear" in _g[max(v.groups, key=lambda g: g.weight).group]}
            assert _ear and len(_me.vertices) == len(skin_ob.data.vertices), "no ear bones found"
            skin_t = [tuple(t.vertices) for t in _me.loop_triangles
                      if not _ear.intersection(t.vertices)]
            report["ear_vertices"] = len(_ear)
        skin_v.append([_mw @ v.co for v in _me.vertices])
        skins.append(BVHTree.FromPolygons(skin_v[-1], skin_t))
        _ev.to_mesh_clear()
    report.setdefault("seat_lift_m", {})[clip] = _lift
    if p.get("ref"):
        ad_el.action = bpy.data.actions[p["ref"]]
        ad_el.action_slot = ad_el.action.slots[0]
        scn.frame_set(int(ad_el.action.frame_range[0]))
        bpy.context.view_layer.update()
        _s0 = (ENGINE_FROM_BLENDER @ el.pose.bones["RigSeat"].matrix).to_3x3().normalized()
        ad_el.action, ad_el.action_slot = el_act, el_act.slots[0]
    else:
        _s0 = seat_mats[0].to_3x3().normalized()
    seat_rot0_inv = _s0.inverted()
    job = {-1.0: p.get("left", "thigh"), 1.0: p.get("right", "thigh")}
    n = f1 - f0

    # WHERE THE RIDER ENDS UP IS THE CLIP'S JOB, NOT THE MONSTER'S.
    #
    # Proven in game: with the root grounded at the reference's 0.915 the clip
    # finally loads, and the rider appears 0.915 above the ELEPHANT'S ORIGIN,
    # down by its feet. So the engine positions him from the clip's root
    # relative to the mount's origin, and rider_sit_bone does nothing. That is
    # why all six Monster fields we tried moved him not at all.
    #
    # Vanilla's rider_horse_* clips carry the saddle offset the same way. So we
    # keep the REST pose on the engine's reference (which is what makes the clip
    # loadable) and put the seat offset in the ANIMATED root instead.
    #
    #   elephant origin   0.000            RigSeat   4.026
    #   pelvis wanted at  4.160            = the height the user set by hand
    #
    # Expressed in the rider's own frame: he faces +Y, the elephant faces -Y,
    # so the elephant-space y of -0.955 becomes +0.955 forward for him.
    # in the baked frame the -90 X maps (x, y, z) -> (x, z, -y),
    # so 0.955 forward and 4.160 up becomes:
    # THE Z GOES IN THE CLIP, AS A MOVING TRACK.
    #
    # Both the TAOM and chariot authors say the same thing: author the rider
    # animation with the z position in it, then wire it up with xml and xslt.
    # So the method is right and our clip was losing the z somewhere.
    #
    # It was. Our FBX carries translation curves on every node, and the cooked
    # clip comes back with 29 tracks, every one a quaternion, and not a single
    # translation track. The Kit dropped it.
    #
    # The reason is almost certainly that we wrote the SAME offset on every
    # frame. A constant channel is exactly what an importer folds away as
    # redundant, and vanilla's seated rider clips have the pelvis drifting a
    # little every frame, so theirs survives. displace_position is not the
    # answer: all 43 vanilla clips carrying it are falls, deaths and get-ups,
    # where the rider leaves the mount, not seated riding clips.
    #
    # So the offset is carried as a real animated channel, riding the same
    # measured seat motion the rotations already use.
    # THE TRANSLATION IS NOT IN THE BAKED FRAME. THE ROTATIONS ARE.
    #
    # Proven in game 2026-09-06. With the reference frame in place the rider
    # MOVED for the first time, which confirms the delta from frame 0 is what
    # the engine applies. But he went about 3.2 m FORWARD and a metre DOWN,
    # landing on the ground in front of the trunk, when the delta we wrote was
    # "up 3.22, forward 0.95".
    #
    # So the engine read our Y as forward and our Z as up:
    #
    #     we wrote   (0, +3.2227, -0.9544)   meaning up 3.22, forward 0.95
    #     he moved                            forward 3.2, down 0.95
    #
    # The -90 X bake that puts our ROTATIONS in the reference rig's basis is
    # being applied to the translation as well, and the translation is read in
    # the mount's Z-up space instead. So the delta is built directly in Blender's
    # own frame, Y forward and Z up, with no bake:
    #
    #     seat 0.955 forward, 4.160 up, pelvis rest 0.915 up
    #     delta = (0, 0.955, 3.245)
    #
    # The rotations still go through the bake, unchanged. Only this vector skips
    # it.
    # ----------------------------------------------------------------------
    # the measurements the secondary motion is solved against
    def _w(b):
        return (rig.matrix_world @ rig.pose.bones[b].matrix).to_translation()

    def _tilt(v):
        """Sideways and fore/aft tilt of a vector off vertical, in degrees."""
        u = v.normalized()
        return (math.degrees(math.asin(_clamp(u.dot(EL_RIGHT), -1.0, 1.0))),
                math.degrees(math.asin(_clamp(u.dot(EL_FWD), -1.0, 1.0))))

    def chest():
        return _tilt(_w(NECK) - _w(PELVIS))

    def head_t():
        m = (rig.matrix_world @ rig.pose.bones[HEAD].matrix).to_3x3().normalized()
        return _tilt(m.col[head_col] * head_sgn)

    # the approved seat, with the crouch taken out of the back and the head put level
    # again over it; the fingers just curl
    base = dict(BASE)
    fold = 0.0
    for b in SPINE:
        rx, ry, rz = BASE[b]
        base[b] = (rx * p["torso"], ry * p["torso"], rz * p["torso"])
        fold += rz * p["torso"]
    for b, share in ((NECK, 0.4), (HEAD, 0.6)):
        base[b] = (0.0, 0.0, -(fold - 4.0) * share)
    for names in ARMS.values():
        base[names[4]] = (0.0, 0.0, 0.0)

    for side, what in job.items():
        if what == "neck":
            base[CLAVICLES[side]] = (-side * NECK_SHOULDER[0], 0.0, -NECK_SHOULDER[1])

    def head_yaw():
        m = (rig.matrix_world @ rig.pose.bones[HEAD].matrix).to_3x3().normalized()
        v = m @ face
        return (math.degrees(math.atan2(-v.dot(EL_RIGHT), v.dot(EL_FWD))),)

    def open_leg(side, lift, swing, turn):
        """Turn the whole leg out at the hip, then swing the shin about the thigh."""
        hip, knee = rig.pose.bones[LEGS[side][0]], rig.pose.bones[LEGS[side][1]]
        fwd = turn @ EL_FWD
        r = hip.matrix.to_3x3().normalized()
        along = (knee.head - hip.head).normalized()
        q = Matrix.Rotation(math.radians(-side * lift), 3, fwd)
        _set_rot(LEGS[side][0], q @ Matrix.Rotation(math.radians(-side * swing), 3, along) @ r)

    def leg_cost(side, skin, lift, swing, turn):
        """How badly shin and foot sit inside the skin, or hang off it."""
        hip = rig.pose.bones[LEGS[side][0]]
        along = (rig.pose.bones[LEGS[side][1]].head - hip.head).normalized()
        q = (Matrix.Rotation(math.radians(-side * lift), 3, turn @ EL_FWD)
             @ Matrix.Rotation(math.radians(-side * swing), 3, along))
        t = Matrix.Translation(hip.head) @ q.to_4x4() @ Matrix.Translation(-hip.head)
        total, deepest = 0.0, {}
        for b, pts in LEG_POINTS[side].items():
            if not pts:
                continue
            m = t @ rig.pose.bones[b].matrix
            worst = -1.0
            for v in pts:
                v = m @ v
                loc, nor, _i, dist = skin.find_nearest(v)
                if loc is not None:
                    worst = max(worst, dist if (v - loc).dot(nor) < 0.0 else -dist)
            deepest[b] = worst
            inside = worst - LEG_PRESS
            total += (inside * 100.0) ** 2 if inside > 0 else 0.15 * (inside * 100.0) ** 2
        return total + 0.010 * lift * lift + 0.006 * swing * swing, deepest

    def solve_leg(side, skin, turn, start):
        """A shrinking pattern search: two angles, no derivatives, cannot diverge."""
        best, at = leg_cost(side, skin, start[0], start[1], turn)[0], tuple(start)
        step = 6.0
        while step > 0.3:
            for d in ((step, 0), (-step, 0), (0, step), (0, -step)):
                c = (_clamp(at[0] + d[0], -8.0, 25.0), _clamp(at[1] + d[1], -20.0, 30.0))
                v = leg_cost(side, skin, c[0], c[1], turn)[0]
                if v < best - 1e-6:
                    best, at = v, c
                    break
            else:
                step *= 0.5
        return at

    def hand_place(side, turn, i):
        """Where the palm goes: (what it lies on, the way out of it, where the fingers point,
        the way the elbow goes)."""
        pb = rig.pose.bones
        _u, _f, _f1, _h, _g, thigh, calf = ARMS[side]
        fwd = turn @ EL_FWD
        out = turn @ EL_RIGHT * side
        if job[side] == "neck":
            spot, normal = neck_spot[side](i % n)
            point = fwd * NECK_FINGERS[0] + out * NECK_FINGERS[1]
            pole = out * 0.9 - fwd * 0.45
        elif job[side] == "ready":
            m = pb[SPINE[2]].matrix
            spot = m @ ready_spot[side]
            r = m.to_3x3().normalized()
            normal = (r @ ready_axes[side][0]).normalized()
            point = (r @ ready_axes[side][1]).normalized()
            pole = out * 0.55 - fwd * 0.8 - UP * 0.35
        else:
            spot = pb[thigh].matrix @ palm_spot[side]
            normal = (pb[thigh].matrix.to_3x3().normalized() @ palm_normal[side]).normalized()
            point = (pb[calf].head - pb[thigh].head).normalized() + fwd * 0.9
            pole = out * 0.75 - fwd * 0.65
        point = (point - normal * point.dot(normal)).normalized()
        return spot, normal, point, pole

    def lay_hand(side, turn, i):
        """Shoulder, elbow and wrist that put the palm in its place."""
        up_b, fore, fore1, hand, _f, _t, _c = ARMS[side]
        pb = rig.pose.bones
        spot, normal, point, pole = hand_place(side, turn, i)
        wrist = spot + normal * PALM_THICK - point * PALM_REACH
        s0 = pb[up_b].head.copy()
        l1 = (rig.data.bones[fore].head_local - rig.data.bones[up_b].head_local).length
        l2 = (rig.data.bones[hand].head_local - rig.data.bones[fore].head_local).length
        d = wrist - s0
        reach = min(d.length, 0.985 * (l1 + l2))
        d = d.normalized()
        a = (l1 * l1 - l2 * l2 + reach * reach) / (2.0 * reach)
        h = math.sqrt(max(l1 * l1 - a * a, 0.0))
        pole = (pole - d * pole.dot(d)).normalized()
        elbow = s0 + d * a + pole * h
        wrist = s0 + d * reach
        u, w = (elbow - s0).normalized(), (wrist - elbow).normalized()
        hinge = -u.cross(w).normalized()
        # the forearm's rest twist against the upper arm, so the elbow only bends
        rest_u = rig.data.bones[up_b].matrix_local.to_3x3()
        rest_f = rig.data.bones[fore].matrix_local.to_3x3()
        rz = rest_u.inverted() @ rest_f.col[2]
        _set_rot(up_b, _frame(u, hinge)
                 @ Matrix.Rotation(-math.atan2(-rz.y, rz.z), 3, 'X'))
        _set_rot(fore, _frame(w, hinge))
        want = _frame(point, point.cross(-normal))
        # half of the wrist's turn is taken by the forearm, as in a real one
        rest_h = rig.data.bones[fore1].matrix_local.to_3x3().inverted() \
            @ rig.data.bones[hand].matrix_local.to_3x3()
        rel = (pb[fore1].matrix.to_3x3().normalized() @ rest_h).inverted() @ want
        q = rel.to_quaternion()
        tw = 2.0 * math.atan2(q.x, q.w)
        tw = (tw + math.pi) % (2.0 * math.pi) - math.pi
        _set_rot(fore1, pb[fore1].matrix.to_3x3().normalized()
                 @ Matrix.Rotation(0.5 * tw, 3, 'X'))
        _set_rot(hand, want)
        worn["wrist_turn"] = max(worn["wrist_turn"], abs(math.degrees(tw)))
        return ((pb[hand].head - (spot + normal * PALM_THICK - point * PALM_REACH)).length,
                math.degrees(u.angle(w)))

    worn = {"spine": 0.0, "neck_head": 0.0, "head_tilt_before": 0.0,
            "head_tilt_after": 0.0, "head_yaw_before": 0.0, "head_yaw_after": 0.0,
            "wrist_turn": 0.0, "left_hand_off_cm": 0.0, "right_hand_off_cm": 0.0,
            "left_elbow_min": 180.0, "left_elbow_max": 0.0,
            "right_elbow_min": 180.0, "right_elbow_max": 0.0}

    def set_base():
        for pb in rig.pose.bones:
            rx, ry, rz = base.get(pb.name) or (0.0, 0.0, 0.0)
            pb.rotation_euler = Euler((math.radians(rx), math.radians(ry),
                                       math.radians(rz)), 'XYZ')
        rig.pose.bones[PELVIS].location = Vector((0.0, 0.0, 0.0))

    def drive(src):
        """Weld the pelvis to the seat: position in full, rotation as the DELTA
        from the seat's own frame 0. RigSeat rests at (-84, -2, -90), an arbitrary
        bone axis rather than a rider facing, and handing that over whole tips him
        onto his back. Evaluate first or pbp.matrix still holds the last frame."""
        bpy.context.view_layer.update()
        sm = seat_mats[src]
        pbp = rig.pose.bones[PELVIS]
        pbp.matrix = (Matrix.Translation(sm.to_translation())
                      @ ((sm.to_3x3().normalized() @ seat_rot0_inv)
                         @ pbp.matrix.to_3x3().normalized()).to_4x4())
        bpy.context.view_layer.update()

    old = bpy.data.actions.get(clip)
    if old is not None:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(clip)
    ad_rig.action = act      # empty, so nothing drives the rig while we measure

    # ----------------------------------------------------------------------
    # CALIBRATE, THEN SOLVE. NO INVENTED ANGLES.
    #
    # Every correction below is expressed as a tilt we WANT and divided by a gain
    # MEASURED on this rig: nudge the bone 5 degrees, see how far the chest or the
    # head or the hand actually moved, keep the ratio. That is what makes the
    # numbers in SPEC fractions of the elephant's real motion instead of degrees
    # someone guessed, and it is why a flipped local axis cannot silently invert
    # the whole body: the gain comes back negative and the solve follows it.
    set_base()
    # which of the head bone's own axes points up the skull, at rest
    _m = (rig.matrix_world @ rig.pose.bones[HEAD].matrix).to_3x3().normalized()
    head_col, head_sgn = max(((c, s) for c in range(3) for s in (1.0, -1.0)),
                             key=lambda cs: (_m.col[cs[0]] * cs[1]).dot(UP))
    face = _m.inverted() @ EL_FWD
    # sitting straight at the seat's first height, with none of its tilt
    rig.pose.bones[PELVIS].matrix = (
        Matrix.Translation(seat_mats[0].to_translation())
        @ rig.pose.bones[PELVIS].matrix.to_3x3().normalized().to_4x4())
    bpy.context.view_layer.update()
    ref_chest, ref_head, ref_yaw = chest(), head_t(), head_yaw()[0]
    ref_head_z = _w(HEAD).z

    def gain(bone, idx, meas, step=5.0):
        was = meas()
        _add(rig.pose.bones[bone], idx, step)
        bpy.context.view_layer.update()
        now = meas()
        _add(rig.pose.bones[bone], idx, -step)
        bpy.context.view_layer.update()
        return [(now[k] - was[k]) / step for k in range(len(was))]

    g_spine = [(gain(b, LAT_I, chest)[0], gain(b, FWD_I, chest)[1]) for b in SPINE]
    g_neck = (gain(NECK, LAT_I, head_t)[0], gain(NECK, FWD_I, head_t)[1])
    g_head = (gain(HEAD, LAT_I, head_t)[0], gain(HEAD, FWD_I, head_t)[1])
    g_yaw = [gain(b, YAW_I, head_yaw)[0] for b in (SPINE[1], SPINE[2], NECK)]
    # leaning the spine forward also DROPS the head, which is the only lever this
    # rig has for absorbing the seat's rise: -0.72 cm per degree at spine_9
    g_squash = [gain(b, FWD_I, (lambda: (_w(HEAD).z,)))[0] for b in SPINE]
    report.setdefault("gains", {})[clip] = {
        "chest_deg_per_deg": [[round(v, 3) for v in g] for g in g_spine],
        "head_deg_per_deg": [round(g_neck[0], 3), round(g_neck[1], 3),
                             round(g_head[0], 3), round(g_head[1], 3)],
        "head_yaw_deg_per_deg": [round(v, 3) for v in g_yaw]}

    # PASS 1: where the seat alone puts him, so the body has something to resist.
    dev_lat, dev_fwd, head_seat_only = [], [], []
    turns, leg_open = [], {side: [] for side in LEGS}
    for i in range(n + 1):
        set_base()
        drive(i % n)
        c = chest()
        dev_lat.append(c[0] - ref_chest[0])
        dev_fwd.append(c[1] - ref_chest[1])
        head_seat_only.append(_w(HEAD).z - ref_head_z)
        turn = seat_mats[i % n].to_3x3().normalized() @ seat_rot0_inv
        turns.append(turn)
        if i < n:
            for side in LEGS:
                leg_open[side].append(solve_leg(
                    side, skins[i], turn, leg_open[side][-1] if i else (4.0, 0.0)))
    # one angle per frame is noisy, because the nearest bit of skin changes; the leg is
    # heavy and is not
    if p.get("still_legs"):
        leg_open = {side: [tuple(np.median(np.array(v), axis=0))] * n
                    for side, v in leg_open.items()}
    leg_open = {side: np.stack([_smooth_loop([v[k] for v in vals], 2.5) for k in (0, 1)], 1)
                for side, vals in leg_open.items()}
    report.setdefault("leg_open_deg", {})[clip] = {
        "left" if side < 0 else "right": {
            "hip": [round(float(v[:, 0].min()), 1), round(float(v[:, 0].max()), 1)],
            "swing": [round(float(v[:, 1].min()), 1), round(float(v[:, 1].max()), 1)]}
        for side, v in leg_open.items()}
    # WHERE THE PALM LIES: straight up out of the thigh from its bone, onto the skin of
    # the leg, once, in the thigh's own frame. From then on it goes where the thigh goes.
    set_base()
    drive(0)
    palm_spot, palm_normal, ready_spot, ready_axes = {}, {}, {}, {}
    for side, what in job.items():
        if what == "ready":
            # low beside him, elbow bent, thumb up, as if carrying a goad: held by the
            # chest, so it rides with his shoulders and not with the saddle
            sh = rig.pose.bones[ARMS[side][0]].head
            m = rig.pose.bones[SPINE[2]].matrix
            at = sh + EL_RIGHT * side * 0.09 + EL_FWD * 0.30 - UP * 0.34
            ready_spot[side] = m.inverted() @ at
            r = m.to_3x3().normalized().inverted()
            ready_axes[side] = (r @ (EL_RIGHT * side + UP * 0.25).normalized(),
                                r @ (EL_FWD - UP * 0.10 - EL_RIGHT * side * 0.15).normalized())
    for side in LEGS:
        th, ca = (rig.pose.bones[b] for b in LEGS[side][:2])
        axis = (ca.head - th.head).normalized()
        out = (UP * 0.9 + EL_FWD * 0.35)
        out = (out - axis * out.dot(axis)).normalized()
        at = th.head.lerp(ca.head, PALM_ALONG_THIGH)
        near = [th.matrix @ v for v in THIGH_POINTS[side]]
        near = [v - at for v in near if abs((v - at).dot(axis)) < 0.07]
        radius = max(v.dot(out) for v in near)
        palm_spot[side] = th.matrix.inverted() @ (at + out * radius)
        palm_normal[side] = th.matrix.to_3x3().normalized().inverted() @ out
        report.setdefault("thigh_radius_cm", {}).setdefault(clip, []).append(round(radius * 100, 1))
    report.setdefault("seat_only", {})[clip] = {
        "lean_sideways_deg": round(max(abs(v) for v in dev_lat), 2),
        "lean_fore_aft_deg": round(max(abs(v) for v in dev_fwd), 2),
        "head_rise_cm": round(max(abs(v) for v in head_seat_only) * 100, 2)}

    # FRAME 0 IS A REFERENCE FRAME, AND THE RIDE STARTS AT FRAME 1.
    #
    # Every warg rider clip excludes frame 0. Read straight out of
    # Alliance.Wargs/AssetPackages/pack0.tpac:
    #
    #     rider_warg_forward_walk   source1 1    source2 29
    #     rider_warg_idle           source1 2    source2 101
    #     ours, before this         source1 0    source2 60
    #
    # The importer appears to express the clip RELATIVE to its first frame. A
    # constant offset applied to every frame, frame 0 included, therefore
    # differences out to nothing, which is exactly what we kept seeing: six
    # uniform seat offsets all vanished, and even a few centimetres of sway
    # produced no translation track at all.
    #
    # So frame 0 holds the rider at the normal grounded reference with no seat
    # offset, and the ride occupies frames 1 onward. The delta from the
    # reference is then the full 3.2 m, far too large to be quantised away.
    #
    # IN THE KIT: Source 1 = 1, so the reference frame is not played.
    # THE REFERENCE FRAME IS THE BIND POSE, NOT THE SEATED POSE.
    #
    # We proved the engine reads the TRANSLATION as a delta from frame 0: a
    # constant offset written on every frame cancels to nothing. The rotations
    # are read the same way, and this frame used to carry the full seated BASE
    # pose, so the seated pose cancelled too. Only the few degrees of pelvis
    # roll and elbow flex survived, which is why the rider arrived on the
    # elephant limp and folded rather than sitting: he was not in our pose at
    # all, he was in whatever the near-zero delta left him in.
    #
    # Frame 0 is therefore the NEUTRAL bind pose, identity rotations and no
    # pelvis offset, and everything the rider does is a delta from it.
    for pb in rig.pose.bones:
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    rig.pose.bones[PELVIS].location = Vector((0.0, 0.0, 0.0))
    bpy.context.view_layer.update()
    for pb in rig.pose.bones:
        if is_engine_bone(pb.name):
            pb.keyframe_insert("rotation_euler", frame=0)
    rig.pose.bones[PELVIS].keyframe_insert("location", frame=0)

    # PASS 2: the ride, with the body resisting it.
    #
    # THE PELVIS DOES NOT LAG. THE BODY DOES. Both used to read the same lagged
    # sample, so the pelvis trailed the saddle by up to `lag` frames and the rider
    # slid across the elephant's back on every stride. The pelvis is welded to
    # RigSeat and moves with it in every direction on the same frame; only the
    # secondary motion is delayed, and that delay is the whole reason the body
    # reads as absorbing the ride rather than being carved into the saddle.
    #
    # The elephant clip has n+1 samples but sample n DUPLICATES sample 0, so the
    # cycle PERIOD is n. Taking the modulo over n+1 lands the rider's first and
    # last frame on different points and the clip then pops every loop.
    def body(i):
        """Everything but the arms, for one frame."""
        set_base()
        # THE SWAY TRAVELS UP THE SPINE. Each vertebra reads the seat one frame
        # later than the one below it, so the lean arrives as a wave through the
        # torso instead of the whole body snapping at once.
        for k, b in enumerate(SPINE):
            j = (i - lag - k) % n
            for ax, g, want in (
                    (LAT_I, g_spine[k][0],
                     -(1.0 - p["keep_lat"]) * dev_lat[j] * SPINE_W[k]),
                    (FWD_I, g_spine[k][1],
                     -(1.0 - p["keep_fwd"]) * dev_fwd[j] * SPINE_W[k])):
                if abs(g) > 1e-3:
                    _add(rig.pose.bones[b], ax,
                         _clamp(want / g, -MAX_OFFSET_DEG, MAX_OFFSET_DEG))
        drive(i % n)

        # HE LOOKS WHERE HE IS GOING. The saddle swings his hips left and right with every
        # stride; the turn is taken out again between the ribs and the neck.
        off = head_yaw()[0] - ref_yaw - p.get("look", 0.0) / p["head_yaw"]
        worn["head_yaw_before"] = max(worn["head_yaw_before"], abs(off))
        for b, g, share in zip((SPINE[1], SPINE[2], NECK), g_yaw, (0.3, 0.3, 0.4)):
            if abs(g) > 1e-3:
                _add(rig.pose.bones[b], YAW_I,
                     _clamp(-p["head_yaw"] * share * off / g, -MAX_OFFSET_DEG, MAX_OFFSET_DEG))
        bpy.context.view_layer.update()
        worn["head_yaw_after"] = max(worn["head_yaw_after"], abs(head_yaw()[0] - ref_yaw))

        # THE SPINE TAKES SOME OF THE RISE. Leaning it forward drops the head, so
        # the torso compresses as the saddle comes up and extends as it falls away,
        # which is the whole reason the head ends up steadier than the hips instead
        # of whipping further than them. Solved to a target height in two
        # steps, because the three joints interact and one step undershoots.
        want_head = ref_head_z + (1.0 - p["head_absorb"]) * head_seat_only[i]
        for _step in range(2):
            err = want_head - _w(HEAD).z
            if abs(err) < 1e-4:
                break
            for k, b in enumerate(SPINE):
                if abs(g_squash[k]) > 1e-5:
                    _add(rig.pose.bones[b], FWD_I,
                         _clamp(SPINE_W[k] * err / g_squash[k],
                                -MAX_OFFSET_DEG, MAX_OFFSET_DEG))
            bpy.context.view_layer.update()

        # HEAD LEVEL, SOLVED WHERE IT ACTUALLY STANDS. A rider keeps his eyes on
        # the horizon, and that one detail does more for "he is on an elephant"
        # than any amount of body sway. Corrected against the head's MEASURED tilt
        # after the spine has already moved, not against a prediction of it, so
        # the spine wave and the head stabilisation cannot fight each other.
        ht = head_t()
        worn["head_tilt_before"] = max(
            worn["head_tilt_before"],
            max(abs(ht[0] - ref_head[0]), abs(ht[1] - ref_head[1])))
        for bone, g, share in ((NECK, g_neck, 0.6), (HEAD, g_head, 0.4)):
            for ax, gk, off in ((LAT_I, g[0], ht[0] - ref_head[0]),
                                (FWD_I, g[1], ht[1] - ref_head[1])):
                if abs(gk) > 1e-3:
                    d = _clamp(-p["head_level"] * share * off / gk,
                               -MAX_OFFSET_DEG, MAX_OFFSET_DEG)
                    _add(rig.pose.bones[bone], ax, d)
                    worn["neck_head"] = max(worn["neck_head"], abs(d))
        bpy.context.view_layer.update()
        ht2 = head_t()
        worn["head_tilt_after"] = max(
            worn["head_tilt_after"],
            max(abs(ht2[0] - ref_head[0]), abs(ht2[1] - ref_head[1])))

        # THE LEGS OPEN TO THE SKIN, before the arms: a palm's place can be on the thigh.
        for side in LEGS:
            lift, swing = leg_open[side][i % n]
            open_leg(side, float(lift), float(swing), turns[i])

    # THE HAND ON THE NECK IS PLANTED ON ONE PATCH OF SKIN and goes where that skin goes, so
    # it neither slides, sinks nor hovers. Which patch: the one nearest a natural reach that
    # his arm can still hold in the worst frame of the stride.
    neck_spot = {}
    for side, what in job.items():
        if what != "neck":
            continue
        shoulders = []
        for i in range(n):
            body(i)
            shoulders.append(rig.pose.bones[ARMS[side][0]].head.copy())
        up_b, fore, _f1, hand = (rig.data.bones[b].head_local for b in ARMS[side][:4])
        full = (fore - up_b).length + (hand - fore).length
        best = None
        seat0 = seat_mats[0].to_translation()

        def patch(face_i, at):
            tri = skin_t[face_i]
            a, b, c = (skin_v[0][k] for k in tri)
            m = Matrix((b - a, c - a, (b - a).cross(c - a))).transposed()
            u, v, _w0 = m.inverted() @ (at - a)

            def where(i):
                a, b, c = (skin_v[i][k] for k in tri)
                return a + (b - a) * u + (c - a) * v, (b - a).cross(c - a).normalized()
            return where
        for fw in np.arange(0.17, 0.52, 0.03):
            for lat in np.arange(0.03, 0.19, 0.03):
                at = seat0 + EL_FWD * float(fw) + EL_RIGHT * side * float(lat)
                loc, _nor, face_i, _d = skins[0].ray_cast(at + UP, -UP)
                if loc is None:
                    continue
                where = patch(face_i, loc)
                far = 0.0
                for i in range(n):
                    q, nor = where(i)
                    if nor.z < 0:
                        far = 9.0
                        break
                    f = turns[i] @ (EL_FWD * NECK_FINGERS[0] + EL_RIGHT * side * NECK_FINGERS[1])
                    f = (f - nor * f.dot(nor)).normalized()
                    far = max(far, (q + nor * PALM_THICK - f * PALM_REACH - shoulders[i]).length / full)
                cost = max(0.0, far - 0.95) * 20.0 + abs(fw - 0.35) + abs(lat - 0.09)
                if best is None or cost < best[0]:
                    best = (cost, where, float(fw), float(lat), far)
        neck_spot[side] = best[1]
        report.setdefault("neck_hand", {})[clip] = {
            "forward_m": round(best[2], 2), "to_the_side_m": round(best[3], 2),
            "furthest_reach_of_arm": round(best[4], 3)}

    for i in range(n + 1):
        body(i)
        for side in ARMS:
            miss, bend = lay_hand(side, turns[i], i)
            k = "left" if side < 0 else "right"
            worn[k + "_hand_off_cm"] = max(worn[k + "_hand_off_cm"], miss * 100)
            worn[k + "_elbow_min"] = min(worn[k + "_elbow_min"], bend)
            worn[k + "_elbow_max"] = max(worn[k + "_elbow_max"], bend)

        for b in SPINE:
            e = rig.pose.bones[b].rotation_euler
            was = base.get(b) or (0.0, 0.0, 0.0)
            worn["spine"] = max(worn["spine"], max(
                abs(math.degrees(e[a]) - was[a]) for a in range(3)))

        for pb in rig.pose.bones:
            if is_engine_bone(pb.name):
                pb.keyframe_insert("rotation_euler", frame=i + 1)
        rig.pose.bones[PELVIS].keyframe_insert("location", frame=i + 1)
    report.setdefault("secondary_motion", {})[clip] = {
        k: round(v, 2) for k, v in worn.items()}

    if act.slots:
        ad_rig.action_slot = act.slots[0]
    # Without a fake user only the LAST action assigned survives the save; the
    # other two get purged as unused and the .blend comes back missing them.
    act.use_fake_user = True

    scn.frame_set(1)
    bpy.context.view_layer.update()
    # CHECK EVERY FRAME, NOT JUST THE FIRST. The pelvis now reads the seat with
    # no lag, so clip frame i+1 must sit on seat sample i % n exactly. A single
    # frame check passed happily while the rest of the clip trailed the saddle.
    worst_gap, worst_frame = 0.0, 0
    for i in range(n + 1):
        scn.frame_set(i + 1)
        bpy.context.view_layer.update()
        gap = ((rig.matrix_world @ rig.pose.bones[PELVIS].head)
               - seat_mats[i % n].to_translation()).length
        if gap > worst_gap:
            worst_gap, worst_frame = gap, i + 1
    assert worst_gap < 0.002, (
        "pelvis came off the seat by %.4f m at frame %d" % (worst_gap, worst_frame))
    report.setdefault("worst_seat_gap_mm", {})[clip] = round(worst_gap * 1000, 3)
    scn.frame_set(1)
    bpy.context.view_layer.update()
    report.setdefault("root_lands_at", {})[clip] = [
        round(c, 3) for c in (rig.matrix_world @ rig.pose.bones[PELVIS].head)]
    return act, n


def export(clip, act, n):
    ad_rig.action = act
    if act.slots:
        ad_rig.action_slot = act.slots[0]
    scn.frame_start, scn.frame_end = 0, n + 1
    orig_obj, orig_scn = rig.name, scn.name
    try:
        scn.name = clip
        rig.name = "bip01_notused"          # the reference file's own name
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        p = os.path.join(OUT, clip + ".fbx")
        bpy.ops.export_scene.fbx(
            filepath=p, use_selection=True, object_types={'ARMATURE'},
            use_mesh_modifiers=False, add_leaf_bones=False,
            bake_anim=True, bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            # False, or the exporter writes curves for every node it can see,
            # including the armature object and the three nubs. That is what
            # made the cooked clip 29 tracks against a 28 bone skeleton.
            bake_anim_force_startend_keying=False,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
            path_mode='COPY', embed_textures=False, mesh_smooth_type='FACE',
            global_scale=1.0, apply_scale_options='FBX_SCALE_NONE',
            # Blender's default axes, same as the elephant clips, which the
            # Kit imports correctly. Exporting Z-up to match the reference
            # FBX's header was tried and did not reproduce its bone layout
            # either, so it was reverted rather than left as a second variable.
            axis_forward='Y', axis_up='Z')
        return {"kb": round(os.path.getsize(p) / 1024, 1),
                "frames": n + 2, "source1": 1, "source2": n + 1}
    finally:
        rig.name, scn.name = orig_obj, orig_scn


for clip, _p in SPEC.items():
    if bpy.data.actions.get(clip) is None:
        report["rebuilt"].append(clip)
    act, n = build(clip, _p)
    report["exported"][clip] = export(clip, act, n)

# undo the basis bake, then the ground shift, so the approved preview lines up
rig.rotation_euler = (-_bake, 0.0, 0.0)
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
bpy.context.view_layer.update()
_apply_shift(-_shift)
report["rest_pelvis_restored"] = [
    round(c, 4) for c in (rig.matrix_world @ rig.data.bones[PELVIS].head_local)]

# put the ride constraint back before saving, exactly as it was
for _c in _saved_constraints:
    _n = rig.constraints.new('CHILD_OF')
    _n.name = _c['name']
    _n.target = _c['target']
    _n.subtarget = _c['subtarget']
    _n.influence = _c['influence']
    _n.mute = _c['mute']
    _n.inverse_matrix = _c['inverse_matrix']
bpy.context.view_layer.update()
report["constraints_restored"] = [c.name for c in rig.constraints]
report["pelvis_on_seat"] = [
    round(v, 4) for v in (rig.matrix_world @ rig.data.bones[PELVIS].head_local)]

# PREVIEW ONLY: turn the rider object back into Blender's elephant frame, so the
# clip, which is authored in the ENGINE's frame, is drawn on the Blender elephant
# and can be judged by eye. The export above ran with the rig at identity; this
# transform never reaches a file.
rig.matrix_world = ENGINE_FROM_BLENDER.inverted()
bpy.context.view_layer.update()
report["preview_transform"] = "Rz(180), engine frame drawn onto the Blender elephant"

bpy.context.view_layer.objects.active = _state["active"]
for obj in bpy.context.view_layer.objects:
    obj.select_set(obj in _state["selected"])
scn.frame_start = _state["frame_start"]
scn.frame_end = _state["frame_end"]
def _restore_action(ad, act, slot):
    """Put an action back only if it still exists.

    The export REMOVES and rebuilds the rider actions, so the reference saved at
    the start is dangling by the time we get here and assigning it raises
    ReferenceError: StructRNA of type Action has been removed. That killed the
    run after the clips had already been written.
    """
    try:
        if act is not None:
            _ = act.name                     # touch it: raises if it is gone
        ad.action = act
        if act is not None and slot is not None:
            ad.action_slot = slot
        return True
    except ReferenceError:
        return False


report["rig_action_restored"] = _restore_action(
    ad_rig, _state["rig_action"], _state["rig_slot"])
report["elephant_action_restored"] = _restore_action(
    ad_el, _state["elephant_action"], _state["elephant_slot"])
scn.frame_set(_state["frame"])
bpy.context.view_layer.update()

if LIVE_INTERACTIVE:
    report["saved_blend"] = None
else:
    bpy.ops.wm.save_mainfile()      # keep the actions in pipeline runs
    report["saved_blend"] = BLEND
print("###JSON###" + json.dumps(report, indent=1))
