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
    ///     act_elephant_lying      -> war_elephant_lying, looped until it stands up again
    /// all declared in ModuleData/action_types.xml and bound in as_elephant. Down ends where lying
    /// starts and lying ends where up starts. Up is its own movement (front legs first), NOT down
    /// played backwards, as it was until 2026-12-25: an elephant can only turn round once it is down.
    ///
    /// GETTING ON AND OFF goes through the kneel (2026-12-25, the user's rule), for the player only:
    ///   off: the dismount key stops the elephant (the game does that) and makes it kneel; once it is
    ///        down, the key pressed a SECOND time gets off. Never automatic, never from up top.
    ///   on:  the mount key makes a standing elephant kneel; once it is down, the key mounts it.
    ///   It stands up when its rider rides forward, on the kneel key, or when it is left alone.
    /// ElephantMountPatch catches the game's own mount and dismount and asks MayDismount / MayMount.
    /// If the kneel does not work for some reason, both let the player through after GiveUpAfter
    /// seconds: nobody may be stuck on an elephant.
    ///
    /// THE KEY is the player's binding of ElephantHotKeys' "Kneel / stand elephant" (Options >
    /// Keys, default the comma). It was a hard-coded X until 2026-11-30, the game's ToggleWeaponMode.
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
        private ActionIndexCache _lying;

        // The kneel is over at frame 190 of its clip; the 48 frames after that are the first 48 of
        // the lying loop. The game ends an action when its fade-out begins, 0.8 s early, and that
        // used to stand the elephant up in one frame, before the loop took over (2026-12-25).
        private const float KneelFrames = 190f;
        private const float KneelDownFrames = 238f;
        private const float LyingFrames = 320f;
        private const float LieDownFrame = 200f;
        private const float FramesPerSecond = 24f;

        // how far down it is, in frames from the start of the kneel, kept through interruptions
        private float _frame;
        private float _lastPut;
        private int _putBack;

        // mission time the elephant was last seen kneeling or lying
        private float _lastSeenDown;
        private bool _resolved;
        private bool _kneeling;
        private Agent _target;

        /// <summary>From this frame on it is down: all four knees on the ground, settled.</summary>
        private const float DownFrame = 156f;
        /// <summary>Before this frame no knee has touched the ground and the kneel can be broken off.</summary>
        private const float BreakOffFrame = 44f;
        /// <summary>The last frame of standing up that the game shows (it fades out 0.8 s early).</summary>
        private const float UpEndFrame = 164f;
        private const float GiveUpAfter = 16f;
        private const float LeftAloneMeters = 14f;

        private bool _rising;
        private float _upFrame;
        private bool _wantUp;
        private bool _wantDown;
        private bool _forwardReleased;
        private bool _tellWhenDown;
        private string _downText;
        private float _startedAt;
        private Agent _askedFor;
        private float _askedAt;
        private Agent _gettingOff;
        private float _gettingOffSince;
        private int _bigMessages;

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
                _lying = ActionIndexCache.Create("act_elephant_lying");
                Log.Write("kneel actions resolved: down=" + _kneelDown.Index
                          + " up=" + _kneelUp.Index + " lying=" + _lying.Index);
            }
            catch (Exception ex)
            {
                Log.Write("kneel actions FAILED to resolve: " + ex.Message);
            }
        }

        internal static bool IsOurElephant(Agent a)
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
            if (Mission == null)
            {
                return;
            }
            // nothing thrown here may reach the game (see ElephantCombatBehavior)
            try
            {
                TickLying(dt);
                TickKey();
            }
            catch (Exception ex)
            {
                Log.Write("kneel tick failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        /// <summary>Is this elephant kneeling down, lying or getting up again?</summary>
        internal static bool IsKneeling(Agent elephant)
        {
            Mission m = Mission.Current;
            ElephantKneelBehavior k = m != null ? m.GetMissionBehavior<ElephantKneelBehavior>() : null;
            if (k == null || !ReferenceEquals(k._target, elephant))
            {
                return false;
            }
            return k._kneeling || k._rising;
        }

        /// <summary>
        /// Keeps the elephant down once it has knelt, stands it up when it is time, and gives it back
        /// to the game when a panic has taken its body over.
        /// </summary>
        private void TickLying(float dt)
        {
            TickGettingOff();
            if (_rising)
            {
                TickRising(dt);
                return;
            }
            if (!_kneeling)
            {
                return;
            }
            if (!IsOurElephant(_target))
            {
                _kneeling = false;
                return;
            }
            float now = Mission.CurrentTime;
            int current = _target.GetCurrentAction(0).Index;
            bool down = current >= 0 && (current == _kneelDown.Index || current == _lying.Index);
            if (down)
            {
                _lastSeenDown = now;
            }
            if (ElephantCombatBehavior.IsPanicking(_target))
            {
                if (down)
                {
                    LetGo(0.5f);
                }
                _kneeling = false;
                ForgetAsked();
                Log.Write("kneel over: " + _target.Name + " panics");
                return;
            }
            // Both clips hold it in place, so this is something stronger than its legs. Not in the
            // first second: it may still be rolling out.
            if (now - _startedAt > 1.2f && _target.Velocity.AsVec2.Length > 1.5f)
            {
                if (down)
                {
                    LetGo(0.5f);
                }
                _kneeling = false;
                Log.Write("kneel over: " + _target.Name + " is moving");
                return;
            }
            string why = WhyStandUp();
            if (why != null && !_wantUp)
            {
                _wantUp = true;
                Log.Write("kneel: " + _target.Name + " is to stand up, " + why);
            }
            if (_wantUp && _frame < BreakOffFrame && current == _kneelDown.Index)
            {
                LetGo(0.5f);
                _kneeling = false;
                ForgetAsked();
                Log.Write("kneel broken off at frame " + _frame.ToString("0"));
                return;
            }
            if (!down)
            {
                // a hit made it flinch: back down, where it was
                _frame += dt * FramesPerSecond;
                if (now - _lastPut < 0.05f)
                {
                    return;
                }
                if (now - _lastSeenDown > 2f || ++_putBack > 200)
                {
                    _kneeling = false;
                    Log.Write("kneel over: " + _target.Name + " plays action " + current);
                    return;
                }
                if (_putBack <= 20)
                {
                    Log.Write("kneel: " + _target.Name + " was made to play " + current + ", put back at frame "
                              + _frame.ToString("0"));
                }
                PutDown(now, 0.15f);
                return;
            }
            if (current == _lying.Index)
            {
                _frame = KneelFrames + _target.GetCurrentActionProgress(0) * LyingFrames;
            }
            else
            {
                _frame = _target.GetCurrentActionProgress(0) * KneelDownFrames;
            }
            if (_frame >= DownFrame && _tellWhenDown)
            {
                _tellWhenDown = false;
                Tell(_downText);
            }
            if (_wantUp && _frame >= KneelFrames)
            {
                StandUp(now);
                return;
            }
            if (current != _lying.Index && _frame >= LieDownFrame && _lying.Index >= 0 && now - _lastPut > 0.1f)
            {
                PutDown(now, 0.1f);
                Log.Write("kneel: " + _target.Name + " is lying");
            }
        }

        /// <summary>Why it should stand up now, or null while it should stay down.</summary>
        private string WhyStandUp()
        {
            Agent rider = _target.RiderAgent;
            Agent main = Mission.MainAgent;
            bool mainActive = main != null && main.IsActive();
            if (rider != null)
            {
                if (!ReferenceEquals(rider, main))
                {
                    return "someone else rides it";
                }
                if (main.IsAIControlled)
                {
                    return "the player's agent is run by the AI";
                }
                bool forward = main.MovementInputVector.y > 0.2f;
                if (!forward)
                {
                    _forwardReleased = true;            // the key he rode up with does not count
                }
                return forward && _forwardReleased && !IsClimbing(main) ? "its rider rides on" : null;
            }
            _forwardReleased = false;
            if (!mainActive || main.HasMount
                || main.Position.DistanceSquared(_target.Position) > LeftAloneMeters * LeftAloneMeters)
            {
                return "it is left alone";
            }
            return null;
        }

        private void LetGo(float fade)
        {
            ActionIndexCache none = ActionIndexCache.act_none;
            _target.SetActionChannel(0, ref none, true, blendInPeriod: fade);
        }

        /// <summary>He rode on instead: asking again later starts from the beginning.</summary>
        private void ForgetAsked()
        {
            _askedFor = null;
            _tellWhenDown = false;
        }

        private void StandUp(float now)
        {
            _kneeling = false;
            _wantUp = false;
            ForgetAsked();
            if (_kneelUp.Index < 0)
            {
                LetGo(0.5f);
                return;
            }
            _rising = true;
            _upFrame = 0f;
            _lastPut = now;
            _lastSeenDown = now;
            _putBack = 0;
            _target.SetActionChannel(0, ref _kneelUp, true, blendInPeriod: 0.35f);
            Log.Write("kneel UP sent to " + _target.Name + " (action index " + _kneelUp.Index + ")");
        }

        /// <summary>Lets it finish standing up, also when a hit makes it flinch on the way.</summary>
        private void TickRising(float dt)
        {
            if (!IsOurElephant(_target))
            {
                _rising = false;
                return;
            }
            float now = Mission.CurrentTime;
            if (ElephantCombatBehavior.IsPanicking(_target))
            {
                if (_target.GetCurrentAction(0).Index == _kneelUp.Index)
                {
                    LetGo(0.5f);
                }
                _rising = false;
                return;
            }
            if (_target.GetCurrentAction(0).Index == _kneelUp.Index)
            {
                _lastSeenDown = now;
                _upFrame = _target.GetCurrentActionProgress(0) * KneelFrames;
            }
            else
            {
                _upFrame += dt * FramesPerSecond;
            }
            if (_upFrame >= UpEndFrame || now - _lastSeenDown > 2f || _putBack > 200)
            {
                _rising = false;
                Log.Write("kneel: " + _target.Name + " stands again, at frame " + _upFrame.ToString("0"));
                if (_wantDown)
                {
                    StartKneel(_target, "asked for while it was standing up");
                }
                return;
            }
            if (_target.GetCurrentAction(0).Index != _kneelUp.Index
                && now - _lastPut > 0.05f)
            {
                _lastPut = now;
                _putBack++;
                _target.SetActionChannel(0, ref _kneelUp, true, blendInPeriod: 0.15f,
                                         startProgress: Math.Min(0.99f, _upFrame / KneelFrames));
            }
        }

        private void StartKneel(Agent elephant, string why)
        {
            float now = Mission.CurrentTime;
            _target = elephant;
            _kneeling = true;
            _rising = false;
            _wantUp = false;
            _wantDown = false;
            _forwardReleased = false;
            _frame = 0f;
            _startedAt = now;
            _lastPut = now;
            _lastSeenDown = now;
            _putBack = 0;
            // ignorePriority: the mount's own controller is setting a stand or gait action every
            // tick and would otherwise win
            elephant.SetActionChannel(0, ref _kneelDown, true, blendInPeriod: 0.3f);
            Log.Write("kneel DOWN sent to " + elephant.Name + " (action index " + _kneelDown.Index + "), " + why);
        }

        // ---------------------------------------------------------------------
        // getting on and off, asked by ElephantMountPatch

        private bool IsDown(Agent elephant)
        {
            return _kneeling && ReferenceEquals(_target, elephant) && _frame >= DownFrame && !_wantUp;
        }

        /// <summary>True if the game may do what the player asked; false if the elephant kneels first.</summary>
        private bool Ask(Agent elephant, bool off)
        {
            ResolveActions();
            float now = Mission.CurrentTime;
            if (IsDown(elephant))
            {
                _askedFor = null;
                return true;
            }
            if (_kneelDown.Index < 0 || _lying.Index < 0)
            {
                Log.Write("kneel: the clips are missing, the player gets " + (off ? "off" : "on") + " without it");
                return true;
            }
            if (!ReferenceEquals(_askedFor, elephant) || now - _askedAt > 60f)
            {
                _askedFor = elephant;
                _askedAt = now;
            }
            else if (now - _askedAt > GiveUpAfter && !(_kneeling && ReferenceEquals(_target, elephant)))
            {
                Log.Write("kneel: " + elephant.Name + " is still not down " + (now - _askedAt).ToString("0")
                          + " s after the player asked; letting him " + (off ? "off" : "on"));
                _askedFor = null;
                return true;
            }
            if (_kneeling && ReferenceEquals(_target, elephant))
            {
                if (_wantUp && _frame < KneelFrames)
                {
                    _wantUp = false;                    // he changed his mind on the way down
                }
                _tellWhenDown = true;
                _downText = off ? OffText : OnText;
                return false;                           // on its way down
            }
            if (_rising && ReferenceEquals(_target, elephant))
            {
                _wantDown = true;
            }
            else
            {
                StartKneel(elephant, off ? "the player wants to get off" : "the player wants to get on");
            }
            _tellWhenDown = true;
            _downText = off ? OffText : OnText;
            Tell(off ? "Your elephant kneels. Wait until it is down, then press dismount again to get off."
                     : "The elephant kneels. Wait until it is down, then mount it.");
            return false;
        }

        private const string OffText = "Your elephant is down. Press dismount to get off, or ride forward to stand up.";
        private const string OnText = "The elephant is down. You can mount it now.";

        private void Tell(string text)
        {
            if (_bigMessages++ < 6)
            {
                ElephantCombatBehavior.TellPlayer(text, false);
                return;
            }
            InformationManager.DisplayMessage(new InformationMessage(text, new Color(0.55f, 0.85f, 0.45f)));
        }

        /// <summary>The game wants the player off his mount, on a press of a key: may he?</summary>
        internal static bool MayDismount(Agent player, Agent mount)
        {
            Mission m = Mission.Current;
            ElephantKneelBehavior k = m != null ? m.GetMissionBehavior<ElephantKneelBehavior>() : null;
            if (ElephantCombatBehavior.IsBeingStabbed(mount))
            {
                return false;
            }
            if (k == null || !IsOurElephant(mount) || ElephantCombatBehavior.IsPanicking(mount))
            {
                return true;                            // a panic has its own way off
            }
            if (!k.Ask(mount, true))
            {
                return false;
            }
            k._gettingOff = player;
            k._gettingOffSince = m.CurrentTime;
            Log.Write("kneel: the player gets off " + mount.Name);
            return true;
        }

        /// <summary>The player wants on this riderless mount: may he?</summary>
        internal static bool MayMount(Agent player, Agent mount)
        {
            Mission m = Mission.Current;
            ElephantKneelBehavior k = m != null ? m.GetMissionBehavior<ElephantKneelBehavior>() : null;
            if (k == null || !IsOurElephant(mount) || ElephantCombatBehavior.IsPanicking(mount))
            {
                return true;
            }
            if (!k.Ask(mount, false))
            {
                return false;
            }
            Log.Write("kneel: the player gets on " + mount.Name);
            return true;
        }

        /// <summary>Is he climbing on or off right now? Then his body belongs to the game.</summary>
        internal static bool IsClimbing(Agent rider)
        {
            Agent.ActionCodeType kind = rider.GetCurrentActionType(0);
            if (kind == Agent.ActionCodeType.Mount || kind == Agent.ActionCodeType.Dismount)
            {
                return true;
            }
            Mission m = Mission.Current;
            ElephantKneelBehavior k = m != null ? m.GetMissionBehavior<ElephantKneelBehavior>() : null;
            return k != null && ReferenceEquals(k._gettingOff, rider);
        }

        /// <summary>
        /// The lying clip is played on the rider with priority, and the game may not start the
        /// dismount over it. So he is let go of (IsClimbing), and asked off again until he goes.
        /// </summary>
        private void TickGettingOff()
        {
            Agent man = _gettingOff;
            if (man == null)
            {
                return;
            }
            float since = Mission.CurrentTime - _gettingOffSince;
            if (!man.IsActive() || man.MountAgent == null)
            {
                Log.Write("kneel: the player is off after " + since.ToString("0.0") + " s");
                _gettingOff = null;
                return;
            }
            if (man.GetCurrentActionType(0) == Agent.ActionCodeType.Dismount)
            {
                if (since > 6f)
                {
                    Log.Write("kneel: the dismount never ended");
                    _gettingOff = null;
                }
                return;
            }
            if (since > 1.5f)
            {
                Log.Write("kneel: the game did not start the dismount, his action "
                          + man.GetCurrentAction(0).Index + " type " + man.GetCurrentActionType(0));
                _gettingOff = null;
                return;
            }
            int playing = man.GetCurrentAction(0).Index;
            if (playing >= 0 && (playing == _lying.Index || playing == _kneelDown.Index))
            {
                ActionIndexCache none = ActionIndexCache.act_none;
                man.SetActionChannel(0, ref none, true, blendInPeriod: 0.1f);
            }
            man.EventControlFlags |= Agent.EventControlFlag.Dismount;
        }

        /// <summary>Plays the kneel or the lying loop from _frame.</summary>
        private void PutDown(float now, float fade)
        {
            _lastPut = now;
            if (_frame >= LieDownFrame && _lying.Index >= 0)
            {
                float at = (_frame - KneelFrames) / LyingFrames;
                _target.SetActionChannel(0, ref _lying, true, blendInPeriod: fade, startProgress: at - (float)Math.Floor(at));
            }
            else
            {
                _target.SetActionChannel(0, ref _kneelDown, true, blendInPeriod: fade,
                                         startProgress: Math.Min(0.99f, _frame / KneelDownFrames));
            }
        }

        private void TickKey()
        {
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
            if (ElephantCombatBehavior.IsPanicking(elephant) || ElephantCombatBehavior.IsBeingStabbed(elephant))
            {
                Log.Write("kneel key pressed, but " + elephant.Name + " is panicking");
                return;
            }
            if (_kneelDown.Index < 0)
            {
                Log.Write("kneel action is act_none; is it declared in action_types.xml "
                          + "and bound in as_elephant?");
                return;
            }
            if (ReferenceEquals(elephant, _target) && _kneeling)
            {
                _wantUp = !_wantUp;                     // it stands up as soon as it is down
                Log.Write("kneel key: " + elephant.Name + (_wantUp ? " is to stand up" : " stays down"));
                return;
            }
            if (ReferenceEquals(elephant, _target) && _rising)
            {
                _wantDown = !_wantDown;
                return;
            }
            float speed = elephant.Velocity.AsVec2.Length;
            if (speed > StillSpeed)
            {
                Log.Write("kneel key pressed, but " + elephant.Name + " is moving ("
                          + speed.ToString("0.0") + " m/s)");
                return;
            }
            StartKneel(elephant, "the kneel key");
        }
    }
}
