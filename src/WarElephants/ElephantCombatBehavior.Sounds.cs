using System;
using System.Collections.Generic;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The elephant's voice (2026-09-13): the user's three recordings, declared in
    /// ModuleData/module_sounds.xml (mono copies in ModuleSounds, registered in project.mbproj).
    ///
    ///   war_elephant_attack   the trumpet: every swipe, thrust and running attack (the
    ///                         player's, the AI's, or the game's own rear), every charge it
    ///                         starts, and a panic (always)
    ///   war_elephant_hit      a hit it flinches from: 35 damage or more, not while attacking
    ///   war_elephant_death    its death
    ///
    /// A module sound can only be played from code: a clip's sound code must be an event:/
    /// path. Each one plays at the elephant's head and follows it while it lasts; a 2.5 s
    /// trumpet at a gallop would otherwise be left 20 m behind. As documented at
    /// https://docs.bannerlordmodding.lt/modding/sound/: SoundEvent.GetEventIdFromString, then
    /// CreateEvent, SetPosition and Play. Every event is released when it has ended, and all of
    /// them when the mission ends. Release() stops a sound that is still playing, so it is only
    /// called once one has finished.
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        private const float TrumpetCooldown = 3f;
        private const float HitSoundCooldown = 2.5f;

        /// <summary>A new event may not report IsPlaying for its first ticks; keep it this long.</summary>
        private const float SoundMinLife = 0.5f;

        /// <summary>The longest recording is 4.6 s.</summary>
        private const float SoundMaxLife = 6f;

        private int _soundAttack = -1;
        private int _soundHit = -1;
        private int _soundDeath = -1;
        private bool _soundsResolved;
        private int _soundLogs;

        private sealed class ActiveSound
        {
            public SoundEvent Event;
            public Agent Follow;
            public float Started;
        }

        private readonly List<ActiveSound> _sounds = new List<ActiveSound>();
        private readonly Dictionary<int, float> _nextTrumpet = new Dictionary<int, float>();
        private readonly Dictionary<int, float> _nextHitSound = new Dictionary<int, float>();

        // elephants whose current attack has had its trumpet (cleared when the attack ends)
        private readonly HashSet<int> _soundedSwing = new HashSet<int>();

        // hits queued from inside the game's blow handling, played on our next tick
        private readonly List<Agent> _pendingHitSounds = new List<Agent>();

        private void ResolveSounds()
        {
            if (_soundsResolved)
            {
                return;
            }
            _soundsResolved = true;
            try
            {
                _soundAttack = SoundEvent.GetEventIdFromString("war_elephant_attack");
                _soundHit = SoundEvent.GetEventIdFromString("war_elephant_hit");
                _soundDeath = SoundEvent.GetEventIdFromString("war_elephant_death");
                _soundWalk = SoundEvent.GetEventIdFromString("war_elephant_walk");
                _soundRun = SoundEvent.GetEventIdFromString("war_elephant_run");
            }
            catch (Exception ex)
            {
                Log.Write("sounds FAILED to resolve: " + ex.Message);
            }
            Log.Write("sounds resolved: attack=" + _soundAttack + " hit=" + _soundHit + " death=" + _soundDeath
                      + " walk=" + _soundWalk + " run=" + _soundRun
                      + (_soundAttack < 0 || _soundHit < 0 || _soundDeath < 0 || _soundWalk < 0 || _soundRun < 0
                          ? "  (-1 = not found: is module_sounds.xml registered in project.mbproj?)" : ""));
        }

        // ---- footsteps -----------------------------------------------------
        //
        // The user's walk and run recordings are loops of several steps, not single footfalls,
        // so each elephant carries one looping footstep sound that follows its feet: the walk
        // loop while it moves slowly, the run loop above StepsRunSpeed (the gait clips switch
        // from walk to charge at 1.9 m/s), none when it stands. A loop that ends is restarted.
        // They replace the horse hooves the engine played for make_walk_sound on the gait clips.

        private const float StepsRunSpeed = 2.0f;
        private const float StepsStartSpeed = 0.4f;
        private const float StepsStopSpeed = 0.25f;

        /// <summary>How far below StepsRunSpeed a running elephant must slow to walk again.</summary>
        private const float StepsHysteresis = 0.3f;

        private int _soundWalk = -1;
        private int _soundRun = -1;
        private int _stepLogs;

        private sealed class StepLoop
        {
            public SoundEvent Event;
            public int Sound;
            public float Started;
        }

        // by elephant Agent.Index
        private readonly Dictionary<int, StepLoop> _steps = new Dictionary<int, StepLoop>();

        private static Vec3 FeetPosition(Agent elephant)
        {
            return elephant.Position + new Vec3(0f, 0f, 0.5f);
        }

        private void TickSteps(Agent elephant, float now)
        {
            float speed = elephant.Velocity.AsVec2.Length;
            StepLoop loop;
            _steps.TryGetValue(elephant.Index, out loop);
            int current = loop != null ? loop.Sound : -1;
            int want;
            if (speed < StepsStopSpeed || (current < 0 && speed < StepsStartSpeed))
            {
                want = -1;
            }
            else if (speed >= StepsRunSpeed || (current == _soundRun && speed >= StepsRunSpeed - StepsHysteresis))
            {
                want = _soundRun;
            }
            else
            {
                want = _soundWalk;
            }

            if (loop != null)
            {
                bool playing = false;
                try
                {
                    playing = loop.Event.IsPlaying();
                }
                catch (Exception)
                {
                }
                if (want == loop.Sound && (playing || now - loop.Started < SoundMinLife))
                {
                    try
                    {
                        loop.Event.SetPosition(FeetPosition(elephant));
                    }
                    catch (Exception)
                    {
                    }
                    return;
                }
                // a different gait, standing, or the loop ran out: this one goes
                StopSteps(elephant.Index);
            }
            if (want < 0 || Mission.Scene == null)
            {
                return;
            }
            try
            {
                SoundEvent sound = SoundEvent.CreateEvent(want, Mission.Scene);
                if (sound == null || sound.IsNullSoundEvent())
                {
                    return;
                }
                sound.SetPosition(FeetPosition(elephant));
                sound.Play();
                StepLoop started = new StepLoop();
                started.Event = sound;
                started.Sound = want;
                started.Started = now;
                _steps[elephant.Index] = started;
                if (want != current && _stepLogs++ < 40)
                {
                    Log.Write("steps: " + elephant.Name + " " + (want == _soundRun ? "run" : "walk")
                              + " at " + speed.ToString("0.0") + " m/s");
                }
            }
            catch (Exception ex)
            {
                Log.Write("steps failed: " + ex.Message);
            }
        }

        private void StopSteps(int elephantIndex)
        {
            StepLoop loop;
            if (!_steps.TryGetValue(elephantIndex, out loop))
            {
                return;
            }
            try
            {
                loop.Event.Release();                   // stops it if it is still playing
            }
            catch (Exception)
            {
            }
            _steps.Remove(elephantIndex);
        }

        /// <summary>The trumpet, at most once per TrumpetCooldown per elephant unless forced.</summary>
        private void PlayTrumpet(Agent elephant, bool force, string why)
        {
            float now = Mission.CurrentTime;
            float next;
            if (!force && _nextTrumpet.TryGetValue(elephant.Index, out next) && now < next)
            {
                return;
            }
            _nextTrumpet[elephant.Index] = now + TrumpetCooldown;
            PlaySound(_soundAttack, "trumpet (" + why + ")", HeadPosition(elephant), elephant);
        }

        /// <summary>From ApplyShrugOff: a hit the elephant flinches from.</summary>
        internal static void QueueHitSound(Agent elephant)
        {
            ElephantCombatBehavior c = Current;
            if (c != null && elephant != null && !c._pendingHitSounds.Contains(elephant))
            {
                c._pendingHitSounds.Add(elephant);
            }
        }

        /// <summary>
        /// The hit scream, at once and whatever the cooldown says: a panic starts with it (the
        /// user, 2026-09-18). Its cooldown is stamped so a stab landing in the same moment cannot
        /// play it twice on top of itself.
        /// </summary>
        private void PlayHitScream(Agent elephant, string why)
        {
            _nextHitSound[elephant.Index] = Mission.CurrentTime + HitSoundCooldown;
            PlaySound(_soundHit, "hit scream (" + why + ")", HeadPosition(elephant), elephant);
        }

        /// <summary>At the body, not the head: the agent is being removed.</summary>
        private void PlayDeathSound(Agent elephant)
        {
            PlaySound(_soundDeath, "death of " + elephant.Name, elephant.Position + new Vec3(0f, 0f, 2.5f), null);
        }

        private void PlaySound(int id, string what, Vec3 at, Agent follow)
        {
            if (id < 0 || Mission == null || Mission.Scene == null)
            {
                return;
            }
            try
            {
                SoundEvent sound = SoundEvent.CreateEvent(id, Mission.Scene);
                if (sound == null || sound.IsNullSoundEvent())
                {
                    if (_soundLogs++ < 40)
                    {
                        Log.Write("sound: " + what + " - no event created");
                    }
                    return;
                }
                sound.SetPosition(at);
                bool played = sound.Play();
                ActiveSound active = new ActiveSound();
                active.Event = sound;
                active.Follow = follow;
                active.Started = Mission.CurrentTime;
                _sounds.Add(active);
                if (_soundLogs++ < 40)
                {
                    Log.Write("sound: " + what + (follow != null ? " for " + follow.Name : "")
                              + (played ? "" : " - Play() returned false"));
                }
            }
            catch (Exception ex)
            {
                Log.Write("sound " + what + " failed: " + ex.Message);
            }
        }

        /// <summary>Every tick: queued hit sounds, sounds following their elephant, finished ones released.</summary>
        private void TickSounds()
        {
            float now = Mission.CurrentTime;
            if (_pendingHitSounds.Count > 0)
            {
                foreach (Agent elephant in _pendingHitSounds)
                {
                    float next;
                    if (elephant == null || !elephant.IsActive()
                        || (_nextHitSound.TryGetValue(elephant.Index, out next) && now < next))
                    {
                        continue;
                    }
                    _nextHitSound[elephant.Index] = now + HitSoundCooldown;
                    PlaySound(_soundHit, "hit", HeadPosition(elephant), elephant);
                }
                _pendingHitSounds.Clear();
            }

            for (int i = _sounds.Count - 1; i >= 0; i--)
            {
                ActiveSound active = _sounds[i];
                float age = now - active.Started;
                bool playing = false;
                try
                {
                    playing = active.Event.IsPlaying();
                }
                catch (Exception)
                {
                }
                if (age < SoundMaxLife && (playing || age < SoundMinLife))
                {
                    if (active.Follow != null && active.Follow.IsActive())
                    {
                        try
                        {
                            active.Event.SetPosition(HeadPosition(active.Follow));
                        }
                        catch (Exception)
                        {
                        }
                    }
                    continue;
                }
                try
                {
                    active.Event.Release();
                }
                catch (Exception)
                {
                }
                _sounds.RemoveAt(i);
            }
        }

        private void ReleaseAllSounds()
        {
            foreach (ActiveSound active in _sounds)
            {
                try
                {
                    active.Event.Release();
                }
                catch (Exception)
                {
                }
            }
            _sounds.Clear();
            _pendingHitSounds.Clear();
            foreach (StepLoop loop in _steps.Values)
            {
                try
                {
                    loop.Event.Release();
                }
                catch (Exception)
                {
                }
            }
            _steps.Clear();
        }
    }
}
