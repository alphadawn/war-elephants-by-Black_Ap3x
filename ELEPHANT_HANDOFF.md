# War Elephant Handoff

Date: 2026-09-05 (supersedes all earlier versions)
Workspace: the project folder (this repository)

---

# CURRENT STATE — 2026-09-05

**Read this section before the older ones.** Several claims further down this
file are now known to be wrong, and they are called out below.

## Where the mod actually is

The elephant renders, spawns, is rideable, moves, turns and can be killed. Three
visible defects remain. The hardest of them, controlling the rider, was cracked
on 2026-09-05.

| # | Problem | Status |
| --- | --- | --- |
| 1 | Rider position on the elephant | **SOLVED 2026-09-06**, see Problem 1a. The clip is read relative to frame 0, and the translation is Z-up while the rotations are baked. `tools/rider_seat.py` owns it |
| 1b | Rider's POSE mangled once placed | **SOLVED 2026-09-07**, see Problem 1b. Build the rig from the COMPILED skeleton and retarget by aiming bones at their children. `tools/rider_pipeline.py` runs the whole chain |
| 1c | Two human rigs, and the one with the mesh could not play the clips | **SOLVED 2026-09-09**, see Problem 1c. `ENGINE_HUMAN`'s own rest rebuilt from the compiled skeleton and grounded; `CANON_HUMAN` deleted. The pelvis is welded to `RigSeat` and the body now resists it. Awaiting a re-import of the three rider clips |
| 2 | Feet sink into the ground, body janky | **SOLVED 2026-09-11, confirmed in game.** Found by the user in the Kit viewer: the mesh was drawn below its own skeleton, because the mesh FBX was bound in a different pose (front foot 1.207 m under the floor) from the one its bones were exported in. See "Problem 2 — THE REAL CAUSE". Check or repair with `python tools/fix_elephant_mesh_bind.py`; preflight 7b guards it. Still open: eight clips put the trunk tip or body 0.17-0.69 m below the floor (kneel, lying, death, idle_alert, stomp) |
| 4 | Collision, attack knockback, charge crush (2026-09-11) | **BUILT, NOT YET TESTED IN GAME.** Collision: the body capsule sat at z 2.81 (1.91-3.71 m), above a man's 0.43-1.92 m, so infantry walked under it; moved to z 1.55 r 1.00 (0.55-2.55 m) in `monsters.xml`. Attack and charge: `src/WarElephants/ElephantCombatBehavior.cs`, a plain MissionBehavior (no Harmony). Space plays `act_horse_rear` = `war_elephant_attack_stomp`, which is really a TRUNK SWIPE (tip 4.25 m ahead at frame 21/55; the feet lift 7 cm): everyone within 2 m of the head in the front half-circle is knocked back and down, 55 damage, once per swing. Charge: above 3 m/s forward, everyone in a 1.0-3.4 m by 2.8 m box ahead is crushed for `MountChargeDamage x 4 x (speed / 5)^2`, knocked down, riders dismounted, horses made to rear. Friends included; only the elephant and its rider are spared. All numbers are constants at the top of the file. **Every kill crashed the game** (a peasant, a looter by swipe, a looter by charge) — **our bug, FIXED and CONFIRMED in game 2026-09-12 (charging and swiping bandits, kills included)**, read out of the dump with WinDbg + SOS (`!pe`): `InvalidOperationException: Collection was modified` in `List.Enumerator.MoveNextRare` ← `ElephantCombatBehavior.OnMissionTick`. The tick walked `Mission.Agents` and struck people while walking it; a lethal blow removes the dead agent from that list and the enumerator threw, outside the try/catch that sat inside the loop. Fixed by copying the elephants out first, and the whole tick is now wrapped so nothing of ours can reach the game. (Blows also go through the private `Mission.RegisterBlow` the game's own charge uses, by reflection — adopted as a wrong guess at this crash, kept because it is the correct path.) **To read any future .NET crash:** `WinDbgX.exe -z "<dump>" -c ".logopen <log>; .exr -1; .loadby sos clr; !pe -nested; !clrstack; .logclose; qq"`. **Charge damage** is now the game's own formula (`ComputeBlowMagnitudeFromHorseCharge`: closing speed² × `MountChargeDamage`, which is ~0.25 here, not the item's 60) × 20: ~45 at 3 m/s, ~600 at the 10.9 m/s gallop; the first version was 6× weaker than a horse. **Civilian scenes** (anything but Mission.Mode Battle/Duel/Stealth with combat on): blows still throw people but do **0 damage** — a swipe killing an Aserai Peasant in a village crashed the game. **Never touched anywhere:** children and teenagers (Age < 18) and non-Mortal agents. **Camera:** the game places the mounted camera at `(rider_camera_height_adder + capsule top) + rider crouch eye 1.10` (read out of `MissionScreen.UpdateCamera`), so lowering the capsule dropped it 1.16 m; `rider_camera_height_adder` is now 1.60, camera about 5.25 m, just above the rider's head. Gallop + rider run animation confirmed working in game |
| 2b | **TEMPORARY test redirect in `action_sets.xml`** | 30 rows of `look_left/right`, `idle_alert`, `kneel_down/up` point at `walk` / `idle` because those five clips' skeleton animations are not imported yet. **Undo before release**: import them, re-point (look clips Source 1 = 0, Source 2 = 0), restore from `action_sets.xml.pre_test_redirect.bak`. The comment above `as_elephant` explains it |
| 3 | Turning does not move the legs, only the head | **SOLVED 2026-09-13, CONFIRMED IN GAME** (the user: "worked really well"). Standing turns play the pivots `war_elephant_turn_left/right` (movement actions; quad_movement + step points). Turns while walking or charging play `war_elephant_walk_turn_*` / `war_elephant_charge_turn_*` on the upper-body layer, set up like vanilla's `horse_*_turn_*_head` (read in the Kit): `client_prediction` + `synch_with_movement` + `cyclic`, NO clip usage, blend in 0.6 / 0.45. See "Problem 3" |
| 18 | Dendra panoply (Mycenaean bronze armour) added as three items (2026-09-19) | **FILES IN, NOT YET IMPORTED IN THE KIT.** Made and baked in `armor_pieces-ER_mod` (`tools/bake_armor.py`). `Assets/human_armor/`: `dendra_armor_helmet`, `dendra_armor_cuirass` (with the linen tunic), `dendra_armor_greaves` (with sandals) -- one FBX, one material (named like the mesh) and `_d/_n/_s` PNGs each. Items in `ModuleData/items/dendra_armor.xml` (HeadArmor / BodyArmor / LegArmor, `Culture.empire`, `is_merchandise="false"` until seen in game); the ER edition overlays it with `Culture.hellenic` (`variants/ER_war-elephants/ModuleData/items/`). **Preflight 7c fails until all three are imported and Saved with Skinning on** (entries added to `MESH_MATERIALS`). Kit steps: `armor_pieces-ER_mod/for_kit/README_DENDRA.md`. After the Kit save, run `elephant_skeleton_transplant.py` as after any save, then `make_er_variant.py` |
| 17 | War elephants as their own formation, with the user's icon and "War elephants!" shout (2026-09-13) | **CONFIRMED IN GAME 2026-09-13** (the user: "worked great"), after six builds: elephant riders in formation 8; the user's icon on the order card, the battlefield marker and the order-of-battle (setup) screen; the shout on the setup screen (3D, from the player) and in battle (2D, no slow-motion fade). Tested in the base edition; the ER edition rebuilt with it. Lessons: patching `Team.RearrangeFormationsAccordingToFilter` at startup broke `MovementOrder` and crashed every battle; a module's behaviour never gets `OnBehaviorInitialize`; the order menu's slow motion fades mission sounds; `PlaySound2D` refuses module sounds. See "War elephants as their own formation". Elephant riders spawn in formation 8 (class HeavyCavalry, unused by vanilla, Eagle Rising and RBM) through the game's own `Mission.GetAgentTroopClass_Override`; the order of battle is stopped from sorting them back into cavalry; the formation's order card and battlefield marker show the user's icon (`art/War_elephant_icon.png`, loaded from PNG at runtime, no Kit step); selecting it plays one of the user's five "War elephants!" recordings (3 male, 2 female, by the speaker) instead of "Cavalry!". `src/WarElephants/ElephantFormationBehavior.cs`, `ElephantFormationUi.cs`. See "War elephants as their own formation" |
| 16 | Elephant footsteps instead of horse hooves (2026-09-13) | **FOOTSTEPS CONFIRMED IN GAME; the hooves come from the Monster's sound class, not the flag.** Our own class `war_elephant` (`collision_infos.xml`) CRASHED THE GAME natively the moment the player moved in a battle (2026-09-13 18:12); reverted, the file parked as `collision_infos.xml.disabled`. Then vanilla's `camel` class: the user found its padded steps "so annoying". **The crash's cause, found: the class was never DECLARED** (Native's `physics_materials.xml` lists every class) **and had no voice definition** (voices are keyed by class). **Rebuilt as three files, `war_elephant` again: CRASHED AGAIN the same way, at the first step. Reverted to `camel`, all three files parked as `*.disabled`.** Camel's steps cannot be made quieter for the elephant alone (a class is shared). **Now vanilla's `bovine` (cow) class, whose footstep sounds are missing from the game: CONFIRMED IN GAME 2026-09-13, "this is perfect"** — no crash, only the user's footsteps. The engine played horse hooves because the gait clips carry `make_walk_sound` and the Monster's sound class is `horse`; engine footsteps only take `event:/` sounds. The user's walk and run loops (`sounds/elephant_walk.ogg`, `elephant_run.ogg`) now play from code, one looping sound per elephant; the user unticks `make_walk_sound` on `war_elephant_walk` and `war_elephant_charge`. See "Elephant sounds" |
| 15 | Elephant sounds (2026-09-13) | **BUILT, NOT YET TESTED IN GAME.** The user's three recordings (`sounds/`: attack, hit, death) as mono copies in `ModuleSounds`, declared in `ModuleData/module_sounds.xml`, registered in `project.mbproj`, played from `ElephantCombatBehavior.Sounds.cs`: the trumpet on every attack, charge start and panic, the hit sound on hits it flinches from, the death sound on its death. See "Elephant sounds" |
| 14 | Attacks on the move, AI attacks, shrug-off (2026-09-13) | **CONFIRMED IN GAME 2026-09-13** (fourth test, the user: "working great"): the player's and the AI's attacks, attacks holding through hits, and horses, camels and elephants now taking damage. Space while moving now does a running tusk attack instead of a jump (our code clears the Jump flag before the engine sees it); AI riders attack by themselves when an enemy on foot is within reach; hits under 35 damage, and any hit while the elephant attacks, no longer make it flinch. The running attack plays a new clip, `war_elephant_attack_run` (charge body and legs, tusk-sweep head and neck), built in Blender and imported. See "Attacks on the move, AI attacks and shrug-off" |
| 13 | The rider bobs while the elephant stands (2026-09-13) | **IMPORTED AND BOUND 2026-09-13, CONFIRMED IN GAME.** The user imported `rider_elephant_idle` (frames 1-41, 1.667 s, the walk clip's flags). Its first save again left a 0-byte cache temp; a Kit restart compiled `0C97C712-9646-4ADF-A557-34A1F8B7AB5F.rdc` (10,786 bytes). The stand and idle slots now play it (5 rider rows). History: Every rider standing and idle slot plays `rider_elephant_walk`. `rider_elephant_idle.fbx` exists (`AssetSources/animations`, made with walk and run on 2026-09-11 20:36; preflight 6a-6h pass on it) but was never imported as a clip. Import it like walk and run, **from `art/bannerlord_export_reworked/war_elephant/rider/`** (a byte-identical copy; never import from `AssetSources/`, see "Accident and recovery"): Source 1 = 1, Source 2 = its last frame, **41** (read from the FBX's `LocalStop` at 24 fps; the same read gives walk 61 and run 43, their clips' Source 2), "Convert to Z-up" off, flags `synch_with_horse`, `cyclic`, `allow_head_movement`, blend in 0.3, no clip usage. Then the stand and idle slots go to `rider_elephant_idle` (`tools/rider_bindings.json`, `python tools/rider_animations.py --apply`) |
| 12 | Charges knock mahouts off neighbouring elephants (2026-09-13) | **FIXED WITH THE USER'S OPTION C, CONFIRMED IN GAME 2026-09-13.** Nobody sitting on an elephant can be hit by an elephant's charge or swipe, and elephants on the same side never hurt each other; enemy elephants still collide. The crush zone is a box on ground positions. A mahout sits forward on his elephant's neck, so his ground position can be inside another elephant's box while his elephant's is not. 15:04 test: 11 of 29 charge blows hit `War Elephant Rider`s, none their elephants; 2 died. See "Charges hit other elephants' mahouts" |
| 11 | Standing still, the elephant walks in place (2026-09-13) | **FIXED WITH A NEW STANDING CLIP 2026-09-13, CONFIRMED IN GAME** (`war_elephant_stand_for_movement_data`: vanilla's standing-clip settings on the idle's animation). Standing is pace 1 with no direction, which dispatches `act_*_stand_for_movement_data`, and `as_elephant` binds that to `war_elephant_walk`. Vanilla binds a dedicated clip, `horse_stand_for_movement_data`. `war_elephant_idle` cannot stand in: it has no `quad_movement` and its step points are unset, which is the 2026-09-02 crash. See "Standing still walks in place" |
| 10 | Riding flat out looked like a fast walk (2026-09-13) | **FIXED IN THE KIT 2026-09-13 14:23, CONFIRMED IN GAME.** Each gait clip's `quad_movement` usage carries a speed range, and nothing covers 1.9 to 8 m/s (walk 0.1-1.9, charge 8-14.1, horse values). With W held the elephant tops out at 7.4, so the game plays the walk clip about 5x too fast; only a gallop (10.9 m/s) reached the charge clip. Changed in the Kit, on `war_elephant_charge`: 8.5 -> 7.4 and 8 -> 1.9 (read back from the tpac). Trot's action rows now also play the charge clip (body and rider); on its own that only gave one cycle of it. See "The gait gap" |
| 9 | Charge momentum, pike counter, panic (2026-09-13) | **BUILT, NOT YET TESTED IN GAME.** Charge damage capped at 100 against people and 150 against mounts, and scaled by a momentum each victim uses up, nearest first; everyone is still thrown. Pikes are the counter: 3 pike stabs on the elephant within 10 s break a charge, 6 make it panic. So does its rider's death. A panic lasts 90 s at riding 0 down to 25 s at riding 300, in runs of about 10 s in random directions, trampling anyone. `src/WarElephants/ElephantCombatBehavior.Panic.cs`. See "Charge momentum, the pike counter and panic", including five things only a test can prove |
| 8 | Elephant killed by its own charge under RBM (2026-09-13) | **FIXED, CONFIRMED IN GAME 2026-09-13.** RBM sends a share of every mount charge (and of every blunt blow with no weapon) back to the attacker, up to 2000 damage against the elephant's 900 hit points. `src/WarElephants/ElephantSelfDamagePatch.cs`, a Harmony prefix on `Agent.HandleBlow`, drops any blow on a `war_elephant` owned by that same elephant; another elephant's blows still land. It is applied in `OnBeforeInitialModuleScreenSetAsRoot`. Applied in `OnSubModuleLoad` it broke the pose of every character in the inventory and party previews. See "The elephant's own blows no longer hurt it" |
| 7 | Eagle Rising edition, `ER_war-elephants` (2026-09-12) | **1:1 COPY, PLAYED 2026-09-12/13 WITH RBM, NO CRASH** (battles with crews; party and inventory screens with the elephant equipped). `python tools/make_er_variant.py` copies `Modules/WarElephants` verbatim to `<game>/Modules/ER_war-elephants`. Only `SubModule.xml` (Id and Name) and `ModuleData/howdah_troops.xml` differ: the same three crew troops, same ids, in Eagle Rising gear and faces (`variants/ER_war-elephants/`). **Rebuild after any change to War Elephants.** Never enable both. The first build carried extras the user did not ask for (a slinger howdah, a re-geared rider, launcher metadata, filtered files); removed. That build crashed on equipping the elephant in the inventory: the known native crash in `CharacterTableau.AdjustCharacterForStanceIndex` (`comiss xmm6,[rax+10h]`, rax 0), the same as the 2026-09-02 equip crash; cause not yet found |
| 6 | Howdah crews, two soldiers fighting from the tower (2026-09-12) | **WORKING — CONFIRMED IN GAME (build 8, user: "better").** Full write-up: "Howdah crews — two soldiers fighting from the tower" below. **Crews and crew troops are now XML** (`ModuleData/howdah_crews.xml`, read every battle; `ModuleData/howdah_troops.xml`, registered in SubModule.xml), with a fourth example howdah `war_elephant_howdah_mixed`; preflight 7d checks them (negative-tested against a broken file). The XML loading is built but not yet run in game. Test 8: 70 s of fast downhill runs and hard stops, both men aboard to the end, 15 javelins thrown, 3 falls all recovered; the walls leak (88 put-backs, mostly out the back wall under acceleration), caught every time. History of the build follows. **BUILD 8 (WALL ESCAPE RECOVERY).** Test 7 (log + screenshot, pike howdah): the invisible walls held until the elephant braked hard going downhill (9 -> 2 m/s); the javelin man, pressed against the right wall (centre 0.32-0.34, furthest 0.48), came out through it sideways at floor height (logged FELL at 1.21 m across, -0.02 m up). The recovery lifted him (gravity off: mode 8, the falling pose) towards his spot INSIDE — and the new wall blocked the lift: he hung outside at x 0.92-0.97 for the rest of the battle. Build 8, two layers: a man whose centre passes 0.55 m (inside the walls it cannot pass 0.31) is put back inside at once by teleport onto the solid floor (teleports failed in test 1 only because there was nothing solid to land on); and while anyone is being lifted the walls' physics is switched off (`SetPhysicsState`), back on once everyone is aboard. The report adds put-backs and wall state. Earlier: **WORKING (TEST 6, user: "works as intended and they fire at enemies"); BUILD 7 (INVISIBLE WALLS).** Test 6: with no steering both men stayed aboard and fired. Left over: they sometimes stood part-way through the tower's walls — nothing solid was there (the howdah's wood is an item mesh with no physics) and the navmesh deck let a man's centre reach 0.50 m, while a man is 0.37 m wide and the inner walls are 0.705 m out. Build 7: four invisible vertical quads at +-0.68 m, 1.25 m high (the real walls are 1.07 m), the same kind of body as the floor (`AgentOnly | Moveable | TwoSided`, no `HasSteps`, so nobody steps over and missiles still pass), on their own entity moved every tick; the deck shrunk to +-0.30 m (0.68 - 0.37) so the AI stops at the wall instead of pushing into it; spawn spots +-0.28. The report adds each man's furthest reach from the centre. Earlier: **SOLID FLOOR WORKS — AN ARCHER SHOT (TEST 5).** Test 5 (log + screenshot): the man on the solid quad with gravity on was in movement mode 1 (Land) and SHOT — 11 releases, arrows 41 -> 38. The other "endlessly falling" man was lost to the edge clamp, not the floor: every "drop" was 1.53 m across but only -0.05..-0.25 m down, 0.1-0.2 s after `SetTargetPosition` took hold at the front edge. **`SetTargetPosition` on a man standing on a moving floor makes him walk to that point instead of ride; at 6 m/s the elephant left him 1.5 m behind.** The code called that a fall, and after three kept his gravity off for good — mode 8 (NoPhysics), the falling pose, no shooting. Build 6: nothing steers an aboard man; navmesh deck +-0.50 m keeps him in; solid floor +-0.85 m (under the walls) so the deck's edge always has floor under it; only a real fall (1 m down, or off the floor) re-lifts him, with no give-up. Earlier: **TEST 4 FOUND WHY THEY DO NOT SHOOT.** Test 4 (log + user, archers and javelins): the deck scale works (probes: walkable at 0.5 m, none at 0.9 m). The gravity-ON man fell through the navmesh deck 3 times in 2 s — a navmesh does not hold anyone up (the user saw him "endlessly falling"). With gravity off: 49 windups, 48 ABORTED about 0.12 s in, steered or not, target in any direction (so not the clamp, not the rider); the single release was a javelin used in melee (ammo unchanged). **A gravity-less agent cannot finish a ranged attack** — the archers loosed nothing. Build 5 gives them something solid, copied from War Sails' plank bridge between ships: `ReplacePhysicsBodyWithQuadPhysicsBody` on an empty entity, material `wood_nonstick`, flags `AgentOnly | HasSteps | Moveable | TwoSided` (0x200814; missiles pass through), Disabled bit cleared — an invisible 1.32 m square on the floor, moved every tick. The net lift still brings them up; once aboard their gravity comes back and they stand on it. The log adds each man's movement-mode bits. Earlier: **CREW STAY ABOARD (TEST 3); THEY DO NOT THROW.** Test 3: both men lifted, aboard and on the deck for the whole 80 s battle, but ammo stayed 5/5/5/5 — no javelin ever released; the user saw windups that stopped. Both men sat at 0.44-0.45 m, on the old 0.45 m clamp, so the clamp flipped `SetTargetPosition` / `ClearTargetFrame` every tick — prime suspect for cancelling the windup; second suspect gravity-off. Build 4: deck scaled to the floor (1.2 x 1.2 m, via the deck entity's scaled frame; the log probes past the edge to show whether the engine honours it), clamp with a dead band (hold past 0.65, let go inside 0.50), A/B on gravity (man 1 gravity ON once aboard, falls back to off after 3 falls; man 2 off), and `crew throw:` lines for every windup / release / abort with state, target bearing and whether the rider is in the line. Earlier: **TEST 2 FOUND THE WAY.** Test 2 (log + user): the NET man lifted in 0.6 s and then stood on the DECK's navmesh faces (group 1000054) at 0.00 m from the floor for the whole battle, through 11.8 m/s gallops, moving freely in the square, and threw his javelins; the DECK-only man (gravity on, not pinned, teleported) never got up, and each 2 s put-back landed him on the other man's spot and knocked that man out of his throw (seen by the user). Build 3: everyone gets the net lift onto the deck, then only their height is held (free to turn and aim), no teleports anywhere (a dropped man is lifted again), `BehaviorValueSet.DefaultDetached` (native's set for soldiers out of formation), and the log reports ammo per slot so a throw is visible. Test 1 findings follow. **TEST 1 FAILED ON HEIGHT.** Test 1 (log): pinning WORKS (both men `attached`, carried with the elephant) but SpawnAgent put them on the ground 4.3-4.7 m under the floor and they stayed there; the put-back teleported them every tick (4,700 times in 14 s) and they landed on the ground every time; our own charge killed both because `IsCrew` read a `Current` set in `OnBehaviorInitialize`, which never ran (now set in the constructor). Build 2 tests two ways at once, one man each: **DECK** — Native navmesh prefab `ballista_a` (one flat 2.6 x 3.2 m quad, decoded from `NavMeshPrefabs/ballista_a.bin`) imported and attached to an invisible deck entity under the floor, faces refreshed every tick, exactly how War Sails carries sailors on ships (`ImportNavigationMeshPrefab` + `AttachNavigationMeshFaces` + `UpdateAttachedNavigationMeshFaces`); **NET** — the boarding net's full target frame every tick, no teleport. The log's `crew deck` and `crew report` lines give face groups, height, parent entity and the face each man stands on. Original description of the idea follows: Three more HorseHarness items on the same mesh: `war_elephant_howdah_javelins` (2 x four stacks of javelins), `_archers` (2 x bow, two quivers, sword), `_pike` (pike + javelins). `src/WarElephants/ElephantCrewBehavior.cs` spawns the crew in a fight, for a ridden elephant only, and keeps them up with **War Sails' boarding-net trick**, read out of `TaleWorlds.MountAndBlade.ClimbingMachine`: gravity off (`Agent.SetExcludedFromGravity`), pinned to an entity (`Agent.SetForceAttachedEntity`), height steered each tick (`SetTargetZ`). The entity is an invisible anchor moved every tick to the howdah floor = `elephant.Frame x RigSpine2_023 x FloorOnSpine` (the tower is 100% weighted to that bone; the offset comes from the compiled rest, which the howdah rig's rest matches exactly). Free inside a 0.9 m square, steered back at its edge, **put back** by teleport if found far off (logged every time — it should not fire). Item collision would not have worked: worn items have no physics. The crew's origin (`CrewAgentOrigin`) reports the rider's party and records nothing, because `BattleObserverMissionLogic` hands every agent's party to the scoreboard unchecked and every campaign consumer skips a troop not in the roster (checked: `AddTrackedTroop`, `CheckUpgradedCount`, SandBox `OnAgentRemoved`). The swipe and charge skip the crew; when the elephant dies they are unpinned and drop. The test troop `war_elephant_rider` now wears the javelin howdah. **Open:** whether the engine carries pinned agents with a script-moved anchor (the log's `crew report` lines answer it: `attached`, offsets, put-back count); whether the pike reaches anyone from 4 m up; TAOM's crew-sliding warning (`ELEPHANT_RESEARCH.md`) |
| 5 | Howdah (wooden tower + carpet), a HorseHarness (2026-09-12) | **IMPORTED AND CONFIRMED IN GAME 2026-09-12.** See "The howdah — a harness on our own skeleton". The user's `elephant_howdah/er_elephant_howda_1a.fbx`, previewed in Blender on all 11 elephant clips with the rider: the tower stays rigid and the rider is 34 cm clear of it at the closest. Fixed on export: 25 carpet vertices had NO weights (left behind as the elephant moved: spikes up to 18x on the neck pad, a jagged rump corner in the swipe), 40 vertices had a 5th weight, and the armature was called `elephant_skeleton.001`, the elephant's own name, renamed `elephant_skeleton_notused_howdah` so the Kit cannot register a second skeleton over it (native precedent: `horse_skeleton_notused` and `camel_skeleton_notused` in `skeletons.tpac`). `tools/elephant_export_howdah.py` exports from the live Blender and verifies bones, order, Lcl, bind and weights against `war_elephant_body.fbx`. Output and Kit steps: `elephant_howdah/for_kit/`. Item `war_elephant_howdah` (family_type 1, Leather) is in `elephants.xml`, and **preflight 7c blocks a launch until its mesh and both materials, Skinning on, are in Assets**. family_type stays 1 because `TaleWorlds.MountAndBlade` hands it to the native AI as `AiSpeciesIndex`; the side effect is that the inventory also allows the howdah on a horse. In game: `campaign.add_item_to_player_party war_elephant_howdah` |

The character tableau crash on equip is bypassed rather than fixed; **Custom
Battle** with the `war_elephant_rider` troop avoids it.

The campaign map crash is a **different** matter and was misdiagnosed for hours.
It is not the old `MBMapScene.TickVisuals` fault. It is
`MobilePartyVisual.AddCharacterToPartyIcon` reading null because a rider row
named a clip that will not load. Cause and cure are under Problem 1 below.
Do not assume a map crash is the old pre-existing one: take the dump and read
the stack. The dump prompt must be answered **Yes** or nothing is written.

## Problem 1a — the rider's POSITION (SOLVED 2026-09-06)

**We can now put the rider anywhere on the elephant.** Read this before touching
rider placement again; most of what the rest of this document says about it is
wrong and is corrected here.

### The three rules

**1. The clip is read RELATIVE TO ITS FIRST FRAME, rotations included.**

This is the whole thing. Frame 0 is a reference frame, and what the engine
applies is the DELTA from it. A constant offset written onto every frame,
frame 0 included, differences out to exactly nothing.

That is why six separate attempts at a seat offset changed nothing at all: the
offset was never being discarded, it was being cancelled. It also explains why a
few centimetres of deliberate sway produced no translation track in the cooked
clip. The deltas were tiny, so there was effectively nothing to store.

Frame 0 must therefore be the **neutral bind pose**: identity rotations and no
pelvis offset. It used to carry the full seated pose, which cancelled the seated
pose exactly the way it cancelled the seat offset. Only a few degrees of pelvis
roll and elbow flex survived, so the rider arrived limp and folded, with what
looked like broken legs, arms and neck. He was never in our pose at all.

With frame 0 neutral, its rotations turn out to be precisely the reference rig's
PreRotation values, because that is what Blender bakes into Lcl Rotation:

    bip01_l_thigh_1   [-38.3, 3.7, -85.3]   identical to the reference
    bip01_l_calf_2    [-18.2, 2.6,   1.8]   identical to the reference
    bip01_spine_9     [ 90.0, 1.8,  90.0]   identical to the reference

Preflight 6g fails if frame 1 is under 10 degrees from frame 0 on the hips,
knees or spine, which is the signature of the pose cancelling.

**CORRECTION 2026-09-07.** An earlier version of this section claimed the
missing PreRotation "was never the bug". That was wrong. Frame 0 being the bind
pose is necessary but not sufficient: the rider's bone BASIS is also wrong, and
that is a separate defect. See Problem 1b.

Verified against the working warg, decoded out of
`Alliance.Wargs/AssetPackages/pack0.tpac`:

| clip | source1 | source2 |
| --- | --- | --- |
| `rider_warg_forward_walk` | 1 | 29 |
| `rider_warg_idle` | 2 | 101 |
| ours, before the fix | 0 | 60 |

**Every warg rider clip excludes frame 0.** Ours did not.

So: frame 0 holds the rider at the grounded engine reference with NO seat
offset, the ride occupies frames 1 onward, and the Kit imports with
**Source 1 = 1** so the reference frame is never played.

**2. The translation is read in the mount's Z-UP space. The rotations are not.**

Our exporter bakes a -90 X rotation into the bone data so the ROTATIONS land in
the same basis as `modding_resources/skeletons/human_skeleton.fbx`. That bake
must NOT reach the translation.

Proven in game. With the reference frame in place the rider moved for the first
time, and he moved the wrong way:

    delta written   (0, +3.2227, -0.9544)   meaning up 3.22, forward 0.95
    where he went                            forward 3.2, down 0.95, on the
                                             ground in front of the trunk

Our Y, meant as up, was read as forward. Our Z, meant as forward, was read as up.
Swapping them put him on the animal. The delta is now built directly in
Blender's own frame, Y forward and Z up, with no bake applied:

    seat 0.955 forward, 4.160 up; pelvis rest 0.915 up
    delta = (0.002, +0.93 forward, +3.25 up)

**3. The offset lives in the clip, not in the Monster XML.**

`rider_sit_bone` is not the lever and never was. Ours resolves correctly: the
compiled skeleton has 61 bones and every index the game logs reconciles exactly
(`RigPelvis_03` 2, `RigLBLegAnkle_06` 5, `RigChest_025` 12, `RigHead_039` 19,
`RigRFLegAnkle_091` 59, `RigSeat` 60). The documented -1 failure, which seats the
rider at the WORLD origin, is not our case.

### The Kit's FBX Import Settings matter as much as the export

The import dialog reports the file's own header before you press Import. For our
rider clips it says:

    Up axis : z          Coord. system : Right handed      Unit : centimeter
    Model(32)  AnimationCurveNode(96)  AnimationCurve(288)

**Our FBX already declares Z-up, so "Convert to Z-up" must be OFF.** Leaving it
ticked converts a file that is already Z-up, which is a second 90 degree
rotation about X and mangles the rider in game while leaving the placement
roughly right.

The elephant's own clips survive this because the mesh AND its animations were
imported with the same setting, so both sides of that rig agree. The rider
cannot do that: it binds to TaleWorlds' human skeleton, which we did not import.

Settings for an animation-only clip:

| setting | value |
| --- | --- |
| Convert to unit | m |
| Convert to Z-up | **OFF** |
| Import meshes | off |
| Import skeletons | off |
| Import skeletal animations | **on** |
| Import morph animations | off |
| Import physics shapes | off |
| Remove physics shape type names | off |
| Order polygons by 2nd UV | irrelevant, no meshes |

Statistics worth sanity-checking in that same dialog: Model(32) is the 28 real
bones plus the root and 3 nub helpers, and AnimationCurve(288) is 96 curve nodes
times xyz. If those numbers change, something changed in the export.

### Use the tool, do not hand-edit

`tools/rider_seat.py` owns this. It computes the delta, applies it, re-exports
and verifies the axes. See its `--help`.

### What this cost, so nobody repeats it

Inert, with evidence, all of it tried before the real cause was found:
`rider_body_capsule_height_adder`, `body_capsule` z, `standing_pelvis_height`,
`mount_sit_bone_scale`, the seven `rein_*` attributes, `pelvis_bone` pointing at
bone 0, three different `rider_sit_bone` values, the clip's rest pose, and
`displace_position` (all 43 vanilla clips carrying it are falls and deaths, no
seated riding clip has it).

Also true and still worth knowing:

- The Kit emits **rotation-only** clips for everything we import. Every record in
  every cooked `_geo.tpac` is stride 16, a float4 quaternion; stride 12 would be
  translation. The seat offset survives as the delta described above, not as a
  translation track.
- The engine's rider skeleton is **28 bones**, stored under its root node's name
  `bip01_notused`, with unsuffixed names. The trailing `_N` in the reference FBX
  IS the bone index, and all 28 line up in order. The 3 `_nub_notused` helpers
  are dropped on compile, so our 29 cooked tracks (28 + root) is correct.
