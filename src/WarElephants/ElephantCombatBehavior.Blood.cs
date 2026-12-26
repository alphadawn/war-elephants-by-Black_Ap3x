using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The blood of a stabbed elephant (2026-12-25). Only the game's own effects, and only while the
    /// player has blood switched on.
    ///
    /// ONLY psys_game_blood_sword_enter, _inside and _exit. They are the three the game uses for every hit
    /// (DefaultDamageParticleModel), and they are tinted dark red. psys_game_blood_1 to _7 are old leftovers
    /// with a white tint: with them the elephant bled SNOW (seen by the user, 2026-12-25).
    ///
    /// One of them is ten to fifty drops for half a second, made for a cut on a man. So the wound pours
    /// by repeating them quickly, to the left and the right in turn. _inside emits only while moving: it hangs
    /// on the head bone, one on each side, and comes off before the game stores the corpse.
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        private const string BloodStream = "psys_game_blood_sword_inside";
        private const string BloodSpurt = "psys_game_blood_sword_enter";
        private const string BloodSplatter = "psys_game_blood_sword_exit";

        private const float GushTime = 1.2f;            // after each stab
        private const float SpurtsUntil = 15f;
        private const float WoundOpen = 45f;
        private const float DeadBleeds = 14f;

        private sealed class Wound
        {
            public Agent Elephant;
            public int Stabs;
            public float LastStab;
            public Skeleton Skeleton;
            public sbyte Bone;
            public readonly List<ParticleSystem> Streams = new List<ParticleSystem>();
            public float Flow = -1f;
            public float NextSpurt;
            public int Spurts;
            public float NextRestart;
            public float NextStain;
            public bool Lies;                           // killed by the stabs, lying at At
            public float DiedAt;
            public Vec3 At;
        }

        private readonly List<Wound> _wounds = new List<Wound>();
        private bool _streamLogged;

        private Wound WoundOf(Agent elephant)
        {
            foreach (Wound w in _wounds)
            {
                if (ReferenceEquals(w.Elephant, elephant))
                {
                    return w;
                }
            }
            return null;
        }

        /// <summary>A stab has just hit.</summary>
        private void OpenWound(Agent elephant, float now)
        {
            if (!BannerlordConfig.ShowBlood)
            {
                return;
            }
            Wound w = WoundOf(elephant);
            if (w == null)
            {
                w = new Wound { Elephant = elephant };
                _wounds.Add(w);
                HangStreams(w);
            }
            w.Stabs++;
            w.LastStab = now;
            w.NextSpurt = now + 0.1f;
            w.NextStain = now + 0.3f;
            WoundGrows(elephant, now);
            Gush(elephant);
        }

        /// <summary>The blade goes in or comes out, or the head strikes the ground.</summary>
        private void Gush(Agent elephant)
        {
            Vec3 at = InWorld(elephant, WoundInHead);
            Vec3 back = Forward(elephant).ToVec3(0f) * -0.5f;
            Burst(BloodSpurt, at, Vec3.Up + back);
            Burst(BloodSplatter, at, Vec3.Up + Sideways(elephant, 0.8f));
            Burst(BloodSplatter, at, Vec3.Up + Sideways(elephant, -0.8f));
        }

        private static Vec3 Sideways(Agent elephant, float amount)
        {
            Vec2 f = Forward(elephant);
            return new Vec3(f.y * amount, -f.x * amount, 0f);
        }

        /// <summary>One of the game's effects, sprayed along "way" (their own upward axis).</summary>
        private void Burst(string system, Vec3 at, Vec3 way)
        {
            if (!BannerlordConfig.ShowBlood)
            {
                return;
            }
            try
            {
                Vec3 up = way.NormalizedCopy();
                Vec3 side = Vec3.CrossProduct(up, Math.Abs(up.z) < 0.95f ? Vec3.Up : Vec3.Forward);
                side.Normalize();
                Vec3 forward = Vec3.CrossProduct(up, side);
                MatrixFrame frame = MatrixFrame.Identity;
                frame.rotation = new Mat3(ref side, ref forward, ref up);
                frame.origin = at;
                Mission.AddParticleSystemBurstByName(system, frame, false);
            }
            catch (Exception ex)
            {
                StabLog("stab: blood failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        // ---------------------------------------------------------------------
        // the streams on the head

        private void HangStreams(Wound w)
        {
            try
            {
                int id = ParticleSystemManager.GetRuntimeIdByName(BloodStream);
                MBAgentVisuals visuals = w.Elephant.AgentVisuals;
                w.Skeleton = visuals != null && visuals.IsValid() ? visuals.GetSkeleton() : null;
                w.Bone = w.Elephant.Monster.HeadLookDirectionBoneIndex;
                if (id < 0 || w.Skeleton == null || w.Bone < 0 || w.Bone >= w.Skeleton.GetBoneCount())
                {
                    Log.Write("blood: no stream (effect " + id + ", bone " + w.Bone + ")");
                    return;
                }
                MatrixFrame bone = w.Elephant.GetBoneEntitialFrame(w.Bone, false);
                bool byEngine = false;
                for (int side = -1; side <= 1; side += 2)
                {
                    // the effect sprays up and along its y: y to the side, up is up
                    Vec3 s = InBone(bone, new Vec3(0f, -side, 0f));
                    Vec3 f = InBone(bone, new Vec3(side, 0f, 0f));
                    Vec3 u = InBone(bone, new Vec3(0f, 0f, 1f));
                    MatrixFrame local = MatrixFrame.Identity;
                    local.rotation = new Mat3(ref s, ref f, ref u);
                    local.origin = WoundInHead + f * 0.08f;
                    ParticleSystem stream = ParticleSystem.CreateParticleSystemAttachedToBone(id, w.Skeleton, w.Bone, ref local);
                    if (stream == null)
                    {
                        continue;
                    }
                    byEngine = w.Skeleton.HasBoneComponent(w.Bone, stream);
                    if (!byEngine)
                    {
                        w.Skeleton.AddComponentToBone(w.Bone, stream);
                    }
                    w.Streams.Add(stream);
                }
                if (!_streamLogged)
                {
                    _streamLogged = true;
                    Log.Write("blood: " + w.Streams.Count + " streams on the head, bone " + w.Bone + ", attached by the engine "
                              + byEngine);
                }
            }
            catch (Exception ex)
            {
                Log.Write("blood: no stream: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private static Vec3 InBone(MatrixFrame bone, Vec3 way)
        {
            Vec3 local = bone.rotation.TransformToLocal(ref way);
            local.Normalize();
            return local;
        }

        private void TakeStreamsOff(Wound w)
        {
            try
            {
                foreach (ParticleSystem stream in w.Streams)
                {
                    stream.SetRuntimeEmissionRateMultiplier(0f);
                    stream.SetEnable(false);
                    if (w.Skeleton.HasBoneComponent(w.Bone, stream))
                    {
                        w.Skeleton.RemoveBoneComponent(w.Bone, stream);
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Write("blood: the streams did not come off: " + ex.GetType().Name + ": " + ex.Message);
            }
            w.Streams.Clear();
            w.Skeleton = null;
        }

        /// <summary>The agent leaves the battle, dead or fled: nothing of ours may stay on its bones.</summary>
        private void WoundedLeaves(Agent elephant)
        {
            Wound w = WoundOf(elephant);
            if (w == null)
            {
                return;
            }
            TakeStreamsOff(w);
            if (!w.Lies)
            {
                _wounds.Remove(w);
            }
        }

        /// <summary>The crash is over: it lies and is about to be made dead. It bleeds on where the wound is now.</summary>
        private void WoundedLies(Agent elephant)
        {
            Wound w = WoundOf(elephant);
            if (w == null)
            {
                return;
            }
            w.At = InWorld(elephant, WoundInHead);
            w.Lies = true;
            w.DiedAt = Mission.CurrentTime;
            w.NextSpurt = w.NextStain = w.DiedAt;
            TakeStreamsOff(w);
        }

        // ---------------------------------------------------------------------
        // every tick

        private void TickWounds(float now)
        {
            for (int i = _wounds.Count - 1; i >= 0; i--)
            {
                Wound w = _wounds[i];
                try
                {
                    if (TickWound(w, now))
                    {
                        continue;
                    }
                }
                catch (Exception ex)
                {
                    Log.Write("blood: the wound failed: " + ex.GetType().Name + ": " + ex.Message);
                }
                TakeStreamsOff(w);
                _wounds.RemoveAt(i);
            }
        }

        /// <returns>False when it has stopped bleeding.</returns>
        private bool TickWound(Wound w, float now)
        {
            float age = now - (w.Lies ? w.DiedAt : w.LastStab);
            bool over = age > (w.Lies ? DeadBleeds : WoundOpen) || !BannerlordConfig.ShowBlood
                        || (!w.Lies && !w.Elephant.IsActive());
            if (over)
            {
                return false;
            }
            if (w.Lies)
            {
                BleedDead(w, age, now);
            }
            else
            {
                BleedAlive(w, age, now);
            }
            return true;
        }

        private void BleedAlive(Wound w, float age, float now)
        {
            // three times the effect's own rate right after a stab, then more with every wound, then it dries up
            float steady = 0.7f + 0.4f * w.Stabs;
            float flow = age < GushTime ? 3f
                : steady * MBMath.ClampFloat((WoundOpen - age) / (WoundOpen - SpurtsUntil), 0f, 1f);
            if (Math.Abs(flow - w.Flow) > 0.05f)
            {
                w.Flow = flow;
                foreach (ParticleSystem stream in w.Streams)
                {
                    stream.SetRuntimeEmissionRateMultiplier(flow);
                }
            }
            if (now >= w.NextRestart)
            {
                w.NextRestart = now + 0.2f;             // each lasts 0.15 to 0.25 s
                foreach (ParticleSystem stream in w.Streams)
                {
                    stream.Restart();
                }
            }
            if (now >= w.NextSpurt)
            {
                // ten a second right after a stab, then slower and slower; faster with every wound
                w.NextSpurt = now + (age < GushTime ? 0.1f : (0.12f + 0.03f * age) / (0.7f + 0.3f * w.Stabs));
                w.Spurts++;
                float side = w.Spurts % 2 == 0 ? 1f : -1f;
                Burst(w.Spurts % 4 == 0 ? BloodSpurt : BloodSplatter,
                      InWorld(w.Elephant, WoundInHead) + Sideways(w.Elephant, 0.08f * side),
                      Vec3.Up * 0.5f + Sideways(w.Elephant, side * MBRandom.RandomFloatRanged(0.5f, 1f)));
            }
            if (age > SpurtsUntil && !IsDying(w.Elephant))
            {
                return;
            }
            if (now >= w.NextStain)
            {
                w.NextStain = now + 0.5f;
                Stain(InWorld(w.Elephant, WoundInHead), 0.5f);
            }
        }

        private void BleedDead(Wound w, float age, float now)
        {
            float slower = 1f + 2f * age / DeadBleeds;
            if (now >= w.NextSpurt)
            {
                w.NextSpurt = now + 0.15f * slower;
                Vec3 way = new Vec3(MBRandom.RandomFloatRanged(-1f, 1f), MBRandom.RandomFloatRanged(-1f, 1f), 0.3f);
                Burst(BloodSplatter, w.At, way);
            }
            if (now >= w.NextStain)
            {
                w.NextStain = now + 0.4f * slower;
                Stain(w.At, 0.4f + 1.1f * age / DeadBleeds);                // the pool grows
            }
        }

        /// <summary>Drops that strike the ground under the wound.</summary>
        private void Stain(Vec3 wound, float spread)
        {
            Vec3 at = wound + new Vec3(MBRandom.RandomFloatRanged(-spread, spread), MBRandom.RandomFloatRanged(-spread, spread), 0f);
            float ground = Mission.Scene.GetGroundHeightAtPosition(at);
            if (float.IsNaN(ground) || Math.Abs(at.z - ground) > 8f)
            {
                return;                                 // a hole in the ground, or off the map
            }
            at.z = ground + 0.5f;
            Burst(BloodSplatter, at, new Vec3(0f, 0f, -1f));
        }
    }
}
