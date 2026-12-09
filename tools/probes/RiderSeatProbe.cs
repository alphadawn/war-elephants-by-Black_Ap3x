using System;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// TEMPORARY DIAGNOSTIC (2026-11-30). Remove once the rider's height on a moving elephant is fixed.
    ///
    /// The user: the rider sits right while the elephant stands, and sinks a little once it moves.
    /// Ruled out on disk first: the rider rows pair walk with walk and run with charge; the cooked
    /// frame ranges line up (rider walk 1-61 against elephant walk 0-60, run 1-43 against charge
    /// 0-42); the rider clips carry synch_with_horse. Offline (Blender) the pelvis is welded to
    /// RigSeat on every frame, so the clips agree there by construction. Whatever differs is in how
    /// the game PLAYS them, and only a measurement in game can say which:
    ///
    ///   gap moves with the progress difference      the two clips are out of step
    ///   gap drops only when el1 is a turn clip      the elephant's turn layer bends the back
    ///   gap drops with speed, progress in step      the game blends the gait, or treats its
    ///                                               root motion differently from Blender
    ///   gap is a steady few cm lower whenever moving a per-clip lift (SEAT_LIFT) fixes it
    ///
    /// Five lines a second while the player rides a war elephant, for 75 s of riding: where the
    /// rider's pelvis is against the elephant's RigSeat, both taken from the RENDERED skeletons
    /// (AgentVisuals), so this is what is on screen; and what each of them is playing.
    /// </summary>
    public class RiderSeatProbe : MissionBehavior
    {
        private const string SkeletonName = "elephant_skeleton.001";
        private const string SeatBoneName = "RigSeat";
        private const sbyte SeatBoneFallback = 60;      // its index in the compiled skeleton (preflight 6d)
        private const float Interval = 0.2f;
        private const int MaxSamples = 375;             // 75 s of riding

        private static sbyte _seat = -2;
        private float _next;
        private int _samples;
        private bool _announced;

        public override MissionBehaviorType BehaviorType
        {
            get { return MissionBehaviorType.Other; }
        }

        public override void OnMissionTick(float dt)
        {
            if (_samples >= MaxSamples || Mission == null)
            {
                return;
            }
            try
            {
                Sample();
            }
            catch (Exception ex)
            {
                _samples = MaxSamples;                  // one failure ends the probe, never a log flood
                Log.Write("seat probe failed, stopped: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private void Sample()
        {
            Agent rider = Mission.MainAgent;
            Agent elephant = rider != null ? rider.MountAgent : null;
            if (elephant == null || elephant.Monster == null || elephant.Monster.StringId != "war_elephant"
                || rider.Monster == null || rider.AgentVisuals == null || elephant.AgentVisuals == null)
            {
                return;
            }
            float now = Mission.CurrentTime;
            if (now < _next)
            {
                return;
            }
            _next = now + Interval;
            _samples++;

            if (!_announced)
            {
                _announced = true;
                Log.Write("seat probe: START. gap_up / gap_fwd = rider pelvis minus elephant RigSeat (bone "
                          + SeatIndex() + "), metres, up and along the elephant's heading; rider pelvis bone "
                          + rider.Monster.PelvisBoneIndex + ". Compare moving lines with standing ones.");
            }

            Vec3 pelvis = BoneWorld(rider, rider.Monster.PelvisBoneIndex);
            Vec3 seat = BoneWorld(elephant, SeatIndex());
            Vec3 d = pelvis - seat;
            Vec2 heading = elephant.Frame.rotation.f.AsVec2;
            heading = heading.LengthSquared > 1e-6f ? heading.Normalized() : new Vec2(0f, 1f);
            float fwd = d.AsVec2.DotProduct(heading);
            float speed = elephant.Velocity.AsVec2.DotProduct(heading);

            float elProgress = elephant.GetCurrentActionProgress(0);
            float riderProgress = rider.GetCurrentActionProgress(0);
            float dp = riderProgress - elProgress;          // wrapped into -0.5..0.5
            dp -= (float)Math.Round(dp);

            Log.Write("seat probe t " + now.ToString("0.0") + "  speed " + speed.ToString("0.00")
                      + "  gap_up " + d.z.ToString("+0.000;-0.000") + "  gap_fwd " + fwd.ToString("+0.000;-0.000")
                      + "  | el0 " + Act(elephant, 0) + "  el1 " + Act(elephant, 1)
                      + "  | rider0 " + Act(rider, 0) + "  dprog " + dp.ToString("+0.000;-0.000"));
            if (_samples == MaxSamples)
            {
                Log.Write("seat probe: DONE (" + MaxSamples + " samples)");
            }
        }

        /// <summary>A bone's origin in the world, from the rendered skeleton.</summary>
        private static Vec3 BoneWorld(Agent agent, sbyte bone)
        {
            MatrixFrame global = agent.AgentVisuals.GetGlobalFrame();
            Skeleton skeleton = agent.AgentVisuals.GetSkeleton();
            Vec3 local = skeleton.GetBoneEntitialFrame(bone).origin;
            return global.TransformToParent(ref local);
        }

        /// <summary>"name@progress", plus the blend weight when it is not full.</summary>
        private static string Act(Agent agent, int channel)
        {
            ActionIndexCache action = agent.GetCurrentAction(channel);
            string name = action.Index < 0 ? "none" : action.GetName();
            if (name != null && name.StartsWith("act_"))
            {
                name = name.Substring(4);
            }
            string s = name + "@" + agent.GetCurrentActionProgress(channel).ToString("0.00");
            float weight = agent.GetActionChannelCurrentActionWeight(channel);
            return weight < 0.995f ? s + "(w" + weight.ToString("0.00") + ")" : s;
        }

        private static sbyte SeatIndex()
        {
            if (_seat == -2)
            {
                sbyte i = -1;
                try
                {
                    i = Skeleton.GetBoneIndexFromName(SkeletonName, SeatBoneName);
                }
                catch (Exception)
                {
                }
                _seat = i >= 0 ? i : SeatBoneFallback;
            }
            return _seat;
        }
    }
}
