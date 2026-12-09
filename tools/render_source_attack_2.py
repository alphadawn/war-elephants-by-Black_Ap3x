"""Render the source Attack_2 mid-pose for retarget reference."""

import bpy
import os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SOURCE = os.path.join(ROOT, "art", "elephant_glb", "Elephant.fbx")
OUT = os.path.join(ROOT, "art", "animations", "source_attack_2_midpose.png")
bpy.ops.import_scene.fbx(filepath=SOURCE, use_anim=True)
mesh = max((o for o in bpy.context.scene.objects if o.type == "MESH"),
           key=lambda o: len(o.data.vertices))
armature = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
action = next(a for a in bpy.data.actions if a.name.endswith("Attack_2"))
armature.animation_data_create()
armature.animation_data.action = action
bpy.context.scene.frame_set(28)

points = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
lo = Vector((min(p[i] for p in points) for i in range(3)))
hi = Vector((max(p[i] for p in points) for i in range(3)))
centre, span = (lo + hi) * 0.5, hi - lo

def track(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()

cam_data = bpy.data.cameras.new("source_attack_camera")
cam = bpy.data.objects.new("source_attack_camera", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = centre + Vector((span.x * 3, -span.y * .05, span.z * .2))
track(cam, centre)
cam.data.type, cam.data.ortho_scale, cam.data.clip_start = "ORTHO", max(span.y, span.z) * 1.22, 1e-6
bpy.context.scene.camera = cam
for location, energy in ((centre + Vector((span.x * 2, -span.y, span.z * 2)), 2.0),
                         (centre + Vector((-span.x * 2, span.y, span.z)), 0.8)):
    data = bpy.data.lights.new("source_attack_light", "AREA")
    data.energy, data.shape, data.size = energy, "DISK", span.y
    light = bpy.data.objects.new("source_attack_light", data)
    light.location = location
    track(light, centre)
    bpy.context.collection.objects.link(light)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1000, 700, 100
scene.render.image_settings.file_format, scene.render.filepath = "PNG", OUT
scene.world.color = (0.045, 0.050, 0.060)
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
