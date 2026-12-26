using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.InputSystem;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;
using TaleWorlds.ObjectSystem;

namespace WarElephants
{
    /// <summary>
    /// The rider kills his own elephant (2026-12-25, the user's idea). The player holds a key: the
    /// rider draws a dagger, rises and drives it into the skull with both hands. Every stab costs a third
    /// of the elephant's full health, it screams and bleeds, and a calm one panics. While the key is
    /// held he goes on; let go, and he stops after the stab he is in. The elephant keeps running.
    ///
    /// THE DAGGER STAYS IN THE SKULL (the user, 2026-12-25). After a stab he lets go of it and holds on again.
    /// For the next one he pulls it out of the wound first (act_elephant_grab*). It is in there for
    /// as long as it hangs on the elephant's head bone (DaggerInSkull): nothing else remembers it, so he can stop
    /// and go on much later. If the key is let go while he pulls it out, he puts it away and does not stab.
    ///
    /// The stab that kills is another clip (act_elephant_crash*): it staggers on, goes down on its knees at
    /// speed, ploughs along and falls on its side. The rider and the howdah crew are thrown off ahead.
    ///
    /// HOW THE DEATH WORKS. The game would play its own death clip, which starts from a standing
    /// elephant. So the elephant stays alive on 1 health while it crashes, no blow reaches it
    /// (IsDying, asked by ElephantSelfDamagePatch), and it is made dead when it lies, with
    /// Agent.MakeDead and a clip that goes on from exactly that pose. The game itself makes agents
    /// dead that way on multiplayer clients. Every way this can go wrong ends in a plain death.
    ///
    /// The clips are moves like the ram (Moves.cs): three gaits, put back when a hit replaces them, the
    /// rider kept in step. The thrown ones fly like the men the trunk throws: the clip has the height,
    /// the code moves the agent along the ground (ElephantCrashPath).
    ///
    /// Only the player can do it. AI riders do not.
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        /// <summary>The key must be held this long, so that a slip of the finger does nothing.</summary>
        private const float StabHoldTime = 0.5f;

        private const float StabDuration = ElephantCrashPath.StabLastFrame / FramesPerSecond;
        private const float CrashDuration = ElephantCrashPath.CrashLastFrame / FramesPerSecond;
        private const int LastStab = 3;
        private const int GrabAfterFirst = 4;
        private const int GrabAfterSecond = 5;          // the same, but walking its legs are elsewhere

        // frames of the stab clips; the first 42 of the crash have the same timing
        private const float DrawFrame = 4f;
        private const float StabHitFrame = 18f;
        private const float StabPullFrame = 31f;
        private const float LetGoFrame = 44f;           // of the crash: the dagger stays in the skull
        private const float StabLetGoFrame = 26f;       // of stabs 1 and 2
        private const float GrabFrame = 14f;            // of the grab: both hands are on it
        private const float GrabPullFrame = 18f;        // it comes out
        private const float CollapseFrame = 62f;        // the front legs give way
        private const float SlideFrame = 66f;
        private const float SlideFrames = 62f;
        private const float LandingGrace = 20f;

        private const int CrashRiderDamage = 25;
        private const int CrashCrewDamage = 35;


        // Measured in the clips. The wound and the dagger left in it, in the head bone's frame.
        private static readonly Vec3 WoundInHead = new Vec3(0.057f, -0.746f, 0.020f);
        private static readonly Vec3 GripInHead = new Vec3(-0.033f, -0.896f, 0.016f);
        private static readonly Vec3 BladeInHead = new Vec3(0.514f, 0.858f, 0.022f);
        // The dagger in the right hand's frame.
        private static readonly Vec3 GripInHand = new Vec3(0.086f, 0.029f, 0f);
        private static readonly Vec3 BladeInHand = new Vec3(0f, 0f, -1f);

        private static readonly string[] Daggers = { "seax", "celtic_dagger" };

        // [stab 1, stab 2, crash, grab after stab 1, after stab 2][standing, walking, running]
        private ActionIndexCache[][] _stab;
        private ActionIndexCache[] _thrown;
        private ActionIndexCache _crashDead;

        private sealed class Stabbing
        {
            public Agent Elephant;
            public Agent Rider;
            public int Last;                // the stab (or grab) he is in or was in last
            public bool Stabbed;            // at least once since he began
            public float LastSeen;
            public bool Drawn;
            public bool Hit;
            public bool Pulled;
            public bool LetGo;
            public ItemObject Dagger;
            public EquipmentIndex Main = EquipmentIndex.None;
            public EquipmentIndex Off = EquipmentIndex.None;
            public int Sheathed;

