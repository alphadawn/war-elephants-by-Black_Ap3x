"""Retarget the supplied realistic elephant mesh to Bannerlord's horse skeleton.

Run with Blender in background mode. The source creature's own 110-bone rig
and animation takes are deliberately discarded: Bannerlord supplies the horse
action set, so the mesh must bind to the horse bone names instead.
"""

import bpy
import os
import re
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SOURCE = os.path.join(ROOT, "art", "elephant_glb", "Elephant.fbx")
TARGET = os.path.join(ROOT, "art", "war_elephant_binary.fbx")
OUT = os.path.join(ROOT, "art", "war_elephant_realistic.fbx")
BLEND = os.path.join(ROOT, "art", "war_elephant_realistic.blend")


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                       bpy.data.cameras, bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def world_bounds(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return (Vector((min(p[i] for p in points) for i in range(3))),
            Vector((max(p[i] for p in points) for i in range(3))))


def find_mesh(exclude=()):
    candidates = [o for o in bpy.context.scene.objects
                  if o.type == "MESH" and o.name not in exclude]
    return max(candidates, key=lambda o: len(o.data.vertices))


def map_source_bone(name):
    """Collapse a detailed elephant rig into the named horse-action skeleton."""
    if name in {"_rootJoint", "RigRoot_02", "RigPelvis_03"}:
        return "horsepelvis"
    if "RigSpine1" in name:
        return "horsespine1"
    if "RigSpine2" in name:
        return "horsespine2"
    if "RigSpine3" in name or "RigChest" in name:
        return "horsespine3"
    if "RigNeck1" in name:
        return "horseneck1"
    if "RigNeck2" in name:
        return "horseneck2"
    if any(key in name for key in ("RigHead", "RigJaw", "RigLEar", "RigREar",
                                   "RigLEye", "RigREye", "RigTongue", "RigTrunk",
                                   "RigLEyelid", "RigREyelid", "ClingTransform")):
        return "horse_head"
    if "RigLBLeg" in name:
        if "Leg1" in name:
            return "horselfemur"
        if "Leg2" in name:
            return "horseltibia"
        if "Ankle" in name:
            return "horsellargecannon"
        return "horselphalanx" if "Digit" in name else "horselrearhoof"
    if "RigRBLeg" in name:
        if "Leg1" in name:
            return "horserfemur"
        if "Leg2" in name:
            return "horsertibia"
        if "Ankle" in name:
            return "horserlargecannon"
        return "horserphalanx" if "Digit" in name else "horserrearhoof"
    if "RigLFLeg" in name:
        if "Collarbone" in name:
            return "horselleg1"
        if "Leg1" in name:
            return "horselleg2"
        if "Leg2" in name:
            return "horselleg4"
        if "Ankle" in name:
            return "horsellegankle"
        return "horselfronthoof"
    if "RigRFLeg" in name:
        if "Collarbone" in name:
            return "horserleg1"
        if "Leg1" in name:
            return "horserleg2"
        if "Leg2" in name:
            return "horserleg4"
        if "Ankle" in name:
            return "horserlegankle"
        return "horserfronthoof"
    if "RigTail" in name:
        n = int(re.search(r"RigTail(\d+)", name).group(1))
        return "horsetail1" if n <= 2 else ("horsetail2" if n <= 4 else "horsetail3")
    return "horsepelvis"


clear_scene()
bpy.ops.import_scene.fbx(filepath=SOURCE, use_anim=False)
source_mesh = find_mesh()

# The internet FBX records Blender's internal packed-image path, not the PNG
# supplied alongside it. Repoint every image node before the re-export so the
# final FBX embeds the real source albedo rather than a dead reference.
source_albedo = os.path.join(ROOT, "art", "elephant_glb", "textures", "IMG_0705.png")
albedo = bpy.data.images.load(source_albedo, check_existing=True)
for slot in source_mesh.material_slots:
    material = slot.material
    if material and material.use_nodes:
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                node.image = albedo

# Preserve the original UVs and material; its armature modifier and source
# groups are replaced after their weights have been read.
source_weights = {}
for vertex in source_mesh.data.vertices:
    source_weights[vertex.index] = [
        (source_mesh.vertex_groups[g.group].name, g.weight) for g in vertex.groups]

for obj in list(bpy.context.scene.objects):
    if obj != source_mesh:
        bpy.data.objects.remove(obj, do_unlink=True)

bpy.ops.import_scene.fbx(filepath=TARGET, use_anim=False)
target_mesh = find_mesh(exclude={source_mesh.name})
target_armature = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")

# Match the proven game-ready envelope exactly. This intentionally makes the
# African source a compact war elephant matching the module collision/seat scale.
src_lo, src_hi = world_bounds(source_mesh)
dst_lo, dst_hi = world_bounds(target_mesh)
src_span, dst_span = src_hi - src_lo, dst_hi - dst_lo
source_matrix = source_mesh.matrix_world.copy()
source_mesh.matrix_world.identity()
for vertex in source_mesh.data.vertices:
    p = source_matrix @ vertex.co
    vertex.co = Vector(dst_lo[i] + (p[i] - src_lo[i]) * dst_span[i] / src_span[i]
                          for i in range(3))

bpy.data.objects.remove(target_mesh, do_unlink=True)

# Recreate only valid Bannerlord groups, summing the original high-quality
# local weights where several detailed source bones collapse to one horse bone.
for group in list(source_mesh.vertex_groups):
    source_mesh.vertex_groups.remove(group)
def horse_name(name):
    return re.sub(r"_\d+$", "", name)


target_groups = {
    horse_name(bone.name): source_mesh.vertex_groups.new(name=bone.name)
    for bone in target_armature.data.bones
    if bone.name.startswith("horse") and "nub_notused" not in bone.name
}
for vi, groups in source_weights.items():
    combined = {}
    for old_name, weight in groups:
        target = map_source_bone(old_name)
        if target in target_groups:
            combined[target] = combined.get(target, 0.0) + weight
    total = sum(combined.values())
    if total <= 1e-8:
        combined, total = {"horsepelvis": 1.0}, 1.0
    for target, weight in combined.items():
        target_groups[target].add([vi], weight / total, "REPLACE")

for modifier in list(source_mesh.modifiers):
    source_mesh.modifiers.remove(modifier)
modifier = source_mesh.modifiers.new("Bannerlord horse skin", "ARMATURE")
modifier.object = target_armature
source_mesh.parent = target_armature
source_mesh.matrix_parent_inverse = target_armature.matrix_world.inverted()
source_mesh.name = "war_elephant_realistic"
source_mesh.data.name = "war_elephant_realistic"

# Retain only the source mesh and the horse skeleton. FBX export will bring the
# linked source albedo along, while leaving its unusable animation stacks out.
bpy.ops.object.select_all(action="DESELECT")
source_mesh.select_set(True)
target_armature.select_set(True)
bpy.context.view_layer.objects.active = target_armature
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"ARMATURE", "MESH"},
                         use_mesh_modifiers=True, add_leaf_bones=False,
                         use_armature_deform_only=True, bake_anim=False,
                         path_mode="COPY", embed_textures=True,
                         mesh_smooth_type="FACE")

print("wrote", OUT)
print("source vertices", len(source_mesh.data.vertices), "groups", len(target_groups))
