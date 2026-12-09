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
BLEND = ROOT + "/art/elephant_glb/war_elephant_RIDER_CANON.blend"
OUT = ROOT + "/art/bannerlord_export_reworked/war_elephant/rider"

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
#   hand_absorb  fraction of the hands' rise and fall the arms soak up
#
# head_absorb is deliberately small. The elephant really does lift the saddle 27 cm
# at a walk, and the rider is supposed to GO with it: that is the movement you are
# meant to see. Left alone though, the spine's counter-lean swung the head further
# than the hips (29.7 cm against 27.0), which is backwards, because the head is the
# steadiest point on a rider. A quarter is enough to put that the right way round
# without folding him over: absorbing half wanted 27 degrees of slump.
SPEC = {
    "rider_elephant_idle": {"el": "Clean60_Idle_FIX", "lag": 2, "keep_lat": 0.90,
                            "keep_fwd": 0.90, "head_level": 0.50,
                            "head_absorb": 0.15, "hand_absorb": 0.25},
    "rider_elephant_walk": {"el": "Clean60_Walk_FIX", "lag": 4, "keep_lat": 0.45,
                            "keep_fwd": 0.55, "head_level": 0.85,
                            "head_absorb": 0.25, "hand_absorb": 0.45},
    "rider_elephant_run": {"el": "Clean60_Charge_FIX", "lag": 3, "keep_lat": 0.35,
                           "keep_fwd": 0.45, "head_level": 0.90,
                           "head_absorb": 0.25, "hand_absorb": 0.50},
}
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
# So Y leans sideways and Z leans forward on the whole spine chain, and Y is the
# elbow's lift. The SIGNS are not assumed either: every correction below is
# divided by a gain measured on this rig at run time, so a flipped axis cannot
# quietly invert the motion.
LAT_I, FWD_I, FLEX_I = 1, 2, 1
SPINE = ("bip01_spine_9", "bip01_spine1_10", "bip01_spine2_11")
SPINE_W = (0.45, 0.35, 0.20)
NECK, HEAD = "bip01_neck_12", "bip01_head_13"
HANDS = ("bip01_l_hand_19", "bip01_r_hand_26")

