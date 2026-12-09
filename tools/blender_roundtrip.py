"""Round-trip the generated ASCII FBX through Blender into binary FBX.

Run headless (no UI) with the Blender already installed on this machine:

    & "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" `
        --background --python tools\blender_roundtrip.py

Writes art/war_elephant_binary.fbx and art/elephant_howdah_binary.fbx using
EXACTLY the export settings you should use after editing in Blender (see
EXPORT_SETTINGS below - they are the whole recipe).
"""

import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(HERE), "art")

# The recipe. Everything not listed here stays at Blender's defaults.
EXPORT_SETTINGS = dict(
    object_types={'ARMATURE', 'MESH'},   # no empties/cameras/lights
    use_mesh_modifiers=True,             # apply modifiers, but NOT the armature
    add_leaf_bones=False,                # no invented _end bones
    bake_anim=False,                     # no animation data
    path_mode='RELATIVE',                # texture stays a relative reference
    mesh_smooth_type='FACE',             # re-export the mesh's own smooth flags
)

JOBS = (
    ("war_elephant_binary.fbx", "war_elephant_roundtrip.fbx"),
    ("elephant_howdah_binary.fbx", "elephant_howdah_roundtrip.fbx"),
)


def main():
    for src, dst in JOBS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ART, src))
        # The importer reads our ByPolygonVertex normals into corner normals
        # but leaves every face flagged flat. FACE-mode export re-derives the
        # FBX normals from those flags, so restore smooth shading first or the
        # elephant comes back faceted.
        for o in bpy.data.objects:
            if o.type == 'MESH':
                o.data.polygons.foreach_set(
                    'use_smooth', [True] * len(o.data.polygons))
        meshes = [o for o in bpy.data.objects if o.type == 'MESH']
        arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        bones = sum(len(a.data.bones) for a in arms)
        vgroups = sum(len(m.vertex_groups) for m in meshes)
        print(f"{src}: imported {len(meshes)} mesh(es), {len(arms)} armature(s), "
              f"{bones} bones, {vgroups} vertex groups")
        bpy.ops.export_scene.fbx(filepath=os.path.join(ART, dst),
                                 **EXPORT_SETTINGS)
        print(f"wrote {dst}")


if __name__ == "__main__":
    main()
