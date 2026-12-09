"""Build the approved ancient bronze elephant helmet in the live Blender scene.

The build is intentionally limited to head equipment: a rigid one-piece bronze
helmet with two forward/upward horns, plus padded cloth ear guards.  It uses the
duplicated 60-bone howdah rig already present in BANNERLORD_FITTED_ARMOR.  The
original howdah is not touched, and this script neither saves nor exports.
"""

from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree


COLLECTION = "BANNERLORD_FITTED_ARMOR"
ARMOR_RIG = "BANNERLORD_ARMOR_Rig"
SOURCE_RIG = "__CLEAN60_Rig"
SOURCE_MESH = "__CLEAN60_Mesh"
IDLE_ACTION = "Clean60_Idle_FIX"
HEAD_BONE = "RigHead_039"
PREFIX = "BANNERLORD_HELMET_"

scene = bpy.context.scene
collection = bpy.data.collections[COLLECTION]
armor_rig = bpy.data.objects[ARMOR_RIG]
source_rig = bpy.data.objects[SOURCE_RIG]
source_object = bpy.data.objects[SOURCE_MESH]

if [b.name for b in armor_rig.data.bones] != [b.name for b in bpy.data.objects["HOWDAH_rig"].data.bones]:
    raise RuntimeError("Helmet rig no longer matches the proven howdah bone order")
if len(armor_rig.data.bones) != 60:
    raise RuntimeError(f"Expected 60 harness bones, found {len(armor_rig.data.bones)}")

old_frame = scene.frame_current
source_ad = source_rig.animation_data
old_action = source_ad.action
old_slot = source_ad.action_slot if old_action else None
old_active = bpy.context.view_layer.objects.active
old_active_name = old_active.name if old_active else None
old_selected_names = [obj.name for obj in bpy.context.selected_objects]


def delete_owned_objects():
    removed = []
    for obj in list(bpy.data.objects):
        if obj.name.startswith(PREFIX):
            removed.append(obj.name)
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if isinstance(data, bpy.types.Mesh) and data.users == 0:
                bpy.data.meshes.remove(data)
    return removed


