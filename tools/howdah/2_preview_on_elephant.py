"""Step 2: make the howdah ride the elephant in Blender, textured, for previewing.

Every HOWDAH_rig bone gets a world-space COPY_TRANSFORMS onto the same-named
__CLEAN60_Rig bone, so the howdah plays whatever action the elephant has. Its _d
and _n textures from elephant_howdah/ are hooked into both materials (view it in
SOLID shading with Color = Texture; Blender 5.2 has no Material Preview mode).
Then checks it: it must not move in the standing pose (bind = rest), and it
reports how close the rider's bones come to it at walk frame 20.

These constraints are preview only. tools/elephant_export_howdah.py strips them
on its copies before exporting.

Run in the LIVE Blender through the MCP bridge (port 9877). Never headless.
Kept verbatim from the session that did it; it sets `result`.
"""
import bpy, os
from mathutils import Vector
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
TEX = ROOT + "/elephant_howdah"
arm, mesh = bpy.data.objects["HOWDAH_rig"], bpy.data.objects["HOWDAH_mesh"]
el, rider = bpy.data.objects["__CLEAN60_Rig"], bpy.data.objects["ENGINE_HUMAN"]
scn = bpy.context.scene

# ---- 1. every howdah bone copies the same-named elephant bone, in world space
for pb in arm.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
    c = pb.constraints.new('COPY_TRANSFORMS')
    c.target, c.subtarget = el, pb.name
    c.owner_space = c.target_space = 'WORLD'

# ---- 2. its own textures: diffuse and normal maps from elephant_howdah/
def image(name, colour):
    img = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    img.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return img
hooked = {}
for mname, stem in (("er_howdah_1a", "er_howdah_1a"), ("er_howdah_carpet_1a", "er_howdah_carpet_1a")):
    m = bpy.data.materials.get(mname)
    if m is None:
        continue
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) or nt.nodes.new('ShaderNodeBsdfPrincipled')
    for n in [n for n in nt.nodes if n.type == 'TEX_IMAGE']:
        nt.nodes.remove(n)
    d = nt.nodes.new('ShaderNodeTexImage'); d.image = image(stem + "_d.png", True)
    nt.links.new(d.outputs['Color'], bsdf.inputs['Base Color'])
    if d.image.channels == 4:
        nt.links.new(d.outputs['Alpha'], bsdf.inputs['Alpha'])
    nn = nt.nodes.new('ShaderNodeTexImage'); nn.image = image(stem + "_n.png", False)
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(nn.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    hooked[mname] = {"diffuse": d.image.name, "size": list(d.image.size), "alpha": d.image.channels == 4}

# ---- 3. verify
ad = el.animation_data
keep = (ad.action, ad.action_slot if ad.action else None, scn.frame_current)
def mesh_moves():
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    mw = mesh.matrix_world
    pts = [mw @ v.co for v in me.vertices]
    moved = max((me.vertices[i].co - v.co).length for i, v in enumerate(mesh.data.vertices))
    ev.to_mesh_clear()
    return moved, pts
def use(action, frame):
    a = bpy.data.actions[action]; ad.action = a
    if a.slots: ad.action_slot = a.slots[0]
    scn.frame_set(frame)
use("Clean60_Idle_FIX", 2)
still, _ = mesh_moves()
use("Clean60_Walk_FIX", 20)
walked, pts = mesh_moves()
# where the howdah is relative to the rider (rider carries the walk clip, frame 20)
dg = bpy.context.evaluated_depsgraph_get()
ev = mesh.evaluated_get(dg)
bvh = BVHTree.FromObject(ev, dg)                         # howdah, in its local space
inv = mesh.matrix_world.inverted()
def W(b): return (rider.matrix_world @ rider.pose.bones[b].matrix).to_translation()
near = {}
for b in ("bip01_pelvis_0", "bip01_spine2_11", "bip01_head_13", "bip01_l_calf_2", "bip01_r_calf_6"):
    loc, nor, idx, dist = bvh.find_nearest(inv @ W(b), 5.0)
    near[b] = round(dist, 3) if dist is not None else None
seat = el.matrix_world @ el.pose.bones["RigSeat"].matrix.to_translation()
zs = [p.z for p in pts]; ys = [p.y for p in pts]
ad.action = keep[0]
if keep[0] and keep[1]: ad.action_slot = keep[1]
scn.frame_set(keep[2])
result = {"constraints": sum(len(pb.constraints) for pb in arm.pose.bones),
          "howdah_moves_in_standing_pose_m": round(still, 6),
          "howdah_moves_at_walk_f20_m": round(walked, 3),
          "howdah_span_at_walk_f20": {"height": [round(min(zs), 2), round(max(zs), 2)],
                                      "front_back_y": [round(min(ys), 2), round(max(ys), 2)]},
          "seat_at_walk_f20": [round(v, 2) for v in seat],
          "rider_bone_to_nearest_howdah_surface_m": near,
          "materials": hooked}
