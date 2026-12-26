using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.Engine;
using TaleWorlds.InputSystem;
using TaleWorlds.Library;
using TaleWorlds.Localization;
using TaleWorlds.MountAndBlade;
using TaleWorlds.MountAndBlade.View.MissionViews;

namespace WarElephants
{
    /// <summary>
    /// Charge momentum, the pike counter and panic, designed with the user on 2026-09-13.
    /// The rules and the reasons for each number are in ELEPHANT_HANDOFF.md, "Charge
    /// momentum, the pike counter and panic".
    ///
    /// MOMENTUM. Every elephant carries a momentum from 1 down to 0. TickCharge scales each
    /// victim's damage by it and uses some up per victim, and the elephant's top speed
    /// follows it. It refills when the elephant drops below charge speed.
    ///
    /// PIKES. ElephantSelfDamagePatch's prefix on Agent.HandleBlow hands every blow another
    /// agent lands on an elephant to OnElephantStruck BEFORE the damage is applied, so a
    /// pike stab taken while charging can be doubled there, and every stab is counted.
    ///
    /// PANIC STEERING. Everything is moved by the engine's own scripted movement
    /// (SetScriptedPosition, GoToPosition | NoAttack | NeverSlowDown, re-issued every second):
    ///   an AI rider   on the rider; he steers the elephant there himself.
    ///   the player    his agent is handed to the AI for the panic (Agent.Controller =
    ///                 AgentControllerType.AI, TakeOverPlayer) and then scripted like any AI
    ///                 rider; MissionMainAgentController.IsDisabled on top, so his keys are
    ///                 dead in the view layer too. GiveBackPlayer undoes it on every way out.
    ///                 Writing his movement input instead was the first design and did not
    ///                 work: see TakeOverPlayer for the log that killed it. SteerByInput is
    ///                 kept only as the fallback for when the AI will not take his agent.
    ///   no rider      on the elephant itself. Proven in game: a riderless elephant does
    ///                 follow a scripted position (132 -> 77 -> 29 -> 12 deg, up to 5.8 m/s).
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        // ---- charge momentum -------------------------------------------------
        private const int PersonDamageCap = 100;
        private const int MountDamageCap = 150;

        /// <summary>
        /// The first people or horses a charge meets take it at full strength; the momentum only
        /// starts to fall after them (user, 2026-09-13).
        /// </summary>
        private const int FullStrengthVictims = 3;

        /// <summary>
        /// Share of the momentum each victim after those uses up, felt by that victim itself.
        /// Buffed 2026-09-13 after the first tests (the fall-off was too steep): person 0.25 ->
        /// 0.20, horse or camel 0.40 -> 0.32. Against infantry: 100, 100, 100, 80, 64, 51, 41,
        /// 33, 26, 21, then throws only. Another elephant is hit at the momentum there is and
        /// then takes 0.70 of it, so a head-on crash still stops both.
        /// </summary>
        private const float PersonMomentumCost = 0.20f;
        private const float MountMomentumCost = 0.32f;
        private const float ElephantMomentumCost = 0.70f;

        /// <summary>
        /// Below this the charge has run out: victims are still thrown, for 1 damage. Not 0:
        /// Agent.HandleBlow returns before HandleBlowAux, which does the knockdown, when the
        /// damage is 0 or less.
        /// </summary>
        private const float MomentumFloor = 0.20f;

        /// <summary>Top-speed multiplier with no momentum left; it rises with the momentum.</summary>
        private const float SlowAtNoMomentum = 0.40f;
        private const float SlowRecoveryPerSecond = 0.25f;

        // ---- pikes -----------------------------------------------------------
        private const float StabWindowSeconds = 10f;
        private const int StabsToBreakCharge = 3;
        private const int StabsToPanic = 4;          // was 6; the user, 2026-09-15
        private const float ChargingStabMultiplier = 2f;

        /// <summary>Top-speed multiplier when pikes break a charge.</summary>
        private const float BrokenChargeSpeed = 0.25f;

        // ---- panic -----------------------------------------------------------
        // 120 / 40 since 2026-09-18 (the user, after the first working panic: "increase the
        // panic time a bit"); it was 90 / 25.
        private const float PanicMaxSeconds = 120f;
        private const float PanicMinSeconds = 40f;
        private const float PanicSkillForMinimum = 300f;
        private const float PanicLegSeconds = 10f;

        /// <summary>
        /// The least time between two legs of one panic. A leg costs a full scan of the mission's
        /// agents and a fresh engine path request, and the "about to leave the battle area" test in
        /// TickPanic is true every tick for an elephant standing at the edge, so without this it ran
        /// every frame per elephant. See TickPanic.
        /// </summary>
        private const float MinSecondsBetweenLegs = 1.5f;
        private const float PanicLegDistance = 80f;

        /// <summary>Within this many radians (5 deg) of the leg's heading the player's elephant runs straight.</summary>
        private const float PanicOnCourse = 0.09f;

        /// <summary>Over this last share of a panic the elephant slows to PanicCalmedSpeed.</summary>
        private const float PanicCalmingShare = 0.25f;
        private const float PanicCalmedSpeed = 0.45f;

        /// <summary>Top-speed multiplier of a riderless elephant after its panic.</summary>
        private const float CalmRiderlessSpeed = 0.20f;

        /// <summary>
        /// CombatHotKeyCategory game key 15: MissionMainAgentController dismounts with it
        /// when mounted (and crouches with it on foot).
        /// </summary>
        private const int DismountGameKey = 15;

        private sealed class ElephantState
        {
            public Agent Elephant;
            public Agent LastRider;             // the rider as of this tick: his death panics it
            public Team LastTeam;               // the side it last carried a rider for

            public float Momentum = 1f;
            public int FreeHits = FullStrengthVictims;  // victims left at full strength
            public float Slow = 1f;             // top-speed multiplier from charge impacts
            public bool SpeedLimited;           // a speed limit of ours is on the agent

            public float WindowStart = -1000f;
            public int Stabs;
            public bool ChargeBroken;           // pikes broke a charge in this window
            public Vec2 LastStabFrom;

