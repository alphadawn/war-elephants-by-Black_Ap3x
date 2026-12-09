"""Build a live Blender preview of fitted Bannerlord elephant armor.

This deliberately does not save or export.  It duplicates the proven HOWDAH_rig
and HOWDAH_mesh, then cuts fitted armor shells from __CLEAN60_Mesh evaluated in
the compiled idle/rest pose (Clean60_Idle_FIX frame 2).  The shells retain the
elephant's real vertex weights and are deformed by the duplicated 60-bone howdah
rig, so this is an equipment/harness asset rather than an unrigged prop.

Run through tools/blender_mcp_client.py against the live Blender on port 9877.
The script leaves a JSON-serializable report in ``result``.
"""

from __future__ import annotations

import math
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


COLLECTION = "BANNERLORD_FITTED_ARMOR"
ARMATURE_NAME = "BANNERLORD_ARMOR_Rig"
MESH_PREFIX = "BANNERLORD_ARMOR"
SOURCE_RIG = "__CLEAN60_Rig"
SOURCE_MESH = "__CLEAN60_Mesh"
HOWDAH_RIG = "HOWDAH_rig"
HOWDAH_MESH = "HOWDAH_mesh"
IDLE_ACTION = "Clean60_Idle_FIX"
IDLE_FRAME = 2


if bpy.data.collections.get(COLLECTION):
    raise RuntimeError(f"{COLLECTION} already exists; remove it before rebuilding")

elephant_rig = bpy.data.objects[SOURCE_RIG]
elephant_mesh = bpy.data.objects[SOURCE_MESH]
source_howdah_rig = bpy.data.objects[HOWDAH_RIG]
source_howdah_mesh = bpy.data.objects[HOWDAH_MESH]

if [b.name for b in elephant_rig.data.bones] != [b.name for b in source_howdah_rig.data.bones]:
    raise RuntimeError("HOWDAH_rig no longer has the elephant's exact 60-bone order")

scene = bpy.context.scene
old_active = bpy.context.view_layer.objects.active
old_selected = list(bpy.context.selected_objects)
old_frame = scene.frame_current
animation_data = elephant_rig.animation_data
old_action = animation_data.action
old_slot = animation_data.action_slot if old_action else None

bpy.ops.ed.undo_push(message="Build fitted Bannerlord elephant armor")

collection = bpy.data.collections.new(COLLECTION)
scene.collection.children.link(collection)


