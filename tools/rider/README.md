# Rider clip pipeline

Builds `rider_elephant_idle` / `rider_elephant_walk` on **the engine's own human
rig**, so their bone names cannot be wrong.

## Why this exists

The first pair of rider clips crashed the campaign map. Not the frame count, not
a clip flag — the **bone names**:

```
engine human_skeleton.fbx   bip01_pelvis_0, bip01_spine_9, bip01_head_13, ...
our old rider fbx           pelvis,         spine,         head,          ...
bones in common             0
```

Every track bound to nothing, so the first thing that played the clip —
`MobilePartyVisual.AddCharacterToPartyIcon` — read null and the game died with
`c0000005` at address 0.

We got it right for the elephant by accident: its clips animate `RigChest_025`,
`RigHead_039`, matching the skeleton the Kit built from our own mesh FBX. The
rider was the first clip authored against a skeleton **we did not supply**, so it
was the first time the names had to match something external.

The Kit does not validate this. Setting Owner Skeleton does not check bone names,
so a broken clip imports perfectly and only dies at runtime.

## Run in order

```
blender --background --factory-startup --python tools/rider/1_build_rig.py
blender --background --factory-startup --python tools/rider/2_solve_pose.py
blender --background --factory-startup --python tools/rider/3_export_clips.py
```

1. **build_rig** imports `modding_resources/skeletons/human_skeleton.fbx` into the
   elephant file, sizes it to match `male_body`, and binds copies of male_body's
   four meshes to it so previews show a real person. The engine rig ships
   bones-only. Writes `art/elephant_glb/war_elephant_RIDER_ENGINE_RIG.blend`.
2. **solve_pose** solves Euler angles so each joint lands where `targets.json`
   asks, then renders previews into `art/rider_preview/`. Edit `targets.json` and
   re-run to change the pose. Writes `solved_angles.json`.
3. **export_clips** applies those angles and exports the two FBXs to
   `art/bannerlord_export_reworked/war_elephant/rider/`.

## Things that will bite you

* **Never set `obj.rotation_mode = 'XYZ'` on an FBX-imported object.** Blender does
  not convert from the quaternion it was given, it just drops it, and the rig
  silently ends up lying on its back. Round-trip `matrix_world` across the change.
* **The engine rig faces +Y; our elephant and `male_body` face -Y.** Clips are
  authored in the engine rig's own space. The 180 degree yaw that sits him on the
  elephant is applied at the object level for previews only and never reaches the
  exported bone rotations.
* **Do not hand-pick Euler angles for this rig.** None of its joint axes are pure:
  the thigh's Y gives forward *and* sideways, its Z gives sideways *and*
  backward. Hand-picked angles put the legs in the splits; a linear solve put both
  feet on the same side; aiming via `pose_bone.matrix` fought the connected-bone
  constraints and crumpled the figure. Searching the angles against Blender's own
  evaluation is what worked.
* **Offsets in `targets.json` are measured from the head of the bone being
  solved** — knee and foot from the pelvis, elbow from the shoulder, hand from the
  **elbow**. Getting that last anchor wrong aims the hand 0.53 m away with a
  0.25 m forearm and leaves the arms crossed.
* **Rotations only, no translation keys.** That keeps the clip unit-independent,
  so the rig's scale does not matter. It also means these clips do not set the
  seat height; that is a separate problem.
* Export keeps the armature object named `bip01_notused`, the reference file's own
  name, so the Kit does not register a second human skeleton.

## Verify before importing

```
python - <<'PY'
import sys; sys.path.insert(0, "tools")
from fbx_read import read
# compare LimbNode names against modding_resources/skeletons/human_skeleton.fbx
PY
```

The check that matters is that the exported FBX's bone names are **exactly** the
engine's 31. Anything else and the map crashes again.
