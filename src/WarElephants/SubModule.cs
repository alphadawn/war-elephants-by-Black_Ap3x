using System;
using System.IO;
using System.Reflection;
using HarmonyLib;
using TaleWorlds.Core;
using TaleWorlds.MountAndBlade;
using TaleWorlds.MountAndBlade.View.Tableaus;

namespace WarElephants
{
    /// <summary>
    /// The mod's log, warelephants_patch.log next to the DLL, started fresh at every launch
    /// (OnSubModuleLoad). Capped at MaxLines a session; a failed write is dropped silently.
    /// </summary>
    public static class Log
    {
        private static readonly object Sync = new object();
        private static int _lines;
        // 3000, not 400: the crash diagnostics log twice a second while galloping,
        // and a cap reached before the crash would hide the lines that matter
        private const int MaxLines = 3000;

        public static string Path;

        public static void Write(string message)
        {
            try
            {
                lock (Sync)
                {
                    if (_lines >= MaxLines)
                    {
                        return;
                    }
                    _lines++;
                    if (string.IsNullOrEmpty(Path))
                    {
                        return;
                    }
                    File.AppendAllText(
                        Path,
                        DateTime.Now.ToString("HH:mm:ss.fff") + "  " + message + Environment.NewLine);
                }
            }
            catch (Exception)
            {
            }
        }
    }

    public class SubModule : MBSubModuleBase
    {
        /// <summary>
        /// DISABLED 2026-09-02 at the user's request.
        ///
        /// The guards below worked exactly as designed - the log confirmed every patch
        /// applied and the tableau skips fired only for war_elephant - but they did NOT
        /// stop the crash. It simply moved from the inventory tableau to the campaign map,
        /// and the map hook turned out to be the wrong one (see MapIconMountPostfix).
        ///
        /// Set back to true to re-enable. Nothing else needs changing; the DLL still
        /// loads and logs, it just does not patch.
        /// </summary>
        private const bool EnablePatches = false;

        internal const string HarmonyId = "warelephants.charactertableau.guard";
        private Harmony _harmony;

        /// <summary>
        /// Adds the kneel key handler to every mission. Runs regardless of
        /// EnablePatches: this is a plain MissionBehavior, not a Harmony patch.
        /// </summary>
        public override void OnMissionBehaviorInitialize(Mission mission)
        {
            base.OnMissionBehaviorInitialize(mission);
            // the kneel key's category: HotKeyManager.RegisterInitialContexts would have dropped it
            ElephantHotKeys.EnsureRegistered();
            try
            {
                mission.AddMissionBehavior(new ElephantKneelBehavior());
                Log.Write("ElephantKneelBehavior added (key "
                          + ElephantHotKeys.KneelKey + ")");
            }
            catch (Exception ex)
            {
                Log.Write("failed to add ElephantKneelBehavior: " + ex.Message);
            }
            try
            {
                mission.AddMissionBehavior(new ElephantCombatBehavior());
                Log.Write("ElephantCombatBehavior added (attack radius "
                          + ElephantCombatBehavior.AttackRadius + " m, charge above "
                          + ElephantCombatBehavior.ChargeMinSpeed + " m/s)");
            }
            catch (Exception ex)
            {
                Log.Write("failed to add ElephantCombatBehavior: " + ex.Message);
            }
            try
            {
                mission.AddMissionBehavior(new ElephantCrewBehavior());
                Log.Write("ElephantCrewBehavior added (howdah crews)");
            }
            catch (Exception ex)
            {
                Log.Write("failed to add ElephantCrewBehavior: " + ex.Message);
            }
            try
            {
                mission.AddMissionBehavior(new ElephantFormationBehavior());
                Log.Write("ElephantFormationBehavior added (elephant riders in formation 8)");
            }
            catch (Exception ex)
            {
                Log.Write("failed to add ElephantFormationBehavior: " + ex.Message);
            }
        }

        /// <summary>
        /// The war_elephant item category, made straight after the game's own and before any
        /// XML loads, so the item and the troops' upgrade_requires resolve to it. See
        /// ElephantEconomy.
        /// </summary>
        public override void InitializeSubModuleGameObjects(Game game)
        {
            base.InitializeSubModuleGameObjects(game);
            ElephantEconomy.RegisterCategory(game);
        }

