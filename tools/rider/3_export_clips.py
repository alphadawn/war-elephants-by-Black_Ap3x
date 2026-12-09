"""Export the two rider clips from the ENGINE rig.

The old clips crashed the game because they animated 'pelvis', 'spine', 'head'
while the engine's human_skeleton is 'bip01_pelvis_0', 'bip01_spine_9',
'bip01_head_13'. Zero names matched, so every track bound to nothing and the
campaign map party icon read null.

These are posed on the engine's own reference rig, so the names cannot be
wrong. Rotations only, no translation keys: the clip stays unit independent and
the seat height remains a separate problem.

The armature object keeps the reference file's own name, bip01_notused, so the
Kit does not try to register a second human skeleton.
"""
import json
import math
import os

import bpy
from mathutils import Euler, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
BLEND = (ROOT + "/art/elephant_glb/"
         "war_elephant_RIDER_ENGINE_RIG.blend")
OUT = (ROOT + "/art/bannerlord_export_reworked/"
       "war_elephant/rider")
TARGETS = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))
SOLVED = json.load(open(os.path.join(HERE, "solved_angles.json"), encoding="utf-8"))

CLIP = {"idle": "rider_elephant_idle", "walk": "rider_elephant_walk"}

bpy.ops.wm.open_mainfile(filepath=BLEND)
os.makedirs(OUT, exist_ok=True)
rig = bpy.data.objects["ENGINE_HUMAN"]
scn = bpy.context.scene
report = {}

# undo the preview parking: r9 applied every transform, so rest IS identity
rig.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.update()
d = (rig.matrix_world @ rig.data.bones["bip01_head_13"].head_local) - \
    (rig.matrix_world @ rig.data.bones["bip01_pelvis_0"].head_local)
assert d.z > 0.8 * d.length, "rig is not upright before export: %s" % [round(c, 3) for c in d]

bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'


def apply(name):
    for pb in rig.pose.bones:
        pb.rotation_euler = Euler((0, 0, 0), 'XYZ')
        pb.location = (0, 0, 0)
    for bone, rot in TARGETS[name]["fixed"].items():
        rig.pose.bones[bone].rotation_euler = Euler(
            [math.radians(v) for v in rot], 'XYZ')
    for bone, rot in SOLVED[name]["angles"].items():
        rig.pose.bones[bone].rotation_euler = Euler(
            [math.radians(v) for v in rot], 'XYZ')
    bpy.context.view_layer.update()


def export(name, clip):
    apply(name)
    act = bpy.data.actions.new("EXPORT_" + clip)
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = act
    if act.slots:
        ad.action_slot = act.slots[0]

    # a 0 to 1 span, matching the elephant clips that work. A single frame
    # exports as unreadable and the Kit silently reverts the source.
    scn.frame_start, scn.frame_end = 0, 1
    for f in (0, 1):
        scn.frame_set(f)
        apply(name)
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=f)

    orig_obj, orig_scn = rig.name, scn.name
    try:
        scn.name = clip                      # becomes the FBX take name
        rig.name = "bip01_notused"           # the reference file's own name
        bpy.ops.object.mode_set(mode='OBJECT')
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        p = os.path.join(OUT, clip + ".fbx")
        bpy.ops.export_scene.fbx(
            filepath=p, use_selection=True, object_types={'ARMATURE'},
            use_mesh_modifiers=False, add_leaf_bones=False,
            bake_anim=True, bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
            path_mode='COPY', embed_textures=False, mesh_smooth_type='FACE',
            global_scale=1.0, apply_scale_options='FBX_SCALE_NONE',
            axis_forward='-Z', axis_up='Y')
        size = os.path.getsize(p)
    finally:
        rig.name, scn.name = orig_obj, orig_scn
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='POSE')
    return {"file": p, "kb": round(size / 1024, 1)}


for name, clip in CLIP.items():
    report[clip] = export(name, clip)

bpy.ops.object.mode_set(mode='OBJECT')
print("###JSON###" + json.dumps(report, indent=1))