            // the crash
            public bool Dying;
            public float DyingSince;
            public bool Collapsed;
            public bool RiderThrown;
            public float ThrownAt;
            public bool RiderDone;
            public bool CrewThrown;
        }

        private sealed class Flight
        {
            public Agent Man;
            public Agent Elephant;
            public int Path;                // 0 the rider, 1 and 2 the crew
            public Vec3 From;
            public Vec2 Forward;
            public Vec2 Right;
            public float Speed;             // the elephant's when he was thrown
            public float Share;             // of the way: less when the full way ends somewhere bad
            public float Frame;
            public Vec3 Feet;
            public bool Stopped;
            public float LastSet = float.MinValue;
        }

        // by elephant Agent.Index
        private readonly Dictionary<int, Stabbing> _stabs = new Dictionary<int, Stabbing>();
        private readonly List<int> _stabsOver = new List<int>();
        private readonly List<Flight> _flights = new List<Flight>();
        private float _stabKeySince = -1f;
        private bool _stabRefused;
        private int _stabLogs;

        private void StabLog(string text)
        {
            if (_stabLogs++ < 300)
            {
                Log.Write(text);
            }
        }

        private void ResolveStabs()
        {
            _stab = new[]
            {
                Clips("act_elephant_stab_1"), Clips("act_elephant_stab_2"), Clips("act_elephant_crash"),
                Clips("act_elephant_grab_1"), Clips("act_elephant_grab_2")
            };
            _thrown = new[]
            {
                ActionIndexCache.Create("act_elephant_thrown_1"), ActionIndexCache.Create("act_elephant_thrown_2"),
                ActionIndexCache.Create("act_elephant_thrown_3")
            };
            _crashDead = ActionIndexCache.Create("act_elephant_crash_dead");
            Log.Write("stabbing resolved: " + Indices(_stab[0]) + " / " + Indices(_stab[1]) + " / crash "
                      + Indices(_stab[2]) + " / grab " + Indices(_stab[3]) + " " + Indices(_stab[4]) + " / dead " + _crashDead.Index + " / thrown " + Indices(_thrown));
        }

        // ---------------------------------------------------------------------
        // asked by the others

        /// <summary>Is its rider stabbing it, or is it crashing?</summary>
        internal static bool IsBeingStabbed(Agent elephant)
        {
            ElephantCombatBehavior c = Current;
            Move m;
            return c != null && elephant != null
                   && ((c._moves.TryGetValue(elephant.Index, out m) && m.Stab > 0) || IsDying(elephant));
        }

        /// <summary>Crashing after the killing stab. It is still alive for the game, but no blow may reach it.</summary>
        internal static bool IsDying(Agent elephant)
        {
            ElephantCombatBehavior c = Current;
            Stabbing st;
            return c != null && elephant != null && c._stabs.TryGetValue(elephant.Index, out st)
                   && st.Dying && ReferenceEquals(st.Elephant, elephant);
        }

        private bool RiderIsThrown(Agent elephant)
        {
            Stabbing st;
            return _stabs.TryGetValue(elephant.Index, out st) && st.RiderThrown;
        }

        private bool HasMenInTheAir(Agent elephant)
        {
            foreach (Flight f in _flights)
            {
                if (ReferenceEquals(f.Elephant, elephant))
                {
                    return true;
                }
            }
            return false;
        }

