using System;
using System.Collections.Generic;
using TaleWorlds.Core;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The blood ON the elephant and the wound itself (2026-12-25, the user's idea; the spray is Blood.cs).
    ///
    /// Head: the more it is stabbed and the longer it bleeds, the further the blood runs down its face.
    /// Tusks: every man it kills itself bloodies them more, from the tips up. All elephants, the enemy's too.
    /// Wound: a modelled one, bigger with each stab.
    ///
    /// HOW. we_blood_head and we_blood_tusks are thin copies of the skin, 4 mm above it, on the elephant's own
    /// bones, added like the game adds a harness. The alpha of their picture says WHEN a spot gets bloody, and
    /// the shader hides what is under the material's alpha test value. So "more blood" is a material with a lower
    /// value: BloodSteps ready-made ones, shared by all elephants of the battle.
    /// we_wound_1 to _3 are small meshes; one is shown at a time.
    /// </summary>
    public partial class ElephantCombatBehavior
    {
        private const int BloodSteps = 40;
        private const float KillsForRedTusks = 10f;

        // how far the blood has come: when the blade goes in, SoakTime later, RunTime later; one row per stab
        private static readonly float[][] HeadBlood =
        {
            new[] { 0.05f, 0.20f, 0.30f }, new[] { 0.34f, 0.50f, 0.58f }, new[] { 0.62f, 0.85f, 1.00f }
        };
        private const float SoakTime = 1.5f;
        private const float RunTime = 6f;

        private sealed class BloodSkin
        {
            public MetaMesh Mesh;
            public Mesh Surface;
            public float Level;
            public int Step;                            // 0: nothing to see
        }

        private sealed class Gore
        {
            public Agent Elephant;
            public bool Deleted;                        // only its body is left
            public int Stabs;
            public float LastStab;
            public int Kills;
            public BloodSkin Head;
            public BloodSkin Tusks;
            public MetaMesh Wound;
            public bool Hidden;
        }

        private readonly List<Gore> _gore = new List<Gore>();
        private Material[] _bloodSteps;
        private bool _goreBroken;

        private Gore GoreOf(Agent elephant)
        {
            foreach (Gore g in _gore)
            {
                if (ReferenceEquals(g.Elephant, elephant))
                {
                    return g;
                }
            }
            Gore made = new Gore { Elephant = elephant };
            _gore.Add(made);
            return made;
        }

        // ---------------------------------------------------------------------
        // what happens to it

        /// <summary>The blade has gone in: the next bigger wound, and more blood on the head.</summary>
        private void WoundGrows(Agent elephant, float now)
        {
            if (_goreBroken || !BannerlordConfig.ShowBlood)
            {
                return;
            }
            try
            {
                Gore g = GoreOf(elephant);
                g.Stabs++;
                g.LastStab = now;
                if (g.Stabs > HeadBlood.Length)
                {
                    return;
                }
                MetaMesh wound = Wear(elephant, "we_wound_" + g.Stabs);
                if (g.Wound != null)
                {
                    g.Wound.SetVisibilityMask((VisibilityMaskFlags)0);
                }
                g.Wound = wound;
                if (g.Head == null)
                {
                    g.Head = WearBlood(elephant, "we_blood_head");
                }
                Log.Write("gore: wound " + g.Stabs + " on " + elephant.Name);
            }
            catch (Exception ex)
            {
                GoreFails(ex);
            }
        }

        /// <summary>
        /// Did an elephant kill him itself, with a blow, by trampling or by throwing him? Not its crew, not its
        /// rider's weapon, and not the men it throws off when it crashes.
        /// </summary>
        private void CountForTusks(Agent victim, Agent killer, AgentState state, KillingBlow blow)
        {
            if (_goreBroken || !victim.IsHuman || blow.IsMissile || !BannerlordConfig.ShowBlood
                || (state != AgentState.Killed && state != AgentState.Unconscious))
            {
                return;
            }
            // the blow is the elephant's; the game may name its rider as the killer
            Agent elephant = blow.OwnerId >= 0 ? Mission.FindAgentWithIndex(blow.OwnerId) : killer;
            if (elephant == null || !IsOurElephant(elephant) || IsDying(elephant))
            {
                return;
            }
            try
            {
                Gore g = GoreOf(elephant);
                g.Kills++;
                if (g.Tusks == null)
                {
                    g.Tusks = WearBlood(elephant, "we_blood_tusks");
                }
                if (g.Kills <= 12)
                {
                    Log.Write("gore: " + elephant.Name + " has killed " + g.Kills);
                }
            }
            catch (Exception ex)
            {
                GoreFails(ex);
            }
        }

        /// <summary>The game lets go of the agent. A corpse's meshes stay ours to colour until the blood has run.</summary>
        private void GoreDeleted(Agent agent)
        {
            foreach (Gore g in _gore)
            {
                if (ReferenceEquals(g.Elephant, agent))
                {
                    g.Deleted = true;
                }
            }
        }

        private void ForgetGore()
        {
            _gore.Clear();
            _bloodSteps = null;
        }

        private void GoreFails(Exception ex)
        {
            _goreBroken = true;                         // the battle goes on without it
            Log.Write("gore: switched off for this battle: " + ex.GetType().Name + ": " + ex.Message);
        }

        // ---------------------------------------------------------------------
        // every tick

        private void TickGore(float now, float dt)
        {
            if (_goreBroken || _gore.Count == 0)
            {
                return;
            }
            try
            {
                bool hide = !BannerlordConfig.ShowBlood;
                for (int i = _gore.Count - 1; i >= 0; i--)
                {
                    Gore g = _gore[i];
                    float head = HeadLevel(g, now);
                    float tusks = TuskLevel(g.Kills);
                    Spread(g.Head, head, dt);
                    Spread(g.Tusks, tusks, dt);
                    if (hide != g.Hidden)
                    {
                        g.Hidden = hide;
                        Show(g.Wound, !hide);
                        Show(g.Head != null && g.Head.Step > 0 ? g.Head.Mesh : null, !hide);
                        Show(g.Tusks != null && g.Tusks.Step > 0 ? g.Tusks.Mesh : null, !hide);
                    }
                    if (g.Deleted && Done(g.Head, head) && Done(g.Tusks, tusks) && now - g.LastStab > RunTime + 1f)
                    {
                        _gore.RemoveAt(i);
                    }
                }
            }
            catch (Exception ex)
            {
                GoreFails(ex);
            }
        }

        private static float HeadLevel(Gore g, float now)
        {
            if (g.Stabs == 0)
            {
                return 0f;
            }
            float[] row = HeadBlood[Math.Min(g.Stabs, HeadBlood.Length) - 1];
            float age = now - g.LastStab;
            return age < SoakTime
                ? row[0] + (row[1] - row[0]) * age / SoakTime
                : row[1] + (row[2] - row[1]) * MBMath.ClampFloat((age - SoakTime) / (RunTime - SoakTime), 0f, 1f);
        }

        private static float TuskLevel(int kills)
        {
            return kills == 0 ? 0f : (float)Math.Pow(Math.Min(1f, kills / KillsForRedTusks), 0.8);
        }

        private static bool Done(BloodSkin skin, float level)
        {
            return skin == null || skin.Level >= level;
        }

        /// <summary>Never less blood than before, and a jump takes a moment.</summary>
        private void Spread(BloodSkin skin, float level, float dt)
        {
            if (skin == null || skin.Level >= level)
            {
                return;
            }
            skin.Level = Math.Min(level, skin.Level + 0.6f * dt);
            int step = (int)Math.Ceiling(skin.Level * BloodSteps - 0.01f);
            if (step <= skin.Step)
            {
                return;
            }
            skin.Surface.SetMaterial(BloodStep(step));
            if (skin.Step == 0 && BannerlordConfig.ShowBlood)
            {
                Show(skin.Mesh, true);
            }
            skin.Step = step;
        }

        // ---------------------------------------------------------------------
        // meshes and materials

        private static void Show(MetaMesh mesh, bool on)
        {
            if (mesh != null)
            {
                mesh.SetVisibilityMask(on ? (VisibilityMaskFlags)uint.MaxValue : (VisibilityMaskFlags)0);
            }
        }

        private BloodSkin WearBlood(Agent elephant, string name)
        {
            BloodStep(1);
            BloodSkin skin = new BloodSkin { Mesh = Wear(elephant, name) };
            skin.Surface = skin.Mesh.GetMeshAtIndex(0);
            Show(skin.Mesh, false);
            return skin;
        }

        /// <summary>Puts a mesh made for the elephant's skeleton on it, as the game does with a harness.</summary>
        private static MetaMesh Wear(Agent elephant, string name)
        {
            MetaMesh mesh = MetaMesh.GetCopy(name, false, true);
            if (mesh == null || !mesh.IsValid || mesh.MeshCount == 0)
            {
                throw new InvalidOperationException("the mesh " + name + " is not in the game");
            }
            MBAgentVisuals visuals = elephant.AgentVisuals;
            if (visuals == null || !visuals.IsValid())
            {
                throw new InvalidOperationException("the elephant has no body to put " + name + " on");
            }
            visuals.AddMultiMesh(mesh, (BodyMeshTypes)(-1));
            return mesh;
        }

        /// <summary>The blood material for a step: 1 is the first drops, BloodSteps all of it.</summary>
        private Material BloodStep(int step)
        {
            if (_bloodSteps == null)
            {
                Material blood = Material.GetFromResource("we_blood");
                if (blood == null || !blood.IsValid)
                {
                    throw new InvalidOperationException("the material we_blood is not in the game");
                }
                Material[] steps = new Material[BloodSteps + 1];
                for (int i = 1; i <= BloodSteps; i++)
                {
                    // the picture's alpha: 255 the first spot, 12 the last, 0 never
                    steps[i] = blood.CreateCopy();
                    steps[i].SetAlphaTestValue(1f - 0.96f * i / BloodSteps);
                }
                _bloodSteps = steps;
                Log.Write("gore: " + BloodSteps + " blood materials, alpha test from "
                          + steps[1].GetAlphaTestValue().ToString("0.000") + " to "
                          + steps[BloodSteps].GetAlphaTestValue().ToString("0.000") + " (0.976 to 0.040 wanted)");
            }
            return _bloodSteps[Math.Min(step, BloodSteps)];
        }
    }
}
