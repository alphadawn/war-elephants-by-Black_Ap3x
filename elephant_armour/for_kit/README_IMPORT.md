# Lamellar elephant armour — Modding Kit import (2026-09-14)

`we_elephant_armour_1a.fbx` is the full armour set built in the live Blender
(`art/elephant_glb/war_elephant_RIDER_CANON.blend`, collection `BANNERLORD_ARMOR_GAMEREADY`),
exported and verified by `tools/armor/7_export_armour.py`. **Not yet imported or tested in game.**

What it is: bronze helmet with horns and a leather chin strap with a bronze buckle, quilted ear
guards, a bronze lamellar coat over quilted walnut padding (sides, back, chest curtain, rump), and
lamellar leg sleeves (front legs to the ankle, a smaller band on the hind legs). No howdah tower.

## Verified before writing

- 60 bones, same names and order as `war_elephant_body.fbx`; every bone's Lcl equal (6.5e-05)
- skin bind equal to the elephant's for every bone (0.0023 in file units)
- mesh does not move at rest (7e-07 m)
- 21,079 vertices, 25,808 triangles, all weighted, at most 4 influences, weights sum to 1
  (108 vertices trimmed from 5+ to 4; the largest weight dropped was 0.022)
- a seat opening over the neck (no plates, a thin quilted pad) so the SHARED rider clips fit; see
  ELEPHANT_HANDOFF.md, "The seat pad"
- armature `elephant_skeleton_notused_armour` (never the elephant's own name)
- mesh object `we_elephant_armour_1a` (what `elephants.xml` asks for)
- materials `we_armour_metal` (helmet, fittings, lamellae) and `we_armour_cloth` (padding, ear guards, strap)

## Textures (this folder)

| material | diffuse | normal | specular |
| --- | --- | --- | --- |
| `we_armour_metal` | `we_armour_metal_d.png` (4096) | `we_armour_metal_n.png` (4096) | `we_armour_metal_s.png` (2048) |
| `we_armour_cloth` | `we_armour_cloth_d.png` (4096) | `we_armour_cloth_n.png` (4096) | `we_armour_cloth_s.png` (2048) |

Baked in Blender from the procedural materials. Diffuse is fully opaque (no alpha test or blend).

- `_s` channels: **R = metalness, G = gloss, B = occlusion (1)**. This layout is read off the
  working howdah and elephant `_s` maps (red empty on non-metal, blue darkest in crevices); it is
  not documented anywhere in this project. If the bronze looks dull or plastic in game, that
  guess is the first thing to check.
- `_n` is Blender's tangent-space normal map (green = +Y, "OpenGL"). If the hammered dents on the
  plates look raised instead of dented in game, the green channel needs flipping — tell Claude and
  it re-exports the map flipped.

## Kit import settings for the mesh

Same as the elephant's body mesh and the howdah:

```text
Convert to unit            m      (NOT cm - cm makes it 100x too big)
Convert to Z-up            ON     (the file is Y-up)
Import meshes              ON
Import skeletons           ON     (registers the throwaway elephant_skeleton_notused_armour)
Import skeletal animations OFF
Import morph animations    OFF
Import physics shapes      OFF
Recompute tangents         ON
```

Import from THIS folder. The "Unused Meshes" panel after an import is normal — never click
**Apply Ignores**, it crashes the Kit.

## Materials — the part that bit us before

Import the six PNGs as textures. For **each** of `we_armour_metal` and `we_armour_cloth`:
tick **Vertex Layout -> Skinning**, then **Compile Shader**, then **Save**. Without it the mesh
never deforms, and a skinned mesh on a non-skinned material crashed the game before. Copy the rest
of the settings from `africanelephant_main_material_002`: the same shader and the flags
`skinning`, `bumpmap`, `use_specular`, `no_alpha_blend`, `do_not_use_vertex_color_as_occlusion`.
Set its diffuse, normal and specular textures to the matching PNGs above.

## After the Kit

`python tools/preflight.py` — check 7c refuses to pass until `we_elephant_armour_1a` and both
materials (with skinning) are in the module's Assets. **Do not launch the game before the import**:
an item whose mesh is in no package faults natively.

In game (cheat mode is on in engine_config.txt): Alt + ~ and

    campaign.add_item_to_player_party war_elephant_lamellar_armour

then put it in the harness slot with the elephant in the mount slot.

**Don't put it on a horse.** Horses share `family_type` 1, but the armour is skinned to the
elephant's 60 bones.