- Our clips carry `PreRotation` on 0 of 31 bones where the reference carries it
  on 31 of 31. Composed orientation is identical either way. Tracked by preflight
  6c. **This is the leading suspect for the mangled pose**, which is a separate
  problem from position.

## Problem 1b notes — where the pose is NOT being lost

Checked on 2026-09-07, so nobody re-checks them.

**The blend to FBX export is faithful.** Composing the FBX hierarchy by hand,
with no Blender importer involved, and comparing against the pose applied
directly from solved_angles_canonical.json:

    frame 0 (bind)   matches the .blend to 0.000009 m
    frame 1 (ride)   a proper seated human, head +0.44 above the pelvis, feet
                     -0.50 below, hands +0.58 forward, pelvis on the seat at
                     (0.003, 0.933, 4.158)

Differences from the reference pose are about 0.1 m, which is the known retarget
error, not export loss. **The FBX that ships contains a correct seated rider in
the correct place.**

**The binding chain and the skeleton are fine.** Binding every rider row to the
stock clip `rider_forward_walk_stand` puts an upright, correctly posed horseman
on the elephant. The engine plays exactly the clip we name.

**A Blender export-import round trip is NOT evidence.** It reports every bone
wrong, because Blender's importer re-derives bones from head, tail and roll and
cannot represent arbitrary joint orientations. It says nothing about the file.

**TRAP: the .blend's saved action does not reproduce the export.** Re-opening
war_elephant_RIDER_CANON.blend and evaluating the saved `rider_elephant_walk`
action puts the pelvis at (-1.290, 3.083, 0.868) instead of the seat. The
exporter's own assert passes at export time and the FBX has the right values, so
this is Blender bookkeeping, not a shipping fault. It does mean **you cannot
judge the clip by opening the .blend**; check the FBX.

So the loss is between the FBX and the game: the Kit's import, or how the engine
consumes it. The one structural difference left against a working vanilla clip is
that Blender writes `PreRotation` on 0 of 28 nodes where TaleWorlds writes it on
all of them, with the bind baked into `Lcl Rotation` instead. Our VALUES are
right, they are in a different field.

## Problem 1b — the rider's POSE (SOLVED 2026-09-07)

**The rider now sits correctly on the elephant.** This is the whole recipe. Run
`tools/rider_pipeline.py` rather than doing any of it by hand.

**Correction 2026-09-11 — the "backwards-facing rider fix" of 2026-09-08 was
itself the bug.** It measured the rider's facing against Blender's elephant, which
faces **-Y**, found him facing +Y, and yawed him 179 degrees. But the clip is
played in the ENGINE's mount frame, which is Blender's elephant turned 180 degrees
(the Kit's Y-up to Z-up conversion turns it round; the compiled
`elephant_skeleton.001` has its head at +Y, and gotcha 6 below already said
"Blender +Y is backward; the engine's is forward"). The later seat-follow work made
the same mistake by reading RigSeat's raw Blender y of -0.58. In game the two flips
landed together: **the rider sat over the rear of the elephant, facing the tail.**

The clip the user confirmed in game, `b8c5b36`, had the seat at **y +0.933** and a
**0.3 degree** pelvis turn. Now both scripts carry `ENGINE_FROM_BLENDER = Rz(180)`:
every RigSeat sample is turned into the engine frame before the pelvis is welded to
it, and the facing is measured against the engine's forward. The measured yaw is
now **0.11 degrees** and the seat **y +0.59 to +0.90**. `rider_pipeline.py --check`
and preflight 6e both now FAIL a seat behind the origin or a spun pelvis; the old
check REQUIRED the 180. In Blender the rider object carries a preview-only Rz(180)
so he is drawn on the Blender elephant; the export always runs at identity.

### The seven rules

**1. Build the rig from the COMPILED skeleton, not the authoring FBX.**
`modding_resources/skeletons/human_skeleton.fbx` is an authoring file and its bone
axes are NOT the runtime basis. Against the compiled 28-bone `bip01_notused` in
`Native/AssetPackages/skeletons.tpac`, 9 of 27 bones are permuted: `bip01_l_thigh`
is `(0.1, 0, 0)` there and `(0, 0, 0.1001)` in the compiled skeleton, `bip01_spine`
swaps X and Y. Our elephant never suffered this because its rig WAS built from its
compiled skeleton, 9 of 9 offsets matching. Preflight 6h.

**2. Retarget by AIMING each bone at its child, not by copying orientations.**
Copying a bone's world orientation forces its ROLL to match too, and rigs with
different bone axes then come out with twisted arms, legs and neck. What defines a
pose is where the bones GO. Measured against the approved pose:

| transfer | worst bone position error |
| --- | --- |
| aim each bone at its child | **0.017 m** |
| copy world orientation | 0.140 m |
| copy rest-relative bend | 0.897 m |

0.017 m is inside the 0.06 m the two rests differ by, so that is exact. The
pelvis is the exception: a root has no child direction to aim along, so it keeps
the rest-relative bend.

**3. Frame 0 is the BIND pose. The ride starts at frame 1.**
The engine reads the clip relative to its first frame, rotations included. Frame 0
carrying the seated pose cancels the seated pose; frame 0 carrying the seat offset
cancels the seat offset. Both happened. Every warg rider clip excludes frame 0
(`rider_warg_forward_walk` source1=1, `rider_warg_idle` source1=2). Preflight 6g.

**4. The seat offset is Z-UP and unbaked.** The `-90 X` bake belongs to nothing
now, but when it existed it must never have reached the translation. Sending the
vertical in Y put the rider on the ground in FRONT of the elephant. Preflight 6e.

**5. Author Z-up, like the elephant clips.** The compiled skeletons are Z-up:
`bip01_pelvis` rests at `(0, -0.0202, 0.9145)`. Export `axis_forward='Y'`,
`axis_up='Z'`, no bake. Preflight 6b.

**6. Leave the bind in `Lcl Rotation`. Do NOT move it to `PreRotation`.**
The engine reads `Lcl Rotation` as the ABSOLUTE local rotation and ignores
`PreRotation`. Moving the bind there was tried, verified lossless first, and the
rider came up upright but UN-POSED and standing: strip the bind out and every bone
aligns with its parent. `tools/fbx_prerotation.py` is kept behind
`rider_seat.py --prerotation` because proving what the engine does not do was
worth the trip. Preflight 6c.

**7. In the Kit: Source 1 = 1, Source 2 = frames - 1, "Convert to Z-up" OFF.**
The dialog reports the file's own header, `Up axis : z`. Converting a file that is
already Z-up rotates it again. Import meshes and skeletons off, skeletal
animations on.

### Traps that cost days

- **A cooked geo tpac holds TWO items**: a 67-byte stub named
  `rider_elephant_walk.fbx` and the real clip named `rider_elephant_walk`. Read
  the larger. Reading the stub looks exactly like a failed import.
- **The seat lift is not a translation TRACK.** No cooked clip we have ever
  produced one; every version in git is 29 records, all stride 16 quaternions. The
  lift rides in the pelvis node's STATIC `Lcl Translation`.
- **The .blend's saved action does not reproduce the export.** Re-opening and
  playing it puts the pelvis metres away. Judge the FBX, never the .blend.
- **A Blender export-import round trip is not evidence.** Blender's importer
  re-derives bones from head, tail and roll and reports every bone wrong on a
  perfectly good file.
- **`rider_sit_bone` was never the problem**, nor `rider_body_capsule_height_adder`,
  `body_capsule`, `standing_pelvis_height`, `mount_sit_bone_scale`, the seven
  `rein_*` attributes, `pelvis_bone`, or `displace_position`. All measured inert.

## Problem 1c — ONE rig, and the rider actually riding (2026-09-09)

Both of the above shipped from `CANON_HUMAN`, a second armature built from the
compiled skeleton, while `ENGINE_HUMAN` kept the mesh. **The rig you could see was
never the rig that shipped**, which is why the animation could not be judged by
eye, and it produced two real bugs.

`ENGINE_HUMAN`'s rest pelvis sat at `(0, -0.878, 4.026)`: building the preview rig
applied the elephant's seat placement into the armature's REST data. A clip that
lifts the pelvis onto the seat therefore stacked `4.026 + 3.4` and the rider
previewed **7.3 m in the air**. And the two rests disagreed on **23 of 28 bone
ORIENTATIONS by up to 180°** (head 180.0, neck 178.1, hands 173.9, calves 140-152),
so nothing could pass between them except through the retarget.

**Fixed by rebuilding `ENGINE_HUMAN`'s own rest from the compiled skeleton, in
place.** It keeps its name, bone names, vertex groups and mesh, and gains the
correct basis with a grounded root at `(0, -0.0202, 0.9145)`. `CANON_HUMAN` is
gone; `0_build_canonical_rig.py` is out of the chain.

    rest orientation error   0.0 deg          rest offset error   2e-07 m
    mesh movement at rest    1.8e-07 m        pose transferred    0.0167 m worst

Three things made that safe, and they are worth keeping in mind:

1. **Changing a rest cannot disturb the mesh.** Blender's armature deform is
   `sum(w * pose * rest^-1 * v)`, which is the identity at rest for ANY rest. This
   is NOT the same as re-pointing an armature modifier at a different rig, which
   needs matching rest poses and is what wrecked the hands and head once.
2. **The mesh must be MOVED to follow the rest, and never reset.** Rule 1 cuts
   both ways: because changing the rest cannot move the mesh, the mesh has to be
   moved by hand or it is left behind. The `PREVIEW_*` meshes hold their alignment
   to the rig in their own OBJECT transform, and it is TWO things at once — the
   3.1 m seat lift and **a 180° turn about Z**. Resetting that matrix, because the
   lift was plainly visible in the translation and the scale read `(1, 1, 1)`,
   threw the turn away with it:

       bip01_l_hand_19   bone at x -0.653   its own flesh at x +0.740
       bip01_l_toe0_4    bone at y +0.025   its own flesh at y -0.121

   Both X and Y flipped, so it was a yaw and not a mirror. In the viewport the
   body faced the tail while the skeleton faced the head, and every left bone drove
   right-side flesh. **A 180° yaw hides in a matrix that looks unit-scaled and
   axis-aligned**, so never reset a transform you have not decomposed. The rest
   moved by a pure translation, so the mesh gets that same translation and keeps
   its rotation, and `1_retarget_pose.py` now asserts that left bones drive
   left-side flesh and that the mesh's toes point the way the skeleton's do.
3. **The retarget still has to run.** Euler angles are meaningless across a change
   of basis. The pre-rebuild rig is appended from
   `war_elephant_RIDER_ENGINE_RIG.blend` as a transient `SRC_POSE`, posed from
   `solved_angles.json`, aimed at, and deleted before saving.

### The body has to RESIST the seat

The pelvis is welded to `RigSeat`, position and rotation, **on the same frame with
no lag** — it used to read the same lagged sample as the secondary motion, so the
rider slid across the elephant's back every stride. Worst gap now 0.001 mm on every
frame of all three clips.

But a pelvis welded to the seat and a rigid body above it is a statue bolted to a
saddle. What sells the ride is the CONTRAST. Measured off the elephant's own clips,
`RigSeat`'s motion relative to the animal, as amplitudes:

    idle     z  0.4 cm   roll 0.0 deg   pitch 2.0 deg   yaw 0.0 deg   x  0.0 cm
    walk     z 13.5 cm   roll 6.1 deg   pitch 4.3 deg   yaw 5.1 deg   x  4.5 cm
    charge   z 15.9 cm   roll 9.5 deg   pitch 3.7 deg   yaw 6.3 deg   x 10.1 cm

so the walk lifts him 27 cm peak to peak and rolls him 12°. The clip now spends
that: the chest keeps part of the lean, the sway travels up the spine a frame per
vertebra, the spine compresses as the saddle rises, the head is held level, and the
arms hold the hands' height. Result, as vertical travel over one walk cycle:

    pelvis 27.0 cm  >  head 24.5 cm  >  hands 19.3 cm     shoulders roll 7.2 of the hips' 12.2

Hips move most, head less, hands least, which is the signature of a man being
carried. Before, the head whipped 29.7 cm — further than the hips.

**Nothing in that is a guessed rotation.** Every correction is a tilt or a height we
want, divided by a gain MEASURED on the rig at run time: nudge the bone 5°, see how
far the chest or head or hand actually moved, keep the ratio. So the numbers in
`SPEC` are fractions of a motion the animal really has, and a flipped local axis
cannot silently invert the body — the gain comes back negative and the solve follows
it. That matters here because **these bones' local axes have nothing to do with
their anatomy**: the compiled skeleton does not point a bone at its own child, so
Blender's "Y runs along the limb" is false on this rig. Probed:

    spine chain   Y leans sideways,  Z leans forward and drops the head,  X is its own axis
    arms          clavicle X, upperarm Y and foretwist Y all lift the hand,
                  with OPPOSITE signs on the two sides

The lift is shared 40/35/25 across shoulder, upper arm and elbow, weighted toward
the shoulder because it lifts 0.6 cm per degree against the elbow's 0.28. An even
split made the weakest joint do the most work and it sat on the 20° clamp all
through the charge.

### Where RigSeat sits, and why it moved up 16 cm

`RigSeat` rested at `(0, -0.95, 3.47)` on `RigChest_025`, which put the bone
**2.1 cm INSIDE the elephant's skin**. The rider's pelvis is welded to that bone,
so every bit of flesh below it was buried in the animal: measured against the
elephant's own deformed mesh over the walk, the pelvis geometry sat 16.2 cm inside,
the thighs 19.3, the feet 22.1.

Raised to `(0, -0.95, 3.63)`. The bone is translated rigidly, head and tail
together, because the clips read the seat's ROTATION delta as well as its position
and re-aiming it would swing the rider. After:

    pelvis 16.2 cm inside -> 0.4      thighs 19.3 / 16.7 -> 5.6 / 2.0
    worst  22.1 (a foot)  -> 10.7     the seat itself now clears the skin by 13.8

The legs still press 5-11 cm into the animal's sides, which is what a rider
gripping it looks like, and it is hidden inside the silhouette.

**This is safe to do and needs no elephant re-import.** `RigSeat` is
`use_deform = False` with no vertex group and zero weighted vertices, so moving it
cannot touch the mesh; it is unkeyed in `Clean60_Idle_FIX`, `_Walk_FIX` and
`_Charge_FIX`, so it simply rides its parent; and in the 11 clips that do key it,
pose locations are rest-relative and shift with it. Its bone INDEX is unchanged.
Nothing in game reads it either — `rider_sit_bone` is `RigSpine2_023` and the sit
bone is inert anyway; the rider's height comes from the clip's own pelvis track. So
it is purely an authoring lever for where the rider is placed.

### Two more things that must not drift

**Measure the elephant at REST when setting the rider's facing.** The yaw came off
its POSED head and pelvis, so the script's output depended on which frame the
scene happened to be parked on: run it with the walk at frame 20 and the animal is
mid-stride, and the measured angle moved four degrees, taking the base pose every
clip is built on with it. The rider's facing belongs to the animal's body, not to
one frame of its gait. (The angle itself was also in the wrong frame at the time;
see the 2026-09-11 correction under Problem 1b. In the engine frame it is 0.11.)

**Purge the transient source rig at BOTH ends, by shape.** An assert firing between
the append and the delete leaves a second 31-bone human in the file, and it does
not keep the name it was given: appending an object called `ENGINE_HUMAN` beside
one that already exists gets it renamed `ENGINE_HUMAN.001`, and an orphan like that
belongs to no collection, so it is invisible in the outliner while still being
exactly the second human this whole section exists to abolish.

### One-frame phase, and why it is not a bug

