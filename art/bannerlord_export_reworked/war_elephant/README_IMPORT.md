# War Elephant — 60-bone foot-rig export (2026-09-08)

The mesh was exported from
`art/elephant_glb/war_elephant_60bone_clean60_animset_2026-09-03_FOOTFIX.blend`.
All 21 clips were regenerated through the live Blender MCP session from the
identical `__CLEAN60_Rig` embedded in `war_elephant_RIDER_CANON.blend`.

**This supersedes `art/bannerlord_export_clean60/`.** The approved skeleton is
**60 bones**, leaving four bones of headroom below Bannerlord's documented
`Skeleton.MaxBoneCount = 64`. It retains `RigSeat`, adds four zero-weight foot
markers, and removes the five lowest-cost trunk bones with their weights merged
into surviving parents:

`RigTrunk1_072`, `RigTrunk5_076`, `RigTrunk6_077`,
`RigTrunk8_079`, `RigTrunk9_080`.

## Contents

```text
mesh/war_elephant_body.fbx          armature elephant_skeleton.001, mesh war_elephant_body
                                    material africanelephant_main_material_002
                                    60 bones, four foot markers, 2993 verts
animations/*.fbx                    21 clips, skeleton only, the same 60 bones
textures/african_elephant_albedo_source.png   512x512 — the ONLY correct atlas
```

## Verified before shipping

- Mesh: armature `elephant_skeleton.001` (matches `action_sets.xml:21`), mesh object
  `war_elephant_body` (matches `elephants.xml`), material
  `africanelephant_main_material_002` (matches the material resource in the module).
- All 21 animation FBXs match the mesh's bone names and order exactly, contain
  all four foot bones, and omit the five removed trunk bones.
- All 21 animation FBXs carry a **unique AnimStack name**. Previously every export declared
  a take called `Scene`, and the Kit refused every import after the first with
  *"Asset names are required to be unique within the same module."*
- Every animation armature is named `elephant_skeleton_notused_<clip>` so the Kit does not
  register a second live skeleton.

## Import order

1. **Import `mesh/war_elephant_body.fbx` first.** Convert to unit **m**, Convert to Z-up
   **ticked**, Recompute Tangents ticked. Mesh + skeleton, no animation from this file.
   **Import from THIS folder, never from `AssetSources/`** — the Kit copies the file into its
   own managed folder, and pointing it at a file already there fails with
   *"Unable to copy ... to Assets folder"*.
2. **Confirm the skeleton resource is named `elephant_skeleton.001`.** If the Kit names it
   anything else, STOP — `action_sets.xml` hardcodes that name and every clip binds to it.
3. Assign material `africanelephant_main_material_002` to Lod 0.
4. Import each `animations/*.fbx`; set each clip's owner skeleton to `elephant_skeleton.001`.
5. **Re-tag `quad_movement` + step points** on the gait clips. In a
   `movement_system="quadrupedal"` action set, every clip a GAIT action resolves to must carry
   `quad_movement` AND step points, or the first mounted tick access-violates at `+0x10`.
   Attack / hit / death clips must NOT carry it.
6. **Check the auto-fix watcher said `FIXED`.** A Kit save regenerates the geo tpac from the
   FBX, which has no `SkeletonUserData` — that resets `Usage` to `'other'` and the elephant
   goes invisible in world again. Run
   `python tools/elephant_skeleton_transplant.py <geo.tpac>` by hand if the watcher was not
   running.
7. **Only after the new mesh skeleton is compiled**, change
   `terrain_decal_bone_0` to `RigLBLegFoot_094` and
   `terrain_decal_bone_1` to `RigRFLegFoot_093`. The live XML deliberately
   remains on the ankles until then because unresolved bone names fault natively.
8. Remap the turn actions in `action_sets.xml` (see below).

## Clip list

