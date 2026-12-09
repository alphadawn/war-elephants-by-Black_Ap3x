"""Pose the rider by SOLVING for Euler angles against the real rig.

Three approaches were tried before this one:
  * hand-picked Euler angles      -> legs did the splits
  * linear least squares on axes  -> broke down at large angles, both feet
                                     ended up on the same side
  * aiming bones via pose.matrix  -> fought the connected-bone constraints and
                                     crumpled the figure

Euler posing is what produced a clean, believable body, so keep it and stop
reasoning about the axes: search the angles directly against Blender's own
evaluation until the joint lands where we want. A coarse grid then a fine pass
costs a second or two and cannot be wrong about an axis.

Targets are in the engine rig's own space: forward +Y, rig-left -X, up +Z.
"""
import json
import math
import os

import bpy
from mathutils import Euler, Matrix, Vector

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
OUT = ROOT + "/art/rider_preview"
TARGETS = json.load(open(os.path.join(HERE, "targets.json"), encoding="utf-8"))

bpy.ops.wm.open_mainfile(filepath=BLEND)
os.makedirs(OUT, exist_ok=True)
res = {}

rig = bpy.data.objects["ENGINE_HUMAN"]
el = bpy.data.objects["__CLEAN60_Rig"]
scn = bpy.context.scene

act = next((a for a in bpy.data.actions
            if "idle" in a.name.lower() and "rider" not in a.name.lower()), None)
if act:
    ad = el.animation_data or el.animation_data_create()
    ad.action = act
    if act.slots:
        ad.action_slot = act.slots[0]
    scn.frame_set(int(act.frame_range[0]))
bpy.context.view_layer.update()
seat = (el.matrix_world @ el.pose.bones["RigSeat"].head).copy()
REST_MATRIX = rig.matrix_world.copy()

bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'


def wpos(bone):
    return rig.matrix_world @ rig.pose.bones[bone].head


def reset():
    for pb in rig.pose.bones:
        pb.rotation_euler = Euler((0, 0, 0), 'XYZ')
    bpy.context.view_layer.update()


def set_euler(bone, rx, ry, rz):
    rig.pose.bones[bone].rotation_euler = Euler(
        (math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ')
    bpy.context.view_layer.update()


def solve(bone, child, target, seed=(0.0, 0.0, 0.0)):
    """Search XYZ Euler for `bone` so `child`'s head lands nearest `target`."""
    best, best_d = seed, None

    def score(rx, ry, rz):
        set_euler(bone, rx, ry, rz)
        return (wpos(child) - target).length

    for step, span in ((15, 90), (5, 20), (1, 6)):
        cx, cy, cz = best
        rng = [i for i in range(-span, span + 1, step)]
        for dy in rng:
            for dz in rng:
                d = score(cx, cy + dy, cz + dz)
                if best_d is None or d < best_d:
                    best_d, best = d, (cx, cy + dy, cz + dz)
        # a third axis matters on some bones (the right thigh, notably)
        cx, cy, cz = best
        for dx in rng:
            d = score(cx + dx, cy, cz)
            if d < best_d:
                best_d, best = d, (cx + dx, cy, cz)
    set_euler(bone, *best)
    return best, best_d


LEG = [("thigh", "bip01_l_thigh_1", "bip01_l_calf_2",
        "bip01_r_thigh_5", "bip01_r_calf_6", "knee"),
       ("calf", "bip01_l_calf_2", "bip01_l_foot_3",
        "bip01_r_calf_6", "bip01_r_foot_7", "foot")]
ARM = [("upperarm", "bip01_l_upperarm_twist_15", "bip01_l_foretwist_17",
        "bip01_r_upperarm_twist_22", "bip01_r_foretwist_24", "elbow"),
       ("foretwist", "bip01_l_foretwist_17", "bip01_l_hand_19",
        "bip01_r_foretwist_24", "bip01_r_hand_26", "hand")]


def build(name):
    t = TARGETS[name]
    reset()
    for bone, rot in t["fixed"].items():
        set_euler(bone, *rot)

    solved, err = {}, {}
    pelvis = wpos("bip01_pelvis_0")
    for key, lb, lc, rb, rc, tgt in LEG:
        off = Vector(t[tgt])
        for bone, child, sx in ((lb, lc, -1), (rb, rc, +1)):
            aim = pelvis + Vector((sx * abs(off.x), off.y, off.z))
            solved[bone], err[bone] = solve(bone, child, aim)
    for key, lb, lc, rb, rc, tgt in ARM:
        off = Vector(t[tgt])
        for bone, child, sx in ((lb, lc, -1), (rb, rc, +1)):
            shoulder = wpos(bone)
            aim = shoulder + Vector((sx * abs(off.x), off.y, off.z))
            solved[bone], err[bone] = solve(bone, child, aim)
    return solved, err


def park():
    p = rig.matrix_world @ rig.pose.bones["bip01_pelvis_0"].head
    yaw = Matrix.Translation(p) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation(-p)
    rig.matrix_world = yaw @ REST_MATRIX
    bpy.context.view_layer.update()
    p = rig.matrix_world @ rig.pose.bones["bip01_pelvis_0"].head
    rig.matrix_world = Matrix.Translation(seat - p) @ rig.matrix_world
    bpy.context.view_layer.update()


scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.show_cavity = True
scn.render.resolution_x, scn.render.resolution_y = 1400, 1000
cam_data = bpy.data.cameras.new("PreviewCam")
cam_data.type = 'ORTHO'
cam = bpy.data.objects.new("PreviewCam", cam_data)
scn.collection.objects.link(cam)
scn.camera = cam
SIDE = (math.radians(90), 0, math.radians(90))
FRONT = (math.radians(90), 0, 0)
VIEWS = {
    "side": ((11, -0.1, 1.8), SIDE, 9.5),
    "rider_side": ((11, -0.85, 3.95), SIDE, 3.2),
    "rider_front": ((0, -11, 3.95), FRONT, 3.2),
    "hero": ((8, -8, 4.0), (math.radians(72), 0, math.radians(45)), 9.5),
}

solutions = {}
for name in ("idle", "walk"):
    rig.matrix_world = REST_MATRIX.copy()
    bpy.context.view_layer.update()
    solved, err = build(name)
    solutions[name] = {"angles": {k: [round(v, 1) for v in val]
                                  for k, val in solved.items()},
                       "residual_m": {k: round(v, 3) for k, v in err.items()}}
    park()
    for view, (loc, rot, osc) in VIEWS.items():
        cam.location = Vector(loc)
        cam.rotation_euler = Euler(rot, 'XYZ')
        cam_data.ortho_scale = osc
        scn.render.filepath = os.path.join(OUT, "%s_%s.png" % (name, view))
        bpy.ops.render.render(write_still=True)

res["solutions"] = solutions
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_mainfile()
json.dump(solutions, open(os.path.join(HERE, "solved_angles.json"), "w",
                          encoding="utf-8"), indent=2)
print("###JSON###" + json.dumps(res, indent=1))
