"""Render the fitted armor in the compiled idle pose, then restore the scene.

This is a review render only. Temporary camera, lights and floor are deleted.
The user's action, frame, camera, render settings and object visibility are restored.
"""

from __future__ import annotations

import bpy
from mathutils import Vector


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
OUT = ROOT + "/art/bannerlord_fitted_armor_preview.png"
ARMOR_COLLECTION = "BANNERLORD_FITTED_ARMOR"

scene = bpy.context.scene
armor_collection = bpy.data.collections[ARMOR_COLLECTION]
elephant_rig = bpy.data.objects["__CLEAN60_Rig"]
elephant_mesh = bpy.data.objects["__CLEAN60_Mesh"]
animation_data = elephant_rig.animation_data

old = {
    "camera": scene.camera,
    "engine": scene.render.engine,
    "path": scene.render.filepath,
    "resolution": (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage),
    "film_transparent": scene.render.film_transparent,
    "frame": scene.frame_current,
    "action": animation_data.action,
    "slot": animation_data.action_slot if animation_data.action else None,
    "hide_render": {obj.name: obj.hide_render for obj in scene.objects},
}

world = scene.world
if world is None:
    world = bpy.data.worlds.new("Armor Review World")
    scene.world = world
old_world_color = tuple(world.color)
old_world_nodes = world.use_nodes

temp_collection = bpy.data.collections.new("TEMP_ARMOR_REVIEW")
scene.collection.children.link(temp_collection)
temporary = []


def add_area(name, location, energy, size, color):
    data = bpy.data.lights.new(name + "_DATA", "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    obj.rotation_euler = ((Vector((0.0, 0.0, 2.0)) - obj.location).to_track_quat("-Z", "Y").to_euler())
    temp_collection.objects.link(obj)
    temporary.append(obj)
    return obj


try:
    # Render the compiled rest used by the howdah skin bind.
    idle = bpy.data.actions["Clean60_Idle_FIX"]
    animation_data.action = idle
    if idle.slots:
        animation_data.action_slot = idle.slots[0]
    scene.frame_set(2)

    allowed = {elephant_mesh.name}
    allowed.update(obj.name for obj in armor_collection.objects if obj.type == "MESH")
    for obj in scene.objects:
        obj.hide_render = obj.name not in allowed

    camera_data = bpy.data.cameras.new("TEMP_ARMOR_CAMERA_DATA")
    camera = bpy.data.objects.new("TEMP_ARMOR_CAMERA", camera_data)
    temp_collection.objects.link(camera)
    temporary.append(camera)
    camera.location = (8.8, -12.4, 6.1)
    target = Vector((0.0, -0.25, 2.55))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 58
    scene.camera = camera

    add_area("TEMP_ARMOR_KEY", (4.8, -5.8, 8.5), 1050.0, 5.0, (1.0, 0.78, 0.60))
    add_area("TEMP_ARMOR_FILL", (-5.5, -3.5, 5.2), 780.0, 4.0, (0.56, 0.68, 1.0))
    add_area("TEMP_ARMOR_RIM", (1.0, 6.0, 7.0), 1100.0, 4.0, (1.0, 0.55, 0.30))
    for obj in temporary:
        obj.hide_render = False

    # A neutral temporary floor gives contact and scale without touching the model.
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 0.0, -0.015))
    floor = bpy.context.object
    for owner in list(floor.users_collection):
        owner.objects.unlink(floor)
    temp_collection.objects.link(floor)
    temporary.append(floor)
    floor_mat = bpy.data.materials.new("TEMP_ARMOR_FLOOR_MAT")
    floor_mat.diffuse_color = (0.035, 0.04, 0.045, 1.0)
    floor.data.materials.append(floor_mat)

    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.012, 0.015, 0.02, 1.0)
        background.inputs["Strength"].default_value = 0.22

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = OUT
    scene.render.image_settings.color_mode = "RGBA"
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    result = {"ok": True, "path": OUT, "pose": "Clean60_Idle_FIX frame 2"}
finally:
    for name, hidden in old["hide_render"].items():
        obj = bpy.data.objects.get(name)
        if obj:
            obj.hide_render = hidden
    scene.camera = old["camera"]
    scene.render.engine = old["engine"]
    scene.render.filepath = old["path"]
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = old["resolution"]
    scene.render.film_transparent = old["film_transparent"]
    animation_data.action = old["action"]
    if old["action"] and old["slot"]:
        animation_data.action_slot = old["slot"]
    scene.frame_set(old["frame"])
    world.color = old_world_color
    world.use_nodes = old_world_nodes
    for obj in temporary:
        if obj.name in bpy.data.objects:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
    if floor_mat.users == 0:
        bpy.data.materials.remove(floor_mat)
    bpy.data.collections.remove(temp_collection)
