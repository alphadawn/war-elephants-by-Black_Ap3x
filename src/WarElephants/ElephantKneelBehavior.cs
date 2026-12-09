using System;
using TaleWorlds.Core;
using TaleWorlds.Library;
using TaleWorlds.InputSystem;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// Kneel / stand the war elephant on a key press.
    ///
    /// WHY THIS IS C# AND NOT XML. Bannerlord gives a mount no animation slot
    /// during mounting. monster_usage_mountings exists only in the HUMAN usage
    /// set, the horse and camel usage sets have no mounting table at all, and
    /// the only vanilla action types containing "kneel" are main-story human
    /// cutscene poses. So "the elephant kneels so you can climb on" cannot be
    /// expressed in the action system; it has to be triggered explicitly.
    ///
    /// This is NOT a Harmony patch. It is an ordinary MissionBehavior, so it
    /// cannot destabilise anything it is not touching. The old tableau/map
    /// patches stay disabled (SubModule.EnablePatches = false).
    ///
    /// The animations come from the XML like everything else:
    ///     act_elephant_kneel_down -> war_elephant_kneel_down
    ///     act_elephant_kneel_up   -> war_elephant_kneel_up
    /// both declared in ModuleData/action_types.xml and bound in as_elephant.
    ///
    /// THE KEY is the player's binding of ElephantHotKeys' "Kneel / stand elephant" (Options >
    /// Keys, default Y). It was a hard-coded X until 2026-11-30, the game's ToggleWeaponMode.
    /// A moving elephant ignores it: the kneel clip is not made to be played from a gait.
    /// </summary>
    public class ElephantKneelBehavior : MissionBehavior
    {
        /// <summary>Monster id of our elephant, as declared in monsters.xml.</summary>
        private const string ElephantMonsterId = "war_elephant";

        /// <summary>How far away a riderless elephant can be and still respond.</summary>
        private const float ReachMeters = 6f;

        /// <summary>Above this speed, m/s, the elephant counts as moving and the key is ignored.</summary>
        private const float StillSpeed = 0.5f;

        private ActionIndexCache _kneelDown;
        private ActionIndexCache _kneelUp;
        private bool _resolved;
        private bool _kneeling;
        private Agent _target;

        public override MissionBehaviorType BehaviorType
        {
            get { return MissionBehaviorType.Other; }
        }

        private void ResolveActions()
        {
            if (_resolved)
            {
                return;
            }
            _resolved = true;
            try
            {
                _kneelDown = ActionIndexCache.Create("act_elephant_kneel_down");
                _kneelUp = ActionIndexCache.Create("act_elephant_kneel_up");
                Log.Write("kneel actions resolved: down=" + _kneelDown.Index
                          + " up=" + _kneelUp.Index);
            }
            catch (Exception ex)
            {
                Log.Write("kneel actions FAILED to resolve: " + ex.Message);
            }
        }

        private static bool IsOurElephant(Agent a)
        {
            return a != null
                   && a.IsActive()
                   && a.Monster != null
                   && a.Monster.StringId == ElephantMonsterId;
        }

        /// <summary>
        /// The elephant the key should act on: the one being ridden, else the
        /// nearest riderless one within reach so it can be knelt to mount.
        /// </summary>
        private Agent FindElephant()
        {
            Agent player = Mission.MainAgent;
            if (player == null || !player.IsActive())
            {
                return null;
            }

            if (IsOurElephant(player.MountAgent))
            {
                return player.MountAgent;
            }

            Agent best = null;
            float bestSq = ReachMeters * ReachMeters;
            foreach (Agent a in Mission.Agents)
            {
                if (!IsOurElephant(a) || a.RiderAgent != null)
                {
                    continue;
                }
                float sq = a.Position.DistanceSquared(player.Position);
                if (sq < bestSq)
                {
                    bestSq = sq;
                    best = a;
                }
            }
            return best;
        }

        public override void OnMissionTick(float dt)
        {
            base.OnMissionTick(dt);

            InputKey key = ElephantHotKeys.KneelKey;
            if (key == InputKey.Invalid || !Input.IsKeyPressed(key))
            {
                return;                                 // unbound by the player, or not pressed
            }

            ResolveActions();

            Agent elephant = FindElephant();
            if (elephant == null)
            {
                Log.Write("kneel key pressed, no elephant in reach");
                return;
            }
            if (ElephantCombatBehavior.IsPanicking(elephant))
            {
                Log.Write("kneel key pressed, but " + elephant.Name + " is panicking");
                return;
            }
            float speed = elephant.Velocity.AsVec2.Length;
            if (speed > StillSpeed)
            {
                Log.Write("kneel key pressed, but " + elephant.Name + " is moving ("
                          + speed.ToString("0.0") + " m/s)");
                return;
            }

            // a different animal than last time starts from standing
            if (!ReferenceEquals(elephant, _target))
            {
                _target = elephant;
                _kneeling = false;
            }

            ActionIndexCache action = _kneeling ? _kneelUp : _kneelDown;
            if (action.Index == ActionIndexCache.act_none.Index)
            {
                Log.Write("kneel action is act_none; is it declared in action_types.xml "
                          + "and bound in as_elephant?");
                return;
            }

            // ignorePriority: the mount's own controller is setting a stand or
            // gait action every tick and would otherwise win
            elephant.SetActionChannel(0, ref action, true);
            _kneeling = !_kneeling;
            Log.Write((_kneeling ? "kneel DOWN" : "kneel UP") + " sent to "
                      + elephant.Name + " (action index " + action.Index + ")");
        }
    }
}