| FBX | what changed |
| --- | --- |
| `war_elephant_idle` / `_idle_alert` | feet planted |
| `war_elephant_walk` / `_charge` | feet planted through stance |
| `war_elephant_attack_stomp` / `_attack_tusk_sweep` | ground-clamped, authored foot lifts kept |
| `war_elephant_hit` / `_death` | ground-clamped (death was 0.34 m through the floor) |
| `war_elephant_stand_to_lying` / `_lying` / `_lying_to_stand` | feet planted; `lying_to_stand` is new |
| `war_elephant_kneel_down` / `_kneel_up` | **new** — mount kneel, built on the StandToLying performance |
| `war_elephant_turn_left` / `_turn_right` | **new** — in-place pivot, 30 deg |
| `war_elephant_walk_turn_left` / `_right` | **new** — head lead over the walk |
| `war_elephant_charge_turn_left` / `_right` | **new** — head lead over the charge |
| `war_elephant_look_left` / `_look_right` | re-exported unchanged against the 61-bone rig |

## Action set remap (step 8)

The turn actions currently all resolve to the walk clip, which is why turning on the spot
looks like walking:

Safe and confirmed — these are body actions, currently pointing at the walk clip, which is
why turning on the spot looks like walking:

```text
act_horse_turn_left                  -> war_elephant_turn_left     (line 78)
act_horse_turn_right                 -> war_elephant_turn_right    (line 77)
```

**NOT yet confirmed — do not apply blindly.** The `_head` actions are a separate layer from
the body gait actions; that is why lines 81-91 currently point at single-frame head POSES
(`look_left` / `look_right`) while the body turn sits on lines 77-78. Feeding a full-body
turn clip into a head-overlay slot may double up the body rotation. Verify how this layer
composites in game before applying:

```text
act_horse_walk_turn_left_head        -> war_elephant_walk_turn_left
act_horse_walk_turn_right_head       -> war_elephant_walk_turn_right
act_horse_trot_turn_left_head        -> war_elephant_walk_turn_left
act_horse_trot_turn_right_head       -> war_elephant_walk_turn_right
act_horse_canter_turn_left_head      -> war_elephant_charge_turn_left
act_horse_canter_turn_right_head     -> war_elephant_charge_turn_right
act_horse_gallop_turn_left_head      -> war_elephant_charge_turn_left
act_horse_gallop_turn_right_head     -> war_elephant_charge_turn_right
```

Three `_head` entries are not in the table and keep the look poses either way:
`act_horse_turn_right_head` (81), `act_horse_turn_left_head` (82),
`act_horse_gallop_acceleration_head` (91).

Keep the existing rule: **no gait-type action may land on a clip without `quad_movement`.**

The kneel clips have no action type to hook to — Bannerlord has no "mount kneels" action, so
they cannot be wired to mount/dismount without a Harmony patch. They will import and sit
unused until that is built.

## Known, deliberate

- The rump passes ~0.6 m through the ground mid-kneel. That is inherited from the source
  `stand_to_lying` sit-down. Lifting the body to fix it made the shoulders rise ABOVE their
  starting height before dropping, which looked worse, so it was left alone.
- `war_elephant_look_left` / `_look_right` are single-frame head POSES, not animations, and
  their content is unchanged. They are in this export only so the whole clip set can be
  deleted and re-imported in one pass. They stay referenced by `action_sets.xml` on the
  `_head` action layer even after the turn remap, so they must exist.
- `war_elephant_stand_for_movement` is orphaned. `action_sets.xml:22` points
  `act_horse_stand_for_movement_data` at `war_elephant_walk`, so nothing references the
  clip. Delete it from the Kit and do not re-import; there is no FBX for it here.
- Axes are Blender defaults (`axis_forward='-Z'`, `axis_up='Y'`) — the same settings that
  produced the currently-working in-game import. Do not "fix" these to the
  docs.bannerlordmodding.lt values without testing; the current pipeline renders correctly.
- The four foot bones are rigid zero-weight children of the ankles. They are
  exact at idle and walk contact, but can drift up to about 9 cm during a hard
  pivot. That is an accepted limitation of the 60-bone safety budget.
