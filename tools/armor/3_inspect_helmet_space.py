"""Report the evaluated elephant head space used for the helmet build.

Read-only diagnostic.  It temporarily evaluates the compiled idle bind pose,
then restores the animator's active action and frame before returning.
"""

import bpy
from mathutils import Vector


rig = bpy.data.objects["__CLEAN60_Rig"]
mesh_object = bpy.data.objects["__CLEAN60_Mesh"]
scene = bpy.context.scene
old_frame = scene.frame_current
ad = rig.animation_data
old_action = ad.action
old_slot = ad.action_slot if old_action else None

idle = bpy.data.actions["Clean60_Idle_FIX"]
ad.action = idle
if idle.slots:
    ad.action_slot = idle.slots[0]
scene.frame_set(2)
bpy.context.view_layer.update()

depsgraph = bpy.context.evaluated_depsgraph_get()
evaluated = mesh_object.evaluated_get(depsgraph)
evaluated_mesh = evaluated.to_mesh()
points = [mesh_object.matrix_world @ v.co for v in evaluated_mesh.vertices]

neighbors = [set() for _ in evaluated_mesh.vertices]
for edge in evaluated_mesh.edges:
    a, b = edge.vertices
    neighbors[a].add(b)
    neighbors[b].add(a)

remaining = set(range(len(evaluated_mesh.vertices)))
components = []
while remaining:
    seed = remaining.pop()
    stack = [seed]
    component = [seed]
    while stack:
        current = stack.pop()
        found = neighbors[current] & remaining
        if found:
            remaining.difference_update(found)
            stack.extend(found)
            component.extend(found)
    components.append(component)

component_report = []
for component in sorted(components, key=len, reverse=True)[:12]:
    coords = [points[index] for index in component]
    component_report.append({
        "verts": len(component),
        "x": [round(min(v.x for v in coords), 3), round(max(v.x for v in coords), 3)],
        "y": [round(min(v.y for v in coords), 3), round(max(v.y for v in coords), 3)],
        "z": [round(min(v.z for v in coords), 3), round(max(v.z for v in coords), 3)],
    })

head_points = [
    point for point in points
    if point.y < -1.15 and point.z > 1.55
]

def bone_point(name):
    return rig.matrix_world @ rig.pose.bones[name].matrix.translation

result = {
    "head_bounds": {
        "x": [round(min(p.x for p in head_points), 4), round(max(p.x for p in head_points), 4)],
        "y": [round(min(p.y for p in head_points), 4), round(max(p.y for p in head_points), 4)],
        "z": [round(min(p.z for p in head_points), 4), round(max(p.z for p in head_points), 4)],
    },
    "bones": {
        name: [round(v, 4) for v in bone_point(name)]
        for name in rig.pose.bones.keys()
        if any(token in name for token in ("Head", "Neck", "Eye", "Trunk", "Ear"))
    },
    "bone_names": [bone.name for bone in rig.data.bones],
    "mesh_components": component_report,
    "current_after": None,
}

evaluated.to_mesh_clear()
ad.action = old_action
if old_action and old_slot:
    ad.action_slot = old_slot
scene.frame_set(old_frame)
bpy.context.view_layer.update()
result["current_after"] = {"action": ad.action.name if ad.action else None, "frame": scene.frame_current}