            public bool Panicking;
            public float PanicStart;
            public float PanicEnd;
            public int Legs;
            public float LegEnd;
            public Vec2 LegDirection;
            public Vec2 LegTarget;
            public Agent ScriptedMover;         // who has our scripted position
            public float NextScriptedOrder;
            public bool PlayerSteering;         // we disabled the player's controller
            public Agent PlayerUnderAi;         // the player's agent, handed to the AI for the panic
            public float NextLegAt;             // no new leg before this: see MinSecondsBetweenLegs
            public float StillSince;            // when the elephant last had speed, for the fallback
            public bool MountFallback;          // we are driving the elephant itself as well
            public float NextMountOrder;        // the elephant's own scripted position, once a second
            public string Turning = "";         // the turn flag written last, for the log (fallback only)
            public float NextProgressLog;
            public Agent Jumper;                // the player, jumping off
            public float JumpCheckAt;

            public bool Calmed;                 // riderless after a panic, until mounted

            public bool Charging;               // above charge speed: its start trumpets
        }

        // by elephant Agent.Index
        private readonly Dictionary<int, ElephantState> _states = new Dictionary<int, ElephantState>();
        private readonly List<int> _gone = new List<int>();
        private int _weaponHitsLogged;
        private bool _noControllerLogged;
        private float _nextJumpHint;

        /// <summary>
        /// The running mission's instance, for the pike check in ElephantSelfDamagePatch. Set
        /// in the constructor: a behaviour added in OnMissionBehaviorInitialize never gets
        /// OnBehaviorInitialize.
        /// </summary>
        internal static ElephantCombatBehavior Current;

        public ElephantCombatBehavior()
        {
            Current = this;
        }

        /// <summary>Is this elephant panicking? The kneel key leaves a panicking elephant alone.</summary>
        internal static bool IsPanicking(Agent elephant)
        {
            ElephantCombatBehavior c = Current;
            ElephantState s;
            return c != null && elephant != null
                   && c._states.TryGetValue(elephant.Index, out s)
                   && ReferenceEquals(s.Elephant, elephant) && s.Panicking;
        }

        private ElephantState State(Agent elephant)
        {
            ElephantState s;
            if (!_states.TryGetValue(elephant.Index, out s) || !ReferenceEquals(s.Elephant, elephant))
            {
                s = new ElephantState();
                s.Elephant = elephant;
                _states[elephant.Index] = s;
            }
            return s;
        }

        private static float ForwardSpeed(Agent a)
        {
            return a.Velocity.AsVec2.DotProduct(Forward(a));
        }

        private static float MomentumCost(Agent victim)
        {
            if (!victim.IsMount)
            {
                return PersonMomentumCost;
            }
            return IsOurElephant(victim) ? ElephantMomentumCost : MountMomentumCost;
        }

        // ---------------------------------------------------------------------
        // every tick, every elephant

        private void TickState(Agent elephant, float now, float dt)
        {
            ElephantState s = State(elephant);
            Agent rider = elephant.RiderAgent;
            s.LastRider = rider;
            if (rider != null && rider.Team != null)
            {
                s.LastTeam = rider.Team;
            }

            // circle charging: a fresh charge starts with full momentum
            if (!s.Panicking && ForwardSpeed(elephant) < ChargeMinSpeed)
            {
                s.Momentum = 1f;
                s.FreeHits = FullStrengthVictims;
            }
            s.Slow = Math.Min(1f, s.Slow + SlowRecoveryPerSecond * dt);

            // a charge starting trumpets (half a metre per second of hysteresis)
            float speed = ForwardSpeed(elephant);
            if (!s.Charging && speed >= ChargeMinSpeed)
            {
                s.Charging = true;
                PlayTrumpet(elephant, false, "charge");
            }
            else if (s.Charging && speed < ChargeMinSpeed - 0.5f)
            {
                s.Charging = false;
            }

            if (s.Panicking)
            {
                TickPanic(elephant, s, now);
            }
            else if (s.Calmed && rider != null)
            {
                s.Calmed = false;
                Log.Write("calm: " + elephant.Name + " was mounted by " + rider.Name);
            }
            ApplySpeedLimit(elephant, s, now);
        }

        private void ApplySpeedLimit(Agent elephant, ElephantState s, float now)
        {
            float limit = s.Slow;
            if (IsDying(elephant))
            {
                limit = CrashSlide(elephant);
            }
            else if (s.Panicking)
            {
                float calmingFrom = s.PanicEnd - (s.PanicEnd - s.PanicStart) * PanicCalmingShare;
                if (now > calmingFrom)
                {
                    float t = MBMath.ClampFloat((now - calmingFrom) / Math.Max(0.01f, s.PanicEnd - calmingFrom), 0f, 1f);
                    limit = Math.Min(limit, 1f - (1f - PanicCalmedSpeed) * t);
                }
            }
            else if (s.Calmed)
            {
                limit = Math.Min(limit, CalmRiderlessSpeed);
            }

            if (limit < 0.999f)
            {
                elephant.SetMaximumSpeedLimit(limit, true);
                s.SpeedLimited = true;
            }
            else if (s.SpeedLimited)
            {
                elephant.SetMaximumSpeedLimit(-1f, false);
                s.SpeedLimited = false;
            }
        }

        /// <summary>Drops the state of elephants that are gone, handing back anything we held.</summary>
        private void ForgetGoneElephants()
        {
            _gone.Clear();
            foreach (KeyValuePair<int, ElephantState> kv in _states)
            {
                if (!IsOurElephant(kv.Value.Elephant))
                {
                    _gone.Add(kv.Key);
                }
            }
            foreach (int key in _gone)
            {
                ElephantState s = _states[key];
                StopSteps(key);                         // a dead elephant makes no footsteps
                GiveBackPlayer(s, "its elephant is gone");
                if (s.PlayerSteering)
                {
                    SetPlayerControl(true, s);
                }
                ReleaseScripted(s);
                if (s.Panicking)
                {
                    Log.Write("panic over: " + s.Elephant.Name + " is down");
                }
                _states.Remove(key);
            }
        }

