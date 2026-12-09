using System;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using TaleWorlds.CampaignSystem;
using TaleWorlds.Core;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// Lets war elephants keep their mount in a siege assault, and ONLY elephants (the user,
    /// 2026-09-16): every other cavalry troop stays dismounted, as the game intends (the user's
    /// separate Siege Horses mod already handles that on its own, with its own menu toggle; this
    /// never touches it).
    ///
    /// Every siege spawn strips the mount before this: Mission.SpawnTroop always calls
    /// AgentBuildData.NoHorses(!spawnWithHorse), and spawnWithHorse is false whenever
    /// Mission.IsSiegeBattle (the same flag Mission.GetAgentTroopClass reads to dismount a
    /// troop's formation class -- ElephantFormationBehavior.TroopClass already mirrors that
    /// method, and was changed alongside this so an elephant rider gets formation 8, not the
    /// dismounted class, exactly when these patches keep him mounted).
    ///
    /// Two Harmony prefixes, both gated on Mission.Current.IsSiegeBattle and "is this character's
    /// mount a war_elephant" (ElephantFormationBehavior.RidesElephant, the same test the
    /// formation code uses):
    ///
    ///   AgentBuildData.NoHorses(bool noHorses)   every AI troop (and, if the game ever routes a
    ///       human player through the same builder, him too). Patched like a normal method: TWMB
    ///       is always loaded, so this goes on with the mod's other early patches.
    ///   SandBox.SandBoxHelpers+MissionHelper.SpawnPlayer(ref bool noHorses, bool civilianEquipment)
    ///       the player's own spawn, a separate method with its own bool -- Siege Horses patches
    ///       the very same method, for the very same reason. MissionHelper is a private nested
    ///       class, so it is found by reflection; SandBox.dll is not loaded at OnSubModuleLoad, so
    ///       this is applied lazily, from OnBeforeMissionBehaviorInitialize (SubModule.cs), once
    ///       SandBox.dll is guaranteed up -- the same timing Siege Horses uses.
    ///
    /// UNVERIFIED: whether a siege scene's navmesh, built for men on ladders and through
    /// breaches, carries an elephant anywhere past the open field outside the walls. Nothing here
    /// can fix that if it does not -- it only stops the game from taking the mount away before the
    /// question is even asked. Not tried in a real siege yet.
    /// </summary>
    public static class ElephantSiegeMountPatch
    {
        private const string HarmonyId = "warelephants.siegemount";

        private static bool _applied;
        private static bool _playerPatchApplied;
        private static int _logs;

        /// <summary>The AgentBuildData.NoHorses patch: apply with the mod's other early patches.</summary>
        public static void Apply()
        {
            if (_applied)
            {
                return;
            }
            _applied = true;
            try
            {
                MethodInfo noHorses = AccessTools.Method(typeof(AgentBuildData), "NoHorses");
                if (noHorses == null)
                {
                    Log.Write("siege mount patch: AgentBuildData.NoHorses NOT FOUND (game update?) - not patched");
                    return;
                }
                new Harmony(HarmonyId).Patch(noHorses, prefix: new HarmonyMethod(
                    AccessTools.Method(typeof(ElephantSiegeMountPatch), "NoHorsesPrefix")));
                Log.Write("siege mount patch: applied to AgentBuildData.NoHorses");
            }
            catch (Exception ex)
            {
                Log.Write("siege mount patch FAILED: " + ex);
            }
        }

        public static void NoHorsesPrefix(AgentBuildData __instance, ref bool noHorses)
        {
            try
            {
                if (!noHorses || __instance == null)
                {
                    return;
                }
                Mission mission = Mission.Current;
                if (mission == null || !mission.IsSiegeBattle)
                {
                    return;
                }
                BasicCharacterObject character = __instance.AgentCharacter;
                if (!ElephantFormationBehavior.RidesElephant(character))
                {
                    return;
                }
                noHorses = false;
                if (_logs++ < 20)
                {
                    Log.Write("siege mount: " + character.StringId + " keeps its elephant for the siege");
                }
            }
            catch (Exception ex)
            {
                if (_logs++ < 20)
                {
                    Log.Write("siege mount (NoHorses) threw: " + ex.GetType().Name + ": " + ex.Message);
                }
            }
        }

        /// <summary>
        /// The player's own spawn, once SandBox.dll is up. Call from
        /// SubModule.OnBeforeMissionBehaviorInitialize every time; it only actually patches once.
        /// </summary>
        internal static void TryApplyPlayerPatch()
        {
            if (_playerPatchApplied)
            {
                return;
            }
            _playerPatchApplied = true;
            try
            {
                Type type = AppDomain.CurrentDomain.GetAssemblies()
                    .SelectMany(a => { try { return a.GetTypes(); } catch (Exception) { return Type.EmptyTypes; } })
                    .FirstOrDefault(t =>
                    {
                        try { return t.FullName == "SandBox.SandBoxHelpers+MissionHelper"; }
                        catch (Exception) { return false; }
                    });
                if (type == null)
                {
                    Log.Write("siege mount patch: SandBox.SandBoxHelpers+MissionHelper not found - "
                              + "the player's own elephant is not covered (AI-ridden elephants still are)");
                    return;
                }
                MethodInfo[] methods;
                try
                {
                    methods = type.GetMethods(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
                }
                catch (Exception ex)
                {
                    Log.Write("siege mount patch: could not read MissionHelper's methods: " + ex.Message);
                    return;
                }
                HarmonyMethod prefix = new HarmonyMethod(
                    AccessTools.Method(typeof(ElephantSiegeMountPatch), "SpawnPlayerPrefix"));
                Harmony harmony = new Harmony(HarmonyId);
                int patched = 0;
                foreach (MethodInfo m in methods)
                {
                    if (m.Name != "SpawnPlayer")
                    {
                        continue;
                    }
                    try
                    {
                        harmony.Patch(m, prefix: prefix);
                        patched++;
                    }
                    catch (Exception ex)
                    {
                        Log.Write("siege mount patch: could not patch a SpawnPlayer overload: " + ex.Message);
                    }
                }
                Log.Write("siege mount patch: applied to " + patched + " SpawnPlayer overload(s)");
            }
            catch (Exception ex)
            {
                Log.Write("siege mount patch (player spawn) FAILED: " + ex);
            }
        }

        private static void SpawnPlayerPrefix(ref bool noHorses, bool civilianEquipment)
        {
            try
            {
                if (civilianEquipment || !noHorses)
                {
                    return;
                }
                Mission mission = Mission.Current;
                if (mission == null || !mission.IsSiegeBattle)
                {
                    return;
                }
                Hero hero = Hero.MainHero;
                ItemObject mount = hero != null ? hero.BattleEquipment[EquipmentIndex.Horse].Item : null;
                if (mount == null || !mount.HasHorseComponent || mount.HorseComponent.Monster == null
                    || !string.Equals(mount.HorseComponent.Monster.StringId, ElephantFormationBehavior.ElephantMonsterId,
                                      StringComparison.Ordinal))
                {
                    return;
                }
                noHorses = false;
                Log.Write("siege mount: the player keeps their elephant for the siege");
            }
            catch (Exception ex)
            {
                Log.Write("siege mount (SpawnPlayer) threw: " + ex.GetType().Name + ": " + ex.Message);
            }
        }
    }
}