def link_only(obj):
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def material_bronze():
    name = "BL_HELMET_Ancient_Polished_Bronze"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 0.88
    texcoord = nodes.new("ShaderNodeTexCoord")
    hammer = nodes.new("ShaderNodeTexNoise")
    hammer.inputs["Scale"].default_value = 7.0
    hammer.inputs["Detail"].default_value = 6.0
    hammer.inputs["Roughness"].default_value = 0.78
    bronze_color = nodes.new("ShaderNodeValToRGB")
    bronze_color.color_ramp.elements[0].position = 0.20
    bronze_color.color_ramp.elements[0].color = (0.055, 0.018, 0.004, 1.0)
    bronze_color.color_ramp.elements[1].position = 0.82
    bronze_color.color_ramp.elements[1].color = (0.31, 0.17, 0.035, 1.0)
    roughness = nodes.new("ShaderNodeMapRange")
    roughness.inputs["From Min"].default_value = 0.0
    roughness.inputs["From Max"].default_value = 1.0
    roughness.inputs["To Min"].default_value = 0.22
    roughness.inputs["To Max"].default_value = 0.46
    coarse_bump = nodes.new("ShaderNodeBump")
    coarse_bump.inputs["Strength"].default_value = 0.28
    coarse_bump.inputs["Distance"].default_value = 0.030
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 86.0
    fine.inputs["Detail"].default_value = 2.0
    fine_bump = nodes.new("ShaderNodeBump")
    fine_bump.inputs["Strength"].default_value = 0.10
    fine_bump.inputs["Distance"].default_value = 0.006
    links.new(texcoord.outputs["Generated"], hammer.inputs["Vector"])
    links.new(texcoord.outputs["Generated"], fine.inputs["Vector"])
    links.new(hammer.outputs["Fac"], bronze_color.inputs["Fac"])
    links.new(bronze_color.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(hammer.outputs["Fac"], roughness.inputs["Value"])
    links.new(roughness.outputs["Result"], bsdf.inputs["Roughness"])
    links.new(hammer.outputs["Fac"], coarse_bump.inputs["Height"])
    links.new(coarse_bump.outputs["Normal"], fine_bump.inputs["Normal"])
    links.new(fine.outputs["Fac"], fine_bump.inputs["Height"])
    links.new(fine_bump.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = (0.22, 0.11, 0.02, 1.0)
    return mat


def material_cloth():
    name = "BL_HELMET_Dark_Crimson_Quilted_Linen"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.94
    if bsdf.inputs.get("Sheen Weight"):
        bsdf.inputs["Sheen Weight"].default_value = 0.18
    if bsdf.inputs.get("Specular IOR Level"):
        bsdf.inputs["Specular IOR Level"].default_value = 0.25

    texcoord = nodes.new("ShaderNodeTexCoord")
    weave = nodes.new("ShaderNodeTexNoise")
    weave.inputs["Scale"].default_value = 72.0
    weave.inputs["Detail"].default_value = 3.0
    weave.inputs["Roughness"].default_value = 0.82
    cloth_color = nodes.new("ShaderNodeValToRGB")
    cloth_color.color_ramp.elements[0].position = 0.22
    cloth_color.color_ramp.elements[0].color = (0.010, 0.00035, 0.0014, 1.0)
    cloth_color.color_ramp.elements[1].position = 0.78
    cloth_color.color_ramp.elements[1].color = (0.055, 0.0015, 0.0070, 1.0)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.005
    links.new(texcoord.outputs["Generated"], weave.inputs["Vector"])
    links.new(weave.outputs["Fac"], cloth_color.inputs["Fac"])
    links.new(cloth_color.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(weave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = (0.034, 0.0010, 0.0042, 1.0)
    return mat


def material_leather():
    name = "BL_HELMET_Dark_Brown_Retaining_Leather"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.025, 0.007, 0.0015, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.72
    texcoord = nodes.new("ShaderNodeTexCoord")
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 32.0
    grain.inputs["Detail"].default_value = 3.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.009
    links.new(texcoord.outputs["Generated"], grain.inputs["Vector"])
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = (0.025, 0.007, 0.0015, 1.0)
    return mat


def mesh_components(mesh):
    neighbors = [set() for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbors[a].add(b)
        neighbors[b].add(a)
    remaining = set(range(len(mesh.vertices)))
    components = []
    vertex_component = [-1] * len(mesh.vertices)
    while remaining:
        seed = remaining.pop()
        component_index = len(components)
        stack = [seed]
        component = [seed]
        vertex_component[seed] = component_index
        while stack:
            current = stack.pop()
            found = neighbors[current] & remaining
            if found:
                remaining.difference_update(found)
                for index in found:
                    vertex_component[index] = component_index
                stack.extend(found)
                component.extend(found)
        components.append(component)
    return components, vertex_component


def make_mesh_object(name, vertices, faces, material, parent=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if parent:
        obj.parent = armor_rig
        obj.matrix_parent_inverse = armor_rig.matrix_world.inverted()
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return obj


def set_rigid_head_weight(obj):
    group = obj.vertex_groups.get(HEAD_BONE) or obj.vertex_groups.new(name=HEAD_BONE)
    group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")


def add_armature_modifier(obj):
    modifier = obj.modifiers.new("Bannerlord 60-bone deformation", "ARMATURE")
    modifier.object = armor_rig
    modifier.use_deform_preserve_volume = True


def apply_modifier(obj, name):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=name)


def subset_shell(name, face_indices, offset, thickness, material, weights_mode):
    used = sorted({index for face_index in face_indices for index in source_faces[face_index]})
    remap = {old: new for new, old in enumerate(used)}
    local_inverse = armor_rig.matrix_world.inverted()
    vertices = [local_inverse @ (positions[index] + normals[index] * offset) for index in used]
    faces = [tuple(remap[index] for index in source_faces[face_index]) for face_index in face_indices]
    obj = make_mesh_object(name, vertices, faces, material)

    if weights_mode == "head":
        set_rigid_head_weight(obj)
    else:
        groups = {}
        for new_index, old_index in enumerate(used):
            for bone_name, value in source_weights[old_index].items():
                if value <= 0.0:
                    continue
                group = groups.get(bone_name)
                if group is None:
                    group = obj.vertex_groups.new(name=bone_name)
                    groups[bone_name] = group
                group.add([new_index], value, "REPLACE")

    subdivision = obj.modifiers.new("Shape smoothing", "SUBSURF")
    subdivision.subdivision_type = "CATMULL_CLARK"
    subdivision.levels = 1
    subdivision.render_levels = 1
    solidify = obj.modifiers.new("Physical thickness", "SOLIDIFY")
    solidify.thickness = thickness
    solidify.offset = 0.0
    solidify.use_even_offset = True
    bevel = obj.modifiers.new("Rolled edges", "BEVEL")
    bevel.width = min(0.012, thickness * 0.33)
    bevel.segments = 2
    return obj, len(used), len(faces)


def cubic(p0, p1, p2, p3, t):
    u = 1.0 - t
    return p0 * (u ** 3) + p1 * (3.0 * u * u * t) + p2 * (3.0 * u * t * t) + p3 * (t ** 3)


def cubic_tangent(p0, p1, p2, p3, t):
    u = 1.0 - t
    value = (p1 - p0) * (3.0 * u * u) + (p2 - p1) * (6.0 * u * t) + (p3 - p2) * (3.0 * t * t)
    return value.normalized()


def tube_along_path(name, points, tangents, radii, sides, material):
    local_inverse = armor_rig.matrix_world.inverted()
    vertices = []
    faces = []
    for center, tangent, radius in zip(points, tangents, radii):
        axis_x = Vector((1.0, 0.0, 0.0))
        axis_x -= tangent * tangent.dot(axis_x)
        if axis_x.length < 1e-5:
            axis_x = Vector((0.0, 0.0, 1.0))
            axis_x -= tangent * tangent.dot(axis_x)
        axis_x.normalize()
        axis_z = tangent.cross(axis_x).normalized()
        if axis_z.z < 0.0:
            axis_z.negate()
        for side_index in range(sides):
            angle = 2.0 * math.pi * side_index / sides
            world = center + axis_x * (math.cos(angle) * radius) + axis_z * (math.sin(angle) * radius)
            vertices.append(local_inverse @ world)
    rings = len(points)
    for ring in range(rings - 1):
        for side_index in range(sides):
            next_side = (side_index + 1) % sides
            a = ring * sides + side_index
            b = ring * sides + next_side
            c = (ring + 1) * sides + next_side
            d = (ring + 1) * sides + side_index
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple((rings - 1) * sides + index for index in range(sides)))
    obj = make_mesh_object(name, vertices, faces, material)
    set_rigid_head_weight(obj)
    bevel = obj.modifiers.new("Forged edge softness", "BEVEL")
    bevel.width = 0.006
    bevel.segments = 2
    return obj


def ellipse_tube(name, center, normal, radius_x, radius_z, tube_radius, material):
    normal = normal.normalized()
    tangent_z = Vector((0.0, 0.0, 1.0))
    tangent_z -= normal * tangent_z.dot(normal)
    tangent_z.normalize()
    tangent_x = tangent_z.cross(normal).normalized()
    if tangent_x.x < 0.0:
        tangent_x.negate()
    local_inverse = armor_rig.matrix_world.inverted()
    major_steps = 32
    minor_steps = 8
    vertices = []
    faces = []
    for major in range(major_steps):
        theta = 2.0 * math.pi * major / major_steps
        plane = tangent_x * (math.cos(theta) * radius_x) + tangent_z * (math.sin(theta) * radius_z)
        radial = (tangent_x * math.cos(theta) + tangent_z * math.sin(theta)).normalized()
        for minor in range(minor_steps):
            phi = 2.0 * math.pi * minor / minor_steps
            world = center + plane + radial * (math.cos(phi) * tube_radius) + normal * (math.sin(phi) * tube_radius)
            vertices.append(local_inverse @ world)
    for major in range(major_steps):
        next_major = (major + 1) % major_steps
        for minor in range(minor_steps):
            next_minor = (minor + 1) % minor_steps
            a = major * minor_steps + minor
            b = next_major * minor_steps + minor
            c = next_major * minor_steps + next_minor
            d = major * minor_steps + next_minor
            faces.append((a, b, c, d))
    obj = make_mesh_object(name, vertices, faces, material)
    set_rigid_head_weight(obj)
    return obj


def ellipse_cutter(name, center, normal, radius_x, radius_z, depth):
    normal = normal.normalized()
    tangent_z = Vector((0.0, 0.0, 1.0))
    tangent_z -= normal * tangent_z.dot(normal)
    tangent_z.normalize()
    tangent_x = tangent_z.cross(normal).normalized()
    if tangent_x.x < 0.0:
        tangent_x.negate()
    local_inverse = armor_rig.matrix_world.inverted()
    steps = 48
    vertices = []
    faces = []
    for axial in (-0.5, 0.5):
        ring_center = center + normal * (depth * axial)
        for index in range(steps):
            angle = 2.0 * math.pi * index / steps
            world = ring_center + tangent_x * (math.cos(angle) * radius_x) + tangent_z * (math.sin(angle) * radius_z)
            vertices.append(local_inverse @ world)
    for index in range(steps):
        next_index = (index + 1) % steps
        faces.append((index, next_index, steps + next_index, steps + index))
    faces.append(tuple(reversed(range(steps))))
    faces.append(tuple(steps + index for index in range(steps)))
    return make_mesh_object(name, vertices, faces, bronze, parent=True)


def primitive_ellipse_cutter(name, center, normal, radius_x, radius_z, depth):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64,
        radius=1.0,
        depth=depth,
        end_fill_type="NGON",
        location=center,
        rotation=normal.to_track_quat("Z", "Y").to_euler(),
    )
    obj = bpy.context.object
    obj.name = name
    link_only(obj)
    obj.scale = (radius_x, radius_z, 1.0)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def primitive_slanted_lower_cutter(name):
    # The cutting plane descends toward the front (-Y), following the lower edge
    # of the approved concept without enclosing the mouth or rear underside.
    slope = 0.36
    angle = math.atan(slope)
    plane_normal = Vector((0.0, -math.sin(angle), math.cos(angle)))
    plane_point = Vector((0.0, -2.20, 2.50))
    half_depth = 3.0
    center = plane_point - plane_normal * half_depth
    bpy.ops.mesh.primitive_cube_add(
        size=2.0,
        location=center,
        rotation=(angle, 0.0, 0.0),
    )
    obj = bpy.context.object
    obj.name = name
    link_only(obj)
    obj.scale = (5.0, 5.0, half_depth)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj, plane_point, plane_normal


def polyline_tube(name, world_points, radius, material):
    tangents = []
    for index in range(len(world_points)):
        if index == 0:
            tangent = world_points[1] - world_points[0]
        elif index == len(world_points) - 1:
            tangent = world_points[-1] - world_points[-2]
        else:
            tangent = world_points[index + 1] - world_points[index - 1]
        tangents.append(tangent.normalized())
    return tube_along_path(name, world_points, tangents, [radius] * len(world_points), 10, material)


def ribbon_along_path(name, world_points, width, thickness, material):
    """Create a broad rectangular leather strap around the underside of the jaw."""
    local_inverse = armor_rig.matrix_world.inverted()
    head_center = Vector((0.0, -1.80, 3.05))
    vertices = []
    faces = []
    for index, center in enumerate(world_points):
        if index == 0:
            tangent = world_points[1] - world_points[0]
        elif index == len(world_points) - 1:
            tangent = world_points[-1] - world_points[-2]
        else:
            tangent = world_points[index + 1] - world_points[index - 1]
        tangent.normalize()
        outward = center - head_center
        outward -= tangent * outward.dot(tangent)
        outward.normalize()
        across = tangent.cross(outward).normalized()
        for across_sign, outward_sign in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
            world = center + across * (across_sign * width * 0.5) + outward * (outward_sign * thickness * 0.5)
            vertices.append(local_inverse @ world)
    for ring in range(len(world_points) - 1):
        current = ring * 4
        following = (ring + 1) * 4
        for corner in range(4):
            next_corner = (corner + 1) % 4
            faces.append((current + corner, current + next_corner, following + next_corner, following + corner))
    faces.append((3, 2, 1, 0))
    final = (len(world_points) - 1) * 4
    faces.append((final, final + 1, final + 2, final + 3))
    obj = make_mesh_object(name, vertices, faces, material)
    set_rigid_head_weight(obj)
    bevel = obj.modifiers.new("Soft leather edges", "BEVEL")
    bevel.width = 0.008
    bevel.segments = 2
    add_armature_modifier(obj)
    return obj


removed = delete_owned_objects()
bronze = material_bronze()
cloth = material_cloth()
leather = material_leather()

idle = bpy.data.actions[IDLE_ACTION]
source_ad.action = idle
if idle.slots:
    source_ad.action_slot = idle.slots[0]
scene.frame_set(2)
bpy.context.view_layer.update()

evaluated_object = source_object.evaluated_get(bpy.context.evaluated_depsgraph_get())
evaluated_mesh = evaluated_object.to_mesh()
if len(evaluated_mesh.vertices) != len(source_object.data.vertices):
    raise RuntimeError("Elephant topology changed under evaluation; skin weights are unsafe")

positions = [source_object.matrix_world @ vertex.co for vertex in evaluated_mesh.vertices]
normal_matrix = source_object.matrix_world.to_3x3().inverted().transposed()
normals = [(normal_matrix @ vertex.normal).normalized() for vertex in evaluated_mesh.vertices]
source_faces = [tuple(poly.vertices) for poly in evaluated_mesh.polygons]
group_names = {group.index: group.name for group in source_object.vertex_groups}
source_weights = [
    {group_names[item.group]: float(item.weight) for item in vertex.groups if item.weight > 0.0}
    for vertex in source_object.data.vertices
]

components, vertex_component = mesh_components(evaluated_mesh)
component_bounds = []
for index, component in enumerate(components):
    coords = [positions[vertex] for vertex in component]
    component_bounds.append({
        "index": index,
        "count": len(component),
        "xmin": min(v.x for v in coords), "xmax": max(v.x for v in coords),
        "ymin": min(v.y for v in coords), "ymax": max(v.y for v in coords),
        "zmin": min(v.z for v in coords), "zmax": max(v.z for v in coords),
    })

head_component = next(
    item["index"] for item in component_bounds
    if 300 <= item["count"] <= 450 and item["ymin"] < -2.7 and item["zmin"] > 2.0
)
ear_left_component = next(
    item["index"] for item in component_bounds
    if 170 <= item["count"] <= 240 and item["xmin"] > 0.2 and item["zmin"] > 2.1
)
ear_right_component = next(
    item["index"] for item in component_bounds
    if 170 <= item["count"] <= 240 and item["xmax"] < -0.2 and item["zmin"] > 2.1
)

head_face_indices = [
    index for index, face in enumerate(source_faces)
    if vertex_component[face[0]] == head_component
]
head_faces = [source_faces[index] for index in head_face_indices]
head_bvh = BVHTree.FromPolygons(positions, head_faces, all_triangles=False)

eye_frames = []
for bone_name in ("RigLEye1_053", "RigREye1_066"):
    eye_bone = source_rig.matrix_world @ source_rig.pose.bones[bone_name].matrix.translation
    nearest, normal, _face_index, _distance = head_bvh.find_nearest(eye_bone)
    if nearest is None:
        raise RuntimeError(f"Could not project eye opening for {bone_name}")
    eye_frames.append((bone_name, nearest, normal.normalized()))


def face_center(face):
    return sum((positions[index] for index in face), Vector()) / len(face)


def inside_eye_opening(center):
    for _bone_name, eye_center, eye_normal in eye_frames:
        tangent_z = Vector((0.0, 0.0, 1.0))
        tangent_z -= eye_normal * tangent_z.dot(eye_normal)
        tangent_z.normalize()
        tangent_x = tangent_z.cross(eye_normal).normalized()
        delta = center - eye_center
        x = delta.dot(tangent_x) / 0.205
        z = delta.dot(tangent_z) / 0.165
        if x * x + z * z < 1.0:
            return True
    return False


helmet_faces = list(head_face_indices)

helmet, helmet_vertices, helmet_polygons = subset_shell(
    PREFIX + "Bronze_Shell", helmet_faces, 0.055, 0.045, bronze, "head"
)
helmet.modifiers["Shape smoothing"].levels = 2
helmet.modifiers["Shape smoothing"].render_levels = 2
apply_modifier(helmet, "Shape smoothing")

# The complete head island is a closed volume.  Keeping it closed makes solid
# boolean eye cuts reliable; the trunk, tusks, and ears are separate islands and
# therefore remain naturally uncovered.  Solidify is unnecessary on this volume.
helmet.modifiers.remove(helmet.modifiers["Physical thickness"])
helmet.modifiers.remove(helmet.modifiers["Rolled edges"])
bm = bmesh.new()
bm.from_mesh(helmet.data)
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
bm.to_mesh(helmet.data)
bm.free()
helmet.data.update()

for bone_name, eye_center, eye_normal in eye_frames:
    label = "L" if bone_name.startswith("RigL") else "R"
    cutter = primitive_ellipse_cutter(
        PREFIX + "TEMP_Eye_Cutter_" + label,
        eye_center + eye_normal * 0.025,
        eye_normal,
        0.170,
        0.132,
        0.80,
    )
    boolean = helmet.modifiers.new("Clean oval eye opening " + label, "BOOLEAN")
    boolean.operation = "DIFFERENCE"
    boolean.solver = "EXACT"
    boolean.object = cutter
    apply_modifier(helmet, boolean.name)
    cutter_data = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if cutter_data.users == 0:
        bpy.data.meshes.remove(cutter_data)

# Open the lower mask so the elephant can move its mouth and so the helmet can
# actually be put on.  Remove faces below a sloping plane, then project the new
# boundary onto that exact plane for a smooth, intentional lower edge.
cut_slope = 0.36
cut_angle = math.atan(cut_slope)
cut_plane_normal = Vector((0.0, -math.sin(cut_angle), math.cos(cut_angle)))
cut_plane_point = Vector((0.0, -2.20, 2.50))
bm = bmesh.new()
bm.from_mesh(helmet.data)
lower_faces = []
for face in bm.faces:
    center = helmet.matrix_world @ face.calc_center_median()
    if (center - cut_plane_point).dot(cut_plane_normal) < 0.0:
        lower_faces.append(face)
bmesh.ops.delete(bm, geom=lower_faces, context="FACES")
bm.verts.ensure_lookup_table()
world_inverse = helmet.matrix_world.inverted()
for vertex in bm.verts:
    if not any(len(edge.link_faces) == 1 for edge in vertex.link_edges):
        continue
    world = helmet.matrix_world @ vertex.co
    distance = (world - cut_plane_point).dot(cut_plane_normal)
    if world.z < 2.92 and abs(distance) < 0.28:
        vertex.co = world_inverse @ (world - cut_plane_normal * distance)
bm.normal_update()
bm.to_mesh(helmet.data)
bm.free()
helmet.data.update()

edge_bevel = helmet.modifiers.new("Rolled exposed edges", "BEVEL")
edge_bevel.width = 0.009
edge_bevel.segments = 2
apply_modifier(helmet, edge_bevel.name)

bronze_parts = [helmet]

# Long mirrored upper horns.  Their axes follow the tusks forward (-Y) but rise at the tips.
head_points = [positions[index] for index in components[head_component]]
center_x = (min(point.x for point in head_points) + max(point.x for point in head_points)) * 0.5
for side, label in ((1.0, "L"), (-1.0, "R")):
    origin = Vector((center_x + side * 0.40, -3.8, 3.55))
    hit, normal, _face_index, _distance = head_bvh.ray_cast(origin, Vector((0.0, 1.0, 0.0)), 3.0)
    if hit is None:
        raise RuntimeError(f"Could not project {label} horn root")
    if normal.y > 0.0:
        normal.negate()
    p0 = hit + normal * 0.015
    p1 = p0 + Vector((side * 0.025, -0.38, 0.08))
    p2 = p0 + Vector((side * 0.055, -0.92, 0.30))
    p3 = p0 + Vector((side * 0.080, -1.52, 0.58))
    steps = 25
    points = [cubic(p0, p1, p2, p3, index / (steps - 1)) for index in range(steps)]
    tangents = [cubic_tangent(p0, p1, p2, p3, index / (steps - 1)) for index in range(steps)]
    radii = [0.140 * ((1.0 - index / (steps - 1)) ** 0.82) + 0.004 for index in range(steps)]
    bronze_parts.append(tube_along_path(PREFIX + "Horn_" + label, points, tangents, radii, 16, bronze))

# Join every bronze component into one skinned equipment object.  The intersections
# are buried within the shell so the final silhouette reads as a single casting.
bpy.ops.object.select_all(action="DESELECT")
for obj in bronze_parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active = helmet
bpy.ops.object.join()
helmet.name = PREFIX + "Bronze_OnePiece"
helmet.data.name = helmet.name
set_rigid_head_weight(helmet)
add_armature_modifier(helmet)

# A broad leather band takes over the retaining job from the removed lower metal.
# Its ends disappear beneath the two side plates and it passes under the jaw.
strap_points = []
for index in range(25):
    t = index / 24.0
    x = center_x + 0.54 * math.cos(math.pi * t)
    y = -2.02 - 0.18 * math.sin(math.pi * t)
    z = 2.62 - 0.39 * math.sin(math.pi * t)
    strap_points.append(Vector((x, y, z)))
strap = ribbon_along_path(PREFIX + "Leather_Retaining_Strap", strap_points, 0.17, 0.026, leather)

ear_reports = {}
ear_objects = []
for component_index, label in ((ear_left_component, "L"), (ear_right_component, "R")):
    face_indices = [
        index for index, face in enumerate(source_faces)
        if vertex_component[face[0]] == component_index
    ]
    ear, vertex_count, polygon_count = subset_shell(
        PREFIX + "Quilted_Ear_" + label,
        face_indices,
        0.038,
        0.026,
        cloth,
        "source",
    )
    add_armature_modifier(ear)
    ear_reports[label] = {"vertices": vertex_count, "faces": polygon_count}
    ear_objects.append(ear)

evaluated_object.to_mesh_clear()

# Verification relevant to later Bannerlord export.  No export occurs here.
bone_names = [bone.name for bone in armor_rig.data.bones]
mesh_objects = [helmet, strap] + ear_objects
verification = {}
for obj in mesh_objects:
    known_groups = all(group.name in bone_names for group in obj.vertex_groups)
    unweighted = 0
    max_influences = 0
    for vertex in obj.data.vertices:
        influences = sum(1 for item in vertex.groups if item.weight > 1e-6)
        max_influences = max(max_influences, influences)
        if influences == 0:
            unweighted += 1
    verification[obj.name] = {
        "vertices": len(obj.data.vertices),
        "faces": len(obj.data.polygons),
        "known_groups": known_groups,
        "unweighted": unweighted,
        "max_influences": max_influences,
        "armature": next((m.object.name for m in obj.modifiers if m.type == "ARMATURE"), None),
    }

source_ad.action = old_action
if old_action and old_slot:
    source_ad.action_slot = old_slot
scene.frame_set(old_frame)
bpy.context.view_layer.update()

bpy.ops.object.select_all(action="DESELECT")
for object_name in old_selected_names:
    obj = bpy.data.objects.get(object_name)
    if obj:
        obj.select_set(True)
if old_active_name and bpy.data.objects.get(old_active_name):
    bpy.context.view_layer.objects.active = bpy.data.objects[old_active_name]

result = {
    "ok": True,
    "removed_previous": removed,
    "helmet_source": {"vertices": helmet_vertices, "faces": helmet_polygons},
    "ears": ear_reports,
    "verification": verification,
    "rig_bones": len(bone_names),
    "original_howdah_untouched": bpy.data.objects.get("HOWDAH_mesh") is not None,
    "saved_or_exported": False,
}