        public override void OnRemoveBehavior()
        {
            _holds.Clear();
            _flights.Clear();
            _stabs.Clear();
            _wounds.Clear();
            ForgetGore();
            try
            {
                ReleaseAllSounds();
                foreach (ElephantState s in _states.Values)
                {
                    GiveBackPlayer(s, "the mission is ending");
                    if (s.PlayerSteering)
                    {
                        SetPlayerControl(true, s);
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Write("combat cleanup failed: " + ex.Message);
            }
            if (ReferenceEquals(Current, this))
            {
                Current = null;
            }
            base.OnRemoveBehavior();
        }

        // ---------------------------------------------------------------------
        // pikes

        /// <summary>
        /// Called from ElephantSelfDamagePatch for every blow another agent lands on a war
        /// elephant, before Agent.HandleBlow applies it.
        /// </summary>
        internal static void OnElephantStruck(Agent elephant, ref Blow b)
        {
            ElephantCombatBehavior c = Current;
            if (c == null || c.Mission == null || !ReferenceEquals(c.Mission, Mission.Current))
            {
                return;
            }
            try
            {
                c.CheckPikeStab(elephant, ref b);
            }
            catch (Exception ex)
            {
                Log.Write("pike check failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private void CheckPikeStab(Agent elephant, ref Blow b)
        {
            if (b.IsMissile || b.OwnerId < 0 || !b.WeaponRecord.HasWeapon())
            {
                return;
            }
            Agent attacker = Mission.FindAgentWithIndex(b.OwnerId);
            if (attacker == null || ReferenceEquals(attacker, elephant))
            {
                return;
            }
            int slot = b.WeaponRecord.AffectorWeaponSlotOrMissileIndex;
            if (slot < 0 || slot > (int)EquipmentIndex.ExtraWeaponSlot)
            {
                return;
            }
            MissionWeapon weapon = attacker.Equipment[(EquipmentIndex)slot];
            if (weapon.IsEmpty || weapon.Item == null)
            {
                return;
            }
            bool pike = IsPike(weapon.Item);
            if (_weaponHitsLogged < 15)
            {
                _weaponHitsLogged++;
                WeaponComponentData u = weapon.CurrentUsageItem;
                Log.Write("elephant hit by " + attacker.Name + " with " + weapon.Item.StringId
                          + " (" + (u != null ? u.WeaponDescriptionId + ", usage " + u.ItemUsage : "no usage")
                          + ") -> " + (pike ? "PIKE" : "not a pike"));
            }
            if (!pike)
            {
                return;
            }

            float now = Mission.CurrentTime;
            ElephantState s = State(elephant);
            bool charging = ForwardSpeed(elephant) >= ChargeMinSpeed;
            int before = b.InflictedDamage;
            if (charging && b.InflictedDamage > 0)
            {
                b.InflictedDamage = (int)Math.Round(b.InflictedDamage * ChargingStabMultiplier);
            }
            if (s.Panicking)
            {
                // not counted: stabs during a panic neither extend it nor start the next one
                Log.Write("pike: " + attacker.Name + " stabbed the panicking " + elephant.Name
                          + " (not counted), damage " + before
                          + (charging ? " x2 = " + b.InflictedDamage : "")
                          + ", health " + elephant.Health.ToString("0"));
                return;
            }
            if (now - s.WindowStart > StabWindowSeconds)
            {
                s.WindowStart = now;                    // this stab opens a new window
                s.Stabs = 0;
                s.ChargeBroken = false;
            }
            s.Stabs++;
            s.LastStabFrom = attacker.Position.AsVec2;
            Log.Write("pike: " + attacker.Name + " stabbed " + elephant.Name + ", stab " + s.Stabs
                      + " in " + (now - s.WindowStart).ToString("0.0") + " s, damage " + before
                      + (charging ? " x2 = " + b.InflictedDamage + " (charging)" : "")
                      + ", health " + elephant.Health.ToString("0"));

            if (charging && s.Stabs >= StabsToBreakCharge && !s.ChargeBroken && !s.Panicking)
            {
                s.ChargeBroken = true;
                s.Momentum = 0f;
                s.FreeHits = 0;
                s.Slow = Math.Min(s.Slow, BrokenChargeSpeed);
                Log.Write("pike: " + elephant.Name + "'s charge is BROKEN (" + s.Stabs + " stabs)");
            }
            if (s.Stabs >= StabsToPanic && !s.Panicking)
            {
                StartPanic(elephant, s, s.Stabs + " pike stabs in " + (now - s.WindowStart).ToString("0.0") + " s",
                           s.LastStabFrom, false);
            }
        }

        /// <summary>
        /// A pike is any weapon with the game's pike usage: description TwoHandedPolearm_Pike
        /// (native) or cla_TwoHandedPolearm_Pike (Eagle Rising), item usage polearm_pike. There
        /// is no pike WeaponClass. Every usage of the item counts, so a pike held in its
        /// bracing usage is still a pike. Ends-with, not contains: "spiked" contains "pike".
        /// </summary>
        private static bool IsPike(ItemObject item)
        {
            MBReadOnlyList<WeaponComponentData> weapons = item.Weapons;
            if (weapons == null)
            {
                return false;
            }
            foreach (WeaponComponentData w in weapons)
            {
                if (w != null && (IsPikeName(w.WeaponDescriptionId) || IsPikeName(w.ItemUsage)))
                {
                    return true;
                }
            }
            return false;
        }

        private static bool IsPikeName(string s)
        {
            return s != null
                   && (s.EndsWith("_pike", StringComparison.OrdinalIgnoreCase)
                       || string.Equals(s, "pike", StringComparison.OrdinalIgnoreCase));
        }

        // ---------------------------------------------------------------------
        // rider killed

        public override void OnAgentRemoved(Agent affectedAgent, Agent affectorAgent,
                                            AgentState agentState, KillingBlow blow)
        {
            base.OnAgentRemoved(affectedAgent, affectorAgent, agentState, blow);
            try
            {
                if (affectedAgent != null)
                {
                    WoundedLeaves(affectedAgent);
                    CountForTusks(affectedAgent, affectorAgent, agentState, blow);
                }
                // an elephant dying: its death call (IsOurElephant needs it active, it is not)
                if (affectedAgent != null && agentState == AgentState.Killed && affectedAgent.Monster != null
                    && string.Equals(affectedAgent.Monster.StringId, ElephantMonsterId, StringComparison.Ordinal))
                {
                    if (!IsDying(affectedAgent))        // else it was heard as its legs gave way
                    {
                        PlayDeathSound(affectedAgent);
                    }
                    WatchCorpse(affectedAgent);
                }
                if (affectedAgent == null
                    || (agentState != AgentState.Killed && agentState != AgentState.Unconscious))
                {
                    return;
                }
                foreach (ElephantState s in _states.Values)
                {
                    // LastRider is refreshed every tick, so a rider who dismounted and died
                    // later does not count; one knocked off by the killing blow does
                    if (!ReferenceEquals(s.LastRider, affectedAgent) || !IsOurElephant(s.Elephant))
                    {
                        continue;
                    }
                    s.LastRider = null;
                    if (s.Panicking)
                    {
                        Log.Write("panic: " + s.Elephant.Name + "'s rider died during the panic");
                        continue;
                    }
                    Vec2 from = affectorAgent != null ? affectorAgent.Position.AsVec2
                                                      : s.Elephant.Position.AsVec2;
                    StartPanic(s.Elephant, s, "its rider " + affectedAgent.Name + " was "
                               + (agentState == AgentState.Killed ? "killed" : "knocked out"), from, true);
                }
            }
            catch (Exception ex)
            {
                Log.Write("rider death check failed: " + ex.Message);
            }
        }

        // ---------------------------------------------------------------------
        // panic

        private void StartPanic(Agent elephant, ElephantState s, string why, Vec2 fleeFrom, bool riderless)
        {
            if (!IsFight(Mission))
            {
                return;
            }
            float now = Mission.CurrentTime;
            Agent rider = riderless ? null : elephant.RiderAgent;
            float seconds = PanicMaxSeconds;
            string who = "no rider";
            if (rider != null && rider.IsActive() && rider.Character != null)
            {
                int skill = rider.Character.GetSkillValue(DefaultSkills.Riding);
                seconds = PanicMaxSeconds - (PanicMaxSeconds - PanicMinSeconds)
                          * MBMath.ClampFloat(skill / PanicSkillForMinimum, 0f, 1f);
                who = rider.Name + ", riding " + skill;
            }
            s.Panicking = true;
            s.Calmed = false;
            s.PanicStart = now;
            s.PanicEnd = now + seconds;
            s.Legs = 0;
            s.Stabs = 0;                                // stabs during a panic do not extend it
            s.WindowStart = -1000f;
            s.ChargeBroken = false;
            s.Jumper = null;
            s.NextProgressLog = now + 2f;
            Log.Write("PANIC: " + elephant.Name + ": " + why + ". For " + seconds.ToString("0")
                      + " s (" + who + ")");
            if (rider != null && ReferenceEquals(rider, Mission.MainAgent) && rider.IsPlayerControlled
                && !IsBeingStabbed(elephant))
            {
                TellPlayer("Your elephant panics! You have lost control of it. "
                           + (CanStab(rider) ? "Hold " + StabKeyName() + " to stab it to death."
                                             : "Press " + DismountKeyName() + " to jump off."), true);
            }
            PlayHitScream(elephant, "panic");           // it screams, then trumpets
            PlayTrumpet(elephant, true, "panic");
            NewLeg(elephant, s, now, elephant.Position.AsVec2 - fleeFrom);
        }

        /// <summary>
        /// Where a panicking elephant runs: to its own side, for comfort, and away from the enemy
        /// (the user, 2026-09-18: "as if it got scared and wants comfort"). It tramples whoever is
        /// in the way, friend or foe -- the charge rules are unchanged, and that is the point.
        ///
        /// Before this, only the first leg had a heading (away from what hurt it) and every leg
        /// after it was a random direction, which is what the user saw: "it runs a bit off then
        /// starts running in circles".
        /// </summary>
        private const float ComfortFriendRadius = 150f;   // friends this near count as its side
        private const float ComfortEnemyRadius = 50f;     // enemies this near are what it flees
        private const float ComfortReached = 15f;         // among them already: stop pulling, run on
        private const float ComfortFriendWeight = 1.0f;
        private const float ComfortEnemyWeight = 0.6f;
        private const float ComfortHurtWeight = 0.8f;

        /// <summary>Headings tried, in order, when the wanted one would leave the battle field.</summary>
        private static readonly float[] ComfortTries = { 0f, 0.44f, -0.44f, 0.87f, -0.87f, 1.31f, -1.31f };

        /// <summary>
        /// Its own side's centre (comfort) and the enemies near it (what it runs from), as unit
        /// vectors from the elephant, or zero when there is nobody to count. Its own rider and
        /// anyone riding in a howdah are not comfort. Once a leg, not once a tick.
        /// </summary>
        private void Comfort(Agent elephant, out Vec2 toFriends, out Vec2 fromEnemies)
        {
            toFriends = Vec2.Zero;
            fromEnemies = Vec2.Zero;
            Team side = SideOf(elephant);
            Vec2 pos = elephant.Position.AsVec2;
            Vec2 friendSum = Vec2.Zero;
            Vec2 enemySum = Vec2.Zero;
            int friends = 0;
            int enemies = 0;
            foreach (Agent a in Mission.Agents)
            {
                if (a == null || !a.IsActive() || !a.IsHuman || a.Team == null
                    || ReferenceEquals(a, elephant.RiderAgent))
                {
                    continue;
                }
                Vec2 p = a.Position.AsVec2;
                float distance = (p - pos).Length;
                if (side != null && (ReferenceEquals(a.Team, side) || a.Team.IsFriendOf(side)))
                {
                    if (distance <= ComfortFriendRadius && !ElephantCrewBehavior.IsCrew(a))
                    {
                        friendSum += p;
                        friends++;
                    }
                }
                else if (distance <= ComfortEnemyRadius)
                {
                    enemySum += p;
                    enemies++;
                }
            }
            if (friends > 0)
            {
                Vec2 toCentre = friendSum * (1f / friends) - pos;
                if (toCentre.Length > ComfortReached)
                {
                    toFriends = toCentre.Normalized();
                }
            }
            if (enemies > 0)
            {
                Vec2 away = pos - enemySum * (1f / enemies);
                if (away.LengthSquared > 0.01f)
                {
                    fromEnemies = away.Normalized();
                }
            }
        }

        private static Vec2 Rotate(Vec2 v, float radians)
        {
            float c = (float)Math.Cos(radians);
            float s = (float)Math.Sin(radians);
            return new Vec2(v.x * c - v.y * s, v.x * s + v.y * c);
        }

        private void NewLeg(Agent elephant, ElephantState s, float now, Vec2 preferred)
        {
            Vec2 pos = elephant.Position.AsVec2;
            Vec2 dir = Vec2.Zero;
            string how = "random";

            Vec2 toFriends, fromEnemies;
            Comfort(elephant, out toFriends, out fromEnemies);
            Vec2 want = toFriends * ComfortFriendWeight + fromEnemies * ComfortEnemyWeight;
            if (preferred.LengthSquared > 0.25f)
            {
                want += preferred.Normalized() * ComfortHurtWeight;      // and away from what hurt it
            }
            if (want.LengthSquared > 0.01f)
            {
                Vec2 wanted = want.Normalized();
                bool toSide = toFriends.LengthSquared > 0.01f;
                bool fromFoe = fromEnemies.LengthSquared > 0.01f;
                string what = toSide && fromFoe ? "to its own side, away from the enemy"
                            : toSide ? "to its own side"
                            : fromFoe ? "away from the enemy"
                            : "away from what hurt it";
                for (int i = 0; i < ComfortTries.Length && dir.LengthSquared < 0.5f; i++)
                {
                    Vec2 candidate = Rotate(wanted, ComfortTries[i]);
                    if (Inside(pos + candidate * PanicLegDistance))
                    {
                        dir = candidate;
                        how = i == 0 ? what : what + " (bent " + Degrees(Math.Abs(ComfortTries[i]))
                                              + " deg to stay in the field)";
                    }
                }
            }
            else
            {
                // already among its own, with no enemy near: run straight on instead of
                // picking a new random heading, which is what made it circle
                Vec2 ahead = Forward(elephant);
                if (ahead.LengthSquared > 0.5f && Inside(pos + ahead * PanicLegDistance))
                {
                    dir = ahead;
                    how = "straight on (it is already among its own)";
                }
            }

            for (int i = 0; i < 12 && dir.LengthSquared < 0.5f; i++)
            {
                float a = MBRandom.RandomFloat * 6.2831853f;
                Vec2 d = new Vec2((float)Math.Cos(a), (float)Math.Sin(a));
                if (Inside(pos + d * PanicLegDistance))
                {
                    dir = d;
                }
            }
            if (dir.LengthSquared < 0.5f)
            {
                Vec2 toMiddle = BattleMiddle(pos) - pos;
                Vec2 f = Forward(elephant);
                dir = toMiddle.LengthSquared > 1f ? toMiddle.Normalized() : new Vec2(-f.x, -f.y);
                how = "toward the middle of the battle";
            }
            s.LegDirection = dir;
            s.LegTarget = pos + dir * PanicLegDistance;
            s.LegEnd = now + PanicLegSeconds;
            s.NextLegAt = now + MinSecondsBetweenLegs;  // never once a tick; see TickPanic
            s.StillSince = now;                         // a fresh leg: give his AI its chance again
            s.Legs++;
            s.Momentum = 1f;                            // every leg is a fresh run
            s.FreeHits = FullStrengthVictims;
            s.NextScriptedOrder = 0f;
            Log.Write("panic leg " + s.Legs + " for " + elephant.Name + ": " + how + ", "
                      + Degrees(Math.Abs(SignedAngle(Forward(elephant), dir))) + " deg to turn");
        }

        private void TickPanic(Agent elephant, ElephantState s, float now)
        {
            bool dying = IsDying(elephant);
            if (now >= s.PanicEnd && !dying)
            {
                EndPanic(elephant, s, "calmed down after " + (now - s.PanicStart).ToString("0") + " s");
                return;
            }
            // A NEW LEG IS RATE-LIMITED (2026-10-14). The second test is true every tick for an
            // elephant standing at the edge of the battle area, and a new leg is not cheap: it
            // scans every agent in the mission (Comfort), makes up to 19 native boundary checks,
            // and zeroes NextScriptedOrder, which is the very throttle that holds engine
            // pathfinding requests to one a second. So a few elephants pinned at the boundary
            // asked the engine to re-plan a path to an unreachable point EVERY FRAME, each after
            // a full agent scan. A tester saw the result: "infinite freeze mid battle", three
            // times in five battles, always while he was dead and his side was losing, which is
            // exactly when many riders die and leave many elephants panicking riderless for
            // 120 s and running to the map edge.
            if ((now >= s.LegEnd || !Inside(elephant.Position.AsVec2 + Forward(elephant) * 12f))
                && now >= s.NextLegAt && !dying)        // a crashing one runs straight on
            {
                NewLeg(elephant, s, now, Vec2.Zero);
            }

            Agent rider = elephant.RiderAgent;
            // NOT IsPlayerControlled: once TakeOverPlayer has handed him to the AI it is false,
            // and he would fall into the AI branch below, which hands his controller back.
            bool playerRides = rider != null && rider.IsActive() && ReferenceEquals(rider, Mission.MainAgent);
            string how;
            if (playerRides && s.Jumper == null)
            {
                SetPlayerControl(false, s);
                if (DismountPressed() && !dying)
                {
                    if (CanStab(rider))
                    {
                        // no jumping off a running elephant (the user, 2026-12-25): it is killed instead
                        if (now >= _nextJumpHint)
                        {
                            _nextJumpHint = now + 3f;
                            TellPlayer("You cannot get off while it panics. Hold " + StabKeyName()
                                       + " to stab it to death.", true);
                        }
                    }
                    else
                    {
                        JumpOff(elephant, rider, s, now);
                        GiveBackPlayer(s, "the player jumped off");
                        SetPlayerControl(true, s);      // his keys back the same tick he lands
                        return;
                    }
                }
                if (TakeOverPlayer(rider, s))
                {
                    ScriptedMove(rider, s, now);
                    how = "scripted movement of the player, under the AI";
                    // If his AI does not actually move the elephant, drive the ELEPHANT as well.
                    // A scripted position moves an elephant with nobody on it -- proven in the same
                    // 2026-09-17 log, the moment the player came off -- so this always has one
                    // mechanism left that is known to work on this animal.
                    if (Math.Abs(ForwardSpeed(elephant)) > StillSpeed)
                    {
                        s.StillSince = now;
                        s.MountFallback = false;
                    }
                    else if (now - s.StillSince > MountFallbackAfter)
                    {
                        if (!s.MountFallback)
                        {
                            s.MountFallback = true;
                            Log.Write("panic: the player's AI has not moved " + elephant.Name + " for "
                                      + MountFallbackAfter.ToString("0.0")
                                      + " s; driving the elephant itself as well");
                        }
                        ScriptedMoveMount(elephant, s, now);
                        how = "scripted movement of the elephant itself (the player's AI did not move it)";
                    }
                }
                else
                {
                    ReleaseScripted(s);
                    SteerByInput(elephant, rider, s, now);
                    how = "the player's keys (the AI would not take him)";
                }
            }
            else if (playerRides)
            {
                how = "nobody (the player is jumping off)";
            }
            else
            {
                // the player is off, dead, or it was never his elephant
                GiveBackPlayer(s, "the player is off the elephant");
                if (s.PlayerSteering)
                {
                    SetPlayerControl(true, s);
                }
                Agent mover = rider != null && rider.IsActive() ? rider : elephant;
                ScriptedMove(mover, s, now);
                how = ReferenceEquals(mover, elephant)
                    ? "scripted movement of the riderless elephant"
                    : "scripted movement of its AI rider " + mover.Name;
            }

            if (s.Jumper != null && now >= s.JumpCheckAt)
            {
                if (s.Jumper.IsActive() && ReferenceEquals(s.Jumper.MountAgent, elephant))
                {
                    Log.Write("panic: the blow did not throw the player off; sending the game's Dismount");
                    s.Jumper.EventControlFlags |= Agent.EventControlFlag.Dismount;
                }
                s.Jumper = null;
            }

            if (now >= s.NextProgressLog)
            {
                s.NextProgressLog = now + 2f;
                Log.Write("panic " + elephant.Name + ": leg " + s.Legs + ", "
                          + (s.PanicEnd - now).ToString("0") + " s left, "
                          + ForwardSpeed(elephant).ToString("0.0") + " m/s, "
                          + Degrees(Math.Abs(SignedAngle(Forward(elephant), s.LegDirection))) + " deg off course, "
                          + (s.LegTarget - elephant.Position.AsVec2).Length.ToString("0") + " m to the leg's end, steered by "
                          + how + (!playerRides || s.Jumper != null ? ""
                                   : s.PlayerUnderAi != null
                                       ? " (his agent is AI-controlled: " + rider.IsAIControlled + ")"
                                       : " (turning " + s.Turning + ")"));
            }
        }

        private void EndPanic(Agent elephant, ElephantState s, string why)
        {
            s.Panicking = false;
            GiveBackPlayer(s, "the panic is over");
            if (s.PlayerSteering)
            {
                SetPlayerControl(true, s);
            }
            ReleaseScripted(s);
            if (s.MountFallback)
            {
                s.MountFallback = false;
                try
                {
                    elephant.DisableScriptedMovement();  // ReleaseScripted only frees the rider's
                }
                catch (Exception)
                {
                }
            }
            s.Momentum = 1f;
            s.FreeHits = FullStrengthVictims;
            s.Jumper = null;
            Agent rider = elephant.RiderAgent;
            s.Calmed = rider == null;
            Log.Write("panic over: " + elephant.Name + " " + why
                      + (s.Calmed ? "; riderless, it stands until someone mounts it"
                                  : "; " + rider.Name + " has control again"));
            if (rider != null && ReferenceEquals(rider, Mission.MainAgent) && rider.IsPlayerControlled)
            {
                TellPlayer("Your elephant has calmed down. You have control again.", false);
            }
        }

        /// <summary>
        /// The pop-up in the middle of the screen (the one the game uses for "your troops are
        /// retreating") and the same line in the message log, red for losing control.
        /// </summary>
        internal static void TellPlayer(string text, bool alarm)
        {
            try
            {
                MBInformationManager.AddQuickInformation(new TextObject(text));
                InformationManager.DisplayMessage(new InformationMessage(text,
                    alarm ? new Color(1f, 0.35f, 0.25f) : new Color(0.55f, 0.85f, 0.45f)));
                Log.Write("told the player: " + text);
            }
            catch (Exception ex)
            {
                Log.Write("panic message failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private static string DismountKeyName()
        {
            try
            {
                GameKeyContext combat = HotKeyManager.GetCategory("CombatHotKeyCategory");
                GameKey key = combat != null ? combat.GetGameKey(DismountGameKey) : null;
                if (key != null && key.KeyboardKey != null)
                {
                    return key.KeyboardKey.InputKey.ToString();
                }
            }
            catch (Exception)
            {
            }
            return "the dismount key";
        }

        // ---- steering --------------------------------------------------------

        private void ScriptedMove(Agent mover, ElephantState s, float now)
        {
            if (!ReferenceEquals(mover, s.ScriptedMover))
            {
                ReleaseScripted(s);
                s.ScriptedMover = mover;
                s.NextScriptedOrder = 0f;
            }
            if (now < s.NextScriptedOrder)
            {
                return;
            }
            s.NextScriptedOrder = now + 1f;
            WorldPosition target = new WorldPosition(Mission.Scene, UIntPtr.Zero,
                new Vec3(s.LegTarget.x, s.LegTarget.y, mover.Position.z), false);
            mover.SetScriptedPosition(ref target, false,
                Agent.AIScriptedFrameFlags.GoToPosition | Agent.AIScriptedFrameFlags.NoAttack
                | Agent.AIScriptedFrameFlags.NeverSlowDown);
        }

        /// <summary>Under 0.5 m/s counts as standing still, for the fallback below.</summary>
        private const float StillSpeed = 0.5f;
        private const float MountFallbackAfter = 1.5f;

        /// <summary>
        /// The elephant's own scripted position, used while the player rides and his AI is not
        /// moving it. Kept apart from ScriptedMove's single ScriptedMover slot, which belongs to
        /// the rider, so both can be in force at once; both aim at the same leg target.
        /// </summary>
        private void ScriptedMoveMount(Agent elephant, ElephantState s, float now)
        {
            if (now < s.NextMountOrder)
            {
                return;
            }
            s.NextMountOrder = now + 1f;
            WorldPosition target = new WorldPosition(Mission.Scene, UIntPtr.Zero,
                new Vec3(s.LegTarget.x, s.LegTarget.y, elephant.Position.z), false);
            elephant.SetScriptedPosition(ref target, false,
                Agent.AIScriptedFrameFlags.GoToPosition | Agent.AIScriptedFrameFlags.NoAttack
                | Agent.AIScriptedFrameFlags.NeverSlowDown);
        }

        private static void ReleaseScripted(ElephantState s)
        {
            if (s.ScriptedMover == null)
            {
                return;
            }
            try
            {
                if (s.ScriptedMover.IsActive())
                {
                    s.ScriptedMover.DisableScriptedMovement();
                }
            }
            catch (Exception)
            {
            }
            s.ScriptedMover = null;
        }

        /// <summary>
        /// Hands the player's own agent to the AI for the panic, so the elephant is steered by the
        /// engine's scripted movement -- the same path that already works for AI riders and for a
        /// riderless elephant -- instead of by fake key presses.
        ///
        /// Writing the keys was the first design and it did not work (2026-09-17, the user: "the
        /// elephant just stands there and I can control it as normal"). The log of that battle:
        /// three of four legs never turned at all (69, 75, 150 deg off course, held for the whole
        /// leg), while the AI-ridden elephants in the same fight converged 114 -> 59 -> 23 -> 11
        /// deg at up to 7.8 m/s on scripted movement.
        ///
        /// Agent.Controller is a plain property over a native call, and Agent.SetScriptedPosition
        /// is native too -- neither needs HumanAIComponent, which is why scripted movement already
        /// drives a riderless elephant (a mount agent has no such component either). An earlier
        /// note here claimed the player could not be handed to the AI; RTS Camera, which the user
        /// runs, does exactly this every time its free camera is switched on.
        /// </summary>
        /// <returns>true when the player's agent is under the AI and can be scripted.</returns>
        private int _takeoverLogs;

        private bool TakeOverPlayer(Agent rider, ElephantState s)
        {
            try
            {
                if (rider.IsAIControlled)
                {
                    s.PlayerUnderAi = rider;            // already ours, or the game left him AI
                    return true;
                }
                // If we had him and he is player-controlled again, something handed him back
                // behind us; say so once, then take him again.
                bool again = ReferenceEquals(s.PlayerUnderAi, rider);
                rider.Controller = AgentControllerType.AI;
                if (!rider.IsAIControlled)
                {
                    if (_takeoverLogs++ < 10)
                    {
                        Log.Write("panic: the player's agent would NOT go to the AI; steering his keys instead");
                    }
                    return false;
                }

                // Controller alone is not enough: the agent went AI-controlled and stood still for a
                // whole panic (2026-09-17 23:58 log, 0.0 m/s for 25 s, while the same elephant moved
                // the moment it was riderless). The rest is RTS Camera's AIControlMainAgent recipe:
                // the game's own AgentHumanAILogic adds a HumanAIComponent when the controller
                // changes, but nothing initialises it, wakes the agent's AI, or gives it a riding
                // order -- and a player's agent can be AI-paused, which freezes it exactly like this.
                bool wasPaused = rider.IsPaused;
                if (rider.CommonAIComponent != null)
                {
                    rider.CommonAIComponent.Initialize();
                }
                if (rider.HumanAIComponent != null)
                {
                    rider.HumanAIComponent.Initialize();
                }
                if (rider.IsPaused)
                {
                    rider.SetIsAIPaused(false);
                }
                rider.SetWatchState(Agent.WatchState.Alarmed);      // he is panicking, not strolling
                Formation formation = rider.Formation;
                if (formation != null)
                {
                    rider.SetRidingOrder(formation.RidingOrder.OrderEnum);
                    formation.OnUnitAddedOrRemoved();
                }

                s.PlayerUnderAi = rider;
                if (_takeoverLogs++ < 10)
                {
                    Log.Write((again ? "panic: something handed the player's agent back; taking it again"
                                     : "panic: the player's agent is under the AI for the panic")
                              + " (human AI component "
                              + (rider.HumanAIComponent != null ? "present" : "MISSING")
                              + ", AI was " + (wasPaused ? "PAUSED, now woken" : "awake") + ")");
                }
                return true;
            }
            catch (Exception ex)
            {
                if (_takeoverLogs++ < 10)
                {
                    Log.Write("panic: handing the player to the AI failed (" + ex.GetType().Name + ": "
                              + ex.Message + "); steering his keys instead");
                }
                return false;
            }
        }

        /// <summary>
        /// Gives the player his agent back. Safe to call at any time, as often as wanted: it does
        /// nothing unless we took it. NOTHING may leave the player AI-controlled, so every way out
        /// of a panic calls it -- the panic ending, the jump off, the elephant dying, the mission
        /// ending.
        /// </summary>
        private static void GiveBackPlayer(ElephantState s, string why)
        {
            Agent rider = s.PlayerUnderAi;
            if (rider == null)
            {
                return;
            }
            s.PlayerUnderAi = null;
            try
            {
                if (!rider.IsActive())
                {
                    Log.Write("panic: the player's agent is gone, nothing to hand back (" + why + ")");
                    return;
                }
                rider.DisableScriptedMovement();
                rider.Controller = AgentControllerType.Player;
                rider.AIStateFlags = Agent.AIStateFlag.None;
                rider.SetMaximumSpeedLimit(-1f, false);
                Agent mount = rider.MountAgent;
                if (mount != null)
                {
                    mount.SetMaximumSpeedLimit(-1f, false);
                }
                Log.Write("panic: the player has his agent back (" + why + ")");
            }
            catch (Exception ex)
            {
                Log.Write("panic: handing the player's agent back FAILED (" + why + "): " + ex);
            }
        }

        /// <summary>
        /// The player's elephant: full ahead, turning toward the leg's heading. Written as
        /// MissionMainAgentController.ControlTick writes a mounted player's keys: the axis on
        /// MovementInputVector (x > 0 is the D key, right) and, while mounted, TurnRight
        /// (0x10) for x > 0 or TurnLeft (0x20) for x &lt; 0 in MovementFlags. The mount turns on
        /// the flags. Until 2026-09-15 the flags were written as 0, and the player's
        /// elephant never turned in a panic (the log showed it holding one heading, 104 deg
        /// off course, for 6 s).
        /// </summary>
        private static void SteerByInput(Agent elephant, Agent rider, ElephantState s, float now)
        {
            float err = SignedAngle(Forward(elephant), s.LegDirection);     // + = to the left
            float turn = Math.Abs(err) < PanicOnCourse ? 0f : MBMath.ClampFloat(-err * 1.5f, -1f, 1f);
            Agent.MovementControlFlag flags = Agent.MovementControlFlag.None;
            if (turn > 0f)
            {
                flags = Agent.MovementControlFlag.TurnRight;
                s.Turning = "right";
            }
            else if (turn < 0f)
            {
                flags = Agent.MovementControlFlag.TurnLeft;
                s.Turning = "left";
            }
            else
            {
                s.Turning = "no";
            }
            rider.MovementFlags = flags;
            rider.MovementInputVector = new Vec2(turn, 1f);
        }

        private void SetPlayerControl(bool enabled, ElephantState s)
        {
            if (enabled != s.PlayerSteering)
            {
                return;                                 // already as asked
            }
            MissionMainAgentController controller = Mission.GetMissionBehavior<MissionMainAgentController>();
            if (controller == null)
            {
                if (!_noControllerLogged)
                {
                    _noControllerLogged = true;
                    Log.Write("panic: no MissionMainAgentController, steering over the player's keys");
                }
                s.PlayerSteering = !enabled;
                return;
            }
            controller.IsDisabled = !enabled;
            s.PlayerSteering = !enabled;
            if (enabled)
            {
                Agent main = Mission.MainAgent;
                if (main != null && main.IsActive())
                {
                    main.MovementInputVector = Vec2.Zero;
                }
            }
            Log.Write(enabled ? "panic: the player has control again"
                              : "panic: the player has lost control of the elephant");
        }

        private bool DismountPressed()
        {
            try
            {
                IInputContext input = Mission.InputManager;
                if (input != null && input.IsGameKeyPressed(DismountGameKey))
                {
                    return true;
                }
            }
            catch (Exception)
            {
            }
            try
            {
                GameKeyContext combat = HotKeyManager.GetCategory("CombatHotKeyCategory");
                GameKey key = combat != null ? combat.GetGameKey(DismountGameKey) : null;
                if (key != null && key.KeyboardKey != null && Input.IsKeyPressed(key.KeyboardKey.InputKey))
                {
                    return true;
                }
            }
            catch (Exception)
            {
            }
            return false;
        }

        /// <summary>
        /// Knocked off sideways, like a lance hit (CanDismount), for 1 damage so the knockdown
        /// happens. He lands beside a running elephant, which may trample him.
        /// </summary>
        private void JumpOff(Agent elephant, Agent rider, ElephantState s, float now)
        {
            Vec2 f = Forward(elephant);
            Vec2 side = new Vec2(f.y, -f.x);
            Log.Write("panic: the player jumps off " + elephant.Name + " at "
                      + ForwardSpeed(elephant).ToString("0.0") + " m/s");
            Hit(elephant, rider, 1, 200, side.ToVec3(0.3f).NormalizedCopy(),
                BlowFlags.KnockBack | BlowFlags.KnockDown | BlowFlags.CanDismount, 0f);
            s.Jumper = rider;
            s.JumpCheckAt = now + 0.6f;
        }

        // ---- geometry --------------------------------------------------------

        private bool Inside(Vec2 p)
        {
            return Mission.IsPositionInsideBoundaries(p);
        }

        private Vec2 BattleMiddle(Vec2 fallback)
        {
            Vec2 sum = Vec2.Zero;
            int n = 0;
            foreach (Agent a in Mission.Agents)
            {
                if (a.IsActive() && a.IsHuman)
                {
                    sum += a.Position.AsVec2;
                    n++;
                }
            }
            return n > 0 ? sum * (1f / n) : fallback;
        }

        /// <summary>Radians from one heading to another, positive counter-clockwise (to the left).</summary>
        private static float SignedAngle(Vec2 from, Vec2 to)
        {
            float cross = from.x * to.y - from.y * to.x;
            float dot = from.x * to.x + from.y * to.y;
            return (float)Math.Atan2(cross, dot);
        }

        private static string Degrees(float radians)
        {
            return (radians * 57.29578f).ToString("0");
        }
    }
}
