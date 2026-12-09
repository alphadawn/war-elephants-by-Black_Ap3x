using System;
using System.Reflection;
using HarmonyLib;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// A howdah crewman must not die glued to the howdah (2026-10-14).
    ///
    /// Crew are held aboard on the engine's side: SetForceAttachedEntity parents them to the
    /// invisible anchor and SetExcludedFromGravity makes them weightless. Nothing undid either when
    /// one of them was killed -- ElephantCrewBehavior only noticed on its next tick, and merely
    /// dropped him from its list -- so a man died in a state the game never produces by itself, and
    /// his corpse kept the engine's handle on an entity that Release would later destroy.
    ///
    /// This prefix on Agent.Die is the only hook early enough to put that right. Agent.Die is thin
    /// (register the death, Health = 0, fix up the blow's owner) and then calls the engine, and the
    /// engine's Die is where the testers' first two crashes landed. The death callbacks a mod would
    /// normally use (OnAgentRemoved, OnAgentDeleted) all run AFTER that native call, too late.
    ///
    /// It runs for every agent death in the mission, so the test is one HashSet lookup
    /// (ElephantCrewBehavior.IsCrew) and nothing else; a non-crew death costs that and returns.
    /// Applied with the mod's other early patches, from OnBeforeInitialModuleScreenSetAsRoot.
    /// </summary>
    public static class ElephantCrewDeathPatch
    {
        private const string HarmonyId = "warelephants.crewdeath";

        private static bool _applied;

        public static void Apply()
        {
            if (_applied)
            {
                return;
            }
            _applied = true;
            try
            {
                // public void Die(Blow b, KillInfo overrideKillInfo = KillInfo.Invalid)
                MethodInfo die = AccessTools.Method(typeof(Agent), "Die");
                if (die == null)
                {
                    Log.Write("crew death patch: Agent.Die NOT FOUND (game update?) - not patched");
                    return;
                }
                new Harmony(HarmonyId).Patch(die, prefix: new HarmonyMethod(
                    AccessTools.Method(typeof(ElephantCrewDeathPatch), "DiePrefix")));
                Log.Write("crew death patch: applied to Agent.Die");
            }
            catch (Exception ex)
            {
                Log.Write("crew death patch FAILED: " + ex);
            }
        }

        public static void DiePrefix(Agent __instance)
        {
            try
            {
                ElephantCrewBehavior.OnCrewmanDying(__instance);
            }
            catch (Exception ex)
            {
                Log.Write("crew death patch threw: " + ex.GetType().Name + ": " + ex.Message);
            }
        }
    }
}
