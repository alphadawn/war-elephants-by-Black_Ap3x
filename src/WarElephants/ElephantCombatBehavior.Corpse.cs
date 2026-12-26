using System;
using System.Collections.Generic;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// Writes down where the body of a dead elephant is. Nothing is changed here.
    ///
    /// Until 2026-12-25 every corpse vanished: the engine drops a body when one of the monster's
    /// ragdoll_bone_to_check_for_corpses lies more than 0.75 m up (monsters.xml). See ELEPHANT_HANDOFF.md,
    /// "The corpse that vanished".
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        private static readonly float[] CorpseLogTimes = { 0f, 1f, 2f, 3f, 4f, 5f, 7f, 10f, 20f, 40f };
        private const sbyte CorpsePelvisBone = 2;

        private sealed class CorpseWatch
        {
            public Agent Elephant;
            public float DiedAt;
            public int Next;
            public Vec3 Place;
        }

        private readonly List<CorpseWatch> _corpses = new List<CorpseWatch>();

        private void WatchCorpse(Agent elephant)
        {
            _corpses.Add(new CorpseWatch
            {
                Elephant = elephant,
                DiedAt = Mission.CurrentTime,
                Place = elephant.Position,
            });
        }

        /// <summary>The game drops the agent: nothing of it may be touched after this.</summary>
        public override void OnAgentDeleted(Agent affectedAgent)
        {
            base.OnAgentDeleted(affectedAgent);
            GoreDeleted(affectedAgent);
            for (int i = _corpses.Count - 1; i >= 0; i--)
            {
                if (ReferenceEquals(_corpses[i].Elephant, affectedAgent))
                {
                    Log.Write("corpse: the game took an elephant's body away "
                              + (Mission.CurrentTime - _corpses[i].DiedAt).ToString("0") + " s after its death");
                    _corpses.RemoveAt(i);
                }
            }
        }

        private void TickCorpses(float now)
        {
            for (int i = _corpses.Count - 1; i >= 0; i--)
            {
                CorpseWatch c = _corpses[i];
                if (now - c.DiedAt < CorpseLogTimes[c.Next])
                {
                    continue;
                }
                bool goOn = false;
                try
                {
                    goOn = LogCorpse(c, now - c.DiedAt);
                }
                catch (Exception e)
                {
                    Log.Write("corpse: could not look at it: " + e.Message);
                }
                c.Next++;
                if (!goOn || c.Next >= CorpseLogTimes.Length)
                {
                    _corpses.RemoveAt(i);
                }
            }
        }

        private static bool LogCorpse(CorpseWatch c, float age)
        {
            string when = "corpse of " + c.Elephant.Name + ", " + age.ToString("0") + " s: ";
            MBAgentVisuals visuals = c.Elephant.AgentVisuals;
            if (visuals == null || !visuals.IsValid())
            {
                // said of every corpse the game stores; whether it is still to be SEEN this cannot tell
                Log.Write(when + "no longer the agent's own body, stored as a corpse: "
                          + c.Elephant.IsAddedAsCorpse());
                return false;
            }
            Skeleton skeleton = visuals.GetSkeleton();
            if (skeleton == null)
            {
                Log.Write(when + "it has no skeleton any more");
                return false;
            }
            MatrixFrame body = visuals.GetGlobalFrame();
            Vec3 local = skeleton.GetBoneEntitialFrameWithIndex(CorpsePelvisBone).origin;
            Vec3 hips = body.TransformToParent(ref local);
            Vec3 way = hips - c.Place;
            Log.Write(when + "hips " + way.z.ToString("0.00") + " m above where it stood, "
                      + way.AsVec2.Length.ToString("0.0") + " m from there; physics "
                      + visuals.GetCurrentRagdollState() + ", visible " + visuals.GetVisible());
            return true;
        }
    }
}
