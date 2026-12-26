using System;
using System.Reflection;
using HarmonyLib;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The elephant takes no damage from its own hits.
    ///
    /// RBM (RBMCombat's Mission.RegisterBlow prefix) gives every mount that charges
    /// someone a share of the blow back: BaseMagnitude / 6 as blunt damage, sent to the
    /// mount with Agent.CreateBlowFromBlowAsReflection + Agent.RegisterBlow. Blows with no
    /// weapon get the same treatment at BaseMagnitude / 2 (our swipe and thrust land that
    /// way). An elephant hits so hard that its own share kills it on impact. The game's
    /// Mission.RegisterBlow reflects Blow.SelfInflictedDamage the same way.
    ///
    /// A reflected blow keeps its owner: Blow.OwnerId is still the attacker, the elephant
    /// itself (the game's charge and our Hit() both make the mount the owner). So the
    /// patch drops, in Agent.HandleBlow, any blow on a war_elephant whose owner is that
    /// same elephant. Falls are left alone. A blow from ANOTHER elephant carries the
    /// other elephant's index and lands as normal.
    ///
    /// HandleBlow, not Agent.RegisterBlow: RegisterBlow is a one-line wrapper the JIT can
    /// inline into its callers, which would bypass the patch. The blow is skipped whole
    /// rather than zeroed: RBM's HandleBlow postfix turns a 0-damage knockback or
    /// collision blow into a 1-damage hit reaction, and it leaves a blow that still
    /// carries its damage alone.
    ///
    /// THE PIKE COUNTER RIDES ON IT (2026-09-13). Every blow ANOTHER agent lands on an
    /// elephant is handed to ElephantCombatBehavior.OnElephantStruck first, which counts
    /// pike stabs and doubles one taken while charging. It has to be here: after
    /// HandleBlow the damage is already applied.
    ///
    /// WHEN IT IS APPLIED MATTERS. Applied in OnSubModuleLoad (2026-09-12) it worked,
    /// but every character in the inventory and party previews lost its pose (a rider
    /// lying on his side next to the elephant). Patching compiles HandleBlow on the
    /// spot, and compiling can run the static setup of the classes it touches.
    /// ActionIndexCache looks each named action (act_inventory_idle_start, which the
    /// previews play) up once, in its static setup; done before the game has loaded
    /// its actions, every one of them stays unresolved for the whole session. So the
    /// patch goes on in OnBeforeInitialModuleScreenSetAsRoot, after loading, when RBM
    /// patches the same method without trouble.
    /// </summary>
    public static class ElephantSelfDamagePatch
    {
        private const string ElephantMonsterId = "war_elephant";
        private const string HarmonyId = "warelephants.noselfdamage";

        private static bool _applied;
        private static int _skipped;

        public static void Apply()
        {
            if (_applied)
            {
                return;
            }
            _applied = true;
            // Safe to touch here, after loading: -1 would mean the actions were never resolved.
            Log.Write("self-damage patch: act_inventory_idle_start resolves to "
                      + ActionIndexCache.act_inventory_idle_start.Index);
            try
            {
                // private void HandleBlow(ref Blow b, in AttackCollisionData collisionData)
                MethodInfo handleBlow = AccessTools.Method(typeof(Agent), "HandleBlow");
                if (handleBlow == null)
                {
                    Log.Write("self-damage patch: Agent.HandleBlow NOT FOUND (game update?) - not patched");
                    return;
                }
                new Harmony(HarmonyId).Patch(handleBlow, prefix: new HarmonyMethod(
                    AccessTools.Method(typeof(ElephantSelfDamagePatch), "HandleBlowPrefix")));
                Log.Write("self-damage patch: applied to Agent.HandleBlow");
            }
            catch (Exception ex)
            {
                Log.Write("self-damage patch FAILED: " + ex);
            }
        }

        /// <returns>false to drop the blow: an elephant's own hit coming back to it.</returns>
        public static bool HandleBlowPrefix(Agent __instance, ref Blow b,
                                            ref AttackCollisionData collisionData)
        {
            try
            {
                if (__instance.Monster == null
                    || !string.Equals(__instance.Monster.StringId, ElephantMonsterId,
                                      StringComparison.Ordinal))
                {
                    return true;
                }
                if (ElephantCombatBehavior.IsDying(__instance))
                {
                    return false;                       // its rider has killed it: it is crashing
                }
                if (b.OwnerId != __instance.Index)
                {
                    // someone else's blow: the pike counter counts it, and doubles a
                    // stab taken while charging, before the damage is applied
                    ElephantCombatBehavior.OnElephantStruck(__instance, ref b);
                    // small hits, and any hit while it attacks, do not make it flinch
                    ElephantCombatBehavior.ApplyShrugOff(__instance, ref b);
                    return true;
                }
                if (collisionData.IsFallDamage)
                {
                    return true;
                }
                _skipped++;
                if (_skipped <= 20 || _skipped % 100 == 0)
                {
                    Log.Write("self-damage patch: dropped the elephant's own blow #" + _skipped
                              + " (" + b.InflictedDamage + " damage, "
                              + (collisionData.IsHorseCharge ? "charge" : "no weapon") + ")");
                }
                return false;
            }
            catch (Exception ex)
            {
                Log.Write("self-damage patch threw: " + ex.Message);
                return true;
            }
        }
    }
}