# THE WHOLE ARM GIVES, NOT JUST THE ELBOW.
#
# Absorbing the walk's 27 cm through the elbow alone wanted 35 degrees of it and
# sat on the clamp all cycle, which reads as a man pumping his arms. A shoulder,
# an upper arm and an elbow share the work, so the lift is split across all three
# and each one stays small. The axes are the ones the probe found to move the hand
# VERTICALLY, per side, and their gains have opposite signs on the two arms:
#
#   clavicle  +10 deg x -> left hand 6.0 cm down, right hand 7.1 cm up
#   upperarm  +10 deg y -> left 4.4 cm down,      right 5.6 cm up
#   foretwist +10 deg y -> left 2.7 cm down,      right 3.2 cm up
#
# Nothing below relies on those signs: each is divided by its measured gain.
# The shares are weighted toward the shoulder, which lifts the hand 0.6 cm per
# degree against the elbow's 0.28: an even split made the elbow do the most work
# in the joint with the least leverage, and it sat on the clamp all through the
# charge while the shoulder barely moved.
ARM = (
    (("bip01_l_clavicle_14", "bip01_r_clavicle_21"), 0, 0.40),
    (("bip01_l_upperarm_twist_15", "bip01_r_upperarm_twist_22"), 1, 0.35),
    (("bip01_l_foretwist_17", "bip01_r_foretwist_24"), 1, 0.25),
)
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
    report.setdefault("seat_lift_m", {})[clip] = _lift
    seat_rot0_inv = seat_mats[0].to_3x3().normalized().inverted()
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

    def set_base():
        for pb in rig.pose.bones:
            rx, ry, rz = BASE.get(pb.name) or (0.0, 0.0, 0.0)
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
    drive(0)
    ref_chest, ref_head = chest(), head_t()
    ref_hand = [_w(h).z for h in HANDS]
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
    g_arm = [[gain(bones[k], ax, (lambda k=k: (_w(HANDS[k]).z,)))[0]
              for bones, ax, _share in ARM] for k in (0, 1)]
    # leaning the spine forward also DROPS the head, which is the only lever this
    # rig has for absorbing the seat's rise: -0.72 cm per degree at spine_9
    g_squash = [gain(b, FWD_I, (lambda: (_w(HEAD).z,)))[0] for b in SPINE]
    report.setdefault("gains", {})[clip] = {
        "chest_deg_per_deg": [[round(v, 3) for v in g] for g in g_spine],
        "head_deg_per_deg": [round(g_neck[0], 3), round(g_neck[1], 3),
                             round(g_head[0], 3), round(g_head[1], 3)],
        "hand_m_per_deg": [[round(v, 5) for v in side] for side in g_arm]}

    # PASS 1: where the seat alone puts him, so the body has something to resist.
    dev_lat, dev_fwd, hand_seat_only, head_seat_only = [], [], [], []
    for i in range(n + 1):
        set_base()
        drive(i % n)
        c = chest()
        dev_lat.append(c[0] - ref_chest[0])
        dev_fwd.append(c[1] - ref_chest[1])
        hand_seat_only.append([_w(HANDS[k]).z - ref_hand[k] for k in (0, 1)])
        head_seat_only.append(_w(HEAD).z - ref_head_z)
    report.setdefault("seat_only", {})[clip] = {
        "lean_sideways_deg": round(max(abs(v) for v in dev_lat), 2),
        "lean_fore_aft_deg": round(max(abs(v) for v in dev_fwd), 2),
        "head_rise_cm": round(max(abs(v) for v in head_seat_only) * 100, 2),
        "hand_rise_cm": round(max(abs(v) for h in hand_seat_only for v in h)
                              * 100, 2)}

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
    worn = {"spine": 0.0, "neck_head": 0.0, "arm": 0.0,
            "head_tilt_before": 0.0, "head_tilt_after": 0.0,
            "hand_rise_cm_before": 0.0, "hand_rise_cm_after": 0.0}
    for i in range(n + 1):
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

        # THE SPINE TAKES SOME OF THE RISE. Leaning it forward drops the head, so
        # the torso compresses as the saddle comes up and extends as it falls away,
        # which is the whole reason the head ends up steadier than the hips instead
        # of whipping further than them. Solved to a target height in two steps,
        # for the same reason the arms are.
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

        # THE HANDS HOLD THEIR HEIGHT. The saddle falls 27 cm out from under him
        # at walk; reins do not, so the arms give.
        #
        # Absorb a fraction of the hands' OWN measured deviation, not of the
        # seat's rise. The pelvis rotates as well as lifts, and at idle that 2
        # degrees of seat pitch swings the hands further than the 4 mm the seat
        # actually climbs, so solving against the seat asked for 14 degrees of
        # elbow during a near-static idle. Against the hand's real deviation the
        # correction is always proportional to what the body actually did.
        # Aim at a HEIGHT and step onto it twice. The three joints interact, so a
        # single correction computed from one set of gains undershoots: the charge
        # kept 16 cm of the 24 where 12 was asked for. Two steps land it.
        pre = {bones[k]: rig.pose.bones[bones[k]].rotation_euler[ax]
               for bones, ax, _s in ARM for k in (0, 1)}
        for k in (0, 1):
            want_z = ref_hand[k] + (1.0 - p["hand_absorb"]) * hand_seat_only[i][k]
            for _step in range(2):
                err = want_z - _w(HANDS[k]).z
                if abs(err) < 1e-4:
                    break
                for (bones, ax, share), g in zip(ARM, g_arm[k]):
                    if abs(g) > 1e-5:
                        _add(rig.pose.bones[bones[k]], ax,
                             _clamp(share * err / g, -MAX_OFFSET_DEG,
                                    MAX_OFFSET_DEG))
                bpy.context.view_layer.update()
        for bones, ax, _s in ARM:
            for k in (0, 1):
                worn["arm"] = max(worn["arm"], abs(math.degrees(
                    rig.pose.bones[bones[k]].rotation_euler[ax] - pre[bones[k]])))
        for k in (0, 1):
            worn["hand_rise_cm_before"] = max(
                worn["hand_rise_cm_before"], abs(hand_seat_only[i][k]) * 100)
            worn["hand_rise_cm_after"] = max(
                worn["hand_rise_cm_after"], abs(_w(HANDS[k]).z - ref_hand[k]) * 100)

        for b in SPINE:
            e = rig.pose.bones[b].rotation_euler
            was = BASE.get(b) or (0.0, 0.0, 0.0)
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
