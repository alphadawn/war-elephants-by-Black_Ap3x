# Research: a proper Bannerlord war elephant

Date: 2026-09-01  
Scope: research and recommendation only. No game data, FBX, TPAC, Blender scene, or C# implementation is changed by this document.

## The reference mod

The project you were remembering appears to be [TAOM - Tales From the Age of Men](https://github.com/haterade22/TAOM), an open-source Bannerlord total conversion. Its working war elephant and its larger Mumakil use the same architecture.

The important conclusion is that our earlier **horse-skeleton retarget** was the wrong foundation for a realistic elephant. It gives the mesh horse proportions, horse gaits, and only the horse rig's bones. TAOM instead uses a dedicated `elephant_skeleton` with approximately 60 bones, an `as_elephant` action set, and `monster_usage="elephant"`. Its Mumakil can reuse that same skeleton, action set, and clips without reauthoring them. [TAOM Mumakil documentation](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/features/mumakil.md)

## Important correction: Monster + Horse item make a mount

The elephant should be a custom `Monster`, but the Monster XML alone does not turn it into an equippable player mount. Bannerlord's normal mount path is:

```text
rider troop / player equipment
  -> Horse-slot item (HorseComponent)
    -> Monster id
      -> custom skeleton + action set + monster usage + collision data
```

The Monster supplies the creature behaviour, animation, collision, rider attachment, and `Mountable` flag. The Horse-slot item is what equipment/inventory uses to spawn it as a mount. This is still the native cavalry path; no fake companion agent or spawn hack is needed. [TAOM creature-mount architecture](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/ai-includes/creature-mount-authoring.md)

## How TAOM's elephant path works

| Surface | TAOM approach | What it means for us |
| --- | --- | --- |
| Skeleton | Dedicated `elephant_skeleton`, about 60 bones | Preserve elephant trunk, ear, tail, and column-leg bones instead of squeezing them into 32 horse bones. |
| Mesh | The elephant body is skinned to that same skeleton | The original elephant's form can stay intact; no horse-shaped deformation or wobble. |
| Animation | Dedicated elephant idle, walk, run, turns, attacks, hits, and deaths | Horse clips must not drive the elephant. The source asset already contains useful elephant clips such as `Loco_WalkSlow`, `Loco_Run`, `Loco_Sprint`, `Stand`, `Attack_*`, and `Death`. |
| Action set | `as_elephant`, with `movement_system="quadrupedal"` | The custom action vocabulary and animation names belong to the elephant, not `act_horse_*`. |
| Monster usage | `monster_usage="elephant"` | The creature gets its own movement / attack binding surface rather than inheriting horse behaviour. |
| Mount item | A normal Horse-slot item points to `Monster.<elephant id>` | The player can equip it normally and Bannerlord handles mounting, rider placement, movement, and death. |
| Size | Defined primarily by the Horse item's `body_length` | Do not use per-bone horse scaling to solve the model's size. Start at `body_length="100"`; tune only after the custom rig works. |
| Collision | Elephant-proportioned body capsule and matching ragdoll physics | Collision must be designed for the elephant's real bulk, then tested in battle. |

TAOM's Mumakil notes that a Monster has no standalone scale field and describes scaling through the horse item. Its broader creature-mount notes also warn that non-default body length can affect the rider in some paths. Therefore, our safe first milestone is **a correctly proportioned 1x elephant at `body_length=100`**, then size tuning only after rider seating is proven. [Mumakil size notes](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/features/mumakil.md)

## Engine limits and asset rules

1. A custom skeleton is viable. TAOM documents `Skeleton.MaxBoneCount = 64`; target **60 bones or fewer** to keep a safety margin. Their docs explicitly reject the old belief that a mesh is limited to about 40 bones: one body mesh can use the full skeleton.
2. The compiled, live mesh package must contain the `elephant_skeleton` resource itself. Exporting only a mesh can leave a riderless mount or cause native failure later.
3. The mesh armature must be named exactly `elephant_skeleton` when exporting the creature mesh. Animation-only FBXs should use an `_unused` / `_notused` armature name so they do not register a second skeleton.
4. Every action-set animation reference must be a real packaged animation resource. A plausible filename is not enough; an unresolved animation reference can cause a native crash.
5. The body must remain a single skinned mesh unless a part is genuinely independent. Splitting it just to reduce bone count is counterproductive.
6. Materials assigned in the Modding Kit may be lost on an FBX reimport and must be checked per mesh and LOD before publishing.

These rules come from TAOM's creature-mount asset pipeline and its postmortems; they are practical evidence from Bannerlord 1.4.x, not official TaleWorlds guarantees. [Creature asset and skeleton rules](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/ai-includes/creature-mount-authoring.md) and [animation/skeleton lessons](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/reviews/lessons/animation-skeleton.md)

## Animation requirements that matter

A custom elephant action set cannot simply contain arbitrary FBX takes.

- Every locomotion/gait clip used by a quadrupedal action set - walk, run, moving turn, and similar - needs the Modding Kit's **`quad_movement` clip usage**, step points, and normally the `make_walk_sound` flag.
- Run clips used for the fastest pace also need to loop/cycle correctly.
- Attack, hit, and death clips do **not** get `quad_movement`.
- The engine translates the mount through the world. Locomotion clips should have **zero net root travel**, otherwise the elephant can slide or move at the wrong speed.
- A custom action set needs the campaign-map variant named `<action_set>_map`; TAOM also treats town/village variants as a separate compatibility surface. Missing map variants were consistent with our earlier map-transition crash.

The `quad_movement` requirement is especially important: TAOM reports that missing it can cause a native access violation on the first mounted quadruped update, even if the clip looked fine in a detached preview. [TAOM animation-skeleton lesson](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/reviews/lessons/animation-skeleton.md)

## Monster XML: recommended shape, not final values

The future custom Monster should be based on a working creature-mount template, not our current horse-derived `Monster.war_elephant`.

Required design surfaces:

- custom id, e.g. `war_elephant`;
- `action_set="as_elephant"`;
- `monster_usage="elephant"`;
- `num_paces="6"` so the mount system has all pace indices it expects;
- `Mountable`, `CanRear`, `RunsAwayWhenHit`, `CanCharge`, and `CanWander` flags only at first;
- elephant-specific `body_capsule`, weight, hit points, rider eye/capsule adders, and `rider_sit_bone` attached to the back/chest;
- elephant slope bones and sound/collision configuration;
- the full rein attribute surface, copied and adapted from a known working mount, then tested on rider death and mount death.

Do **not** enable `CanAttack` just because the animal has attack animations. TAOM documents that mountable creatures can use custom attacks without it; enabling it exposes a separate native attack-AI path. Elephant attacks should be a later, isolated feature.

## Recommended staged plan

### Milestone 1 - clean custom rig, no gameplay extras

1. Use Blender to curate the downloaded elephant's 145-bone source rig into a dedicated `elephant_skeleton` of at most 60 bones.
2. Keep the bones that visibly matter: root/pelvis, spine, four complete leg chains, neck/head, several trunk joints, ears, and tail. Merge or omit toe, eyelid, tongue, and tiny facial helper chains.
3. Rebind the current realistic mesh to this rig and verify the neutral pose, feet on ground, trunk clearance, and rider-seat bone in Blender.
4. Export the creature mesh with the actual skeleton included. Import it to a new asset folder; do not overwrite the current horse experiment.
5. Validate the generated skeleton resource and material bindings before any game spawn.

### Milestone 2 - genuine elephant movement

1. Retarget the source `Stand_00`, `Loco_WalkSlow`, `Loco_Run`, `Loco_Sprint`, `Attack_1..3`, `Hit_1`, and `Death` takes to the curated 60-bone skeleton.
2. Import each clip with the custom skeleton as owner.
3. In the Kit, mark every gait clip with `quad_movement`, add step points, and configure loop/cycle flags.
4. Build `as_elephant`, `as_elephant_map`, and the town/village counterpart using only verified resource names.
5. Test idle, walk, run, turn, attack preview, death preview, inventory preview, and campaign-map transition separately.

### Milestone 3 - mount integration

1. Add the custom Monster and its elephant usage set.
2. Point a Horse-slot item at that Monster; start with `body_length="100"`.
3. Tune rider seat, capsule, camera, and slope settings using screenshots and in-game tests.
4. Test both mount death and rider death before considering the mount stable.

### Milestone 4 - war-elephant gameplay

Only after the creature is visually and mechanically stable: add trample/tusk attacks, AI behaviour, special damage, a platform/howdah, or multiple crew. TAOM deliberately deferred functional howdah crew because collision contact between crew and mount produced sliding problems; a visual-only tower is the safe first version. **Update 2026-09-12: a functional two-man crew now works** — pinned to an entity that follows the howdah (`Agent.SetForceAttachedEntity`), standing with gravity on a solid agent-only floor built the way War Sails builds its plank bridge, never steered, so they ride rather than slide. See ELEPHANT_HANDOFF.md, "Howdah crews".

## Decision recommendation

Proceed with a **new custom-elephant asset pipeline**, alongside the existing horse-based experiment. Do not keep patching the horse setup. The first deliverable should be a custom-skeleton elephant that idles and walks correctly with one rider; no attack code, no crew, no 3x size, and no overwriting the currently published package until that milestone has passed.

---

# bannerlordmodding.lt custom-creature guide — findings (2026-09-02)

Source: <https://docs.bannerlordmodding.lt/guides/custom_creatures/> and its sub-pages. This
documentation is written for **v1.4.8**, which is the version in use here. It is far more
specific than the TAOM notes above and it **identifies our crash exactly**.

## THE CRASH — identified

> "Every gait clip compiled for a `movement_system="quadrupedal"` action set must carry the
> `quad_movement` clip usage, **plus step points**."
>
> Without these tags:
> 1. The clip compiles without errors
> 2. **It plays correctly on detached agents (tests clean)**
> 3. At runtime, the quadrupedal action set builds a **null gait structure**
> 4. First animation tick causes **access violation at offset `+0x10`** across all mount
>    contexts (inventory, tableau, deployment)
> 5. Runtime logs show garbage action names like `1002467048434979358_0`

This matches our failure byte for byte:

| Documented symptom | What we observed |
| --- | --- |
| access violation at offset `+0x10` | `comiss xmm6,[rax+10h]`, `rax = 0`, read at `0x0000000000000010` |
| "all mount contexts (inventory, tableau, deployment)" | `CharacterTableau` **and** `MBMapScene.TickVisuals`, same faulting offset `+0xeab7` |
| "plays correctly on detached agents (tests clean)" | the Kit's Model Viewer plays every clip fine |
| "compiles without errors" | the Kit reported no warnings at all |

It also explains the **idle-only probe still crashing**: with the action set declared
`movement_system="quadrupedal"`, the gait actions resolved to `war_elephant_idle`, which
carries no `quad_movement` — so the gait structure was still null. That test was not the
disproof it looked like.

**`quad_movement` is a CLIP USAGE, not a flag.** It lives in a collapsed **Clip usages**
section *below* the Flags list in the Kit, and **step points** is a separate field of four
footstep timing fractions (unset defaults to `-1, -1, -1, -1`).

Critically, these live on an **Animation Clip** resource, which is a *different resource type*
from the **Skeleton Animation** you import the FBX as. The Resource Browser has separate
filters for both. The documented pipeline is:

1. Import the FBX as a **Skeleton Animation**, set its **Owner Skeleton**
2. **Create an Animation Clip** from it: `Source 1 = 0`, `Source 2 = last frame`
3. Verify **Duration** is greater than zero
4. On that clip: open **Clip usages**, add `quad_movement`, fill **step points**
5. Set **Blend in** to about `0.1`

## Required clip flags by category

| Clip type | Flags | Clip usages |
| --- | --- | --- |
| Gait (walk, run, turn, strafe) | `make_walk_sound` | `quad_movement` + step points |
| Gallop / pace run | `make_walk_sound` | `quad_movement` + step points + `cyclic` |
| Attack | `client_prediction`, `lock_movement`, `enforce_all` | none |
| Death | `make_bodyfall_sound`, `client_prediction`, `do_not_keep_track_of_sound`, `enforce_all`, `update_bounding_volume` | none |

Jumps, strafes and moving turns count as gait clips and also need `quad_movement`.

## Other documented crashes worth knowing

| Symptom | Cause | Fix |
| --- | --- | --- |
| Startup assert `rglIntrusive_ptr.h:151` | "A loose `Assets/` definition and a cooked `AssetPackages/` entry both claim one asset name, and the loose one's source path is reachable" | **Remove the loose `Assets/` tree; keep only cooked packages.** Dangling or cooked-only is safe; *both resolvable* crashes. **We ship both.** |
| Rider spawns with no mount, no crash | Mesh re-export shipped the geo tpac mesh-only and dropped the Skeleton item | Re-bundle the Skeleton into the mesh tpac |
| Creature slides, legs frozen | An action fired on channel 0 resolved to `act_none` | Verify every action name exists in the action set |
| Divide by zero on first spawn | Action set or monster usage set never registered, index resolved to `-1`; **a custom `soln_*` id in `project.mbproj` is silently ignored** | Use the standard ids |
| Animation FBX exports at ~0.06 MB | "Renaming edit bones does not rewrite slotted-action fcurve data paths" | Lowercase bone names so they match fcurve data paths. Healthy exports are **megabytes** |
| Invisible in world, fine in preview | FBX re-import restored only the material slots the FBX carries; hand-assigned editor materials are gone | Re-assign materials, check **every LOD** |
| Clip reports zero size, won't save | The clip was renamed inside the Kit | **Never rename a clip in the Kit.** Rename on disk with the Kit closed |
| Crash when the creature jumps | Jump table does not cover the key the engine produced | Write all 45 rows (nine directions x start/loop/end); `jump_start_action` typed `actt_dash`, not `actt_jump` |

## Registration — exact requirements

`project.mbproj` recognises **only these standard ids**; anything else is silently ignored:

```xml
<file id="soln_action_sets"        name="ModuleData/action_sets.xml"        type="action_set" />
<file id="soln_action_types"       name="ModuleData/action_types.xml"       type="action_type" />
<file id="soln_monster_usage_sets" name="ModuleData/monster_usage_sets.xml" type="monster_usage_set" />
<file id="soln_monsters"           name="ModuleData/monsters.xml"           type="monster" />
```

**Never add a second `soln_action_sets` row** — "Each one triggers another element-merge pass.
Two of them throws a `KeyNotFoundException` during startup."

Managed Monster declarations still go in `SubModule.xml` `<Xmls>`; that is *distinct* from the
native registration above. Both are used.

## Action set structure

```xml
<action_set id="as_warg" skeleton="skeleton_warg" movement_system="quadrupedal">
    <action type="act_warg_walk_forward" animation="warg_walk" />
</action_set>
```

- **`as_<creature>_map` is required.** The campaign map builds its mount visual through
  `MBGlobals.GetActionSet(monster.ActionSetCode + "_map")`. Author it as
  `base_set="as_<creature>"` **with no actions** — *not* as a full copy, which is what we
  currently ship.
- A rider partial `<action_set id="as_human_warrior">` carrying `act_<mount>_*` rider actions
  must sit at the **top of the file**. (Not needed while we reuse native `act_horse_*`.)
- **Never put a root-level `<action>` directly under `<action_sets>`** — "boots the client and
  kills a dedicated server".

## Blender export settings from the guide

These differ from what we used (we used Blender defaults for the axes):

```text
object_types={'ARMATURE'}
add_leaf_bones=False
primary_bone_axis='Y', secondary_bone_axis='X'
axis_forward='-Y', axis_up='Z'
bake_anim=True
bake_anim_use_all_bones=True
bake_anim_use_nla_strips=False
bake_anim_use_all_actions=False
bake_anim_force_startend_keying=True
bake_anim_step=1.0
bake_anim_simplify_factor=0.0
```

FBX globals should match shipped clips: `UpAxis / FrontAxis / CoordAxisSign = 2 / 1 / -1`,
model node types `Null (1)` + `LimbNode`, and **bones the Kit drops on import must be 0**.

Also: `bake_anim_use_all_bones=False` does **not** reduce the exported bone set — Blender bakes
the whole armature regardless. And the `<skeleton>|` prefix on compiled clips comes from the
Kit's **Owner Skeleton** field, not from the take name.

## Architecture notes

A creature is five registered components: **skeleton** (binary `.tpac`), **animation clips**
(`_anm.tpac`), **Monster**, **action_set**, **monster_usage_set** — plus, for a mount, an
`Item` with `Type="Horse"`. There is **no `skeletons.xml`**; custom skeletons are binary assets
only, and **the skeleton must be packaged inside the mesh tpac**, not standalone. Vanilla
skeletons live in `Modules/Native/AssetPackages/skeletons.tpac`.

Two paths are described. The **reskin path** reuses an engine skeleton bone-for-bone with no
new animations — this is exactly what the working third-party elephant mod does (elephant mesh
on `camel_skeleton`, `as_camel`, `monster_usage="camel"`). The guide warns a reskin "inherits
the donor's behaviour, not just its animations" — the "reskin trap". The **bespoke path** is
required for genuinely different proportions or spine structure, and is explicitly named for
elephants. The guide's own advice: *"Reskin first. Get something walking in game, then decide."*

`TpacTool` is recommended for reading engine skeletons and clips — useful for inspecting native
assets we otherwise cannot decompress.

## What to do with this

1. **Fix the gait clips first.** Every clip a gait action resolves to needs the `quad_movement`
   clip usage **and step points**, set on an **Animation Clip** resource. This is the
   documented cause of our exact crash and nothing else needs changing to test it.
2. **Rewrite `as_elephant_map`** as `base_set="as_elephant"` with no actions.
3. **Drop the loose `Assets/` tree** from the shipped module, keeping only `AssetPackages/`.
4. Only if those fail, fall back to the camel reskin.

## Sources consulted

- [Custom creatures guide](https://docs.bannerlordmodding.lt/guides/custom_creatures/)
- [Custom creature: the animation clips](https://docs.bannerlordmodding.lt/guides/custom_creature_animation/)
- [Custom creature: the XML](https://docs.bannerlordmodding.lt/guides/custom_creature_xml/)
- [Custom creature: troubleshooting](https://docs.bannerlordmodding.lt/guides/custom_creature_troubleshooting/)
- [TAOM repository](https://github.com/haterade22/TAOM)
- [TAOM Mumakil feature documentation](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/features/mumakil.md)
- [TAOM creature-mount authoring guide](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/ai-includes/creature-mount-authoring.md)
- [TAOM animation and skeleton lessons](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/reviews/lessons/animation-skeleton.md)
- [TAOM feature map](https://github.com/haterade22/TAOM/blob/bannerlord-1.4.5/docs/reference/feature-map.md)
