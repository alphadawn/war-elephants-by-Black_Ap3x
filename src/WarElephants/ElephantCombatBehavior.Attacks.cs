using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.InputSystem;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// Attacks on command, and hits that no longer stun-lock the elephant. Designed with the
    /// user on 2026-09-13; see "Attacks on the move, AI attacks and shrug-off" in
    /// ELEPHANT_HANDOFF.md.
    ///
    /// SPACE WHILE MOVING. MissionMainAgentController turns Space into Rear when a mounted
    /// player is barely moving (MovementVelocity under 0.3 m/s) and into Jump otherwise. Rear
    /// already plays the trunk swipe. A Jump is caught here instead: OnMissionTick runs after
    /// the controller's OnPreMissionTick and before the agents tick, so the Jump flag is
    /// cleared before the engine sees it (no hop), and the running tusk attack
    /// (act_elephant_attack_running) plays on the elephant.
    ///
    /// AI RIDERS attack on their own when an enemy (on foot, mounted, or the mount of one) is
    /// within reach in front of the head: a standing or slow elephant swipes, a moving one does
    /// the running attack, then it waits 3-5 s. The blow still lands on anyone in the arc,
    /// friend or foe, as every elephant blow does. The running attack does RunAttackDamage.
    ///
    /// SHRUG-OFF. Hits under ShrugOffBelowDamage, and every hit taken while the elephant is
    /// attacking, get BlowFlags.ShrugOff: the game's own no-flinch flag, which it sets itself
    /// for hits under a victim's stagger threshold (MissionCombatMechanicsHelper.
    /// DecideAgentShrugOffBlow). They still do their damage. MakesRear is dropped from every
    /// hit: this elephant's rear is the swipe clip, so an arrow used to make it swipe at
    /// nobody (RBM puts MakesRear on missile hits on mounts).
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        /// <summary>Hits doing less damage than this do not make the elephant flinch.</summary>
        public const int ShrugOffBelowDamage = 35;

        /// <summary>
        /// The running attack's damage, above the swipe's and thrust's AttackDamage: it is the
        /// charge's weight behind the tusks (user, 2026-09-13).
        /// </summary>
        public const int RunAttackDamage = 80;

        /// <summary>
        /// How much further than the swipe's reach an enemy may be and still trigger an AI
        /// attack: the swing lands about 0.7 s after it starts, and the elephant closes in.
        /// </summary>
        private const float AiTriggerMargin = 1.0f;

        /// <summary>
        /// The running attack's hit window, as fractions of the clip. The clip keeps the tusk
        /// sweep's head and neck timing, so the thrust window carries over.
        /// </summary>
        private const float RunAttackWindowStart = ThrustWindowStart;
        private const float RunAttackWindowEnd = ThrustWindowEnd;

        private const float AiAttackCooldown = 3f;
        private const float AiAttackCooldownJitter = 2f;
        private const float AiAttackCheckInterval = 0.25f;

        /// <summary>Below this forward speed an AI elephant swipes; above it, the running attack.</summary>
        private const float AiRunningAttackSpeed = 1.5f;

        private ActionIndexCache _attackRun;

        // by elephant Agent.Index: mission time the AI may next try to attack
        private readonly Dictionary<int, float> _nextAiAttack = new Dictionary<int, float>();
        private int _attackLogs;
        private static int _shrugLogs;

        private bool IsAttackAction(int index)
        {
            return _resolved && index >= 0
                   && (index == _swipeHorse.Index || index == _swipeElephant.Index
                       || index == _thrustHorse.Index || index == _thrustElephant.Index
                       || index == _attackRun.Index);
        }

        /// <summary>Is the elephant in one of its attacks right now?</summary>
        internal static bool IsAttacking(Agent elephant)
        {
            ElephantCombatBehavior c = Current;
            return c != null && elephant != null && c.IsAttackAction(elephant.GetCurrentAction(0).Index);
        }

        /// <summary>
        /// The priority an attack plays at. The first test (2026-09-13 16:35) played the running
        /// attack four times with none, and not one hit ever fell in its window: the gait is on
        /// the same channel and the movement system took it straight back. Rear's (0x4A) fixed
        /// that, but in the third test 2 of 41 running attacks were cut short by
        /// act_elephant_strike_*_while_moving: a hit reaction is 0x50. So 0x51 (the value the
        /// enum calls amf_priority_fall_from_horse): above any hit reaction, below death (0x5F).
        /// </summary>
        private const AnimFlags AttackPriority = AnimFlags.amf_priority_fall_from_horse;

        /// <summary>Above this forward speed Space is the running attack; below it, the swipe.</summary>
        private const float PlayerRunningAttackSpeed = 1.0f;

        // by elephant Agent.Index: the attack just started and when, for CheckAttackHeld
        private readonly Dictionary<int, KeyValuePair<int, float>> _attackChecks =
            new Dictionary<int, KeyValuePair<int, float>>();

        private void PlayAttack(Agent elephant, ActionIndexCache action, string who)
        {
            if (action.Index < 0)
            {
                if (_attackLogs++ < 5)
                {
                    Log.Write("attack: " + who + " - the action is not in the action set, nothing played");
                }
                return;
            }
            // ignorePriority, as the kneel key does, and a priority of its own so the gait
            // cannot take the channel back on the next tick
            bool accepted = elephant.SetActionChannel(0, ref action, true, AttackPriority);
            _attackChecks[elephant.Index] = new KeyValuePair<int, float>(action.Index, Mission.CurrentTime);
            if (_attackLogs++ < 150)
            {
                Log.Write("attack: " + who + " (" + elephant.Name + " at "
                          + ForwardSpeed(elephant).ToString("0.0") + " m/s)"
                          + (accepted ? "" : " - REFUSED by the engine"));
            }
        }

        /// <summary>Diagnostic: 0.2 s after an attack starts, is the elephant still playing it?</summary>
        private void CheckAttackHeld(Agent elephant, float now)
        {
            KeyValuePair<int, float> started;
            if (!_attackChecks.TryGetValue(elephant.Index, out started) || now - started.Value < 0.2f)
            {
                return;
            }
            _attackChecks.Remove(elephant.Index);
            int current = elephant.GetCurrentAction(0).Index;
            if (_attackLogs++ < 150)
            {
                Log.Write("attack check: " + elephant.Name + " 0.2 s later plays action " + current
                          + (current == started.Key
                              ? " (still the attack, progress " + elephant.GetCurrentActionProgress(0).ToString("0.00") + ")"
                              : " (the attack " + started.Key + " was REPLACED)"));
            }
        }

        /// <summary>CombatHotKeyCategory game key 14: Jump, Space by default.</summary>
        private const int JumpGameKey = 14;

        private static InputKey _jumpKey;
        private static bool _jumpKeyResolved;
        private static bool _haveJumpKey;
        private int _spaceLogs;

        /// <summary>
        /// Was the jump key (Space) pressed this frame? Read from the key itself: the second test
        /// (2026-09-13 16:45) showed the Rear / Jump flags it sets are already gone by the time
        /// OnMissionTick reads them. The key bound to game key 14 is looked up once, so a
        /// rebound key still works, and read with Input.IsKeyPressed, as the kneel key is;
        /// Mission.InputManager is the fallback (the mission starts it as an empty context).
        /// </summary>
        private bool JumpKeyPressed()
        {
            try
            {
                if (!_jumpKeyResolved)
                {
                    _jumpKeyResolved = true;
                    GameKeyContext combat = HotKeyManager.GetCategory("CombatHotKeyCategory");
                    GameKey key = combat != null ? combat.GetGameKey(JumpGameKey) : null;
                    if (key != null && key.KeyboardKey != null)
                    {
                        _jumpKey = key.KeyboardKey.InputKey;
                        _haveJumpKey = true;
                    }
                    Log.Write("attack key: game key 14 (jump) is " + (_haveJumpKey ? _jumpKey.ToString() : "NOT FOUND"));
                }
                if (_haveJumpKey && Input.IsKeyPressed(_jumpKey))
                {
                    return true;
                }
                IInputContext input = Mission.InputManager;
                return input != null && input.IsGameKeyPressed(JumpGameKey);
            }
            catch (Exception)
            {
                return false;
            }
        }

        /// <summary>
        /// Space while riding: the running attack when moving, never a hop.
        /// MissionMainAgentController sends Space as Rear when the RIDER's own MovementVelocity is
        /// under 0.3 m/s and as Jump otherwise, and a rider hardly moves relative to his mount, so
        /// the elephant's own speed decides here. The key is read directly (JumpKeyPressed); the
        /// flags are still cleared if they are there. Standing, Space is left to the game: its
        /// rear is the swipe.
        /// </summary>
        private void TickPlayerAttack(Agent elephant)
        {
            Agent rider = elephant.RiderAgent;
            if (rider == null || !rider.IsActive() || !ReferenceEquals(rider, Mission.MainAgent)
                || !rider.IsPlayerControlled)
            {
                return;
            }
            const Agent.EventControlFlag space = Agent.EventControlFlag.Rear | Agent.EventControlFlag.Jump;
            Agent.EventControlFlag flags = rider.EventControlFlags;
            bool key = JumpKeyPressed();
            if (!key && (flags & space) == 0)
            {
                return;
            }
            float speed = ForwardSpeed(elephant);
            bool moving = speed >= PlayerRunningAttackSpeed;
            if (_spaceLogs < 20)
            {
                _spaceLogs++;
                Log.Write("space: " + elephant.Name + " at " + speed.ToString("0.0") + " m/s, key "
                          + key + ", flags " + flags
                          + (moving ? " -> running attack" : " -> left to the game (its rear is the swipe)"));
            }
            if (!moving && (flags & Agent.EventControlFlag.Jump) == 0)
            {
                return;                                 // standing: the game's own rear, the swipe
            }
            if ((flags & space) != 0)
            {
                rider.EventControlFlags = flags & ~space;   // no hop, no rear
            }
            if (IsAttackAction(elephant.GetCurrentAction(0).Index) || IsPanicking(elephant))
            {
                return;
            }
            ActionIndexCache swipe = _swipeElephant.Index >= 0 ? _swipeElephant : _swipeHorse;
            PlayAttack(elephant, moving ? _attackRun : swipe,
                       moving ? "the player, running attack" : "the player, swipe");
        }

        /// <summary>An AI rider attacks when an enemy on foot is within reach.</summary>
        private void TickAiAttack(Agent elephant, float now)
        {
            Agent rider = elephant.RiderAgent;
            if (rider == null || !rider.IsActive() || !rider.IsAIControlled || !_damaging
                || IsPanicking(elephant))
            {
                return;
            }
            float next;
            if (_nextAiAttack.TryGetValue(elephant.Index, out next) && now < next)
            {
                return;
            }
            _nextAiAttack[elephant.Index] = now + AiAttackCheckInterval;
            if (IsAttackAction(elephant.GetCurrentAction(0).Index))
            {
                return;
            }
            Agent target = EnemyInReach(elephant, rider);
            if (target == null)
            {
                return;
            }
            bool running = ForwardSpeed(elephant) >= AiRunningAttackSpeed;
            ActionIndexCache swipe = _swipeElephant.Index >= 0 ? _swipeElephant : _swipeHorse;
            PlayAttack(elephant, running ? _attackRun : swipe,
                       "AI " + rider.Name + ", " + (running ? "running attack" : "swipe")
                       + " at " + target.Name);
            _nextAiAttack[elephant.Index] = now + AiAttackCooldown
                                            + MBRandom.RandomFloat * AiAttackCooldownJitter;
        }

        /// <summary>
        /// An enemy within the attack's reach (plus AiTriggerMargin), in front of the head, or
        /// null: on foot, on a horse, or the horse under one. The first version wanted an enemy
        /// on foot within the bare reach, and in the third test AI riders attacked only 21 times
        /// in seven minutes.
        /// </summary>
        private Agent EnemyInReach(Agent elephant, Agent rider)
        {
            Vec3 head = HeadPosition(elephant);
            Vec2 forward = (head - elephant.Position).AsVec2;
            if (forward.LengthSquared < 0.01f)
            {
                forward = Forward(elephant);
            }
            forward = forward.Normalized();
            float reach = AttackRadius + VictimBodyRadius + AiTriggerMargin;
            CollectNearby(head.AsVec2, reach);
            foreach (Agent a in _nearby)
            {
                if (!IsVictim(elephant, a) || !IsEnemyOfRider(a, rider))
                {
                    continue;
                }
                Vec2 off = a.Position.AsVec2 - head.AsVec2;
                if (off.Length <= reach && off.DotProduct(forward) >= 0f)
                {
                    return a;
                }
            }
            return null;
        }

        /// <summary>A mount is an enemy through its rider; anyone else, by team.</summary>
        private static bool IsEnemyOfRider(Agent a, Agent rider)
        {
            if (a.IsMount)
            {
                Agent mountRider = a.RiderAgent;
                return mountRider != null && mountRider.IsActive() && mountRider.IsEnemyOf(rider);
            }
            return a.IsEnemyOf(rider);
        }

        /// <summary>
        /// Called from ElephantSelfDamagePatch for every blow another agent lands on a war
        /// elephant, before Agent.HandleBlow applies it (and after the pike check, which may
        /// have doubled it).
        /// </summary>
        internal static void ApplyShrugOff(Agent elephant, ref Blow b)
        {
            try
            {
                // A LETHAL BLOW IS LEFT EXACTLY AS THE GAME MADE IT (2026-10-13).
                //
                // Shrug-off exists so small hits do not lock the elephant in a flinch; a killing
                // blow has no animation left to protect. And Agent.HandleBlow hands THIS blow to
                // Agent.Die ("if (Health < 1f) Die(b)"), where the engine decides the death
                // reaction and the ragdoll impulse from these very flags, then runs the hit
                // reaction afterwards on an agent that is already dead. A killing blow flagged
                // ShrugOff with its KnockDown and KnockBack stripped is a combination the engine
                // never makes itself, and native Agent.Die is where the testers' random battle
                // crashes land (two BUTR reports). It would also have applied to most elephant
                // deaths in a melee, because "attacking" alone triggers the rewrite and an
                // elephant in a melee is attacking almost constantly.
                //
                // HandleBlow kills when the health left is under 1, not at 0, hence the - 1f.
                // Health here is still the health BEFORE this blow: our prefix runs first.
                if (b.InflictedDamage >= elephant.Health - 1f)
                {
                    if (_shrugLogs < 25)
                    {
                        _shrugLogs++;
                        Log.Write("shrug-off: LETHAL blow on " + elephant.Name + " (" + b.InflictedDamage
                                  + " damage vs " + elephant.Health.ToString("0")
                                  + " health) left exactly as the game made it, flags " + b.BlowFlag);
                    }
                    return;
                }
                BlowFlags before = b.BlowFlag;
                bool attacking = IsAttacking(elephant);
                b.BlowFlag &= ~BlowFlags.MakesRear;
                if (attacking || b.InflictedDamage < ShrugOffBelowDamage)
                {
                    b.BlowFlag = (b.BlowFlag | BlowFlags.ShrugOff)
                                 & ~(BlowFlags.KnockBack | BlowFlags.KnockDown);
                }
                if ((b.BlowFlag & BlowFlags.ShrugOff) == 0 && b.InflictedDamage > 0)
                {
                    QueueHitSound(elephant);            // a hit it flinches from
                }
                if (b.BlowFlag != before && _shrugLogs < 25)
                {
                    _shrugLogs++;
                    Log.Write("shrug-off: " + elephant.Name + " took " + b.InflictedDamage
                              + (attacking ? " while attacking" : "") + ", flags " + before
                              + " -> " + b.BlowFlag);
                }
            }
            catch (Exception ex)
            {
                Log.Write("shrug-off failed: " + ex.Message);
            }
        }
    }
}