In Blender the rider trails the saddle by exactly one frame of seat travel
(40.3 mm at walk, and the seat's max step per frame is 40.34 mm). The rider clip
carries a leading reference frame that the game skips via Source 1 = 1, so clip
frame `i+1` is played index `i`, which is the elephant's played index `i`. The clip
is right; Blender is playing both at the same absolute frame number. Do not
"fix" it by shifting the seat index — that puts a real one-frame error in game to
make a preview look tidy.

### The check that isolates everything

Bind every rider row to a stock clip and launch:

    python tools/rider_animations.py --all rider_forward_walk_stand --apply

An upright, correctly posed horseman proves the binding chain, the human skeleton
and the engine are all fine, and that any fault is in our clip. That one test
retired a week of wrong suspects.

## Problem 1 — controlling the rider (MECHANISM SOLVED 2026-09-05)

**Proven in game.** The rider sat on an invisible throne while the elephant
stood still and threw both arms up the moment it walked, driven entirely by our
own XML. We can control the player's animation while mounted.

### Where the rider's position actually lives

A mounted rider's pose AND position both come from a rider overlay clip bound in
`as_human_warrior` for whatever action the MOUNT is playing. Vanilla binds
`act_horse_*` to `rider_horse_*` clips authored for a horse's back, and that
seat offset is baked into the animation data where no XML field reaches it.

That is why six Monster fields did nothing. None of them is the right lever.

### The chain

| file | role |
| --- | --- |
| `ModuleData/action_types.xml` | 81 `act_elephant_*` types |
| `ModuleData/monster_usage_sets.xml` | usage set `elephant`, dispatches them |
| `monsters.xml` | `monster_usage="elephant"` |
| `as_elephant` | `act_elephant_*` to elephant clips |
| `as_human_warrior` | the same types to rider clips |

The mount plays `act_elephant_forward_walk`, the engine asks the rider's set for
that action, our row answers with a human clip.

### The two rules, both learned the hard way

**1. A module `as_human_warrior` REPLACES vanilla's, it does not merge.**
Vanilla's has 4699 rows and is the root of the whole human tree, `as_human_map`
included, which the campaign map party icon derives from. So we copy vanilla's
set WHOLE as raw text and append ours.

Alliance.Wargs is NOT a counter-example. Its 75-row partial ships inside a total
conversion (LOTRAOM 433 sets, LOTRLOME_Armory 935 sets) that declares its own
`as_human_warrior`. I built this entire chain on the assumption that its partial
merged into vanilla. It never did.

**2. Every clip a rider row names must be a real, loadable human clip.**
Naming a broken one crashes the campaign map with a null read at:

```text
MBAgentVisuals.Tick+0x68
MobilePartyVisual.AddCharacterToPartyIcon+0x10c1
MobilePartyVisual.AddMobileIconComponents+0x33e
MobilePartyVisual.RefreshPartyIcon+0x943
MobilePartyVisual.ValidateIsDirty+0x27
MobilePartyVisualManager.OnTick+0xc3

c0000005, attempt to read from address 0000000000000000
```

Our own `rider_elephant_idle` / `rider_elephant_walk` imports do exactly this.
**Those two clips are bad and still need fixing.** The mod loads clean, no XML
error, and the game dies on the first map tick after the elephant is equipped.

### How the four test runs isolated it

| `as_human_warrior` | campaign map |
| --- | --- |
| partial, 80 rows, bottom of file | crash |
| partial, 80 rows, top of file | crash |
| partial disabled | fine, rider fell back to a garbage pose at z=0 |
| full 4699 rows + 81 ours, our clips | crash |
| full 4699 rows + 81 ours, vanilla marker clips | **fine, and the markers played** |

Losing vanilla's rows was never the trigger. The clip names were.

### The tool

`tools/rider_animations.py` does all of this. The 81 types are grouped into 15
slots so there are 15 choices, not 81 rows.

```text
python tools/rider_animations.py                  interactive
python tools/rider_animations.py --list           what is bound now
python tools/rider_animations.py --apply          rewrite from saved choices
python tools/rider_animations.py --preset marker  throne / cheer, for testing
python tools/rider_animations.py --preset vanilla behave like a horse rider
python tools/rider_animations.py --preset ours    our rider_elephant_* clips
```

It copies vanilla's 4699 rows every run, verifies them row for row afterwards,
and refuses any clip that is neither a vanilla human clip nor imported here.
Choices persist in `tools/rider_bindings.json`. Shared logic is in
`tools/action_set_lib.py`; `gen_human_action_set.py` is a forwarding shim.

**RE-RUN `--apply` AFTER EVERY GAME PATCH.** We ship a copy of vanilla's action
set, so a patch that changes human animations will not reach the game until it
is regenerated. The mod also now owns `as_human_warrior` and conflicts with any
other mod that declares it.

**Always test with `--preset marker`.** A normal horse-rider clip is useless as
a test because it looks exactly like our rows being ignored.

### What is left on Problem 1

1. Fix `rider_elephant_idle` / `rider_elephant_walk` so they load. They are the
   only reason we cannot use our own poses yet.
2. Then re-pose the pelvis in Blender until the rider sits on `RigSeat`.

### Current state of the module

Shipping `--preset marker`. Switch to `--preset vanilla` for a playable-looking
rider until our clips are fixed.

## Problem 1 — what was tried before, all of it inert

The rider is genuinely mounted: he moves with the elephant, turns with it, and is
not standing on the ground. He simply sits about a metre lower than `RigSeat`.

**Everything tried, all with no effect whatsoever:**

| Control | From | To |
| --- | --- | --- |
| `rider_body_capsule_height_adder` | `-0.90` | `0.00` |
| `rider_sit_bone` | `RigSeat` | `RigHead_039` (0.85 m forward, 0.77 m lower) |
| mount `<body_capsule>` z | `2.30` | `2.81` |
| `standing_pelvis_height` | `3.008` | `6.000` |
| seven `rein_*` attributes | present | removed, matching the working warg |
| `mount_sit_bone_scale` | `1,1.25,1` | `1,3,1` (absurd, should have launched him) |

Six independent data surfaces, zero pixels of movement. That is not six wrong
values; nothing in the data reaches this rider.

**What the engine reference says** (`docs/reference/engine/mount-and-rider-runtime.md`
in haterade22/TAOM, now the authoritative source):

- "the rider is visually attached at the mount Monster's `RiderSitBoneIndex`" and
  "**The rider is seated at this bone**". Our behaviour contradicts this.
- A `-1` (unresolved) sit bone "seats the rider at the origin", the visible
  "rider floating at feet" symptom. **Not our case**: `_rootJoint` and
  `RigRoot_02` both measure z=0.01, ground level, so a rider at the origin would
  be at the feet and ours is not.
- Rider seating is "entirely engine-managed" from Monster XML with "no custom C#
  required", which makes six dead levers genuinely anomalous.

**Ruled out, with evidence:**

- **Bone-name case.** Vanilla skeletons are all lowercase and ours are all mixed
  case, which looked promising. Setting `rider_sit_bone="rigseat"` **crashed** at
  a new fault site (`0x49506d`) on both the map and battle load, while `RigSeat`
  and `RigHead_039` both load fine. The lookup is case-sensitive and our names
  resolve. **The rig does not need renaming.**
- **The rider partial.** TAOM's guide insists a partial `<action_set
  id="as_human_warrior">` must lead `action_sets.xml` "or riders inherit
  nothing". Their own `action_sets.xml` was extracted and checked: **zero**
  elephant rows inside that partial (all 98 elephant mentions are outside it).
  Their elephant's rider works without one. Do not spend time authoring rider
  overlay clips for this.
- **`body_length`.** Must stay `100`. Their doc: `BuildAgent` runs for the rider
  too, so any other value scales the RIDER as well. Ours is already 100.

**Next candidates, from diffing our Monster against the working warg**
(`Alliance.Wargs/ModuleData/Monsters/LOTR/lotr_monster_warg.xml`, extracted from
the TAOM download and kept in the scratchpad):

- `monster_usage`: warg uses a custom `warg`; ours reuses vanilla `horse`.
- `sound_and_collision_info_class`: warg uses custom `warg`; ours uses `horse`.
- The warg has **zero** attributes we lack; we carry 23 extra (11 ragdoll corpse
  bones, 4 ragdoll fall-sound bones, `fall_blow_damage_bone`, and the reins).
- The warg seats its rider on `Spine1_M`, a real weighted in-chain spine bone.
  Ours is `RigSeat`, a synthetic zero-weight leaf. **But note** `RigHead_039` is
  a real weighted bone with children and it made no difference either, so this
  is weaker than it looks.

**Before guessing again, get a measurement.** Every estimate of the rider's
height this session came from eyeballing third-person screenshots, and they were
wrong repeatedly ("stomach height", then "3.0", then "ear height"). A side-on
view with the elephant fully in frame allows a real measurement against known
bone heights: ears span 2.63 to 3.79, back surface 4.05, pelvis 3.01, seat 4.03.

## Problem 2 — THE REAL CAUSE: the mesh was bound in a different pose from its skeleton (SOLVED 2026-09-11)

**Confirmed in game by the user after the fix: the elephant stands on the ground
and moves properly.** This supersedes the foot-bone "cause" in the section below,
which was a guess that was never the problem.

### What it looked like

- In game: the feet sank into the floor and the whole body moved janky.
- In the Kit viewer (found by the user): **the mesh sat well below its own
  skeleton.** The bones stood on the grid; the body hung under them, front legs
  through the floor. That observation is what cracked it.

### What was actually wrong

A skinned FBX stores the skeleton **twice**:

| what | where in the FBX | what the Kit does with it |
|---|---|---|
| the pose the bones are in | each bone's `Lcl Translation / Rotation` | compiles it into the skeleton's **rest** |
| the pose the mesh was attached to the bones in | each skin cluster's `TransformLink`, and the `BindPose` | the skin **bind** |

The game skins the mesh against the compiled rest. **If the two poses differ, the
mesh is drawn in its old bind pose underneath a skeleton standing in another**, and
every animation then bends the body from the wrong starting shape. Ours differed by
more than a metre:

| | front-left foot | rear feet | pelvis |
|---|---|---|---|
| bone rest (what the Kit compiled) | **0.000** | 0.000 | **3.008** |
| skin bind (where the mesh was attached) | **−1.207** | −0.592 | **2.410** |

Why they differed: this rig's **Blender rest pose is odd** — `RigRoot_02` carries an
unkeyed 90° base rotation, and in rest one front foot sits 1.2 m under the floor.
The mesh FBX was exported **by hand** in a live session with the rig *posed* at the
standing idle. Blender writes the posed bones into `Lcl` but keeps the skin bound in
the rest, so the file carried both. Nothing checked for it.

### The fix

Make bind = rest = geometry, so nothing can disagree. On **copies** of
`__CLEAN60_Rig` and `__CLEAN60_Mesh`, so the working rig and all 21 actions are
untouched:

1. **Find the pose the compiled skeleton is in.** Every frame of `Clean60_Idle_FIX`
   is compared with the skeleton the game actually has (read out of
   `war_elephant_body_geo.tpac`). **Frame 2 reproduces it to 0.013 mm and 0.0°** on
   all 59 deforming bones. The Blender-to-game mapping is *measured* here too, and
   it is `Rz(180)` — the same turn that bit the rider (see Problem 1b's correction).
2. **Snap non-deforming helpers** to the compiled skeleton. `RigSeat` had been raised
   16 cm in Blender after the last export; on the copy it goes back, so the exported
   skeleton is identical to the imported one. A *deforming* bone that disagrees stops
   the tool.
3. **Bake the mesh into that pose** (apply its armature modifier).
4. **Make that pose the rest** (Apply Pose as Rest Pose), then re-add the armature
   modifier. The mesh no longer moves at rest: 7e-07 m.
5. **Export** with the settings the working clips use (`axis_forward -Z`, `axis_up Y`,
   scale 1, `FBX_SCALE_NONE`, no leaf bones), to a temporary file.
6. **Verify before replacing anything:** every bone's `Lcl` matches the old file
   within 0.00004, so the skeleton compiles the same and **the clips already imported
   stay valid**; same 60 bones in the same order; names `elephant_skeleton.001` /
   `war_elephant_body`; material `africanelephant_main_material_002`; 2993 vertices;
   and the bind now matches — feet −1.207 → 0.000, pelvis 2.41 → 3.008. Only then is
   the old FBX backed up (`war_elephant_body.pre_rebind_<time>.fbx`) and replaced.

Then in the Kit: re-import **only the mesh**. No clip needs re-importing.

### The tools

    python tools/fix_elephant_mesh_bind.py --check   is it right? (no Blender needed)
    python tools/fix_elephant_mesh_bind.py           repair it (needs the live Blender)

- `tools/fix_elephant_mesh_bind.py` — the one command. Checks the export and the
  Kit's copy; if the export is wrong, dumps the compiled skeleton, sends the rebind
  into the **live** Blender over the MCP bridge (port 9877 — it refuses rather than
  run Blender headless), checks the result, and prints the Kit steps.
- `tools/elephant_rebind_mesh.py` — the Blender side, steps 1–6 above. Every check
  that can fail stops it before it writes; it cleans up its copies either way.
- `tools/elephant_bind_check.py` — the test itself, shared by the repair tool and
  **preflight check 7b**, so the launch gate and the fix cannot drift apart. It fails
  the pre-fix FBX at exactly −1.207 m.
- `tools/elephant_dump_compiled_skeleton.py` — the compiled skeleton to JSON, because
  Blender's Python cannot read the Kit's LZ4 segments.

### After ANY mesh re-import

1. Save in the Kit.
2. `python tools/elephant_skeleton_transplant.py Modules/WarElephants/Assets/war_elephant/war_elephant_body_geo.tpac`
   — the import resets the skeleton's `Usage` to `'other'` and the elephant goes
   invisible. Preflight check 7 now reads the Usage; it used to pass on size alone.
3. `python tools/preflight.py` — check 7b confirms the bind.

### Lessons

- **Never export the mesh by hand.** The hand export is exactly how two poses ended up
  in one file. Use the tool.
- **"Never used at runtime" was an assumption, and it was the bug.** The line lower in
  this file saying the bind pose "is never used at runtime" was wrong: it is the pose
  the mesh is skinned from.
- **Look at it in the Kit viewer.** Every measurement in Blender looked fine, because
  Blender deforms from the bind correctly. Only the compiled result showed the fault.

## The gallop crash — a clip the Kit never compiled (SOLVED 2026-09-11)

**Confirmed working in game by the user after the fix.**

### What happened

Right after `rider_elephant_run` was imported and bound to the rider's canter and
gallop, double-tapping W to gallop crashed the game — campaign scene, nobody nearby.
Before the import, the elephant charged fine.

The dump: `0xC0000005`, a read of `[rax+48h]` with `rax = 0` inside
`TaleWorlds_Native`, on an **engine worker thread** (thread 57, all native frames).
No managed code on the stack, and our combat code had logged no hit.

### What it was NOT (all checked, all fine)

- the clip's skeleton binding: human skeleton, 28 tracks, like the working rider walk
- its dependency: its own animation, as every clip's is
- its keyframes: no NaN or infinity; same 261 curves as the walk
- its settings: identical to the walk's except duration, source range and ID
- `rein_collision_body`: absent on purpose, as on the working warg
- the action-set change: exactly the 12 canter/gallop rows, nothing else

### What it WAS

**The game plays a clip's compiled data from the module's `RuntimeDataCache`, not
from the clip packages.** Every working clip has a `RuntimeDataCache/<id>.rdc`, where
`<id>` is the package ID of its `_anm.tpac` (read it from the tpac header, as a GUID
with the first three fields little-endian). The file holds the compiled keys and grows
with clip length: walk 15,774 bytes, elephant charge 27,020, idle_alert 213,901.

`rider_elephant_run`'s was **a 0-byte `.rdc.rtemp`** — the Kit starts a temp file,
and renames it when it finishes; this one never finished. The Kit inspector showed
**"Size in KB: 0.000"**. The game loaded a clip with no data behind it, and the rider
switching to it at canter/gallop made the animation thread read nothing.

### The cure

**Close the Modding Kit and reopen it.** The Kit compiles runtime data when it
**loads** an asset, not reliably when you save it — the user already knew the inspector's
size only updates after a restart, and the cache timestamps agree: the elephant clips
re-pointed at 19:15 were all cached together at 19:31. After the reopen,
`rider_elephant_run` got a real `.rdc` (4,021 bytes, 23:13) and the gallop worked.

**After importing any NEW clip: restart the Kit, check its Size in KB is above zero,
and run preflight.** Re-pointed clips already have a cache entry; a brand-new one has
none until the Kit compiles it.

### The guard

Preflight check 4 now requires every clip an action set can play (including the rider
rows patched in by `action_sets.xslt`) to have a non-empty `.rdc`; a finished `.rdc`
wins over a leftover temp with the same ID. It failed `rider_elephant_run` and nothing
else before the restart, and passes after.

### Also found on the way

- Preflight check 5 used to ignore the rider rows in `action_sets.xslt`, so it called
  a stale rider clip "unreferenced". Fixed.
- `ElephantDiagnosticsBehavior` was added to log actions and speed during the hunt and
  has been removed again (commit history has it if another crash needs it).

## The howdah — a harness on our own skeleton (CONFIRMED IN GAME 2026-09-12)

The first item to go on the elephant. The user supplied
`elephant_howdah/er_elephant_howda_1a.fbx`, a wooden tower on a carpet, already skinned to our
60 bones and bound on the compiled rest. It is in game as `war_elephant_howdah`, a
`HorseHarness`, and the user confirmed it works.

### What was wrong with the file, and how it was found

Previewed in Blender on all 11 elephant clips with the rider (`tools/howdah/`, steps 1-2),
then measured, because a picture can hide a spike behind an ear:

1. **25 carpet vertices had no bone weights.** An unweighted vertex does not follow the
   skeleton. It stays where it was bound while the rest moves, and the faces between stretch
   into spikes: 18.7x on the neck pad the rider sits on in walk, a jagged corner on the rump in
   the trunk swipe. Invisible in the standing pose, because that is the pose it was bound in.
   Fixed by `tools/howdah/3_fix_unweighted.py`: each takes the blended weights of the nearest
   weighted vertices on its own piece. Neck pad 18.7x -> 1.04x, rump 6.9x -> 1.3x.
2. **40 vertices had a 5th weight** (3.9% at most). The engine skins with 4. The export drops
   the smallest and renormalises.
3. **The armature was named `elephant_skeleton.001`**, the elephant's own. Imported with
   **Import skeletons ON**, the Kit registers a skeleton from the FBX's armature, and a second
   one under the name every clip and `action_sets.xml` bind to is exactly the collision this
   project keeps paying for. **Renamed `elephant_skeleton_notused_howdah`.** Native does the
   same job the same way: `Native/AssetPackages/skeletons.tpac` holds `horse_skeleton_notused`
   and `camel_skeleton_notused`, left over from TaleWorlds' own saddle and harness imports.
   **Rule: any FBX skinned to our skeleton that is not the elephant's body (a harness, armour,
   anything) goes out with an `elephant_skeleton_notused_*` armature.** Read back after the
   import: `er_elephant_howdah_1a_geo.tpac` holds a skeleton named
   `elephant_skeleton_notused_howdah`, and `war_elephant_body_geo.tpac` still reads
   `Usage 'horse'`.

Fine as delivered: the tower stays rigid (stretch 1.00 in every clip), and the rider is 34 cm
clear of its front wall at the closest (walk; charge 40, idle 37; no clip overlaps). Clearance
is measured from frame 1: frame 0 of a rider clip is the grounded reference the game never
plays, and measuring it gave a false 4 cm.

Left alone: the carpet flap over the right front shoulder still stretches up to 5x in walk.
It is weighted to `RigRFLeg1_089`, sits behind the ear, and never showed in any picture.

### Export and verification

`tools/elephant_export_howdah.py` runs in the live Blender, works on copies (the preview
constraints stripped, the rig at rest), and exports with the elephant mesh's settings
(`-Z` forward, `Y` up, scale 1, no leaf bones, all 60 bones). It writes only after checking the
file against `war_elephant_body.fbx`: the same 60 bones in the same order, every bone's Lcl
equal (6.5e-05), every skin bind equal (0.002 in file units), the mesh still at rest (5e-07 m),
every vertex weighted, at most 4 weights, sums of 1, and names `er_elephant_howdah_1a` /
`er_howdah_1a` / `er_howdah_carpet_1a`. Output and Kit steps: `elephant_howdah/for_kit/`.

### In the Kit

The same import settings as the elephant's body mesh: unit `m`, Convert to Z-up **ON**,
meshes ON, **skeletons ON**, animations/morphs/physics OFF, Recompute tangents ON. The six
PNGs imported as textures (`_d`, `_n`, `_s` per material). Both materials were given the
elephant material's shader and flags; read back from the `_mtl.tpac` files, both carry
`skinning bumpmap use_specular no_alpha_blend do_not_use_vertex_color_as_occlusion`. The
diffuse alpha is fully opaque, so no alpha test. The Kit put everything in
`Modules/WarElephants/Assets/elephant_howdah/`.

`Assets/elephant_howdah/elephant_howdah.fbx` (2026-08-31) is **not** this howdah. It is the
abandoned August one, a loose FBX from the repo's first commit. The game loads only `.tpac`
files, so it is inert; delete it at will.

### family_type — why the howdah also fits horses

Read out of the decompiled game (`ilspycmd`), `Monster.family_type` is used in three places:

| where | what |
| --- | --- |
| `TaleWorlds.CampaignSystem.ViewModelCollection` (inventory) | a harness goes on a mount only if `ArmorComponent.FamilyType == Monster.FamilyType`, and a mismatched one comes off when the mount changes |
| `TaleWorlds.MountAndBlade` | `agentDrivenProperties.AiSpeciesIndex = agent.Monster.FamilyType` — handed to the **native** AI |
| `SandBox` | picks the conversation poses for a mounted rider |

So the howdah is `family_type="1"`, the elephant's, and horses (family 1) accept it too.
Giving the elephant a family of its own would make it elephant-only, but that value also goes
to the native AI as a species index, and nothing but 1 has ever been tested in battle; the
handoff's earlier "10, unused by anything" was never tested in a mission either. **Don't put
the howdah on a horse:** it is skinned to the elephant's 60 bones. If that ever matters, a
Harmony postfix on the inventory's harness check is the place to fix it, not the Monster.

### preflight 7c

An item whose mesh no loaded package holds faults natively, which is why the August howdah
item had to be removed. The item was written before the Kit import, so **check 7c** now gates
the launch: every `mesh=` an item asks for must be in a `.tpac` under the module, and the mesh's
materials (a table in `preflight.py`) must each have a `_mtl.tpac` with `skinning` in it. Asset
names sit in plain text in a tpac's header, so a byte search is safe there, unlike the LZ4 data.
It failed as intended before the import and passes now.

### In game

    campaign.add_item_to_player_party war_elephant_howdah

(console Alt + ~, cheat mode is on in `engine_config.txt`), then the harness slot with the
elephant in the mount slot.

The live `war_elephant_RIDER_CANON.blend` was **not saved** after this work. Nothing is lost:
the fix is in the exported FBX and `tools/howdah/` redoes every step.

## Lamellar armour — a second harness (EXPORTED AND IMPORTED 2026-09-14)

Item `war_elephant_lamellar_armour` (`elephants.xml`), mesh `we_elephant_armour_1a`, materials
`we_armour_metal` / `we_armour_cloth`. Kit steps and every verified number:
`elephant_armour/for_kit/README_IMPORT.md`. preflight 7c gates the launch until it is imported.

**What it is.** Bronze helmet with two short horns growing out of it through a flared base; a
dark brown leather chin strap with two bronze rivets a side and a bronze frame buckle; walnut quilted ear guards with a madder-red
border; a bronze lamellar coat (plates 9 x 26 cm, overlapping like shingles) over walnut quilted
padding that shows below it; a chest curtain under the neck and a rump curtain; lamellar sleeves
on the front legs to the ankle and a smaller band on the hind legs. No tower, so no crew.

**Where it lives in the .blend.** The detailed look-dev pieces are in `BANNERLORD_FITTED_ARMOR`
(hidden); the game pieces are the `GR_*` objects in `BANNERLORD_ARMOR_GAMEREADY`, carrying the
original procedural materials for viewing and a `UVMap_Game` layer. Hidden, kept for later: the
first scale-armour try (`BANNERLORD_SCALE_*`), the two girths (`BANNERLORD_GIRTHS_*`, they clipped
into the legs in every moving clip; the legs' swing ranges overlap along the whole belly), and the
carpet copy `HOWDAH_CARPET_mesh`.

**Game-ready pass.** 170k triangles of look-dev became 26.7k (25.8k after the seat pad): plates reduced to 6 vertices with no
thickness, the helmet decimated to 4k, ear guards without subdivision, and the padding cut to ~12 %
only where rays show the lamellae cover it (the hem, borders and sleeve bands keep full detail).
Every plate is rigid (one set of weights, from the padding under its top edge); the padding is one
smoothly weighted layer.

**Textures.** Baked in Cycles from the detailed pieces onto the game pieces (selected-to-active),
colour/roughness/metalness routed through an emission, 4096 atlases (`_s` 2048). The lamellae use
8 shared tile variants in the top strip of the metal atlas. Two things are inferred, not known:
the `_s` channel layout (R metal, G gloss, B occlusion — read off the howdah's and elephant's own
`_s`) and the normal map's green direction (Blender's +Y). Check both on first sight in game.

**The seat pad (2026-09-14).** With the armour on, the rider sank into the plates while running
(measured: seat and thighs 9.8 cm into the armour in idle, 13.5 in walk, 10.1 in run; the armour
adds ~5.5 cm over the skin). Raising the rider clips fixed it, but those clips are SHARED with the
bare elephant and the howdah, where the lift looked wrong, and no XML lets a harness choose rider
clips (they are the `act_elephant_*` rows of `as_human_warrior`). So the armour made room instead:
every plate the rider comes within 4 cm of over idle, walk and run (played as in game, rider frame
i+1 with elephant frame i) was removed, the set mirrored left/right and filled to a clean plan-view
outline (222 plates, an opening ~1.8 m across, 1.0 m long, over the neck), and the padding under
him lowered to 1.5 cm over the skin, fading out over 12 cm. After: no plate crosses the rider in
any of the three clips. The rider clips are unchanged (identical to HEAD); `SEAT_LIFT` in
`tools/rider/4_export_anim_clips.py` stays at 0.0 and must, while the clips are shared. This is
on the `GR_*` game pieces only; the hidden look-dev pieces still have plates over the neck.

**Known and left.** When the front knee bends the rigid plates cross their padding (fan open
slightly in the walk renders). The rider's legs still press into the padding on the neck sides,
as they press into the skin on the bare elephant. Build scripts for the look-dev pieces are the session scratchpad's
`lamellar_pass5.py`, `leg_armor_pass3.py`, `horns_pass3.py`, `strap_belt_pass3.py`,
`carpet_walnut.py`, `gameready_*.py` — not yet copied into `tools/armor/`.

### Recruiting elephants in the vanilla campaign (2026-09-15, NOT YET TESTED IN GAME)

The user's design. Villages and towns only offer a culture's two recruits, so the elephants are
reached by upgrading, in the **vanilla Aserai tree only**. Eagle Rising stays as it was, by the user's
choice: they will rework ER later (they first wanted the War Elephant Rider as a Carthage special
troop from the arena master, then dropped it; the arena master notes are at the end of this section).

```text
Aserai Mamluke Cavalry (L21) -> War Elephant Rider (L26, empty howdah)   [needs a War Elephant]
                                  -> Archer Howdah Elephant  (L31, war_elephant_howdah_archers)
                                  -> Mixed Howdah Elephant   (L31, war_elephant_howdah_mixed)
                                  -> Javelin Howdah Elephant (L31, war_elephant_howdah_javelins)
Aserai Veteran Faris (L26)   -> Elephant Killer (L31, lamellar armour, golden gear) [needs a War Elephant]
```

**Why not a tier higher (asked and dropped, 2026-09-15).** The user asked to move the elephants after
the last vanilla tier (War Elephant Rider after Mamluke Heavy Cavalry, Elephant Killer after Vanguard
Faris). That needs a tier 7, and the game caps tiers at 6 (`DefaultCharacterStatsModel.MaxCharacterTier`;
`GetTier` = ceil((level - 5) / 5), clamped). A tier-6 -> tier-6 upgrade costs 0 XP
(`DefaultPartyTroopUpgradeModel.GetXpCostForUpgrade` only adds the tiers above the current one) and its
gold is the tier-based recruitment-cost difference, so it would be instant and free, for AI parties too.
Doing it properly means patching the tier cap or those costs; the user chose to keep the tree as it is.

The user said "a split to four troops" but named three howdah types; the three named were built.
The pike howdah (`war_elephant_howdah_pike`) is the obvious fourth if they meant one.

| piece | where | how |
| --- | --- | --- |
| Tree | `ModuleData/spnpccharacters_elephant.xslt` | `MBObjectManager` applies a module's `<name>.xslt` to everything merged before its `<name>.xml` (TaleWorlds.ObjectSystem). Adds an `upgrade_target` to `aserai_mameluke_cavalry` and `aserai_veteran_faris`; their vanilla upgrades stay. Tested with .NET `XslCompiledTransform` on SandBoxCore's `spnpccharacters.xml`: 548 troops in and out |
| Three upgrades from one troop | `war_elephant_rider` | vanilla never has more than two, but `CharacterObject` reads any number and the party screen's upgrade row is a scrolling `NavigatableListPanel` over `Upgrades` |
| Troops | `spnpccharacters_elephant.xml` | `war_elephant_rider` (was the diagnostic Custom Battle troop) now wears the empty `war_elephant_howdah`; the three howdah troops share one veteran mahout's gear (Mamluke Helmet with Mail, Southern Reinforced Mail, Scale Shoulder Guards, Splint Boots and Vambraces, Fine Steel Leaf Spear, Large Adarga, Long Kaskara), differing only in their howdah |
| Elephant Killer gear | `elephant_killer.xml` | **two variants since 2026-09-19**, two `EquipmentRoster`s, one picked at random per spawn; both with the Vanguard Faris's weapons and the lamellar elephant. Variant 1: the Vanguard Faris's armour (a golden set from what Aserai lords wear was tried first and looked mixed across cultures, so the user had it put back). Variant 2: the user's own Dendra panoply (`items/dendra_armor.xml`: `dendra_armor_helmet`, `_cuirass`, `_greaves`) and nothing else, no gloves or cape. Both rosters must keep `war_elephant` in the Horse slot: `RidesElephant(BasicCharacterObject)` reads the troop's FIRST roster (`character.Equipment`), for the formation and the campaign costs. Vanilla only: the ER edition was left alone, by the user's instruction that work from now on is vanilla-only |
| Crew gear (elite, no gold, different) | `howdah_troops.xml` | archer: the Master Archer's open pointed cap, gambeson over mail, splint vambraces and boots; javelineer: Closed Steel Cap, Light Lamellar, Reinforced Scale Pauldrons, Reinforced Mail Mittens, Splint Boots. Weapons unchanged |
| "Needs a War Elephant" | `upgrade_requires="ItemCategory.war_elephant"` on the rider and the Killer | the upgrade uses up one from the party's inventory (`PartyScreenLogic`, `DefaultPartyTroopUpgradeModel.DoesPartyHaveRequiredItemsForUpgrade`) |
| The category | `src/WarElephants/ElephantEconomy.cs`, `SubModule.InitializeSubModuleGameObjects` | item categories are C# (`DefaultItemCategories`); `ItemCategory` has no XML reader. `Game.InitializeDefaultGameObjects` calls every module's `InitializeSubModuleGameObjects` right after the defaults and before any XML, so it resolves; made later it would be a presumed object that `UnregisterNonReadyObjects` drops. Settings: animal, not a trade good, no demand (market price stays 0.8-1.3 x value; towns never consume them). `Campaign.AllItemCategories` is the object manager's list, so the towns' daily demand table includes it. `war_elephant`'s `item_category` is now `war_elephant` (was `horse`) |
| Its name | `ModuleData/elephant_strings.xml` (GameText) | `str_item_category.war_elephant` = "War Elephant" |
| Buying them | `ElephantMarketBehavior`, `ModuleData/elephant_market.xml` | nothing produces elephants (market horses come from `DefaultVillageTypes`, hard-coded). Aserai towns start a new campaign with 2 and regain one on average every 5 days while under 2, in the settlement party's `ItemRoster` the trade screen reads. About 14,000 each (the item's value). An existing save fills up over the days |

**AI lords DO get them, for free.** (Corrected the same day: an earlier line here said the opposite,
from reading only the model.) `PartyUpgraderCampaignBehavior.GetPossibleUpgradeTargets` upgrades an AI
party's troops on XP, the wage limit and gold alone; it calls
`PartyTroopUpgradeModel.CanPartyUpgradeTroopToTarget`, the check that includes
`DoesPartyHaveRequiredItemsForUpgrade`, only for bandit troops, and `UpgradeTroop` never touches the
item roster. So the War Elephant requirement and the market apply to the player only, exactly as a war
horse does for vanilla cavalry: AI Aserai parties turn Mamluke Cavalry and Veteran Faris into elephants
whenever those have the XP, picking between the targets by upgrade chance.

**Eagle Rising.** The edition swaps in a `spnpccharacters_elephant.xslt` that copies everything
unchanged and an `elephant_market.xml` with no cultures. Its own `spnpccharacters_elephant.xml`
(2026-09-15, the user: troops, no trees) has the War Elephant Rider and **four** howdah elephants, the
fourth being `we_elephant_howdah_pike` on `war_elephant_howdah_pike` (javelineer + pikeman, the
pikeman now with `cla_sarissa_1` in ER's `howdah_troops.xml`), with no `upgrade_targets` or
`upgrade_requires`. The mahout, the same in all five, "looks the part": Punic Elephant Linothorax
(`cla_carthage_body_linothorax_elephant_2`), red Hellenic kausia, leopard pelt, bronze bracers, boots
3, medium leaf spear, Numidian shield, falcata, face `cla_fighter_nahasi`. The DLL still makes the category there
(harmless). ER's arena master, for later: its specialist screen reads only
`Modules/EagleRising_IIPW/ModuleData/CustomValues/unit_bonus.xml` (`LoadCAConstantsBehavior`, in the
user's project `Desktop/mod/CA_EagleRising`), and its daily AI promotion calls `getCharacter().Culture`
with no null check, so an entry for our troop in ER's own file would crash ER for anyone without
War Elephants. Adding it from our DLL at runtime (the static `UnitBonuses` dictionary) is the safe way.

Log lines: `item category war_elephant made`, `ElephantMarketBehavior added`, `market: new campaign,
N towns stocked`, `market: one more war_elephant for sale in <town>`.

### What an elephant costs on the campaign map (2026-09-15, split player/AI 2026-09-16, NOT YET TESTED IN GAME)

The user's numbers, "players need to really think about having elephants in their party" (they
rejected a -1.5% speed proposal as "nothing"). Split into the player's clan and everyone else the next
day, "easier for the AI to have elephants and harder for the player": the AI cannot weigh a
speed/food/wage cost against anything before it upgrades a troop, so a cost heavy enough to matter to
the player either starved the AI's elephants (if wage-limited, which most lord parties are not, so this
mattered less than the gold drain) or, once the AI's gold ran low, meant it stopped fielding them; a
lighter AI number keeps some cost without either effect. All in `ModuleData/elephant_campaign.xml`,
read once at game start; `src/WarElephants/ElephantCampaignPatch.cs`, four Harmony postfixes applied in
`OnBeforeInitialModuleScreenSetAsRoot` (id `warelephants.campaign`).

| cost | player's clan | AI | hooked on |
| --- | --- | --- | --- |
| Speed | -10%/elephant | -3%/elephant | `DefaultPartySpeedCalculatingModel.CalculateFinalSpeed`, added to the game's other factors, never below `min_speed` (1); "War elephants" in the tooltip; not at sea. The game floors at its own `MinimumSpeed` (1) at the end of the method; the floor is set again after ours |
| Food/day | 3/elephant | 1/elephant | `DefaultMobilePartyFoodConsumptionModel.CalculateDailyBaseFoodConsumptionf`, in the base so food perks cut it too; "War elephants" in the tooltip |
| Wage/day | 100/troop | 30/troop | `DefaultPartyWageModel.GetTotalWage` (moved from `GetCharacterWage` 2026-09-16: that method takes no `MobileParty`, so it cannot tell the player's clan from the AI. The postfix adds `(our wage - the troop's own tier wage) x count` for every elephant troop on top of what the game already summed) |
| Upgrade cost | 2000 (3000 Killer) | 500 (750 Killer) | `DefaultPartyTroopUpgradeModel.GetGoldCostForUpgrade`, instead of the tier-based price, for every troop in `<UpgradeCost troop gold gold_ai>`; perks no longer cut it. AI parties pay it too (`PartyUpgraderCampaignBehavior`) |

"An elephant" = every troop in the party riding a `war_elephant` (heroes too, by their battle
equipment) plus every spare War Elephant in its inventory. Wages are for the troops only. "The player"
is the whole clan, `MobileParty.ActualClan == Clan.PlayerClan`: the party the player controls, and any
led by a companion or family member. Every other party, AI lords included, gets the AI numbers.

Before this, elephants made a party FASTER: `DefaultPartySpeedCalculatingModel` counts every mounted
troop as cavalry (up to +30%) and a spare mount as a horse for a footman. That is left as it is; the
penalty outweighs it. If another mod replaces one of these models with its own, the patch on the default
does nothing: the log's `campaign models:` line (at session start) names the models in use.

### Elephants in sieges (2026-09-16, BUILT, NOT YET TESTED IN GAME)

The user has a separate mod, Siege Horses (`Documents/Siege Horses/`), that lets the player choose
cavalry for a siege assault from a menu, cap included. The ask here was narrower: elephants only, no
menu, no cap, and Siege Horses' own toggle for ordinary cavalry left alone.

**How the game blocks it.** Every siege spawn strips the mount: `Mission.SpawnTroop` always calls
`AgentBuildData.NoHorses(!spawnWithHorse)`, and `spawnWithHorse` is false whenever
`Mission.IsSiegeBattle`. The same flag is why `Mission.GetAgentTroopClass` also dismounts the troop's
*formation class* in a siege (`ElephantFormationBehavior.TroopClass` already mirrors that method for the
elephant formation, per "War elephants as their own formation" above).

**The fix**, `src/WarElephants/ElephantSiegeMountPatch.cs`, two Harmony prefixes, both gated on
`Mission.Current.IsSiegeBattle` and the same "is this character's mount a war_elephant" test the
formation code already uses (`ElephantFormationBehavior.RidesElephant`):

| patch | covers | applied |
| --- | --- | --- |
| `AgentBuildData.NoHorses(bool noHorses)` | every AI troop | with the mod's other early patches, `OnBeforeInitialModuleScreenSetAsRoot`; `TaleWorlds.MountAndBlade` is always loaded |
| `SandBox.SandBoxHelpers+MissionHelper.SpawnPlayer(ref bool noHorses, bool civilianEquipment)` | the player's own spawn, a separate method with its own bool | lazily, from a new `SubModule.OnBeforeMissionBehaviorInitialize`, once `SandBox.dll` is guaranteed loaded; `MissionHelper` is a private nested class, found by reflection, read straight out of Siege Horses' own working code for the identical problem |

`ElephantFormationBehavior.TroopClass` was changed alongside it: a siege elephant now checks
`RidesElephant` *before* the dismount block and returns formation 8 mounted, so the two never disagree
(an elephant standing dismounted in a mounted-only slot, or mounted in an infantry-classed one). Naval
battles and sally-outs are untouched; nothing lets an elephant keep its mount there either.

**Left alone, on purpose:** Siege Horses' own menu, cap and formation-sorting logic. The two mods do not
interact; an elephant now spawns mounted in a siege whether or not the player has toggled Siege Horses'
cavalry option that battle.

**UNVERIFIED, and the risk worth naming.** A siege scene's navmesh is built for men on ladders and
through breach points; whether it carries an elephant anywhere past the open field outside the walls is
untested. Siege Horses' own cavalry likely only matters on that same field, before the breach, for the
same reason. Nothing in this patch can fix a navmesh that will not carry the mount — it only stops the
game from taking the mount away before the question is even asked. Test on an actual siege assault
before trusting it: an elephant that finds no path through a breach may simply stand outside uselessly,
which is a mild failure, but has not been ruled out to be worse.

### Elephant Killer — the troop that rides it (2026-09-15, NOT YET TESTED IN GAME)

`we_elephant_killer`, "Elephant Killer": level 31, Cavalry, `Culture.aserai`, riding 170 (the
elephant demands 120), on `war_elephant` with `war_elephant_lamellar_armour`. Not hidden from the
encyclopedia, and in no troop tree or party: like `war_elephant_rider`, he is meant for Custom Battle.

| edition | file | gear |
| --- | --- | --- |
| War Elephants | `ModuleData/elephant_killer.xml`, registered in `SubModule.xml` after Items | Aserai Vanguard Faris set: `aserai_lance_1_t5`, `ornate_adarga`, `eastern_javelin_3_t4`, `aserai_sword_4_t4`, `brass_aserai_helmet_b_closed`, `aserai_scale_shoulder_b`, `aserai_full_scale_armor_on_chain`, `plated_strip_boots`, `mail_mitten_f`; face `fighter_aserai_noble` |
| ER War Elephants | `variants/ER_war-elephants/ModuleData/elephant_killer.xml`, swapped in by `make_er_variant.py` | after Eagle Rising's Sufet (`cla_carthage_heavy_chariot_1`): `cla_weapon_spear_long_kited`, `cla_carthage_shield_round_small_iron_carthage`, `cla_weapon_javelin_leaf_short`, `cla_carthage_weapon_kopis_2`, `cla_carthage_helm_thracian_beard_paint_blue_white_1`, `cla_carthage_cape_leopard_1`, `cla_carthage_body_musc_elephant_blue` (the elephant cuirass), `cla_carthage_legs_greaves_high_2`, `cla_carthage_arms_bracer_bronze`; face `cla_fighter_kanic` |

**The horns (2026-09-15, NOT YET TESTED IN GAME).** An elephant wearing `war_elephant_lamellar_armour`
hits another war elephant harder: its charge x1.5 (after the 150 cap and the momentum, so up to 225,
and it counts under RBM, where the raw charge is always over the cap) and its swipe, thrust and
running attack x2 (55 -> 110, 80 -> 160). Against people and other mounts nothing changes. The list
is `HornedHarnesses` in `ElephantCombatBehavior.cs`; add a harness id there to give it horns. Log
lines read `charge (horns x1.5): ...` and `swipe (horns x2): ...`.

**Health (2026-09-15, NOT YET TESTED IN GAME).** The user cut the elephant from 1280 to **600**, whatever
it wears (the howdahs' `body_armor` 26 stays). A mount's
health is set once, at spawn, from the horse item alone: `Monster hit_points + extra_health`
(`EquipmentElement.GetModifiedMountHitPoints`, from `Mission.CreateHorseAgentFromRosterElements`).
So `war_elephant` now has `extra_health="-300"` on the Monster's 900. The Monster keeps 900 because
`Agent.HandleBlow` also judges critical and low blows against `Monster.HitPoints`. No harness can
carry health in XML. For a while the DLL added 150 to an armoured elephant on its first tick; the
user swapped that the same day for armour: the lamellar armour's `body_armor` went **45 -> 70**. The
game's `DefaultStrikeMagnitudeModel.ComputeRawDamage` scales damage by 50 / (50 + armour), then takes a
flat 0.5 / 0.33 / 0.2 x armour off cut / pierce / blunt: x0.53 at 45, x0.42 at 70, the same 25 %
more toughness the 150 health gave on 600 (vanilla's best barding is 75-77). RBM computes armour its own
way. Our own charge and attack blows are `DamageCalculated` and skip armour, so this armour does not
soften another elephant's horns. Unchanged: the Monster's `absorbed_damage_ratio="0.55"`.

All nine ER items and the face were checked against Eagle Rising's own item and face files. ER
preflight lists them as missing, the known blind spot of check 7d (see the Eagle Rising edition
section). The ER edition was rebuilt the same day, so it now also carries the lamellar armour.

### THE INFINITE FREEZE, SOLVED: `as_elephant` had no stagger (2026-10-25, NOT YET TESTED)

**A modder friend of the user's found this, from one line of the game log, and he was right.** Credit
where it is due: two rounds of my own work on this freeze (the leg rate limit below, the parked
entities, the dangling attachment) were all aimed at the wrong thing. His log line:

```
[21:43:28.968] as_elephant does not contain act_stagger_backward_3
[21:43:28.968] as_elephant does not contain act_stagger_backward_3
```

His second point matters as much as the first: **hardening the crash paths cannot fix a freeze.** A
Harmony patch that swallows the error "will no longer give you an error, but the game will stay
frozen". Nothing in our C# is involved; the engine simply cannot find an animation it has already
committed to playing.

**Why the engine asks for it.** The stagger is NOT dispatched through `monster_usage_sets.xml`. Our
`monster_usage_strikes` table is a faithful copy of vanilla's horse table (4 rows: `impact="1"`, front
and back, `body_part="none"`) and it resolves `act_elephant_strike_*` correctly; preflight's parity
check passes. The stagger is a **collision reaction**:
`MissionCombatMechanicsHelper.DecideWeaponCollisionReaction` returns `MeleeCollisionReaction.Staggered`
whenever a **thrust** lands with `CombatHitResultFlags.HitWithStartOfTheAnimation`, and native then
plays `act_stagger_(direction)_(tier)` on the victim **by name, out of the victim's own action set**.
Pike and spear stabs. The 12 base names are hard-coded in managed `ActionIndexCache` and used by no
managed code at all, which is how you can tell native resolves them itself.

**Why it is our problem and not vanilla's.** `as_horse` has no stagger rows either, so a horse trips
the same lookup. It does not matter there: 200 hit points and `absorbed_damage_ratio="1.0"` mean a
horse stabbed hard enough to stagger is already dead or rearing. The elephant has **900 hit points
and `absorbed_damage_ratio="0.55"`**, so it survives those hits and is asked for the stagger again and
again. This is the same shape as every other elephant bug in this file: a vanilla gap that only a
creature this durable ever reaches.

**Why a missing row freezes instead of just looking wrong.** The heavy tier is a **chain**:
`act_stagger_(direction)_3` is followed by `_3_continue` and `_3_continue_stand`. When the first link
cannot resolve, the chain never advances and the agent stays in the stagger state for good. No crash,
no exception, no managed stack: exactly the "infinite freeze" the testers reported, and exactly why
BUTR reports were no help. It fits every detail of the tester's account too: freezes came when **his
side was losing and elephants were dying**, i.e. elephants under sustained pike and spear work.

**Fix (data only, no C#).** All **32** `act_stagger_*` types the engine defines are now bound in
`as_elephant`, in `ModuleData/action_sets.xml`, to `war_elephant_hit`:

* `war_elephant_hit` is the clip already bound to `act_elephant_strike_front` / `_back`. Its only flag
  is `enforce_lowerbody`: it is **not** `cyclic` and does **not** `lock_movement`, so every link of the
  chain finishes and the state clears.
* `war_elephant_idle` would have been the wrong choice and would have frozen the agent just as surely:
  it is `cyclic`, so it never finishes.
* The clip carries no `quad_movement`, as the rule at the top of `action_sets.xml` demands of a
  non-gait action (`tools/check_clip_flags.py` confirms).
* `alternative_group` values mirror vanilla's `as_human_warrior` rows exactly.

Verified: XML well formed, 32 stagger rows, no duplicate types, every row names a type the engine
actually defines, all 12 hard-coded `ActionIndexCache` staggers now answered, preflight **GO**.
Deployed to the base edition through the symlink (same hash on both sides).

**The ER edition does not have this fix yet.** `tools/make_er_variant.py` copies `action_sets.xml`
verbatim, so an ER rebuild picks it up with no extra work, but the standing rule is that ER is frozen
and the script is not to be run unasked.

**"His fix only worked on the older version" — what the 2026-09-19 zip actually shows.** The tester
sent `WarElephants.zip` (200 MB, his trusted build: DLL dated 2026-09-18, 120,320 bytes, against the
current 122,368). Compared file by file against the current module:

* **`action_sets.xml` in that zip is byte-identical to the one we shipped him, bar CRLF line endings.**
  So the missing staggers are present in the "working" build too. They are **not** a regression from
  the October crash work; they have been missing since the file was written on 2026-09-13. The fix for
  them is one XML file and does not depend on the DLL at all.
* The only other data change is cosmetic: the lamellar armour item moved out of `items/elephants.xml`
  into its own `items/elephant_armor.xml`. Every other `ModuleData` file is identical.
* The whole C# delta is the October crash round: one new class, `ElephantCrewDeathPatch` (prefix on
  `Agent.Die`), plus the lethal-blow guard in `ApplyShrugOff`, the panic leg rate limit, and
  `EverAboard` / `Unpin` / `OnCrewmanDying` in `ElephantCrewBehavior`. Nothing else.

**Our `Agent.Die` prefix does not disable his, and this was read out of Harmony rather than assumed.**
Harmony 2.4.2 `MethodCreator.AddPrefixes` emits the `if (!runOriginal) skip this prefix` guard **only**
when `MethodCreatorTools.AffectsOriginal` is true, i.e. only when the prefix returns `bool` or injects
`__runOriginal`. Ours returns `void`, so it is unguarded: it always runs and can never cancel the
original. His returns `bool`, so only he can cancel. The two coexist. The one thing of his that does
reach across is his `DieFinalizer`, which returns `null` for any non corrupted-state exception and so
swallows errors from the whole patched method, ours included: that hides problems, it does not stop
them. So there is no mechanical collision to explain "it does not work on the new version", and the
likeliest reading is simply that he validated his work on the September build.

**Why his patch silenced the log line and left the freeze, which is the useful part.** His
`SetActionChannelPrefix` redirects **every** action on a war elephant to `ActionIndexCache.act_none`
and returns `false`. That suppresses the lookup instead of satisfying it, so the `does not contain`
line stops printing while the stagger state still never resolves. His own experiment is therefore a
clean control: it rules out suppression and points straight at satisfying the lookup, which is what
the 32 rows do.

**The controlled test, if this is ever in doubt again:** the stagger fix touches no C#, so drop
`ModuleData/action_sets.xml` alone onto the September build and run it with his patch off. One file,
no DLL, no argument about versions.

**A bounded audit came out of this and is worth keeping.** Of the 214 actions the engine hard-codes in
`ActionIndexCache`, `as_elephant` now answers the 12 staggers; the rest that it does not answer are
human-only things no mount is ever asked for (cheering, pickup, smithing, trebuchet, conversation) and
`as_horse` answers almost none of them either. The only remaining hit-reaction names in that list are
`act_strike_bent_over` (`actt_strike_light`), `act_strike_fall_back_back_rise` and
`act_death_by_arrow_pelvis` (both `actt_fall`). `as_horse` binds none of the three, so they are left
alone for now; if a freeze ever recurs on a hit, bind them to `war_elephant_hit` and
`war_elephant_death` the same way. Reproduce the audit by diffing `Create("...")` in a decompiled
`ActionIndexCache.cs` against the `type=` attributes in `action_sets.xml`.

### The infinite freeze, and the panic leg rate limit (2026-10-14, NOT YET RE-TESTED)

**This was not the freeze.** The section above has the real cause. The rate limit below was a genuine
inefficiency and is kept, but the freeze survived it, which is what prompted the friend's log reading.

A tester on the parked build: five battles with elephants, **three ended in an "infinite freeze mid
battle"**, every time while **he was dead and his side (the one with the elephants) was losing, with
elephants dying**. A freeze is not the crash above: an AccessViolation closes the game, a hang means
something loops or waits forever.

**Our code cannot loop forever**: it has no `while`, no `do`, no recursion and no `goto` anywhere. So
this is engine-side work we ask for far too often. Found, and it is a regression from the 2026-09-18
panic rework:

`TickPanic` started a new leg when the leg timer ran out **or when the point 12 m ahead was outside the
battle area** — and that second test is true EVERY TICK for an elephant standing at the edge. A new leg
is not cheap: `Comfort` scans every agent in the mission, up to 19 native `IsPositionInsideBoundaries`
calls follow, and `NewLeg` zeroes `NextScriptedOrder`, which is the very throttle holding engine path
requests to one a second. So each such elephant asked the engine to re-plan a path every frame, after a
full agent scan. The 2026-09-18 changes made this far likelier: panics went 90/25 s to 120/40 s, and the
new comfort heading sends them on a consistent 80 m run that reaches the map edge, where they stick,
instead of milling about near the fight on short random headings. "His side losing" means riders dying,
and every rider death starts a 120 s riderless panic.

**Fix:** `MinSecondsBetweenLegs` (1.5 s) and `ElephantState.NextLegAt`; a leg can no longer start more
than once per 1.5 s, which bounds the agent scans and the path requests with it. Leg TARGETS were
already forced inside the battle area (`NewLeg` only accepts a heading whose 80 m endpoint is inside, and
falls back to the middle of the battle), so only the rate was wrong.

**If it still freezes**, the log is the discriminator: a flood of `panic leg N for ...` lines (and the
3000-line cap being hit) means the rate limit is still being out-run; quiet panic lines mean look
elsewhere, with the parked entities of 2026-10-13 as the next suspect, since `Release` no longer destroys
them. A hang needs a dump, not a BUTR report: Task Manager, Details, right-click `Bannerlord.exe`,
"Create dump file", then read every thread's stack with
`WinDbgX.exe -z "<dump>" -c "~*k; qq"`.

### Parking REVERTED, and the dangling handle fixed at the source instead (2026-10-14, NOT YET TESTED)

Two more BUTR reports on the parked build, both `AccessViolationException` on v1.4.8, and **neither in
`Agent.Die` any more**, which is where the first two landed: evidence that the lethal-blow guard did its
job. The new sites:

| report | tester's words | where |
| --- | --- | --- |
| 7FJ4DD | "finalizing battle" | the native call in `Mission.FinalizeMission` (IL 21 of a three-line method), reached by the normal `OnTick -> CheckMissionEnd -> EndMissionInternal` path: the engine tearing down the scene |
| EKWW4X | "reaching the enemies" | `Mission.Tick`, which is only `MBAPI.IMBMission.Tick(Pointer, dt)`. A single-frame stack with **no module attribution at all**, so it blames nobody; the engine faulted mid-update with 15 mods loaded |

**7FJ4DD looks like the parking regression.** It is the first teardown crash ever reported and it
appeared in the first build that kept these entities alive, which took the number surviving to native
teardown from "only a living elephant's howdah" to every howdah built in the battle. The user had asked
about that exact risk before we tried it. One mechanism was checked and **ruled out**: the pinned arrays
behind the quad physics bodies are not freed first, because `OnRemoveBehavior` is only called by an
explicit `RemoveMissionBehavior` and never by the end-of-mission path (`EndMissionInternal` sends
`OnEndMissionInternal`, removes and deletes every agent, frees resources, then finalises).

**So parking is reverted and the original use-after-free is fixed at the source:**

| change | where |
| --- | --- |
| The entities are destroyed again when the elephant dies, exactly as before 2026-10-13 | `Release` |
| `Howdah.EverAboard`: everyone ever put aboard, the dead included, since `Crew` drops a man the tick after he dies | `TrySpawnCrew`, `Release` |
| `Release` detaches EVERY one of them, corpses included, BEFORE anything is destroyed. The old loop walked `Crew` and skipped agents that were not active, which missed the dead twice over | `Release`, `Unpin` |
| A prefix on `Agent.Die` detaches a dying crewman and gives him his gravity back, so he never dies glued and weightless. The only hook early enough: `OnAgentRemoved` and friends all run after the native Die | `src/WarElephants/ElephantCrewDeathPatch.cs`, `OnCrewmanDying` |

The `Agent.Die` prefix runs for every death in the mission, so it is one `HashSet` lookup
(`_crew.Contains`) and an early return for anyone who is not crew. Log lines: `crew death patch: applied
to Agent.Die`, `crew: <name> is dying; detached from the howdah first`, and `crew released: ... (N ever
aboard, M detached before the entities were removed)`.

Kept from the earlier rounds: the lethal-blow guard (2026-10-13) and the panic leg rate limit
(2026-10-14). If a teardown crash still happens after this, parking is exonerated and the next suspects
are the quad physics bodies themselves (raw pointers into pinned managed arrays, `MakeBody`) and the
imported navmesh prefab faces.

### Superseded: why the howdah's entities were parked (2026-10-13)

Testers reported the mod "sometimes randomly crashes in battle" and blamed the howdah crews. Two BUTR
reports (one missile kill, one melee) both end the same way: `AccessViolationException` inside the
engine's **native** `Agent.Die`, reached through RBM's `RegisterBlow` and `Agent.HandleBlow` (our
`HandleBlowPrefix` is in that chain, which is why BUTR names this module). Managed `Agent.Die` is thin
— register the death, `Health = 0`, fix up `b.OwnerId` from `_lastHitInfo`, then the native call — so
the fault is engine-side, decided by the state of the dying agent or of the blow.

**What the code review found, and it is a real bug either way:**

1. A crewman who dies is **never detached**. He is glued to the anchor with `SetForceAttachedEntity`
   and `SetExcludedFromGravity(true)` when he boards (`TrySpawnCrew`); when he dies the tick only drops
   him from `h.Crew` ("dead: the corpse falls"), undoing neither.
2. `Release` skips agents that are not active before detaching, and by then a crewman who died earlier
   is not in the list at all — then it used to call `Remove(79)` on the anchor, deck, floor and walls.
   `SetForceAttachedEntity` leaves a handle to that entity inside the engine's agent state, so
   destroying it left the engine holding freed memory: a use-after-free whose crash can land later, on
   some other agent's death, which fits "random".

**The fix taken (option D of four offered): park the entities, never destroy them mid-battle.** Physics
off, the deck's navmesh faces detached and their face groups disabled, and the entity left alive for the
scene to destroy at the end of the mission. Chosen over tracking who is attached because it cannot be
defeated by a corpse we failed to track. Three things make it safe, all verified in code:

- It is **already what happens** to every howdah whose elephant is alive when a battle ends:
  `OnRemoveBehavior` removes no entities and says so ("the scene goes with the mission").
- The entities are `GameEntity.CreateEmpty(scene, ...)`, owned by the scene; `Remove()` was only an
  early destruction.
- **Nothing is moved.** A force-attached agent is carried by its entity, so parking the anchor
  somewhere else would drag any still-attached corpse under the map. Physics off and left in place
  costs nothing: no mesh to draw, no body to simulate, and a dead elephant's howdah is dropped from
  `_howdahs`, so `HoldCrew` never touches it again. Four inert entities per dead elephant.

**Also taken, the same day (option C): `ApplyShrugOff` now leaves a LETHAL blow exactly as the game made
it.** The user asked the right question about it ("shouldn't it only work for hits under a certain
number of damage so that the elephant doesn't get stuck in endless hit animation?"). It should, and it
did not: the rewrite fired on `attacking || damage < 35`, and an elephant in a melee is attacking almost
constantly, so **most elephants killed in a pike fight died with a killing blow flagged `ShrugOff` and
its `KnockDown` / `KnockBack` stripped** — a combination the engine never makes itself. `Agent.HandleBlow`
hands that very blow to `Agent.Die` (`if (Health < 1f) Die(b)`), which is where both crash reports land,
and then runs `HandleBlowAux` on an already dead agent. The guard is `b.InflictedDamage >= elephant.Health
- 1f` (HandleBlow kills below 1 health, not at 0, and our prefix sees the health before the blow). It
cannot weaken the anti-flinch feature: a killing blow has no animation left to protect. It also stops the
flinch sound being queued on the blow that kills, so only the death sound plays. Log line:
`shrug-off: LETHAL blow on ... left exactly as the game made it`.

**Still open, offered and not taken:** (A) a prefix on `Agent.Die` that detaches a dying crewman and
restores his gravity, so the death itself happens in a state the engine expects, and (B) detaching
corpses too in `Release`, as belt and braces. A is the one to add if a crew corpse is seen hovering at
howdah height after parking (nothing detaches it now), or if the testers still crash.

## Howdah crews — two soldiers fighting from the tower (WORKING 2026-09-12)

Four more harness items on the howdah's mesh (`elephants.xml`): `war_elephant_howdah_javelins`
(2 x four stacks of javelins), `_archers` (2 x bow, two quivers, sword), `_pike` (pike + four stacks
of javelins) and `_mixed` (one archer, one javelineer). Nothing about the crew is in the item.
`src/WarElephants/ElephantCrewBehavior.cs` reads which howdah a ridden elephant wears and looks it up
in `ModuleData/howdah_crews.xml`, whose troops live in `ModuleData/howdah_troops.xml`. See "Crews and
crew troops are XML" below; the code has a built-in fallback only. Crew spawn once per elephant, in a fight only (never in villages
or towns), and only for an elephant with a rider, whose team and party they take.

It took eight logged in-game tests. Every piece below is there because a test showed it was needed.

### The recipe

| piece | what | why |
| --- | --- | --- |
| Anchor | an empty entity moved every tick to `elephant.Frame x RigSpine2_023 x FloorOnSpine`, stood upright | the tower is 100% weighted to that bone; the offset is from the compiled rest (see the file's header) |
| Pin | `Agent.SetForceAttachedEntity(anchor)` | carries the man with the elephant; test 1 showed `IsAgentParentEntitySameAs` true from the first second |
| Lift | gravity off + the whole target frame every tick (`SetTargetZ`, `SetTargetPositionAndDirection`, `SetTargetUp`), no teleport — War Sails' `ClimbingMachine` recipe | up in 0.6 s (test 2). `SetTargetZ` alone with a teleport every tick never lifts anyone (test 1) |
| Solid floor | `ReplacePhysicsBodyWithQuadPhysicsBody` on an empty entity, `AgentOnly \| HasSteps \| Moveable \| TwoSided`, `wood_nonstick`, Disabled bit cleared — War Sails' plank bridge between ships | a navmesh does not hold a man with gravity on (tests 2 and 4). AgentOnly: arrows and javelins pass through |
| Gravity on once aboard | `SetExcludedFromGravity(false)` after the lift | **a gravity-less agent is in movement mode 8 (NoPhysics): the "endlessly falling" pose, and every ranged attack aborts ~0.12 s into the windup** — 48 of 49 in test 4. On the floor with gravity: mode 1 (Land), and they shoot (test 5) |
| Deck | Native navmesh prefab `ballista_a` (one flat quad, decoded from `NavMeshPrefabs/ballista_a.bin`), `ImportNavigationMeshPrefab` + `AttachNavigationMeshFaces`, scaled to +-0.30 m through the entity's frame, `UpdateAttachedNavigationMeshFaces` every tick | where they may walk; its edge stops the AI. The scale is honoured (probed in test 4) |
| Walls | four vertical quads at +-0.68 m, 1.25 m high, `AgentOnly \| Moveable \| TwoSided` (no HasSteps) | the howdah's wood is an item mesh with no physics, and bodies stood part-way through it (test 6) |
| No steering | never `SetTargetPosition` a man who is aboard | it makes him WALK to the point instead of riding; at 6 m/s the elephant left him 1.5 m behind (test 5) |
| Put-back | centre past 0.55 m (inside the walls it cannot pass 0.31) -> teleport just inside | walls leak under hard braking and acceleration (tests 7, 8). Teleports land now because there is a solid floor to land on |
| Lift through the walls | the walls' physics is off while anyone is being lifted | a lift towards a spot inside was blocked by the wall, and the man hung outside all battle (test 7) |
| Behaviour | `BehaviorValueSet.DefaultDetached`, `FireAtWill`, no `CanRide` / `CanRetreat` | they belong to no formation |
| Origin | `CrewAgentOrigin`: the rider's `BattleCombatant`, every hook a no-op | `BattleObserverMissionLogic` hands each agent's party to the scoreboard unchecked; every campaign consumer skips a troop missing from the roster (`AddTrackedTroop`, `CheckUpgradedCount`, SandBox `OnAgentRemoved`), so the roster is never touched |
| IsCrew | `Current` set in the constructor | `OnBehaviorInitialize` never ran for this behaviour; our own charge killed the crew (test 1) |

### The final test (test 8)

70 s with the javelin howdah, fast downhill runs and hard stops. Both men were aboard to the end
and threw 15 javelins (24 releases, 6 aborts). There were 3 real falls, each recovered, with the walls
off for about 0.3 s. **The walls leak:** the put-back fired 88 times, mostly out through the BACK
wall (y -0.55 to -1.0) as the elephant speeds up. The pinned man lags the floor by a tick, and a
thin quad lets him through. The put-back catches it and the user called it "better", but each one
is a small visible jump.

### Engine facts learned (1.4.8)

- `Agent.SetForceAttachedEntity(entity)` parents an agent to an entity; the engine carries him with it.
- `Agent.SetExcludedFromGravity(true)` puts him in movement mode 8 (NoPhysics). He can finish a
  melee swing but not a ranged attack, and he plays the falling pose.
- A navmesh never holds a man up; a physics body does. `ReplacePhysicsBodyWithQuadPhysicsBody` builds
  one from pinned `Vec3[]` / `int[]` buffers (`GCHandle.Alloc(..., Pinned)`).
- `SpawnAgent` and `TeleportToPosition` put a man on the nearest solid surface below the point, so on
  our floor if it exists and on the ground if it does not.
- `SetTargetPosition` on a carried agent overrides the carrying: he walks.
- A scaled entity frame scales the navmesh faces attached to it.
- A behaviour added in `OnMissionBehaviorInitialize` may never get `OnBehaviorInitialize`.

### Crews and crew troops are XML (2026-09-12)

Nothing about a crew is in code any more. The user asked to make their own crew troops, and to
add more crewed howdahs, all from XML:

| file | what | loaded |
| --- | --- | --- |
| `ModuleData/howdah_troops.xml` | the crew troops: ordinary `NPCCharacter`s (`we_howdah_javelineer`, `_archer`, `_pikeman`), `is_hidden_encyclopedia="true"`, registered in `SubModule.xml` as `NPCCharacters` | at game start |
| `ModuleData/howdah_crews.xml` | which troops ride in which howdah: `<Howdah item="...">` with up to two `<Crewman troop="..."/>`; optional `<Weapon id="..."/>` lines (up to 4) replace that man's four weapon slots | by `WarElephants.dll`, at the start of **every battle**; not registered in `SubModule.xml` (not a game XML type) |
| `ModuleData/items/elephants.xml` | the howdah items; a new crewed howdah is a copy of one with a new id and name | at game start |

Both XML files have step-by-step instructions at their top. A crewman fights with his troop's own
gear unless weapons are given. The first man stands front left, the second back right. The tower holds
two; extra lines are ignored and logged. Heroes are refused, because a second copy of a lord breaks
the campaign. If the crew file is missing or unreadable, the DLL uses built-in crews of native troops and
logs why. A troop or weapon it cannot find leaves that man or that slot out, also logged.
`war_elephant_howdah_mixed` (one archer, one javelineer) was added as the worked example of a new
crew: one item plus one `Howdah` block.

**Preflight check 7d** guards all of it:
- every `Howdah item` is a HorseHarness item
- every howdah has 1 or 2 crewmen, with no more than 4 weapons each
- every troop and weapon exists in the base game or this module; otherwise a note, since another loaded mod may define it
- the module's own crew troops use existing gear and a `BodyProperty` face
- every crewed-looking howdah item actually has a crew

### The knife stays in the skull (2026-12-25) — INSTALLED (repo and live), NOT YET TESTED IN GAME

The user's idea, approved in Blender (running, `for_review/knife_stays_2026-12-25/`): after a stab the knife stays in the wound, he takes
it out of there for the next one, after the third it stays and can be picked up.

Install/undo: `for_review/knife_in_game_2026-12-25/install_knife.py install|undo` (46 files, 24 new; old `.cs` in `before/`). Undo this BEFORE
undoing the wound. Dry run: `run_dry.sh <folder>` (120 tests). Clips: `scripts/stage11.py`, `grab_el.py`, `knife_man.py` (run from the scratch folder gx), data in `data/`.

- `rider_elephant_stab_1/2*`: same up to the hit, then he lets go (frame 26) and is back in the riding pose at 42. The elephant's stab clips and
  all crash clips are unchanged.
- New: `act_elephant_grab_1/2` + `_walk`, `_run` (42 frames). Both are the same clip except walking: a step is 60 frames and a stab 42,
  so after stab 2 the legs are elsewhere (`*_grab_2_walk`).
- Code (`Stab.cs`): `Move.Stab` 4 and 5 are the grabs. `DaggerInSkull` looks for a dagger on the head bone; nothing else remembers it, so he
  can stop and go on later. Hand takes it at frame 14, it comes out at 18 (blood). Key let go during the grab: no stab, the dagger is put away.
- From one stab to the next now 3.4 s instead of 1.75 s; key held: third stab after about 8 s.

### Blood on the skin, bloody tusks and the wound (2026-12-25) — INSTALLED (repo and live), NOT YET TESTED IN GAME

Install/undo: `for_review/wound_in_game_2026-12-25/install_wound.py install|undo` (12 new files in `Assets/war_elephant`, 10 caches,
DLL). `make_files.py` builds them, `check_files.py` reads them back, `fake_gore.cs` is the dry run. Code: `ElephantCombatBehavior.Gore.cs`.
Preflight 7c2 checks the meshes and materials.

- `we_blood_head` (4,063 triangles) and `we_blood_tusks` (2,074): the skin 4 mm further out, same UVs and weights. Added with
  `AgentVisuals.AddMultiMesh(mesh, (BodyMeshTypes)(-1))`, as the game adds a harness.
- The shader (`Shaders/Sources/shared_pixel_functions.rsh`) does `clip(alpha - g_alpha_ref)`. 40 copies of the material
  `we_blood` with falling `SetAlphaTestValue`, made once per battle, are swapped on the mesh.
- `we_wound_1/2/3`: one per stab, the smaller ones hidden with `SetVisibilityMask(0)`.
- Tusks: men killed or knocked out by a blow whose owner is the elephant (`KillingBlow.OwnerId`), all of it at 10; not the
  crew's or the rider's weapon kills, not horses, not men thrown off in the crash.
- An error switches it off for that battle and is logged as `gore: ...`.

How the picture was made and previewed:

The user: blood should gather on the head and face the more it bleeds, and on the tusks the more it kills.
`for_review/blood_on_skin_2026-12-25/`: `blood_on_skin.blend` (with `play.py`), `textures/we_blood_d.png`, `scripts/`.

- One 2048 picture on the elephant's own UVs. RGB is the blood, ALPHA is WHEN a spot gets bloody: 255 first, 12 last,
  0 never. Show where alpha is above a threshold and lower that threshold: the blood spreads without steps.
- `surf.py` (point per texel from the INSTALLED mesh), `flow.py` (drops that run downhill from `WoundInHead`; tusks
  from the tips up), `mat.py` / `show.py` (Blender). The mesh stores rows bottom up: the picture must be flipped.

- The wound (asked for by the user after the first preview): `scripts/wound.py` makes three small meshes, one per stab
  (292 / 636 / 742 triangles; opening about 15x5, 18x12, 23x20 cm), at `WoundInHead`, laid on the installed skin, with one
  1024 picture set `we_wound_d/_n/_s.png` (one quarter per stage, alpha = cut-out edge). Only one is shown at a time. The
  mesh cannot go below the skin, so the rim stands up and the depth of the hole is painted. Skin there hangs 91 % on
  `RigHead_039` in front and only 60 % over the whole patch (the rest is the neck). `wound.npz` holds the meshes.

### The bleeding wound (2026-12-25) — SECOND VERSION, CONFIRMED IN GAME

The user: barely any blood from the stabs, make it pour out. `ElephantCombatBehavior.Blood.cs`, nothing when
`ShowBlood` is off.

**Use only `psys_game_blood_sword_enter`, `_inside`, `_exit`.** They are the three the game uses for every hit
(`DefaultDamageParticleModel`) and are tinted dark red. The first version used `psys_game_blood_4`, `_5`, `_7`, whose
tint is white (1, 1, 1): the elephant bled SNOW, the user called it terrible.

- One effect is ten to fifty drops for half a second, so the wound pours by repeating them, left and right in turn:
  ten a second for 1.2 s after a stab, then slower, faster with every wound, over after 45 s.
- Two `_inside` on the head bone, restarted every 0.2 s (they emit only while moving; whether `Restart` repeats them
  in game is not known). They come off (`WoundedLies`, `WoundedLeaves`) before the game stores the corpse.
- Stains on the ground for 15 s; after the crash 14 s of blood at the wound and a growing pool.
- Only stabs do this. An elephant killed by enemies has just the game's normal hit blood.
- Log: `blood: 2 streams on the head, bone N, attached by the engine True` (seen); bad: `blood: no stream`.
- Dry run `for_review/blood_2026-12-25/fake_blood.cs`; `install_blood.py install|undo` (DLL only; undo this first,
  before `install_kept.py undo`). The white version is kept in `white_version/`.

### The corpse that vanished (2026-12-25) — SOLVED, CONFIRMED IN GAME

The user: every dead elephant's body disappears, stabbed or killed by enemies. Faults 1 and 2 below were fixed
first and the user tested: **it still vanished**, so they were not the cause. The log had the body in its place
(hips 1.08 m up, physics Disabled) and gone within a second.

**The cause, read from `TaleWorlds.Native.dll`; the fix built on it worked.** When the engine stores a
corpse (RVA `5b3bb0`) it compares each `ragdoll_bone_to_check_for_corpses_N` of the monster with the ground
below it. If one is more than **0.75 m** away the body is not stored but removed (`5b5092`). The elephant had
eleven such bones; in both death poses the hips, spine and neck lie 0.9-1.1 m up and the upper legs up to 1.6 m.

**Fix:** `monsters.xml` lists none of these bones any more, so the loop is skipped. The engine reads the list in
four places: two copy it, the other two loop over the count and do nothing at zero. Side effect: `5fa750` uses the
same bones to start the loose corpse physics when a dead body touches scenery; the elephant now keeps the last
pose of its death clip.

- Log: `no longer the agent's own body, stored as a corpse: True/False`. It cannot tell whether the corpse is still
  to be SEEN; only looking can.
- `for_review/corpse_kept_2026-12-25/install_kept.py install|undo`. Undo this before `install_corpse.py undo`.

The two earlier faults, real but not the cause:

1. **Corpse physics** (`SkeletonUserData` in `war_elephant_body_geo.tpac`). `_rootJoint` and `RigRoot_02` sit on
   the ground, 3 m under the hips. Each had a 120 kg corpse body there (one 1 m thick), tied to the pelvis with locked joints.
   Under a lying elephant they were 2-3 m below the ground. Nearly every joint was also allowed only 10 degrees, while the
   death poses bend up to 90. In a Blender simulation the old data flings the killed elephant 85 m up and
   pulls the stabbed one into the ground; the new data lies still within a second. That this is what the
   game does is inferred, not seen.
   New: the two ground bones carry a 1 kg ball at the HIPS, the pelvis is joined to `_rootJoint` past `RigRoot_02`
   (native `sheep_skeleton` joins its head past three neck bones), bodies fit the skin, limits hold every death pose.
   Unchanged: hit capsules, body types, which bodies are disabled (the eyes), 57 joints and none on a disabled body.
2. **`war_elephant_death` never lowers the hips**, so the body ends lying 1.9 m up in the air. The same
   movement with the height added (`new_death/`) was approved by the user in Blender and is installed.

- Log: `corpse of <name>, N s: hips .. m above where it stood, .. m from there; physics .., visible ..`
  (`ElephantCombatBehavior.Corpse.cs`). Healthy: about 0.9 m and staying there.
- `tools/elephant_skeleton_transplant.py` now writes this data (`tools/elephant_corpse_physics.bin`) after a Kit save.
  The repo had fallen behind the live build: its tool and elephant file still joined the disabled eyes (THE DEATH
  CRASH of 2026-12-12). Both are level again, with `tools/check_ragdoll_joints.py`.
- `for_review/corpse_2026-12-25/install_corpse.py physics|death|undo`, scripts and picture in `scripts/`.

### Stabbing your own elephant, and the crash (2026-12-25) — BUILT, NOT YET TESTED IN GAME

Hold `.` (key 6804) while riding. Animations approved by the user in Blender for a RUNNING elephant
(`for_review/kneel_knees_v3_2026-12-25/`); the standing and walking versions have the same head, trunk,
rider and crash with other legs, and were only checked by Claude. How it works: the class comment of
`ElephantCombatBehavior.Stab.cs`. The points that matter:

- A stab is a `Move` with `Stab` 1 or 2; 3 is the killing stab and the crash in one clip. A stab that turns
  out to kill changes over to the crash clip at the same frame.
- From the killing hit on the elephant has 1 health and takes no blows (`IsDying`, in
  `ElephantSelfDamagePatch`), until it lies and everybody it threw has landed. Then `Agent.MakeDead`
  with `act_elephant_crash_dead`; if that does not kill it, a plain `Agent.Die`.
- The rider comes off by a `CanDismount` blow (the old panic jump), then flies like a thrown soldier.
  `ElephantCrewBehavior.ThrowOff` lets the crew go.
- Blood: `psys_game_blood_sword_enter` / `_inside` / `_exit` at the wound; respects the game's blood option.
- The dagger is a game item attached to the hand bone (`AttachWeaponToBone`), later to the skull.
- The jump off in a panic is gone, unless the clips are missing or the key is unbound.
- NOT built: AI riders do not stab; the crewman who takes over a killed rider's seat.
- Log: `stabbing resolved`, `stab: the wound is ... m up`, `crash: ... is off after`, `lands`, and the bad one:
  `it is still alive after MakeDead`.
- Files, originals, undo: `for_review/stab_in_game_2026-12-25/` (`install_stab.py install|undo`; undo this
  before undoing the kneel).

### Forced kneel for getting on and off (2026-12-25) — BUILT, NOT YET TESTED IN GAME

New kneel, lying and standing-up clips (elephant and rider), approved by the user in Blender
(`for_review/kneel_knees_v3_2026-12-25/`). Same names, lengths and flags as before, but standing up is
now its own movement and NOT the kneel backwards, so the elephant can only turn round once it is down
(before frame 44, when no knee has touched the ground, the kneel is simply broken off).

- `ElephantMountPatch.cs`: postfix on `MissionMainAgentController.OnPreMissionTick` takes the Dismount bit
  out of `EventControlFlags` while the elephant is not down and clears `_autoDismountModeActive`; prefix
  on `Agent.Mount` for a riderless elephant. Player only.
- `ElephantKneelBehavior.cs`: `MayDismount` / `MayMount`; stands up when the rider rides forward, on the
  kneel key, when left alone (14 m) or when someone else rides it. If the kneel does not work the player is
  let through after 16 s.
- `FollowRider` leaves the rider alone while the game plays his mount or dismount (`IsClimbing`).
- Log lines to look for: `mount patch: applied`, `kneel DOWN sent`, `kneel: the player gets off`,
  `kneel: the player is off after`, and the bad one: `the game did not start the dismount`.
- Files, originals, undo: `for_review/kneel_in_game_2026-12-25/` (`install_kneel.py install|undo`).

### Crew rework (2026-12-25) — BUILT, NOT YET TESTED IN GAME

| what | how | log line |
| --- | --- | --- |
| Shoot first | they had `DefaultDetached` (ranged weight 0.02-0.04, native 2-5); `ShootFirst` sets Melee and Ranged itself. RBM rewrites weights only after `SetBehaviorValueSet`, which is not called aboard | `crew throw:` |
| Orders | every 0.5 s `FiringOrder` of the rider's formation; for the player's elephant the elephants' formation first | `order:` |
| Fleeing | `BattleEndLogic` wants every man `IsRunningAway`; set through the internal `SetAgentAIPerformingRetreatBehavior` when the mahout runs, or without one when all others do. They fade out with an elephant that leaves the map | `fleeing` |
| Enemy on the elephant | crew teleported beside it, no new crew for it | `an enemy has the elephant` |
| After the elephant | own flags back, Default behaviour, join the formation of their class or the nearest | `is on foot` |
| Bookkeeping | elephants by `Agent`, not by `Index` | |
| Steadier | floor, walls, deck and anchor put one step ahead (max 0.5 m); reach judged against both frames; back and side walls three deep, floor 1.15 m there | `cm ahead`, `PUT BACK` |
| Cover | `Mission.RegisterBlow` prefix: a missile whose path crosses the wall plane below 1.07 m is dropped | `wood stopped` |
| Ammunition | under 5 left: +1 arrow per 5 s, +1 javelin per 9 s | `low on ammunition` |
| Pike howdah | javelineer + archer, item id kept; `we_howdah_pikeman` unused | |

### Open

- **Kneeling**: the tower leans about 37 degrees while the men stand upright. The floor now moves 0.35 m
  to its low side, which helps but cannot make them fit; tilted men could not shoot.
- **Crew are extras, not party troops**: no XP, no casualties, and they are not in the roster.
- The howdah also fits horses (family_type 1; see "The howdah" above).

## Eagle Rising edition — ER_war-elephants (2026-09-12)

The user plays Eagle Rising (`EagleRising_IIPW`, installed, enabled in the launcher straight before War
Elephants). They asked whether loading War Elephants after it and pointing the crew XML at Eagle Rising
troops would be enough.

**For the crews, yes.** `howdah_crews.xml` troops and weapons are looked up by id during the battle, from
any loaded mod. **For our own crew troops, no.** Eagle Rising deletes **656 base-game items** (822 deletion
rules in `ModuleData/er_native_items/*.xslt`). Each patch sits beside a 62-byte placeholder `.xml`, and
that is what makes the game apply it: in `TaleWorlds.ObjectSystem`, `CreateMergedXmlFile` runs mod N's
XSLT over everything merged before it, then merges mod N's own XML. Among the deleted items is every weapon
War Elephants' crews carry (`eastern_javelin_2_t3`, `longbow_recurve_desert_bow`, `barbed_arrows`,
`aserai_sword_3_t3`, `simple_pike_t2`), three of their helmets, and the test rider's spear and shield.
Eagle Rising's own Numidian archer still carries `barbed_arrows`, which its own patch deletes.

The crew tests all ran **without** Eagle Rising: the 20:02 session's command line (`rgl_log_7728`) lists
no EagleRising module. That is why base-game javelins were there. There are **no id clashes**: Eagle
Rising defines no `war_elephant`, `as_elephant`, `we_howdah_*` or elephant skeleton, and its only mounts
are chariots.

The user chose a separate edition and kept War Elephants as it is: **a 1:1 copy with only the crews
different.**

| where | what |
| --- | --- |
| `tools/make_er_variant.py` | copies `Modules/WarElephants` to `<game>/Modules/ER_war-elephants`, then changes the Id and Name in `SubModule.xml` (two modules cannot share an Id), replaces the files in `variants/ER_war-elephants/ModuleData/`, and **removes what this edition does not carry** (see below). It checks that the replaced files still parse, and a marker file means it never deletes a folder it did not make |

**The Eagle Rising edition is the elephant and the howdahs only (2026-09-22).** The user: "remove the
elephant killer troop and the elephant armor from the ER version. so only the elephant itself and the
howdah (and their troops) stay. no human armor and no elephant armor." Three lists in the script do it,
and they are the place to change this:

| list | what |
| --- | --- |
| `NOT_IN_ER` | files and folders deleted from the copy: `ModuleData/elephant_killer.xml`, `ModuleData/items/elephant_armor.xml`, `ModuleData/items/dendra_armor.xml`, and the `Assets/` + `AssetSources/` folders `elephant_armor` and `human_armor`. An overlay file whose destination is in this list is skipped, so the exclusion always wins and the two lists cannot fight |
| `DROP_XMLNODES` | `elephant_killer`, whose `<XmlNode>` (and the comment above it) is cut out of the edition's `SubModule.xml` by text surgery, so the rest of the file's comments survive |
| `GONE_IDS` | checked at the end: the build FAILS if any live XML attribute in the edition still names `we_elephant_killer`, `war_elephant_lamellar_armour` or a `dendra_armor_*` piece. It caught a real leftover on the first run, the Elephant Killer's `<UpgradeCost>` in `elephant_campaign.xml`, which `strip_upgrade_costs` now removes from the copy rather than an overlay that would drift from vanilla's numbers |

**The lamellar armour item moved out of `items/elephants.xml` into `items/elephant_armor.xml`** for
this: `ModuleData/items` is registered as a folder, so a file that is not copied simply does not
exist, and no duplicated copy of `elephants.xml` has to be kept in step. Vanilla loads both files and
is unchanged.

Built edition, verified: items `war_elephant`, `war_elephant_howdah` and the four crewed howdahs;
troops the three crew plus the rider and four howdah elephants; `Assets/` down to `animations`,
`elephant_howdah`, `war_elephant`.
| `variants/ER_war-elephants/ModuleData/howdah_troops.xml` | the same three crew troops with the same ids (`we_howdah_javelineer`, `_archer`, `_pikeman`), so `howdah_crews.xml` is copied unchanged. Their gear comes from Eagle Rising's own troop templates, and they have Eagle Rising faces (`cla_fighter_nahasi` / `_jawwal` / `_kanic`). The archer carries Eagle Rising's `dawa_assyrian_bow_2` and `cla_scythia_steppe_arrows`, because the base-game bow and arrows its own Numidian archer uses are deleted by its patches |

Preflight check 0 fails if both editions are enabled at once. `--module <folder>` points preflight at
an edition, but its check 7d only counts the items of mods a module *declares* as dependencies. The
1:1 copy declares none, so 7d would report the Eagle Rising gear as missing there.

**The first build was not what was asked.** It filtered the copied files, re-geared the Custom Battle
rider, added a slinger howdah and launcher metadata. It crashed on equipping the elephant in the
inventory with the known native crash in `CharacterTableau.AdjustCharacterForStanceIndex`, reading
`[rax+10h]` with rax 0 (as on 2026-09-02). The game log just before it shows many lines of
`as_elephant does not contain act_elephant_*`. Those names come from our own
`monster_usage_sets.xml`: Eagle Rising defines no elephant usage set and no `act_elephant_*`
actions. The cause is not found.

**The 1:1 rebuild has been played** (2026-09-12 and 13, with RBM): campaign battles with crews, then
the party and inventory screens with the player's elephant equipped. The party screen drew the player
on the elephant, so `AdjustCharacterForStanceIndex` ran with the elephant mounted, and nothing
crashed. Why that crash stopped is not known.

**Rebuild after any change to War Elephants**: a DLL build, a Kit save or an XML edit.

## The elephant's own blows no longer hurt it (CONFIRMED IN GAME 2026-09-13)

With RBM on, the elephant died the moment it crashed into troops.

**Cause.** RBMCombat patches the private `Mission.RegisterBlow` with a prefix (`RegisterBlowPatch`).
Two of its branches send part of a blow back to the attacker:

| blow | sent back to the attacker |
| --- | --- |
| a mount's charge (`attacker.IsMount && collisionData.IsHorseCharge`, i.e. `ChargeVelocity > 0`) | blunt, `BaseMagnitude / 6` |
| a blunt blow with no weapon that is not a charge, a fall or an alternative attack | blunt, `BaseMagnitude / 2` |

Both go through `ComputeRawDamage`, are clamped to 0-2000, and are delivered with
`attacker.CreateBlowFromBlowAsReflection` + `attacker.RegisterBlow`. Our charge blows are the first
kind (`Hit()` passes the speed as `ChargeVelocity`); our swipe and thrust are the second. The game's
own `Mission.RegisterBlow` reflects `Blow.SelfInflictedDamage` the same way. At our charge magnitudes
the reflected blow reaches the 2000 cap. The elephant has 900 hit points.

**Fix.** `src/WarElephants/ElephantSelfDamagePatch.cs`: one Harmony prefix (id
`warelephants.noselfdamage`) on the private `Agent.HandleBlow(ref Blow b, in AttackCollisionData)`.
It drops a blow when the agent's Monster is `war_elephant`, `b.OwnerId` is that agent's own `Index`,
and it is not a fall. A reflected blow keeps the original's owner. Both the game's charge
(`ChargeDamageCallback`, attacker = the mount) and our `Hit()` (`new Blow(elephant.Index)`) make the
elephant the owner. A blow from another elephant carries that elephant's index and lands normally.

- `HandleBlow`, not `Agent.RegisterBlow`: `RegisterBlow` is a one-line wrapper the JIT can inline
  into its callers, which would bypass the patch.
- The blow is skipped whole, not zeroed. RBM's own `HandleBlow` postfix turns a 0-damage knockback
  or collision blow into a 1-damage hit reaction; it leaves a blow that still carries damage alone.
- Always on, independent of `SubModule.EnablePatches` (the old tableau guards stay off).

### Trap: never apply a Harmony patch in OnSubModuleLoad

The first build applied it in `OnSubModuleLoad`. The elephant survived its charges, but every
character in the inventory and party previews lost its pose: the screenshot showed the player lying
on his side on the ground next to the elephant. The user confirmed it appeared only with the patch.

The explanation, which fits the fix but whose exact trigger was not traced: patching compiles
`HandleBlow` on the spot, and compiling can run the static setup of the classes it touches.
`ActionIndexCache` resolves each named action exactly once, in that static setup
(`Index = MBAnimation.GetActionCodeWithName(name)`). Run before the game has loaded its actions,
`act_inventory_idle_start` and the rest stay unresolved for the whole session. The previews play
exactly those actions: the idle pose on foot, and when mounted the rider copies the mount's
channel-0 action, which is `act_inventory_idle_start` (`CharacterTableau.AdjustCharacterForStanceIndex`).

The patch now goes on once, in `SubModule.OnBeforeInitialModuleScreenSetAsRoot`. RBM applies all its
patches, a `HandleBlow` postfix among them, in `RegisterSubModuleTypes`, `OnGameStart` and
`OnBeforeInitialModuleScreenSetAsRoot`, never in `OnSubModuleLoad`. As a check, the patch log prints
what `act_inventory_idle_start` resolves to at that moment; -1 would mean the actions are broken.

### Evidence (ER edition, RBM on, 2026-09-13 12:25 session)

```text
12:25:13.648  self-damage patch: act_inventory_idle_start resolves to 4008
12:25:13.653  self-damage patch: applied to Agent.HandleBlow
12:28:36.291  self-damage patch: dropped the elephant's own blow #19 (2000 damage, charge)
```

20 of the elephant's own blows were dropped across 22 logged charges, and the elephant never went
down (no `crew released: the elephant is down`). The user reports the previews are normal again.
Before the fix (2026-09-12 21:55): `charge: War Elephant -> Wild Tribsmen  damage 3628446  at 7.7 m/s`,
then `crew released: the elephant is down` 10 ms later.

**Not yet tested:** that another elephant's charge still hurts ours. The patch is built for it.

## Charge momentum, the pike counter and panic (DESIGNED AND BUILT 2026-09-13, NOT YET TESTED IN GAME)

Agreed with the user over several rounds. The numbers are starting points, to be tuned after a
test battle. The goal: the charge is still spectacular, but only the front rank takes its real
damage; pike formations are the counter, and standing in front of pikes instead of circling round
for a fresh charge makes the elephant panic.

### Charge damage

| rule | value |
| --- | --- |
| Damage cap | **100** against people, **150** against any mount (horse, camel, elephant) |
| Damage per victim | min(the game's charge formula, cap) x momentum |
| Momentum | 100% at the start of a charge. The first **3** people or horses take it at full strength; after them each one multiplies it by 0.80 (person) or 0.68 (horse, camel) and is hit with what is left. Against infantry: 100 -> 100 -> 100 -> 80 -> 64 -> 51 -> 41 -> 33 -> 26 -> 21, then throws only. Another elephant is hit at the momentum there is and then leaves 0.30 of it, so a head-on crash stops both. History (all 2026-09-13, from the user's tests): 0.75 / 0.60 from the first victim on (100 -> 75 -> 56 -> 42 -> 32 -> 24) was too steep; 0.80 / 0.68 from the first victim on came next; then the three full-strength victims, which the user found "a lot better" (15:04 test) |
| Below 20% momentum | the charge has run out: victims are still thrown, for 1 damage (not 0: `Agent.HandleBlow` returns before `HandleBlowAux`, which does the knockdown, when damage is 0 or less) |
| Throws | every victim is thrown at full strength; only the damage falls off. Within one moment, the victim nearest the elephant's chest is hit first |
| Slowing | top speed x (0.4 + 0.6 x momentum), recovering 0.25 per second |
| Refill | momentum refills when the elephant's forward speed drops below the 3 m/s charge speed. This rewards circle charging |

Not done, by the user's choice: the RBM scale fix (RBM's `MountChargeDamage` is the mount's total
weight in kg, about 3,100 here, so our formula's raw number runs to millions) and armour. Under RBM
the raw number is always above the cap, so the first victim always takes the full 100 at any speed.

### Pikes

- **Only pike hits on the elephant count.** Not spears, not hits on the rider, not hits on the crew.
  A pike is a weapon whose usage is the game's pike usage: weapon description `TwoHandedPolearm_Pike`
  (native) or `cla_TwoHandedPolearm_Pike` (Eagle Rising), item usage feature `polearm:pike`. There is
  no pike `WeaponClass`: pikes and spears are both `TwoHandedPolearm`.
- How common they are: the base game has 5 pikes, and only 2 are carried by any troop (9 troop and
  equipment entries). Eagle Rising's `cla_sarissa_1` appears 248 times. Eagle Rising's long spear
  (`cla_TwoHandedPolearm`, carried by our ER crew pikeman) is a spear, not a pike.
- **Counting works in 10-second windows.** The first stab opens a window; when it ends, the count is
  back to 0. Three stabs, a reset, then four new stabs in one window are needed to panic.
- **3 stabs in the current window while charging:** the charge breaks. Momentum goes to 0 and top
  speed to x0.25.
- **While charging, pike stabs do double damage** (it ran onto the points).
- **4 or more stabs in one window, charging or not:** panic. It was 6 until 2026-09-15, when the
  user asked for 4.

### Panic

- **Triggers:** 4 or more pike stabs in one window, or the rider is killed or knocked out while
  riding.
- **Duration:** 120 s at riding skill 0, down to 40 s at 300 and above, linear. Riderless: 120 s.
  (90 / 25 until 2026-09-18, when the user asked for longer.) Stabs during a panic are not counted, so
  they neither extend it nor start the next one.
- **The run:** legs of about 10 seconds. **Every leg heads for its own side and away from the enemy**
  (the user, 2026-09-18: "as if it got scared and wants comfort"): the centre of friendly troops within
  150 m pulls at weight 1.0, the centre of enemies within 50 m pushes at 0.6, and on the first leg
  whatever just hurt it pushes at 0.8. Once it is within 15 m of its own the pull stops and it runs
  straight on, rather than picking a new heading — that random re-roll was what the user saw as "it
  runs a bit off then starts running in circles". A heading that would leave the battle area is bent
  by 25, 50, then 75 degrees either way before the old random search is used at all. Over the last
  quarter of the panic it slows to 45% of top speed. **It tramples everyone in its path, friend or
  foe** (the charge rules are unchanged, and the user wants exactly that: "not trying to kill them,
  but it will kill them by accident").
- **The player loses control.** A pop-up says so, with the key to jump off, in the middle of the
  screen (`MBInformationManager.AddQuickInformation`) and in red in the message log. A second one, in
  green, says when he has control again. The dismount key makes him jump off: he is knocked off like
  a lance hit and lands beside a running elephant, which can trample him like anyone else.
- **Crew** stay aboard and keep fighting.
- **Afterwards** a rider who stayed on gets control back. A riderless elephant stands, or walks
  slowly, until someone mounts it: anyone, of either side, with the riding skill the item demands
  (`difficulty="120"` on `war_elephant`; the game's own `Agent.CheckSkillForMounting` enforces it).

### How it is built

- `src/WarElephants/ElephantCombatBehavior.Panic.cs` is a second part of `ElephantCombatBehavior`
  (a C# partial class). It holds the per-elephant state, momentum, the pike counter and panic.
  `TickCharge` in `ElephantCombatBehavior.cs` applies the caps and momentum, nearest victim first.
- **Pike stabs are seen before their damage lands**: `ElephantSelfDamagePatch`'s `Agent.HandleBlow`
  prefix hands every blow another agent lands on an elephant to `ElephantCombatBehavior.OnElephantStruck`.
  The weapon is read from the attacker's equipment slot `b.WeaponRecord.AffectorWeaponSlotOrMissileIndex`,
  as `Mission.RegisterBlow` itself does. A weapon is a pike when any of the item's usages has a
  description or item usage ending `_pike`. Ends-with, not contains: "spiked" contains "pike".
- **Slowing**: `elephant.SetMaximumSpeedLimit(multiplier, true)`, the call the game's own formation
  code uses on mounts; `(-1, false)` removes it.
- **Rider death**: `OnAgentRemoved` with `Killed` or `Unconscious`, matched against the rider recorded
  on the last tick. A rider who dismounted earlier does not count.
- **Panic steering** has three cases, because the game moves them differently:

| who rides | how the elephant is steered |
| --- | --- |
| an AI rider | `SetScriptedPosition(GoToPosition \| NoAttack \| NeverSlowDown)` on the rider, re-issued every second; `DisableScriptedMovement` afterwards |
| the player | **His agent is handed to the AI for the panic** (`Agent.Controller = AgentControllerType.AI`, `TakeOverPlayer`) and then scripted exactly like an AI rider, with `MissionMainAgentController.IsDisabled = true` on top so his keys are dead in the view layer too. `GiveBackPlayer` undoes it on every way out (panic over, jump off, elephant gone, mission ending) — nothing may leave him AI-controlled. Writing his keys instead was the first design and FAILED in game (2026-09-17): see below |
| nobody | `SetScriptedPosition` on the elephant itself |

- **The player's jump**: the dismount game key (id 15 in `CombatHotKeyCategory`, the key
  `MissionMainAgentController` dismounts with) is read from `Mission.InputManager`, falling back to the
  key bound to it. He gets a `KnockBack | KnockDown | CanDismount` blow for 1 damage. If he is still
  mounted 0.6 s later, the game's `Dismount` event is sent. The game itself dismounts only under
  0.5 m/s: above that `MissionMainAgentController` brakes first.
- The kneel key ignores a panicking elephant.

**Five things only a test can prove**, each with a log line:

1. Whether `SetMaximumSpeedLimit` slows an elephant the player is riding. Compare the speeds in the
   `charge:` lines after the first few victims.
2. ~~Whether the player's elephant turns onto the leg's heading.~~ **SETTLED THE HARD WAY,
   2026-09-17: writing the player's keys does not steer the elephant. It is now handed to the AI.**
   History: the flags were first written as 0 (2026-09-15 ER log: one heading held for 6 s at
   0-2.8 m/s, with a "flip the turn direction" guess flipping back and forth); then the real
   `TurnRight` / `TurnLeft` flags were written, read out of `MissionMainAgentController.ControlTick`
   — which helped, but not enough. The 2026-09-17 19:52 ER log, the user: "the elephant just stands
   there and I can control it as normal":

   | leg | heading error across the leg | speed |
   | --- | --- | --- |
   | panic 1, leg 1 | 69 -> 69 -> 87 -> 65 deg | 0 -> 5.5 m/s |
   | panic 1, leg 2 | 81 -> 21 -> 3 deg (the one that worked) | up to 7.4 m/s |
   | panic 1, leg 3 | 75 -> 75 -> 75 deg | 1.1 -> 0 m/s |
   | panic 2, leg 1 | 152 -> 149 -> 150 deg | 2.2 m/s |

   The AI-ridden elephants in the same battle, on scripted movement: 114 -> 59 -> 23 -> 11 deg at up
   to 7.8 m/s. So the player path was the broken one, and it now uses the AI path.

   **Two engine facts that make it work, both read in the decompile (1.4.8):**
   `Agent.Controller` is a plain settable property over a native `SetController` call — switching the
   player's agent to AI and back is supported, and the setter restores `Mission.MainAgent` and
   `AgentFlag.CanRide` when it goes back to `Player`. `Agent.SetScriptedPosition` is native as well,
   so it needs no `HumanAIComponent` — which is exactly why it already drove a riderless elephant (a
   mount agent has no such component either). **An earlier revision of this document claimed the
   player could not be handed to the AI because `HumanAIComponent` is only added to agents created
   AI-controlled. That was wrong**; RTS Camera, which the user runs, does it every time its free
   camera is switched on (`Utility`: `MainAgent.Controller = AgentControllerType.AI`, and back to
   `Player` with `DisableScriptedMovement()`, `AIStateFlags = None` and the speed limits cleared —
   the recipe `GiveBackPlayer` follows).

   `SteerByInput` is kept only as the fallback for when the AI refuses the agent; the `panic`
   progress line says which is in use, and only prints `(turning right / left / no)` for the fallback.

   **Taking the controller is NOT enough on its own (2026-09-17 23:58 log).** The first build of the
   takeover worked as far as it went — the user: "i did lose control of it now, but it just froze in
   place" — and the log agrees: `AI-controlled: True` on every line and **0.0 m/s for the whole 25 s**,
   heading never changing, and then the same elephant moving (0 -> 2.7 m/s, 139 -> 107 -> 68 deg) the
   moment the player came off it and it fell to the riderless branch. So the scripted position was
   fine; the agent was simply not executing any AI.

   The rest of the recipe is RTS Camera's `Utility.AIControlMainAgent`, now copied into
   `TakeOverPlayer`: the game's own `AgentHumanAILogic.OnAgentControllerChanged` adds a
   `HumanAIComponent` when the controller changes (the `Agent.Controller` setter does notify every
   mission behaviour), but nothing **initialises** the components, **wakes** the agent (a player's
   agent can be AI-paused — `Agent.IsPaused` / `SetIsAIPaused(false)`, the likeliest cause of the
   freeze) or gives it a **riding order**. So after the controller change:
   `CommonAIComponent.Initialize()`, `HumanAIComponent.Initialize()`, `SetIsAIPaused(false)` if
   paused, `SetWatchState(Alarmed)`, and, in a formation, `SetRidingOrder(formation.RidingOrder.OrderEnum)`
   + `formation.OnUnitAddedOrRemoved()`. The takeover line logs whether the component is there and
   whether the AI had been paused.

   **And a fallback that cannot fail the same way.** If the elephant is still under 0.5 m/s 1.5 s into
   a leg while the player is under the AI, `ScriptedMoveMount` puts the scripted position on the
   **elephant itself** as well — the one mechanism the log proves moves this animal. It is a separate
   slot from `ScriptedMove`'s single `ScriptedMover` (which belongs to the rider), both aim at the same
   leg target, and `EndPanic` clears it with `DisableScriptedMovement`. The progress line then reads
   "scripted movement of the elephant itself (the player's AI did not move it)".
3. Whether a riderless elephant follows `SetScriptedPosition`. Nothing in the game moves a riderless
   mount that way. Watch `m to the leg's end` in the `panic` lines.
4. Whether the jump-off blow unseats the player (`the blow did not throw the player off` if not).
5. Whether AI riders obey the scripted position with RBM's AI patches loaded.

Log lines: `charge: ... momentum N%`; `elephant hit by X with Y (description, usage) -> PIKE / not a
pike` for the first 15 weapon hits on an elephant; `pike: ... stab N in T s`; `charge is BROKEN`;
`PANIC:`; `panic leg`; `panic <elephant>: leg N, S s left ... steered by ...`; `the player jumps off`;
`panic over`; `calm: ... was mounted by`.

**First test (2026-09-13 13:58, ER edition, RBM on).** Momentum worked as designed (100, 75, 56, 42,
32, 24, then throws for 1). The rider was knocked out and the elephant panicked riderless; the
riderless scripted movement **works** (132 -> 77 -> 29 -> 12 deg off course, speeding up to 5.8 m/s),
which settles question 3.

## The gait gap: no clip between 1.9 and 8 m/s (FIXED IN THE KIT AND CONFIRMED IN GAME 2026-09-13)

The user: riding it flat out, "it is just walking but really fast".

- **Paces.** Our `elephant` usage set mirrors vanilla's `horse` set exactly: pace 2 walk, 3 trot,
  4 canter, 5 gallop. Trot was bound to `war_elephant_walk`; canter and gallop to
  `war_elephant_charge` (body) and `rider_elephant_run` (rider).
- **Speed.** With W held the elephant tops out at its `MountSpeed`: 7.4 to 7.7 m/s in every RBM run's
  log. RBM computes it from the weights and the rider's riding skill against the elephant's difficulty
  120 (x0.9 at 120, up to x1.1 at 195), and caps mounts over 500 kg at 8. Vanilla's formula gives about
  7.7 as well. The charge clip was only ever seen at a gallop (double-tap W): 10.9 m/s in the vanilla
  test.
- **Not our new speed limit**: the run logged 7.4 m/s at the first charge hit, before any limit of
  ours. **Not RBM's absolute limit** either: `RBMAI.AdjustSpeedLimitPatch` patches
  `HumanAIComponent`, which only AI cavalry has.

**Change.** The 8 trot rows in `action_sets.xml` now play `war_elephant_charge`, and the rider's trot
slot is `rider_elephant_run` (`tools/rider_bindings.json`, then `python tools/rider_animations.py
--apply`; `action_sets.xslt` is generated, never hand-edited). Gait rows still resolve only to the
two gait clips. The cost: at the slow end of trot the run clip plays slowed down.

**Result of the trot remap (14:12 test): the charge clip played once, then the walk clip again.** A
`gait:` log line added for the test read `action -1` on channel 0 throughout: the quadrupedal
movement system does not put gait actions on the action channels, so it could not tell the pace.
It was removed.

**THE CAUSE: every gait clip's `quad_movement` usage carries a speed range, and nothing covers 1.9
to 8 m/s.** They are the three floats straight after the `quad_movement` tag in each per-clip
`_anm.tpac` (uncompressed, about 360 bytes):

| clip | floats (byte offsets) | reading |
| --- | --- | --- |
| `war_elephant_walk` | 1.52, 0.1, 1.9 (287, 291, 295) | loops every 1.52 m, used from 0.1 to 1.9 m/s |
| `war_elephant_charge` | 8.5, 8, 14.1 (289, 293, 297) | loops every 8.5 m, used from 8 to 14.1 m/s |

They look like a vanilla horse's walk and gallop values. Vanilla fills 1.9 to 8 m/s with its trot and
canter clips; we have neither, so below 8 m/s the game keeps the walk clip and speeds it up, about 5x
at 7.4 m/s. The trot remap only started the charge clip for one cycle before the game picked a clip
by speed again. **The Kit's labels** (read off vanilla `horse_stand_for_movement_data` in the inspector,
2026-09-13): the three numbers are **Loop displacement** (the metres one cycle of the clip covers,
which sets how fast it plays at a given speed), **Pace switch limit min** and **Pace switch limit
max**. My first reading of the first number as a natural speed was wrong; the fix below worked
because it is the limits that decide which clip plays.

**The fix is in the Kit, on `war_elephant_charge`'s `quad_movement` usage:** 8.5 becomes 7.4 (meant
as the top speed; it is really the loop displacement, so the legs now cycle about 15% faster than
before, which is harmless), 8 becomes 1.9
(the charge clip takes over where walk stops), 14.1 stays. Then Save (Publish does nothing), close
and reopen the Kit so the clip's `RuntimeDataCache` entry is recompiled, check its Size in KB is above
zero, and run preflight. Read the floats back from the tpac to confirm. The cost: below about 3 m/s
the run clip plays slowed down. The trot remap stays, because it agrees with the new range.

**Done by the user, 2026-09-13 14:23.** The tpac reads 7.4, 1.9, 14.1 at offsets 289, 293 and 297.
Its RuntimeDataCache entry (`8B4A130F-53E4-41CD-8E3C-46D2F98FE9C3.rdc`, 27,020 bytes, the size this
file records for the charge clip) was rewritten in the same second. Preflight GO, and the ER edition
was rebuilt with it. **Confirmed in game by the user**: the charge clip now plays at full speed.

### Standing still walks in place (found 2026-09-13)

The user: the elephant never plays its idle; it walks in place. It is not the walk clip's range (its
lowest speed is 0.1). Standing is pace 1 with no direction in the `elephant` usage set, which
dispatches `act_elephant_stand_for_movement_data` (and `act_horse_stand_for_movement_data`), and both
are bound to `war_elephant_walk`, which the game plays at its normal rate at speed 0. Vanilla binds a
dedicated clip, `horse_stand_for_movement_data`.

`war_elephant_idle` cannot simply take the rows. It carries `cyclic` only, no `quad_movement`, and its
step points are unset (-1, -1, -1, -1 at offsets 149-161 of its tpac). A movement action on such a
clip is the 2026-09-02 null-gait crash. No installed mod ships a loose standing clip to copy values
from.

Plan: in the Kit, read vanilla `horse_stand_for_movement_data`'s flags, clip usages and
`quad_movement` numbers. Make a new clip, `war_elephant_stand_for_movement_data`, on the idle's
skeleton animation with those settings. Restart the Kit and check its Size in KB. Then bind the two
`stand_for_movement_data` rows to it, add it to preflight's gait-clip list, and run preflight.

**Vanilla `horse_stand_for_movement_data`, read in the Kit inspector 2026-09-13:** source
`anim_horse_all` frames 532-632 (4.2 s, 23.81 samples/s), step points **-1, -1, -1, -1**, blend in
0.8 and out 0.8, **no flags** (not even `cyclic`), and a Quadrupedal movement usage with Loop
displacement **0**, Pace switch limit min **-0.4**, max **0.4**. So vanilla's own standing clip
carries `quad_movement` with unset step points, the combination blamed for the 2026-09-02 crash
(there on `look_right`, bound to moving turn-head actions). A standing clip with zero loop
displacement is evidently a different case. The new clip copies these settings onto the idle's
animation.

**Done 2026-09-13.** The user made `war_elephant_stand_for_movement_data` in the Kit: skeleton
animation `war_elephant_idle`, frames 2-42 (1.667 s), step points unset, blend 0.8 / 0.8, no flags,
Quadrupedal movement 0 / -0.4 / 0.4 (all read back from its tpac). The first save left a 0-byte
`8DC13B99-2BE1-4755-911F-8843BF7B59E2.rdc.rtemp`, the same half-finished cache that caused the
2026-09-11 gallop crash. A Kit restart compiled it: `.rdc` 18,589 bytes at 15:01, the same size as the idle's, which plays
the same frames (the inspector showed about 24 KB). Both
`stand_for_movement_data` rows now point at it. For preflight, the clip is in `check_clip_flags.py`'s
gait list, and `BORROWED_ANIMATION` in `preflight.py` tells the hollow-clip check that it plays the
idle's skeleton animation: that check assumed every clip has a `_geo.tpac` of its own name.

**Confirmed in game** (15:04 test, base edition): "a lot better".

## Charges hit other elephants' mahouts (FIXED 2026-09-13 WITH OPTION C, CONFIRMED IN GAME)

The user: elephants kill the riders of neighbouring elephants, and those elephants then act panicked.

15:04 test (base edition, charges up to 11.8 m/s): 11 of the 29 charge blows landed on
`War Elephant Rider`s (damage 1, 71, 48 killed, 2, 1, 1, 1, 14, 100 killed, 80, 64), and **none on
their elephants**. The crush zone is a box on ground positions, 1.0-3.4 m ahead and 1.4 m either
side. A mahout sits forward on his elephant's neck, so his ground position can be inside a
neighbour's box while his elephant's is not: he is crushed 3 m up in the air. `CanDismount` throws him
off even for 1 damage.

No `PANIC:` line was logged for the two deaths. Most likely both men had already been thrown off by
earlier 1-2 damage hits, so their elephants were riderless and moving on the game's own riderless
behaviour. That is inferred, not proven.

Options put to the user: (a) nobody sitting on an elephant (mahout or crew, friend or foe) can be
reached by any elephant's charge or swipe; (b) friendly elephants and their riders never hit each
other; (c) both, with enemy elephants' bodies still colliding (150 damage, stops both).

**The user chose (c).** `ElephantCombatBehavior.IsVictim`, which the charge and the swipe share, now
also spares anyone whose `MountAgent` is a war elephant (mahouts; howdah crews were already spared by
`ElephantCrewBehavior.IsCrew`), and any war elephant on the same side. An elephant's side is its
rider's team, else the team it last carried a rider for (`ElephantState.LastTeam`), else its own
`Team`, so a riderless friendly elephant is still recognised. Teams compare with `Team.IsFriendOf`,
so allied teams count as the same side. `Agent.IsFriendOf` is a native call whose handling of
riderless mounts cannot be read, so it is not used.

**Confirmed in game** by the user: neighbouring mahouts stay on, friendly elephants no longer hurt
each other.

## Attacks on the move, AI attacks and shrug-off (CONFIRMED IN GAME 2026-09-13)

The user: the attacks needed the elephant standing still and unhit. Standing, Space plays the horse
rear, which the engine only allows at a standstill, and our rear is the trunk swipe. Moving, Space
is the horse jump (our jump rows play the walk clip, and the engine still makes the elephant hop).
Any hit played a strike reaction (`war_elephant_hit`) that cancelled the swipe, so it could not be
used near a crowd. A hit carrying `MakesRear` also played `act_horse_rear_damaged`, which is bound to
the swipe clip: arrows made the elephant swipe at nobody, with no damage (our damage window only
knows `act_horse_rear` / `act_elephant_rear`).

The user's choices, all in `src/WarElephants/ElephantCombatBehavior.Attacks.cs`:

- **Space while moving: a running tusk attack, through our code.** `MissionMainAgentController`
  turns Space (game key 14) into `Rear` (4) when a mounted player's `MovementVelocity` is under
  0.3 m/s and `Jump` (8) otherwise. `TickPlayerAttack` clears `Jump` in `OnMissionTick`, which runs
  after the controller's `OnPreMissionTick` and before the agents tick, so the engine never jumps,
  and plays `act_elephant_attack_running` on channel 0 with `ignorePriority` (as the kneel key does).
  That action type already existed, bound to the tusk sweep, and nothing triggered it. Standing
  Space is unchanged (rear = swipe). Its hit window is the tusk sweep's thrust window.
- **The running attack clip, `war_elephant_attack_run`**: the charge's legs and body with the tusk
  sweep's head, neck and trunk, built in the live Blender from `Clean60_Charge_FIX` and
  `Clean60_Attack_TuskSweep_FIX`. It must NOT carry `lock_movement` (both existing attacks do, which
  is why they only work standing). Until it is imported and bound, `act_elephant_attack_running` still
  plays the tusk sweep, which would stop a running elephant: do not test the running attack before.
- **AI riders attack on their own** (`TickAiAttack`): when an enemy on foot is within reach in front
  of the head (the swipe's reach), a standing or slow elephant (under 1.5 m/s) swipes and a moving one
  does the running attack, then waits 5-7 s. Checked every 0.25 s. The blow still lands on anyone in
  the arc. AI never presses Space, so before this AI elephants never attacked at all.
- **Shrug-off** (`ApplyShrugOff`, called from `ElephantSelfDamagePatch`'s `HandleBlow` prefix after
  the pike check): hits under **35** damage, and every hit taken while attacking, get
  `BlowFlags.ShrugOff`. That is the game's own no-flinch flag: `MissionCombatMechanicsHelper.
  DecideAgentShrugOffBlow` sets it for hits under the victim's stagger threshold, and the melee code
  reads it (`isShruggedOff`). `KnockBack` / `KnockDown` are dropped from a shrugged-off hit, and
  `MakesRear` from every hit. The damage itself still lands.

**The clip, built 2026-09-13** in the live Blender (`war_elephant_RIDER_CANON.blend` opened, not
saved) by `tools/elephant_attack_run.py`, run through the bridge (`python tools/blender_mcp_client.py
--port 9877 --code-file tools/elephant_attack_run.py`). It captures the file's base pose, then for
each of the tusk sweep's frames 0-53 samples `Clean60_Attack_TuskSweep_FIX` for the 34 bones from
`RigNeck1_037` down (neck, head, jaw, ears, eyes, trunk) and `Clean60_Charge_FIX` for the rest, the
charge looping over its 42 frames. The two unkeyed root bones stay unkeyed. It keys that into
`Clean60_Attack_Run` (53 bones) and exports it exactly as `elephant_live_export_60.py` exports the
other 21 clips, to `art/bannerlord_export_reworked/war_elephant/animations/war_elephant_attack_run.fbx`
(591 KB). `tools/audit_elephant_exports.py` passes every per-file check on it (its expected clip count
is now 22).

**Imported by the user, 2026-09-13 16:32** (unit m, Convert to Z-up on, as every elephant clip: the
file is Y-up). Flags `client_prediction` and `enforce_all` (the tusk sweep's, without
`lock_movement`), frames 0-53 (2.208 s), blend 0.2 / 0.4, step points unset, no clip usage, all read
back from its tpac. Cache `6EC6C8C1-30D6-420A-A06F-4AFD7F2695E4.rdc`, 33,953 bytes, compiled on the
first save this time. `act_elephant_attack_running` now plays it. The rider's row for that action is
still `rider_elephant_walk` (the rider tool's attack slot); if the rider looks wrong during the
running attack, that is the row to change.

**First test (16:35, base edition): the running attack never played.** The log: the action resolved
(5168); AI riders started it four times at 7.5-9.6 m/s, and not one hit ever fell in its window; and
the player's Space was never caught at all. Three causes, three fixes:

- **No priority.** `SetActionChannel(..., ignorePriority: true)` replaces the current action, but the
  gait lives on the same channel and the movement system took it straight back. The attack now plays
  with `AnimFlags.amf_priority_rear` (0x4A), the priority the standing rear has. (Other priorities:
  continue 1, attack 0xA, kick 0x21, mount 0x40, striked 0x50, die 0x5F.) `SetActionChannel` returns
  whether it was accepted; the log now says `REFUSED` if not, and an `attack check:` line 0.2 s later
  says whether the elephant is still playing it or it was `REPLACED`.
- **The wrong type.** `act_elephant_attack_running` was declared `actt_mount_strike`, inherited from
  the Alliance.Wargs template. That is `ActionCodeType.MountStrike`, the last of the Strike codes
  (48-52), the being-hit reactions. It is now untyped, like `act_elephant_rear` and `_kick`, which work.
- **Space arrives as Rear, not Jump.** `MissionMainAgentController` picks Rear or Jump from the RIDER's
  own `MovementVelocity` (0.3 m/s), and a rider hardly moves relative to his mount, so at a gallop
  Space can still arrive as Rear. `TickPlayerAttack` now takes either: moving above 1 m/s, both flags
  are cleared and the running attack plays; a Jump while slow becomes the swipe (no hop); a Rear at a
  standstill is left to the game's own rear (the swipe). Checked against the tick order: the input is
  written in `Mission.OnPreTick` (an engine callback that first waits for the previous agent tick),
  then `OnMissionTick` runs, then the agents tick, so clearing a flag in `OnMissionTick` is in time.

**Second test (16:45, base edition, the player riding alone): still nothing.** The log has no
`attack:` line at all: `TickPlayerAttack` never saw Rear or Jump in `EventControlFlags`. So the
flags the controller sets are already consumed by the time `OnMissionTick` reads them; the
tick-order reasoning above was wrong about that. The key is now read directly
(`JumpKeyPressed`): the keyboard key bound to game key 14 (Jump, Space by default) is looked up
once through `HotKeyManager.GetCategory("CombatHotKeyCategory")`, so rebinding still works, and read
with `Input.IsKeyPressed`, the way the kneel key is read. `Mission.InputManager` is only the fallback:
the mission creates it as an empty input context (`TaleWorlds.MountAndBlade.cs:55834`). Moving above
1 m/s, the key starts the running attack; at a standstill Space is left to the game, whose rear is the
swipe. At speed the game's own Rear does nothing, so nothing needs suppressing. The first 20 presses
while riding are logged: `space: <elephant> at S m/s, key True/False, flags F -> ...`.

**Third test (16:51, base edition): the player's running attack works** (the user: "it worked"). 50
Space presses seen; 39 of 41 running attacks still playing 0.2 s later, 28 hits in its window. The
user then reported three things:

- **"The AI isn't using the attack animations at all."** The log disagrees in part: AI riders
  attacked 21 times (8 running, 13 swipes) and every one held. But that is 21 in seven minutes: the
  trigger wanted an enemy ON FOOT within the bare reach (2.35 m of the head), and a charge crushes most
  people before they get there. Now any enemy triggers it (on foot, mounted, or the mount of an enemy,
  `IsEnemyOfRider`), within the reach plus 1 m (the swing lands about 0.7 s after it starts), every
  3-5 s instead of 5-7.
- **Extra damage for the running attack:** `RunAttackDamage` 80; the swipe and thrust stay at 55.
- **"It doesn't damage horses and camels."** In this and every earlier log, not one blow landed on a
  mount of any kind (no `(mount)` line ever), while their riders were hit constantly. The engine's
  nearby search (`Mission.GetNearbyAgents` -> native `get_nearby_agents_aux`) evidently leaves mounts
  out. `CollectNearby` now adds every active mount within the radius (collected once per tick in
  `TickAll`'s pass over `Mission.Agents`), for the swipe, thrust, running attack, charge and the AI
  trigger. So horses, camels and enemy elephants take the swipe (55), the running attack (80) and the
  charge (cap 150 x momentum), and the enemy-elephant collision can happen at all; the earlier "tests
  passed" on friendly elephants was trivially true.

Also: 2 of the 41 running attacks were cut short by `act_elephant_strike_*_while_moving` (indices
5212/5213; our action types number in file order, `act_elephant_attack_stand` = 5167): a hit reaction's
priority is 0x50, above rear's 0x4A. The attack now plays at 0x51, the value `AnimFlags` names
`amf_priority_fall_from_horse`: above any hit reaction, below death (0x5F).

**Fourth test (17:27, base edition): confirmed**, the user: "working great". AI riders attacked 62
times (21 in the third test) and the player 13; all 75 were still playing 0.2 s later, none replaced
or refused. 47 running-attack hits landed. **24 blows landed on mounts, the first ever**, and 4 of them
killed, e.g.:

```text
17:28:40.162  running attack: War Elephant -> Nahasawi (mount)  damage 80  health now 135
17:28:40.236  charge: War Elephant -> Nahasawi (mount)  damage 150  at 11.8 m/s  momentum 100%  health now 0
17:28:40.349  charge: War Elephant -> Nahasawi (mount)  damage 102  at 10.4 m/s  momentum 68%  health now 33
```

## Elephant sounds (BUILT 2026-09-13, NOT YET TESTED IN GAME)

Reference, from a friend of the user: https://docs.bannerlordmodding.lt/modding/sound/.

- **The files.** The user's recordings are in the repo's `sounds/` folder: `eelphant_hit.ogg` (1.12 s),
  `elephant_attack.ogg` (2.48 s), `elephant_death.ogg` (4.56 s), all Vorbis, 48 kHz, **stereo**. A
  sound placed in the world wants one channel, so ffmpeg (installed through winget, 9.0.1) made mono
  copies into `Modules/WarElephants/ModuleSounds/` as `war_elephant_attack.ogg`, `war_elephant_hit.ogg`
  and `war_elephant_death.ogg`. The originals are untouched.
- **`ModuleData/module_sounds.xml`** declares them `is_2d="false"` (heard from the elephant),
  `sound_category="mission_voice_shout"`, pitch 0.92-1.08 (death 0.95-1.05). A sound with no valid
  category never plays. The docs report `mission_ambient_3d_small` / `_medium` fading with spawn
  distance; the installed sound mods (MasterStrikes, HomesteadsReloaded, FieldSiegeEngines) all use
  `is_2d="true"`, the fallback if positional turns out silent.
- **Registration**: `project.mbproj` now has
  `<file id="soln_module_sound" name="ModuleData/module_sounds.xml" type="module_sound" />`, exactly
  as Native's own project.mbproj and all three of those mods have it.
- **Playing** (`src/WarElephants/ElephantCombatBehavior.Sounds.cs`): `SoundEvent.GetEventIdFromString`
  once per mission, then `SoundEvent.CreateEvent(id, Mission.Scene)`, `SetPosition`, `Play`. Each sound
  follows the elephant's head while it plays, and is released once it has ended, kept at least 0.5 s
  and at most 6 s. All are released when the mission ends. `SoundEvent.Release()` stops a sound that
  is still playing, so it is only called on finished ones.

| sound | when | cooldown |
| --- | --- | --- |
| `war_elephant_attack` (the trumpet) | every new swipe, thrust or running attack, however started (Space, the AI, the game's own rear); every charge it starts (crossing 3 m/s, 0.5 m/s hysteresis); a panic | 3 s per elephant; a panic always |
| `war_elephant_hit` (the scream) at a panic's start | 2026-09-18, the user's ask: a panic now opens with the hit scream and then the trumpet (`PlayHitScream`, which stamps the hit cooldown so a stab in the same moment cannot double it) | ignores the cooldown, once per panic |
| `war_elephant_hit` | a hit it flinches from: not shrugged off, so 35 damage or more and not while attacking. Queued from the `HandleBlow` prefix and played on the next tick | 2.5 s per elephant |
| `war_elephant_death` | its death (`OnAgentRemoved`, `Killed`), at the body | once |

Log lines: `sounds resolved: attack=N hit=N death=N` (-1 means not found), `sound: trumpet (charge |
swipe | thrust | running attack | panic) for ...`, `sound: hit`, `sound: death of ...`.

**Confirmed in game** by the user: "it worked perfectly".

### Footsteps (built 2026-09-13; the elephant's own sound class not yet retested)

The user: the elephant walked and ran to **horse hooves**. Engine footsteps come from the gait clips'
`make_walk_sound` flag, in the Monster's `sound_and_collision_info_class` (`horse`), and they only take
`event:/` sounds, so a module sound cannot be plugged in there. Instead:

- **The user's recordings** (`sounds/elephant_walk.ogg` 5.64 s, `elephant_run.ogg` 3.51 s, stereo 48 kHz)
  are loops of several steps, not single footfalls. Mono copies are `ModuleSounds/war_elephant_walk.ogg`
  and `war_elephant_run.ogg`, declared in the game's own mount footstep categories
  (`mission_horse_walk`, `mission_horse_gallop`).
- **`TickSteps`** gives each elephant one looping footstep sound at its feet: walk from 0.4 m/s, run
  from 2.0 m/s (the gait clips switch at 1.9), back to walk below 1.7, none below 0.25. A loop that ends
  is restarted; a change of gait stops the old one. Stopped when the elephant is gone and when the
  mission ends. Log: `steps: <elephant> walk | run at S m/s`.
- **The hooves go in the Kit (the user's step):** untick `make_walk_sound` on `war_elephant_walk` and
  `war_elephant_charge`, save, close and reopen the Kit, check both clips' Size in KB. Nothing checks for
  that flag: `check_clip_flags.py` only checks `quad_movement`, and `ELEPHANT_RESEARCH.md` says gait
  clips "normally" carry it. If the hooves survive without the flag, the fallback is the Monster's
  `sound_and_collision_info_class`.
- **Done by the user, 17:59-18:01.** Read back from the tpacs: both clips now carry only `cyclic` and
  `quad_movement`; the step points (walk 0.25 / 0.5 / 0.75, charge 0.11 / 0.25 / 0.38 / 0.67) and the
  pace limits (walk 1.52 / 0.1 / 1.9, charge 7.4 / 1.9 / 14.1) are unchanged. Caches: walk
  `3E8E59AB-0111-497B-9DB2-14E0F9A096C5.rdc` 38,518 bytes, charge `8B4A130F-...rdc` 27,020 bytes (its
  last save was 18:01, after the cache; a flag does not change the keys the cache holds).
- **Possible side effect to watch:** in Native's `collision_infos.xml` the horse class's per-pace
  `collision_effect` carries the hoof dust particles (`psys_game_hoof_default_col_s`,
  `psys_game_hoof_dust_on_default`) together with the sound. If the dust disappeared with the flag, the
  route back is our own sound class in a module `collision_infos.xml` (registered in `project.mbproj`
  as `soln_collision_infos`) that copies the horse's particles with no sound, as Alliance.Wargs gives
  its warg its own `warg` class. Engine-level XML, so only if the dust is missed.

**Test (18:0x): the steps played, but the hooves were still on top, and the dust was still there.** So
`make_walk_sound` was never the source (the flag can stay off; nothing observable changed). The hooves
come from the Monster's sound class. The user also found the steps "a bit calm". Fixes:

- **Our own sound class, `war_elephant`** (`ModuleData/collision_infos.xml`, generated from Native's):
  an exact copy of the `horse` class (19 ground materials; pace_1-5, jump, land, bodyfall, slide), with
  the `sound` removed from the 55 pace_1-5 footstep effects only. All 63 particle effects (the dust)
  and the jump, land, bodyfall and slide sounds stay. A pace effect with no sound is valid: one of the
  horse's own materials has none. Only this class is declared, as our other engine files declare only
  their own entries (they are merged by name). Registered in `project.mbproj` as
  `soln_collision_infos`; `monsters.xml` now says `sound_and_collision_info_class="war_elephant"`. No
  game code compares the class name to `horse` (it is only copied on Monster inheritance and returned
  by `Agent.GetSoundAndCollisionInfoClassName()`).
- **Louder steps.** Module sounds have no volume attribute, so the files themselves were raised: rebuilt
  from the originals with +8 dB (walk) and +6 dB (run) through a limiter, taking the averages from about
  -26.7 / -22.8 dB to about -20 / -18 dB, level with the trumpet (-19.0). **Vorbis encoding overshoots
  the limiter by about 3 dB:** limited at -2 dBFS, the encoded files decoded (as float, `astats`) at
  +1.1 dBFS, i.e. clipping. So the limit is -4.5 dBFS (`alimiter=limit=0.595:level=0`), which leaves
  the decoded peaks under full scale. Measure with `astats`, not `volumedetect`: the latter reports
  0.0 dB for anything at or over full scale.

**THE CRASH (2026-09-13 18:12, base edition, a campaign battle): the game crashed natively the moment
the player moved.** The game log shows both collision-info files loading (`Loading xml file:
$BASE/Modules/Native/ModuleData/collision_infos.xml`, then ours), and nothing after that points
anywhere; crash folder `crashes/2026-09-13_16.12.51`. The only changes that round were the sound class
and the louder audio files, and audio cannot crash the engine, so the class is the suspect. Whether it
failed because the engine REPLACED Native's table with our one-class file (every other class,
`human` included, then missing at the first footstep) or because a pace effect without a `sound` is
not accepted is not known; the dump would tell. **Reverted:** `monsters.xml` is back to
`sound_and_collision_info_class="horse"`, `soln_collision_infos` is unregistered, and the file is
parked as `collision_infos.xml.disabled` (renamed, because some engine files are read by convention
even unregistered). The louder footstep files stay. So the hooves are back on top of the user's steps
until the cause is found. **Do not re-register a module `collision_infos.xml` without that answer.**

**The route taken instead (2026-09-13): a vanilla class.** The user asked to keep `horse` and override
its sound; that class is shared by every horse in the game, so all of them would have gone silent.
Vanilla's other classes, from Native's `collision_infos.xml`:

| class | materials | footsteps | dust |
| --- | --- | --- | --- |
| `horse` | 19 | horse hooves (walk / canter / gallop) | yes |
| `camel` | 19 | camel steps (`footsteps/camel/...`), padded | yes, on almost all |
| `bovine` | 2 | `bovine_walk` / `bovine_run`, which the game reports missing on every start ("Could not find the event index"), so probably silent | yes |
| `donkey` | 2 | horse hooves | yes |

The user chose **`camel`**: a class real mounts use, so it carries no new risk, with full dust and
softer padded steps under the user's recordings. `monsters.xml` now says
`sound_and_collision_info_class="camel"`. `bovine` is the next try if camel steps are still too
audible: probably silent steps, but only 2 materials and only ever used by cows.

**The camel steps were "so annoying"; the user asked to make the elephant class work.** The cause of
the 18:12 crash, from Native's data (the dump was not needed):

- **A sound class must be DECLARED.** Native's `physics_materials.xml` ends with
  `<sound_and_collision_info_class_definitions>`, naming all ten classes the game knows (human, horse,
  camel, ovine, boar, bovine, donkey, goose, chicken, dog). `war_elephant` was described in
  `collision_infos.xml` and named by the Monster, but never declared: an unknown class, and the first
  effect crashed natively.
- **Voices are keyed by class.** Native's `voice_definitions.xml` gives every animal class a set
  (`sound_and_collision_info_class="horse"` four times, camel, boar, bovine, dog, donkey, goose, ovine
  once each). Found through `SkinVoiceManager.GetVoiceDefinitionCountWithMonsterSoundAndCollisionInfoClassName`.
  `war_elephant` had none.

Native registers both files in its `project.mbproj` (`soln_physics_materials`, type `physics_material`;
`soln_voice_definitions`, type `voice_definitions`). **The class is now three module files**, all
registered, each holding only our entry:

| file | holds |
| --- | --- |
| `physics_materials.xml` | `<sound_and_collision_info_class_definition name="war_elephant" />` only; no physics material added or changed |
| `collision_infos.xml` (un-parked) | the horse's 19 materials, footstep sounds removed, dust kept |
| `voice_definitions.xml` | `war_elephant_01`: Neigh, Idle, Pain, Death, Collide, every path a sound that does not exist, so silent. Vanilla already does this: all of boar's, dog's, goose's, sheep's and cow's voice paths are missing ("Could not find the event index"), and the game runs. The hit and death sounds stay the user's, from C# |

`monsters.xml` is back to `sound_and_collision_info_class="war_elephant"`. One assumption is untested:
that the engine ADDS a module's physics-material class definitions to Native's, as it does for our
other engine files, rather than replacing them. The rgl log shows it reading every module's file of a
type in turn ("reading collision_infos xml files" ... Native's, then ours).

**Result: it crashed again the same way, the moment the player first moved.** So the missing
declaration and voices were not the whole cause, or one of the new files is itself at fault (the
physics-material list being replaced rather than added to would do it). Not diagnosed: the user
chose to keep camel. **Reverted** to `sound_and_collision_info_class="camel"`; the three registrations
removed from `project.mbproj`; `physics_materials.xml`, `collision_infos.xml` and
`voice_definitions.xml` parked as `*.disabled`. The next step on this route is the crash dump (the
engine's call stack), not another guess.

The user then asked for the camel steps to be made "really calm, only for the elephant". Not
possible: the camel class is shared by every camel, and engine footstep sounds have no volume setting
per agent, only the class's events. The quiet option that stays with vanilla parts is `bovine`: a
declared vanilla class with its own voices, whose footstep sounds are missing from the game's banks,
so its steps should be silent, dust kept (2 materials). It has only ever been used by cows.

**`bovine` CONFIRMED IN GAME 2026-09-13** (the user: "this is perfect"): no crash, and only the user's
own footsteps are heard. The test plan as written before it:

**Testing `bovine`** (the user: "lets try bovine then"). `monsters.xml` says
`sound_and_collision_info_class="bovine"`; nothing else changed. Its voices point at missing events
too, so no moos. Expected: only the user's own walk/run recordings, no hooves or pads. To check in
game: no crash on the first step; no engine footstep sounds; whether there is dust, and on which
ground. If it crashes or sounds wrong, go back to `camel`, which is known to work.

Log lines: `combat actions resolved: ... running attack=N`, `attack: the player, running attack`,
`attack: AI <rider>, swipe | running attack at <target>`, `running attack: <elephant> -> <victim>`,
`shrug-off: <elephant> took N (while attacking), flags A -> B`.

Vanilla binds `act_horse_stand_for_movement_data` to a dedicated `horse_stand_for_movement_data`
clip; ours points at `war_elephant_walk`. Left alone.

## Problem 2 (older) — feet underground: the foot-bone diagnosis

**Superseded 2026-09-11 by the section above.** The foot bones and the
`terrain_decal_bone_*` switch below were built and imported, and the feet still sank.
The ankle's 0.588 m height was never the cause. The foot bones are kept — they are
correct and harmless — but read the section above for what actually fixed it.

**Update 2026-09-08 — keep the 60-bone safety margin.** A proposed 64-bone
variant retaining all 12 trunk bones was rejected after rereading this handoff
and `ELEPHANT_RESEARCH.md`. Sixty-four is the documented engine ceiling, not a
comfortable target. The approved rig therefore remains the existing 60-bone
one: `RigSeat`, four foot markers, and seven surviving trunk bones. No 64-bone
blend or FBX was built.

All 21 elephant animation FBXs have now been regenerated through the live MCP
session from that 60-bone rig. `python tools/audit_elephant_exports.py` verifies
that every clip matches the already-exported mesh's 60 bone names and order,
contains all four foot markers, omits the five removed trunk bones, has no mesh
payload, and carries one uniquely named AnimStack. The pre-export set is backed
up under `backup/2026-09-08_pre_60bone_clip_reexport/`.

The Modding Kit re-import is still outstanding. Import the mesh first, then all
21 clips. Leave the live terrain decal XML on the ankle bones until the compiled
skeleton contains the four foot names; only then switch it to
`RigLBLegFoot_094` / `RigRFLegFoot_093`.

**Cause:** the rig had no bone below the ankle. The horse has six bones per front
leg ending in `horselfronthoof`; ours had three ending at the ankle. The ankle
sits **0.588 above the sole**, so the lowest bone the engine could be given was
59 cm in the air. `terrain_decal_bone_0/_1` had to be pointed at ankles because
there was nothing lower.

**Fix, done 2026-09-04, in the live `.blend`:**

- Four foot bones added: `RigLFLegFoot_092`, `RigRFLegFoot_093`,
  `RigLBLegFoot_094`, `RigRBLegFoot_095`. Children of the ankles, both ends at
  sole height, **zero vertex weight** (ground markers like `RigSeat`, so mesh
  deformation is untouched). Length 0.25, which is horse-hoof-proportional:
  `horselfronthoof` is 0.103 off a 1.30 chest, scaled by our 2.46 size ratio.
- Five trunk bones removed to stay in budget: `RigTrunk1_072`, `5_076`, `6_077`,
  `8_079`, `9_080`, chosen as the cheapest by deformation weight. **Weights were
  merged into the nearest surviving parent** before deletion. Chain is now
  Head → 2 → 3 → 4 → 7 → 10 → 11 → 12.
- **Bone budget: 61 → 60.** `ELEPHANT_RESEARCH.md` documents
  `Skeleton.MaxBoneCount = 64` with a target of 60. 61 + 4 feet = 65 would have
  been over the hard ceiling, which is why trunk bones had to go.
- `classify_bone` in `tools/elephant_skeleton_transplant.py` gained a `'foot'`
  rule, matched **before** `'ankle'`. Without it the new bones fall through to
  `unknown` and get `body_type='abdomen'`.

**Verified against the idle animation, per foot:**

```text
RigLFLegFoot_092   idle posed   z = -0.000     on the ground
RigLFLegAnkle_027  idle posed   z =  0.588     the old lowest bone
```

**Mesh exported and structurally verified** to
`art/bannerlord_export_reworked/war_elephant/mesh/war_elephant_body.fbx`:
armature `elephant_skeleton.001`, mesh `war_elephant_body`, material
`africanelephant_main_material_002`, 60 bones, all four feet, no trace of the
removed trunk bones, 2993 verts, 60 subdeformers, no AnimStack. Bind pose from
`Clean60_Idle_FIX`, giving pelvis 3.008 and chest 3.193, matching `monsters.xml`.

**Not yet imported.** When it is:

1. Import the mesh only. Confirm the Kit still names the skeleton
   `elephant_skeleton.001` — `action_sets.xml` hardcodes it.
2. Switch `terrain_decal_bone_0` to `RigLBLegFoot_094` and `_1` to
   `RigRFLegFoot_093`. These are **deliberately still on the ankles**; naming a
   bone the imported skeleton lacks faults natively. The intended values are
   recorded in the `monsters.xml` header comment.
3. All 21 animation clips are bound to the old 61-bone skeleton and will need
   re-importing. The five deleted trunk bones mean their trunk keyframes are gone.

**Caveat:** the foot bones are rigid children of the ankles, so under hard ankle
rotation they drift from the visible sole — up to 9 cm during a pivot. Idle and
walk are clean (min ≈ 0.000).

## War elephants as their own formation (2026-09-13; CONFIRMED IN GAME)

The user wanted elephants told apart from cavalry in battle, with their own icon and a "War
elephants!" call. Everything below was read out of the decompiled game (`ilspycmd`) first.

**Why not a new troop type.** `FormationClass` is a fixed enum: 8 regular formations, 4 basic troop
types (Infantry, Ranged, Cavalry, HorseArcher). The order bar, the order of battle, the AI
(`FormationQuerySystem.MainClass` only ever returns the 4) and the troop icons (4 sprites) are built
on them. What is free: the other 4 slot classes. Vanilla (Native, SandBoxCore), Eagle Rising and our
troops use none of them as `default_group`; RBM's AI uses Skirmisher. **HeavyCavalry = formation 8**
is ours.

| part | how | where |
| --- | --- | --- |
| spawn in formation 8 | `Mission.GetAgentTroopClass_Override` (a public event; the game's lord's-hall fights use it) returns HeavyCavalry for a troop whose equipment's horse slot is a `war_elephant`. It REPLACES `GetAgentTroopClass`, so its siege / naval / sally-out dismount is repeated. Skipped when a `LordsHallFightMissionController` is present | `ElephantFormationBehavior.TroopClass` |
| spawn fallback | `OnAgentBuild`: anyone actually on an elephant who landed in another formation is moved to 8 (never the player) | `ElephantFormationBehavior.OnAgentBuild` |
| order of battle | It redistributes troops by type (`TroopTraitsMask` filters) when it opens (`DistributeAllTroops`) and when classes, weights or filters change; an elephant rider is mounted melee = cavalry. All paths end in `Team.RearrangeFormationsAccordingToFilter`. **Not patched** (that crashed, below): while `Mission.Mode == Deployment`, every 15 ticks, and in `OnDeploymentFinished`, the player's elephant riders are moved back to 8 | `ElephantFormationBehavior.OnMissionTick`, `OnDeploymentFinished` → `Regroup` |
| shout | `OrderController.PlayFormationSelectedGesture` shouts by the formation's logical class, which for an elephant rider is Cavalry (`DefaultClass()` folds HeavyCavalry to Cavalry). A prefix plays one of the user's recordings at the speaker's eyes and skips the game's shout. **Patched when the first battle loads**, not at startup: the method reads `SkinVoiceManager.VoiceType`, whose static setup looks voices up in the game's sound data | `ElephantFormationUi.ApplyMissionPatches`, `GesturePrefix`, `ElephantVoice` |
| order card icon | `OrderTroopItemVM.SetFormationClassFromFormation` makes a cavalry icon item (value 2); `OrderFormationClassVisualBrushWidget.UpdateVisual` maps 0-3 to styles of brush `Order.Troop.Icon`, anything else to Infantry. Postfixes: value 7 for the elephant formation, widget state `WarElephant`, a style added to the brush (and to a widget's own copy if it cloned the brush first) | `SetFormationClassPostfix`, `UpdateVisualPostfix` |
| marker icon | `MissionFormationMarkerTargetVM` names a layer of brush `Compass.Type.Icons` once, in its constructor (`FormationMarkerListPanel` draws `IconBrush.GetLayer(MarkerType).Sprite`). A constructor postfix names our layer `WarElephant`, added to the brush | `MarkerPostfix` |

"The elephant formation" = slot 8 with at least half of its men on elephants (`IsElephantFormation`),
so horsemen the player moves into slot 8 still read as cavalry.

**The icon without a sprite sheet.** Custom UI sprites normally go through
`bin/Win64_Shipping_wEditor/TaleWorlds.TwoDimension.SpriteSheetGenerator.exe` (`GUI/SpriteParts/<ui_category>/*.png`
+ `Config.xml` → `GUI/<Module>SpriteData.xml` and PNG sheets in `AssetSources/GauntletUI/`, which the
Kit must then import as textures). **Never run it without `SourceDirectory=` and
`CollectionType=SingleModule`: with no arguments it regenerates every module under Modules, and it
empties `AssetSources/GauntletUI` first.** We avoid it: `Texture.CreateFromMemory(png bytes)` (fallback
`LoadTextureFromPath`) → `EngineTexture` → `TwoDimension.Texture` → `LooseSprite` (a `Sprite` drawing
its whole texture, UVs 0-1). Files: `GUI/WarElephantIcons/war_elephant_order_icon.png` (164x158, 2x
the vanilla 82x79 order icon) and `war_elephant_marker_icon.png` (90x90, 2x the vanilla 45x45
marker), made from the user's 1254x1254 white-on-transparent PNG. The order brush tints its icons
`#fcf5ea`, which is why the icon must be white.

**The shout.** `sounds/war_elephants_{male1,male2,male3,female1,female2}.mp3` →
`ModuleSounds/war_elephant_order_*.ogg`: mono 48 kHz Vorbis, silence trimmed at both ends only (the
words have pauses inside), levelled to RMS -14 dB, limited at 0.595 (-4.5 dBFS): peaks about -4.2 dB,
RMS -15 to -16.4, 0.93-1.58 s. First conversion was wrong (a fade starting at 0 s and a trim that cut
at the first pause: silent, truncated clips); caught by measuring. Declared in `module_sounds.xml`
(`mission_voice_shout`, 3D). Male or female by `Agent.IsFemale`, one at random, at most every 0.4 s.

**Build:** `build_patch.ps1` now also references `TaleWorlds.MountAndBlade.ViewModelCollection`,
`TaleWorlds.MountAndBlade.GauntletUI.Widgets`, `TaleWorlds.GauntletUI`, `TaleWorlds.TwoDimension` and
`TaleWorlds.Engine.GauntletUI` (all in `bin/Win64_Shipping_Client`). The compiler is .NET Framework's
`csc` (C# 5): no `?.`, `=>` members, `$""` or `out var`.

**The first build crashed every battle (2026-09-13 20:53).** The user started a battle with looters
(base edition, RBM and Eagle Rising off); the game crashed as the mission added its teams. The crash
report: `0xE0434352` (a .NET exception), HRESULT `0x80131534`. The user's WinDbg run (`!pe -nested`):

    System.TypeInitializationException: The type initializer for 'TaleWorlds.MountAndBlade.MovementOrder' threw
    InnerException: System.NullReferenceException
    Formation.ResetAux <- Formation.Reset <- Team.Initialize <- Mission+TeamCollection.Add
      <- MissionCombatantsLogic.AddEnemyTeam <- MissionCombatantsLogic.OnBehaviorInitialize <- Mission.AfterStart

**The same trap as the broken previews (see `ElephantSelfDamagePatch`).** Harmony compiles the method
it patches, and compiling can run the static setup of the classes the method reads. The patched
`Team.RearrangeFormationsAccordingToFilter` reads `MovementOrder.MovementOrderStop`; applied in
`OnBeforeInitialModuleScreenSetAsRoot` it ran `MovementOrder`'s static setup (six `static readonly
MovementOrder` fields) outside any battle. That setup threw a null error, a class whose setup threw stays
broken for the session, and the next thing to touch it, `Formation.Reset` in the first battle, crashed.
Our log showed all five patches and both icons fine at startup, then nothing: the crash came before
our battle behaviours logged. **Rule: before patching a method at startup, check that it reads no game
class's static data** (`static readonly` fields of game types, `SkinVoiceManager.VoiceType`,
`ActionIndexCache`). The fix: the Team patch is gone (replaced as in the table); the shout patch, whose
method reads `SkinVoiceManager.VoiceType` (a static setup that asks the engine for every voice's index),
goes on when the first battle loads; the three icon patches stay at startup, having been checked to read
no static game data. `TroopClass` now also catches anything and falls back to the game's own class.

**Second test (21:05): formation 8 and both icons WORK; the shout did not** (the player still said
"Cavalry!"). The log had no line at all for the shout patch, and every rider reached slot 8 through
the `OnAgentBuild` fallback ("moved from formation 3 to 8 at spawn"), never through the troop class
hook. Both lived in `OnBehaviorInitialize`, **which a module's behaviour never gets**: `Mission.AfterStart`
calls `OnBehaviorInitialize` on the behaviours it has, and only then calls the modules'
`OnMissionBehaviorInitialize`, where ours are added. Our other behaviours never used it. Moved to
`OnCreated()`, which `AddMissionBehavior` calls as we are added, before `EarlyStart`, the deployment
plan and any spawn.

**Third test: the shout PLAYS, but fades out.** Selecting a formation opens the order menu, which
slows the battle down, and in that slow motion the recording faded away while the game's own shouts
did not (the user). They were `mission_voice_shout`, 3D, a mission category like the trumpet's.
Now `sound_category="ui"`, `is_2d="true"` (the docs: ui = "All UI sounds", max 4 s; ui sounds play
even while the game is paused). The other candidate was `alert` ("pseudo-3D in-mission alerts", the
family of the order acknowledgement sounds). Data only: a game restart, no rebuild. The interface
volume slider now controls the shout.

**Fourth test: heard in battle, NOT on the setup screen before it**, where the game's own shouts are
heard (the user). Our log shows the shout code ran there (five "order shout" lines 3-21 s after the
spawn), so the sound was made but not heard. How the game shouts: `OrderController.SelectFormation` →
`PlayFormationSelectedGesture` → `Agent.MakeVoice(SkinVoiceManager.VoiceType.Cavalry, ...)`, the agent's
own engine voice, the same call in setup and in battle (no other formation-shout call exists in the
game's managed DLLs). `MakeVoice` only plays the game's packed voice events; a module sound cannot be
one. Ours was a `SoundEvent.CreateEvent(id, Mission.Scene)`: a sound IN the battle scene. The engine has
`IMBMission.PauseMissionSceneSounds`, called by no managed code (so by the engine, if at all). Now: the
engine's own 2D one-shot, `SoundEvent.PlaySound2D(id)`, not a scene sound, with the scene event as the
fallback if it returns false; the log line says which ("2D" / "scene") and the mission mode
(Deployment / Battle). The 0.4 s repeat guard now uses real time, not the mission clock.

**The setup screen had no elephant icon** (the user): the order of battle screen before a battle is
its own UI. Its formation cards (class dropdown's selected class, class weight rows) and its map
markers show each formation's CLASS as picked in the class dropdown (`DeploymentFormationClass`:
Unset, Infantry, Ranged, Cavalry, HorseArcher, InfantryAndRanged, CavalryAndHorseArcher), drawn by
`OrderOfBattleFormationClassBrushWidget.SetBaseBrush`, which picks one of 7 brushes by number
(`OrderOfBattle.FormationClass.*`, sprites `Order\oob_*`, 150x60). Faking the number was ruled out: the
screen's logic reads it (`OrderOfBattleVM` checks `!= 0`) and a changed value is pushed to the widget as
is (`ViewModel.OnPropertyChangedWithValue` → `GauntletView.OnPropertyChanged(name, value)`), not read
back. So a `SetBaseBrush` postfix finds the widget's formation through its binding: every prefab widget
gets a `GauntletView` (`PrefabDatabindingExtension`), whose private `_viewModel` is the data it is bound
to, and `Parent` leads up to the `OrderOfBattleFormationItemVM` (cards and markers are items of
`FormationsFirstHalf` / `FormationsSecondHalf`) or `OrderOfBattleFormationClassVM`
(`BelongedFormationItem`). For the elephant formation the widget gets a copy of its cavalry class brush
named `WarElephants.OrderOfBattle.FormationClass` with `GUI/WarElephantIcons/war_elephant_oob_icon.png`
(300x120, 2x) on the Default layer and every style; otherwise the game's brush is put back. The
dropdown's list of class choices (under the widget `SelectionList`) is skipped. Widgets seen are kept
(weak references) and re-checked on the deployment tick after each regroup, since the screen may sort
the elephants out of slot 8 when it opens. `build_patch.ps1` references `TaleWorlds.GauntletUI.Data`.

**Fifth test: the setup-screen icon WORKS; the shout still not heard on the setup screen.** The log:
`PlaySound2D returned false` for every shout (so each fell back to the ui 2D scene event), and
`Mission.Mode` is `Deployment` on the setup screen. The setup icon was also re-applied on every refresh
(the "shows war elephants" line four times every 0.15 s): the check compared the brush's name, which
the widget's copy of the brush does not keep. Now it compares the Default layer's sprite, and unset
class slots (class 0, an empty second class) are left alone.

**The shout, the user's design:** every recording declared twice in `module_sounds.xml`, same file:
`war_elephant_order_*` 3D `mission_voice_shout`, `war_elephant_order_*_2d` 2D `ui`. The player gets the 2D
one in battle (no slow-motion fade) and the 3D one on the setup screen (`Mission.Mode == Deployment`);
anyone who is not the player always gets the 3D one. The 3D shout follows the speaker's eyes;
shouts are released after 3 s of real time. `PlaySound2D` is no longer called.

**Sixth test: CONFIRMED, everything** (the user: "worked great"): formation 8, the order card, the
battlefield marker, the setup screen's icons, and the shout on the setup screen and in battle.

**The state that works, in one place:**

| piece | where it hooks | when it is applied |
| --- | --- | --- |
| elephant riders to slot 8 | `Mission.GetAgentTroopClass_Override` (event), subscribed in `ElephantFormationBehavior.OnCreated`; `OnAgentBuild` fallback | per battle |
| order of battle regroup | `ElephantFormationBehavior.OnMissionTick` (Deployment, every 15 ticks) and `OnDeploymentFinished` | per battle, no Harmony |
| order card icon | postfixes on `OrderTroopItemVM.SetFormationClassFromFormation`, `OrderFormationClassVisualBrushWidget.UpdateVisual`; style `WarElephant` on brush `Order.Troop.Icon` | Harmony at startup |
| battlefield marker | postfix on `MissionFormationMarkerTargetVM(Formation)`; layer `WarElephant` on brush `Compass.Type.Icons` | Harmony at startup |
| setup screen icons | postfix on `OrderOfBattleFormationClassBrushWidget.SetBaseBrush` + deployment-tick refresh | Harmony at startup |
| shout | prefix on `OrderController.PlayFormationSelectedGesture` → `ElephantVoice` | Harmony when the first battle loads |

Icons: `GUI/WarElephantIcons/` (order 164x158, marker 90x90, setup 300x120), made from
`art/War_elephant_icon.png`. Sounds: `ModuleSounds/war_elephant_order_{male1-3,female1-2}.ogg`, each
declared 3D and 2D.

**All six tests ran in the base edition with RBM and Eagle Rising OFF** (the launcher said so). Checked
for the ER edition, which always runs with RBM: of everything we hook, RBM and Eagle Rising touch only
the battlefield marker. RBMAI (`Tactics.OverrideRefresh`) postfixes
`MissionFormationMarkerTargetVM.Refresh` and re-picks every marker's icon from its troops, which would
replace ours (set only in the constructor). Added `MarkerRefreshPostfix` on the same `Refresh` at
`Priority.Last`, so it runs after RBM's and puts ours back (vanilla `Refresh` only sets `Size`: safe to
patch at startup). **NOT YET TESTED WITH RBM.** Nothing else of ours is patched by RBM, RBM_WS or
Eagle Rising, and neither uses `GetAgentTroopClass_Override`.

**Tools for this work (2026-09-14)**, each tested against scratch copies (the real module untouched):

| tool | what it does | tested |
| --- | --- | --- |
| `tools/add_sound.py <source> <name>` | trims both ends, levels (RMS -14 dB, or `--gain`), limits at 0.595, mono 48 kHz Vorbis into `ModuleSounds/<name>.ogg`; adds or replaces the `<module_sound>` in `module_sounds.xml` as a text edit (comments, BOM and line endings kept); `--both` also declares `<name>_2d` (ui, 2D); `--2d`, `--category`, `--no-trim`, `--pitch`, `--dry-run`; checks the category and the `project.mbproj` registration | re-making `war_elephant_order_male1 --both` left `module_sounds.xml` byte-identical, same levels (peak -4.2, RMS -15.2); a new entry added and parsed; a bad category refused; `--dry-run` changed nothing |
| `tools/make_icons.py <picture>` | the three formation icons (order 164x158, marker 90x90, setup 300x120) into `GUI/WarElephantIcons/`: made white, halo removed, cropped, centred; `--prefix`, `--remove-background`, `--keep-colors`, `--preview` (`art/icon_previews/`) | from `art/War_elephant_icon.png`, all three pixel-identical to the shipped icons; the no-transparency warning; background removal |
| `tools/elephant_formation.py` | explains the three mechanisms and checks: the code's slot and monster, the DLL newer than the source and equal to the ER copy's, the mounts and the troops riding them, other mods' troops using the slot's class; `--slot N` edits `ElephantClass` and rebuilds both editions (`--no-build`: edit only) | the check passes (slot 8, one rider troop, no other mod on HeavyCavalry); `--slot 7` on a scratch copy of the source edited it and a repeat said "already" |

**ER edition rebuilt 2026-09-13.** Its `.generated_by_make_er_variant` marker had gone missing at about
19:03 (cause unknown; the folder's own timestamp), so `make_er_variant.py` refused to touch it. The
folder was verified to hold only the script's previous build (`diff -rq` against the base: only the
expected files and our older outputs), the marker was restored with a note saying so, at the user's
go-ahead ("make it"), and the script rebuilt it.

**Not done:** the order message text ("Cavalry, charge!") still names cavalry (it uses
`Formation.PhysicalClass`, which the AI also reads; not patched). AI lords' elephants are left to the
AI, which treats them as a cavalry wing and may merge or rebalance them (`TacticComponent.ManageFormationCounts`).
The order of battle's class list is fixed (4 classes + 2 combinations).

**Log lines** (start `elephant formation`, `elephant formation ui`, `order shout`):
the 4 icon patches and "icons installed (order card yes, marker yes, setup screen yes)" at startup,
the shout patch at the first battle; "spawns in formation 8" per rider; the order of battle leaving
them there ("back to formation 8 after the order of battle" or "after deployment");
the card and marker icons; the shout on selecting formation 8.

## Problem 3 — turning does not move the legs (SOLVED 2026-09-13, confirmed in game)

The history below is kept; the fix is in "2026-09-13: the turn clips, read back, and the pivots
bound" at the end of this section.

Partly self-inflicted. `act_horse_turn_left/right` were repointed at the new
turn clips, which broke the rule the 2026-09-02 crash fix established (gait
actions resolve **only** to `war_elephant_walk` and `war_elephant_charge`), and
were reverted. So turning currently plays the walk clip on the body plus a
single-frame head pose, which is why only the head moves.

`ELEPHANT_RESEARCH.md` lists a matching documented failure: *"Creature slides,
legs frozen — an action fired on channel 0 resolved to `act_none` — verify every
action name exists in the action set."* That is worth checking before assuming
the revert is the whole story.

The turn clips themselves carry `quad_movement` with step points and a pace band
of `0.0 / 0.0`, copied from vanilla `horse_turn_left`. Whether a zero-width band
is safe in an action set that deliberately funnels gait actions onto two clips
was never established.

### 2026-09-13: the turn clips, read back, and the pivots bound

The user: turning animations for standing, walking and charging, "all imported but never used".
All six are imported with compiled caches (`RuntimeDataCache`, 26-39 KB each, no `.rtemp`). Read from
their tpacs:

| clip | flags | quad_movement (loop / min / max) | step points | bound |
| --- | --- | --- | --- | --- |
| `war_elephant_turn_left` / `_right` | `cyclic`, `make_walk_sound` | 1.5 / 0 / 0 | 0.03, 0.13, 0.28, 0.46 | **yes, now** |
| `war_elephant_walk_turn_left` / `_right` | `cyclic` | none | set | no |
| `war_elephant_charge_turn_left` | `cyclic` | none | 0.04, 0.21, 0.28, 0.45 | no |
| `war_elephant_charge_turn_right` | `cyclic` | none | **unset (-1)** | no |

(`make_walk_sound` was dropped from the walk- and charge-turn clips at the user's 18:00 Kit save,
but not from the pivots. Under the `bovine` sound class it plays nothing either way.)

**How the game dispatches a turn** (our `elephant` usage set, copied from vanilla `horse`):

- **Standing** (pace 1 with a turn direction) is a MOVEMENT action on the body:
  `act_elephant_turn_left/right`. Vanilla plays `horse_turn_left/right`. **Now bound to the pivots**,
  with `act_horse_turn_left/right`; `check_clip_flags.py` lists them as gait clips. The rider keeps
  `rider_elephant_walk` on these rows (the pivot takes steps).
- **Moving** (paces 0, 2-5) the engine yaws the agent itself and adds an UPPER-BODY action on top:
  `act_elephant_{walk,trot,canter,gallop}_turn_left/right_head`. Vanilla binds dedicated clips
  (`horse_walk_turn_left_head`, `horse_trot_...`, `horse_canter_...`, `horse_gallop_rfoot_...`). Ours
  all play `war_elephant_walk` (the test redirect: they were the look poses).

**Not bound yet: the moving turns.** Nothing on disk says how vanilla's `_head` clips are set up (no
vanilla clip is loose on disk), and it matters. `war_elephant_look_right` on these same rows, with
`quad_movement` and unset step points, was the 2026-09-02 crash; `look_left`, with no
`quad_movement`, did not crash. And the look clips carried `synch_with_movement`, which keeps a
layered clip in step with the gait. Next: the user reads vanilla `horse_walk_turn_left_head` and
`horse_gallop_rfoot_turn_left_head` in the Kit inspector (flags, clip usages and their numbers, step
points, blend in and out), our four clips are set to match (and `charge_turn_right` gets step points),
then the rows are bound. Trot goes to the charge-turn clips, not walk-turn as `README_IMPORT.md`
says, because trot's body now plays the charge clip.

**Vanilla, read in the Kit by the user (2026-09-13):**

| clip | source | flags | clip usages | step points | blend in / out |
| --- | --- | --- | --- | --- | --- |
| `horse_walk_turn_left_head` | `anim_horse_walk_turn` 32-62, 0.8 s | `client_prediction`, `synch_with_movement`, `cyclic` | none | -1 x4 | 0.6 / 0 |
| `horse_gallop_rfoot_turn_left_head` | `anim_horse_gallop_rfoot_turn` 18-34, 0.53 s | the same | none | -1 x4 | 0.45 / 0 |

This closes the 2026-09-02 question: vanilla's upper-body turn clips have **no** `quad_movement`, and
their step points are unset. `look_right` had the tag without step points and crashed; `look_left`
had neither and did not. `synch_with_movement` keeps the layered clip in step with the gait.

**Bound 2026-09-13**, all 20 turn-head rows (`act_horse_*` and `act_elephant_*`): pace 0 and walk ->
`war_elephant_walk_turn_left/right`; trot, canter, gallop -> `war_elephant_charge_turn_left/right`.
The two `gallop_acceleration_head` rows stay on walk. **The Kit side, for the user**, on the four
clips: tick `client_prediction` and `synch_with_movement` (`cyclic` is already on), blend in 0.6 on
the walk-turns and 0.45 on the charge-turns, blend out 0, no clip usage. Step points stay as they
are: without a movement usage the game does not read them. Then Save, restart the Kit, check each
clip's Size in KB, and read the flags back from the tpacs.

**Done by the user, 2026-09-13 18:53-18:55; read back from the tpacs.** All four: flags
`client_prediction`, `synch_with_movement`, `cyclic`; no `quad_movement`; blend in 0.6 (walk-turns) /
0.45 (charge-turns), blend out 0. Caches unchanged in size (38,442 / 38,242 / 26,901 / 26,358 bytes;
they hold the animation data, the flags live in the tpac). Two 0-byte `.rdc.rtemp` files appeared at
18:50 and 18:51 (`21BB7279-...`, `678F5FF9-...`) that no module asset owns; they match the time the
user had the vanilla clips open, so they are most likely the Kit's for those, and nothing of ours
loads them. Preflight GO; ER rebuilt, the four clips and `action_sets.xml` byte-identical to the
base module.

**Confirmed in game 2026-09-13** (standing, walking and charging turns; the user: "worked really
well"). The upper-body layer did not drag the legs out of step, so on this skeleton it behaves as on
a horse.

**Rules this leaves:**

- Standing turns are MOVEMENT actions: their clips need `quad_movement` with step points, and are in
  `check_clip_flags.py`'s gait list.
- Turn-while-moving (`*_turn_*_head`) clips are UPPER-BODY actions: `synch_with_movement`, and
  **never** `quad_movement`; the check fails any bound clip that has it and is not in the gait list.
- The rider still plays `rider_elephant_walk` on every turn row (`rider_bindings.json`, `"turn"`),
  including the trot, canter and gallop turn-head rows. Not reported as a problem.
- `README_IMPORT.md`'s remap table is superseded: trot turns play the charge-turn clips.

## Corrections to older sections of this file

- **"skeleton_scales.xml is left on disk but inert" is WRONG.** Vanilla's own
  `skeleton_scales.xml` has no row in `project.mbproj` either, so the engine
  loads it **by convention**. (This line used to add "like `module_sounds.xml`". That was wrong:
  Native registers its module_sounds.xml in project.mbproj as `soln_module_sound`, and so does
  every installed mod that ships sounds; corrected 2026-09-13.) The old horse-shaped
  version was very likely live the whole time, applying a horse-tuned
  `mount_sit_bone_scale` to the elephant. It has been rewritten to name
  `elephant_skeleton.001` with the 32 horse `BoneScale` rows deleted.
- **"Reins must stay, native horse and camel both define them" is contradicted**
  by the warg, a working ridden custom mount with no `rein_skeleton`, no
  `rein_head_bone` and no rein hand bones.
- **The Harmony guard is DISABLED again**, at the user's explicit instruction. It
  was briefly re-enabled on 2026-09-04 chasing the equip crash and that was a
  mistake: the real cause was the asset collision below.

## New engine facts established 2026-09-05

- **A loose `Assets/` tree and a cooked `AssetPackages/` entry claiming the same
  names CRASHES.** This is documented in `ELEPHANT_RESEARCH.md` and we were
  shipping both. `pack0.tpac` is now renamed to `pack0.tpac.disabled`. This was
  the scene-load crash, not either of the changes being blamed at the time. For
  a real release, invert it: ship cooked-only.
- **Animation clip Sound codes require an `event:/` path.** A module-sound name
  fails the assert `event_full_name.begins_with("event:/")` and then
  `anim_clip.sound_code != -1`. Zero of the 108 event paths vanilla clips
  reference come from the `event:/voice/combat/*` family either, so those are
  not usable in a clip. Module sounds declared in `module_sounds.xml` only play
  from C#. All sound codes are currently cleared, matching the 14 original clips.
- **Never rename a clip inside the Kit** (`ELEPHANT_RESEARCH.md`); rename on disk
  with the Kit closed.
- **`cyclic` and a non-zero blend-out period cannot coexist**; the engine strips
  the blend-out and warns.

## Reference material now on disk

The TAOM download was extracted for comparison. `LOTRLOME_Armory` is **not
installed as a module**, so `Haterade_codes/tools/audit_mount_parity.py` still
cannot run. Extracted XML lives in the session scratchpad; the useful one is
`lotr_monster_warg.xml`, a working ridden custom-skeleton quadruped mount, which
is the closest reference to our situation that exists. The elephant Monster is
**not** in the shipped 1.2.12 release.

---

## Read this first

**The crash is fixed.** The elephant equips, the campaign map survives, and the game no longer
crashes. See "THE CRASH — SOLVED" below for the cause and the one-click fix.

**THE INVISIBILITY IS FIXED (2026-09-03).** The elephant renders in world. Cause: the skeleton's
`SkeletonUserData` was never populated — `Usage='other'` instead of `'horse'`, 60 empty Bodies,
0 constraints. Fixed by patching the tpac directly with
`tools/elephant_skeleton_transplant.py`. See "INVISIBILITY — SOLVED" below.

**The camel rebuild is CANCELLED.** The custom 60-bone skeleton was never the problem.

**A large animation overhaul was done in Blender on 2026-09-03 and is NOT yet exported.** 16 clips
were fixed or authored, plus a new `RigSeat` bone (61 bones now). See "ANIMATION OVERHAUL" below.
Everything lives in
`art/elephant_glb/war_elephant_60bone_clean60_animset_2026-09-03_FOOTFIX.blend`.
Nothing has been through the Modding Kit yet.

Still never done: **seeing the elephant actually move in a battle.** Every test so far has been
inventory, map or preview.

> **Read "Method errors" below before trusting any conclusion in this file that was reached by
> scanning a `.tpac` for strings.** Those files are LZ4-compressed; plain string searches produce
> false negatives. At least one confident conclusion in an earlier revision of this document was
> wrong for exactly that reason.

[ELEPHANT_RESEARCH.md](ELEPHANT_RESEARCH.md) is still broadly accurate for the Bannerlord
architecture. This handoff corrects several of its assumptions and several of my own earlier
conclusions — **read the "Wrong turns" section before re-deriving anything.**

---

## THE CRASH — SOLVED (2026-09-02)

**Cause:** the Animation Clip `war_elephant_look_right` carried the `quad_movement` **clip
usage** with its **step points left unset** (`-1, -1, -1, -1`). In an action set declared
`movement_system="quadrupedal"`, that builds a **null gait structure**, and the first animation
tick access-violates at offset `+0x10` in every mount context.

**Fix:** remove `quad_movement` from that clip in the Modding Kit, save, publish.

It was accidental and asymmetric — `war_elephant_look_left` never had it. The likely origin is
that the original generated action set routed `act_horse_*_turn_*_head` (turn-in-motion) actions
onto `look_right`, so it looked like a gait clip and got tagged as one.

Verified state of the gait clips at the time of the fix:

```text
war_elephant_walk      quad_movement YES  step points 0.25, 0.5, 0.75      OK
war_elephant_charge    quad_movement YES  step points 0.11,0.25,0.38,0.67  OK
war_elephant_look_right quad_movement YES step points -1,-1,-1,-1          <-- THE BUG
```

**How to inspect this without the Kit:** the per-clip `_anm.tpac` files are tiny (~300-400
bytes) and their flag/usage names are plain ASCII. Read them directly and look for
`quad_movement`, `cyclic`, `make_walk_sound`, then scan for four consecutive floats in
`[-1, 1]` — the step points. A `(-1,-1,-1,-1)` quadruple means unset.

Also fixed alongside, per the guide (see ELEPHANT_RESEARCH.md):

- **Action set regenerated** so gait-type actions resolve **only** to `war_elephant_walk` and
  `war_elephant_charge`. Verified zero gait actions land on an untagged clip. Previously they
  were spread across seven clips including both attacks and the look poses.
- **`as_elephant_map` rewritten** as `base_set="as_elephant"` with **no actions**. It had been a
  full 119-action copy; the campaign map resolves it via
  `MBGlobals.GetActionSet(ActionSetCode + "_map")`.
- **`project.mbproj`** now registers `soln_monsters` as well as `soln_action_sets`. Only the
  standard `soln_*` ids are recognised; custom ids are silently ignored.

---

## INVISIBILITY — SOLVED (2026-09-03)

**Cause:** the skeleton's `SkeletonUserData` block, stored inside
`Assets/war_elephant/war_elephant_body_geo.tpac`, was never populated:

```text
BEFORE                                   AFTER
Usage       = 'other'                    Usage       = 'horse'
Bodies      = 60, body_type='none',      Bodies      = 60, real hit zones,
              mass=0.00                                elephant masses
Constraints = 0                          Constraints = 59 d6 joints
```

`Usage` is the field that matters: the engine dispatches the **skinned creature draw** on it, and
`'other'` is not a mount. The main pass never drew the elephant; the shadow pass (depth-only)
did not care and kept drawing it.

**Fix:** `python tools/elephant_skeleton_transplant.py <geo.tpac>` — a thin wrapper around
haterade22's `tpac_skeleton_transplant.py` (see `Haterade_codes/`). It writes a `.backup` first.

**Credit: [haterade22](https://github.com/haterade22)**, author of
[TAOM](https://github.com/haterade22/TAOM). His diagnosis, in one line:

> "It is bones. Set skeleton to horse not other, in my experience. Also use python to edit the
> tpac file to place the collusion and ragdoll. Editor doesnt work for me with that. I just faced
> that problem moving the wargs"

### ⚠ A Kit Save WIPES this — re-run the transplant afterwards

`SkeletonUserData` does not exist in the FBX. Any Kit re-import or Save of the mesh regenerates
the tpac and resets `Usage` to `'other'` with empty bodies. The order is now permanent:

```text
Kit import / Save  ->  python tools/elephant_skeleton_transplant.py <geo.tpac>
```

Verify at any time with:
`python Haterade_codes/tools/tpac_skeleton_dump.py <geo.tpac> elephant_skeleton.001`

### Two traps that hid this for days

1. **The Skeleton Inspector displays values it does not persist.** `Type: horse` was set in the
   Kit and the file on disk still read `'other'`. Never trust the editor for this field — dump
   the tpac.
2. **An earlier revision of this document wrongly stated that collision/ragdoll data cannot cause
   invisibility**, citing docs.bannerlordmodding.lt, and closed the door on the one person who
   had actually shipped custom creatures. It can, and it did.

### How it was localised, before the cause was known

**Symptom:** the elephant rendered in the Modding Kit and the equipment screen, was invisible on
the campaign map and in scenes (mounted *and* dismounted, at 1 m and at 100 m), and **cast a
correct, correctly-posed, correctly-scaled shadow** throughout.

### The bisection that cracked it

The mesh was dropped into a Kit scene as a **plain static entity** — no monster, no item, no
skeleton animation, just the mesh on a ground plane in the real scene renderer.

**It rendered.** Correct texture, correct scale, real scene lighting.

That splits the system cleanly:

| | Static scene prop | Mount in game |
| --- | --- | --- |
| Geometry / material / texture / UVs / LOD / scale | identical | identical |
| Draw path | static, skeleton untouched | **skinned, 60 bone matrices** |
| Result | **renders** | **invisible** |

**Therefore the mesh, material, texture, UVs, LODs and scale are all fine, and the fault is in
the skinned creature draw.** Every earlier test ran through the creature path, which is why the
two halves had never been separated.

This also fits the shadow evidence exactly: the shadow pass uses a depth-only shader that skins
correctly, while the main-pass skinned permutation fails and the draw is dropped with no log.

### The old "missing tangents vs bumpmap" explanation was WRONG

An earlier revision of this document confidently blamed a `bumpmap` material against a
tangent-less mesh. That is disproved:

- The mesh's material never had `bumpmap` set in the first place.
- `bumpmap` was ticked, shader recompiled, saved and launched on 2026-09-03. **No change.**
- The static-prop test renders the same mesh with the same material perfectly.

### Everything ruled out for the invisibility, with evidence

| Hypothesis | Verdict |
| --- | --- |
| LOD distance / mesh LODs out past 15 m | **False.** `Visible Distance = FLT_MAX`; "until 15m" is the LOD-0 *switch* point, not a cutoff. Also invisible at 1 m. |
| Needs multiple LODs | **False.** Native `hog_mesh`, `sheep_mesh_new`, `dog_a`, `chicken_mesh` are all single-LOD and render. Only `mule_mesh` has `.lodN` entries. |
| Inverted winding / wrong axis conversion | **False.** Re-imported with `Convert to Z-up` unticked: the elephant *rotated* (shadow visibly lying on its side) but stayed invisible. Conversion is real but not the cause. |
| Normals inverted | **False.** `norm` overlay in the Meta Mesh Editor shows normals pointing outward. |
| Duplicate mesh in the FBX / "Unused Meshes" panel | **False.** FBX contains exactly 1 Geometry, 1 Material, 62 Models, 60 SubDeformers. The "Unused Meshes" entry appears on a completely fresh import and is **normal** — do not click **Apply Ignores**, it crashes the Kit. |
| Material binding missing from the mesh file | **False — my scanning method was broken.** See "Method errors". |
| Material / shader / vertex layout | **False.** Proven by the static-prop test. `bumpmap` also tested directly with no effect. |
| Collision bodies / ragdoll joints not set up | **Not the cause** of invisibility (per docs.bannerlordmodding.lt). Still genuinely missing and needed eventually. |
| Skeleton `Type` field | **False.** Set to `horse`; no change. |
| Frustum culling / bounding volume | **Unlikely.** A culled object casts no shadow, and bounding radius reads 4.100188. Never fully excluded, but the static-prop result makes it moot. |

### The one real bug found and fixed on the way

The mesh asked for a material that did not exist:

```text
mesh asked for :  africanelephant_main_material.002     <- Blender's duplicate suffix
material named :  africanelephant_main_material
```

The Kit reported it plainly once a clean re-import was done:
`-Unable to find material africanelephant_main_material.002 for mesh war_elephant_body`.

The Kit forbids `.` in resource names, so it could not be fixed by renaming in the Kit. Fixed by
a **same-length binary patch of the FBX** (33 chars → 33 chars, 5 bytes changed, file size
unchanged, no FBX node offsets shift):

```text
AfricanElephant_Main_Material.002  ->  africanelephant_main_material_002
```

Applied to both `art/bannerlord_export_clean60/war_elephant/mesh/war_elephant_body.fbx` and
`Modules/WarElephants/AssetSources/war_elephant/war_elephant_body.fbx`; `.bak_matname` backups sit
beside each. The material resource was then renamed to `africanelephant_main_material_002` in the
Kit. Names now match and are verified on disk.

**This was a genuine defect but not the cause of the invisibility** — still invisible after.

---

## THE BIG PROCESS FINDING — Publish does nothing (2026-09-03)

From the game's own log (`C:\ProgramData\Mount and Blade II Bannerlord\logs\rgl_log_*.txt`):

```text
Loading packages $BASE/Modules/Native/AssetPackages...
Loading packages $BASE/Modules/SandBox/AssetPackages...
Loading packages $BASE/Modules/NavalDLC/AssetPackages...
Loading packages $BASE/Modules/WarElephants/Assets...        <-- ours
```

Because the module has an `Assets/` folder, the engine takes the raw-asset path and **never opens
`AssetPackages/pack0.tpac`**. This is a valid setup — the friend's working elephant mod has no
`AssetPackages` at all — but the consequences are serious:

- **Only Kit *Save* reaches the game. *Publish* is a no-op.**
- Every A/B test verified by inspecting `pack0.tpac` was **never actually tested**. That includes
  the earlier "Bumpmap off changed nothing", "Double UV changed nothing" and the native `hog_mat`
  swap. Those hypotheses were struck off on bad evidence and had to be redone.
- The real runtime data store is `RuntimeDataCache/*.rdc` (GUID-named, opaque). The friend's
  texture tpac points at a PNG that does not exist on disk and still renders, which proves the
  pixel data lives in the cache, not the tpacs.

---

## Method errors to avoid repeating

**`.tpac` payloads are LZ4-compressed.** A plain string search gives false negatives. The material
name `africanelephant_main_material.002` was reported by my scanner as "0 occurrences" and I
concluded the material binding was absent from the file. It was there the whole time, stored as:

```text
21 00 00 00   "african"   18 00 f0 02   "ain_material.002"
len = 0x21=33  literal     LZ4 backref    literal
```

Always check the **length prefix** and hex-dump the region before concluding a string is missing.

---

## Accident and recovery (2026-09-03) — no data lost

While rebuilding the metamesh, `AssetSources/war_elephant/war_elephant_body.fbx` and
`Assets/war_elephant/war_elephant_body_geo.tpac` were deleted and the 143-bone
`art/elephant_glb/Elephant.fbx` was imported over the top (producing a 36-byte empty
`Elephant_geo.tpac`). The mesh's cache entry was also truncated to a 0-byte `.rdc.rtemp`.

Everything was recoverable because the real export package survived at
`art/bannerlord_export_clean60/war_elephant/mesh/war_elephant_body.fbx` (407,180 bytes).

**Two traps learned here:**

1. **`Elephant.fbx` is NOT the mesh source.** It is the original GLB export: 143 bone models, 111
   subdeformers, 20 AnimStacks. The correct file is the 60-bone
   `art/bannerlord_export_clean60/war_elephant/mesh/war_elephant_body.fbx`.
2. **Never import from `AssetSources/`.** The Kit's import *copies the file into* its managed
   folder; pointing it at a file already there makes source and destination identical and it
   fails with `Unable to copy ... to Assets folder`. Import from `art/` and let the Kit place it.

Leftovers still on disk, harmless but worth clearing: `Assets/war_elephant/Elephant_geo.tpac`
(36 B), `AssetSources/war_elephant/Elephant.fbx` (14.5 MB), three 0-byte `.rdc.rtemp` files.

---

## Original crash investigation — how it was located

Symptom: equipping the war elephant, or opening its 3D item preview (magnifying glass),
hard-crashes the game. Native access violation, no managed exception.

Stack, obtained from the minidump with WinDbg:

```text
00  TaleWorlds_Native!...+0xeab7     comiss xmm6, dword ptr [rax+10h]   rax = 0
01  TaleWorlds_Native!...+0xec22
02  TaleWorlds_Native!create_game_application+0xdef99
05  IL_STUB_PInvoke(UIntPtr, TaleWorlds.Library.MatrixFrame ByRef, Single, Boolean)
06  TaleWorlds.MountAndBlade.View.Tableaus.CharacterTableau.AdjustCharacterForStanceIndex
07  TaleWorlds.MountAndBlade.View.Tableaus.CharacterTableau.RefreshCharacterTableau
08  TaleWorlds.MountAndBlade.View.Tableaus.CharacterTableau.OnTick
09  TaleWorlds.GauntletUI.BaseTypes.TextureWidget.OnUpdate
0a  TaleWorlds.MountAndBlade.GauntletUI.Widgets.CharacterTableauWidget.OnUpdate
```

Exception: `0xC0000005`, **read at address `0x0000000000000010`** — a float read at offset
`0x10` from a **null pointer**.

### Second crash site - the campaign map

After the tableau was guarded (see "Harmony attempt" below), the crash moved. Same faulting
instruction, different caller:

```text
00  TaleWorlds_Native!...+0xeab7    comiss xmm6,[rax+10h]   rax = 0      <- IDENTICAL offset
0a  IL_STUB_PInvoke(UIntPtr, Single, IntPtr, Int32)
0b  ManagedCallbacks.ScriptingInterfaceOfIMBMapScene.TickVisuals
0c  TaleWorlds.MountAndBlade.MBMapScene.TickVisuals(Scene, Single, Mesh[])
0d  SandBox.View.Map.MapScreen.TickVisuals(Single)
0e  MapScreen.IMapStateHandler.AfterTick
0f  MapState.OnMapModeTick -> MapState.OnTick
```

### What this means

- **One native function is failing, called from at least two places**: the inventory
  `CharacterTableau` and the campaign map's `MBMapScene.TickVisuals`. The fault offset
  `+0xeab7` has been byte-identical in **every** crash all day, including before the skinning
  fix.
- Both callers build **mount visuals with an animation**. The item portrait does not crash,
  because it is a static mesh draw. So: *rendering the elephant is fine; animating it in-game
  is not.*
- The failing instruction is `comiss` - a scalar float compare - reading `[rax+0x10]` with
  `rax = 0`. Something the engine looks up for this mount returns null.
- **A mounted agent in an actual battle has never been tested.** Every crash so far is a
  preview or map path. Whether the mount works in a mission is still unknown and is the most
  important open question.

### Reproducing / debugging

WinDbg is installed (`WinDbgX.exe`, via winget `Microsoft.WinDbg`). To read a dump:

```text
WinDbgX.exe -z "<dump.dmp>" -c ".logopen <log>; !analyze -v; k 40; .logclose; qq"
```

Dumps land in `C:\ProgramData\Mount and Blade II Bannerlord\crashes\<timestamp>\dump.dmp`.
`TaleWorlds.Native.dll` has **no public symbols**, so the faulting function cannot be named —
only the managed frames above it resolve. Do not waste time on `.symfix` for it.

`CrashDoctor` is installed and already wraps other native AV sites with Harmony guards
(see its log: `[CD VictoryCheer] applied (victory-cheer AV guard)`), which is a precedent for
patching `AdjustCharacterForStanceIndex` if the data cause cannot be found.

---

## Two real bugs fixed on 2026-09-02

### 1. Material had Skinning disabled (the big one)

In the Modding Kit, **Material Inspector → Vertex Layout → Skinning** was **unchecked** on
`africanelephant_main_material`. Native `hog_mat` has it checked.

With it off the shader has no bone matrices, so:

- the mesh never deformed, with any skeleton
- the item portrait was empty
- the game crashed handing a skinned mesh to a non-skinned shader

**Fix:** tick `Skinning`, click `Compile Shader`, `Save`, republish. Leave
`Skinning Precise` off (hog has it off), but it is the first thing to try if deformation
quality looks poor — this rig has 60 bones with up to 4 influences per vertex.

**This is not discoverable from the mesh inspector.** Open the *material*.

### 2. Mesh imported 100x too large

The FBX import dialog's **Convert to unit** was left at `cm`. The FBX has
`UnitScaleFactor = 1.0` with coordinates already in metres, so "convert to cm" multiplied
everything by 100 — the elephant was mountain-sized and outside the portrait frustum.

**Fix:** re-import with **Convert to unit = `m`**.

Correct import settings for the mesh FBX:

```text
Convert to Z-up            ON     (file is Y-up; Bannerlord is Z-up - the Monster body
                                   capsule documents z as ride height)
Convert to unit            m      <-- NOT cm
Import meshes              ON
Import skeletons           ON
Import skeletal animations OFF
Import morph animations    OFF
Import physics shapes      OFF
```

Animation FBXs: same, but **meshes OFF**, **skeletal animations ON**.

---

---

## Harmony attempt (built, tested, currently DISABLED)

**2026-09-13: the DLL now carries ONE live Harmony patch**, `ElephantSelfDamagePatch`. See "The
elephant's own blows no longer hurt it", including why it must not be applied in `OnSubModuleLoad`.
The tableau and map guards described below stay disabled.

A C# submodule was added — the module had none before. Source:
`src/WarElephants/SubModule.cs`, built by `build_patch.ps1` (single `csc.exe` call against
the game assemblies; no project file or NuGet). **Close the game before building** — the DLL
is locked while it runs. It writes a runtime log to
`Modules/WarElephants/bin/Win64_Shipping_Client/warelephants_patch.log`.

Three patches were tried:

| Patch | Result |
| --- | --- |
| `CharacterTableau.AdjustCharacterForStanceIndex` — skip for `war_elephant` | **Worked.** Log confirms it applied and fired only for the elephant; `sumpter_horse` passed through untouched. Equipping stopped crashing. |
| `CharacterTableau.UpdateMount` — skip for `war_elephant` | **Worked**, same evidence. Side effect: the previously equipped mount's visuals linger in the preview. |
| `MobilePartyVisual.GetMountAndHarnessVisualIdsForPartyIcon` — swap the elephant's map visual id for `horse_brown` | **WRONG HOOK.** Log shows `map icon ids: mount='' harness=''` even with the elephant equipped. The map party icon does not source the player's mount from this method. |

So the tableau crash is genuinely fixable by containment, but the map crash is not yet, and
the guards were disabled at the user's request pending a better approach.

**If picking this back up:** the map mount visual is built somewhere other than
`GetMountAndHarnessVisualIdsForPartyIcon`. Next candidates on
`SandBox.View.Map.Visuals.MobilePartyVisual`:
`AddCharacterToPartyIcon(PartyBase, CharacterObject, UInt32, String, Int32, UInt32, UInt32, ActionIndexCache&, ActionIndexCache&, Single, Boolean&)`
and `AddMountToPartyIcon(Vec3, String, String, UInt32, CharacterObject)`, plus the
`MountAgentVisuals` property.

**Current state: disabled two ways.** `SubModule.xml` has the `<SubModules>` block commented
out (so the DLL never loads), and `SubModule.EnablePatches` is `false` in the source. To
re-enable, restore the XML block, set the flag true, and rebuild with the game closed.
`Bannerlord.Harmony` is still listed as a `DependedModule`; harmless, and needed again on
re-enable.

### Reading a crash dump

WinDbg is installed (winget `Microsoft.WinDbg`). There is no `cdb`, but this works headless:

```text
WinDbgX.exe -z "<dump.dmp>" -c ".logopen <log>; .exr -1; k 30; .logclose; qq"
```

`TaleWorlds.Native.dll` has **no public symbols** — only the managed frames resolve. Do not
waste time on `.symfix` for it. Dumps: `C:\ProgramData\Mount and Blade II Bannerlord\crashes\`.

---

## Wrong turns — do not repeat these

Every one of these was investigated and **disproved with evidence**. They are listed so no
one spends hours on them again.

| Hypothesis | Verdict and evidence |
| --- | --- |
| FBX corrupts UVs / the mesh | **False.** Round-trip: 2993 verts `max_delta 0.0`, both UV layers `0.0`, skin weights `0.0`, 60 bones in and out. |
| `IMG_0705.png` is the correct atlas | **False and harmful.** It scrambles the skin. Only `african_elephant_albedo_source.png` (512x512) matches these UVs. Wrong atlases are quarantined in `quarantine_wrong_textures/`. |
| `action_sets.xml` never loaded (missing `ActionSets` node in SubModule.xml) | **False.** Action sets are registered at ENGINE level by `ModuleData/project.mbproj`. Do **not** add an `ActionSets` node to SubModule.xml. |
| The `.001` suffix on `elephant_skeleton.001` breaks binding | **False.** Skin binds by bone **index**, not name — proven because a horse mesh animated correctly on the elephant skeleton despite zero matching bone names. Renaming would change nothing. |
| Bone names wrong / wrong case | **False.** Kit lists all 60 with the exact names in `monsters.xml`. Lowercasing them changed nothing. |
| Monster numeric values (heights, capsule, weight) | **False.** Replaced wholesale with native horse values — still crashed. |
| Our item XML malformed | **False.** A control item with native mesh + `Monster.horse`, wrapped in our XML, equipped fine. |
| Missing action types | **False.** All 119 native `as_horse` types are mapped; the horse `monster_usage` set is fully satisfied (its 5 unmatched `act_*` entries are rider actions, absent from native `as_horse` too). |
| >4 bone influences per vertex | **False.** Parsed the FBX: max exactly 4, zero over. |
| Duplicate asset loading (`Assets/` + `AssetPackages/`) | **Not a crash cause — but the premise was wrong.** There is no duplicate load: the engine loads `Assets/` and **never opens `AssetPackages/pack0.tpac`** for this module. See "THE BIG PROCESS FINDING". Publish is a no-op; only Save counts. |
| Animations bound to the wrong skeleton | **False.** Owner Skeleton reads `elephant_skeleton.001` on all twelve; source FBXs contain the identical 60 bones in identical order to the mesh FBX. |
| A specific bad animation clip | **False.** An action set mapping all 119 actions to `war_elephant_idle` alone still crashed. Re-tested *after* the skinning fix, with a matching `as_elephant_idleonly_map` so the campaign map had a map variant — still crashed. Animation variety is not the variable. |
| A from-scratch `NPCCharacter` troop for battle testing | **Made things worse.** Defining a new troop in XML made **every character in the game render squished**, and scrolling the troop list crashed (troop lists draw character tableaus, so it reproduced the known bug). Bannerlord does not take kindly to hand-written troops; the working pattern is to **clone an existing character and modify the clone**. Troop file parked as `spnpccharacters_elephant.xml.disabled` and unregistered. |
| `quad_movement` / step points missing | **Not the cause.** `quad_movement` is in `pack0.tpac`; the idle-only test crashed without ever reaching a gait clip. (Step points still worth adding for gameplay quality.) |
| Reins / `family_type` | **Not the cause.** Removing reins changed nothing; `family_type` was 10 (unused by anything) and is now 1. Both restored to native-resolvable values anyway. |
| The howdah item | **Not the crash**, but genuinely broken: its mesh `elephant_howdah` was never imported into the Kit, and it carried `material_type="Wood"` which is invalid (valid: Chainmail, Cloth, Leather, Plate). Item removed; see `elephants.xml.all3.bak`. |

### Confounded tests — read before trusting old probe results

Several probes crashed for a trivial reason: **playing elephant animations on a horse mesh
mismatches the rig and always crashes.** Any probe that combined `mesh="horse_brown"` with
`as_elephant` proves nothing. I initially over-read those as evidence that `as_elephant` was
broken. It is not.

---

## Current module state

```text
Modules/WarElephants/
  SubModule.xml                     Monsters + Items only.
                                    <SubModules> commented out (Harmony DLL disabled).
                                    ActionSets deliberately NOT here - project.mbproj does it.
  ModuleData/
    project.mbproj                  registers action_sets.xml at engine level
    monsters.xml                    war_elephant, 65 attributes (same count as native horse)
    action_sets.xml                 as_elephant, as_elephant_map,
                                    as_elephant_idleonly, as_elephant_idleonly_map (probes)
    items/elephants.xml             war_elephant only
    spnpccharacters_elephant.xml.disabled   parked - broke character bodies, see wrong turns
    skeleton_scales.xml             on disk, deliberately UNREGISTERED and inert
  bin/Win64_Shipping_Client/
    WarElephants.dll                built but NOT loaded (unregistered)
    warelephants_patch.log          runtime log from the last patched run
  Assets/, AssetSources/            Kit working folders
  AssetPackages/pack0.tpac          2.63 MB - mesh, skeleton, material, 12 animations
src/WarElephants/SubModule.cs       Harmony patch source (EnablePatches = false)
build_patch.ps1                     one-shot csc build; game must be closed
```

The two `as_elephant_idleonly*` action sets are leftover probes and can be deleted; the
Monster points at `as_elephant`.

Monster key values: `action_set="as_elephant"`, `monster_usage="horse"` (Native only defines
`human, horse, camel, animals` — there is **no** `elephant` usage), `family_type="1"`,
`num_paces="6"`, chest 2.637 / pelvis 2.410 / eye 2.590, capsule r=0.90 at z=2.30,
`rider_sit_bone="RigSpine2_023"`, reins restored, `CanAttack` deliberately absent.

Deployment: `...\Bannerlord\Modules\WarElephants` is a **junction** to the repo. XML edits are
live instantly; **never run `deploy.ps1` without `-Link`** or it replaces the junction with a
static copy. Publishing from the Kit writes straight into the live module.

### Changed on 2026-09-03

- **Material renamed** `africanelephant_main_material` → **`africanelephant_main_material_002`**
  (to match the name baked into the FBX). Nothing in any XML references the material by name, so
  the rename was safe. On disk: `Assets/war_elephant/africanelephant_main_material_002_mtl.tpac`.
- **Mesh FBX binary-patched** (material name, 5 bytes, same length) in both
  `art/bannerlord_export_clean60/.../war_elephant_body.fbx` and
  `Modules/WarElephants/AssetSources/war_elephant/war_elephant_body.fbx`.
- **Metamesh rebuilt from scratch** after the accidental deletion. Skeleton resource came back as
  `elephant_skeleton.001`, matching `action_sets.xml:21`.
- `bumpmap` was ticked, shader recompiled and saved during testing — check its current state
  before assuming.

### Backups present

**Full snapshot of the working 60-bone build (2026-09-03, 43 MB):**

```text
backup/2026-09-03_60bone_pre_camel_pivot/
  WarElephants_module/            complete module: Assets, AssetSources, ModuleData,
                                  RuntimeDataCache, AssetPackages, bin
  art_bannerlord_export_clean60/  mesh FBX + 12 animation FBXs + texture + README_IMPORT.md
```

Verified inside it: `war_elephant_body_geo.tpac` 264,328 B, `monsters.xml` 5,111 B,
`action_sets.xml` 11,759 B, `war_elephant_body.fbx` 407,180 B, 14 animation tpacs, 12 animation
FBXs. **This is the fallback if the camel rebuild goes wrong.**

Per-file backups: `war_elephant_body.fbx.bak_matname` (pre-patch, both locations),
`monsters.xml.mixedcase.bak`, `.pre_refs.bak`, `.pre_idleonly.bak`, `.probe_state_backup`,
`elephants.xml.all3.bak` (contains `elephant_tusker` and `elephant_pack`),
`action_sets.xml.pre_idleonly.bak`.

---

## ANIMATION OVERHAUL (2026-09-03, Blender — NOT EXPORTED)

Working file: `art/elephant_glb/war_elephant_60bone_clean60_animset_2026-09-03_FOOTFIX.blend`
Backup before any of this: `..._2026-09-01_PREFOOTFIX.blend` (90.5 MB). The 2026-09-01 master
is untouched. All originals (`Clean60_*` without `_FIX`) are still present.

### Which objects are live in that .blend

The file contains 5 armatures and 4 meshes; **only one pair is real**:

```text
__CLEAN60_Rig    61 bones, at origin, unit scale, tpac bone order   <- THE rig
__CLEAN60_Mesh   2993 verts, parented + armature-modded to it       <- THE mesh
```

Everything else is broken leftovers with garbage transforms (`Elephant_60BonePreview_Rig` at
scale 17/0.8/30, `elephant_skeleton` at scale ~0.0095, `Object_6` = the original 111-bone GLB
rig). **The armature literally named `elephant_skeleton` is NOT the live one** — the export
renames `__CLEAN60_Rig` on the way out.

### 1. Foot planting — every clip was broken

The gait clips never held the ground. Feet punched through and floated, with no flat stance:

```text
Clean60_Walk before:  LF −0.177..+0.168   RF −0.180..+0.138   (metres, sole vs ground)
Clean60_Death before: LF −0.342
```

Fixed by measuring each foot's sole per frame (vertices dominated by that ankle bone), then
translating the ankle bone with a `COPY_LOCATION` constraint and baking with visual keying.
Two modes: **pin** (gaits/idles — sole held at exactly 0 through stance) and **clamp only**
(attacks/hit/death — never below ground, authored lifts preserved).

Result: **all feet at 0.000, swing lifts unchanged**, on all 8 clips.

### 2. Kneel for mounting — authored from scratch

`Clean60_KneelDown` / `Clean60_KneelUp`, 101 frames, keyed every frame.

The existing `StandToLying` is a rear-down "sitting to rest" pose and was rejected for mounting.
A front kneel does not exist in any source take and had to be built. Key geometric fact:

> The front leg spans 2.43 m with only 2.52 m of bone — it is nearly straight. **The carpus
> cannot reach the ground by posing the leg.** A kneel is a *body pitch onto folded legs*, not a
> leg pose. Three earlier attempts failed because of this.

Construction, in order:

```text
body pitch 20 deg nose-down about the rear-foot line (y = 2.19)  -> shoulder 3.02 -> 1.85
front legs: analytic 2-bone IK, knee bend direction chosen explicitly (no Blender IK solver)
rear legs:  fold at the HOCK, target BEHIND the hip (+Y), metatarsus at 22 deg
trunk curl 12 deg/bone   (without it the trunk is 1.04 m through the floor)
neck lift  25 deg/bone   (without it the head is 0.70 m under)
```

Final pose: seat **4.03 -> 1.98 m**, front knee 0.26, rear sole −0.036, stifle 90.6 deg
(standing is 142.1). Sides staggered **5 frames** so the knees do not land in unison, plus a
2.5 deg weight-shift roll and a 4 deg rock-back before committing. Per-frame ground clamp on
feet *and* front lower legs: worst penetration **−0.030 m** across all 101 frames.

### 3. Turn clips — six new

```text
Clean60_TurnLeft / TurnRight          30 deg in-place pivot, head leads body by 17.5 deg
Clean60_Walk_TurnLeft / TurnRight     ~24 deg head lead over the walk
Clean60_Charge_TurnLeft / TurnRight   ~25 deg head lead over the charge
```

**How Bannerlord actually does turning** (this drove the design):

- While *moving*, the engine yaws the whole agent itself. The `act_horse_*_turn_*_head` clips
  add only a **head/neck lead**, and the engine blends them against the straight gait by
  steering angle. A 45 deg turn therefore needs no logic from us — it falls out of that blend.
- `act_horse_turn_left` / `act_horse_turn_right` are the real in-place pivots. **Ours currently
  map to `war_elephant_walk`**, which is why turning on the spot looks like walking.

The pivots plant each foot in world space while the body rotates around it. Three attempts:

| approach | knees | feet |
| --- | --- | --- |
| IK with one fixed bend hint | wrong plane, janky | planted |
| rigid counter-rotation about the hip | preserved | 1.7 m slide |
| **IK with bend hint taken from the animated knee** | **preserved** | **planted** |

Plant/release must be **continuous**, not a binary switch — the first version popped at f26/27
and f44/45 because the target snapped from the anchored position to the walk cycle's position in
one frame. Fixed by carrying the release offset forward and decaying it over 14 frames.

Final: stance slip 0.12–0.16 m, ground −0.000, and max per-frame foot movement **0.151 / 0.143**
versus **0.180 in the approved walk** — i.e. smoother than the walk itself.

### 4. `RigSeat` bone

Added at index **60, last in the armature**, so no existing bone index shifted.

```text
head (0.000, −0.950, 3.470)   0.833 m above RigChest_025   parent RigChest_025   use_deform off
```

Sits on the shoulder peak (back surface z = 3.495 at y = −0.95, directly above the neck base),
2.5–3.9 cm below the skin when posed — same slight embedding a horse's `horsespine2` has.
**Do not set `rider_sit_bone="RigSeat"` until the new skeleton is imported** — pointing a Monster
at a missing bone faults natively.

### Blender gotchas that cost real time

1. **Never reset the pose to identity.** `RigRoot_02`'s base is a **90 deg rotation matrix**, and
   the clips do not key it. Zeroing it destroys every animation (feet ended 4.7 m underground).
   Restore the file's own base pose instead.
2. **Unkeyed bones carry over between clips.** Each clip keys 58 of 61 bones; `_rootJoint` and
   `RigRoot_02` are keyed by none. After baking clip A, clip B inherits A's root pose and every
   measurement is wrong. Restore the base pose before touching each clip.
3. **Blender 5.2 slotted actions need `action_slot` assigned**, not just `action` — otherwise the
   rig silently does not animate and every frame reads identical.
4. `Bone.select` no longer exists in 5.2; bake with `only_selected=False`.
5. The lowest vertex is usually the **trunk**, not a foot. Any "settle to ground" logic that uses
   the global minimum is measuring the trunk.
6. Blender **+Y is backward**; the engine's is forward. +X is the elephant's **left**. A +Z
   rotation turns left.

### Still crude / not done

- Trunk is passive in the turns (no trailing sway). 12 bones, would need a progressive lag.
- Head lead in the pivots is **constant**, chosen to keep the clip loopable since the engine
  repeats it for larger angles. A lead-then-settle would read better for a single turn but pops
  on loop.
- `Clean60_LookLeft` / `LookRight` (the old single-frame poses) are untouched and still what the
  game uses. The 4 lying/turn originals were left alone as requested.

---

## NEXT TASK — export the animation work, then make it behave

**The camel rebuild below is CANCELLED and kept only as reference.** The custom 60-bone skeleton
was never at fault; it just had empty `SkeletonUserData`. Do not rebuild on a camel rig.

### THE EXPORT RUN — nothing below has been done yet

The whole animation overhaul is Blender-side only. To get it into the game:

1. **Rename the Blender material** to `africanelephant_main_material_002`. The Blender material is
   still `AfricanElephant_Main_Material.002`; exporting as-is reintroduces the name mismatch we
   fixed with a binary FBX patch. Renaming it in Blender makes that fix permanent.
2. **Export the mesh FBX** (now **61 bones** — `RigSeat` added). Settings in
   `art/bannerlord_export_clean60/war_elephant/README_IMPORT.md`.
3. **Export ~16 animation FBXs**, each with a **unique AnimStack name** — the Kit rejects
   duplicates and this bit us before (all twelve once declared a take called `Scene`).
4. **Kit import**: mesh first, confirm the skeleton comes back as `elephant_skeleton.001`
   (`action_sets.xml:21` hardcodes it), then the clips. **Never import from `AssetSources/`** —
   the Kit copies into its own folder and source==destination fails.
5. **Re-tag `quad_movement` + step points** on walk and charge, and on the new turn/gait clips
   that gait actions resolve to. A gait clip missing them access-violates at +0x10.
6. **Confirm the watcher re-ran the transplant.** A Kit save wipes `Usage: 'horse'`. The window
   must say `FIXED`, or run
   `python tools/elephant_skeleton_transplant.py <geo.tpac>` by hand.
7. **Then** `rider_sit_bone="RigSeat"` in `monsters.xml`.
8. **Remap the turn actions** in `action_sets.xml` — currently generated by
   `tools/../regen_actionset.py` logic which sends every `turn` action to the walk clip:
   ```text
   act_horse_turn_left            -> war_elephant_turn_left       (in-place pivot)
   act_horse_turn_right           -> war_elephant_turn_right
   act_horse_walk_turn_*_head     -> war_elephant_walk_turn_*     (head lead)
   act_horse_trot_turn_*_head     -> war_elephant_walk_turn_*
   act_horse_canter/gallop_turn_*_head -> war_elephant_charge_turn_*
   ```
   Keep the rule that **no gait action may land on an untagged clip**.

### Mount / dismount — animations ready, wiring blocked

`Clean60_KneelDown` / `KneelUp` exist and drop the seat 4.03 -> 1.98 m. But **Bannerlord has no
action type for a mount to kneel** — mounting is entirely rider-side, selected by `mount_id`:

```xml
<monster_usage_mounting mount_id="horse" ... action="act_mount_horse_from_left" />
<monster_usage_mounting mount_id="camel" ... action="act_mount_camel_from_left" />
```

Our monster is `mount_id="war_elephant"`, matching neither, so the rider falls back to **horse**
mount clips authored for a 1.4 m animal — that is the "player jumps 3 m" problem.

- **Free win, XML only:** register elephant `monster_usage_mounting` rows pointing at the
  **camel** clips (authored for a taller animal).
- **Needs Harmony:** actually sequencing kneel -> rider climbs -> rise. C# on the mount/dismount
  path. Its own job; Harmony has bitten this project before.

### Then, still not verified

1. **Does it animate correctly?** Gaits, turning, the rider's seat. Separate from rendering.
2. **Does it survive a real battle?** Still never done. Use the clone-an-existing-troop pattern,
   not a hand-written `NPCCharacter` — see "Wrong turns".
3. **Are the ragdoll values sane?** Masses are ~4x native `sheep_skeleton`, chosen as a stable
   starting point, not measured. Trunk (12 bones) and ears (20 bones) have no native precedent
   and got invented values. If the corpse ragdoll thrashes or the trunk whips, tune
   `classify_bone()` in `tools/elephant_skeleton_transplant.py` and re-run.
4. **`bb_padding` is 0.0; native sheep uses 0.2.** Unmatched, harmless so far.

### Reference only — the abandoned camel plan

### The friend's working mod — the reference implementation

`...\Bannerlord\Modules\elephant\` (installed, NOT enabled in the launcher).

```text
Assets/elephent/   elephant_geo.tpac, elephant_armor_geo.tpac, elephant_mtl.tpac,
                   mammut_d_tex, mammut_n_tex, zuoyi_d_tex, zuoyi_mtl, zuoyi_n_tex
AssetSources/      EMPTY  (pixel data lives in RuntimeDataCache)
Moduledata/        monsters.xml, horse.xml, project.mbproj  (250 bytes, soln_monsters only)
                   NO action_sets.xml
```

Key facts:

- Their mesh is skinned to **`camel_skeleton.001`** (confirmed inside `elephant_geo.tpac`).
- Their Monster is `action_set="as_camel"`, `monster_usage="camel"`, `family_type="2"`,
  `sound_and_collision_info_class="camel"`, and **every** bone reference is `camel_*`.
- **They ship zero animation clips.** Native camel animations do all the work.
- Their mesh carries three LODs (`elephant.0/.1/.2`); ours has one. Not required — single-LOD
  native creatures render fine — but noted.
- Their material flags: `bumpmap`, `skinning`, `use_specular`, `no_alpha_blend`,
  `do_not_use_vertex_color_as_occlusion`. Ours matches except `bumpmap`.

**This makes the rebuild much smaller than first estimated.** The twelve `Clean60_*` animations
do NOT need re-authoring — they get parked. The elephant will walk like a camel. That is the
correct milestone: it answers "does our mesh hold in world".

### Plan

1. **Get the camel rig into Blender.** This is the current blocker.
   - Native ships **no** FBX/DAE sources (verified).
   - `camel_skeleton` lives in `Native/AssetPackages/skeletons.tpac` (40 references) but bone
     names and rest transforms are LZ4-compressed — only 5 plain strings are readable
     (`camel_skeleton`, `camel_skeleton_notused`, `camel_rein_skeleton`, `camel_root`,
     `camel_root6`). Extracting the hierarchy would mean implementing the tpac compression
     framing; not attempted.
   - **First thing to try:** in the Kit's Resource Browser, tick the **Skeleton** filter, find
     `camel_skeleton` under Native, right-click and look for **Export / Save as FBX**. Try the
     same on the camel body mesh in `horses.tpac` — exporting the camel *with* its skeleton is
     ideal.
   - **Fallback:** TpacTool (third-party, reads Bannerlord `.tpac` and exports skeletons/meshes).
     User authorisation required before downloading anything.
   - **Why an approximation will not do:** the mesh's inverse-bind matrices come from whatever
     armature it is bound to in Blender. The engine drives it with the real camel animations. If
     our bind pose does not match the real camel rest pose, native animations deform it into
     garbage. Bone *names* are not enough — the true rest transforms are required.

2. **Re-skin in Blender.** Bind the elephant mesh to the camel armature (weight transfer from the
   existing 60-bone binding to nearest camel bones). Blender must be open with the MCP add-on
   listening on **127.0.0.1:9876** — it was not running at end of day. Open
   `art/elephant_glb/war_elephant_60bone_clean60_animset_2026-09-01.blend` (95 MB).

3. **Export** the mesh FBX (settings in
   `art/bannerlord_export_clean60/war_elephant/README_IMPORT.md`), import to the Kit from `art/`
   (never from `AssetSources/`), assign the material.

4. **Rewrite `monsters.xml`** to camel bone names, `action_set="as_camel"`,
   `monster_usage="camel"`, `family_type="2"` — model it directly on the friend's file, adjusting
   only the size values for an elephant.

5. **Test in world.** If it renders, the custom skeleton was the fault and that is proven.

**Expectation to set:** the camel rig is a camel — no trunk, no ear chains, a neck built for a
camel's head. The trunk, ears and tusks will ride rigidly on whatever bone sits nearest.
Articulating the trunk again means adding bones to a copy of the camel rig, and comes later.

### Unresolved: every character renders squished

Still happening. **Not caused by the Harmony patch** — the runtime log proves the guard fired
only for `war_elephant` and let `sumpter_horse` through. The from-scratch troop that first
triggered it has been removed and it persists.

**Untested:** disable the WarElephants module entirely in the launcher and load a save. If
characters are still squished, this was never our mod — there are ~12 other mods loaded,
several of which patch UI and character code.

### If the camel rebuild also comes out invisible

Then the fault is neither the mesh nor the skeleton, and the remaining suspects are the Monster
and the item wiring. At that point clone the friend's `Moduledata/monsters.xml` and `horse.xml`
verbatim, change only the ids, and bisect from a known-good file rather than from ours.

### Still outstanding regardless

- **Step points** on `walk` and `charge` (required for quadruped gaits; not the crash cause
  but needed for correct movement).
- **Normal and specular maps.** The material falls back to `default_editor_texture_n/_s`;
  native creatures ship `_d`, `_n`, `_s`. This is why the elephant looks flat.
- **`elephant_tusker` / `elephant_pack`** removed during debugging — restore from
  `elephants.xml.all3.bak`. Note `elephant_pack` combines `is_mountable="false"` with a
  Monster flagged `Mountable="true"`; give it its own non-mountable Monster or drop it.
- **The howdah** needs its mesh imported before the item can return.
- **Portrait framing** — the elephant is 2.64 m at the shoulder against a ~1.3 m horse, so it
  overflows the portrait frame. Cosmetic.
- `war_elephant_walk` spans 0..61 rather than 0..60 (last key at 60.0000076, rounded up); may
  show a one-frame hold at the loop point.
- An animation `war_elephant_lying_to_stand` exists in `pack0.tpac` but is unreferenced.

---

## Rig and animation reference

**61 bones as of 2026-09-03** (60 original + `RigSeat` appended last). Closed under parenthood —
every retained bone has the same parent and rest matrix as in the 111-bone GLB source (verified:
all 60 differ by a uniform 0.0102 m root shift, parents identical), which is why direct F-curve
copying is exact and baking is unnecessary. **There is no tail chain**; **20** of the bones are
ear chains (**10 per side**: root + 3 bottom + 3 mid + 3 top), which is why the rig looks
unfamiliar. An earlier revision of this document said 18 / 9-per-side; that was wrong.

The 111-bone source dropped **51** bones, and the losses matter for foot quality: **8 digit bones
per front foot** (4 toes x 2) and **6 per rear foot** (3 toes x 2), plus both shoulder blades,
the tail (8), tongue (3), eyelids, jaw3 and 4 trunk bones. In the original the ankle is *not* the
ground contact — toes are — which is why the raw clips had such poor foot planting.

```text
_rootJoint -> RigRoot_02 -> RigPelvis_03
  spine : RigSpine1_022 -> RigSpine2_023 -> RigSpine3_024 -> RigChest_025
  neck  : RigNeck1_037 -> RigNeck2_038 -> RigHead_039
  front : RigChest_025 -> Rig[LR]FLegCollarbone -> Rig[LR]FLeg1 -> Leg2 -> Ankle
  back  : RigPelvis_03 -> Rig[LR]BLeg1 -> Leg2 -> Ankle
  trunk : RigHead_039 -> RigTrunk1_072 .. RigTrunk12_083
  ears  : RigHead_039 -> Rig[LR]EarRoot1 -> {Bottom,Mid,Top}{1,2,3}
```

Four bones carry no weights and are pruned by the FBX exporter (60 groups in, 56 out) —
`_rootJoint`, `RigRoot_02`, `RigLFLegCollarbone_026`, `RigRFLegCollarbone_088`. Expected.

Twelve `Clean60_*` actions in
`art/elephant_glb/war_elephant_60bone_clean60_animset_2026-09-01.blend`, each a direct copy of
a GLB source take. Gait clips have **zero net root travel** (verified), so mount sliding is not
a risk. Source quirks: `Stand_00` == `Growl` and `Attack_1` == `Roar`, byte-identical.

**Export rule learned the hard way:** every animation FBX needs a **unique AnimStack name**.
Blender names the take after the *scene*, so twelve exports without changing `scn.name` all
declared a take called `Scene`, and the Kit refused every import after the first with
*"Asset names are required to be unique within the same module."* Current exports set
`scn.name` per clip and give each file a unique armature name
(`elephant_skeleton_notused_<clip>`).

Export package: `art/bannerlord_export_clean60/war_elephant/` (16 files, its own
`README_IMPORT.md`). `art/bannerlord_export/` is **superseded** and ships the wrong texture.

Ground plane is calibrated to the **animated** `Clean60_Idle` sole at `z = 0`. The bind pose
sits 1.207 m lower. **CORRECTED 2026-09-11: it IS used at runtime.** It was the pose
the mesh was skinned from, and the mismatch sank the elephant's feet and made it move
janky. See "Problem 2 — THE REAL CAUSE" and `tools/fix_elephant_mesh_bind.py`.

---

## Important user preferences

- Realism, not a cartoony or horse-shaped elephant.
- The rear input slot is repurposed as the stomp (`act_horse_rear` -> `war_elephant_attack_stomp`). Done.
- Future left/right turning animations are wanted; they do not exist in the source and would
  need authoring.
- **Do not claim an in-game test happened unless it actually happened.** The elephant has
  never successfully spawned in gameplay.
- Do not save, export, publish, or make unrelated changes without explicit authorisation.
- State what will change before long operations; keep the user in control.
- The user pushes back well on weak reasoning — twice they correctly killed a hypothesis I was
  over-confident about (the `.001` rename, and the "mesh doesn't animate with other skeletons"
  inference). Take that seriously rather than defending a theory.