        private bool IsFlying(Agent man)
        {
            foreach (Flight f in _flights)
            {
                if (ReferenceEquals(f.Man, man))
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>Can this rider stab at all: the clips are there and the key is bound?</summary>
        private bool CanStab(Agent rider)
        {
            if (_stab == null || _crashDead.Index < 0 || ElephantHotKeys.StabKey == InputKey.Invalid)
            {
                return false;
            }
            foreach (ActionIndexCache[] clips in _stab)
            {
                foreach (ActionIndexCache clip in clips)
                {
                    if (!HasClip(rider, clip))
                    {
                        return false;
                    }
                }
            }
            return true;
        }

        /// <summary>The speed the crash leaves the elephant: 1 is all of it.</summary>
        private float CrashSlide(Agent elephant)
        {
            Move m;
            if (!IsDying(elephant) || !_moves.TryGetValue(elephant.Index, out m))
            {
                return 1f;
            }
            float t = (m.Progress * ElephantCrashPath.CrashLastFrame - SlideFrame) / SlideFrames;
            return Math.Max(0.01f, (float)Math.Pow(1f - MBMath.ClampFloat(t, 0f, 1f), 1.15));
        }

        /// <summary>"." rather than "Period": it is shown in a sentence.</summary>
        private static string StabKeyName()
        {
            InputKey key = ElephantHotKeys.StabKey;
            return key == InputKey.Period ? "the . key" : key == InputKey.Comma ? "the , key" : key.ToString();
        }

        // ---------------------------------------------------------------------
        // every tick, every elephant

        private void TickStab(Agent elephant, float now)
        {
            Stabbing st;
            _stabs.TryGetValue(elephant.Index, out st);
            if (st != null && !ReferenceEquals(st.Elephant, elephant))
            {
                _stabs.Remove(elephant.Index);          // the index belongs to another one now
                st = null;
            }
            Agent rider = elephant.RiderAgent;
            Move m;
            bool stabbing = _moves.TryGetValue(elephant.Index, out m) && m.Stab > 0;

            if (st != null && st.Dying)
            {
                TickCrash(elephant, st, stabbing ? m : null, now);
                return;
            }

            bool playerRides = rider != null && rider.IsActive() && ReferenceEquals(rider, Mission.MainAgent);
            if (!playerRides)
            {
                if (st != null)
                {
                    if (stabbing)
                    {
                        EndMove(elephant, m, "its rider is gone");
                    }
                    StopStabbing(st, "the rider is gone");
                }
                return;
            }

            InputKey key = ElephantHotKeys.StabKey;
            bool held = key != InputKey.Invalid && Input.IsKeyDown(key);
            if (!held)
            {
                _stabKeySince = -1f;
                _stabRefused = false;
            }
            else if (_stabKeySince < 0f)
            {
                _stabKeySince = now;
            }

            if (stabbing && st != null)
            {
                st.LastSeen = now;
                TickOneStab(elephant, st, m, now);
                if (!st.Dying && held && m.Progress >= 0.95f)
                {
                    StartStab(elephant, rider, st, NextStab(elephant, st), 0f, now);
                }
                return;
            }
            if (st != null)
            {
                // the clip ended between two ticks, and he is still at it
                if (held && now - st.LastSeen < 0.25f && !InMove(elephant))
                {
                    StartStab(elephant, rider, st, NextStab(elephant, st), 0f, now);
                }
                else
                {
                    StopStabbing(st, "he stopped");
                }
                return;
            }
            if (!held || now - _stabKeySince < StabHoldTime || _stabRefused)
            {
                return;
            }
            if (InMove(elephant) || IsAttackAction(elephant.GetCurrentAction(0).Index))
            {
                return;                                 // it starts when the attack is over
            }
            string no = !_damaging ? "this is not a fight"
                : ElephantKneelBehavior.IsKneeling(elephant) ? "the elephant kneels"
                : !CanStab(rider) ? "the clips are missing"
                : null;
            if (no != null)
            {
                _stabRefused = true;
                StabLog("stab key ignored: " + no);
                return;
            }
            st = new Stabbing { Elephant = elephant, Rider = rider, Dagger = FindDagger() };
            _stabs[elephant.Index] = st;
            PutWeaponsAway(st);
            StartStab(elephant, rider, st, NextStab(elephant, st), 0f, now);
        }

        /// <summary>A third of its full health; three stabs kill the strongest.</summary>
        private static float StabDamage(Agent elephant)
        {
            return (float)Math.Ceiling(elephant.HealthLimit / 3f);
        }

        /// <summary>The game calls an agent dead under 1 health.</summary>
        private static bool Kills(Agent elephant)
        {
            return elephant.Health - StabDamage(elephant) < 1f;
        }

        private static int NextStab(Agent elephant, Stabbing st)
        {
            if (!st.Drawn && DaggerInSkull(elephant) >= 0)
            {
                return st.Last == 2 ? GrabAfterSecond : GrabAfterFirst;
            }
            // stab 2 starts with the dagger raised, as the grab ends; stab 1 draws it
            return Kills(elephant) ? LastStab : st.Drawn || st.Stabbed ? 2 : 1;
        }

        private void StartStab(Agent elephant, Agent rider, Stabbing st, int which, float progress, float now)
        {
            Move before;
            int gait = _moves.TryGetValue(elephant.Index, out before) ? before.Gait : Standing;
            gait = GaitFor(elephant.Velocity.AsVec2.Length, gait);
            Move m = new Move
            {
                Stab = which,
                Gait = gait,
                Action = _stab[which - 1][gait],
                Duration = which == LastStab ? CrashDuration : StabDuration,
                Progress = progress,
                LastPut = now,
                LastGait = now
            };
            _moves[elephant.Index] = m;
            st.Last = which;
            st.LastSeen = now;
            if (progress <= 0f)
            {
                st.Hit = false;
                st.Pulled = false;
                st.LetGo = false;
            }
            elephant.SetActionChannel(0, ref m.Action, true, blendInPeriod: 0.12f, startProgress: progress);
            StabLog((which > LastStab ? "grab " : "stab ") + which + (which == LastStab ? " (kills)" : "") + ": " + rider.Name + " on "
                    + elephant.Name + ", health " + elephant.Health.ToString("0") + " of "
                    + elephant.HealthLimit.ToString("0") + ", " + ForwardSpeed(elephant).ToString("0.0") + " m/s"
                    + (progress > 0f ? ", from " + progress.ToString("0.00") : ""));
        }

        /// <summary>What happens during a stab, up to and including the killing one's hit.</summary>
        private void TickOneStab(Agent elephant, Stabbing st, Move m, float now)
        {
            float frame = m.Progress * (m.Stab == LastStab ? ElephantCrashPath.CrashLastFrame
                                                           : ElephantCrashPath.StabLastFrame);
            KeepHandsFree(st);
            if (m.Stab > LastStab)
            {
                TickGrab(elephant, st, frame);
                return;
            }
            if (!st.Drawn && !st.LetGo && (frame >= DrawFrame || st.Last > 1))
            {
                st.Drawn = true;
                GiveDagger(st);
            }
            if (!st.Hit && frame >= StabHitFrame)
            {
                st.Hit = true;
                StabLands(elephant, st, m, now);
            }
            if (st.Hit && !st.LetGo && !st.Dying && frame >= StabLetGoFrame)
            {
                st.LetGo = true;
                TakeDagger(st);
                LeaveDagger(elephant, st);
            }
            Bleed(elephant, st, frame);
        }

        /// <summary>He takes the dagger out of the wound. The next stab is a clip of its own.</summary>
        private void TickGrab(Agent elephant, Stabbing st, float frame)
        {
            if (!st.Drawn && frame >= GrabFrame)
            {
                int at = DaggerInSkull(elephant);
                if (at >= 0)
                {
                    st.Dagger = elephant.GetAttachedWeapon(at).Item;
                    elephant.DeleteAttachedWeapon(at);
                }
                st.Drawn = true;
                GiveDagger(st);
            }
            if (!st.Pulled && frame >= GrabPullFrame)
            {
                st.Pulled = true;
                Gush(elephant);
                StabLog("grab: " + st.Rider.Name + " has the dagger out of " + elephant.Name + "'s skull");
            }
        }

        private void Bleed(Agent elephant, Stabbing st, float frame)
        {
            if (st.Hit && !st.Pulled && !st.Dying && frame >= StabPullFrame)
            {
                st.Pulled = true;
                Gush(elephant);                         // the wound itself bleeds in Blood.cs
            }
        }

        private void StabLands(Agent elephant, Stabbing st, Move m, float now)
        {
            st.Stabbed = true;
            OpenWound(elephant, now);
            StabSound(elephant);
            LogDagger(elephant, st);
            ElephantState s = State(elephant);
            Vec2 behind = elephant.Position.AsVec2 - Forward(elephant) * 5f;
            if (!Kills(elephant))
            {
                elephant.Health -= StabDamage(elephant);
                int left = (int)Math.Ceiling(Math.Max(1f, elephant.Health) / StabDamage(elephant));
                StabLog("stab " + m.Stab + " lands: " + elephant.Name + " has " + elephant.Health.ToString("0")
                        + " health left, " + left + " more to kill it");
                if (s.Panicking)
                {
                    PlayHitScream(elephant, "stabbed by its rider");
                }
                else
                {
                    StartPanic(elephant, s, "its rider stabbed it", behind, false);
                }
                TellPlayer("You stab your elephant in the skull! " + (left == 1 ? "One more stab" : left + " more stabs")
                           + " will kill it.", true);
                return;
            }

            // It was hurt by something else since the stab began: this one kills after all.
            if (m.Stab != LastStab)
            {
                StartStab(elephant, st.Rider, st, LastStab, StabHitFrame / ElephantCrashPath.CrashLastFrame, now);
            }
            st.Dying = true;                            // from here on no blow reaches it
            st.DyingSince = now;
            elephant.Health = 1f;
            if (s.Panicking)
            {
                PlayHitScream(elephant, "the killing stab");
            }
            else
            {
                StartPanic(elephant, s, "the killing stab", behind, false);
            }
            // it runs on straight ahead until its legs give way
            s.LegDirection = Forward(elephant);
            s.LegTarget = elephant.Position.AsVec2 + s.LegDirection * PanicLegDistance;
            s.NextScriptedOrder = 0f;
            StabLog("the killing stab lands: " + elephant.Name + " at " + ForwardSpeed(elephant).ToString("0.0") + " m/s");
        }

        // ---------------------------------------------------------------------
        // the crash

        private void TickCrash(Agent elephant, Stabbing st, Move m, float now)
        {
            if (m == null || now - st.DyingSince > CrashDuration + 2f)
            {
                MakeDead(elephant, st, "the crash clip was lost");
                return;
            }
            float frame = m.Progress * ElephantCrashPath.CrashLastFrame;
            if (!st.RiderThrown)
            {
                KeepHandsFree(st);
            }
            Bleed(elephant, st, frame);
            if (!st.LetGo && frame >= LetGoFrame)
            {
                st.LetGo = true;
                TakeDagger(st);
                LeaveDagger(elephant, st);
            }
            if (!st.Collapsed && frame >= CollapseFrame)
            {
                st.Collapsed = true;
                PlaySound(_soundDeath, "death of " + elephant.Name, HeadPosition(elephant), elephant);
                Gush(elephant);
                TellPlayer("You have killed your elephant!", true);
            }
            if (!st.RiderThrown && frame >= ElephantCrashPath.ThrowFrame[0])
            {
                st.RiderThrown = true;
                st.ThrownAt = now;
                ThrowRider(elephant, st);
            }
            if (st.RiderThrown && !st.RiderDone)
            {
                TickRiderThrown(elephant, st, now);
            }
            if (!st.CrewThrown && frame >= ElephantCrashPath.ThrowFrame[1])
            {
                st.CrewThrown = true;
                List<Agent> crew = ElephantCrewBehavior.ThrowOff(elephant);
                for (int i = 0; i < crew.Count; i++)
                {
                    Fly(crew[i], elephant, 1 + i % 2);
                }
            }
            // not before the men it threw are down: the blow of their landing is the elephant's
            if (frame >= ElephantCrashPath.DeadFrame + LandingGrace
                || (frame >= ElephantCrashPath.DeadFrame && !HasMenInTheAir(elephant)))
            {
                MakeDead(elephant, st, "it lies");
            }
        }

        private void ThrowRider(Agent elephant, Stabbing st)
        {
            Agent rider = st.Rider;
            TakeDagger(st);
            if (!rider.IsActive() || !ReferenceEquals(rider.MountAgent, elephant))
            {
                st.RiderDone = true;
                return;
            }
            // his clip has priority: let go of it, or the game could not throw him
            ActionIndexCache none = ActionIndexCache.act_none;
            rider.SetActionChannel(0, ref none, true, blendInPeriod: 0f);
            Hit(elephant, rider, 1, 200, Forward(elephant).ToVec3(0.3f).NormalizedCopy(),
                BlowFlags.KnockBack | BlowFlags.KnockDown | BlowFlags.CanDismount, 0f);
            StabLog("crash: " + rider.Name + " is thrown");
        }

        /// <summary>He flies once the game has him off the elephant.</summary>
        private void TickRiderThrown(Agent elephant, Stabbing st, float now)
        {
            Agent rider = st.Rider;
            if (!rider.IsActive())
            {
                st.RiderDone = true;
                return;
            }
            if (rider.MountAgent == null)
            {
                st.RiderDone = true;
                StabLog("crash: " + rider.Name + " is off after " + (now - st.ThrownAt).ToString("0.00") + " s");
                Fly(rider, elephant, 0);
                return;
            }
            if (now - st.ThrownAt > 0.4f)
            {
                rider.EventControlFlags |= Agent.EventControlFlag.Dismount;
            }
        }

        private void MakeDead(Agent elephant, Stabbing st, string why)
        {
            Log.Write("crash: " + elephant.Name + " dies, " + why + " (" + ForwardSpeed(elephant).ToString("0.0") + " m/s)");
            _moves.Remove(elephant.Index);
            TakeDagger(st);
            bool lies = st.Collapsed && _crashDead.Index >= 0;
            try
            {
                if (lies)
                {
                    WoundedLies(elephant);
                    elephant.Health = 0f;
                    elephant.MakeDead(true, _crashDead, -1);
                }
            }
            catch (Exception ex)
            {
                Log.Write("crash: MakeDead threw " + ex.GetType().Name + ": " + ex.Message);
            }
            if (elephant.IsActive())
            {
                if (lies)
                {
                    Log.Write("crash: it is still alive after MakeDead, killing it the usual way");
                }
                st.Dying = false;                       // let the blow through
                Blow b = new Blow(elephant.Index);
                b.DamageType = DamageTypes.Pierce;
                b.InflictedDamage = 1000;
                b.BaseMagnitude = 100f;
                b.GlobalPosition = HeadPosition(elephant);
                b.Direction = new Vec3(0f, 0f, -1f);
                b.SwingDirection = b.Direction;
                b.BoneIndex = elephant.Monster.HeadLookDirectionBoneIndex;
                b.VictimBodyPart = BoneBodyPartType.Head;
                b.DamageCalculated = true;
                elephant.Die(b);
            }
        }

        // ---------------------------------------------------------------------
        // thrown

        private void Fly(Agent man, Agent elephant, int path)
        {
            if (man == null || !man.IsActive() || IsFlying(man) || !HasClip(man, _thrown[path]))
            {
                return;
            }
            Vec2 forward = Forward(elephant);
            Flight f = new Flight
            {
                Man = man, Elephant = elephant, Path = path, From = elephant.Position, Feet = man.Position,
                Forward = forward, Right = new Vec2(forward.y, -forward.x),
                Speed = Math.Max(0f, ForwardSpeed(elephant)), Share = 1f
            };
            // not off the map, onto a roof or over a wall
            while (f.Share > 0.2f && !GoodLanding(f))
            {
                f.Share -= 0.25f;
            }
            _flights.Add(f);
            StabLog("crash: " + man.Name + " flies, " + (FlightPlace(f, ElephantCrashPath.LandFrame[path])
                    - f.From).AsVec2.Length.ToString("0.0") + " m");
        }

        private static Vec3 FlightPlace(Flight f, float frame)
        {
            float right = At(ElephantCrashPath.Right[f.Path], frame);
            float front = At(ElephantCrashPath.Front[f.Path], frame)
                          + (f.Speed - ElephantCrashPath.ElephantSpeed[f.Path]) * frame / FramesPerSecond;
            float right0 = ElephantCrashPath.Right[f.Path][0];
            float front0 = ElephantCrashPath.Front[f.Path][0];
            return f.From + (f.Right * (right0 + (right - right0) * f.Share)
                             + f.Forward * (front0 + (front - front0) * f.Share)).ToVec3(0f);
        }

        private bool GoodLanding(Flight f)
        {
            Vec3 land = FlightPlace(f, ElephantCrashPath.LandFrame[f.Path]);
            land.z += 1f;
            land.z = GroundAt(land, f.From.z);
            return Mission.IsPositionInsideBoundaries(land.AsVec2) && Math.Abs(land.z - f.From.z) < 4f
                   && Mission.Scene.GetNavigationMeshForPosition(ref land) != UIntPtr.Zero;
        }

        private void TickFlights(float now, float dt)
        {
            for (int i = _flights.Count - 1; i >= 0; i--)
            {
                Flight f = _flights[i];
                bool done = true;
                try
                {
                    done = TickFlight(f, now, dt);
                }
                catch (Exception ex)
                {
                    Log.Write("crash: a flight failed: " + ex.GetType().Name + ": " + ex.Message);
                }
                if (done)
                {
                    _flights.RemoveAt(i);
                    StopFlying(f);
                }
            }
        }

        /// <returns>true when it is over</returns>
        private bool TickFlight(Flight f, float now, float dt)
        {
            Agent man = f.Man;
            if (!man.IsActive())
            {
                return true;
            }
            f.Frame += dt * FramesPerSecond;
            float frame = Math.Min(f.Frame, ElephantCrashPath.LandFrame[f.Path]);
            Vec3 next = FlightPlace(f, frame);
            next.z = GroundAt(next, f.From.z);
            Vec3 waist = new Vec3(0f, 0f, 1f);
            if (!f.Stopped && f.Frame > 6f && Blocked(f.Feet + waist, next + waist))
            {
                f.Stopped = true;                       // a wall: down it
            }
            if (!f.Stopped)
            {
                f.Feet = next;
            }
            man.TeleportToPosition(f.Feet);
            Vec2 facing = f.Forward;
            man.SetMovementDirection(ref facing);
            if (!ReferenceEquals(man, Mission.MainAgent))
            {
                man.LookDirection = facing.ToVec3(0f);  // the player looks where he likes
            }
            float progress = Math.Min(0.99f, f.Frame / ElephantCrashPath.LastFrame[f.Path]);
            bool playing = man.GetCurrentAction(0).Index == _thrown[f.Path].Index;
            if (now - f.LastSet > 0.1f
                && (!playing || Math.Abs(man.GetCurrentActionProgress(0) - progress) > 0.05f))
            {
                man.SetActionChannel(0, ref _thrown[f.Path], true, blendInPeriod: f.LastSet < 0f ? 0.08f : 0f,
                                     startProgress: progress);
                f.LastSet = now;
            }
            if (f.Frame < ElephantCrashPath.LandFrame[f.Path])
            {
                return false;
            }
            StopFlying(f);
            if (IsOurElephant(f.Elephant))              // somebody must own the blow
            {
                int damage = f.Path == 0 ? CrashRiderDamage : CrashCrewDamage;
                Hit(f.Elephant, man, damage, damage, f.Forward.ToVec3(0f),
                    BlowFlags.KnockBack | BlowFlags.KnockDown, 0f);
            }
            StabLog("crash: " + man.Name + " lands, health " + man.Health.ToString("0"));
            return true;
        }

        private void StopFlying(Flight f)
        {
            if (f.Man.IsActive() && f.Man.GetCurrentAction(0).Index == _thrown[f.Path].Index)
            {
                ActionIndexCache none = ActionIndexCache.act_none;
                f.Man.SetActionChannel(0, ref none, true);
            }
        }

        // ---------------------------------------------------------------------
        // where the wound is, and the sound (blood: Blood.cs)

        private static Vec3 InWorld(Agent elephant, Vec3 inHead)
        {
            MatrixFrame bone = elephant.GetBoneEntitialFrame(elephant.Monster.HeadLookDirectionBoneIndex, false);
            Vec3 local = bone.TransformToParent(ref inHead);
            MatrixFrame frame = elephant.Frame;
            return frame.TransformToParent(ref local);
        }

        private void StabSound(Agent elephant)
        {
            try
            {
                Mission.MakeSound(CombatSoundContainer.SoundCodeMissionCombatPierceHigh, InWorld(elephant, WoundInHead),
                                  false, true, -1, -1);
            }
            catch (Exception ex)
            {
                StabLog("stab: sound failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        // ---------------------------------------------------------------------
        // his hands

        private void PutWeaponsAway(Stabbing st)
        {
            st.Main = st.Rider.GetPrimaryWieldedItemIndex();
            st.Off = st.Rider.GetOffhandWieldedItemIndex();
            KeepHandsFree(st);
        }

        /// <summary>A weapon in his hand would pull his arms out of the clip, and the AI likes to draw one.</summary>
        private static void KeepHandsFree(Stabbing st)
        {
            Agent man = st.Rider;
            if (!man.IsActive() || st.Sheathed > 100)
            {
                return;
            }
            if (man.GetPrimaryWieldedItemIndex() != EquipmentIndex.None)
            {
                st.Sheathed++;
                man.TryToSheathWeaponInHand(Agent.HandIndex.MainHand, Agent.WeaponWieldActionType.Instant);
            }
            if (man.GetOffhandWieldedItemIndex() != EquipmentIndex.None)
            {
                st.Sheathed++;
                man.TryToSheathWeaponInHand(Agent.HandIndex.OffHand, Agent.WeaponWieldActionType.Instant);
            }
            if (man.GetCurrentAction(1).Index >= 0
                && man.GetCurrentAction(1).Index != ActionIndexCache.act_none.Index)
            {
                ActionIndexCache none = ActionIndexCache.act_none;
                man.SetActionChannel(1, ref none, true);
            }
        }

        private static ItemObject FindDagger()
        {
            foreach (string id in Daggers)
            {
                ItemObject item = MBObjectManager.Instance.GetObject<ItemObject>(id);
                if (item != null && item.PrimaryWeapon != null)
                {
                    return item;
                }
            }
            foreach (ItemObject item in MBObjectManager.Instance.GetObjectTypeList<ItemObject>())
            {
                if (item.PrimaryWeapon != null && item.PrimaryWeapon.WeaponClass == WeaponClass.Dagger)
                {
                    return item;
                }
            }
            Log.Write("stab: no dagger item in the game, he stabs with bare hands");
            return null;
        }

        /// <summary>Attached to a bone the way the game attaches an arrow that has hit.</summary>
        private void Attach(Agent to, sbyte bone, ItemObject dagger, Vec3 grip, Vec3 blade)
        {
            if (dagger == null || bone < 0)
            {
                return;
            }
            try
            {
                MatrixFrame local = MatrixFrame.Identity;
                blade.Normalize();
                // any direction that is not the blade's gives its flat side
                Vec3 side = Vec3.CrossProduct(Math.Abs(blade.z) > 0.9f ? new Vec3(0f, 1f, 0f) : new Vec3(0f, 0f, 1f), blade);
                side.Normalize();
                local.rotation.u = blade;
                local.rotation.s = side;
                local.rotation.f = Vec3.CrossProduct(blade, side);
                local.origin = grip;
                to.AttachWeaponToBone(new MissionWeapon(dagger, null, null), null, bone, ref local);
            }
            catch (Exception ex)
            {
                StabLog("stab: attaching the dagger failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private void GiveDagger(Stabbing st)
        {
            Attach(st.Rider, st.Rider.Monster.MainHandBoneIndex, st.Dagger, GripInHand, BladeInHand);
        }

        private void LeaveDagger(Agent elephant, Stabbing st)
        {
            if (DaggerInSkull(elephant) >= 0)
            {
                return;                                 // never two
            }
            Attach(elephant, elephant.Monster.HeadLookDirectionBoneIndex, st.Dagger, GripInHead, BladeInHead);
        }

        /// <summary>The dagger the rider left in its skull, among the weapons that stick in it, or -1.</summary>
        private static int DaggerInSkull(Agent elephant)
        {
            sbyte head = elephant.Monster.HeadLookDirectionBoneIndex;
            for (int i = elephant.GetAttachedWeaponsCount() - 1; i >= 0; i--)
            {
                ItemObject item = elephant.GetAttachedWeapon(i).Item;
                if (item != null && item.PrimaryWeapon != null && item.PrimaryWeapon.WeaponClass == WeaponClass.Dagger
                    && elephant.GetAttachedWeaponBoneIndex(i) == head)
                {
                    return i;
                }
            }
            return -1;
        }

        private void TakeDagger(Stabbing st)
        {
            if (!st.Drawn || st.Dagger == null)
            {
                return;
            }
            st.Drawn = false;
            try
            {
                Agent man = st.Rider;
                if (!man.IsActive())
                {
                    return;
                }
                for (int i = man.GetAttachedWeaponsCount() - 1; i >= 0; i--)
                {
                    if (ReferenceEquals(man.GetAttachedWeapon(i).Item, st.Dagger)
                        && man.GetAttachedWeaponBoneIndex(i) == man.Monster.MainHandBoneIndex)
                    {
                        man.DeleteAttachedWeapon(i);
                        return;
                    }
                }
            }
            catch (Exception ex)
            {
                StabLog("stab: taking the dagger away failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        /// <summary>How well the hand meets the skull in the game: for the log.</summary>
        private void LogDagger(Agent elephant, Stabbing st)
        {
            Agent man = st.Rider;
            MatrixFrame hand = man.GetBoneEntitialFrame(man.Monster.MainHandBoneIndex, false);
            MatrixFrame frame = man.Frame;
            Vec3 at = frame.TransformToParent(ref hand.origin);
            Vec3 wound = InWorld(elephant, WoundInHead);
            StabLog("stab: the wound is " + (wound.z - elephant.Position.z).ToString("0.00") + " m up (3.9 in the clip), "
                    + "the hand " + (at - wound).Length.ToString("0.00") + " m from it (0.2 in the clip), he plays "
                    + man.GetCurrentAction(0).Index + " and " + man.GetCurrentAction(1).Index + " with his arms, dagger "
                    + (st.Dagger != null ? st.Dagger.StringId : "none") + ", bone " + man.Monster.MainHandBoneIndex);
        }

        // ---------------------------------------------------------------------
        // the end of it

        private void StopStabbing(Stabbing st, string why)
        {
            _stabs.Remove(st.Elephant.Index);
            TakeDagger(st);
            Agent man = st.Rider;
            if (man.IsActive())
            {
                if (st.Main != EquipmentIndex.None)
                {
                    man.TryToWieldWeaponInSlot(st.Main, Agent.WeaponWieldActionType.WithAnimation, false);
                }
                if (st.Off != EquipmentIndex.None)
                {
                    man.TryToWieldWeaponInSlot(st.Off, Agent.WeaponWieldActionType.WithAnimation, false);
                }
            }
            StabLog("stabbing over: " + why + "; sheathed " + st.Sheathed + " times");
        }

        /// <summary>The elephant died or left: nothing of ours may stay on the rider.</summary>
        private void DropStaleStabs()
        {
            if (_stabs.Count == 0)
            {
                return;
            }
            _stabsOver.Clear();
            foreach (KeyValuePair<int, Stabbing> kv in _stabs)
            {
                if (!IsOurElephant(kv.Value.Elephant))
                {
                    _stabsOver.Add(kv.Key);
                }
            }
            foreach (int key in _stabsOver)
            {
                Stabbing st = _stabs[key];
                if (st.Dying && st.RiderThrown)
                {
                    _stabs.Remove(key);                 // the crash: he is on the ground, his hands are free
                    continue;
                }
                StopStabbing(st, "the elephant is dead");
            }
        }
    }
}
