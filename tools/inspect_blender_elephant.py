"""Print Blender's evaluated view of the supplied source and target FBX files."""

import bpy
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def describe(label):
    print("--", label)
    for obj in bpy.context.scene.objects:
        if obj.type not in {"MESH", "ARMATURE"}:
            continue
        dims = tuple(round(v, 4) for v in obj.dimensions)
        print(obj.type, obj.name, "dims", dims,
              "verts", len(obj.data.vertices) if obj.type == "MESH" else "",
              "bones", len(obj.data.bones) if obj.type == "ARMATURE" else "")


bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, "art", "elephant_glb", "Elephant.fbx"))
describe("source")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, "art", "war_elephant_binary.fbx"))
describe("target")
