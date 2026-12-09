"""Render the middle pose of the retargeted Attack_2 clip on the realistic mesh."""

import bpy
import os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REAL_BLEND = os.path.join(ROOT, "art", "war_elephant_realistic.blend")
ANIM_BLEND = os.path.join(ROOT, "art", "animations", "war_elephant_rear_attack_2.blend")
OUT = os.path.join(ROOT, "art", "animations", "war_elephant_rear_attack_2_midpose.png")

bpy.ops.wm.open_mainfile(filepath=REAL_BLEND)
with bpy.data.libraries.load(ANIM_BLEND, link=False) as (from_data, to_data):
    to_data.actions = [name for name in from_data.actions
                       if name == "war_elephant_rear_attack_2"]
action = next(a for a in bpy.data.actions if a.name == "war_elephant_rear_attack_2")
mesh = bpy.data.objects["war_elephant_realistic"]
armature = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
armature.animation_data_create()
armature.animation_data.action = action
bpy.context.scene.frame_set(28)

points = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
lo = Vector((min(p[i] for p in points) for i in range(3)))
hi = Vector((max(p[i] for p in points) for i in range(3)))
centre, span = (lo + hi) * 0.5, hi - lo

def track(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()

cam_data = bpy.data.cameras.new("attack_preview_camera")
cam = bpy.data.objects.new("attack_preview_camera", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = centre + Vector((span.x * 3.0, -span.y * 0.05, span.z * 0.20))
track(cam, centre)
cam.data.type, cam.data.ortho_scale = "ORTHO", max(span.y, span.z) * 1.22
cam.data.clip_start = 0.00001
bpy.context.scene.camera = cam
for location, energy in ((centre + Vector((span.x * 2, -span.y, span.z * 2)), 2.0),
                         (centre + Vector((-span.x * 2, span.y, span.z)), 0.8)):
    data = bpy.data.lights.new("attack_preview_light", "AREA")
    data.energy, data.shape, data.size = energy, "DISK", span.y
    light = bpy.data.objects.new("attack_preview_light", data)
    light.location = location
    track(light, centre)
    bpy.context.collection.objects.link(light)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1000, 700
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = OUT
scene.world.color = (0.045, 0.050, 0.060)
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
