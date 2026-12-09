"""List source action clips as Blender imports them from the supplied FBX."""

import bpy
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, "art", "elephant_glb", "Elephant.fbx"),
                         use_anim=True)
for action in bpy.data.actions:
    print(action.name, int(action.frame_range[0]), int(action.frame_range[1]),
          "slots", len(action.slots))
