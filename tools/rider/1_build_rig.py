"""Build the preview rig properly. Run once; r10 poses and renders.

Facts measured, not assumed:
  * engine human_skeleton.fbx faces +Y   (l_toe0 is +Y of l_foot)
  * male_body and the elephant face -Y
  * so the two human rigs are 180 degrees apart, and r7's automatic weights
    bound a -Y mesh onto a +Y rig, mirroring everything

The engine rig's rest pose is NEVER touched: the clip has to be authored in the
engine's own convention. The preview MESHES get rotated to meet it instead.
The 180 degree yaw needed to sit him on our -Y facing elephant is applied at
the object level at preview time only, and never reaches the exported bone
rotations.
"""
import json
import math

import bpy
from mathutils import Matrix, Vector

import os
# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
SRC = (ROOT + "/art/elephant_glb/"
       "war_elephant_60bone_clean60_animset_2026-09-03_FOOTFIX.blend")
DST = (ROOT + "/art/elephant_glb/"
       "war_elephant_RIDER_ENGINE_RIG.blend")
HUMAN = ("C:/Program Files (x86)/Steam/steamapps/common/"
         "Mount & Blade II Bannerlord/modding_resources/skeletons/human_skeleton.fbx")

bpy.ops.wm.open_mainfile(filepath=SRC)
out = {}


def sel(objs, active):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def set_euler_mode(o):
    m = o.matrix_world.copy()
    o.rotation_mode = 'XYZ'
    o.matrix_world = m
    bpy.context.view_layer.update()


def pt(o, b):
    return o.matrix_world @ o.data.bones[b].head_local


before = {o.name for o in bpy.data.objects}
bpy.ops.import_scene.fbx(filepath=HUMAN, automatic_bone_orientation=False,
                         ignore_leaf_bones=False)
rig = next(o for o in bpy.data.objects if o.name not in before and o.type == 'ARMATURE')
rig.name = "ENGINE_HUMAN"
mb = bpy.data.objects["male_body"]
set_euler_mode(rig)

# --- size and place to match male_body ------------------------------------
k = (pt(mb, "head") - pt(mb, "pelvis")).length / \
    (pt(rig, "bip01_head_13") - pt(rig, "bip01_pelvis_0")).length
rig.scale = tuple(s * k for s in rig.scale)
bpy.context.view_layer.update()
rig.location = rig.location + (pt(mb, "pelvis") - pt(rig, "bip01_pelvis_0"))
bpy.context.view_layer.update()
sel([rig], rig)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.context.view_layer.update()

d = pt(rig, "bip01_head_13") - pt(rig, "bip01_pelvis_0")
assert d.z > 0.8 * d.length, "engine rig is not upright: %s" % [round(c, 3) for c in d]
out["engine_pelvis"] = [round(c, 3) for c in pt(rig, "bip01_pelvis_0")]
out["engine_faces"] = "+Y" if (pt(rig, "bip01_l_toe0_4") -
                               pt(rig, "bip01_l_foot_3")).y > 0 else "-Y"

# --- copy the meshes and spin them 180 to meet the rig --------------------
p = pt(rig, "bip01_pelvis_0")
flip = Matrix.Translation(p) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation(-p)

made = []
for src in [c for c in bpy.data.objects if c.parent == mb and c.type == 'MESH']:
    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = "PREVIEW_" + src.name
    bpy.context.scene.collection.objects.link(dup)
    for m in list(dup.modifiers):
        dup.modifiers.remove(m)
    dup.parent = None
    dup.matrix_world = flip @ src.matrix_world.copy()
    made.append(dup)

# after the flip the mesh's left hand should sit near the rig's left hand
def mesh_extreme_x(negative):
    best = None
    for o in made:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            if best is None or (w.x < best.x if negative else w.x > best.x):
                best = w
    return best


out["rig_l_hand"] = [round(c, 3) for c in pt(rig, "bip01_l_hand_19")]
out["mesh_most_negative_x"] = [round(c, 3) for c in mesh_extreme_x(True)]

sel(made, rig)
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
out["preview_meshes"] = [o.name for o in made]

for o in [mb] + [c for c in bpy.data.objects if c.parent == mb]:
    o.hide_viewport = o.hide_render = True

bpy.ops.wm.save_as_mainfile(filepath=DST)
out["saved"] = DST
print("###JSON###" + json.dumps(out, indent=1))
