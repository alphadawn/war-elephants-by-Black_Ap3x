"""Render a temporary close review of the live approved helmet build.

Only a PNG is written.  Camera, lights, action, frame, render settings, world,
and visibility are restored; the Blender scene is not saved.
"""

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
OUT = ROOT + "/art/elephant_helmet_blender_preview.png"
PREFIX = "BANNERLORD_HELMET_"

scene = bpy.context.scene
source_rig = bpy.data.objects["__CLEAN60_Rig"]
source_mesh = bpy.data.objects["__CLEAN60_Mesh"]
animation_data = source_rig.animation_data
world = scene.world or bpy.data.worlds.new("Helmet Review World")
scene.world = world

background = world.node_tree.nodes.get("Background") if world.use_nodes else None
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
    "world_use_nodes": world.use_nodes,
    "world_color": tuple(world.color),
    "background_color": tuple(background.inputs["Color"].default_value) if background else None,
    "background_strength": background.inputs["Strength"].default_value if background else None,
}

temp_collection = bpy.data.collections.new("TEMP_HELMET_REVIEW")
scene.collection.children.link(temp_collection)
temporary = []


def add_area(name, location, target, energy, size, color):
    data = bpy.data.lights.new(name + "_DATA", "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()
    temp_collection.objects.link(obj)
    temporary.append(obj)
    return obj


try:
    idle = bpy.data.actions["Clean60_Idle_FIX"]
    animation_data.action = idle
    if idle.slots:
        animation_data.action_slot = idle.slots[0]
    scene.frame_set(2)
    bpy.context.view_layer.update()

    allowed = {source_mesh.name}
    allowed.update(obj.name for obj in scene.objects if obj.name.startswith(PREFIX) and obj.type == "MESH")
    for obj in scene.objects:
        obj.hide_render = obj.name not in allowed

    target = Vector((0.0, -2.05, 2.85))
    camera_data = bpy.data.cameras.new("TEMP_HELMET_CAMERA_DATA")
    camera = bpy.data.objects.new("TEMP_HELMET_CAMERA", camera_data)
    camera.location = (5.4, -8.2, 5.2)
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 62
    camera.data.sensor_width = 36
    temp_collection.objects.link(camera)
    temporary.append(camera)
    scene.camera = camera

    add_area("TEMP_HELMET_KEY", (4.2, -5.2, 7.0), target, 900.0, 4.5, (1.0, 0.95, 0.90))
    add_area("TEMP_HELMET_FILL", (-4.5, -4.2, 4.8), target, 560.0, 4.0, (0.62, 0.72, 1.0))
    add_area("TEMP_HELMET_RIM", (2.0, 1.0, 6.2), target, 720.0, 3.5, (1.0, 0.80, 0.62))
    for obj in temporary:
        obj.hide_render = False

    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.009, 0.012, 0.018, 1.0)
    background.inputs["Strength"].default_value = 0.16

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = OUT
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    result = {
        "ok": True,
        "path": OUT,
        "pose": "Clean60_Idle_FIX frame 2",
        "shown": sorted(allowed),
    }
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
    world.use_nodes = old["world_use_nodes"]
    world.color = old["world_color"]
    if old["world_use_nodes"]:
        background = world.node_tree.nodes.get("Background")
        if background and old["background_color"] is not None:
            background.inputs["Color"].default_value = old["background_color"]
            background.inputs["Strength"].default_value = old["background_strength"]
    for obj in temporary:
        if obj.name in bpy.data.objects:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data and data.users == 0:
                if isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
    bpy.data.collections.remove(temp_collection)
