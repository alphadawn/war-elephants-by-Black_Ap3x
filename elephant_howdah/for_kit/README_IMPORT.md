# Howdah — Modding Kit import (2026-09-12)

`er_elephant_howdah_1a.fbx` is the howdah from `../er_elephant_howda_1a.fbx`, re-exported by
`tools/elephant_export_howdah.py` from the live Blender. The original file is untouched.

**IMPORTED AND CONFIRMED IN GAME, 2026-09-12**, with exactly the steps below. What the Kit
wrote, read back from disk:

```text
Modules/WarElephants/Assets/elephant_howdah/
  er_elephant_howdah_1a_geo.tpac   mesh + skeleton 'elephant_skeleton_notused_howdah'
  er_howdah_1a_mtl.tpac            flags: skinning bumpmap use_specular no_alpha_blend
  er_howdah_carpet_1a_mtl.tpac            do_not_use_vertex_color_as_occlusion (both)
  er_howdah_{1a,carpet_1a}_{d,n,s}_tex.tpac
```

The elephant's own skeleton was not touched: preflight 7 still reads `Usage 'horse'` in
`war_elephant_body_geo.tpac`, and 7c passes for both items.

## What changed from the original

| | original | this file |
| --- | --- | --- |
| carpet vertices with no bone weights | 25 (spikes up to 18x in walk) | 0 |
| vertices with more than 4 weights | 40 (5th weight at most 0.039) | 0 |
| armature name | `elephant_skeleton.001` — the elephant's own | `elephant_skeleton_notused_howdah` |

The armature rename matters. Imported as `elephant_skeleton.001`, the Kit would register a
second skeleton under the name the elephant and every clip bind to. Native does this job with
throwaway names: `skeletons.tpac` holds `horse_skeleton_notused` and `camel_skeleton_notused`,
left by TaleWorlds' own saddle and harness imports.

## Verified before writing

- 60 bones, same names and order as `war_elephant_body.fbx`
- every bone's Lcl equal to the elephant's (6.5e-05) — it sits on the compiled skeleton
- skin bind equal to the elephant's for every bone (0.002 in file units)
- mesh does not move at rest (5e-07 m): bind = rest = geometry
- 1630 vertices, all weighted, at most 4 influences, weights sum to 1
- mesh object `er_elephant_howdah_1a` (what `elephants.xml` asks for)
- materials `er_howdah_1a` (wood tower) and `er_howdah_carpet_1a` (carpet)

## Textures (in `../`)

| material | diffuse | normal | specular |
| --- | --- | --- | --- |
| `er_howdah_1a` | `er_howdah_1a_d.png` | `er_howdah_1a_n.png` | `er_howdah_1a_s.png` |
| `er_howdah_carpet_1a` | `er_howdah_carpet_1a_d.png` | `er_howdah_carpet_1a_n.png` | `er_howdah_carpet_1a_s.png` |

All 2048x2048. The diffuse alpha is fully opaque, so no alpha test or blend is needed.

## Kit import settings for the mesh

Same as the elephant's body mesh:

```text
Convert to unit            m      (NOT cm - cm makes it 100x too big)
Convert to Z-up            ON     (the file is Y-up, like war_elephant_body.fbx)
Import meshes              ON
Import skeletons           ON     (registers the throwaway elephant_skeleton_notused_howdah)
Import skeletal animations OFF
Import morph animations    OFF
Import physics shapes      OFF
Recompute tangents         ON
```

Import from THIS folder. The "Unused Meshes" panel after an import is normal — never click
**Apply Ignores**, it crashes the Kit.

## Materials — the part that bit us before

Each material must have **Vertex Layout -> Skinning** ticked, then **Compile Shader**, then
**Save**. Without it the mesh never deforms and a skinned mesh handed to a non-skinned shader
crashed the game (see ELEPHANT_HANDOFF.md, "Material had Skinning disabled"). Copy the rest of
the settings from `africanelephant_main_material_002`: the same shader, and the flags
`skinning`, `bumpmap`, `use_specular`, `no_alpha_blend`,
`do_not_use_vertex_color_as_occlusion`.

## After the Kit

`python tools/preflight.py` — it refuses to pass until the mesh and both materials (with
skinning) are in the module's Assets, and it re-checks the elephant's skeleton `Usage`.

In game (cheat mode is on in engine_config.txt): open the console with Alt + ~ and run

    campaign.add_item_to_player_party war_elephant_howdah

then put it in the harness slot with the elephant in the mount slot.

**Don't put it on a horse.** Horses share the elephant's `family_type` 1, so the inventory
allows it, but the howdah is skinned to the elephant's 60 bones.
