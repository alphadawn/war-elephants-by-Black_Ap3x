"""Non-destructively sample the live helmet across representative animations."""

import math

import bpy


scene = bpy.context.scene
source_rig = bpy.data.objects["__CLEAN60_Rig"]
armor_rig = bpy.data.objects["BANNERLORD_ARMOR_Rig"]
helmet_objects = [
    bpy.data.objects["BANNERLORD_HELMET_Bronze_OnePiece"],
    bpy.data.objects["BANNERLORD_HELMET_Leather_Retaining_Strap"],
    bpy.data.objects["BANNERLORD_HELMET_Quilted_Ear_L"],
    bpy.data.objects["BANNERLORD_HELMET_Quilted_Ear_R"],
]

ad = source_rig.animation_data
old_action = ad.action
old_slot = ad.action_slot if old_action else None
old_frame = scene.frame_current

action_names = [
    "Clean60_Walk_FIX",
    "Clean60_Attack_Run",
    "Clean60_Attack_TuskSweep_FIX",
]
reports = {}

try:
    for action_name in action_names:
        action = bpy.data.actions.get(action_name)
        if action is None:
            reports[action_name] = {"available": False}
            continue
        ad.action = action
        if action.slots:
            ad.action_slot = action.slots[0]
        start, end = action.frame_range
        frames = sorted({int(round(start)), int(round((start + end) * 0.5)), int(round(end))})
        samples = []
        for frame in frames:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            depsgraph = bpy.context.evaluated_depsgraph_get()
            object_samples = {}
            for obj in helmet_objects:
                evaluated = obj.evaluated_get(depsgraph)
                mesh = evaluated.to_mesh()
                coords = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
                finite = all(math.isfinite(axis) for point in coords for axis in point)
                bounds = {
                    "x": [round(min(point.x for point in coords), 3), round(max(point.x for point in coords), 3)],
                    "y": [round(min(point.y for point in coords), 3), round(max(point.y for point in coords), 3)],
                    "z": [round(min(point.z for point in coords), 3), round(max(point.z for point in coords), 3)],
                }
                diagonal = math.sqrt(sum((bounds[axis][1] - bounds[axis][0]) ** 2 for axis in ("x", "y", "z")))
                object_samples[obj.name] = {
                    "finite": finite,
                    "bounds": bounds,
                    "diagonal": round(diagonal, 3),
                }
                evaluated.to_mesh_clear()
            samples.append({"frame": frame, "objects": object_samples})
        reports[action_name] = {
            "available": True,
            "frame_range": [round(start, 3), round(end, 3)],
            "samples": samples,
        }
finally:
    ad.action = old_action
    if old_action and old_slot:
        ad.action_slot = old_slot
    scene.frame_set(old_frame)
    bpy.context.view_layer.update()

all_finite = all(
    obj_report["finite"]
    for action_report in reports.values() if action_report.get("available")
    for sample in action_report["samples"]
    for obj_report in sample["objects"].values()
)
max_diagonal = max(
    obj_report["diagonal"]
    for action_report in reports.values() if action_report.get("available")
    for sample in action_report["samples"]
    for obj_report in sample["objects"].values()
)

result = {
    "ok": all_finite and max_diagonal < 8.0,
    "all_finite": all_finite,
    "max_object_diagonal": max_diagonal,
    "actions": reports,
    "rig_constraints": sum(len(pose_bone.constraints) for pose_bone in armor_rig.pose.bones),
    "restored": {
        "action": ad.action.name if ad.action else None,
        "frame": scene.frame_current,
    },
}
