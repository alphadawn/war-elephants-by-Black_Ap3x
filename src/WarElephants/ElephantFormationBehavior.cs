using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// War elephants fight as their own formation (2026-09-13).
    ///
    /// The game has 8 formation slots and only 4 troop types; the other 4 slot classes
    /// (Skirmisher, HeavyInfantry, LightCavalry, HeavyCavalry) are unused by vanilla, Eagle
    /// Rising and our troops, except Skirmisher, which RBM's AI uses. So everyone riding an
    /// elephant goes to formation 8, class HeavyCavalry.
    ///
    ///   spawn           Mission.GetAgentTroopClass_Override, the game's own hook for this (its
    ///                   lord's-hall fights use it), returns HeavyCavalry for a troop whose
    ///                   equipment has an elephant. It replaces the whole of
    ///                   Mission.GetAgentTroopClass, so the naval / sally-out dismount of that
    ///                   method is repeated here, and so was the siege dismount, until
    ///                   2026-09-16: an elephant now keeps formation 8 in a siege too, mounted,
    ///                   because ElephantSiegeMountPatch keeps its mount there. Naval and
    ///                   sally-out are unchanged; nothing lets an elephant keep its mount there.
    ///                   Not used where a lord's-hall fight owns it.
    ///   spawn fallback  OnAgentBuild moves anyone actually on an elephant who landed elsewhere
    ///                   (a troop with several equipment sets); never the player.
    ///   order of battle It redistributes troops by type when it opens and when its classes or
    ///                   weights change, and an elephant rider counts as cavalry, so while the
    ///                   player deploys, and once more when deployment ends, the player's elephant
    ///                   riders are moved back to slot 8 (Regroup). NOT by patching
    ///                   Team.RearrangeFormationsAccordingToFilter: the first build did, and
    ///                   patching it at startup broke MovementOrder and crashed every battle.
    ///
    /// The shout, the order-card icon and the formation marker are ElephantFormationUi.
    /// A formation "is" the elephant formation when it is slot 8 and at least half of it rides
    /// elephants (IsElephantFormation), so horsemen moved into slot 8 by the player still read
    /// as cavalry.
    /// </summary>
    public class ElephantFormationBehavior : MissionBehavior
    {
        public const FormationClass ElephantClass = FormationClass.HeavyCavalry;
        internal const string ElephantMonsterId = "war_elephant";

        private bool _subscribed;
        private static int _logs;

        public override MissionBehaviorType BehaviorType
        {
            get { return MissionBehaviorType.Other; }
        }

        /// <summary>
        /// OnCreated, NOT OnBehaviorInitialize: Mission.AfterStart calls OnBehaviorInitialize on the
        /// behaviours it already has and only THEN asks the modules for theirs
        /// (OnMissionBehaviorInitialize), so a behaviour a module adds never gets it. The first
        /// working build used it: the shout patch never went on and the troop class hook was never
        /// subscribed (riders reached slot 8 only through the OnAgentBuild fallback). OnCreated runs
        /// as AddMissionBehavior adds us, before EarlyStart, the deployment plan and any spawn.
        /// </summary>
        public override void OnCreated()
        {
            base.OnCreated();
            try
            {
                ElephantFormationUi.ApplyMissionPatches();      // the shout: see its comment for why not at startup
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation: shout patch failed: " + ex.Message);
            }
            try
            {
                foreach (MissionBehavior behavior in Mission.MissionBehaviors)
                {
                    if (behavior != null && behavior.GetType().Name == "LordsHallFightMissionController")
                    {
                        Log.Write("elephant formation: lord's hall fight, troop classes left to it");
                        return;
                    }
                }
                Mission.GetAgentTroopClass_Override += TroopClass;
                _subscribed = true;
                ElephantFormationUi.EnsureInstalled();
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation: init failed: " + ex.Message);
            }
        }

        public override void OnRemoveBehavior()
        {
            try
            {
                if (_subscribed)
                {
                    Mission.GetAgentTroopClass_Override -= TroopClass;
                    _subscribed = false;
                }
                ElephantVoice.ReleaseAll();
                ElephantFormationUi.ForgetSetupWidgets();
            }
            catch (Exception)
            {
            }
            base.OnRemoveBehavior();
        }

        /// <summary>Ticks between regroups while the player deploys (the order of battle may be paused).</summary>
        private const int RegroupEveryTicks = 15;
        private int _regroupTicks;
        private bool _regroupFailed;

        public override void OnMissionTick(float dt)
        {
            try
            {
                ElephantVoice.Tick();
            }
            catch (Exception)
            {
            }
            if (Mission.Mode != MissionMode.Deployment || Mission.IsDeploymentFinished || ++_regroupTicks < RegroupEveryTicks)
            {
                return;
            }
            _regroupTicks = 0;
            try
            {
                Regroup(Mission.PlayerTeam, "the order of battle");
            }
            catch (Exception ex)
            {
                if (!_regroupFailed)
                {
                    _regroupFailed = true;
                    Log.Write("elephant formation: regroup failed: " + ex.Message);
                }
            }
            try
            {
                ElephantFormationUi.RefreshSetupIcons();       // the setup screen's icons follow the regroup
            }
            catch (Exception)
            {
            }
        }

        public override void OnDeploymentFinished()
        {
            base.OnDeploymentFinished();
            try
            {
                Regroup(Mission.PlayerTeam, "deployment");
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation: regroup after deployment failed: " + ex.Message);
            }
        }

        /// <summary>Mission.GetAgentTroopClass, with elephant riders in slot 8. Never throws into the game.</summary>
        private FormationClass TroopClass(BattleSideEnum side, BasicCharacterObject character)
        {
            FormationClass troopClass = FormationClass.Infantry;
            try
            {
                troopClass = character.GetFormationClass();
                Mission mission = Mission;
                // A siege elephant keeps its mount (ElephantSiegeMountPatch, 2026-09-16), so it
                // keeps formation 8 here too, in front of the dismount below -- the two must agree,
                // or he would stand mounted in an infantry-classed slot, or dismounted in slot 8.
                // Naval and sally-out are untouched: nothing lets an elephant keep its mount there.
                if (mission.IsSiegeBattle && RidesElephant(character))
                {
                    if (_logs++ < 20)
                    {
                        Log.Write("elephant formation: " + character.Name + " (" + side
                                  + ") spawns mounted in formation 8, in a siege");
                    }
                    return ElephantClass;
                }
                if (mission.IsSiegeBattle || mission.IsNavalBattle || mission.IsNavalRaidBattle
                    || (mission.IsSallyOutBattle && side == BattleSideEnum.Attacker))
                {
                    return troopClass.DismountedClass();
                }
                if (RidesElephant(character))
                {
                    if (_logs++ < 20)
                    {
                        Log.Write("elephant formation: " + character.Name + " (" + side + ") spawns in formation 8");
                    }
                    return ElephantClass;
                }
            }
            catch (Exception ex)
            {
                if (_logs++ < 20)
                {
                    Log.Write("elephant formation: troop class failed, the game's own used: " + ex.Message);
                }
            }
            return troopClass;
        }

        public override void OnAgentBuild(Agent agent, Banner banner)
        {
            try
            {
                if (agent == null || !agent.IsHuman || agent.IsMainAgent || agent.Team == null
                    || !RidesElephant(agent))
                {
                    return;
                }
                Formation current = agent.Formation;
                if (current == null || current.FormationIndex == ElephantClass)
                {
                    return;
                }
                Formation target = agent.Team.GetFormation(ElephantClass);
                if (target == null)
                {
                    return;
                }
                agent.Formation = target;
                if (_logs++ < 40)
                {
                    Log.Write("elephant formation: " + agent.Name + " moved from formation "
                              + ((int)current.FormationIndex + 1) + " to 8 at spawn");
                }
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation: OnAgentBuild failed: " + ex.Message);
            }
        }

        internal static bool RidesElephant(Agent agent)
        {
            Agent mount = agent != null ? agent.MountAgent : null;
            return mount != null && mount.Monster != null
                   && string.Equals(mount.Monster.StringId, ElephantMonsterId, StringComparison.Ordinal);
        }

        internal static bool RidesElephant(BasicCharacterObject character)
        {
            if (character == null)
            {
                return false;
            }
            Equipment equipment = character.Equipment;
            if (equipment == null)
            {
                return false;
            }
            ItemObject horse = equipment[EquipmentIndex.Horse].Item;
            return horse != null && horse.HasHorseComponent && horse.HorseComponent.Monster != null
                   && string.Equals(horse.HorseComponent.Monster.StringId, ElephantMonsterId, StringComparison.Ordinal);
        }

        /// <summary>Slot 8, and at least half of its men on elephants.</summary>
        internal static bool IsElephantFormation(Formation formation)
        {
            if (formation == null || formation.FormationIndex != ElephantClass || formation.CountOfUnits <= 0)
            {
                return false;
            }
            int riders = 0;
            int total = 0;
            formation.ApplyActionOnEachUnit(delegate(Agent unit)
            {
                total++;
                if (RidesElephant(unit))
                {
                    riders++;
                }
            });
            return riders > 0 && riders * 2 >= total;
        }

        /// <summary>After the order of battle sorts a team: its elephant riders back to slot 8.</summary>
        internal static void Regroup(Team team, string why)
        {
            if (team == null)
            {
                return;
            }
            Formation target = team.GetFormation(ElephantClass);
            if (target == null)
            {
                return;
            }
            List<Agent> move = new List<Agent>();
            foreach (Formation formation in team.FormationsIncludingEmpty)
            {
                if (formation == null || formation == target || formation.CountOfUnits <= 0)
                {
                    continue;
                }
                formation.ApplyActionOnEachUnit(delegate(Agent unit)
                {
                    if (!unit.IsMainAgent && RidesElephant(unit))
                    {
                        move.Add(unit);
                    }
                });
            }
            foreach (Agent unit in move)
            {
                unit.Formation = target;
            }
            if (move.Count > 0 && _logs++ < 60)
            {
                Log.Write("elephant formation: " + move.Count + " elephant rider(s) back to formation 8 after " + why);
            }
        }
    }

    /// <summary>
    /// "War elephants!" when the elephant formation is selected: the user's five recordings
    /// (ModuleSounds/war_elephant_order_*.ogg), male or female by the speaker, one at random,
    /// instead of the game's own "Cavalry!" (ElephantFormationUi's prefix on
    /// OrderController.PlayFormationSelectedGesture).
    ///
    /// Each recording is declared twice in module_sounds.xml (the user's design, 2026-09-13):
    ///   war_elephant_order_*      3D (mission_voice_shout), at the speaker's eyes, following him:
    ///                             the player on the setup screen before a battle (Mission.Mode is
    ///                             Deployment there), and anyone who is not the player, always
    ///   war_elephant_order_*_2d   2D (ui): the player in battle
    /// The game's own shout is the speaker's engine voice (Agent.MakeVoice), which only plays the
    /// game's packed voice events. Tried first: 3D alone faded in battle (the order menu's slow
    /// motion fades mission sounds); ui 2D was not heard on the setup screen;
    /// SoundEvent.PlaySound2D returns false for a module sound.
    /// </summary>
    internal static class ElephantVoice
    {
        private static readonly string[] MaleNames =
        {
            "war_elephant_order_male1", "war_elephant_order_male2", "war_elephant_order_male3"
        };
        private static readonly string[] FemaleNames =
        {
            "war_elephant_order_female1", "war_elephant_order_female2"
        };
        private const string FlatSuffix = "_2d";

        private const double MinInterval = 0.4;
        private const double Lifetime = 3.0;

        private static List<int> _male3D;
        private static List<int> _female3D;
        private static List<int> _male2D;
        private static List<int> _female2D;
        private static long _nextAllowedTicks;
        private static int _logs;

        private sealed class Shout
        {
            public SoundEvent Event;
            public Agent Follow;
            public long Started;
        }

        private static readonly List<Shout> Active = new List<Shout>();

        private static List<int> Resolve(string[] names, string suffix)
        {
            List<int> ids = new List<int>();
            foreach (string baseName in names)
            {
                string name = baseName + suffix;
                int id = SoundEvent.GetEventIdFromString(name);
                if (id >= 0)
                {
                    ids.Add(id);
                }
                else if (_logs++ < 20)
                {
                    Log.Write("order shout: sound " + name + " not found (module_sounds.xml?)");
                }
            }
            return ids;
        }

        /// <returns>true when a recording was played (the game's shout is then skipped)</returns>
        internal static bool Play(Agent speaker)
        {
            Mission mission = Mission.Current;
            if (speaker == null || mission == null || mission.Scene == null)
            {
                return false;
            }
            if (_male3D == null)
            {
                _male3D = Resolve(MaleNames, "");
                _female3D = Resolve(FemaleNames, "");
                _male2D = Resolve(MaleNames, FlatSuffix);
                _female2D = Resolve(FemaleNames, FlatSuffix);
            }
            // 2D only for the player, and only once the battle is on
            bool flat = speaker.IsMainAgent && mission.Mode != MissionMode.Deployment;
            List<int> pool = Pick(speaker.IsFemale, flat);
            if (pool.Count == 0)
            {
                return false;
            }
            // real time, not mission time: the setup screen before a battle may hold the mission clock
            long nowTicks = DateTime.UtcNow.Ticks;
            if (nowTicks < _nextAllowedTicks)
            {
                return true;                            // just said it: stay quiet, no "Cavalry!" either
            }
            _nextAllowedTicks = nowTicks + TimeSpan.FromSeconds(MinInterval).Ticks;

            SoundEvent sound = SoundEvent.CreateEvent(pool[MBRandom.RandomInt(pool.Count)], mission.Scene);
            if (sound == null || sound.IsNullSoundEvent())
            {
                return false;
            }
            sound.SetPosition(speaker.GetEyeGlobalPosition());
            sound.Play();
            Shout shout = new Shout();
            shout.Event = sound;
            shout.Follow = flat ? null : speaker;
            shout.Started = nowTicks;
            Active.Add(shout);
            if (_logs++ < 60)
            {
                Log.Write("order shout: war elephants (" + (speaker.IsFemale ? "female" : "male") + ", "
                          + (flat ? "2D" : "3D from the speaker") + ", " + mission.Mode + ") by " + speaker.Name);
            }
            return true;
        }

        /// <summary>The speaker's voice in the wanted version; the other voice if it has none.</summary>
        private static List<int> Pick(bool female, bool flat)
        {
            List<int> wanted = flat ? (female ? _female2D : _male2D) : (female ? _female3D : _male3D);
            if (wanted.Count > 0)
            {
                return wanted;
            }
            return flat ? (female ? _male2D : _female2D) : (female ? _male3D : _female3D);
        }

        /// <summary>Every tick: 3D shouts follow their speaker; finished ones are released (real time).</summary>
        internal static void Tick()
        {
            if (Active.Count == 0)
            {
                return;
            }
            long now = DateTime.UtcNow.Ticks;
            long lifetime = TimeSpan.FromSeconds(Lifetime).Ticks;
            for (int i = Active.Count - 1; i >= 0; i--)
            {
                Shout shout = Active[i];
                if (now - shout.Started < lifetime)
                {
                    if (shout.Follow != null && shout.Follow.IsActive())
                    {
                        try
                        {
                            shout.Event.SetPosition(shout.Follow.GetEyeGlobalPosition());
                        }
                        catch (Exception)
                        {
                        }
                    }
                    continue;
                }
                try
                {
                    shout.Event.Release();
                }
                catch (Exception)
                {
                }
                Active.RemoveAt(i);
            }
        }

        internal static void ReleaseAll()
        {
            foreach (Shout shout in Active)
            {
                try
                {
                    shout.Event.Release();
                }
                catch (Exception)
                {
                }
            }
            Active.Clear();
            _nextAllowedTicks = 0;
        }
    }
}