        /// <summary>The campaign's elephant market (elephant_market.xml).</summary>
        protected override void OnGameStart(Game game, IGameStarter gameStarterObject)
        {
            base.OnGameStart(game, gameStarterObject);
            try
            {
                TaleWorlds.CampaignSystem.CampaignGameStarter campaign =
                    gameStarterObject as TaleWorlds.CampaignSystem.CampaignGameStarter;
                if (campaign != null)
                {
                    campaign.AddBehavior(new ElephantMarketBehavior());
                    Log.Write("ElephantMarketBehavior added (elephant_market.xml)");
                }
            }
            catch (Exception ex)
            {
                Log.Write("failed to add ElephantMarketBehavior: " + ex.Message);
            }
        }

        /// <summary>
        /// The self-damage patch goes on here, once the game has loaded, and NOT in
        /// OnSubModuleLoad: applied there it broke every character in the inventory
        /// and party previews. See ElephantSelfDamagePatch.
        /// </summary>
        protected override void OnBeforeInitialModuleScreenSetAsRoot()
        {
            base.OnBeforeInitialModuleScreenSetAsRoot();
            // the rebindable kneel key, after the game has registered its own key categories
            // (RegisterInitialContexts clears them all): see ElephantHotKeys
            ElephantHotKeys.EnsureRegistered();
            ElephantSelfDamagePatch.Apply();
            // speed, food, wage and upgrade cost of elephants on the campaign map
            // (elephant_campaign.xml); the same timing, for the same reason
            ElephantCampaignPatch.Apply();
            // the elephant formation's order-card icon and marker; its shout is patched when the
            // first battle loads (ElephantFormationUi.ApplyMissionPatches), see there for why
            ElephantFormationUi.Apply();
            // elephants (only elephants) keep their mount in a siege assault; TWMB is always
            // loaded, so the AgentBuildData half goes on here too. The player's own spawn is a
            // separate method in SandBox.dll, not loaded yet -- see OnBeforeMissionBehaviorInitialize
            ElephantSiegeMountPatch.Apply();
            // a howdah crewman is detached from the tower before the engine is told he died
            ElephantCrewDeathPatch.Apply();
            // the player gets on and off an elephant only while it kneels
            ElephantMountPatch.Apply();
        }

        /// <summary>SandBox.dll is guaranteed loaded here (Siege Horses uses the same hook, for the
        /// same reason): the player's own siege spawn, ElephantSiegeMountPatch's other half.</summary>
        public override void OnBeforeMissionBehaviorInitialize(Mission mission)
        {
            base.OnBeforeMissionBehaviorInitialize(mission);
            ElephantSiegeMountPatch.TryApplyPlayerPatch();
        }

        protected override void OnSubModuleLoad()
        {
            base.OnSubModuleLoad();

            try
            {
                string dir = System.IO.Path.GetDirectoryName(
                    Assembly.GetExecutingAssembly().Location);
                Log.Path = System.IO.Path.Combine(dir, "warelephants_patch.log");
                File.WriteAllText(
                    Log.Path,
                    "WarElephants patch log - " + DateTime.Now + Environment.NewLine);
            }
            catch (Exception)
            {
            }

            Log.Write("OnSubModuleLoad entered");

            if (!EnablePatches)
            {
                Log.Write("patches DISABLED (SubModule.EnablePatches = false) - doing nothing");
                return;
            }

            try
            {
                MethodInfo adjust = AccessTools.Method(
                    typeof(CharacterTableau), "AdjustCharacterForStanceIndex");
                MethodInfo updateMount = AccessTools.Method(
                    typeof(CharacterTableau), "UpdateMount");

                Log.Write("target AdjustCharacterForStanceIndex: "
                          + (adjust == null ? "NOT FOUND" : "found"));
                Log.Write("target UpdateMount: "
                          + (updateMount == null ? "NOT FOUND" : "found"));

                _harmony = new Harmony(HarmonyId);

                if (adjust != null)
                {
                    _harmony.Patch(adjust, prefix: new HarmonyMethod(
                        AccessTools.Method(typeof(Guards), "AdjustPrefix")));
                    Log.Write("patched AdjustCharacterForStanceIndex");
                }

                if (updateMount != null)
                {
                    _harmony.Patch(updateMount, prefix: new HarmonyMethod(
                        AccessTools.Method(typeof(Guards), "UpdateMountPrefix")));
                    Log.Write("patched UpdateMount");
                }

                // --- campaign map party icon ---------------------------------
                // The map crashes in the same native function via
                //   MBMapScene.TickVisuals -> MapScreen.TickVisuals
                // because the party icon builds the elephant's visuals. We cannot
                // skip TickVisuals (it draws the whole map), so instead we swap the
                // mount's visual id for a plain horse just for the map icon.
                Type mpv = AccessTools.TypeByName("SandBox.View.Map.Visuals.MobilePartyVisual");
                Log.Write("type MobilePartyVisual: " + (mpv == null ? "NOT FOUND" : "found"));
                if (mpv != null)
                {
                    MethodInfo getIds = AccessTools.Method(
                        mpv, "GetMountAndHarnessVisualIdsForPartyIcon");
                    Log.Write("target GetMountAndHarnessVisualIdsForPartyIcon: "
                              + (getIds == null ? "NOT FOUND" : "found"));
                    if (getIds != null)
                    {
                        _harmony.Patch(getIds, postfix: new HarmonyMethod(
                            AccessTools.Method(typeof(Guards), "MapIconMountPostfix")));
                        Log.Write("patched GetMountAndHarnessVisualIdsForPartyIcon");
                    }
                }

                Log.Write("patching complete");
            }
            catch (Exception ex)
            {
                Log.Write("PATCH FAILED: " + ex);
            }
        }
    }

