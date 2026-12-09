"""Render checkpoint contact sheets for the two realism-test turn actions."""

import os

import bpy
from mathutils import Vector


RIG_NAME = "__CLEAN60_Rig"
MESH_NAME = "__CLEAN60_Mesh"
# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
OUTPUT = ROOT + "/art/turn_review_original"
ACTIONS = (
    "Clean60_TurnLeft",
    "Clean60_TurnRight",
)
FRAMES = (0, 15, 30, 45, 60)


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def main():
    os.makedirs(OUTPUT, exist_ok=True)
    scene = bpy.context.scene
    rig = bpy.data.objects[RIG_NAME]
    mesh = bpy.data.objects[MESH_NAME]

    old = {
        "action": rig.animation_data.action if rig.animation_data else None,
        "slot": getattr(rig.animation_data, "action_slot", None) if rig.animation_data else None,
        "frame": scene.frame_current,
        "engine": scene.render.engine,
        "resolution_x": scene.render.resolution_x,
        "resolution_y": scene.render.resolution_y,
        "resolution_percentage": scene.render.resolution_percentage,
        "filepath": scene.render.filepath,
        "film": scene.render.film_transparent,
        "camera": scene.camera,
    }

    created = []
    try:
        camera_data = bpy.data.cameras.new("__TURN_REVIEW_CAMERA_DATA")
        camera = bpy.data.objects.new("__TURN_REVIEW_CAMERA", camera_data)
        scene.collection.objects.link(camera)
        created.append(camera)
        camera.location = (8.5, -10.5, 6.0)
        camera.data.lens = 58.0
        point_at(camera, (0.0, 0.0, 1.8))
        scene.camera = camera

        plane = bpy.data.meshes.new("__TURN_REVIEW_GROUND_MESH")
        plane_obj = bpy.data.objects.new("__TURN_REVIEW_GROUND", plane)
        scene.collection.objects.link(plane_obj)
        created.append(plane_obj)
        verts = [(-7, -7, 0), (7, -7, 0), (7, 7, 0), (-7, 7, 0)]
        plane.from_pydata(verts, [], [(0, 1, 2, 3)])

        for name, location, energy, size in (
            ("KEY", (4.0, -5.0, 8.0), 1300.0, 5.0),
            ("FILL", (-5.0, -2.0, 5.0), 800.0, 4.0),
        ):
            data = bpy.data.lights.new(f"__TURN_REVIEW_{name}_DATA", "AREA")
            data.energy = energy
            data.shape = "DISK"
            data.size = size
            light = bpy.data.objects.new(f"__TURN_REVIEW_{name}", data)
            light.location = location
            point_at(light, (0.0, 0.0, 1.5))
            scene.collection.objects.link(light)
            created.append(light)

        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = 720
        scene.render.resolution_y = 540
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.film_transparent = False
        scene.world.color = (0.045, 0.045, 0.045)

        rig.hide_render = False
        mesh.hide_render = False
        for action_name in ACTIONS:
            action = bpy.data.actions[action_name]
            ad = rig.animation_data_create()
            ad.action = action
            if action.slots:
                ad.action_slot = action.slots[0]
            for frame in FRAMES:
                scene.frame_set(frame)
                scene.render.filepath = os.path.join(OUTPUT, f"{action_name}_f{frame:02d}.png")
                bpy.ops.render.render(write_still=True)
    finally:
        if old["action"] is not None:
            rig.animation_data.action = old["action"]
            if old["slot"] is not None:
                try:
                    rig.animation_data.action_slot = old["slot"]
                except RuntimeError:
                    pass
        scene.frame_set(old["frame"])
        scene.render.engine = old["engine"]
        scene.render.resolution_x = old["resolution_x"]
        scene.render.resolution_y = old["resolution_y"]
        scene.render.resolution_percentage = old["resolution_percentage"]
        scene.render.filepath = old["filepath"]
        scene.render.film_transparent = old["film"]
        scene.camera = old["camera"]
        for obj in created:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
                elif isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)

    global result
    result = {
        "status": "rendered",
        "directory": OUTPUT,
        "files": [
            os.path.join(OUTPUT, f"{action}_f{frame:02d}.png")
            for action in ACTIONS
            for frame in FRAMES
        ],
    }


main()
