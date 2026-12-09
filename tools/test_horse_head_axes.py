"""Render small local horse-head rotations to identify its useful pitch axis."""

import bpy
import os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "art", "war_elephant_realistic.blend"))
mesh = bpy.data.objects["war_elephant_realistic"]
armature = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
bone = next(pb for pb in armature.pose.bones if pb.name.startswith("horse_head_") and "nub" not in pb.name)
points = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
lo = Vector((min(p[i] for p in points) for i in range(3)))
hi = Vector((max(p[i] for p in points) for i in range(3)))
centre, span = (lo + hi) * 0.5, hi - lo

def track(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()

cam_data = bpy.data.cameras.new("axis_camera")
cam = bpy.data.objects.new("axis_camera", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = centre + Vector((span.x * 3.0, -span.y * 0.05, span.z * 0.20))
track(cam, centre)
cam.data.type, cam.data.ortho_scale, cam.data.clip_start = "ORTHO", max(span.y, span.z) * 1.22, 1e-5
bpy.context.scene.camera = cam
for loc, energy in ((centre + Vector((span.x * 2, -span.y, span.z * 2)), 2.0),
                    (centre + Vector((-span.x * 2, span.y, span.z)), .8)):
    data = bpy.data.lights.new("axis_light", "AREA"); data.energy, data.size = energy, span.y
    light = bpy.data.objects.new("axis_light", data); light.location = loc; track(light, centre)
    bpy.context.collection.objects.link(light)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 700, 500, 100
scene.render.image_settings.file_format = "PNG"
scene.world.color = (.045, .050, .060)
for axis in range(3):
    bone.rotation_mode = "XYZ"
    bone.rotation_euler = (0, 0, 0)
    bone.rotation_euler[axis] = 0.25
    scene.render.filepath = os.path.join(ROOT, "art", "animations", f"head_axis_{axis}.png")
    bpy.ops.render.render(write_still=True)