    public static class Guards
    {
        /// <summary>Monster ids whose visuals crash the tableau's native stance call.</summary>
        private static readonly string[] BlockedMonsters = { "war_elephant" };

        private static readonly FieldInfo EquipmentField =
            AccessTools.Field(typeof(CharacterTableau), "_equipment");

        private static int _reported;

        private static bool IsBlocked(object instance)
        {
            try
            {
                if (EquipmentField == null || instance == null)
                {
                    return false;
                }

                Equipment equipment = EquipmentField.GetValue(instance) as Equipment;
                if (equipment == null)
                {
                    return false;
                }

                ItemObject mount = equipment[EquipmentIndex.Horse].Item;
                if (mount == null || !mount.HasHorseComponent)
                {
                    return false;
                }

                HorseComponent horse = mount.HorseComponent;
                if (horse == null || horse.Monster == null)
                {
                    return false;
                }

                string monsterId = horse.Monster.StringId;

                if (_reported < 12)
                {
                    _reported++;
                    Log.Write("tableau mount item=" + mount.StringId + " monster=" + monsterId);
                }

                for (int i = 0; i < BlockedMonsters.Length; i++)
                {
                    if (string.Equals(monsterId, BlockedMonsters[i], StringComparison.Ordinal))
                    {
                        return true;
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Write("IsBlocked threw: " + ex.Message);
            }

            return false;
        }

        /// <returns>false to skip the original method.</returns>
        public static bool AdjustPrefix(CharacterTableau __instance)
        {
            if (IsBlocked(__instance))
            {
                Log.Write("SKIPPED AdjustCharacterForStanceIndex (war_elephant)");
                return false;
            }
            return true;
        }

        /// <returns>false to skip the original method.</returns>
        public static bool UpdateMountPrefix(CharacterTableau __instance)
        {
            if (IsBlocked(__instance))
            {
                Log.Write("SKIPPED UpdateMount (war_elephant)");
                return false;
            }
            return true;
        }

        // ------------------------------------------------------------------
        // Campaign map party icon: show a plain horse instead of the elephant.
        // ------------------------------------------------------------------

        /// <summary>Visual id substituted on the campaign map.</summary>
        private const string MapSubstituteMount = "horse_brown";

        private static int _mapReported;

        /// <param name="__0">mount visual id (ref)</param>
        /// <param name="__1">harness visual id (ref)</param>
        public static void MapIconMountPostfix(ref string __0, ref string __1)
        {
            try
            {
                if (_mapReported < 20)
                {
                    _mapReported++;
                    Log.Write("map icon ids: mount='" + (__0 ?? "<null>")
                              + "' harness='" + (__1 ?? "<null>") + "'");
                }

                if (!string.IsNullOrEmpty(__0)
                    && __0.IndexOf("elephant", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    Log.Write("map icon: swapping '" + __0 + "' -> '" + MapSubstituteMount + "'");
                    __0 = MapSubstituteMount;
                    __1 = string.Empty;
                }
            }
            catch (Exception ex)
            {
                Log.Write("MapIconMountPostfix threw: " + ex.Message);
            }
        }
    }
}
