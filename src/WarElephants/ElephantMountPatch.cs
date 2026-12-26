using System;
using System.Reflection;
using HarmonyLib;
using TaleWorlds.MountAndBlade;
using TaleWorlds.MountAndBlade.View.MissionViews;

namespace WarElephants
{
    /// <summary>
    /// The player gets on and off a war elephant only while it kneels (2026-12-25). Two patches:
    ///
    ///   MissionMainAgentController.OnPreMissionTick, after it: the game has read the player's keys.
    ///       Whatever asked for a dismount (the dismount key, the mount key on his own mount, or the
    ///       brake-then-dismount the game does when the key is pressed while riding) shows as the
    ///       Dismount bit in EventControlFlags. For an elephant that may not be left yet the bit is
    ///       taken out again before the engine sees it.
    ///       The game's brake-then-dismount sets the bit every tick once the mount stands, so it is
    ///       switched off here too: the second press has to be a real one.
    ///   Agent.Mount, before it: the player using a riderless mount.
    ///
    /// Horses, camels and every AI rider are untouched. Being knocked off is not a dismount and still works.
    /// </summary>
    public static class ElephantMountPatch
    {
        private const string HarmonyId = "warelephants.mount";

        private static bool _applied;
        private static FieldInfo _autoDismount;
        private static int _errors;

        public static void Apply()
        {
            if (_applied)
            {
                return;
            }
            _applied = true;
            try
            {
                Harmony harmony = new Harmony(HarmonyId);
                _autoDismount = AccessTools.Field(typeof(MissionMainAgentController), "_autoDismountModeActive");
                MethodInfo tick = AccessTools.DeclaredMethod(typeof(MissionMainAgentController), "OnPreMissionTick");
                MethodInfo mount = AccessTools.DeclaredMethod(typeof(Agent), "Mount", new[] { typeof(Agent) });
                if (tick == null || mount == null || _autoDismount == null)
                {
                    Log.Write("mount patch: NOT FOUND (game update?) tick " + (tick != null) + " mount " + (mount != null)
                              + " field " + (_autoDismount != null) + " - elephants are mounted like horses");
                    return;
                }
                harmony.Patch(tick, postfix: new HarmonyMethod(
                    AccessTools.Method(typeof(ElephantMountPatch), "TickPostfix")));
                harmony.Patch(mount, prefix: new HarmonyMethod(
                    AccessTools.Method(typeof(ElephantMountPatch), "MountPrefix")));
                Log.Write("mount patch: applied, the player gets on and off kneeling elephants only");
            }
            catch (Exception ex)
            {
                Log.Write("mount patch FAILED: " + ex);
            }
        }

        public static void TickPostfix(MissionMainAgentController __instance)
        {
            try
            {
                Agent main = Agent.Main;
                Agent mount = main != null && main.IsActive() ? main.MountAgent : null;
                if (mount == null
                    || (main.EventControlFlags & Agent.EventControlFlag.Dismount) == Agent.EventControlFlag.None
                    || !ElephantKneelBehavior.IsOurElephant(mount))
                {
                    return;
                }
                _autoDismount.SetValue(__instance, false);
                if (!ElephantKneelBehavior.IsClimbing(main) && !ElephantKneelBehavior.MayDismount(main, mount))
                {
                    main.EventControlFlags &= ~Agent.EventControlFlag.Dismount;
                }
            }
            catch (Exception ex)
            {
                Failed("dismount", ex);
            }
        }

        public static bool MountPrefix(Agent __instance, Agent mountAgent)
        {
            try
            {
                if (mountAgent == null || !ReferenceEquals(__instance, Agent.Main) || __instance.MountAgent != null
                    || mountAgent.RiderAgent != null || !ElephantKneelBehavior.IsOurElephant(mountAgent)
                    || !__instance.CheckSkillForMounting(mountAgent))
                {
                    return true;
                }
                return ElephantKneelBehavior.MayMount(__instance, mountAgent);
            }
            catch (Exception ex)
            {
                Failed("mount", ex);
                return true;
            }
        }

        private static void Failed(string what, Exception ex)
        {
            if (_errors++ < 20)
            {
                Log.Write("mount patch (" + what + ") threw: " + ex.GetType().Name + ": " + ex.Message);
            }
        }
    }
}
