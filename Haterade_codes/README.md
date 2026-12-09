# Haterade_codes — tools by haterade22, used in the War Elephant mod

Every script in this directory was written by **[haterade22](https://github.com/haterade22)** for
**[TAOM](https://github.com/haterade22/TAOM)** (The Age of Men — a Middle-earth total conversion for
Mount & Blade II: Bannerlord). They are copied here from the `bannerlord-1.4.5` branch, `tools/`
and `docs/tools/`, unmodified.

**Licence:** MIT — `Copyright (c) 2026 TAOM contributors`. See [LICENSE](LICENSE). Redistribution
with attribution is permitted; this directory exists to give that attribution plainly.

This folder is named in his honour because his advice and his code broke a problem that had
stalled this mod for days. He did not have to share any of it.

---

## Why these tools exist at all

The Bannerlord Modding Kit gives you **no reliable way to populate `SkeletonUserData`** — the
block inside a skeleton that holds its `Usage` string, its physics **Bodies** (collision and
ragdoll capsules, mass, hit zones) and its **joint constraints**.

When you import a fresh custom skeleton, it arrives:

```text
Usage      = 'other'          <- wrong for any mountable / animated creature
Bodies     = one per bone, but body_type='none', mass=0, no capsule positions
Constraints= 0
```

The Skeleton Editor is supposed to let you fill this in by hand. In practice it is ~12 fields ×
every bone (684 settings for a 58-bone creature), and — as haterade22 put it:

> "Also use python to edit the tpac file to place the collusion and ragdoll.
> Editor doesnt work for me with that. I just faced that problem moving the wargs"

**It silently fails to persist changes.** We hit exactly that: the Skeleton Inspector displayed
`Type: horse` while the file on disk still read `'other'`. These scripts write the data directly
into the `.tpac` instead.

---

## What we used, and what it told us

### `tools/tpac_skeleton_scan.py` — USED ✅

Lists every Skeleton asset in a `.tpac`, with its segments and offsets.

```bash
python tools/tpac_skeleton_scan.py <path-to-tpac>
```

Confirmed our skeleton is bundled inside the mesh tpac with both required segments:

```text
[  2] type=Skeleton  name='elephant_skeleton.001'
        segment: SkeletonDefinitionData  storage=3893  actual=5203
        segment: SkeletonUserData        storage=697   actual=6751
```

### `tools/tpac_skeleton_dump.py` — USED ✅ (the one that cracked it)

Decompresses `SkeletonUserData` and prints bones, bodies and constraints. His doc calls it
*"the diagnostic for 'did a re-import drop the physics data'"*.

```bash
pip install lz4
python tools/tpac_skeleton_dump.py <path-to-tpac> <skeleton-name>
```

Run against our elephant, it produced the answer to a bug we had chased for days — the elephant
rendered in the Modding Kit and the equipment screen, was **invisible in world**, yet cast a
correct shadow:

```text
Usage: 'other'                                    <- should be 'horse'
Bodies: 60, every one body_type='none', mass=0.00
Constraints: 0
```

Run against a **native** quadruped that renders correctly, for comparison:

```text
sheep_skeleton
  Usage: 'horse'
  Bodies: 28  ->  'quadruped_pelvis'/abdomen mass=30, spine/chest mass=30,
                  legs/'quadrupedal_legs' mass=20
  Constraints: 26 d6 joints, translation locked, swing limited per anatomy
```

Two things worth recording for anyone else debugging an invisible creature:

- **`Usage` is the field that matters** for engine animation dispatch on mountable quadrupeds.
  Native `sheep_skeleton` uses `'horse'`. A fresh import gets `'other'`.
- **A zero bounding box is normal.** Both ours and the sheep's read
  `min=(0,0,0,1) max=(0,0,0,1)`; only `padding` differs (0.2 vs 0.0). We briefly mistook this for
  a culling bug. It isn't one.

### `tools/tpac_skeleton_transplant.py` — TO USE ⏳

The fix. Generates a complete `SkeletonUserData` — `Usage='horse'`, one Body per bone with
anatomical mass and hit zone, and one D6 constraint per parent-child link — and writes it back.

```bash
python tools/tpac_skeleton_transplant.py <tpac> <skeleton-name> --dry-run   # preview, no writes
python tools/tpac_skeleton_transplant.py <tpac> <skeleton-name>             # patches, .backup first
python tools/tpac_skeleton_transplant.py <tpac> <skeleton-name> --out <new.tpac>
```

Per his documentation, the **only** creature-specific code is `classify_bone()`. Porting to a new
rig means grouping your bones by anatomy and replacing the prefix rules; the TOC parser, LZ4
encoder and offset updater need no changes. Ours needs mapping for `RigPelvis_*`, `RigSpine*`,
`RigChest*`, `RigNeck*`, `RigHead*`, `Rig[LR][FB]Leg*`, plus 12 trunk bones and 18 ear bones that
have no native equivalent.

> **Safety rule from his docs, worth repeating.** A tpac header's bytes at offset **28..35** are
> the TOC size, and the engine derives `data_start = 36 + toc_size`. A writer that zeroes that
> field makes the engine read the table of contents as vertex data, surfacing only as
> `rglBuffer.cpp:899 nearly_equals(vector->w, 1.0f)` at asset load. Validate any writer by
> parsing a file, re-serialising it unchanged, and asserting the output is byte-identical.

### `docs/spider-skeleton-tpac-tools.md` — REFERENCE 📖

His full write-up of the above: the problem, the schema, per-script usage, the bone
classification table (mass and swing limits per anatomical group) and how to adapt it.

---

## The rest — kept because they fit this project

| Script | What it does | Relevance here |
| --- | --- | --- |
| `tpac_skeleton_inject.py` | Bundles a Skeleton from one tpac into a mesh tpac — *"the PROVEN structure every working creature uses"* | Recovery if a re-import drops our skeleton again. His header cites `adod_elephant_geo.tpac`. |
| `tpac_skeleton_swap.py` | Replaces a Skeleton but **keeps the target's item GUID**, so animation clips pointing at it keep resolving | Restoring a good skeleton without re-linking 12 clips |
| `tpac_clipinfo.py` | Parses per-clip `_anm.tpac` metadata: name, flags, frame ranges. Pure stdlib. Header says *"For elephant clip slicing."* | Reading our 14 clip tpacs without the Kit |
| `audit_mount_parity.py` | Compares every XML surface a mountable creature exposes — *"spider vs warg vs **elephant** vs vanilla horse"* | Direct check of our `monsters.xml` against working creatures |
| `audit_action_set_parity.py` | Finds action sets silently missing engine actions — the cause of a real CTD in his mod | Our `as_elephant` is hand-generated |
| `audit_mbproj_registration.py` | Finds `project.mbproj` rows the engine silently ignores | We lost time to exactly this |
| `dump_engine_skeleton.ps1` | Dumps an engine skeleton (bones, parents, rest frames) to JSON via TpacTool.Lib | Could extract `camel_skeleton` if we ever need a native rig |
| `extract_human_anims_tpac.ps1` | Extracts animation clips from `.tpac` to FBX via TpacTool's exporter | Retargeting native animations onto a custom rig |
| `blender_bone_retargeter.py` | Bone retargeting inside Blender | Re-binding a mesh to a different skeleton |
| `extract_fbx_bones.js`, `check_fbx_ik.js` | Node.js FBX bone list / IK check | Verifying an export before import |
| `Audit-MeshRefs.ps1` | Finds `mesh="X"` refs in ModuleData XML with no matching mesh in any tpac | Unresolved mesh names leave invisible mounts |
| `Generate-ActionSets.ps1` | Generates a full `action_sets.xml` merged against Native's action types | Reference for regenerating ours |
| `Invoke-RdcAbTest.ps1` | Toggles `RuntimeDataCache` off/on to A/B what a run produces | We found the game loads `Assets/`, never `AssetPackages/` |

---

## Running them

```bash
pip install lz4          # required by every tpac_skeleton_* script
cd tools && npm install fbx-parser   # optional, only for the .js tools
```

The PowerShell scripts that mention **TpacTool.Lib** need
[TpacTool](https://github.com/szszss/TpacTool) available; the Python ones are stdlib + `lz4` only.

Paths inside some scripts are specific to his TAOM install — read before running, and prefer
`--dry-run` where it is offered.

---

## Credit

- **Author:** [haterade22](https://github.com/haterade22)
- **Project:** [TAOM](https://github.com/haterade22/TAOM), branch `bannerlord-1.4.5`
- **Licence:** MIT

If you found this folder because you are fighting an invisible custom creature in Bannerlord:
run `tpac_skeleton_dump.py` on your mesh tpac first. If it says `Usage: 'other'` with zero
constraints, that is your bug, and `tpac_skeleton_transplant.py` is your fix. Go star his repo.
