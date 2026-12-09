"""Build and export war_elephant_attack_run: the charge's legs with the tusk sweep's head.

Run in the LIVE Blender (never headless), with war_elephant_RIDER_CANON.blend open:

    python tools/blender_mcp_client.py --port 9877 --code-file tools/elephant_attack_run.py

Why (2026-09-13): both attack clips carry lock_movement and need the elephant standing, so
Space while moving now plays act_elephant_attack_running (ElephantCombatBehavior.Attacks.cs),
and that action gets this clip: the tusk attack while running.

What it does, following the rules in ELEPHANT_HANDOFF.md ("Blender gotchas"):

1. Captures the file's own base pose first. RigRoot_02 carries an unkeyed 90-degree base
   rotation and _rootJoint is unkeyed too; the pose is restored before every sample so no
   clip's pose leaks into another, and those two bones are never keyed.
2. For every frame of Clean60_Attack_TuskSweep_FIX (0-53), samples the tusk sweep for the
   head, neck, jaw, ears, eyes and trunk (everything from RigNeck1_037 down), and
   Clean60_Charge_FIX for everything else, the charge looping over its own 42 frames.
3. Keys the combined pose into a new action, Clean60_Attack_Run (replaced if present).
4. Exports it exactly as tools/elephant_live_export_60.py exports the other 21 clips: the
   armature only, renamed elephant_skeleton_notused_<clip>, a unique take name, the same
   FBX axes, to art/bannerlord_export_reworked/war_elephant/animations/.
5. Leaves Clean60_Attack_Run on the rig, frames 0-53, so it can be watched in the viewport.

It never opens or saves a .blend.
"""

from __future__ import annotations

import math
import os

import bpy


# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
OUT = ROOT + "/art/bannerlord_export_reworked/war_elephant/animations"
RIG_NAME = "__CLEAN60_Rig"
BODY_ACTION = "Clean60_Charge_FIX"
HEAD_ACTION = "Clean60_Attack_TuskSweep_FIX"
NEW_ACTION = "Clean60_Attack_Run"
CLIP_NAME = "war_elephant_attack_run"

# everything from RigNeck1_037 down the neck to the trunk tip, ears, jaw and eyes
HEAD_PREFIXES = ("RigNeck", "RigHead", "RigJaw", "RigLEar", "RigREar", "RigLEye", "RigREye",
                 "RigTrunk")
UNKEYED = {"_rootJoint", "RigRoot_02"}


def is_head(name):
    return name.startswith(HEAD_PREFIXES)


def fcurves_of(action):
    try:
        return list(action.fcurves)
    except Exception:
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves.extend(bag.fcurves)
        return curves


def keyed_bones(action):
    return {fc.data_path.split('"')[1] for fc in fcurves_of(action) if '"' in fc.data_path}


def assign_action(rig, action):
    animation_data = rig.animation_data_create()
    animation_data.action = action
    if action is not None and action.slots:
        animation_data.action_slot = action.slots[0]


rig = bpy.data.objects[RIG_NAME]
scene = bpy.context.scene
view_layer = bpy.context.view_layer
animation_data = rig.animation_data_create()
body = bpy.data.actions[BODY_ACTION]
head = bpy.data.actions[HEAD_ACTION]
bone_names = [pb.name for pb in rig.pose.bones]

old = {
    "frame": scene.frame_current,
    "frame_start": scene.frame_start,
    "frame_end": scene.frame_end,
    "scene_name": scene.name,
    "rig_name": rig.name,
    "active": view_layer.objects.active,
    "selected": list(bpy.context.selected_objects),
}

# the file's evaluated pose, taken before any action is touched (as the export tool does)
base = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}


def restore_base():
    animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis = base[pb.name].copy()
    view_layer.update()


def sample(action, frame):
    restore_base()
    assign_action(rig, action)
    scene.frame_set(frame)
    view_layer.update()
    return {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}


body_start, body_end = int(math.floor(body.frame_range[0])), int(math.ceil(body.frame_range[1]))
head_start, head_end = int(math.floor(head.frame_range[0])), int(math.ceil(head.frame_range[1]))
period = body_end - body_start                       # the charge loops: its last frame is its first
to_key = [n for n in bone_names if n not in UNKEYED and n in (keyed_bones(body) | keyed_bones(head))]

poses = []
for frame in range(head_start, head_end + 1):
    body_frame = body_start + ((frame - head_start) % period)
    from_body = sample(body, body_frame)
    from_head = sample(head, frame)
    poses.append((frame, body_frame,
                  {n: (from_head[n] if is_head(n) else from_body[n]) for n in to_key}))

# the new action, rebuilt from scratch on every run
if NEW_ACTION in bpy.data.actions:
    bpy.data.actions.remove(bpy.data.actions[NEW_ACTION])
new = bpy.data.actions.new(NEW_ACTION)
restore_base()
animation_data.action = new
if not new.slots:
    try:
        slot = new.slots.new(id_type="OBJECT", name=rig.name)
        animation_data.action_slot = slot
    except Exception:
        pass                                          # keyframe_insert makes one itself

for frame, _body_frame, pose in poses:
    for name in to_key:
        pb = rig.pose.bones[name]
        pb.matrix_basis = pose[name]
        pb.keyframe_insert("location", frame=frame, group=name)
        if pb.rotation_mode == "QUATERNION":
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)
        elif pb.rotation_mode == "AXIS_ANGLE":
            pb.keyframe_insert("rotation_axis_angle", frame=frame, group=name)
        else:
            pb.keyframe_insert("rotation_euler", frame=frame, group=name)
        pb.keyframe_insert("scale", frame=frame, group=name)
if new.slots and animation_data.action_slot is None:
    animation_data.action_slot = new.slots[0]

# export, exactly as the other 21 clips were exported
os.makedirs(OUT, exist_ok=True)
output = os.path.join(OUT, CLIP_NAME + ".fbx")
try:
    restore_base()
    assign_action(rig, new)
    scene.frame_start = head_start
    scene.frame_end = head_end
    scene.frame_set(head_start)
    view_layer.update()
    scene.name = CLIP_NAME
    rig.name = "elephant_skeleton_notused_" + CLIP_NAME
    try:
        for obj in view_layer.objects:
            obj.select_set(False)
        rig.select_set(True)
        view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(
            filepath=output,
            use_selection=True,
            object_types={"ARMATURE"},
            use_mesh_modifiers=False,
            add_leaf_bones=False,
            use_armature_deform_only=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            global_scale=1.0,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Z",
            axis_up="Y",
        )
    finally:
        rig.name = old["rig_name"]
        scene.name = old["scene_name"]
finally:
    # leave the new clip on the rig to watch: frames 0-53, from the start
    restore_base()
    assign_action(rig, new)
    scene.frame_start = head_start
    scene.frame_end = head_end
    scene.frame_set(head_start)
    for obj in view_layer.objects:
        obj.select_set(obj in old["selected"])
    view_layer.objects.active = old["active"]
    view_layer.update()

result = {
    "action": NEW_ACTION,
    "frames": [head_start, head_end],
    "charge_period": period,
    "bones_keyed": len(to_key),
    "head_bones": sorted(n for n in to_key if is_head(n)),
    "slot": (animation_data.action_slot.identifier if animation_data.action_slot else None),
    "output": output,
    "kb": round(os.path.getsize(output) / 1024.0, 1) if os.path.exists(output) else None,
    "previewing": animation_data.action.name if animation_data.action else None,
}
