# War Elephants — a Mount & Blade II: Bannerlord mod

**By Black_Ap3x.** Rideable war elephants for Bannerlord's singleplayer campaign and custom battles:
a 61-bone elephant with its own animations, howdahs that carry two soldiers who fight from the tower,
elephant armour, new troops in the Aserai tree, and C# combat behaviour (trunk swipes, tusk attacks,
trampling charges, pike counters and panic).

Built for **Bannerlord v1.5.7** with **Harmony 2.4.2**. Licensed
**[CC BY-NC-SA 4.0](LICENSE)**: use it in your own mod, change it, build on it — credit Black_Ap3x
and keep your mod free. See [Licence](#licence).

This mod would not exist without two people who shared their work: **planeta-elefante**, who made
the elephant model, and **haterade22**, who open-sourced his project and gave me his tools. See
[Special thanks](#special-thanks).

This folder is the contributor's copy of the project: the mod, its source code, the source art the
tools and the Modding Kit work from, the tools themselves, and the full development notes. Backups,
experiments and build outputs are left out.

---

## Contents

- [What the mod does](#what-the-mod-does)
- [Install and play](#install-and-play)
- [Folder layout](#folder-layout)
- [How it fits together](#how-it-fits-together)
- [Building and checking](#building-and-checking)
- [The tools](#the-tools)
- [Paths you must set](#paths-you-must-set)
- [Known issues and open work](#known-issues-and-open-work)
- [Rules that cost us crashes](#rules-that-cost-us-crashes)
- [Licence](#licence)
- [Special thanks](#special-thanks)
- [Credits and licences](#credits-and-licences)

---

## What the mod does

**The elephant.** `Item.war_elephant`, a mount on its own `elephant_skeleton.001` (60 bones plus a
`RigSeat` bone for the rider), with its own action set `as_elephant`, monster usage set and Monster.
It walks, charges, turns on the spot and while moving, kneels, attacks and dies with its own clips.
Elephant sounds replace the horse's: trumpet, hit, death and looping footsteps.

**Howdahs** are `HorseHarness` items, so they go in the barding slot:

| item | crew |
| --- | --- |
| `war_elephant_howdah` | none |
| `war_elephant_howdah_javelins` | 2 javelineers |
| `war_elephant_howdah_archers` | 2 archers |
| `war_elephant_howdah_mixed` | an archer and a javelineer |
| `war_elephant_howdah_pike` | a javelineer (in front) and an archer; the pikeman is gone, the id stays for savegames |

The crew are spawned in battle by the DLL, stand on an invisible floor that rides with the elephant,
and shoot or throw from it. They obey the hold fire order of the elephant's formation, the tower's wood
stops arrows that come in below its rim, and a man low on ammunition finds a little more now and then.
They flee when their side does, get off if an enemy takes the elephant, and join your troops on foot if
it dies. Which troops ride in which howdah is data, not code:
`ModuleData/howdah_crews.xml`, read at every battle.

**Armour.** `war_elephant_lamellar_armour`, a horned lamellar barding: an elephant wearing it does
extra damage to other elephants. Also a Mycenaean bronze set for people: `dendra_armor_helmet`,
`dendra_armor_cuirass` and `dendra_armor_greaves`.

**Troops** (vanilla Aserai tree, added by XSLT):

```text
Aserai Mamluke Cavalry -> War Elephant Rider (empty howdah)       needs a War Elephant
                            -> Archer / Mixed / Javelin Howdah Elephant
Aserai Veteran Faris   -> Elephant Killer (lamellar armour)        needs a War Elephant
```

**Campaign.** Aserai towns sell elephants (`elephant_market.xml`). Elephants slow a party, eat and
raise wages. The player's clan pays more than the AI does, so the AI can afford to field them. All the
numbers are in `ModuleData/elephant_campaign.xml`:

| per elephant | player's clan | AI |
| --- | --- | --- |
| party speed | -10 % | -3 % |
| food | 3 / day | 1 / day |
| wage (elephant troops) | 100 | 30 |
| upgrade cost (rider / howdahs, Elephant Killer) | 2000, 3000 gold | 500, 750 gold |

**In battle** (all in `src/WarElephants`):

- **Attacks.** Two, both standing, walking or running. **Space** is the head ram: it throws back everyone
  in front, knocks riders off their horses and damages gates. **Q** (rebindable) grabs an enemy on foot
  with the trunk and throws them, further when the elephant is running. AI riders use both.
- **Charge.** Above 3 m/s the elephant crushes whoever is in front of it. Damage follows the game's own
  charge formula, capped, and falls as the charge spends its momentum on each victim.
- **Pikes and panic.** Pike stabs during a charge do double damage; 3 in 10 s break the charge and 4
  panic the elephant. So does its rider being killed. A panicking elephant runs for 40–120 s
  (shorter for a better rider) and tramples friend and foe. The player loses control and can jump off
  with the dismount key.
- **Its own formation.** Elephant riders go to formation 8, with their own order-card icon, marker icon
  and a "War elephants!" shout (recorded voice lines).
- **Kneel.** A rebindable key (Options → Keys → Action → "Kneel / stand elephant", default **comma**)
  kneels or raises the elephant you ride or stand next to.
- **Getting on and off.** Only while the elephant kneels (the player; AI riders are unchanged). The
  dismount key stops it and makes it kneel; once it is down, press the key again to get off. The mount
  key makes a standing elephant kneel first. Ride forward and it stands up again. There is no
  jumping off in a panic.
- **Stabbing your own elephant.** Hold a rebindable key (Options → Keys → Action → "Stab your own
  elephant (hold)", default **period**) while you ride: you drive a dagger into its skull, again and
  again until you let go. Each stab costs a third of its full health, and a calm elephant panics. The
  stab that kills it brings it crashing down and throws you and the howdah crew off. Player only.
- **Sieges.** Elephants keep their mount in siege battles; every other cavalryman still dismounts.
  Not yet tried in a real siege: whether siege maps let an elephant past the open ground is unknown.

---

## Install and play

1. Install [Harmony](https://www.nexusmods.com/mountandblade2bannerlord/mods/2006) (`Bannerlord.Harmony`).
2. Copy `Modules/WarElephants` into `<Bannerlord>/Modules/`, or run `.\deploy.ps1`
   (`.\deploy.ps1 -Link` makes a junction instead, so your edits go live).
3. In the launcher, enable **War Elephants** after Harmony, Native, SandBoxCore and Sandbox.
4. Quickest test: Custom Battle with an Aserai party, or in a campaign
   `campaign.add_item_to_player_party war_elephant`.

The DLL writes a log every launch: `Modules/WarElephants/bin/Win64_Shipping_Client/warelephants_patch.log`.
Read it first when anything goes wrong.

---

## Folder layout

```text
Modules/WarElephants/          THE MOD, exactly as the game loads it
  SubModule.xml                manifest: dependencies, the DLL, XML tables
  ModuleData/
    project.mbproj             ENGINE-level registrations (action sets, action types,
                               monsters, monster usage sets, sounds) - see below
    monsters.xml               Monster.war_elephant
    action_sets.xml            as_elephant (the elephant's clips)
    action_sets.xslt           adds the rider rows to vanilla's as_human_warrior
    action_types.xml           the act_elephant_* action types
    monster_usage_sets.xml     the "elephant" usage set that dispatches them
    items/                     elephant, howdahs, elephant armour, Dendra armour
    spnpccharacters_elephant.* the elephant troops (+ XSLT into the Aserai tree)
    howdah_troops.xml          the crew troops
    howdah_crews.xml           which crew rides in which howdah (read by the DLL)
    elephant_killer.xml        the Elephant Killer
    elephant_campaign.xml      campaign costs (read by the DLL)
    elephant_market.xml        which towns sell elephants (read by the DLL)
    module_sounds.xml          the elephant's sounds and the formation shout
    *.xml.disabled             parked experiments, documented in project.mbproj
  Assets/                      Modding Kit assets (meshes, clips, textures)
  AssetSources/                the FBX/PNG files those assets were imported from
  AssetPackages/, EmAssetPackages/   Kit package folders (keep them, even empty)
  RuntimeDataCache/            Kit-compiled caches the game loads
  GUI/WarElephantIcons/        formation icons (loaded at runtime by the DLL)
  ModuleSounds/                the sound files
  bin/Win64_Shipping_Client/   WarElephants.dll (built from src/)

src/WarElephants/              the C# source of WarElephants.dll
tools/                         Python / PowerShell / Blender tools (see below)
  rider/ howdah/ armor/        step-by-step pipelines, each with its own README
  probes/                      parked diagnostics, NOT built into the DLL
Haterade_codes/                third-party skeleton tools by haterade22 (MIT)

art/
  elephant_glb/war_elephant_RIDER_CANON.blend   THE MASTER SCENE: the 61-bone elephant,
                                                all its actions, and the rider
  elephant_glb/war_elephant_RIDER_ENGINE_RIG.blend, canonical_human.blend,
  elephant_glb/war_elephant_60bone_clean60_animset_2026-09-03_FOOTFIX.blend
                                                earlier stages the rider tools still read
  elephant_glb/source/african_bush_elephant.glb the original model (CC-BY 4.0, see credits)
  elephant_glb/Elephant.fbx, textures/          the source mesh and its textures
  bannerlord_export_reworked/war_elephant/      KIT-READY EXPORTS: mesh, animations, rider clips
                                                -> README_IMPORT.md says how to import them
  animations/, textures/, war_elephant_realistic.*   used by the legacy tools only
elephant_howdah/               the howdah's source FBX and textures, and for_kit/
elephant_armour/for_kit/       the lamellar armour, ready for the Kit (README_IMPORT.md)
sounds/                        the original recordings (tools/add_sound.py converts them)

ELEPHANT_HANDOFF.md            the full development record: every problem, cause and fix
ELEPHANT_RESEARCH.md           how Bannerlord creature mounts work (start here for engine questions)
build_patch.ps1                builds the DLL
deploy.ps1                     installs the module into the game
Fix Elephant Skeleton (watch).cmd   run while you work in the Kit (see Rules)
build.ps1                      LEGACY: the original procedural horse-rig pipeline
```

---

## How it fits together

### The engine side (XML)

Bannerlord reads some files natively, before the managed XML tables in `SubModule.xml`. Anything the
native side needs **must** be registered in `ModuleData/project.mbproj`: the action sets, the action
types, `monsters.xml`, the monster usage sets and `module_sounds.xml`. `monsters.xml` is registered
in both places, as the working mods we learned from do; the comments in `project.mbproj` say why
each entry is there.

### Where the rider sits

A mounted rider's pose **and position** come from a rider clip, bound in `as_human_warrior` to
whatever action the mount is playing. No Monster field moves him. Six were tried, and `rider_sit_bone`,
`rider_body_capsule_height_adder` and the rest are all inert. So:

1. the elephant has its own `act_elephant_*` action types (`action_types.xml`), dispatched by its own
   usage set (`monster_usage_sets.xml`, `monster_usage="elephant"`);
2. `as_elephant` binds them to elephant clips;
3. `action_sets.xslt` adds rows for the same types to vanilla's `as_human_warrior`, bound to the rider
   clips `rider_elephant_idle`, `_walk` and `_run`.

The rider clips weld the rider's pelvis to the elephant's `RigSeat` on every frame. They are built by
`tools/rider/4_export_anim_clips.py`, and their frame 0 is a neutral reference the engine differences
against (imported with Source 1 = 1). `ELEPHANT_HANDOFF.md`, "Problem 1", has the whole story.

### The C# side (`src/WarElephants`)

| file | what it does |
| --- | --- |
| `SubModule.cs` | entry point; adds the mission behaviours, applies the patches, owns the log |
| `ElephantCombatBehavior*.cs` | attacks, charge, momentum, pike counter, panic, sounds |
| `ElephantCrewBehavior.cs` | spawns and holds the howdah crews (floor, walls, navmesh deck) |
| `ElephantFormationBehavior.cs` | riders to formation 8; the "War elephants!" shout |
| `ElephantFormationUi.cs` | the formation's order-card, marker and setup-screen icons |
| `ElephantKneelBehavior.cs` + `ElephantHotKeys.cs` | the kneel: the rebindable key, and getting on and off |
| `ElephantCombatBehavior.Stab.cs` + `ElephantCrashPath.cs` | the rider stabs his own elephant; the crash and the men it throws |
| `ElephantMountPatch.cs` | Harmony: catches the player's mount and dismount and asks the kneel first |
| `ElephantEconomy.cs` | the War Elephant item category; the town market |
| `ElephantCampaignPatch.cs` | campaign speed, food, wage and upgrade costs |
| `ElephantSelfDamagePatch.cs` | the elephant takes no damage from its own blows; feeds the pike counter |
| `ElephantSiegeMountPatch.cs` | elephants keep their mount in sieges |
| `ElephantCrewDeathPatch.cs` | detaches a crewman from the howdah before the engine kills him; the cover its wood gives |

**Harmony patches are applied in `OnBeforeInitialModuleScreenSetAsRoot`, never in `OnSubModuleLoad`.**
Patching compiles the target method, and that can run game classes' static setup before the game has
loaded its data: patching in `OnSubModuleLoad` broke every character preview, and patching a `Team`
method at startup crashed every battle. Behaviours a module adds never get `OnBehaviorInitialize`, so
ours do their setup in `OnCreated` or their constructor.

---

## Building and checking

### The DLL

```powershell
powershell -ExecutionPolicy Bypass -File build_patch.ps1
```

It compiles every `.cs` in `src/WarElephants` with the .NET Framework's own `csc.exe`, so no SDK or
project file is needed. That compiler only knows **C# 5**: no `?.`, `$"..."`, `nameof`, expression
bodies or `out var`. Close the game first, because it locks the DLL. The game's install path is at the
top of the script.

### Before every launch

```powershell
python tools/preflight.py        # must end in "GO"
```

`preflight.py` is the gate. Every check in it exists because its failure once cost a crash: skeleton
data, bone names, clip flags, the rider clips' axes and reference frame, every mesh an item asks for,
the howdah crews, action-set parity and more. Also useful:
`tools/check_clip_flags.py`, `tools/check_usage_parity.py` and `tools/validate_xml.ps1`.

### Modding Kit work

Kit imports are done by hand. The steps are written down where the files are:

- elephant mesh and animations: `art/bannerlord_export_reworked/war_elephant/README_IMPORT.md`
- howdah: `elephant_howdah/for_kit/`, plus `tools/howdah/README.md`
- elephant armour: `elephant_armour/for_kit/README_IMPORT.md`, plus `tools/armor/README.md`
- rider clips: `tools/rider/README.md`, and the import settings in `ELEPHANT_HANDOFF.md`

**Import from `art/bannerlord_export_reworked/`, never from `Modules/WarElephants/AssetSources/`.**

---

## The tools

Run Python tools with Python 3. Scripts marked **Blender** run inside Blender
(`blender --background --python <script>`) or in a live Blender session through
`tools/blender_mcp_client.py`.

**Checks**

| tool | |
| --- | --- |
| `preflight.py` | is the module safe to launch? |
| `check_clip_flags.py` | gait clips must carry `quad_movement`, every other clip must not |
| `check_usage_parity.py` | our monster usage set against vanilla's horse set |
| `validate_xml.ps1` | XML against the game's schemas |
| `audit_elephant_exports.py` | the exported elephant mesh and all its animation FBXs |
| `elephant_formation.py` | explain, check or change the elephants' formation slot |

**Skeleton and mesh**

| tool | |
| --- | --- |
| `elephant_skeleton_transplant.py` | writes the skeleton's physics bodies and `Usage` into the compiled tpac. **Run after every Kit save.** |
| `Watch-ElephantSkeleton.ps1` | does that automatically while the Kit is open (`Fix Elephant Skeleton (watch).cmd`) |
| `elephant_dump_compiled_skeleton.py` | dumps the compiled skeleton to `elephant_compiled_skeleton.json` |
| `elephant_bind_check.py`, `fix_elephant_mesh_bind.py`, `elephant_rebind_mesh.py` | **Blender** for the last: check or repair the mesh's bind pose |

**Elephant animations**

| tool | |
| --- | --- |
| `elephant_live_export_60.py` | **Blender**: export every elephant clip from the master scene |
| `elephant_attack_run.py` | **Blender**: build the running attack (the charge's legs, the tusk sweep's head) |

**Rider**

| tool | |
| --- | --- |
| `rider/0_build_canonical_rig.py` … `rider/4_export_anim_clips.py` | **Blender**: rig, pose and export the rider clips (step 4 is the current exporter) |
| `rider_pipeline.py`, `rider_seat.py` | the rider pipeline end to end; the seat offset |
| `rider_animations.py`, `action_set_lib.py`, `rider_bindings.json` | which rider clip each elephant action plays |

**Harnesses, sounds and icons**

| tool | |
| --- | --- |
| `elephant_export_howdah.py`, `howdah/1-3` | **Blender**: the howdah, from FBX to a Kit-ready harness |
| `armor/1-7` | **Blender**: build, preview and export the lamellar armour |
| `add_sound.py` | convert, level and declare a new sound |
| `make_icons.py` | the formation icons from one picture |

**Libraries:** `fbx_read.py` (binary FBX reader), `fbx_prerotation.py`, `blender_mcp_client.py`.

**Legacy, kept for the record.** The first version of the mod was a procedurally generated elephant
on Bannerlord's horse skeleton. It was replaced by the 60-bone elephant (see `ELEPHANT_RESEARCH.md`
for why). `build.ps1`, `elephant.py`, `meshlib.py`, `skeleton.py`, `fbx_write.py`, `fbx_binary.py`,
`gen_xml.py`, `verify.py`, `render.py`, `make_viewer.py`, `blender_roundtrip.py`, `retarget_*.py`,
`render_*.py`, `inspect_*.py`, `refine_elephant_turns.py`, `test_horse_head_axes.py`,
`generate_elephant_action_set.ps1` and `gen_human_action_set.py` belong to that version.

**Third party:** `Haterade_codes/` holds haterade22's TAOM skeleton tools (MIT); its README explains
them. **Parked:** `tools/probes/RiderSeatProbe.cs`, see Known issues.

---

## Paths you must set

**The project folder** needs no setting: every tool finds it from its own location. The exception is
a Blender tool sent to a live Blender session as text (through `tools/blender_mcp_client.py` or
pasted into Blender's console), which has no file location. For that, set `WAR_ELEPHANTS_ROOT` to
the project folder; the tool stops with a message saying so if it is missing.

**The game folder** is assumed to be the default Steam one,
`C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord`. If yours is elsewhere,
change it in: `build_patch.ps1`, `deploy.ps1`, and in `tools/`: `action_set_lib.py`,
`check_usage_parity.py`, `elephant_formation.py`, `fbx_binary.py`, `generate_elephant_action_set.ps1`,
`preflight.py`, `skeleton.py`, `validate_xml.ps1`, `rider/0_build_canonical_rig.py`,
`rider/1_build_rig.py` and `rider/dump_canonical_skeleton.py`. haterade22's tools in
`Haterade_codes/` are his originals, unmodified, with his own default paths: read each one's usage
before running it.

---

## Known issues and open work

- **The rider sinks a little while the elephant moves.** He sits correctly when it stands. Ruled out:
  the clip pairing (rider walk with elephant walk, run with charge), the cooked frame ranges, the
  rider clips' `synch_with_horse` flag, and the clips themselves (the pelvis is welded to the seat on
  every frame). What is left happens only while the game plays the clips: the elephant's turn layer,
  gait blending by speed, or a steady offset (`SEAT_LIFT` in `tools/rider/4_export_anim_clips.py`).
  `tools/probes/RiderSeatProbe.cs` measures it in game: put it back in `src/WarElephants`, add it in
  `SubModule.OnMissionBehaviorInitialize`, rebuild and do one ride.
- **The head ram and trunk throw while moving** (Space and Q) have not yet been tested in game.
- `tools/armor/1_build_fitted_harness.py` loads `armoured-elephant/textures/ArmoredElephantTex.jpg`,
  which is not part of the project. The finished armour is in `elephant_armour/for_kit/`, so this only
  matters if you rebuild the armour from scratch.
- **Several trunk and body clips** (kneel, lying, death, idle alert, stomp) put the trunk tip or body
  partly below the floor.
- `ELEPHANT_HANDOFF.md` keeps the status of every feature in the table at its top. Some sections
  further down are history and were later corrected; the table and "CURRENT STATE" are current.

---

## Rules that cost us crashes

- Run `tools/preflight.py` before launching. Do not launch on anything but "GO".
- After **every** Kit save of the elephant mesh, run `tools/elephant_skeleton_transplant.py`, or keep
  `Fix Elephant Skeleton (watch).cmd` running. The Kit writes an empty skeleton every time.
- Only `war_elephant_walk`, `_charge`, `_stand_for_movement_data` and `_turn_left/right` may carry the
  `quad_movement` clip usage. A non-gait clip with it crashes every mount scene.
- Every clip a rider row names must be a real, loaded human clip, or the campaign map crashes the
  moment the elephant is equipped.
- Do not give the Monster a custom sound class: registering `physics_materials.xml` /
  `collision_infos.xml` crashed the game as soon as the player moved. It uses `bovine`.
- Apply Harmony patches late (see above), and never let an exception escape a mission tick.

---

## Licence

War Elephants is licensed under the
**[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/)**
licence. The full legal text is in [LICENSE](LICENSE). In plain words:

**You may** put the elephant in your own mod, change its models, animations and features, make armour,
howdahs or anything else for it, and share all of that.

**You must:**

- **Credit Black_Ap3x on the front page of your mod** (its main description, e.g. the Nexus or Steam
  Workshop page), with a link to this project and a note of what you changed. This is how I ask to be
  credited under section 3(a)(1)(A)(i) of the licence.
- **Keep it free.** No selling a mod that contains this work, no paywall, no paid early access or
  subscriber-only versions. (NonCommercial)
- **Share your changes the same way.** Anything you make from this project — a changed elephant,
  armour built on its files, edited code — must be released under CC BY-NC-SA 4.0 too, so the next
  modder can build on yours. (ShareAlike)

**Not covered by this licence**, because it is not mine to license:

- `Haterade_codes/` — haterade22's tools, MIT licence (`Haterade_codes/LICENSE`).
- The original elephant model, `art/elephant_glb/source/african_bush_elephant.glb` — planeta-elefante,
  CC BY 4.0. Credit them too when you use the elephant.
- Anything taken from Mount & Blade II: Bannerlord or its Modding Kit, which belongs to TaleWorlds
  Entertainment.

---

## Special thanks

**[planeta-elefante](https://sketchfab.com/planeta-elefante)**, for the elephant itself. Every war
elephant in this mod is built on their model
["African Bush Elephant"](https://sketchfab.com/3d-models/african-bush-elephant-a0f877427dcf492a8dc7bcac4751f0a8),
shared on Sketchfab under [CC BY 4.0](http://creativecommons.org/licenses/by/4.0/). Without a model
of that quality to start from, there would be no mod.

**[haterade22](https://github.com/haterade22)**, for making his Bannerlord total conversion
[TAOM](https://github.com/haterade22/TAOM) open source and for giving me his tools. His skeleton tools
(`Haterade_codes/`) solved the problem that had stalled this mod for days: the Modding Kit gives no
reliable way to fill in a custom skeleton's physics data, and his code does it. TAOM's documentation on creature mounts is
also where the 60-bone elephant design comes from. He did not have to share any of it.

---

## Credits and licences

- **The mod, its code, tools, troops and edits:** Black_Ap3x, licensed CC BY-NC-SA 4.0 (see
  [Licence](#licence)).
- **Elephant model:** "African Bush Elephant" by planeta-elefante, licensed CC BY 4.0 (links above).
  Changed for this mod: re-rigged onto a 60-bone Bannerlord skeleton, re-animated, and re-exported
  for the game. The original is `art/elephant_glb/source/african_bush_elephant.glb`.
- **Skeleton tools:** `Haterade_codes/` by haterade22, from TAOM, MIT licence
  (`Haterade_codes/LICENSE`), copied unmodified.
- **Harmony** by Andreas Pardeike, a dependency (installed separately).
- Mount & Blade II: Bannerlord, the Modding Kit and the game data this mod builds on belong to
  TaleWorlds Entertainment.
