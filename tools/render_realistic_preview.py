"""Render a quick material preview of the Blender-retargeted elephant."""

import bpy
import os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "art", "war_elephant_realistic.blend")
OUT = os.path.join(ROOT, "art", "war_elephant_realistic_preview.png")

bpy.ops.wm.open_mainfile(filepath=BLEND)
mesh = bpy.data.objects["war_elephant_realistic"]
points = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
lo = Vector((min(p[i] for p in points) for i in range(3)))
hi = Vector((max(p[i] for p in points) for i in range(3)))
centre = (lo + hi) * 0.5
span = hi - lo

def track(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()

camera_data = bpy.data.cameras.new("preview_camera")
camera = bpy.data.objects.new("preview_camera", camera_data)
bpy.context.collection.objects.link(camera)
camera.location = centre + Vector((span.x * 3.0, -span.y * 0.05, span.z * 0.20))
track(camera, centre + Vector((0, 0, -span.z * 0.05)))
camera.data.type = "ORTHO"
camera.data.ortho_scale = max(span.y, span.z) * 1.22
camera.data.clip_start = 0.00001
camera.data.clip_end = 100.0
bpy.context.scene.camera = camera

for location, energy, size in [
        (centre + Vector((span.x * 2, -span.y, span.z * 2)), 2.0, span.y),
        (centre + Vector((-span.x * 2, span.y, span.z)), 0.8, span.y)]:
    data = bpy.data.lights.new("preview_light", "AREA")
    data.energy, data.shape, data.size = energy, "DISK", size
    light = bpy.data.objects.new("preview_light", data)
    light.location = location
    track(light, centre)
    bpy.context.collection.objects.link(light)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1000
scene.render.resolution_y = 700
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = OUT
scene.world.color = (0.045, 0.050, 0.060)
print("bounds", tuple(round(v, 6) for v in lo), tuple(round(v, 6) for v in hi))
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
