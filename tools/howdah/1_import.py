"""Step 1: import the user's howdah FBX into the live Blender, next to the elephant.

Imports elephant_howdah/er_elephant_howda_1a.fbx with Blender's default FBX axes
and names the two new objects HOWDAH_rig / HOWDAH_mesh so they cannot be confused
with __CLEAN60_Rig. Then compares every howdah bone's REST with the elephant posed
at Clean60_Idle_FIX frame 2 -- the pose the compiled skeleton rests in -- so a
howdah bound to anything else shows up here, before anything is built on it.
On 2026-09-12 it matched (the howdah was bound on our compiled rest).

Run in the LIVE Blender through the MCP bridge (port 9877). Never headless.
Kept verbatim from the session that did it; it sets `result`.
"""
import bpy, math
from mathutils import Matrix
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
SRC = ROOT + "/elephant_howdah/er_elephant_howda_1a.fbx"
before = set(bpy.data.objects.keys())
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.import_scene.fbx(filepath=SRC)                    # default axes: forward -Z, up Y
new = [bpy.data.objects[n] for n in set(bpy.data.objects.keys()) - before]
arm = next((o for o in new if o.type == 'ARMATURE'), None)
mesh = next((o for o in new if o.type == 'MESH'), None)
# keep them apart from our rigs by name
arm.name = "HOWDAH_rig"
mesh.name = "HOWDAH_mesh"

el = bpy.data.objects["__CLEAN60_Rig"]
scn = bpy.context.scene
ad = el.animation_data
keep = (ad.action, ad.action_slot if ad.action else None, scn.frame_current)
a = bpy.data.actions["Clean60_Idle_FIX"]; ad.action = a
if a.slots: ad.action_slot = a.slots[0]
scn.frame_set(2); bpy.context.view_layer.update()      # the pose the compiled rest is in
# the imported armature is at ITS rest; compare bone world frames with the elephant's
worst_p, worst_r, worst_bone = 0.0, 0.0, None
missing = []
for b in arm.data.bones:
    pb = el.pose.bones.get(b.name)
    if pb is None:
        missing.append(b.name); continue
    hw = arm.matrix_world @ b.matrix_local
    ew = el.matrix_world @ pb.matrix
    dp = (hw.to_translation() - ew.to_translation()).length
    q = (hw.to_3x3().normalized().inverted() @ ew.to_3x3().normalized()).to_quaternion()
    dr = abs(math.degrees(q.angle))
    if dp > worst_p: worst_p, worst_bone = dp, b.name
    worst_r = max(worst_r, dr)
seat_off = ((arm.matrix_world @ arm.data.bones["RigSeat"].matrix_local).to_translation()
            - (el.matrix_world @ el.pose.bones["RigSeat"].matrix).to_translation()).length
mods = [(m.type, m.object.name if getattr(m, 'object', None) else None) for m in mesh.modifiers]
zs = [(mesh.matrix_world @ v.co).z for v in mesh.data.vertices]
ad.action = keep[0]
if keep[0] and keep[1]: ad.action_slot = keep[1]
scn.frame_set(keep[2])
result = {"imported": [o.name + ":" + o.type for o in new],
          "howdah_bones": len(arm.data.bones), "not_in_elephant": missing,
          "vs_elephant_idle_f2_position_m": round(worst_p, 5), "worst_bone": worst_bone,
          "vs_elephant_idle_f2_rotation_deg": round(worst_r, 3),
          "RigSeat_offset_m": round(seat_off, 4),
          "arm_world_rot_deg": [round(math.degrees(v), 1) for v in arm.matrix_world.to_euler()],
          "mesh_modifiers": mods, "mesh_parent": mesh.parent.name if mesh.parent else None,
          "materials": [s.material.name if s.material else None for s in mesh.material_slots],
          "howdah_height_range_m": [round(min(zs), 2), round(max(zs), 2)]}
