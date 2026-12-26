using System;
using System.Collections.Generic;
using System.Reflection;
using TaleWorlds.Core;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// What an elephant does to the people around it: the head ram, the trunk throw
    /// and the charge.
    ///
    /// Like ElephantKneelBehavior this is an ordinary MissionBehavior, NOT a
    /// Harmony patch. It watches every war elephant each tick and registers blows
    /// on the agents it reaches, so nothing native is replaced or rerouted.
    ///
    /// ATTACKS (user, 2026-12-25: two of them, standing or moving). Space is the head ram
    /// and Q the grab and throw: Attacks.cs, Specials.cs and Moves.cs. The game's own rear
    /// and kick play the ram's clip too, and count as it.
    ///
    ///     everyone within AttackRadius of the head, in the half circle IN FRONT
    ///     of it, is struck once per swing, thrown back and knocked down
    ///
    /// CHARGE. When an elephant moves forward faster than ChargeMinSpeed, everyone
    /// in a box in front of its chest is crushed: knocked down, riders thrown from
    /// their horses, horses made to rear, and damage on the game's own horse-charge
    /// formula (closing speed squared x MountChargeDamage) times ChargeMultiplier,
    /// so it follows the game's collision value rather than a number of our own.
    /// Since 2026-09-13 that is capped (100 against people, 150 against mounts) and
    /// scaled by the elephant's momentum, which each victim uses up, nearest first.
    /// Momentum, the pike counter and panic live in ElephantCombatBehavior.Panic.cs.
    ///
    /// EVERY BLOW GOES THROUGH THE GAME'S OWN ENTRY POINT. The game's charge
    /// (Mission.ChargeDamageCallback) finishes with the private Mission.RegisterBlow,
    /// which calls Agent.RegisterBlow AND notifies every MissionBehavior
    /// (OnRegisterBlow), prints the combat log and runs OnEntityHit. Our blows take
    /// that same route, with the elephant as the attacker as the game's charge has
    /// it, so whatever tracks hits and kills hears about ours. (This was first
    /// adopted as a guess at the kill crash. It was not the cause -- see the
    /// "COPY THE ELEPHANTS OUT" note in TickAll -- but it is the correct path and
    /// is kept.)
    ///
    /// FRIENDS AS WELL AS ENEMIES. An elephant does not know whose side the man in
    /// front of it is on. Spared: the elephant itself; anyone sitting on an elephant
    /// (mahouts and howdah crews, any side: they ride 3 m up, out of reach); and
    /// elephants on the same side, which never hurt each other (2026-09-13, the
    /// user's option C). Enemy elephants still collide.
    ///
    /// CIVILIAN SCENES THROW PEOPLE BUT HURT NOBODY. 2026-09-11: in a village the
    /// swipe killed an Aserai Peasant (logged "health now 0") and the game crashed
    /// straight after; the campaign cannot handle a civilian killed in a peaceful
    /// scene. Outside an actual fight (Mission.Mode Battle, Duel or Stealth, with
    /// combat enabled) every blow keeps its knockback and knockdown and does 0
    /// damage, as the user asked.
    ///
    /// NEVER TOUCHED, ANYWHERE: children and teenagers (Age under 18), and agents
    /// the game has made non-mortal (Invulnerable or Immortal, e.g. story NPCs).
    /// Children are skipped rather than thrown without damage because they play a
    /// child's action set, which need not contain a knockdown for the blow to
    /// resolve to.
    /// </summary>
    public partial class ElephantCombatBehavior : MissionBehavior
    {
        private const string ElephantMonsterId = "war_elephant";

        // ---- attacks --------------------------------------------------------
        /// <summary>Reach of the ram, from the head, in metres.</summary>
        public const float AttackRadius = 2.0f;

        /// <summary>
        /// A victim counts as inside the radius when their body, not their centre,
        /// is. Roughly a human's body capsule radius (0.37).
        /// </summary>
        private const float VictimBodyRadius = 0.35f;

        // ---- charge ---------------------------------------------------------
        /// <summary>Forward speed, m/s, above which the elephant crushes what it meets.</summary>
        public const float ChargeMinSpeed = 3.0f;

        /// <summary>
        /// An elephant's charge, as a multiple of the game's own horse-charge formula.
        ///
        /// Read out of MissionCombatMechanicsHelper.ComputeBlowMagnitudeFromHorseCharge,
        /// the game computes a charge as
        ///
        ///     closing speed^2  x  angle factor  x  MountChargeDamage
        ///
        /// where MountChargeDamage is on a small scale -- about 0.25 for this
        /// elephant, back-calculated from the first test's log. The first version of
        /// this file used MountChargeDamage x 4 x (speed / 5)^2, six times weaker than
        /// the game's own charge, and the log showed 1 to 5 damage at 6-11 m/s. So
        /// this is now the game's formula times ChargeMultiplier: about 45 damage at
        /// 3 m/s, 180 at 6, and 600 at the 10.9 m/s the elephant reached at a gallop.
        /// </summary>
        public const float ChargeMultiplier = 20f;

        /// <summary>
        /// The crush zone, in the elephant's own frame: metres ahead of its origin,
        /// and half its width. The body capsule ends about 2.4 m ahead, so the zone
        /// starts inside the chest and reaches past it, catching people before the
        /// capsule simply shoves them aside.
        /// </summary>
        private const float ChargeZoneStart = 1.0f;
        private const float ChargeZoneEnd = 3.4f;
        private const float ChargeZoneHalfWidth = 1.4f;

        /// <summary>Seconds before the same elephant can crush the same agent again.</summary>
        private const float ChargeVictimCooldown = 1.2f;

        // ---- horned armour --------------------------------------------------
        /// <summary>
        /// Harnesses with horns: an elephant wearing one is an elephant killer (the user,
        /// 2026-09-15). Against another war elephant its charge does HornedChargeVsElephant
        /// times the damage, applied after the cap and momentum so it counts under RBM too,
        /// and its rams HornedAttackVsElephant times.
        /// </summary>
        private static readonly HashSet<string> HornedHarnesses =
            new HashSet<string>(StringComparer.Ordinal) { "war_elephant_lamellar_armour" };
        private const float HornedChargeVsElephant = 1.5f;
        private const float HornedAttackVsElephant = 2f;

        private static bool IsHorned(Agent elephant)
        {
            TaleWorlds.Core.Equipment worn = elephant.SpawnEquipment;
            TaleWorlds.Core.ItemObject harness = worn != null
                ? worn[TaleWorlds.Core.EquipmentIndex.HorseHarness].Item : null;
            return harness != null && HornedHarnesses.Contains(harness.StringId);
        }

        private ActionIndexCache _rearHorse, _rearElephant, _kickHorse, _kickElephant;
        private bool _resolved;

        // per elephant: the agents already struck by the swing in progress
        private readonly Dictionary<int, HashSet<int>> _struckThisSwing =
            new Dictionary<int, HashSet<int>>();

        // (elephant, victim) -> mission time of the last crush
        private readonly Dictionary<long, float> _lastCrush = new Dictionary<long, float>();

        private readonly MBList<Agent> _nearby = new MBList<Agent>();

        // every active mount this tick, elephants included (filled in TickAll)
        private readonly List<Agent> _mounts = new List<Agent>();

        /// <summary>
        /// Mission.GetNearbyAgents into _nearby, plus every mount within the radius. The game's
        /// search (native get_nearby_agents_aux) never returned a mount: in every log up to
        /// 2026-09-13 not one blow landed on a horse, camel or other elephant, while their riders
        /// were hit constantly.
        /// </summary>
        private void CollectNearby(Vec2 centre, float radius)
        {
            _nearby.Clear();
            Mission.GetNearbyAgents(centre, radius, _nearby);
            float radiusSq = radius * radius;
            foreach (Agent mount in _mounts)
            {
                if (mount.IsActive() && mount.Position.AsVec2.DistanceSquared(centre) <= radiusSq
                    && !_nearby.Contains(mount))
                {
                    _nearby.Add(mount);
                }
            }
        }
        private int _loggedHits;

        /// <summary>A human younger than this is never struck.</summary>
        private const float AdultAge = 18f;

        // false in villages and towns: blows still throw people, with 0 damage
        private bool _damaging = true;
        private bool _modeLogged;

        /// <summary>
        /// Is this an actual fight, where the elephant may hurt people? Also
        /// ElephantCrewBehavior's test for putting soldiers in the howdah.
        /// </summary>
        internal static bool IsFight(Mission m)
        {
            if (m.CombatType == Mission.MissionCombatType.NoCombat)
            {
                return false;
            }
            MissionMode mode = m.Mode;
            return mode == MissionMode.Battle || mode == MissionMode.Duel
                   || mode == MissionMode.Stealth;
        }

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
                _rearHorse = ActionIndexCache.Create("act_horse_rear");
                _rearElephant = ActionIndexCache.Create("act_elephant_rear");
                _kickHorse = ActionIndexCache.Create("act_horse_kick");
                _kickElephant = ActionIndexCache.Create("act_elephant_kick");
                Log.Write("combat actions resolved: rear=" + _rearHorse.Index + "/"
                          + _rearElephant.Index + " kick=" + _kickHorse.Index + "/"
                          + _kickElephant.Index);
                ResolveSpecials();
                ResolveMoves();
                ResolveStabs();
            }
            catch (Exception ex)
            {
                Log.Write("combat actions FAILED to resolve: " + ex.Message);
            }
        }

        private static bool IsOurElephant(Agent a)
        {
            return a != null && a.IsActive() && a.Monster != null
                   && a.Monster.StringId == ElephantMonsterId;
        }

        private int _tickErrors;

        // the elephants found this tick; see OnMissionTick
        private readonly List<Agent> _elephants = new List<Agent>();

        public override void OnMissionTick(float dt)
        {
            base.OnMissionTick(dt);
            if (Mission == null)
            {
                return;
            }
            // NOTHING THROWN HERE MAY REACH THE GAME. An exception escaping a
            // MissionBehavior's tick is unhandled and ends the game; the kill crash
            // below did exactly that.
            try
            {
                TickAll(dt);
            }
            catch (Exception ex)
            {
                Log.Write("combat tick failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private void TickAll(float dt)
        {
            ResolveActions();
            ResolveSounds();
            float now = Mission.CurrentTime;
            bool fight = IsFight(Mission);
            if (fight != _damaging || !_modeLogged)
            {
                _damaging = fight;
                _modeLogged = true;
                Log.Write("combat: mission mode " + Mission.Mode + ", combat type "
                          + Mission.CombatType + " -> "
                          + (fight ? "blows do full damage"
                                   : "civilian scene: blows throw people with NO damage"));
            }

            // COPY THE ELEPHANTS OUT BEFORE HITTING ANYONE.
            //
            // THIS was the kill crash, every time -- the peasant in the village, the
            // looter hit by the swipe, the looter hit by the charge. Read out of the
            // dump on 2026-09-12:
            //
            //     System.InvalidOperationException: Collection was modified;
            //         enumeration operation may not execute.
            //     at List`1.Enumerator.MoveNextRare()
            //     at WarElephants.ElephantCombatBehavior.OnMissionTick(Single)
            //
            // This loop used to walk Mission.Agents itself and strike people while
            // walking it. A blow that KILLS removes the dead agent from that very
            // list, and the enumerator threw on its next step -- outside the
            // try/catch, which sat inside the loop. Hits that did not kill never
            // changed the list, which is why only kills crashed.
            _elephants.Clear();
            _mounts.Clear();
            foreach (Agent a in Mission.Agents)
            {
                if (IsOurElephant(a))
                {
                    _elephants.Add(a);
                }
                // mounts, elephants included: the game's nearby search leaves them out
                if (a.IsMount && a.IsActive())
                {
                    _mounts.Add(a);
                }
            }
            foreach (Agent elephant in _elephants)
            {
                if (!IsOurElephant(elephant))
                {
                    continue;                           // killed earlier this tick
                }
                try
                {
                    TickState(elephant, now, dt);
                    TickSteps(elephant, now);
                    TickPlayerAttack(elephant);
                    TickPlayerSpecials(elephant);
                    TickAiAttack(elephant, now);
                    CheckAttackHeld(elephant, now);
                    TickMove(elephant, now, dt);
                    TickStab(elephant, now);
                    if (!IsOurElephant(elephant))
                    {
                        continue;                       // its rider has just killed it
                    }
                    FollowRider(elephant, now);
                    TickAttack(elephant);
                    TickRamStructure(elephant);
                    TickGrab(elephant, now);
                    if (IsOurElephant(elephant))        // its own attack may have got it killed
                    {
                        TickCharge(elephant, now);
                    }
                }
                catch (Exception ex)
                {
                    // blows go through reflection, which wraps what was really thrown
                    Exception real = ex is TargetInvocationException && ex.InnerException != null
                        ? ex.InnerException : ex;
                    Log.Write("combat tick failed for " + elephant.Name + ": " + real.GetType().Name + ": "
                              + real.Message + (_tickErrors++ < 5 ? Environment.NewLine + real.StackTrace : ""));
                }
            }
            TickHolds(now, dt);
            TickFlights(now, dt);
            TickWounds(now);
            TickGore(now, dt);
            TickCorpses(now);
            DropStaleStabs();
            DropStaleMoves();
            ForgetGoneElephants();
            TickSounds();
        }

        // ---------------------------------------------------------------------
        // attacks

        private void TickAttack(Agent elephant)
        {
            float progress;
            int action = CurrentMove(elephant, out progress);
            float start, end;
            string kind;
            if (IsRam(action))
            {
                start = RamWindowStart;
                end = RamWindowEnd;
                kind = "head ram";
            }
            else if (IsThrow(action))
            {
                start = float.MaxValue;                 // strikes nobody itself: see TickGrab
                end = float.MaxValue;
                kind = "trunk throw";
            }
            else
            {
                // the swing is over: the next one may hit everybody again, and trumpet again
                _struckThisSwing.Remove(elephant.Index);
                _soundedSwing.Remove(elephant.Index);
                return;
            }

            // a new swing: the trumpet, however it was started
            if (_soundedSwing.Add(elephant.Index))
            {
                PlayTrumpet(elephant, false, kind);
            }

            if (progress < start || progress > end)
            {
                return;
            }

            HashSet<int> struck;
            if (!_struckThisSwing.TryGetValue(elephant.Index, out struck))
            {
                struck = new HashSet<int>();
                _struckThisSwing[elephant.Index] = struck;
            }

            Vec3 head = HeadPosition(elephant);
            Vec2 forward = (head - elephant.Position).AsVec2;
            if (forward.LengthSquared < 0.01f)
            {
                forward = Forward(elephant);
            }
            forward = forward.Normalized();

            float reach = AttackRadius + VictimBodyRadius;
            CollectNearby(head.AsVec2, reach);
            foreach (Agent victim in _nearby)
            {
                if (!IsVictim(elephant, victim) || struck.Contains(victim.Index))
                {
                    continue;
                }
                Vec2 off = victim.Position.AsVec2 - head.AsVec2;
                if (off.Length > reach || off.DotProduct(forward) < 0f)
                {
                    continue;                           // behind the head
                }
                Vec2 away = off.LengthSquared > 1e-4f ? off.Normalized() : forward;
                BlowFlags flags = BlowFlags.KnockBack | BlowFlags.KnockDown;
                if (victim.IsMount)
                {
                    flags = BlowFlags.KnockBack | BlowFlags.MakesRear;
                }
                else if (victim.MountAgent != null)
                {
                    flags |= BlowFlags.CanDismount;
                }
                int damage = RamDamage;
                bool horns = IsOurElephant(victim) && IsHorned(elephant);
                if (horns)
                {
                    damage = (int)Math.Round(damage * HornedAttackVsElephant);
                }
                int dealt = _damaging ? damage : 0;
                // before the blow, as the charge does: if anything in the game's or another mod's
                // blow handling throws, he must not be struck again on every tick of the swing
                struck.Add(victim.Index);
                Hit(elephant, victim, dealt, damage, away.ToVec3(0.35f).NormalizedCopy(),
                    flags, 0f);
                Note(horns ? kind + " (horns x" + HornedAttackVsElephant + ")" : kind,
                     elephant, victim, dealt, 0f, -1f);
            }
        }

        private static Vec3 HeadPosition(Agent elephant)
        {
            Monster m = elephant.Monster;
            if (m != null && m.HeadLookDirectionBoneIndex >= 0)
            {
                MatrixFrame bone = elephant.GetBoneEntitialFrame(m.HeadLookDirectionBoneIndex, false);
                Vec3 local = bone.origin;
                MatrixFrame frame = elephant.Frame;
                return frame.TransformToParent(ref local);
            }
            // no head bone: the head of an elephant is about 1.7 m ahead
            return elephant.Position + Forward(elephant).ToVec3(0f) * 1.7f;
        }

        // ---------------------------------------------------------------------
        // charge

        private void TickCharge(Agent elephant, float now)
        {
            Vec2 forward = Forward(elephant);
            float speed = elephant.Velocity.AsVec2.DotProduct(forward);
            if (speed < ChargeMinSpeed)
            {
                return;
            }

            // the game's own charge value for this mount (about 0.25 here)
            float chargeValue = elephant.GetAgentDrivenPropertyValue(DrivenProperty.MountChargeDamage);
            if (chargeValue <= 0f)
            {
                chargeValue = 0.25f;
            }

            Vec2 side = new Vec2(forward.y, -forward.x);
            Vec2 origin = elephant.Position.AsVec2;
            Vec2 centre = origin + forward * ((ChargeZoneStart + ChargeZoneEnd) * 0.5f);
            float search = (float)Math.Sqrt(
                Math.Pow((ChargeZoneEnd - ChargeZoneStart) * 0.5f, 2)
                + Math.Pow(ChargeZoneHalfWidth, 2)) + VictimBodyRadius;

            ElephantState state = State(elephant);

            CollectNearby(centre, search);
            _chargeVictims.Clear();
            foreach (Agent victim in _nearby)
            {
                if (!IsVictim(elephant, victim))
                {
                    continue;
                }
                Vec2 off = victim.Position.AsVec2 - origin;
                float ahead = off.DotProduct(forward);
                float across = off.DotProduct(side);
                if (ahead < ChargeZoneStart || ahead > ChargeZoneEnd + VictimBodyRadius
                    || Math.Abs(across) > ChargeZoneHalfWidth + VictimBodyRadius)
                {
                    continue;
                }
                long key = ((long)elephant.Index << 32) | (uint)victim.Index;
                float last;
                if (_lastCrush.TryGetValue(key, out last) && now - last < ChargeVictimCooldown)
                {
                    continue;
                }
                _chargeVictims.Add(new KeyValuePair<float, Agent>(ahead, victim));
            }

            // the front rank takes the real hit: nearest the chest first, each victim
            // using up some of the momentum the ones behind are hit with
            _chargeVictims.Sort((x, y) => x.Key.CompareTo(y.Key));
            foreach (KeyValuePair<float, Agent> entry in _chargeVictims)
            {
                Agent victim = entry.Value;
                if (!IsVictim(elephant, victim))
                {
                    continue;                           // killed by a blow earlier this tick
                }
                long key = ((long)elephant.Index << 32) | (uint)victim.Index;
                _lastCrush[key] = now;
                float across = (victim.Position.AsVec2 - origin).DotProduct(side);

                // the game's charge formula uses the CLOSING speed: someone running
                // away from the elephant is hit less hard than someone running at it.
                // Under RBM this runs to millions (MountChargeDamage is the weight in kg),
                // so the cap is what counts there.
                float closing = Math.Max(0f,
                    (elephant.Velocity - victim.Velocity).AsVec2.DotProduct(forward));
                int raw = (int)Math.Min(1e9, Math.Round(closing * closing * chargeValue * ChargeMultiplier));
                int cap = victim.IsMount ? MountDamageCap : PersonDamageCap;

                // the first FullStrengthVictims people or horses take the full charge; each one
                // after them feels its own share of the lost momentum. Another elephant is hit
                // at the momentum there is, and then takes most of it.
                bool elephantVictim = IsOurElephant(victim);
                if (!elephantVictim)
                {
                    if (state.FreeHits > 0)
                    {
                        state.FreeHits--;
                    }
                    else
                    {
                        state.Momentum *= 1f - MomentumCost(victim);
                    }
                }
                float momentum = state.Momentum;
                int damage = momentum < MomentumFloor
                    ? 1
                    : Math.Max(1, (int)Math.Round(Math.Min(raw, cap) * momentum));
                bool horns = elephantVictim && momentum >= MomentumFloor && IsHorned(elephant);
                if (horns)
                {
                    damage = (int)Math.Round(damage * HornedChargeVsElephant);
                }
                if (elephantVictim)
                {
                    state.Momentum *= 1f - ElephantMomentumCost;
                    state.FreeHits = 0;
                }
                state.Slow = Math.Min(state.Slow,
                    SlowAtNoMomentum + (1f - SlowAtNoMomentum) * state.Momentum);

                // thrown forward and out to whichever side they were on, at full strength
                // whatever the damage
                Vec2 push = (forward * 2f + side * (across >= 0f ? 1f : -1f)).Normalized();
                BlowFlags flags = BlowFlags.KnockBack | BlowFlags.KnockDown | BlowFlags.CrushThrough;
                if (victim.IsMount)
                {
                    flags = BlowFlags.KnockBack | BlowFlags.MakesRear | BlowFlags.CrushThrough;
                }
                else if (victim.MountAgent != null)
                {
                    flags |= BlowFlags.CanDismount;
                }
                int dealt = _damaging ? damage : 0;
                Hit(elephant, victim, dealt, Math.Max(raw, damage), push.ToVec3(0.25f).NormalizedCopy(),
                    flags, speed);
                Note(horns ? "charge (horns x" + HornedChargeVsElephant + ")" : "charge",
                     elephant, victim, dealt, speed, momentum);
            }
        }

        private readonly List<KeyValuePair<float, Agent>> _chargeVictims =
            new List<KeyValuePair<float, Agent>>();

        // ---------------------------------------------------------------------

        private static Vec2 Forward(Agent a)
        {
            Vec2 f = a.Frame.rotation.f.AsVec2;
            return f.LengthSquared > 1e-6f ? f.Normalized() : new Vec2(0f, 1f);
        }

        private bool IsVictim(Agent elephant, Agent victim)
        {
            return victim != null
                   && victim.IsActive()
                   && victim.Health > 0f
                   && !ReferenceEquals(victim, elephant)
                   && !ReferenceEquals(victim, elephant.RiderAgent)
                   // nor the soldiers riding in any elephant's howdah
                   && !ElephantCrewBehavior.IsCrew(victim)
                   // nor anyone else sitting on an elephant, friend or foe: the charge box
                   // is on ground positions, and a mahout sits forward on his elephant's
                   // neck, so it caught men 3 m up while missing their elephants
                   && !IsOurElephant(victim.MountAgent)
                   // nor the man in a trunk, or flying from one
                   && !IsHeld(victim)
                   // elephants on the same side never hurt each other; enemies still collide
                   && !(IsOurElephant(victim) && SameSide(elephant, victim))
                   // never children or teenagers, in any scene
                   && !(victim.IsHuman && victim.Age < AdultAge)
                   // never anyone the game has made unkillable or unhurtable
                   && victim.CurrentMortalityState == Agent.MortalityState.Mortal;
        }

        /// <summary>Are these two elephants on the same side (or allied sides)?</summary>
        private bool SameSide(Agent a, Agent b)
        {
            Team ta = SideOf(a);
            Team tb = SideOf(b);
            return ta != null && tb != null && (ReferenceEquals(ta, tb) || ta.IsFriendOf(tb));
        }

        /// <summary>
        /// An elephant's side: its rider's team, else the team it last carried a rider for
        /// (so a riderless friendly elephant is still a friend), else its own Team.
        /// </summary>
        private Team SideOf(Agent elephant)
        {
            Agent rider = elephant.RiderAgent;
            if (rider != null && rider.Team != null)
            {
                return rider.Team;
            }
            ElephantState s;
            if (_states.TryGetValue(elephant.Index, out s) && ReferenceEquals(s.Elephant, elephant)
                && s.LastTeam != null)
            {
                return s.LastTeam;
            }
            return elephant.Team;
        }

        /// <summary>
        /// Register a blunt collision blow. The ELEPHANT is the attacker and owns it,
        /// ridden or not, as the game's own charge has it; the game credits a mount's
        /// kills to its rider itself. ElephantSelfDamagePatch relies on that owner to
        /// drop the share of the blow reflected back onto the elephant.
        ///
        /// damage is what comes off the victim's health (0 in civilian scenes);
        /// magnitude is how hard the blow lands, kept at full strength either way so
        /// the knockback and knockdown still read as an elephant hitting someone.
        /// </summary>
        // Mission.RegisterBlow(Agent attacker, Agent victim, WeakGameEntity
        //     realHitEntity, Blow b, ref AttackCollisionData collisionData,
        //     ref MissionWeapon attackerWeapon, ref CombatLogData combatLogData)
        // -- private; resolved once, by exact signature
        private static MethodInfo _missionRegisterBlow;
        private static bool _registerBlowResolved;

        private static MethodInfo MissionRegisterBlow()
        {
            if (_registerBlowResolved)
            {
                return _missionRegisterBlow;
            }
            _registerBlowResolved = true;
            try
            {
                _missionRegisterBlow = typeof(Mission).GetMethod(
                    "RegisterBlow", BindingFlags.Instance | BindingFlags.NonPublic, null,
                    new Type[] {
                        typeof(Agent), typeof(Agent), typeof(TaleWorlds.Engine.WeakGameEntity),
                        typeof(Blow), typeof(AttackCollisionData).MakeByRefType(),
                        typeof(MissionWeapon).MakeByRefType(), typeof(CombatLogData).MakeByRefType() },
                    null);
            }
            catch (Exception ex)
            {
                Log.Write("Mission.RegisterBlow lookup failed: " + ex.Message);
            }
            Log.Write(_missionRegisterBlow != null
                ? "blows go through Mission.RegisterBlow, as the game's own charge does"
                : "Mission.RegisterBlow NOT FOUND (game update?) - falling back to Agent.RegisterBlow");
            return _missionRegisterBlow;
        }

        private static void Hit(Agent elephant, Agent victim, int damage, int magnitude,
                                Vec3 dir, BlowFlags flags, float chargeSpeed)
        {
            // The attacker is the elephant, as the game's charge has it; the game
            // credits a mount's kills to its rider itself.
            Agent attacker = elephant;
            sbyte bone = victim.Monster != null ? victim.Monster.ThoraxLookDirectionBoneIndex : (sbyte)0;
            Vec3 at = victim.Position + new Vec3(0f, 0f, victim.IsMount ? 1.2f : 1.1f);

            Blow b = new Blow(attacker.Index);
            b.WeaponRecord.FillAsMeleeBlow(null, null, -1, -1);
            b.DamageType = DamageTypes.Blunt;
            b.StrikeType = StrikeType.Swing;
            b.AttackType = AgentAttackType.Collision;
            b.BlowFlag = flags;
            b.BaseMagnitude = magnitude;
            b.InflictedDamage = damage;
            b.AbsorbedByArmor = 0f;
            b.GlobalPosition = at;
            b.Direction = dir;
            b.SwingDirection = dir;
            b.BoneIndex = bone;
            b.VictimBodyPart = BoneBodyPartType.Chest;
            b.DefenderStunPeriod = 1.0f;
            b.DamageCalculated = true;
            b.NoIgnore = true;

            AttackCollisionData data = AttackCollisionData.GetAttackCollisionDataForDebugPurpose(
                false, false, false, true, false, false, false, false, false, false, false, false,
                CombatCollisionResult.StrikeAgent, -1, (int)StrikeType.Swing, (int)DamageTypes.Blunt,
                bone, BoneBodyPartType.Chest, 0, Agent.UsageDirection.AttackAny, -1,
                CombatHitResultFlags.NormalHit, 0.5f, 0f, 0f, 1.0f, 0f, 0f, chargeSpeed, 0f,
                Vec3.Up, dir, at, Vec3.Zero, Vec3.Zero, victim.Velocity, Vec3.Up);

            MethodInfo register = MissionRegisterBlow();
            if (register == null || Mission.Current == null)
            {
                victim.RegisterBlow(b, ref data);
                return;
            }

            Agent main = Mission.Current.MainAgent;
            Agent rider = elephant.RiderAgent;
            CombatLogData log = new CombatLogData(
                false,                                          // victim is not the attacker
                attacker.IsHuman,
                ReferenceEquals(attacker, main),
                rider != null,
                rider != null && ReferenceEquals(rider, main),
                attacker.IsMount,
                victim.IsHuman,
                ReferenceEquals(victim, main),
                damage >= victim.Health,
                victim.RiderAgent != null,
                victim.RiderAgent != null && ReferenceEquals(victim.RiderAgent, main),
                victim.IsMount,
                null,                                           // no mission object hit
                false,
                (flags & BlowFlags.CrushThrough) != 0,
                false,
                0f);
            MissionWeapon noWeapon = MissionWeapon.Invalid;     // the game's charge passes none
            object[] args = { attacker, victim, TaleWorlds.Engine.WeakGameEntity.Invalid, b,
                              data, noWeapon, log };
            register.Invoke(Mission.Current, args);
        }

        /// <param name="momentum">the charge's momentum for this victim, or below 0 for none</param>
        private void Note(string kind, Agent elephant, Agent victim, int damage, float speed,
                          float momentum)
        {
            if (_loggedHits >= 200)
            {
                return;
            }
            _loggedHits++;
            Log.Write(kind + ": " + elephant.Name + " -> " + victim.Name
                      + (victim.IsMount ? " (mount)" : "")
                      + "  damage " + damage
                      + (speed > 0f ? "  at " + speed.ToString("0.0") + " m/s" : "")
                      + (momentum >= 0f ? "  momentum " + (momentum * 100f).ToString("0") + "%" : "")
                      + "  health now " + victim.Health.ToString("0"));
        }
    }
}
