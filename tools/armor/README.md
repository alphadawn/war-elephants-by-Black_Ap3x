# Fitted Bannerlord elephant armor

`1_build_fitted_harness.py` builds a live preview only. It does not save the
`.blend`, export an FBX, publish, or modify the source howdah.

It duplicates `HOWDAH_rig` and `HOWDAH_mesh`, evaluates `__CLEAN60_Mesh` at the
compiled rest (`Clean60_Idle_FIX`, frame 2), cuts fitted armor shells from that
surface, copies the elephant's real vertex weights, and binds every shell to the
duplicated 60-bone howdah rig.

Run with the existing live MCP bridge:

```powershell
python tools/blender_mcp_client.py --port 9877 --code-file tools/armor/1_build_fitted_harness.py
```

The collection is `BANNERLORD_FITTED_ARMOR`. The original `HOWDAH_rig` and
`HOWDAH_mesh` are only hidden after the build and remain unchanged.

`7_export_armour.py` exports the finished lamellar armour (the `GR_*` game pieces in
`BANNERLORD_ARMOR_GAMEREADY`) as `elephant_armour/for_kit/we_elephant_armour_1a.fbx`, on copies,
with the howdah's checks (bone order, Lcl, bind, rest, 4 weights). Kit steps:
`elephant_armour/for_kit/README_IMPORT.md`.

Do not export this preview with the existing howdah exporter yet. A separate
armor exporter must first join the generated mesh pieces on copies, cap and
renormalize weights to four, rename the armature
`elephant_skeleton_notused_armour`, and run the same bone-order/Lcl/bind checks
documented in `ELEPHANT_HANDOFF.md` and `tools/elephant_export_howdah.py`.
