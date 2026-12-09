"""Export all elephant clips from the live 60-bone foot rig through MCP.

This script deliberately reuses the open Blender file.  It never opens or
saves a .blend.  It follows the current handoff rules: preserve the file's base
pose (especially the unkeyed 90-degree RigRoot_02 transform), reset it between
actions, assign Blender 5.2 action slots, give every take a unique scene name,
and use the same default FBX axes as the working elephant imports.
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

CLIPS = {
    "war_elephant_attack_stomp": "Clean60_Attack_Stomp_FIX",
    "war_elephant_attack_tusk_sweep": "Clean60_Attack_TuskSweep_FIX",
    "war_elephant_charge": "Clean60_Charge_FIX",
    "war_elephant_charge_turn_left": "Clean60_Charge_TurnLeft",
    "war_elephant_charge_turn_right": "Clean60_Charge_TurnRight",
    "war_elephant_death": "Clean60_Death_FIX",
    "war_elephant_hit": "Clean60_Hit_FIX",
    "war_elephant_idle": "Clean60_Idle_FIX",
    "war_elephant_idle_alert": "Clean60_Idle_Alert_FIX",
    "war_elephant_kneel_down": "Clean60_KneelDown",
    "war_elephant_kneel_up": "Clean60_KneelUp",
    "war_elephant_look_left": "Clean60_LookLeft",
    "war_elephant_look_right": "Clean60_LookRight",
    "war_elephant_lying": "Clean60_Lying_FIX",
    "war_elephant_lying_to_stand": "Clean60_LyingToStand_FIX",
    "war_elephant_stand_to_lying": "Clean60_StandToLying_FIX",
    "war_elephant_turn_left": "Clean60_TurnLeft",
    "war_elephant_turn_right": "Clean60_TurnRight",
    "war_elephant_walk": "Clean60_Walk_FIX",
    "war_elephant_walk_turn_left": "Clean60_Walk_TurnLeft",
    "war_elephant_walk_turn_right": "Clean60_Walk_TurnRight",
}

EXPECTED_FEET = {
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


def assign_action(rig, action):
    animation_data = rig.animation_data_create()
    animation_data.action = action
    if action.slots:
        animation_data.action_slot = action.slots[0]


def restore_base(rig, animation_data, matrices):
    animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = matrices[bone.name].copy()
    bpy.context.view_layer.update()


rig = bpy.data.objects[RIG_NAME]
scene = bpy.context.scene
animation_data = rig.animation_data_create()
bone_names = {bone.name for bone in rig.data.bones}

assert len(bone_names) == 60, "expected the approved 60-bone rig"
assert EXPECTED_FEET <= bone_names, "one or more foot marker bones are missing"
assert not (REMOVED_TRUNK & bone_names), "the approved five trunk bones were not removed"
assert "RigSeat" in bone_names, "the approved 60-bone rig must retain RigSeat"

missing_actions = sorted(set(CLIPS.values()) - set(bpy.data.actions.keys()))
assert not missing_actions, "missing actions: " + ", ".join(missing_actions)

os.makedirs(OUT, exist_ok=True)

old = {
    "frame": scene.frame_current,
    "frame_start": scene.frame_start,
    "frame_end": scene.frame_end,
    "scene_name": scene.name,
    "rig_name": rig.name,
    "action": animation_data.action,
    "slot": (animation_data.action_slot if animation_data.action else None),
    "active": bpy.context.view_layer.objects.active,
    "selected": list(bpy.context.selected_objects),
}

# Capture the evaluated file pose before touching any action.  Every keyed bone
# is replaced when its action is assigned; this snapshot protects the unkeyed
# roots and foot markers from carrying state between exports.
base_matrices = {bone.name: bone.matrix_basis.copy() for bone in rig.pose.bones}
report = {
    "source": bpy.data.filepath,
    "bone_count": len(bone_names),
    "feet": sorted(EXPECTED_FEET),
    "removed_trunk": sorted(REMOVED_TRUNK),
    "exports": {},
}

try:
    for clip_name, action_name in CLIPS.items():
        restore_base(rig, animation_data, base_matrices)
        action = bpy.data.actions[action_name]
        assign_action(rig, action)

        start = int(math.floor(action.frame_range[0]))
        end = int(math.ceil(action.frame_range[1]))
        scene.frame_start = start
        scene.frame_end = end
        scene.frame_set(start)
        bpy.context.view_layer.update()

        old_scene_name = scene.name
        old_rig_name = rig.name
        scene.name = clip_name
        rig.name = "elephant_skeleton_notused_" + clip_name
        try:
            for obj in bpy.context.view_layer.objects:
                obj.select_set(False)
            rig.select_set(True)
            bpy.context.view_layer.objects.active = rig
            output = os.path.join(OUT, clip_name + ".fbx")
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
                # Proven working for the elephant mesh and its clips.
                axis_forward="-Z",
                axis_up="Y",
            )
        finally:
            rig.name = old_rig_name
            scene.name = old_scene_name

        report["exports"][clip_name] = {
            "action": action_name,
            "start": start,
            "end": end,
            "frames": end - start + 1,
            "kb": round(os.path.getsize(output) / 1024.0, 1),
        }
finally:
    restore_base(rig, animation_data, base_matrices)
    if old["action"] is not None:
        assign_action(rig, old["action"])
        if old["slot"] is not None:
            try:
                animation_data.action_slot = old["slot"]
            except RuntimeError:
                pass
    scene.frame_start = old["frame_start"]
    scene.frame_end = old["frame_end"]
    scene.frame_set(old["frame"])
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj in old["selected"])
    bpy.context.view_layer.objects.active = old["active"]
    bpy.context.view_layer.update()

result = report