def link_only(obj: bpy.types.Object) -> None:
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def principled(name: str, color: tuple[float, float, float], metallic: float, roughness: float):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = (*color, 1.0)
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 9.0
    tex.inputs["Detail"].default_value = 5.0
    tex.inputs["Roughness"].default_value = 0.72
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.035
    links.new(tex.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def lamellar_material():
    mat = bpy.data.materials.new("BL_ARMOR_Lamellar_Aged_Steel")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.31
    texcoord = nodes.new("ShaderNodeTexCoord")
    brick = nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.squash = 1.0
    brick.inputs["Color1"].default_value = (0.105, 0.115, 0.12, 1.0)
    brick.inputs["Color2"].default_value = (0.045, 0.052, 0.055, 1.0)
    brick.inputs["Mortar"].default_value = (0.012, 0.010, 0.008, 1.0)
    brick.inputs["Scale"].default_value = 17.0
    brick.inputs["Mortar Size"].default_value = 0.045
    brick.inputs["Brick Width"].default_value = 0.62
    brick.inputs["Row Height"].default_value = 0.28
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.42
    bump.inputs["Distance"].default_value = 0.055
    links.new(texcoord.outputs["Generated"], brick.inputs["Vector"])
    links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(brick.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = (0.075, 0.085, 0.09, 1.0)
    return mat


def trunk_material():
    mat = principled("BL_ARMOR_Articulated_Trunk_Steel", (0.075, 0.082, 0.085), 0.9, 0.3)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    texcoord = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 16.0
    wave.inputs["Distortion"].default_value = 0.35
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.045
    links.new(texcoord.outputs["Generated"], wave.inputs["Vector"])
    links.new(wave.outputs["Color"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def source_atlas_material():
    mat = bpy.data.materials.new("BL_ARMOR_Historical_Source_Atlas")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 0.58
    bsdf.inputs["Roughness"].default_value = 0.48
    # The project folder, found from this file. A script sent to a live Blender as text has no
    # __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
    try:
        ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    except NameError:
        ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
        if not ROOT:
            raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
    ROOT = ROOT.replace("\\", "/")
    texture_root = os.path.join(ROOT, "armoured-elephant", "textures")
    diffuse = bpy.data.images.load(os.path.join(texture_root, "ArmoredElephantTex.jpg"), check_existing=True)
    diffuse.colorspace_settings.name = "sRGB"
    normal = bpy.data.images.load(os.path.join(texture_root, "ArmoredElephantNormals.jpg"), check_existing=True)
    normal.colorspace_settings.name = "Non-Color"
    diffuse_node = nodes.new("ShaderNodeTexImage")
    diffuse_node.image = diffuse
    diffuse_node.label = "Supplied armored-elephant atlas"
    normal_node = nodes.new("ShaderNodeTexImage")
    normal_node.image = normal
    normal_node.label = "Supplied armored-elephant normal atlas"
    normal_map = nodes.new("ShaderNodeNormalMap")
    normal_map.inputs["Strength"].default_value = 0.82
    links.new(diffuse_node.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(normal_node.outputs["Color"], normal_map.inputs["Color"])
    links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = (0.16, 0.13, 0.09, 1.0)
    return mat


cloth = principled("BL_ARMOR_Oxblood_Padded_Cloth", (0.19, 0.012, 0.016), 0.0, 0.62)
steel = principled("BL_ARMOR_Hammered_Steel", (0.29, 0.30, 0.285), 0.88, 0.41)
dark_steel = principled("BL_ARMOR_Blackened_Leg_Steel", (0.12, 0.13, 0.125), 0.82, 0.45)
mail = principled("BL_ARMOR_Dark_Mail", (0.065, 0.072, 0.072), 0.78, 0.46)
bronze = principled("BL_ARMOR_Rivet_Bronze", (0.28, 0.105, 0.025), 0.75, 0.34)
trunk_steel = trunk_material()
historical_atlas = source_atlas_material()


# Duplicate the proven harness skeleton and howdah.  No source object/data is edited.
armor_rig = source_howdah_rig.copy()
armor_rig.data = source_howdah_rig.data.copy()
armor_rig.animation_data_clear()
armor_rig.name = ARMATURE_NAME
armor_rig.data.name = "elephant_skeleton_notused_armour"
link_only(armor_rig)

for pose_bone in armor_rig.pose.bones:
    for constraint in list(pose_bone.constraints):
        pose_bone.constraints.remove(constraint)
    constraint = pose_bone.constraints.new("COPY_TRANSFORMS")
    constraint.name = "Preview: follow compiled elephant bone"
    constraint.target = elephant_rig
    constraint.subtarget = pose_bone.name
    constraint.owner_space = "WORLD"
    constraint.target_space = "WORLD"

armor_howdah = source_howdah_mesh.copy()
armor_howdah.data = source_howdah_mesh.data.copy()
armor_howdah.name = f"{MESH_PREFIX}_Howdah"
armor_howdah.data.name = armor_howdah.name
link_only(armor_howdah)
armor_howdah.parent = armor_rig
armor_howdah.matrix_parent_inverse = source_howdah_mesh.matrix_parent_inverse.copy()
for modifier in armor_howdah.modifiers:
    if modifier.type == "ARMATURE":
        modifier.object = armor_rig


# The howdah's bind pose is the compiled idle pose, not __CLEAN60_Rig's data rest.
idle = bpy.data.actions[IDLE_ACTION]
animation_data.action = idle
if idle.slots:
    animation_data.action_slot = idle.slots[0]
scene.frame_set(IDLE_FRAME)
bpy.context.view_layer.update()

depsgraph = bpy.context.evaluated_depsgraph_get()
evaluated_obj = elephant_mesh.evaluated_get(depsgraph)
evaluated_mesh = evaluated_obj.to_mesh()
if len(evaluated_mesh.vertices) != len(elephant_mesh.data.vertices):
    raise RuntimeError("Elephant modifier stack changed topology; weight correspondence is unsafe")

positions = [elephant_mesh.matrix_world @ vertex.co for vertex in evaluated_mesh.vertices]
normal_matrix = elephant_mesh.matrix_world.to_3x3().inverted().transposed()
normals = [(normal_matrix @ vertex.normal).normalized() for vertex in evaluated_mesh.vertices]
source_faces = [tuple(poly.vertices) for poly in evaluated_mesh.polygons]
surface_bvh = BVHTree.FromPolygons(positions, source_faces, all_triangles=False)
group_name = {group.index: group.name for group in elephant_mesh.vertex_groups}
weights = [
    {group_name[item.group]: float(item.weight) for item in vertex.groups if item.weight > 0.0}
    for vertex in elephant_mesh.data.vertices
]


def face_weight(indices: tuple[int, ...], prefixes: tuple[str, ...]) -> float:
    return max(
        (value for index in indices for name, value in weights[index].items() if name.startswith(prefixes)),
        default=0.0,
    )


def center(indices: tuple[int, ...]) -> Vector:
    return sum((positions[index] for index in indices), Vector()) / len(indices)


def fitted_shell(
    name,
    predicate,
    material,
    offset: float,
    thickness: float,
    uv_rect=None,
    projection_bounds=None,
):
    selected = [face for face in source_faces if predicate(center(face), face)]
    used = sorted({index for face in selected for index in face})
    if not selected or not used:
        raise RuntimeError(f"Region {name} selected no geometry")
    remap = {old: new for new, old in enumerate(used)}
    local_inverse = armor_rig.matrix_world.inverted()
    verts = [local_inverse @ (positions[old] + normals[old] * offset) for old in used]
    faces = [tuple(remap[index] for index in face) for face in selected]
    mesh_data = bpy.data.meshes.new(name)
    mesh_data.from_pydata(verts, [], faces)
    mesh_data.materials.append(material)
    mesh_data.update()
    if uv_rect is not None and projection_bounds is not None:
        u0, v0, u1, v1 = uv_rect
        y0, z0, y1, z1 = projection_bounds
        uv_layer = mesh_data.uv_layers.new(name="ArmorUV")
        for polygon in mesh_data.polygons:
            for loop_index in polygon.loop_indices:
                new_index = mesh_data.loops[loop_index].vertex_index
                source_index = used[new_index]
                point = positions[source_index]
                py = min(max((point.y - y0) / max(y1 - y0, 1e-6), 0.0), 1.0)
                pz = min(max((point.z - z0) / max(z1 - z0, 1e-6), 0.0), 1.0)
                uv_layer.data[loop_index].uv = (u0 + py * (u1 - u0), v0 + pz * (v1 - v0))
    obj = bpy.data.objects.new(name, mesh_data)
    collection.objects.link(obj)
    obj.parent = armor_rig
    obj.matrix_parent_inverse = armor_rig.matrix_world.inverted()
    for polygon in mesh_data.polygons:
        polygon.use_smooth = True
    # Retain the real elephant weights for every copied surface vertex.
    groups = {}
    for new_index, old_index in enumerate(used):
        for bone_name, value in weights[old_index].items():
            if bone_name not in groups:
                groups[bone_name] = obj.vertex_groups.new(name=bone_name)
            groups[bone_name].add([new_index], value, "REPLACE")
    armature = obj.modifiers.new("Bannerlord 60-bone deformation", "ARMATURE")
    armature.object = armor_rig
    armature.use_deform_preserve_volume = True
    subdivision = obj.modifiers.new("Smooth fitted shell", "SUBSURF")
    subdivision.subdivision_type = "CATMULL_CLARK"
    subdivision.levels = 2
    subdivision.render_levels = 2
    solidify = obj.modifiers.new("Forged thickness", "SOLIDIFY")
    solidify.thickness = thickness
    solidify.offset = 0.0
    solidify.use_even_offset = True
    bevel = obj.modifiers.new("Rolled exposed edges", "BEVEL")
    bevel.width = min(0.012, thickness * 0.45)
    bevel.segments = 2
    return obj, {"faces": len(faces), "verts": len(verts)}


def fitted_lamellar(name: str):
    """Build real overlapping plates tangent to the evaluated elephant flank.

    Every plate and rivet takes the weights of the nearest source face vertex.
    This keeps the visual layering while preserving the same 60-bone contract.
    """
    local_inverse = armor_rig.matrix_world.inverted()
    verts = []
    faces = []
    face_materials = []
    donors = []
    plate_count = 0

    def vertex(world_position, donor):
        verts.append(local_inverse @ world_position)
        donors.append(donor)
        return len(verts) - 1

    rows = [1.46 + 0.285 * row for row in range(6)]
    columns = [-0.98 + 0.315 * column for column in range(9)]
    for side in (-1.0, 1.0):
        for row, z in enumerate(rows):
            for column, base_y in enumerate(columns):
                y = base_y + (0.145 if row % 2 else 0.0)
                origin = Vector((side * 1.62, y, z))
                hit, normal, face_index, _distance = surface_bvh.ray_cast(origin, Vector((-side, 0.0, 0.0)), 2.5)
                if hit is None or face_index is None:
                    continue
                if not (-1.32 < hit.y < 1.68 and 1.05 < hit.z < 3.16):
                    continue
                if normal.x * side < 0.0:
                    normal.negate()
                # Keep rows visually regular while their centers follow the body surface.
                plate_normal = Vector((side, 0.0, 0.0))
                vertical = Vector((0.0, 0.0, 1.0))
                horizontal = Vector((0.0, 1.0, 0.0))
                source_face = source_faces[face_index]
                donor = min(source_face, key=lambda index: (positions[index] - hit).length_squared)

                center_point = hit + normal * 0.052
                half_width = 0.175
                half_height = 0.175
                shape = (
                    (-half_width, half_height),
                    (half_width, half_height),
                    (half_width, -half_height * 0.54),
                    (0.0, -half_height),
                    (-half_width, -half_height * 0.54),
                )
                front = [
                    vertex(center_point + horizontal * x + vertical * zz + plate_normal * 0.010, donor)
                    for x, zz in shape
                ]
                back = [
                    vertex(center_point + horizontal * x + vertical * zz - plate_normal * 0.010, donor)
                    for x, zz in shape
                ]
                faces.append(tuple(front)); face_materials.append(0)
                faces.append(tuple(reversed(back))); face_materials.append(0)
                for i in range(5):
                    j = (i + 1) % 5
                    faces.append((front[i], front[j], back[j], back[i])); face_materials.append(0)

                # Low forged rivet, part of the same skinned mesh.
                rivet_center = center_point + vertical * 0.055 + plate_normal * 0.030
                radius = 0.026
                base = [
                    vertex(rivet_center + horizontal * sx * radius + vertical * sz * radius, donor)
                    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
                tip = vertex(rivet_center + plate_normal * 0.024, donor)
                for i in range(4):
                    faces.append((base[i], base[(i + 1) % 4], tip)); face_materials.append(1)
                plate_count += 1

    mesh_data = bpy.data.meshes.new(name)
    mesh_data.from_pydata(verts, [], faces)
    mesh_data.materials.append(steel)
    mesh_data.materials.append(bronze)
    for polygon, material_index in zip(mesh_data.polygons, face_materials):
        polygon.material_index = material_index
    mesh_data.update()
    obj = bpy.data.objects.new(name, mesh_data)
    collection.objects.link(obj)
    obj.parent = armor_rig
    obj.matrix_parent_inverse = armor_rig.matrix_world.inverted()
    groups = {}
    for new_index, donor in enumerate(donors):
        for bone_name, value in weights[donor].items():
            if bone_name not in groups:
                groups[bone_name] = obj.vertex_groups.new(name=bone_name)
            groups[bone_name].add([new_index], value, "REPLACE")
    armature = obj.modifiers.new("Bannerlord 60-bone deformation", "ARMATURE")
    armature.object = armor_rig
    armature.use_deform_preserve_volume = True
    bevel = obj.modifiers.new("Soft plate edges", "BEVEL")
    bevel.width = 0.006
    bevel.segments = 2
    return obj, {"plates": plate_count, "faces": len(faces), "verts": len(verts)}


def fitted_eye_rims():
    made = []
    for side, label, bone_name in (
        (1.0, "L", "RigLEye1_053"),
        (-1.0, "R", "RigREye1_066"),
    ):
        eye = elephant_rig.matrix_world @ elephant_rig.pose.bones[bone_name].matrix.translation
        origin = Vector((side * 1.55, eye.y, eye.z))
        hit, normal, _face_index, _distance = surface_bvh.ray_cast(origin, Vector((-side, 0.0, 0.0)), 2.5)
        if hit is None:
            continue
        if normal.x * side < 0.0:
            normal.negate()
        location = hit + normal * 0.058
        rotation = normal.to_track_quat("Z", "Y").to_euler()
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.17,
            minor_radius=0.022,
            major_segments=28,
            minor_segments=8,
            location=location,
            rotation=rotation,
        )
        obj = bpy.context.object
        obj.name = f"{MESH_PREFIX}_Eye_Rim_{label}"
        link_only(obj)
        obj.data.materials.append(bronze)
        obj.parent = armor_rig
        obj.matrix_parent_inverse = armor_rig.matrix_world.inverted()
        group = obj.vertex_groups.new(name=bone_name)
        group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
        modifier = obj.modifiers.new("Bannerlord 60-bone deformation", "ARMATURE")
        modifier.object = armor_rig
        made.append(obj)
    return made


def body_cloth(c, _face):
    return -1.48 < c.y < 1.92 and 0.82 < c.z < 3.58 and abs(c.x) > 0.28


def body_plates(c, _face):
    return -1.28 < c.y < 1.70 and 1.08 < c.z < 3.17 and abs(c.x) > 0.48


ear_prefixes = ("RigLEar", "RigREar")
trunk_prefix = ("RigTrunk",)


def helmet(c, face):
    head = face_weight(face, ("RigHead", "RigJaw", "RigNeck"))
    ear = face_weight(face, ear_prefixes)
    trunk = face_weight(face, trunk_prefix)
    eye_l = face_weight(face, ("RigLEye",))
    eye_r = face_weight(face, ("RigREye",))
    eye_hole = False
    for eye_name in ("RigLEye1_053", "RigREye1_066"):
        eye = elephant_rig.matrix_world @ elephant_rig.pose.bones[eye_name].matrix.translation
        if abs(c.x - eye.x) < 0.22 and abs(c.y - eye.y) < 0.42 and abs(c.z - eye.z) < 0.24:
            eye_hole = True
            break
    return c.y < -1.30 and c.z > 2.05 and head > 0.15 and ear < 0.45 and trunk < 0.20 and max(eye_l, eye_r) < 0.42 and not eye_hole


def ear_curtain(c, face):
    return c.y < -1.05 and c.z > 1.52 and face_weight(face, ear_prefixes) > 0.20


def trunk(c, face):
    return c.y < -1.88 and 0.22 < c.z < 2.28 and face_weight(face, trunk_prefix) > 0.12


leg_specs = {
    "Front_L": ("RigLFLeg",),
    "Front_R": ("RigRFLeg",),
    "Back_L": ("RigLBLeg",),
    "Back_R": ("RigRBLeg",),
}


reports = {}
shells = []
for args in (
    (f"{MESH_PREFIX}_Body_Padded_Caparison", body_cloth, cloth, 0.018, 0.026),
    (f"{MESH_PREFIX}_Head_Helmet", helmet, steel, 0.040, 0.032),
    (f"{MESH_PREFIX}_Ear_Mail", ear_curtain, mail, 0.030, 0.020),
    (f"{MESH_PREFIX}_Trunk_Articulated", trunk, trunk_steel, 0.038, 0.026),
):
    obj, report = fitted_shell(*args)
    shells.append(obj)
    reports[obj.name] = report

lamellar_obj, lamellar_report = fitted_shell(
    f"{MESH_PREFIX}_Body_Lamellar",
    body_plates,
    historical_atlas,
    0.050,
    0.030,
    # Large photographed lamellar panel in the supplied atlas (bottom-left quadrant).
    uv_rect=(0.01, 0.10, 0.345, 0.425),
    projection_bounds=(-1.28, 1.08, 1.70, 3.17),
)
shells.append(lamellar_obj)
reports[lamellar_obj.name] = lamellar_report

for eye_rim in fitted_eye_rims():
    shells.append(eye_rim)
    reports[eye_rim.name] = {"faces": len(eye_rim.data.polygons), "verts": len(eye_rim.data.vertices)}

for label, prefixes in leg_specs.items():
    def leg_predicate(c, face, prefixes=prefixes):
        return 0.22 < c.z < 1.82 and face_weight(face, prefixes) > 0.24

    obj, report = fitted_shell(
        f"{MESH_PREFIX}_Leg_{label}", leg_predicate, dark_steel, 0.035, 0.030
    )
    shells.append(obj)
    reports[obj.name] = report

evaluated_obj.to_mesh_clear()


# Validate rig identity and weights before returning control.
bone_order = [bone.name for bone in armor_rig.data.bones]
source_order = [bone.name for bone in source_howdah_rig.data.bones]
weight_report = {}
for obj in [armor_howdah, *shells]:
    names = {group.index: group.name for group in obj.vertex_groups}
    unweighted = 0
    over_four = 0
    unknown = set()
    for vertex in obj.data.vertices:
        influences = [(names[item.group], item.weight) for item in vertex.groups if item.weight > 1e-6]
        if not influences:
            unweighted += 1
        if len(influences) > 4:
            over_four += 1
        unknown.update(name for name, _weight in influences if name not in bone_order)
    weight_report[obj.name] = {
        "verts": len(obj.data.vertices),
        "unweighted": unweighted,
        "over_four": over_four,
        "unknown_groups": sorted(unknown),
    }

# At compiled idle frame 2, the duplicated howdah rig must coincide with its own rest.
bpy.context.view_layer.update()
worst_rest = 0.0
worst_bone = None
for pose_bone in armor_rig.pose.bones:
    rest = armor_rig.data.bones[pose_bone.name].matrix_local
    delta = max(abs(pose_bone.matrix[r][c] - rest[r][c]) for r in range(4) for c in range(4))
    if delta > worst_rest:
        worst_rest, worst_bone = delta, pose_bone.name

if bone_order != source_order:
    raise RuntimeError("Duplicated armor rig changed the original howdah bone order")
if any(item["unweighted"] for item in weight_report.values()):
    raise RuntimeError(f"Generated armor contains unweighted vertices: {weight_report}")
if any(item["unknown_groups"] for item in weight_report.values()):
    raise RuntimeError(f"Generated armor has non-skeleton groups: {weight_report}")

# Hide references; they remain untouched and recoverable.
source_howdah_rig.hide_set(True)
source_howdah_rig.hide_render = True
source_howdah_mesh.hide_set(True)
source_howdah_mesh.hide_render = True
source_reference = bpy.data.objects.get("ARMOUR_SOURCE_RAW")
if source_reference:
    source_reference.hide_set(True)
    source_reference.hide_render = True

# Restore the user's action, slot, frame and selection.
animation_data.action = old_action
if old_action and old_slot:
    animation_data.action_slot = old_slot
scene.frame_set(old_frame)
for obj in bpy.context.view_layer.objects:
    obj.select_set(obj in old_selected)
bpy.context.view_layer.objects.active = old_active
bpy.context.view_layer.update()

result = {
    "ok": True,
    "collection": COLLECTION,
    "armature": ARMATURE_NAME,
    "bone_count": len(bone_order),
    "bone_order_exact_copy": bone_order == source_order,
    "compiled_idle_rest_matrix_max_diff": round(worst_rest, 7),
    "compiled_idle_rest_worst_bone": worst_bone,
    "howdah_copy": armor_howdah.name,
    "shells": reports,
    "weights": weight_report,
    "source_objects_unchanged": [HOWDAH_RIG, HOWDAH_MESH],
    "saved": False,
    "exported": False,
}
