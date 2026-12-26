using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// Keeps the long moves (head ram, trunk throw) going, and the rider moving with them.
    ///
    /// WHY (test of 2026-12-25). Every hit the elephant took replaced its move with a flinch
    /// (act_elephant_strike_*), so no throw lasted half a second past the grab. Priority flags
    /// would stop that, but they were reported to crash with RBM (see PlayAttack), so a move that
    /// was replaced is put back where it would have been by now.
    ///
    /// STANDING, WALKING, RUNNING (user, 2026-12-25). Each move has three clips with the same length and
    /// timing and different legs. GaitFor picks one by speed, and TickMove changes over at the same
    /// point when the elephant speeds up or stops half way.
    ///
    /// The rider: FollowRider keeps his clip in step with the elephant's. The game does start it by
    /// itself, but a clip that moves him far from his seat needs the flags enforce_all and
    /// disable_foot_ik, as 251 of the game's 255 such human clips have; without them he played the
    /// kneel and stayed up in the air.
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        private const float FramesPerSecond = 24f;
        private const float RamDuration = 65f / FramesPerSecond;
        private const float ThrowDuration = ElephantThrowPath.LastFrame / FramesPerSecond;

        /// <summary>The clips fade out over their last 0.3 s; nothing is put back from here on.</summary>
        private const float MoveFade = 0.4f;
        private const int MaxPutBack = 60;

        private const int Standing = 0;
        private const int Walking = 1;
        private const int Running = 2;

        /// <summary>From one gait's clip to another's, seconds.</summary>
        private const float GaitFade = 0.25f;
        private const float GaitHold = 0.4f;            // no second change before this

        private sealed class Move
        {
            public bool Ram;                // else the throw, or:
            public int Stab;                // 1, 2: the rider stabs it; 3: the stab that kills, and the crash;
                                            // 4, 5: he pulls the dagger out of its skull (after stab 1, 2)
            public int Gait;
            public ActionIndexCache Action;
            public float Duration;
            public float LastGait;          // when the gait last changed
            public Agent Reserved;          // the man this throw is about to grab
            public float Progress;
            public float LastPut;
            public int PutBack;
        }

        private sealed class Follow
        {
            public ActionIndexCache Action;
            public Agent Rider;
            public float LastSet = float.MinValue;
            public float Since;
            public bool Started;
            public bool Checked;
            public float LastHeightLog;
        }

        // by elephant Agent.Index
        private readonly Dictionary<int, Move> _moves = new Dictionary<int, Move>();
        private readonly Dictionary<int, Follow> _follows = new Dictionary<int, Follow>();
        private readonly List<int> _staleKeys = new List<int>();
        private ActionIndexCache _kneelDown, _kneelUp, _lying;
        private int _moveLogs;

        private void MoveLog(string text)
        {
            if (_moveLogs++ < 400)
            {
                Log.Write(text);
            }
        }

        private void ResolveMoves()
        {
            _kneelDown = ActionIndexCache.Create("act_elephant_kneel_down");
            _kneelUp = ActionIndexCache.Create("act_elephant_kneel_up");
            _lying = ActionIndexCache.Create("act_elephant_lying");
        }

        /// <summary>
        /// Which legs a move needs at this speed, m/s. The bounds lie apart, so that an elephant
        /// near one does not flicker between two clips.
        /// </summary>
        private static int GaitFor(float speed, int now)
        {
            if (speed > (now == Running ? 1.9f : 2.5f))
            {
                return Running;
            }
            return speed > (now == Standing ? 0.6f : 0.35f) ? Walking : Standing;
        }

        private ActionIndexCache Clip(bool ram, int gait)
        {
            ActionIndexCache[] clips = ram ? _ram : _throw;
            return clips[gait].Index >= 0 ? clips[gait] : clips[Standing];
        }

        private void StartMove(Agent elephant, bool ram, string who)
        {
            int gait = GaitFor(elephant.Velocity.AsVec2.Length, Standing);
            ActionIndexCache action = Clip(ram, gait);
            PlayAttack(elephant, action, who + (gait == Running ? ", running" : gait == Walking ? ", walking" : ""));
            if (action.Index < 0)
            {
                return;
            }
            AddMove(elephant, ram, gait, 0f);
        }

        private Move AddMove(Agent elephant, bool ram, int gait, float progress)
        {
            _grabTried.Remove(elephant.Index);
            _ramHitDone.Remove(elephant.Index);
            _struckThisSwing.Remove(elephant.Index);
            _soundedSwing.Remove(elephant.Index);
            Move m = new Move
            {
                Ram = ram,
                Gait = gait,
                Action = Clip(ram, gait),
                Duration = ram ? RamDuration : ThrowDuration,
                Progress = progress,
                LastPut = Mission.CurrentTime,
                LastGait = Mission.CurrentTime
            };
            _moves[elephant.Index] = m;
            return m;
        }

        /// <summary>
        /// The same clip under another name? The game plays its own rear when Space is pressed on a
        /// standing mount, and the action set gives the rear the standing ram's clip.
        /// </summary>
        private bool SamePose(int a, int b)
        {
            return a == b || (IsStandingRam(a) && IsStandingRam(b));
        }

        private bool InMove(Agent elephant)
        {
            return _moves.ContainsKey(elephant.Index);
        }

        /// <summary>
        /// What the elephant is doing and how far it is. A move interrupted this tick still counts:
        /// it is on its way back.
        /// </summary>
        private int CurrentMove(Agent elephant, out float progress)
        {
            Move m;
            if (_moves.TryGetValue(elephant.Index, out m))
            {
                progress = m.Progress;
                return m.Action.Index;
            }
            progress = elephant.GetCurrentActionProgress(0);
            return elephant.GetCurrentAction(0).Index;
        }

        private void TickMove(Agent elephant, float now, float dt)
        {
            Move m;
            if (!_moves.TryGetValue(elephant.Index, out m))
            {
                // a rear the game started: it is the ram, and is kept going like one
                float at = elephant.GetCurrentActionProgress(0);
                if (IsStandingRam(elephant.GetCurrentAction(0).Index) && at < 0.3f && !IsPanicking(elephant)
                    && !ElephantKneelBehavior.IsKneeling(elephant))
                {
                    AddMove(elephant, true, Standing, at);
                    MoveLog("move: " + elephant.Name + " reared, taken over as a ram");
                }
                return;
            }
            if (m.Stab == 0 && IsPanicking(elephant))
            {
                EndMove(elephant, m, "panic");
                return;
            }
            float expected = m.Progress + dt / m.Duration;
            // the stab clips fade out over 0.1 s, and an elephant that is going down stays down
            float moveFade = m.Stab > 0 ? 0.12f : MoveFade;
            bool dying = m.Stab > 0 && IsDying(elephant);
            int current = elephant.GetCurrentAction(0).Index;
            float actual = elephant.GetCurrentActionProgress(0);
            // a clip put back this moment may still report its old place; later it was started again
            if (SamePose(current, m.Action.Index)
                && (Math.Abs(actual - expected) < 0.15f || now - m.LastPut < 0.3f))
            {
                m.Progress = Math.Abs(actual - expected) < 0.15f ? Math.Max(m.Progress, actual) : expected;
                if (m.Progress >= 1f)
                {
                    EndMove(elephant, m, "done");
                    return;
                }
                int gait = GaitFor(elephant.Velocity.AsVec2.Length, m.Gait);
                if (gait != m.Gait && now - m.LastGait > GaitHold
                    && m.Progress < 1f - (moveFade + GaitFade) / m.Duration
                    && (m.Stab != LastStab || m.Progress * ElephantCrashPath.CrashLastFrame < CollapseFrame - 8f))
                {
                    m.Gait = gait;
                    m.Action = m.Stab > 0 ? _stab[m.Stab - 1][gait] : Clip(m.Ram, gait);
                    m.LastGait = now;
                    m.LastPut = now;
                    elephant.SetActionChannel(0, ref m.Action, true, blendInPeriod: GaitFade,
                                              startProgress: m.Progress);
                    MoveLog("move: " + elephant.Name + MoveName(m) + " goes on "
                            + (gait == Running ? "running" : gait == Walking ? "walking" : "standing")
                            + " from " + m.Progress.ToString("0.00"));
                }
                return;
            }
            m.Progress = expected;
            if (m.Progress >= 1f - moveFade / m.Duration)
            {
                EndMove(elephant, m, "done");
                return;
            }
            if (now - m.LastPut < 0.05f)
            {
                return;
            }
            if (++m.PutBack > MaxPutBack && !dying)
            {
                EndMove(elephant, m, "given up, action " + current + " keeps replacing it");
                return;
            }
            m.LastPut = now;
            elephant.SetActionChannel(0, ref m.Action, true, blendInPeriod: 0.1f, startProgress: m.Progress);
            MoveLog("move: " + elephant.Name + " was made to play " + current + ", put back at "
                    + m.Progress.ToString("0.00"));
        }

        private static string MoveName(Move m)
        {
            return m.Stab == LastStab ? " crash" : m.Stab > LastStab ? " grab" : m.Stab > 0 ? " stab " + m.Stab : m.Ram ? " ram" : " throw";
        }

        private void EndMove(Agent elephant, Move m, string why)
        {
            _moves.Remove(elephant.Index);
            MoveLog("move: " + elephant.Name + MoveName(m) + " over at "
                    + m.Progress.ToString("0.00") + " (" + why + "), put back " + m.PutBack + " times");
        }

        // ---------------------------------------------------------------------
        // the rider

        private bool RiderAction(int index, out ActionIndexCache action)
        {
            action = ActionIndexCache.act_none;
            if (index < 0)
            {
                return false;
            }
            for (int gait = Standing; gait <= Running; gait++)
            {
                if (index == _ram[gait].Index) { action = _ram[gait]; return true; }
                if (index == _throw[gait].Index) { action = _throw[gait]; return true; }
                foreach (ActionIndexCache[] clips in _stab)
                {
                    if (index == clips[gait].Index) { action = clips[gait]; return true; }
                }
            }
            if (IsStandingRam(index)) { action = _ram[Standing]; }
            else if (index == _kneelDown.Index) { action = _kneelDown; }
            else if (index == _lying.Index) { action = _lying; }
            else if (index == _kneelUp.Index) { action = _kneelUp; }
            else { return false; }
            return true;
        }

        private void FollowRider(Agent elephant, float now)
        {
            float progress;
            ActionIndexCache action;
            bool wanted = RiderAction(CurrentMove(elephant, out progress), out action);
            Agent rider = elephant.RiderAgent;
            if (rider != null && rider.IsActive()
                && (ElephantKneelBehavior.IsClimbing(rider) || RiderIsThrown(elephant)))
            {
                _follows.Remove(elephant.Index);        // getting on or off: the game moves him
                return;
            }
            Follow f;
            _follows.TryGetValue(elephant.Index, out f);
            if (f != null && (!wanted || !ReferenceEquals(rider, f.Rider)))
            {
                StopFollowing(f);
                _follows.Remove(elephant.Index);
                f = null;
            }
            if (!wanted || rider == null || !rider.IsActive())
            {
                return;
            }
            if (f == null)
            {
                f = new Follow { Rider = rider };
                _follows[elephant.Index] = f;
            }
            float fadeIn = 0.15f;
            if (!f.Started || f.Action.Index != action.Index)
            {
                fadeIn = f.Started ? GaitFade : fadeIn;
                f.Started = true;
                f.Action = action;
                f.Since = now;
                f.Checked = false;
                f.LastSet = float.MinValue;
            }

            int playing = rider.GetCurrentAction(0).Index;
            if (!f.Checked && now - f.Since > 0.3f)
            {
                f.Checked = true;
                MoveLog("rider: " + rider.Name + " should play " + action.Index + ", plays " + playing
                        + " at " + rider.GetCurrentActionProgress(0).ToString("0.00") + " (elephant "
                        + progress.ToString("0.00") + "), clip in the action set: "
                        + MBActionSet.CheckActionAnimationClipExists(rider.ActionSet, ref action));
            }
            if (now - f.LastHeightLog > 1f)
            {
                f.LastHeightLog = now;
                MoveLog("height: " + rider.Name + " hips " + HipHeight(rider, elephant.Position.z)
                        + " m above the elephant's feet, agent "
                        + (rider.Position.z - elephant.Position.z).ToString("0.00") + ", plays " + playing + " at "
                        + rider.GetCurrentActionProgress(0).ToString("0.00") + " (elephant " + action.Index + " at "
                        + progress.ToString("0.00") + ")");
            }
            if (SamePose(playing, action.Index))
            {
                float apart = Math.Abs(rider.GetCurrentActionProgress(0) - progress);
                if (action.Index == _lying.Index)
                {
                    apart = Math.Min(apart, 1f - apart);        // it loops
                }
                // the kneel and the lying loop are 10 and 13 s long, the others 2 to 5
                bool slow = action.Index == _lying.Index || action.Index == _kneelDown.Index
                            || action.Index == _kneelUp.Index;
                if (apart < (slow ? 0.012f : 0.03f) || now - f.LastSet < 0.1f)
                {
                    return;
                }
            }
            // Taken away again straight after we set it: no fade, or he would never get past it.
            float fade = now - f.LastSet < 0.3f ? 0f : fadeIn;
            f.LastSet = now;
            rider.SetActionChannel(0, ref action, true, blendInPeriod: fade, startProgress: progress);
        }

        /// <summary>Where the game really shows someone's hips, above the given height.</summary>
        private static string HipHeight(Agent a, float from)
        {
            MBAgentVisuals visuals = a.AgentVisuals;
            if (visuals == null)
            {
                return "?";
            }
            return (visuals.GetGlobalFrame().origin.z + a.GetBoneEntitialFrame(0, false).origin.z - from)
                .ToString("0.00");
        }

        /// <summary>His clip may loop, so he is given back to the game when the elephant is done.</summary>
        private static void StopFollowing(Follow f)
        {
            if (f.Rider != null && f.Rider.IsActive() && f.Action.Index >= 0
                && f.Rider.GetCurrentAction(0).Index == f.Action.Index)
            {
                ActionIndexCache none = ActionIndexCache.act_none;
                f.Rider.SetActionChannel(0, ref none, true);
            }
        }

        /// <summary>Forgets the moves and riders of elephants that died or left this tick.</summary>
        private void DropStaleMoves()
        {
            if (_moves.Count == 0 && _follows.Count == 0)
            {
                return;
            }
            _staleKeys.Clear();
            _staleKeys.AddRange(_moves.Keys);
            _staleKeys.AddRange(_follows.Keys);
            foreach (int key in _staleKeys)
            {
                bool alive = false;
                foreach (Agent e in _elephants)
                {
                    alive |= e.Index == key && IsOurElephant(e);
                }
                if (alive)
                {
                    continue;
                }
                _moves.Remove(key);
                Follow f;
                if (_follows.TryGetValue(key, out f))
                {
                    _follows.Remove(key);
                    StopFollowing(f);
                }
            }
        }
    }
}
