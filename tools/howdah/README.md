# Howdah: from the user's FBX to the Kit

The howdah went into the game on 2026-09-12 (`war_elephant_howdah`, confirmed in game). These
steps rebuild the Kit's FBX from the user's original if it ever has to be done again, for
example after a change to the howdah model. They all run in the **live** Blender through the
MCP bridge on port 9877, with `war_elephant_RIDER_CANON.blend` open. Never headless.

| step | script | what it does |
| --- | --- | --- |
| 1 | `1_import.py` | imports `elephant_howdah/er_elephant_howda_1a.fbx` as `HOWDAH_rig` / `HOWDAH_mesh`, checks its rest against the compiled skeleton |
| 2 | `2_preview_on_elephant.py` | makes it follow `__CLEAN60_Rig` (preview constraints), hooks up its textures |
| 3 | `3_fix_unweighted.py` | gives the 25 unweighted carpet vertices their neighbours' weights, reports the stretch before/after |
| 4 | `../elephant_export_howdah.py` | exports `elephant_howdah/for_kit/er_elephant_howdah_1a.fbx` from copies and verifies it against the elephant's FBX |

Then the Kit steps in `elephant_howdah/for_kit/README_IMPORT.md`, and `python tools/preflight.py`
(check 7c).

Step 4 refuses to write if anything is off: bones or their order different from the elephant,
a bone's rest different, a different skin bind, an unweighted vertex, more than 4 weights on
one, or the wrong mesh/material names.

The why of every step is in ELEPHANT_HANDOFF.md, "The howdah — a harness on our own skeleton".
