using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.Engine;
using TaleWorlds.InputSystem;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The head ram, and the trunk's grab and throw (user, 2026-12-25).
    ///
    /// Space is the ram and Q the throw, standing or moving: see Moves.cs for the three clips each has.
    ///
    /// RAM (act_elephant_head_ram*, 66 frames, forehead lands at frame 26). TickAttack strikes
    /// everyone in front of the head, as it does for the other attacks; TickRamStructure also hits
    /// the gate, door or other breakable thing the forehead meets.
    ///
    /// THROW (act_elephant_trunk_throw*, 112 frames). The trunk closes round an ankle at frame 21,
    /// yanks the man up, swings him about overhead and lets go at frame 75. One enemy on foot is
    /// picked by where he will be as it closes, and no elephant tramples him from then on. He plays his own clip (act_elephant_victim_held) in step with the
    /// elephant's while his agent is kept on the ground under the trunk tip, then the flying clip
    /// (act_elephant_victim_fly) while it is moved along the ground, and takes one blow where he
    /// lands. All the height is in the clips. Every way out
    /// of a hold (attack cut short, elephant killed, an exception) must end in Land or Free, which
    /// stop his clip.
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        public const int RamDamage = 90;
        public const int ThrowDamage = 100;

        /// <summary>
        /// Per ram, against gates and other breakable objects. The game's castle gates have
        /// thousands of hit points, so an elephant helps a siege rather than opening it alone.
        /// </summary>
        public const int RamStructureDamage = 400;

        // fractions of the clips
        private const float RamWindowStart = 23f / 65f;
        private const float RamWindowEnd = 33f / 65f;
        private const float RamLandsAfter = 26f / FramesPerSecond;
        private const float ReserveStart = 8f / ElephantThrowPath.LastFrame;
        private const float GrabStart = 14f / ElephantThrowPath.LastFrame;
        private const float GrabEnd = 25f / ElephantThrowPath.LastFrame;
        private const float ReleaseAt = (float)ElephantThrowPath.ReleaseFrame / ElephantThrowPath.LastFrame;

        /// <summary>Where the trunk can pick a man up, in the elephant's frame, metres.</summary>
        private const float GrabNear = 2.0f;
        private const float GrabFar = 5.5f;
        private const float GrabBest = 4.0f;            // where the clip's trunk closes
        private const float GrabHalfWidth = 1.6f;
        private const float GrabFarPerSpeed = 0.25f;    // more room for a moving elephant, per m/s
        private const float GrabFarMore = 2f;           // at most

        private const float WaistHeight = 1.0f;
        private const float PullInTime = 0.3f;

        private const float ThrowForwardSpeed = 14f;       // about 30 m in the clip's 2 s, standing
        private const float Gravity = 9.81f;
        private const float MaxHoldTime = 5f;

        /// <summary>How often an AI rider throws somebody instead of ramming.</summary>
        private const float AiThrowChance = 0.25f;
        private const float AiThrowChanceMoving = 0.12f;
        private const float AiThrowCooldown = 20f;

        private const string TrunkSkeletonName = "elephant_skeleton.001";
        private const string TrunkTipBoneName = "RigTrunk11_082";
        private const sbyte TrunkTipBoneFallback = 52;  // its index in the compiled skeleton
        private const string TrunkEndBoneName = "RigTrunk12_083";
        private const sbyte TrunkEndBoneFallback = 53;
        private static sbyte _trunkTip = -1;
        private static sbyte _trunkEnd = -1;

        // by gait: standing, walking, running
        private ActionIndexCache[] _ram, _throw, _victimHeld;
        private ActionIndexCache _victimFly;

        private sealed class Hold
        {
            public Agent Elephant;
            public Agent Victim;
            public float Since;             // when he was grabbed, then when he was let go
            public bool Flying;
            public bool Thrown;             // let go by the throw, not dropped
            public int Gait;                // whose held clip he plays
            public int LastGait;
            public float GaitSince = float.MinValue;
            public Vec3 From;               // where he stood
            public Vec3 Feet;
            public Vec3 Velocity;
            public Vec2 Facing;             // he faces the elephant
            public float LastSet = float.MinValue;
            public float Frame;             // of the flying clip
            public float LastHeightLog = float.MinValue;
        }

        private readonly List<Hold> _holds = new List<Hold>();

        // by elephant Agent.Index
        private readonly HashSet<int> _grabTried = new HashSet<int>();  // this throw has its man
        private readonly HashSet<int> _ramHitDone = new HashSet<int>(); // this ram met something
        private readonly Dictionary<int, float> _nextAiThrow = new Dictionary<int, float>();
        private int _specialLogs;

        private void ResolveSpecials()
        {
            _ram = Clips("act_elephant_head_ram");
            _throw = Clips("act_elephant_trunk_throw");
            _victimHeld = Clips("act_elephant_victim_held");
            _victimFly = ActionIndexCache.Create("act_elephant_victim_fly");
            Log.Write("special attacks resolved: ram=" + Indices(_ram) + " throw=" + Indices(_throw)
                      + " victim=" + Indices(_victimHeld) + "/" + _victimFly.Index);
        }

        private static ActionIndexCache[] Clips(string name)
        {
            return new[]
            {
                ActionIndexCache.Create(name), ActionIndexCache.Create(name + "_walk"),
                ActionIndexCache.Create(name + "_run")
            };
        }

        private static string Indices(ActionIndexCache[] clips)
        {
            return clips[0].Index + "," + clips[1].Index + "," + clips[2].Index;
        }

        private void SpecialLog(string text)
        {
            if (_specialLogs++ < 300)
            {
                Log.Write(text);
            }
        }

        private static bool IsOneOf(int action, ActionIndexCache[] clips)
        {
            return clips != null && action >= 0
                   && (action == clips[0].Index || action == clips[1].Index || action == clips[2].Index);
        }

        /// <summary>The ram's standing clip, by its own name or as the game's rear or kick.</summary>
        private bool IsStandingRam(int action)
        {
            return _ram != null && action >= 0
                   && (action == _ram[Standing].Index || action == _rearHorse.Index
                       || action == _rearElephant.Index || action == _kickHorse.Index
                       || action == _kickElephant.Index);
        }

        private bool IsRam(int action)
        {
            return IsOneOf(action, _ram) || IsStandingRam(action);
        }

        private bool IsThrow(int action)
        {
            return IsOneOf(action, _throw);
        }

        /// <summary>Is this man in an elephant's trunk, about to be, or flying from one?</summary>
        private bool IsHeld(Agent a)
        {
            if (IsFlying(a))
            {
                return true;                            // thrown off a crashing elephant
            }
            foreach (Hold h in _holds)
            {
                if (ReferenceEquals(h.Victim, a))
                {
                    return true;
                }
            }
            foreach (Move m in _moves.Values)
            {
                if (ReferenceEquals(m.Reserved, a))
                {
                    return true;
                }
            }
            return false;
        }

        // ---------------------------------------------------------------------
        // starting them

        private void TickPlayerSpecials(Agent elephant)
        {
            Agent rider = elephant.RiderAgent;
            if (rider == null || !rider.IsActive() || !ReferenceEquals(rider, Mission.MainAgent)
                || !rider.IsPlayerControlled)
            {
                return;
            }
            if (!Pressed(ElephantHotKeys.ThrowKey))
            {
                return;
            }
            if (InMove(elephant) || IsAttackAction(elephant.GetCurrentAction(0).Index) || IsPanicking(elephant)
                || ElephantKneelBehavior.IsKneeling(elephant))
            {
                SpecialLog("trunk throw key ignored: " + elephant.Name + " is attacking, panicking or kneeling");
                return;
            }
            StartMove(elephant, false, "the player, trunk throw");
        }

        private static bool Pressed(InputKey key)
        {
            return key != InputKey.Invalid && Input.IsKeyPressed(key);
        }

        /// <summary>Does this AI elephant throw somebody now, rather than ram?</summary>
        private bool WantsThrow(Agent elephant, Agent rider, float now)
        {
            bool moving = GaitFor(elephant.Velocity.AsVec2.Length, Standing) != Standing;
            float next;
            if (_throw[Standing].Index < 0
                || MBRandom.RandomFloat >= (moving ? AiThrowChanceMoving : AiThrowChance)
                || (_nextAiThrow.TryGetValue(elephant.Index, out next) && now < next)
                || FindManToLift(elephant, rider, 0f) == null)
            {
                return false;
            }
            _nextAiThrow[elephant.Index] = now + AiThrowCooldown;
            return true;
        }

        // ---------------------------------------------------------------------
        // the ram against things

        private void TickRamStructure(Agent elephant)
        {
            float progress;
            if (!IsRam(CurrentMove(elephant, out progress)))
            {
                _ramHitDone.Remove(elephant.Index);
                return;
            }
            if (!_damaging || progress < RamWindowStart || progress > RamWindowEnd
                || _ramHitDone.Contains(elephant.Index))
            {
                return;
            }
            Vec3 forward = Forward(elephant).ToVec3(0f);
            Vec3 head = HeadPosition(elephant);
            Vec3 from = head - forward * 0.5f;
            float distance;
            Vec3 at;
            WeakGameEntity entity;
            if (!Mission.Scene.RayCastForClosestEntityOrTerrain(from, head + forward * 2.2f, out distance,
                                                               out at, out entity, 0.3f)
                || !entity.IsValid)
            {
                return;
            }
            DestructableComponent target = null;
            for (int up = 0; up < 6 && entity.IsValid && target == null; up++)
            {
                target = entity.GetFirstScriptOfType<DestructableComponent>();
                entity = entity.Parent;
            }
            _ramHitDone.Add(elephant.Index);            // one thing per ram, breakable or not
            Agent rider = elephant.RiderAgent;
            if (target == null || target.IsDestroyed || target.IsDisabled
                || (rider != null && rider.Team != null && target.BattleSide != BattleSideEnum.None
                    && target.BattleSide == rider.Team.Side))
            {
                return;
            }
            // The game takes no damage from an empty weapon, and gates only from boulders.
            ItemObject boulder = Game.Current.ObjectManager.GetObject<ItemObject>("boulder");
            if (boulder == null)
            {
                SpecialLog("head ram: no boulder item, breakable objects cannot be hit");
                return;
            }
            float before = target.HitPoint;
            MissionWeapon weapon = new MissionWeapon(boulder, null, null);
            target.TriggerOnHit(rider ?? elephant, RamStructureDamage, at, forward, ref weapon, -1, null);
            SpecialLog("head ram: " + elephant.Name + " hit " + target.GameEntity.Name + ", "
                       + before.ToString("0") + " -> " + target.HitPoint.ToString("0") + " hit points");
        }

        // ---------------------------------------------------------------------
        // the grab

        private void TickGrab(Agent elephant, float now)
        {
            Move m;
            if (!_moves.TryGetValue(elephant.Index, out m) || m.Ram || m.Stab > 0)
            {
                _grabTried.Remove(elephant.Index);
                return;
            }
            Agent rider = elephant.RiderAgent;
            m.Reserved = null;                          // chosen again every tick until he is taken
            if (!_damaging || rider == null || m.Progress < ReserveStart || m.Progress > GrabEnd
                || _grabTried.Contains(elephant.Index))
            {
                return;
            }
            Agent man = FindManToLift(elephant, rider, m.Progress);
            if (man == null)
            {
                return;
            }
            m.Reserved = man;
            if (m.Progress < GrabStart)
            {
                return;
            }
            _grabTried.Add(elephant.Index);
            _holds.Add(new Hold
            {
                Elephant = elephant, Victim = man, Since = now, From = man.Position, Feet = man.Position,
                Facing = Forward(elephant) * -1f, Gait = m.Gait, LastGait = m.Gait
            });
            m.Reserved = null;                          // held from here on
            SpecialLog("trunk throw: " + elephant.Name + " grabbed " + man.Name + " at "
                       + ForwardSpeed(elephant).ToString("0.0") + " m/s");
        }

        /// <summary>
        /// The enemy on foot who will be nearest the trunk when it closes, for a throw that is this
        /// far along: a running elephant covers metres before that. Never the player: being carried
        /// about with no say in it is no fun, and the camera follows him.
        /// </summary>
        private Agent FindManToLift(Agent elephant, Agent rider, float progress)
        {
            Vec2 origin = elephant.Position.AsVec2;
            Vec2 forward = Forward(elephant);
            Vec2 side = new Vec2(forward.y, -forward.x);
            float wait = TimeToGrab(progress);
            Vec2 speed = elephant.Velocity.AsVec2;
            float far = GrabFar + Math.Min(GrabFarMore, speed.Length * GrabFarPerSpeed);
            // the 3 m are for men who are walking themselves
            CollectNearby(origin + speed * wait + forward * ((GrabNear + far) * 0.5f),
                          (far - GrabNear) * 0.5f + GrabHalfWidth + 3f * wait);
            Agent best = null;
            float bestSq = float.MaxValue;
            foreach (Agent a in _nearby)
            {
                if (!a.IsHuman || !IsVictim(elephant, a) || a.MountAgent != null || a.IsMainAgent
                    || a.IsPlayerControlled || a.IsUsingGameObject || !a.IsEnemyOf(rider)
                    || !HasClip(a, _victimHeld[Standing]) || !HasClip(a, _victimHeld[Walking])
                    || !HasClip(a, _victimHeld[Running]) || !HasClip(a, _victimFly))
                {
                    continue;
                }
                Vec2 off = a.Position.AsVec2 - origin + (a.Velocity.AsVec2 - speed) * wait;
                float ahead = off.DotProduct(forward);
                float across = off.DotProduct(side);
                if (ahead < GrabNear || ahead > far || Math.Abs(across) > GrabHalfWidth
                    || Math.Abs(a.Position.z - elephant.Position.z) > 1.5f)
                {
                    continue;
                }
                float sq = (ahead - GrabBest) * (ahead - GrabBest) + across * across;
                if (sq < bestSq)
                {
                    bestSq = sq;
                    best = a;
                }
            }
            return best;
        }

        /// <summary>Seconds until the trunk closes, for a throw that is this far along.</summary>
        private static float TimeToGrab(float progress)
        {
            return Math.Max(0f, ElephantThrowPath.GrabFrame - progress * ElephantThrowPath.LastFrame)
                   / FramesPerSecond;
        }

        // ---------------------------------------------------------------------
        // carried, thrown, landed

        private void TickHolds(float now, float dt)
        {
            for (int i = _holds.Count - 1; i >= 0; i--)
            {
                Hold h = _holds[i];
                bool done;
                try
                {
                    done = TickHold(h, now, dt);
                }
                catch (Exception ex)
                {
                    Log.Write("trunk throw failed: " + ex.GetType().Name + ": " + ex.Message);
                    Free(h);
                    done = true;
                }
                if (done)
                {
                    _holds.RemoveAt(i);
                }
            }
        }

        /// <returns>true when it is over</returns>
        private bool TickHold(Hold h, float now, float dt)
        {
            Agent man = h.Victim;
            if (!man.IsActive())
            {
                Free(h);                                // killed in the air: the body just falls
                return true;
            }
            if (!h.Flying)
            {
                float progress = 0f;
                bool held = IsOurElephant(h.Elephant) && now - h.Since < MaxHoldTime
                            && IsThrow(CurrentMove(h.Elephant, out progress));
                if (held && progress < ReleaseAt)
                {
                    h.Facing = Forward(h.Elephant) * -1f;
                    Move m;
                    if (_moves.TryGetValue(h.Elephant.Index, out m) && m.Gait != h.Gait)
                    {
                        h.LastGait = h.Gait;
                        h.Gait = m.Gait;
                        h.GaitSince = now;
                    }
                    // until the trunk closes he is moved to where it will be then
                    Vec3 at = HeldPosition(h, progress * ElephantThrowPath.LastFrame, now)
                              + h.Elephant.Velocity.AsVec2.ToVec3(0f) * TimeToGrab(progress);
                    h.Feet = h.From + (at - h.From) * Smooth((now - h.Since) / PullInTime);
                    h.Feet.z = GroundAt(h.Feet, h.From.z);
                    Place(h, now, _victimHeld[h.Gait], progress, true);
                    LogHeight(h, now, "held at " + progress.ToString("0.00"));
                    return false;
                }
                h.Flying = true;
                h.Thrown = held;
                h.Since = now;
                h.Frame = held ? 0f : FallFrom(h);
                h.Velocity = held ? ThrowVelocity(h) : Vec3.Zero;
                SpecialLog("trunk throw: " + man.Name + (held
                    ? " thrown, " + h.Velocity.Length.ToString("0.0") + " m/s along the ground"
                    : " dropped, the throw was cut short; falls from frame " + h.Frame.ToString("0")));
            }

            // Along the ground here, up and down in his clip.
            h.Frame += dt * FramesPerSecond;
            Vec3 next = h.Feet + h.Velocity * dt;
            Vec3 up = new Vec3(0f, 0f, FlightHeight(h.Frame));
            if (h.Velocity.LengthSquared > 0.01f && Blocked(h.Feet + up, next + up))
            {
                h.Velocity = Vec3.Zero;                 // a wall: down it
                next = h.Feet;
            }
            next.z = GroundAt(next, h.From.z);
            h.Feet = next;
            bool landed = h.Frame >= ElephantThrowPath.LandFrame;
            Place(h, now, _victimFly, Math.Min(1f, h.Frame / ElephantThrowPath.FlyLastFrame), true);
            LogHeight(h, now, "flying at frame " + h.Frame.ToString("0"));
            if (landed)
            {
                Land(h);
            }
            return landed;
        }

        /// <summary>How high the flying clip carries him at this frame, metres.</summary>
        private static float FlightHeight(float frame)
        {
            float t = frame / FramesPerSecond;
            return Math.Max(0f, ElephantThrowPath.ReleaseHeight + ElephantThrowPath.ReleaseUpSpeed * t
                                - 0.5f * Gravity * t * t);
        }

        /// <summary>Where the flying clip comes down past the height the trunk has him at now.</summary>
        private static float FallFrom(Hold h)
        {
            float height = 0f;
            if (h.Elephant != null && h.Elephant.IsActive())
            {
                height = TrunkTip(h.Elephant).z - h.Feet.z - WaistHeight;
            }
            const float v = ElephantThrowPath.ReleaseUpSpeed;
            height = MBMath.ClampFloat(height, 0f, ElephantThrowPath.ReleaseHeight);
            return (v + (float)Math.Sqrt(v * v + 2f * Gravity * (ElephantThrowPath.ReleaseHeight - height)))
                   / Gravity * FramesPerSecond;
        }

        /// <summary>His hips above the ground as the game really shows them.</summary>
        private void LogHeight(Hold h, float now, string what)
        {
            if (now - h.LastHeightLog < 0.5f)
            {
                return;
            }
            h.LastHeightLog = now;
            SpecialLog("height: " + h.Victim.Name + " " + what + ": hips " + HipHeight(h.Victim, h.Feet.z)
                       + " m up, agent " + (h.Victim.Position.z - h.Feet.z).ToString("0.00") + ", trunk "
                       + (IsOurElephant(h.Elephant) ? (TrunkTip(h.Elephant).z - h.Feet.z).ToString("0.00") : "-")
                       + ", plays " + h.Victim.GetCurrentAction(0).Index + " at "
                       + h.Victim.GetCurrentActionProgress(0).ToString("0.00"));
        }

        private static float Smooth(float t)
        {
            t = MBMath.ClampFloat(t, 0f, 1f);
            return t * t * (3f - 2f * t);
        }

        private static bool HasClip(Agent man, ActionIndexCache action)
        {
            return action.Index >= 0 && MBActionSet.CheckActionAnimationClipExists(man.ActionSet, ref action);
        }

        /// <summary>
        /// Where the held man's agent belongs, so that the ankle his clip holds up is in the trunk's
        /// end. Only the ground position counts: TeleportToPosition puts a man on the surface below
        /// the point it is given (howdah crews, September; and again the first throws, which left
        /// him hanging at ground level), so his clips do all of the lifting.
        /// </summary>
        private static Vec3 HeldPosition(Hold h, float frame, float now)
        {
            float grabbed = Smooth((frame - ElephantThrowPath.GrabFrame) / 5f);
            float changed = Smooth((now - h.GaitSince) / GaitFade);
            float right = At(ElephantThrowPath.Right[h.LastGait], frame) * (1f - changed)
                          + At(ElephantThrowPath.Right[h.Gait], frame) * changed - ElephantThrowPath.AnkleRight * (1f - grabbed);
            float front = At(ElephantThrowPath.Front[h.LastGait], frame) * (1f - changed)
                          + At(ElephantThrowPath.Front[h.Gait], frame) * changed - ElephantThrowPath.AnkleFront * (1f - grabbed);
            Vec2 side = new Vec2(h.Facing.y, -h.Facing.x);
            return TrunkTip(h.Elephant) + (side * right + h.Facing * front).ToVec3(0f);
        }

        private static float At(float[] path, float frame)
        {
            frame = MBMath.ClampFloat(frame, 0f, path.Length - 1.001f);
            int i = (int)frame;
            return path[i] + (path[i + 1] - path[i]) * (frame - i);
        }

        private void Place(Hold h, float now, ActionIndexCache action, float progress, bool inStep)
        {
            Agent man = h.Victim;
            man.TeleportToPosition(h.Feet);
            Vec2 facing = h.Facing;
            man.SetMovementDirection(ref facing);
            man.LookDirection = facing.ToVec3(0f);
            bool playing = man.GetCurrentAction(0).Index == action.Index;
            if (playing && (!inStep || Math.Abs(man.GetCurrentActionProgress(0) - progress) < 0.03f
                            || now - h.LastSet < 0.1f))
            {
                return;
            }
            float fade = now - h.GaitSince < 0.05f ? GaitFade
                : now - h.LastSet < 0.3f && h.LastSet > 0f ? 0f : 0.1f;
            h.LastSet = now;
            man.SetActionChannel(0, ref action, true, blendInPeriod: fade, startProgress: progress);
        }

        /// <summary>His clips never end by themselves in a pose he could walk off from.</summary>
        private void StopVictimClip(Agent man)
        {
            int playing = man.GetCurrentAction(0).Index;
            if (IsOneOf(playing, _victimHeld) || (playing >= 0 && playing == _victimFly.Index))
            {
                ActionIndexCache none = ActionIndexCache.act_none;
                man.SetActionChannel(0, ref none, true);
            }
        }

        private void Free(Hold h)
        {
            try
            {
                if (h.Victim.IsActive())
                {
                    StopVictimClip(h.Victim);
                }
            }
            catch (Exception ex)
            {
                Log.Write("trunk throw: could not stop his clip: " + ex.Message);
            }
        }

        private void Land(Hold h)
        {
            Free(h);
            if (!IsOurElephant(h.Elephant))
            {
                return;                                 // nobody left to own the blow
            }
            int damage = h.Thrown ? ThrowDamage : ThrowDamage / 4;
            Vec3 dir = h.Velocity;
            dir.z = 0f;
            dir = dir.LengthSquared > 0.01f ? dir.NormalizedCopy() : Forward(h.Elephant).ToVec3(0f);
            Hit(h.Elephant, h.Victim, damage, damage, dir, BlowFlags.KnockBack | BlowFlags.KnockDown, 0f);
            Note("trunk throw", h.Elephant, h.Victim, damage, 0f, -1f);
        }

        /// <summary>
        /// The full throw, or a shorter one when the full one would put him somewhere he could
        /// never walk out of (off the map, on a roof, over a castle wall).
        /// </summary>
        private Vec3 ThrowVelocity(Hold h)
        {
            Vec2 forward = Forward(h.Elephant);
            // a running elephant's own speed goes into the throw
            Vec2 across = forward * (ThrowForwardSpeed + Math.Max(0f, ForwardSpeed(h.Elephant)));
            const float time = ElephantThrowPath.LandFrame / FramesPerSecond;
            for (float share = 1f; share > 0.2f; share -= 0.25f)
            {
                Vec2 land = h.Feet.AsVec2 + across * (share * time);
                // from where he is let go: a running elephant has carried him some way
                Vec3 there = new Vec3(land.x, land.y, h.Feet.z + 1f);
                there.z = GroundAt(there, h.Feet.z);
                if (Mission.IsPositionInsideBoundaries(land) && Math.Abs(there.z - h.Feet.z) < 4f
                    && Mission.Scene.GetNavigationMeshForPosition(ref there) != UIntPtr.Zero)
                {
                    return (across * share).ToVec3(0f);
                }
            }
            return Vec3.Zero;                           // let him fall where he hangs
        }

        private bool Blocked(Vec3 from, Vec3 to)
        {
            Vec3 waist = new Vec3(0f, 0f, WaistHeight);
            Vec3 step = to - from;
            step.z = 0f;
            Vec3 body = step.NormalizedCopy() * 0.4f;
            float distance;
            return Mission.Scene.RayCastForClosestEntityOrTerrain(from + waist, to + waist + body,
                                                                  out distance, 0.1f);
        }

        /// <summary>Ground height under a point, or the fallback where the scene has none.</summary>
        private float GroundAt(Vec3 at, float fallback)
        {
            float z = Mission.Scene.GetGroundHeightAtPosition(at + new Vec3(0f, 0f, 0.5f));
            return float.IsNaN(z) || Math.Abs(z - fallback) > 50f ? fallback : z;
        }

        private static Vec3 TrunkTip(Agent elephant)
        {
            if (_trunkTip < 0)
            {
                _trunkTip = TrunkBone(TrunkTipBoneName, TrunkTipBoneFallback);
                _trunkEnd = TrunkBone(TrunkEndBoneName, TrunkEndBoneFallback);
            }
            Vec3 local = (elephant.GetBoneEntitialFrame(_trunkTip, false).origin
                          + elephant.GetBoneEntitialFrame(_trunkEnd, false).origin) * 0.5f;
            MatrixFrame frame = elephant.Frame;
            return frame.TransformToParent(ref local);
        }

        private static sbyte TrunkBone(string name, sbyte fallback)
        {
            sbyte i = -1;
            try
            {
                i = Skeleton.GetBoneIndexFromName(TrunkSkeletonName, name);
            }
            catch (Exception ex)
            {
                Log.Write("trunk bone lookup threw: " + ex.Message);
            }
            Log.Write("trunk bone " + name + " is bone " + i + (i < 0 ? ", using " + fallback : ""));
            return i < 0 ? fallback : i;
        }
    }
}
