"""Bake a safe Attack_2-inspired rear substitute onto the horse skeleton.

The source Attack_2 is used as visual reference, but its 110 bone axes cannot
be copied directly to Bannerlord's 32 bone horse rig. This clip preserves its
readable intent: a planted elephant threatens with a forceful head-and-trunk
thrust, never a horse-like rear.
"""

import bpy
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REAL_BLEND = os.path.join(ROOT, "art", "war_elephant_realistic.blend")
OUT_DIR = os.path.join(ROOT, "art", "animations")
OUT_FBX = os.path.join(OUT_DIR, "war_elephant_rear_attack_2.fbx")
OUT_BLEND = os.path.join(OUT_DIR, "war_elephant_rear_attack_2.blend")


def canonical(name):
    return re.sub(r"_\d+$", "", name)


bpy.ops.wm.open_mainfile(filepath=REAL_BLEND)
armature = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
pose = {canonical(pb.name): pb for pb in armature.pose.bones
        if "nub_notused" not in pb.name}
action = bpy.data.actions.new("war_elephant_rear_attack_2")
armature.animation_data_create()
armature.animation_data.action = action

# Local X was verified against the realistic mesh in Blender. The small motion
# amounts keep the trunk (which follows horse_head) clear of the ground and
# leave the feet planted, which suits the engine's rear request without showing
# a physically impossible elephant rear.
KEYS = {
    "horsespine3": [(1, 0.00), (13, -0.025), (25, -0.055), (35, -0.040), (55, 0.00)],
    "horseneck1": [(1, 0.00), (13, 0.030), (25, 0.070), (35, 0.045), (55, 0.00)],
    "horseneck2": [(1, 0.00), (13, 0.060), (25, 0.135), (35, 0.085), (55, 0.00)],
    "horse_head": [(1, 0.00), (13, 0.110), (25, 0.300), (35, 0.180), (55, 0.00)],
}
for bone_name, keys in KEYS.items():
    bone = pose[bone_name]
    bone.rotation_mode = "XYZ"
    for frame, x_angle in keys:
        bone.rotation_euler = (x_angle, 0.0, 0.0)
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone_name)

bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 55
os.makedirs(OUT_DIR, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
armature.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
bpy.ops.export_scene.fbx(filepath=OUT_FBX, use_selection=True, object_types={"ARMATURE"},
                         add_leaf_bones=False, use_armature_deform_only=True,
                         # Export the Action as the FBX take name.  Bannerlord's
                         # importer otherwise labels the clip after the Blender
                         # scene ("scene"), which cannot be renamed in the UI.
                         bake_anim=True, bake_anim_use_all_actions=True,
                         bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                         bake_anim_simplify_factor=0.0)
print("wrote", OUT_FBX)
print("frames 1..55; safe attack bones", ", ".join(KEYS))
