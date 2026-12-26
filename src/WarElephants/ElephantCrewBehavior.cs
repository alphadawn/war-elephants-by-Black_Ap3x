using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Xml;
using TaleWorlds.Core;
using TaleWorlds.Engine;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;
using TaleWorlds.ObjectSystem;

namespace WarElephants
{
    /// <summary>
    /// Two soldiers in the howdah, fighting from it. WORKING, 2026-09-12.
    ///
    /// The crewed howdahs are ordinary HorseHarness items (elephants.xml) with the
    /// same mesh as the plain one. Nothing about the crew is in the item: when a
    /// battle starts, this behaviour reads which howdah a ridden elephant wears,
    /// looks it up in the crew table, and spawns that crew in the tower.
    ///
    /// THE CREWS ARE IN XML (2026-09-12). ModuleData/howdah_crews.xml says which
    /// troops ride in which howdah item; it is read at the start of every battle, so
    /// it can be edited between battles. The troops themselves are ordinary
    /// NPCCharacters -- ours are in ModuleData/howdah_troops.xml, registered in
    /// SubModule.xml -- and each crewman fights with his troop's own gear unless
    /// the crew file lists Weapon overrides for him. A second, third, fourth crewed
    /// howdah is a copied item in elephants.xml plus a Howdah block in the crew
    /// file; no code. If the file is missing or cannot be read, the built-in crews
    /// below are used and the log says why. preflight check 7d checks the file.
    ///
    /// WHAT THE IN-GAME TESTS SHOWED, ALL LOGGED (full write-up: ELEPHANT_HANDOFF.md,
    /// "Howdah crews"):
    ///
    ///   1. Gravity off + pinned to an entity + SetTargetZ, teleported back every
    ///      tick: pinning works (the engine carries a pinned man with the entity) but
    ///      SpawnAgent puts them on the ground and every teleport lands them there --
    ///      there was nothing solid up there to land on.
    ///   2. War Sails' boarding-net lift (ClimbingMachine: gravity off, pinned, the
    ///      whole target frame every tick, no teleport) gets a man up in 0.6 s. A man
    ///      teleported onto a navmesh deck with gravity ON falls straight through it.
    ///   3. Everyone lifted: aboard all battle, but ammo never went down.
    ///   4. With gravity off: 49 windups, 48 aborted about 0.12 s in, whichever way
    ///      the target lay. A gravity-less agent is in movement mode 8 (NoPhysics) --
    ///      the "endlessly falling" pose -- and cannot finish a ranged attack.
    ///   5. A SOLID FLOOR with gravity on: mode 1 (Land), and he SHOOTS. The other man
    ///      was lost to an edge clamp: SetTargetPosition on a man standing on a moving
    ///      floor makes him WALK to that point instead of riding.
    ///   6. No steering once aboard: both men aboard, both firing -- "works as
    ///      intended" (the user). They could stand part-way through the tower's walls.
    ///   7. Invisible solid WALLS held until hard braking downhill pushed a man out;
    ///      the recovery lift then pulled him into the wall and he hung outside.
    ///   8. Put-back inside past 0.55 m, and walls off while anyone is lifted.
    ///      CONFIRMED (user: "better"): 70 s of fast downhill runs and hard stops,
    ///      both men aboard to the end, 15 javelins thrown, 3 falls all recovered.
    ///      The walls leak -- 88 put-backs, mostly out through the back wall as the
    ///      elephant speeds up. Open: double walls.
    ///
    /// THE RECIPE:
    ///   * lift: gravity off, pinned to the anchor, the boarding net's whole target
    ///     frame every tick until he is on the floor (spawning finds the solid floor
    ///     and usually puts him there at once), walls off while it happens;
    ///   * aboard: gravity ON, standing on the solid floor, inside the solid walls,
    ///     pinned to the anchor so he rides with the elephant, free to move and turn
    ///     on the navmesh deck; nothing steers him;
    ///   * through a wall: put back inside at once;
    ///   * a man who really falls (a metre below the floor, or off it) is lifted
    ///     again, as often as it takes.
    ///
    /// THE SOLID FLOOR AND WALLS are how War Sails builds the plank bridge soldiers
    /// cross between two moving ships: GameEntityPhysicsExtensions.ReplacePhysicsBodyWithQuadPhysicsBody
    /// on an empty entity, material "wood_nonstick", then the Disabled bit cleared.
    /// Both are AgentOnly (only people touch them; arrows and javelins -- the crew's
    /// own included -- go through), Moveable and TwoSided; the floor also HasSteps,
    /// as the plank does, and the walls do not, so nobody steps over them. Each is
    /// its own entity, moved to the floor every tick.
    ///
    /// THE DECK is Native's navmesh prefab ballista_a -- a single flat quad,
    /// 2.65 x 3.27 m at z 0.2, read out of NavMeshPrefabs/ballista_a.bin -- imported
    /// with Scene.ImportNavigationMeshPrefab(prefab, Mission.GetNextDynamicNavMeshIdStart()),
    /// attached to an invisible deck entity with AttachNavigationMeshFaces, scaled to
    /// DeckHalfSize through that entity's frame (the engine honours the scale), and
    /// refreshed with UpdateAttachedNavigationMeshFaces after every scripted move, as
    /// a War Sails ship does. It is where they may walk.
    ///
    /// WHERE THE FLOOR IS. The tower is weighted 100% to RigSpine2_023, so it is
    /// rigid on that bone, and the floor frame is a fixed offset in the bone's own
    /// space: the floor centre measured from the howdah's bind pose (engine x -0.025,
    /// y -0.445, z 4.15; the tower's floor spans x -0.73..0.68, y -1.15..0.26, so its
    /// inner walls stand 0.705 m from that centre each way, and they are 1.07 m
    /// high), taken into the bone's space with the COMPILED rest of RigSpine2_023
    /// (origin 0, -0.6134, 3.2203, from tools/elephant_compiled_skeleton.json, which
    /// the howdah rig's rest matches exactly). Every tick:
    ///
    ///     floor = elephant.Frame  x  spine bone (this frame)  x  FloorOnSpine
    ///
    /// THEY SHOOT FIRST (2026-12-25). The crew belong to no formation while aboard, and a formation is
    /// what normally sets a soldier's AI weights. They used to get BehaviorValueSet.DefaultDetached,
    /// the set for soldiers manning a machine, which rates shooting at 0.02-0.04 against 2-5 for an
    /// ordinary soldier. ShootFirst now gives them weights of their own.
    ///
    /// ORDERS. They obey the hold fire / fire at will order of the elephant's formation (OrderSource).
    ///
    /// FLEEING. The battle counts a side as retreating only when EVERY man of it IsRunningAway, and men
    /// in a tower never run. So they count as running whenever their mahout does, or, without one,
    /// when all the rest of their side does (IsFleeing), and they leave the field with the elephant.
    /// Aboard they do not panic by themselves, for there is nowhere to go. Off the elephant they get
    /// their CanRetreat back, join a formation of their side and are ordinary soldiers.
    ///
    /// AN ENEMY ON THE ELEPHANT: they get off, and no new crew is made for him.
    ///
    /// ONE STEP AHEAD. The engine moves a pinned man after our tick, by when the elephant has gone on:
    /// at 8 m/s he trailed it by 13 cm at 60 frames a second, and more in a ram. The floor is now put
    /// where the elephant will be (its last step again), and whether a man is through a wall is judged
    /// against the floor he was given as well as the one there is now. The walls that leaked, back and
    /// sides, are three deep.
    ///
    /// COVER. The tower is an item mesh, so arrows fly through it. Covers() works out whether a missile
    /// that hit a crewman crossed the wood on its way, and ElephantCrewDeathPatch drops the hit if so.
    ///
    /// AMMUNITION. A man down to his last few javelins or arrows finds another one now and then.
    ///
    /// WHO THEY ARE. Extras that come with the howdah, not troops from the party:
    /// CrewAgentOrigin reports the rider's party, so the scoreboard and every
    /// battle observer get a real party (BattleObserverMissionLogic hands each
    /// agent's party to them unchecked), and records nothing -- no casualties, no
    /// wounds, no XP -- so the party roster is never touched. Checked in the
    /// decompiled game: every campaign consumer of that party looks a troop up
    /// with FindIndexOfTroop / TryGetValue and skips one that is not in the roster.
    /// A HERO is never spawned as crew: a second copy of a lord in the field breaks
    /// the campaign, so a hero troop id in the crew file is refused.
    ///
    /// Crew spawn only in a fight (the same test ElephantCombatBehavior uses: never
    /// in villages or towns), only for an elephant that has a rider (the rider's
    /// team and party are theirs), and are never hit by the elephant's own attacks or
    /// charge. When the elephant goes down they are unpinned, the deck, floor and
    /// walls go, and they drop and fight on foot.
    /// </summary>
    public class ElephantCrewBehavior : MissionBehavior
    {
        private const string ElephantMonsterId = "war_elephant";
        private const string SkeletonName = "elephant_skeleton.001";
        private const string SpineBoneName = "RigSpine2_023";
        private const sbyte SpineBoneFallback = 12;     // its index in the compiled skeleton

        // ---- the floor and walls ------------------------------------------------
        /// <summary>
        /// Where the invisible walls stand, metres from the floor centre: just inside
        /// the tower's own inner walls (0.705 m), so a body stops at the wood, not in it.
        /// </summary>
        private const float WallHalfSize = 0.68f;
        /// <summary>Above the tower's real 1.07 m walls, so nobody is ever pushed over one.</summary>
        private const float WallHeight = 1.25f;
        /// <summary>
        /// Half the walkable deck: where a man's centre may go. A man is 0.37 m wide
        /// either side of his centre, so 0.68 - 0.37 = 0.31 puts his shoulder at the
        /// wall and the AI stops there instead of pushing into it. Two men still fit
        /// diagonally (0.88 m apart at the corners, 0.74 m needed).
        /// </summary>
        private const float DeckHalfSize = 0.30f;
        /// <summary>Half the solid floor: past the walls, so there is floor under every step.</summary>
        private const float FloorQuadHalfSize = 0.85f;
        /// <summary>The same to the back and sides, under the second and third walls there.</summary>
        private const float FloorQuadFar = 1.15f;
        private const float WallGap = 0.14f;
        /// <summary>
        /// A man's centre this far out (on either axis) is at or through a wall --
        /// inside, it cannot pass 0.31 -- and he is put back inside.
        /// </summary>
        private const float EscapedReach = 0.55f;
        /// <summary>Where he is put back: this far out at most, on either axis.</summary>
        private const float PutBackReach = 0.25f;
        /// <summary>A man is put back at most this often, seconds.</summary>
        private const float PutBackCooldown = 0.3f;
        /// <summary>Feet this far above the floor, so they stand on it, not in it.</summary>
        private const float FeetAboveFloor = 0.02f;
        /// <summary>A man is aboard once within this of the floor ...</summary>
        private const float AboardTolerance = 0.3f;
        /// <summary>... and this near its centre.</summary>
        private const float AboardRadius = 0.5f;
        /// <summary>A metre below the floor, or off the solid floor, a man has fallen.</summary>
        private const float FallenHeight = 1.0f;
        private const float FallenDistance = 1.2f;

        /// <summary>The floor is put at most this far ahead of the elephant, metres.</summary>
        private const float MaxLead = 0.5f;
        /// <summary>
        /// When the elephant lies down the tower leans about 37 degrees to one side. Men stand
        /// upright, so they belong at its low side: from LeanStart on the floor moves over there,
        /// by LowSide metres at LeanFull.
        /// </summary>
        private const float LeanStart = 15f, LeanFull = 35f, LowSide = 0.35f;
        /// <summary>The top of the tower's wood above its floor, for cover.</summary>
        private const float RimHeight = 1.07f;
        private const float WoodHalfSize = 0.72f;

        /// <summary>With fewer shots than this left a man finds another now and then.</summary>
        private const int LowAmmo = 5;
        private const float ArrowEvery = 5f, JavelinEvery = 9f;
        private const float MoraleAboard = 20f;
        private const float ThinkEvery = 0.5f;

        /// <summary>The plank bridge's own body flags in War Sails: AgentOnly | HasSteps | Moveable | TwoSided.</summary>
        private const BodyFlags FloorFlags = BodyFlags.AgentOnly | BodyFlags.HasSteps
                                             | BodyFlags.Moveable | BodyFlags.TwoSided;
        /// <summary>The same, without HasSteps: a wall is not something to step up onto.</summary>
        private const BodyFlags WallFlags = BodyFlags.AgentOnly | BodyFlags.Moveable | BodyFlags.TwoSided;
        private const string BodyMaterial = "wood_nonstick";

        /// <summary>
        /// The howdah floor in RigSpine2_023's space: axes x right, y forward, z up
        /// at rest, origin at the floor centre. Derivation in the class comment.
        /// </summary>
        private static MatrixFrame FloorOnSpine()
        {
            MatrixFrame m = MatrixFrame.Identity;
            m.rotation.s = new Vec3(0f, 0f, -1f);
            m.rotation.f = new Vec3(0.99964f, -0.02677f, 0f);
            m.rotation.u = new Vec3(-0.02677f, -0.99964f, 0f);
            m.origin = new Vec3(0.14341f, -0.93383f, 0.025f);
            return m;
        }

        // ---- the deck -----------------------------------------------------------
        /// <summary>
        /// Native NavMeshPrefabs/ballista_a.bin: one flat quad, corners
        /// (1.265, 1.920) (1.318, -1.256) (-1.334, -1.330) (-1.298, 1.936), all at
        /// z 0.2: 2.652 m across x, 3.266 m along y, centre (-0.008, 0.303, 0.2).
        /// </summary>
        private const string DeckPrefab = "ballista_a";
        private const float DeckPrefabWidth = 2.652f, DeckPrefabLength = 3.266f;
        private static readonly Vec3 DeckPrefabCentre = new Vec3(-0.008f, 0.303f, 0.2f);

        // ---- the crews --------------------------------------------------------
        /// <summary>
        /// Where the crew stand, in order: the first man front-left, the second
        /// back-right, diagonal and about 0.8 m apart so two men (body radius 0.37)
        /// do not start inside each other. The tower holds two; that is the most a
        /// howdah may carry.
        /// </summary>
        private static readonly Vec2[] Spots = { new Vec2(-0.28f, 0.28f), new Vec2(0.28f, -0.28f) };
        private const int MaxCrew = 2;
        private const string CrewFile = "howdah_crews.xml";

        /// <summary>One man in a crew: his troop, and optionally weapons to replace his own.</summary>
        private sealed class CrewSpec
        {
            public readonly string TroopId;
            public readonly string[] Weapons;           // empty: the troop's own weapons

            public CrewSpec(string troopId, params string[] weapons)
            {
                TroopId = troopId;
                Weapons = weapons;
            }
        }

        /// <summary>
        /// Used only when ModuleData/howdah_crews.xml is missing or cannot be read.
        /// Native troops with the weapons given, so they work without our own troop
        /// file too.
        /// </summary>
        private static Dictionary<string, List<CrewSpec>> BuiltInCrews()
        {
            const string javelins = "eastern_javelin_2_t3";
            return new Dictionary<string, List<CrewSpec>>
            {
                { "war_elephant_howdah_javelins", new List<CrewSpec> {
                    new CrewSpec("aserai_footman", javelins, javelins, javelins, javelins),
                    new CrewSpec("aserai_footman", javelins, javelins, javelins, javelins) } },
                { "war_elephant_howdah_archers", new List<CrewSpec> {
                    new CrewSpec("aserai_archer", "longbow_recurve_desert_bow", "barbed_arrows", "barbed_arrows", "aserai_sword_3_t3"),
                    new CrewSpec("aserai_archer", "longbow_recurve_desert_bow", "barbed_arrows", "barbed_arrows", "aserai_sword_3_t3") } },
                { "war_elephant_howdah_pike", new List<CrewSpec> {
                    new CrewSpec("aserai_footman", javelins, javelins, javelins, javelins),
                    new CrewSpec("aserai_archer", "longbow_recurve_desert_bow", "barbed_arrows", "barbed_arrows", "aserai_sword_3_t3") } },
            };
        }

        // ---- state ------------------------------------------------------------
        private sealed class Aboard
        {
            public Agent Agent;
            public Vec2 Spot;                           // where he stands, from the floor centre
            public string Tag;                          // "man 1" / "man 2", for the log
            public bool Lifted;                         // on the floor, standing
            public bool GravityWhenAboard = true;       // false only if there is no solid floor
            public bool GravityOn;                      // his gravity is on right now
            public int Lifts;                           // times lifted (1 = just the boarding)
            public int Falls;                           // real falls
            public int PutBacks;                        // times put back inside through a wall
            public float LastPutBack = -100f;
            public float MaxReach;                      // furthest his centre got from the floor centre
            public Agent.ActionStage Stage = Agent.ActionStage.None;
            public int Ammo = -1;
            public int Throws;
            public int Aborts;
            public AgentFlag Flags;                     // his own, before we took two away
            public bool Fading;
            public float NextAmmo;
            public int AmmoFound;
        }

        private sealed class Howdah
        {
            public Agent Elephant;
            public GameEntity Anchor;                   // the floor, stood upright: the crew's parent
            public GameEntity Deck;                     // carries the walkable navmesh quad
            public GameEntity Floor;                    // carries the solid, agent-only floor
            public GameEntity Walls;                    // carries the solid, agent-only walls
            public MatrixFrame Now;                     // the floor under the elephant as it is
            public MatrixFrame Given;                   // where the anchor was last put, a step ahead
            public bool Moved;                          // Now is from an earlier tick
            public Team Team;                           // the crew's side
            public bool ElephantGone;                   // left the field, not killed: so do they
            public bool Deleted;                        // the engine's elephant no longer exists
            public bool Fleeing;
            public FiringOrder.RangedWeaponUsageOrderEnum Firing = FiringOrder.RangedWeaponUsageOrderEnum.FireAtWill;
            public float NextThink;
            public int Blocked;                         // missiles the wood stopped
            public bool WallsSolid = true;              // off only while someone is being lifted
            public int DeckId = -1;
            public readonly List<int> DeckGroups = new List<int>();
            public readonly List<Aboard> Crew = new List<Aboard>();
            /// <summary>
            /// Everyone ever put aboard, the dead included. Crew drops a man the tick after he
            /// dies, so this is the only list that still knows about a corpse, and Release must
            /// detach every one of them before an entity they are attached to is destroyed.
            /// </summary>
            public readonly List<Agent> EverAboard = new List<Agent>();
            public float Born;
            public float NextReport;
        }

        private Dictionary<string, List<CrewSpec>> _crews;      // read at the first fight of the mission
        private readonly Dictionary<Agent, Howdah> _howdahs = new Dictionary<Agent, Howdah>();
        // the elephants themselves, not their Agent.Index, which another one may get later
        private readonly HashSet<Agent> _noCrew = new HashSet<Agent>();
        private readonly HashSet<Agent> _crew = new HashSet<Agent>();
        private readonly List<Agent> _found = new List<Agent>();
        private readonly List<Agent> _gone = new List<Agent>();
        private int _reports;
        private int _notes;
        private int _stageNotes;

        // The solid bodies' corners and triangles, pinned for the engine as War
        // Sails pins its plank's; shared by every howdah.
        //
        // STATIC, AND NEVER FREED (2026-12-25). They used to be freed in OnRemoveBehavior, but a
        // howdah whose elephant is still alive when the battle ends keeps its floor and walls until
        // the scene itself goes, so the engine could still hold the address of an array the garbage
        // collector was by then free to move. War Sails frees its plank's only after removing the
        // entity. These are 44 corners and 66 indices, the same for every howdah: one copy, pinned
        // for as long as the game runs, costs nothing and cannot dangle.
        private static readonly Vec3[] _floorVertices = Quads(
            Quad(-FloorQuadFar, -FloorQuadFar, 0f, FloorQuadFar, -FloorQuadFar, 0f,
                 FloorQuadFar, FloorQuadHalfSize, 0f, -FloorQuadFar, FloorQuadHalfSize, 0f));
        private static readonly Vec3[] _wallVertices = Quads(
            Wall(-WallHalfSize, WallHalfSize, WallHalfSize, WallHalfSize),       // front, the mahout's side: one
            BackWall(0), BackWall(1), BackWall(2),
            SideWall(-1, 0), SideWall(-1, 1), SideWall(-1, 2),
            SideWall(1, 0), SideWall(1, 1), SideWall(1, 2));
        private static readonly int[] _floorIndices = QuadIndices(1);
        private static readonly int[] _wallIndices = QuadIndices(10);
        private static GCHandle _floorVerticesPin, _floorIndicesPin, _wallVerticesPin, _wallIndicesPin;

        private static Vec3[] Quad(float x0, float y0, float z0, float x1, float y1, float z1,
                                   float x2, float y2, float z2, float x3, float y3, float z3)
        {
            return new[] { new Vec3(x0, y0, z0), new Vec3(x1, y1, z1), new Vec3(x2, y2, z2), new Vec3(x3, y3, z3) };
        }

        /// <summary>A vertical quad from (xa, ya) to (xb, yb), from just under the floor to WallHeight.</summary>
        private static Vec3[] Wall(float xa, float ya, float xb, float yb)
        {
            return Quad(xa, ya, -0.05f, xb, yb, -0.05f, xb, yb, WallHeight, xa, ya, WallHeight);
        }

        private static Vec3[] BackWall(int layer)
        {
            float y = -WallHalfSize - layer * WallGap;
            return Wall(-WallHalfSize - layer * WallGap, y, WallHalfSize + layer * WallGap, y);
        }

        private static Vec3[] SideWall(int side, int layer)
        {
            float x = side * (WallHalfSize + layer * WallGap);
            return Wall(x, -WallHalfSize - layer * WallGap, x, WallHalfSize);
        }

        private static Vec3[] Quads(params Vec3[][] quads)
        {
            List<Vec3> all = new List<Vec3>();
            foreach (Vec3[] q in quads)
            {
                all.AddRange(q);
            }
            return all.ToArray();
        }

        private static int[] QuadIndices(int count)
        {
            int[] idx = new int[count * 6];
            for (int q = 0; q < count; q++)
            {
                int v = q * 4, i = q * 6;
                idx[i] = v; idx[i + 1] = v + 1; idx[i + 2] = v + 2;
                idx[i + 3] = v; idx[i + 4] = v + 2; idx[i + 5] = v + 3;
            }
            return idx;
        }

        internal static ElephantCrewBehavior Current;

        public ElephantCrewBehavior()
        {
            // NOT in OnBehaviorInitialize: the first test proved that never ran for
            // this behaviour, so IsCrew() was false and our own charge killed the crew
            Current = this;
        }

        /// <summary>Is this agent howdah crew? The elephants' attacks and charges skip them.</summary>
        internal static bool IsCrew(Agent a)
        {
            ElephantCrewBehavior c = Current;
            return c != null && a != null && c._crew.Contains(a);
        }

        public override MissionBehaviorType BehaviorType
        {
            get { return MissionBehaviorType.Other; }
        }

        public override void OnRemoveBehavior()
        {
            base.OnRemoveBehavior();
            // the scene goes with the mission: its entities are not removed one by one
            _howdahs.Clear();
            _crew.Clear();
            if (ReferenceEquals(Current, this))
            {
                Current = null;
            }
        }

        /// <summary>
        /// The engine has deleted an agent (a corpse cleared away), and its native memory with it.
        /// A crewman must be forgotten HERE (2026-12-25): Release detaches everyone who was ever
        /// aboard, corpses included, and the C# Agent keeps its old native pointer after deletion
        /// (it is only zeroed when the mission clears), so detaching a deleted one wrote into
        /// memory the engine had already freed or given to somebody else. He was detached when he
        /// died (OnCrewmanDying), so there is nothing left to undo.
        /// </summary>
        public override void OnAgentDeleted(Agent affectedAgent)
        {
            base.OnAgentDeleted(affectedAgent);
            try
            {
                if (affectedAgent == null)
                {
                    return;
                }
                _crew.Remove(affectedAgent);
                _noCrew.Remove(affectedAgent);
                foreach (Howdah h in _howdahs.Values)
                {
                    if (ReferenceEquals(h.Elephant, affectedAgent))
                    {
                        h.Deleted = true;               // not to be asked anything any more
                    }
                    h.EverAboard.Remove(affectedAgent);
                    h.Crew.RemoveAll(b => ReferenceEquals(b.Agent, affectedAgent));
                }
            }
            catch (Exception ex)
            {
                Log.Write("crew: forgetting a deleted agent failed: " + ex.Message);
            }
        }

        /// <summary>An elephant that fled off the map takes its crew along; a dead one does not.</summary>
        public override void OnAgentRemoved(Agent affectedAgent, Agent affectorAgent, AgentState agentState,
                                            KillingBlow blow)
        {
            base.OnAgentRemoved(affectedAgent, affectorAgent, agentState, blow);
            Howdah h;
            if (affectedAgent != null && agentState != AgentState.Killed && agentState != AgentState.Unconscious
                && _howdahs.TryGetValue(affectedAgent, out h))
            {
                h.ElephantGone = true;
            }
        }

        private static bool IsOurElephant(Agent a)
        {
            return a != null && a.IsActive() && a.Monster != null
                   && a.Monster.StringId == ElephantMonsterId;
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
                if (dt > 0f)
                {
                    TickAll();
                }
            }
            catch (Exception ex)
            {
                Log.Write("crew tick failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private void TickAll()
        {
            if (ElephantCombatBehavior.IsFight(Mission))
            {
                if (_crews == null)
                {
                    _crews = LoadCrews();
                }
                // copied out first: spawning adds to Mission.Agents
                _found.Clear();
                foreach (Agent a in Mission.Agents)
                {
                    if (IsOurElephant(a) && !_howdahs.ContainsKey(a) && !_noCrew.Contains(a))
                    {
                        _found.Add(a);
                    }
                }
                foreach (Agent elephant in _found)
                {
                    try
                    {
                        TrySpawnCrew(elephant);
                    }
                    catch (Exception ex)
                    {
                        _noCrew.Add(elephant);                  // do not retry every tick
                        Log.Write("crew spawn failed for " + elephant.Name + ": " + ex.GetType().Name
                                  + ": " + ex.Message);
                    }
                }
            }

            _gone.Clear();
            foreach (KeyValuePair<Agent, Howdah> kv in _howdahs)
            {
                if (kv.Value.Deleted || !IsOurElephant(kv.Value.Elephant) || Captured(kv.Value))
                {
                    _gone.Add(kv.Key);
                    continue;
                }
                try
                {
                    HoldCrew(kv.Value);
                }
                catch (Exception ex)
                {
                    Log.Write("crew hold failed: " + ex.GetType().Name + ": " + ex.Message);
                }
            }
            foreach (Agent key in _gone)
            {
                Howdah h = _howdahs[key];
                _howdahs.Remove(key);
                if (h.Deleted || !IsOurElephant(h.Elephant))
                {
                    Release(h, h.ElephantGone ? "the elephant left the field" : "the elephant is down", false);
                }
                else
                {
                    _noCrew.Add(key);                           // no new crew for the enemy
                    Release(h, "an enemy has the elephant", true);
                }
            }
        }

        private static bool Captured(Howdah h)
        {
            Agent rider = h.Elephant.RiderAgent;
            return rider != null && rider.IsActive() && rider.Team != null && h.Team != null
                   && rider.Team.IsEnemyOf(h.Team);
        }

        // ---------------------------------------------------------------------
        // the crew file

        /// <summary>
        /// ModuleData/howdah_crews.xml, read once per battle. Anything it gets wrong
        /// is logged and skipped, never thrown: a broken file falls back to the
        /// built-in crews, a bad entry just leaves that howdah or that man out.
        /// </summary>
        private static Dictionary<string, List<CrewSpec>> LoadCrews()
        {
            string path = null;
            try
            {
                string bin = System.IO.Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
                string module = System.IO.Path.GetFullPath(System.IO.Path.Combine(bin, "..", ".."));
                path = System.IO.Path.Combine(System.IO.Path.Combine(module, "ModuleData"), CrewFile);
                if (!System.IO.File.Exists(path))
                {
                    Log.Write("howdah crews: " + path + " not found -- using the built-in crews");
                    return BuiltInCrews();
                }

                XmlDocument doc = new XmlDocument();
                doc.Load(path);
                Dictionary<string, List<CrewSpec>> crews = new Dictionary<string, List<CrewSpec>>();
                foreach (XmlNode h in doc.DocumentElement.SelectNodes("Howdah"))
                {
                    string item = Attr(h, "item");
                    if (item.Length == 0)
                    {
                        Log.Write("howdah crews: a <Howdah> without item=\"...\" -- skipped");
                        continue;
                    }
                    List<CrewSpec> crew = new List<CrewSpec>();
                    foreach (XmlNode c in h.SelectNodes("Crewman"))
                    {
                        string troop = Attr(c, "troop");
                        if (troop.Length == 0)
                        {
                            Log.Write("howdah crews: " + item + ": a <Crewman> without troop=\"...\" -- skipped");
                            continue;
                        }
                        List<string> weapons = new List<string>();
                        foreach (XmlNode w in c.SelectNodes("Weapon"))
                        {
                            string id = Attr(w, "id");
                            if (id.Length > 0)
                            {
                                weapons.Add(id);
                            }
                        }
                        if (weapons.Count > 4)
                        {
                            Log.Write("howdah crews: " + item + ": " + troop + " lists " + weapons.Count
                                      + " weapons; a man has 4 slots, the rest are ignored");
                            weapons.RemoveRange(4, weapons.Count - 4);
                        }
                        crew.Add(new CrewSpec(troop, weapons.ToArray()));
                    }
                    if (crew.Count > MaxCrew)
                    {
                        Log.Write("howdah crews: " + item + " lists " + crew.Count + " men; the tower holds "
                                  + MaxCrew + ", the rest are ignored");
                        crew.RemoveRange(MaxCrew, crew.Count - MaxCrew);
                    }
                    if (crew.Count == 0)
                    {
                        Log.Write("howdah crews: " + item + " has no crewmen -- skipped");
                        continue;
                    }
                    if (crews.ContainsKey(item))
                    {
                        Log.Write("howdah crews: " + item + " appears twice; the later one is used");
                    }
                    crews[item] = crew;
                }
                string summary = "";
                foreach (KeyValuePair<string, List<CrewSpec>> kv in crews)
                {
                    List<string> names = new List<string>();
                    foreach (CrewSpec s in kv.Value)
                    {
                        names.Add(s.TroopId + (s.Weapons.Length > 0 ? " (" + s.Weapons.Length + " weapons given)" : ""));
                    }
                    summary += "\n    " + kv.Key + ": " + string.Join(" + ", names.ToArray());
                }
                Log.Write("howdah crews: " + crews.Count + " read from " + CrewFile + summary);
                return crews;
            }
            catch (Exception ex)
            {
                Log.Write("howdah crews: could not read " + (path ?? CrewFile) + " (" + ex.GetType().Name + ": "
                          + ex.Message + ") -- using the built-in crews");
                return BuiltInCrews();
            }
        }

        private static string Attr(XmlNode node, string name)
        {
            XmlAttribute a = node.Attributes != null ? node.Attributes[name] : null;
            return a != null ? a.Value.Trim() : "";
        }

        // ---------------------------------------------------------------------
        // spawning

        private void TrySpawnCrew(Agent elephant)
        {
            Equipment worn = elephant.SpawnEquipment;
            ItemObject harness = worn != null ? worn[EquipmentIndex.HorseHarness].Item : null;
            List<CrewSpec> crew;
            if (harness == null || !_crews.TryGetValue(harness.StringId, out crew))
            {
                _noCrew.Add(elephant);                          // plain howdah, or none
                return;
            }
            Agent rider = elephant.RiderAgent;
            if (rider == null || !rider.IsActive() || rider.Team == null || !rider.Team.IsValid)
            {
                return;                                         // no mahout yet: next tick
            }

            Howdah h = new Howdah();
            h.Elephant = elephant;
            h.Born = Mission.CurrentTime;
            MatrixFrame anchor = Upright(FloorFrame(elephant));
            h.Anchor = GameEntity.CreateEmpty(Mission.Scene, false, true, true);
            h.Anchor.SetGlobalFrame(ref anchor, true);
            MakeDeck(h, anchor);
            h.Floor = MakeBody("floor", anchor, _floorVertices, _floorIndices, FloorFlags,
                               ref _floorVerticesPin, ref _floorIndicesPin);
            h.Walls = MakeBody("walls", anchor, _wallVertices, _wallIndices, WallFlags,
                               ref _wallVerticesPin, ref _wallIndicesPin);
            h.Now = anchor;
            h.Given = anchor;
            h.Team = rider.Team;
            _howdahs[elephant] = h;

            for (int i = 0; i < crew.Count && i < Spots.Length; i++)
            {
                AgentFlag flags;
                Agent a = Spawn(crew[i], Spots[i], rider, anchor, out flags);
                if (a == null)
                {
                    continue;
                }
                Aboard b = new Aboard();
                b.Agent = a;
                b.Flags = flags;
                b.Spot = Spots[i];
                b.Tag = "man " + (i + 1);
                b.GravityWhenAboard = h.Floor != null;      // no solid floor: gravity would drop him
                b.Lifts = 1;
                b.Ammo = TotalAmmo(a);
                h.Crew.Add(b);
                h.EverAboard.Add(a);
                _crew.Add(a);
                a.SetExcludedFromGravity(true, false);
                a.SetForceAttachedEntity(h.Anchor.WeakEntity);
            }
            Log.Write("crew: " + h.Crew.Count + " boarding " + elephant.Name + " (" + harness.StringId
                      + "), rider " + rider.Name + ", floor at "
                      + anchor.origin.x.ToString("0.00") + ", " + anchor.origin.y.ToString("0.00")
                      + ", " + anchor.origin.z.ToString("0.00")
                      + (h.Floor != null ? "; solid floor" : "; NO solid floor (they stay gravity-off and cannot shoot)")
                      + (h.Walls != null ? ", solid walls" : ", NO walls"));
        }

        /// <summary>
        /// A walkable square, the way a War Sails ship carries its deck. Which face
        /// groups the prefab has is probed, not assumed, and so is the scale.
        /// </summary>
        private void MakeDeck(Howdah h, MatrixFrame anchor)
        {
            try
            {
                Scene scene = Mission.Scene;
                h.DeckId = Mission.GetNextDynamicNavMeshIdStart();
                MatrixFrame deck = DeckFrame(anchor);
                h.Deck = GameEntity.CreateEmpty(scene, false, true, true);
                h.Deck.SetGlobalFrame(ref deck, true);
                scene.ImportNavigationMeshPrefab(DeckPrefab, h.DeckId);
                for (int k = 0; k < 10; k++)
                {
                    if (scene.IsAnyFaceWithId(h.DeckId + k))
                    {
                        h.Deck.AttachNavigationMeshFaces(h.DeckId + k, false, false, false, false, true);
                        scene.SetAbilityOfFacesWithId(h.DeckId + k, true);
                        h.DeckGroups.Add(h.DeckId + k);
                    }
                }
                h.Deck.UpdateAttachedNavigationMeshFaces();

                // walkable ground at the centre, inside the edge, and past it
                string probes = "";
                float[,] at = { { 0f, 0f }, { 0.25f, 0f }, { 0f, 0.25f }, { 0.45f, 0f }, { 0f, 0.45f } };
                for (int p = 0; p < at.GetLength(0); p++)
                {
                    Vec3 lp = new Vec3(at[p, 0], at[p, 1], 0f);
                    Vec3 gp = anchor.TransformToParent(ref lp);
                    int group;
                    UIntPtr face = scene.GetNavigationMeshForPosition(ref gp, out group, 0.3f, false);
                    probes += " (" + at[p, 0].ToString("0.00") + "," + at[p, 1].ToString("0.00") + ")="
                              + (face != UIntPtr.Zero && h.DeckGroups.Contains(group) ? "deck" : "none");
                }
                Log.Write("crew deck: prefab " + DeckPrefab + " imported at id " + h.DeckId
                          + ", face groups " + (h.DeckGroups.Count > 0 ? string.Join(",", h.DeckGroups) : "NONE")
                          + ", scaled to +-" + DeckHalfSize.ToString("0.00") + " m; walkable at" + probes);
            }
            catch (Exception ex)
            {
                Log.Write("crew deck failed: " + ex.GetType().Name + ": " + ex.Message);
                h.DeckGroups.Clear();
            }
        }

        /// <summary>
        /// A solid, agent-only body made of quads, on its own entity, built the way
        /// War Sails builds its plank bridge's. Null if the engine refused it.
        /// </summary>
        private GameEntity MakeBody(string what, MatrixFrame anchor, Vec3[] vertices, int[] indices,
                                    BodyFlags flags, ref GCHandle vertexPin, ref GCHandle indexPin)
        {
            try
            {
                if (!vertexPin.IsAllocated)
                {
                    vertexPin = GCHandle.Alloc(vertices, GCHandleType.Pinned);
                    indexPin = GCHandle.Alloc(indices, GCHandleType.Pinned);
                }
                UIntPtr v = (UIntPtr)(ulong)(long)vertexPin.AddrOfPinnedObject();
                UIntPtr i = (UIntPtr)(ulong)(long)indexPin.AddrOfPinnedObject();
                PhysicsMaterial material = PhysicsMaterial.GetFromName(BodyMaterial);

                GameEntity body = GameEntity.CreateEmpty(Mission.Scene, false, true, true);
                body.SetGlobalFrame(ref anchor, true);
                body.ReplacePhysicsBodyWithQuadPhysicsBody(v, vertices.Length, material, flags, i, indices.Length);
                BodyFlags got = body.PhysicsDescBodyFlag;
                if ((got & BodyFlags.Disabled) != 0)
                {
                    body.SetBodyFlags(got & ~BodyFlags.Disabled);       // as War Sails does
                }
                body.SetPhysicsState(true, false);
                Log.Write("crew " + what + ": solid agent-only body, " + (indices.Length / 6) + " quad(s), body flags 0x"
                          + ((uint)body.PhysicsDescBodyFlag).ToString("X") + " (asked 0x"
                          + ((uint)flags).ToString("X") + ")");
                return body;
            }
            catch (Exception ex)
            {
                Log.Write("crew " + what + " failed: " + ex.GetType().Name + ": " + ex.Message);
                return null;
            }
        }

        /// <summary>
        /// The deck entity's frame: the prefab's quad scaled down to DeckHalfSize
        /// each way and centred under the floor, flush with it.
        /// </summary>
        private static MatrixFrame DeckFrame(MatrixFrame anchor)
        {
            float sx = 2f * DeckHalfSize / DeckPrefabWidth;
            float sy = 2f * DeckHalfSize / DeckPrefabLength;
            MatrixFrame deck = anchor;
            deck.rotation.s = anchor.rotation.s * sx;
            deck.rotation.f = anchor.rotation.f * sy;
            Vec3 back = new Vec3(-DeckPrefabCentre.x * sx, -DeckPrefabCentre.y * sy, -DeckPrefabCentre.z);
            deck.origin = anchor.TransformToParent(ref back);
            return deck;
        }

        private Agent Spawn(CrewSpec c, Vec2 spotXY, Agent rider, MatrixFrame anchor, out AgentFlag flags)
        {
            flags = default(AgentFlag);
            BasicCharacterObject troop = MBObjectManager.Instance.GetObject<BasicCharacterObject>(c.TroopId);
            if (troop == null)
            {
                Log.Write("crew: troop " + c.TroopId + " NOT FOUND -- is it in howdah_troops.xml (or another"
                          + " loaded troop file), spelled the same? That man is left out.");
                return null;
            }
            if (troop.IsHero)
            {
                Log.Write("crew: " + c.TroopId + " is a HERO; heroes are never crew (a second copy of a lord"
                          + " breaks the campaign). That man is left out.");
                return null;
            }

            // his own battle gear, weapons and all, unless the crew file gives weapons
            Equipment own = troop.RandomBattleEquipment ?? troop.Equipment;
            Equipment eq = own != null ? new Equipment(own) : new Equipment();
            if (c.Weapons.Length > 0)
            {
                for (int i = 0; i < 4; i++)
                {
                    EquipmentIndex slot = (EquipmentIndex)((int)EquipmentIndex.Weapon0 + i);
                    ItemObject item = null;
                    if (i < c.Weapons.Length)
                    {
                        item = MBObjectManager.Instance.GetObject<ItemObject>(c.Weapons[i]);
                        if (item == null)
                        {
                            Log.Write("crew: weapon " + c.Weapons[i] + " for " + c.TroopId + " NOT FOUND -- slot left empty");
                        }
                    }
                    eq[slot] = item != null ? new EquipmentElement(item) : default(EquipmentElement);
                }
            }
            bool armed = false;
            for (int i = 0; i < 4; i++)
            {
                armed |= !eq[(EquipmentIndex)((int)EquipmentIndex.Weapon0 + i)].IsEmpty;
            }
            if (!armed)
            {
                Log.Write("crew: " + c.TroopId + " has NO weapons (none in his troop, none given) -- he will"
                          + " stand in the howdah unarmed");
            }
            eq[EquipmentIndex.Horse] = default(EquipmentElement);
            eq[EquipmentIndex.HorseHarness] = default(EquipmentElement);

            Team team = rider.Team;
            Vec3 spot = new Vec3(spotXY.x, spotXY.y, FeetAboveFloor);
            Vec3 pos = anchor.TransformToParent(ref spot);
            Vec2 dir = anchor.rotation.f.AsVec2.Normalized();
            AgentBuildData data = new AgentBuildData(new CrewAgentOrigin(troop, rider.Origin))
                .Team(team)
                .Equipment(eq)
                .NoHorses(true)
                .InitialPosition(ref pos)
                .InitialDirection(ref dir)
                .Controller(AgentControllerType.AI)
                .ClothingColor1(team.Color)
                .ClothingColor2(team.Color2);
            if (rider.Origin != null && rider.Origin.Banner != null)
            {
                data = data.Banner(rider.Origin.Banner);
            }
            Agent a = Mission.SpawnAgent(data, false);
            if (a == null)
            {
                return null;
            }
            // no climbing onto horses from up there, and nowhere to run: until he is off (SetFree)
            flags = a.GetAgentFlags();
            a.SetAgentFlags(flags & ~(AgentFlag.CanRide | AgentFlag.CanRetreat));
            a.SetFiringOrder(FiringOrder.RangedWeaponUsageOrderEnum.FireAtWill);
            a.SetWatchState(Agent.WatchState.Alarmed);
            ShootFirst(a);
            if (a.HumanAIComponent != null)
            {
                a.HumanAIComponent.ForceDisablePickUpForAgent();    // no walking off after a javelin on the ground
            }
            return a;
        }

        // ---------------------------------------------------------------------
        // every tick

        private void HoldCrew(Howdah h)
        {
            MatrixFrame current = Upright(FloorFrame(h.Elephant));
            MatrixFrame given = h.Given;                        // what the men were pinned to since
            Vec3 step = h.Moved ? current.origin - h.Now.origin : Vec3.Zero;
            float length = step.Length;
            if (length > 2f)
            {
                step = Vec3.Zero;                               // moved by a script, not by walking
            }
            else if (length > MaxLead)
            {
                step *= MaxLead / length;
            }
            h.Now = current;
            h.Moved = true;
            MatrixFrame anchor = current;
            anchor.origin += step;                              // a step ahead: see the class comment
            h.Given = anchor;
            h.Anchor.SetGlobalFrame(ref anchor, false);
            if (h.Deck != null && h.DeckGroups.Count > 0)
            {
                MatrixFrame deck = DeckFrame(anchor);
                h.Deck.SetGlobalFrame(ref deck, false);
                h.Deck.UpdateAttachedNavigationMeshFaces();     // as ships do after a scripted move
            }
            if (h.Floor != null)
            {
                h.Floor.SetGlobalFrame(ref anchor, false);
            }
            if (h.Walls != null)
            {
                h.Walls.SetGlobalFrame(ref anchor, false);
            }
            float floorZ = anchor.origin.z + FeetAboveFloor;
            float now = Mission.CurrentTime;
            bool anyLifting = false;
            if (now >= h.NextThink)
            {
                h.NextThink = now + ThinkEvery;
                Think(h);
            }
            bool leaving = h.Elephant.IsFadingOut();

            for (int i = h.Crew.Count - 1; i >= 0; i--)
            {
                Aboard b = h.Crew[i];
                Agent a = b.Agent;
                if (a == null || !a.IsActive())
                {
                    _crew.Remove(a);                            // dead: the corpse falls
                    h.Crew.RemoveAt(i);
                    continue;
                }
                if (leaving && !b.Fading)
                {
                    b.Fading = true;
                    a.StartFadingOut();                         // off the map with his elephant
                }
                // against the floor he was given and the one there is now: whichever he is on
                Vec3 pos = a.Position;
                Vec3 local = given.TransformToLocal(ref pos);
                float up = pos.z - given.origin.z - FeetAboveFloor;
                Vec3 other = current.TransformToLocal(ref pos);
                if (Reach(other) < Reach(local))
                {
                    local = other;
                    up = pos.z - current.origin.z - FeetAboveFloor;
                }

                if (b.Lifted && (up < -FallenHeight || up > FallenHeight
                                 || local.AsVec2.Length > FallenDistance))
                {
                    // really fallen: lift him again, as often as it takes
                    b.Lifted = false;
                    b.Lifts++;
                    b.Falls++;
                    if (b.GravityOn)
                    {
                        b.GravityOn = false;
                        a.SetExcludedFromGravity(true, false);
                    }
                    Note(b.Tag + " " + a.Name + " FELL (" + local.AsVec2.Length.ToString("0.00")
                         + " m across, " + up.ToString("0.00") + " m up, mode " + (int)a.MovementMode
                         + ") -- lifting again, walls off meanwhile (" + b.Lifts + " lifts)");
                }

                if (!b.Lifted)
                {
                    anyLifting = true;
                    // the boarding net's whole recipe, every tick, until he is up
                    Vec3 spot = new Vec3(b.Spot.x, b.Spot.y, FeetAboveFloor);
                    Vec3 target = anchor.TransformToParent(ref spot);
                    Vec2 targetXY = target.AsVec2;
                    Vec3 facing = anchor.rotation.f;
                    Vec3 upward = anchor.rotation.u;
                    a.SetTargetZ(floorZ);
                    a.SetTargetPositionAndDirection(ref targetXY, ref facing);
                    a.SetTargetUp(ref upward);
                    if (Math.Abs(up) < AboardTolerance && local.AsVec2.Length < AboardRadius)
                    {
                        b.Lifted = true;
                        a.ClearTargetFrame();                   // free to move, turn and aim
                        if (b.GravityWhenAboard)
                        {
                            a.SetExcludedFromGravity(false, false);     // stands on the solid floor
                            b.GravityOn = true;
                        }
                        else
                        {
                            a.SetTargetZ(floorZ);
                        }
                        Note(b.Tag + " " + a.Name + " aboard after " + (now - h.Born).ToString("0.0")
                             + " s (lift " + b.Lifts + ", gravity " + (b.GravityOn ? "ON" : "off") + ")");
                    }
                    continue;
                }

                // aboard: NOTHING steers him. SetTargetPosition on a man on a moving
                // floor makes him walk instead of ride (test 5). The deck's edge and
                // the solid walls keep him in; the solid floor reaches past them.
                float reach = Reach(local);
                if (reach > b.MaxReach)
                {
                    b.MaxReach = reach;
                }
                if (reach > EscapedReach && now - b.LastPutBack >= PutBackCooldown)
                {
                    // at or through a wall (test 7: hard braking downhill pushed a man
                    // out sideways): set him down just inside, on the solid floor
                    Vec3 inside = new Vec3(Clamp(local.x, PutBackReach), Clamp(local.y, PutBackReach),
                                           FeetAboveFloor);
                    Vec3 at = anchor.TransformToParent(ref inside);
                    a.TeleportToPosition(at);
                    a.SetForceAttachedEntity(h.Anchor.WeakEntity);
                    b.LastPutBack = now;
                    b.PutBacks++;
                    Note(b.Tag + " " + a.Name + " through the wall at " + local.x.ToString("0.00") + ", "
                         + local.y.ToString("0.00") + " (" + up.ToString("0.00") + " m up) -- PUT BACK inside ("
                         + b.PutBacks + ")");
                }
                if (!b.GravityOn)
                {
                    a.SetTargetZ(floorZ);                       // only without a solid floor
                }
                TrackThrow(h, b, anchor);
                FindAmmo(b, now);
            }

            // the walls must never stand between a lifted man and the floor (test 7)
            if (h.Walls != null && anyLifting == h.WallsSolid)
            {
                h.WallsSolid = !anyLifting;
                h.Walls.SetPhysicsState(h.WallsSolid, false);
                Note("walls " + (h.WallsSolid ? "SOLID again, everyone aboard" : "OFF while a man is lifted"));
            }
            Report(h, anchor, floorZ);
        }

        private static float Reach(Vec3 local)
        {
            return Math.Max(Math.Abs(local.x), Math.Abs(local.y));
        }

        // ---------------------------------------------------------------------
        // twice a second: orders, fleeing, morale

        private void Think(Howdah h)
        {
            FiringOrder.RangedWeaponUsageOrderEnum firing = FiringOrder.RangedWeaponUsageOrderEnum.FireAtWill;
            Formation orders = OrderSource(h);
            if (orders != null)
            {
                firing = orders.FiringOrder.OrderEnum;
            }
            bool fleeing = IsFleeing(h);
            if (firing != h.Firing)
            {
                Note("order: " + firing);
            }
            if (fleeing != h.Fleeing)
            {
                Note(fleeing ? "their side is fleeing: they count as fleeing too" : "no longer fleeing");
            }
            foreach (Aboard b in h.Crew)
            {
                Agent a = b.Agent;
                if (a == null || !a.IsActive())
                {
                    continue;
                }
                if (firing != h.Firing)
                {
                    a.SetFiringOrder(firing);
                }
                if (a.IsRunningAway != fleeing)
                {
                    SetRunningAway(a, fleeing);
                }
                if (a.GetMorale() < MoraleAboard)
                {
                    a.SetMorale(MoraleAboard);
                }
            }
            h.Firing = firing;
            h.Fleeing = fleeing;
        }

        /// <summary>
        /// Whose hold fire order they follow: the formation of the man steering the elephant. The
        /// player's own formation is any he happens to stand in, so for his elephant the elephants'
        /// formation comes first, if there is one.
        /// </summary>
        private static Formation OrderSource(Howdah h)
        {
            Agent rider = h.Elephant.RiderAgent;
            Formation own = rider != null && rider.IsActive() ? rider.Formation : null;
            if (own != null && !rider.IsMainAgent)
            {
                return own;
            }
            Formation elephants = h.Team != null ? h.Team.GetFormation(ElephantFormationBehavior.ElephantClass) : null;
            return elephants != null && elephants.CountOfUnits > 0 ? elephants : own;
        }

        private bool IsFleeing(Howdah h)
        {
            Agent rider = h.Elephant.RiderAgent;
            if (rider != null && rider.IsActive())
            {
                return rider.IsRunningAway;
            }
            if (h.Team == null)
            {
                return false;
            }
            foreach (Agent a in Mission.Agents)
            {
                if (a.IsHuman && a.IsActive() && a.Team != null && !a.IsRunningAway && !_crew.Contains(a)
                    && (ReferenceEquals(a.Team, h.Team) || a.Team.IsFriendOf(h.Team)))
                {
                    return false;
                }
            }
            return true;                                        // everybody else has run, or is dead
        }

        private static Action<Agent, bool> _setRunningAway;
        private static bool _setRunningAwayResolved;

        /// <summary>
        /// Agent.IsRunningAway has no public setter; this is the method the engine itself calls when an
        /// agent starts or stops running.
        /// </summary>
        private static void SetRunningAway(Agent a, bool running)
        {
            if (!_setRunningAwayResolved)
            {
                _setRunningAwayResolved = true;
                MethodInfo m = typeof(Agent).GetMethod("SetAgentAIPerformingRetreatBehavior",
                    BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public, null,
                    new[] { typeof(bool) }, null);
                if (m != null)
                {
                    _setRunningAway = (Action<Agent, bool>)Delegate.CreateDelegate(typeof(Action<Agent, bool>), m);
                }
                else
                {
                    Log.Write("crew: SetAgentAIPerformingRetreatBehavior NOT FOUND (game update?) - crews"
                              + " cannot flee with their side");
                }
            }
            if (_setRunningAway != null)
            {
                _setRunningAway(a, running);
            }
        }

        /// <summary>
        /// Shooting rated above everything at any distance; hand to hand only for someone right there.
        /// The numbers are weights at 0 m, at the first distance and at the second.
        /// </summary>
        private static void ShootFirst(Agent a)
        {
            a.SetAIBehaviorValues(HumanAIComponent.AISimpleBehaviorKind.Melee, 2f, 3f, 0.5f, 20f, 0.1f);
            a.SetAIBehaviorValues(HumanAIComponent.AISimpleBehaviorKind.Ranged, 8f, 7f, 8f, 20f, 8f);
        }

        /// <summary>
        /// Before he throws or shoots his very last one: the game takes an empty javelin stack away,
        /// and an archer without arrows draws his sword.
        /// </summary>
        private void FindAmmo(Aboard b, float now)
        {
            if (b.Ammo >= LowAmmo || b.Ammo < 0)
            {
                b.NextAmmo = 0f;
                return;
            }
            EquipmentIndex slot = EquipmentIndex.None;
            for (int i = 0; i < 4; i++)
            {
                EquipmentIndex s = (EquipmentIndex)((int)EquipmentIndex.Weapon0 + i);
                MissionWeapon w = b.Agent.Equipment[s];
                if (!w.IsEmpty && w.IsAnyConsumable() && w.Amount < w.ModifiedMaxAmount
                    && (slot == EquipmentIndex.None || w.Amount > b.Agent.Equipment[slot].Amount))
                {
                    slot = s;
                }
            }
            if (slot == EquipmentIndex.None)
            {
                return;
            }
            MissionWeapon stack = b.Agent.Equipment[slot];
            if (b.NextAmmo <= 0f)
            {
                b.NextAmmo = now + (stack.IsAnyAmmo() ? ArrowEvery : JavelinEvery);
                return;
            }
            if (now < b.NextAmmo)
            {
                return;
            }
            b.NextAmmo = 0f;
            b.Agent.SetWeaponAmountInSlot(slot, (short)(stack.Amount + 1), true);
            b.Ammo = TotalAmmo(b.Agent);
            if (b.AmmoFound++ == 0)
            {
                Note(b.Tag + " " + b.Agent.Name + " is low on ammunition and finds some now and then");
            }
        }

        /// <summary>
        /// Did this missile cross the tower's wood before it hit him? Followed backwards from the hit
        /// to the plane of the wall it came in by: below the rim there, the wood has it. Over the rim,
        /// it hits, so a man is safe to the waist from far off and entirely from right below.
        /// </summary>
        internal static bool Covers(Agent shooter, Agent man, Vec3 hit, Vec3 velocity)
        {
            ElephantCrewBehavior c = Current;
            if (c == null || man == null || !c._crew.Contains(man))
            {
                return false;
            }
            foreach (Howdah h in c._howdahs.Values)
            {
                Aboard b = h.Crew.Find(x => ReferenceEquals(x.Agent, man));
                if (b == null)
                {
                    continue;
                }
                if (!b.Lifted || h.Crew.Exists(x => ReferenceEquals(x.Agent, shooter)))
                {
                    return false;
                }
                Vec3 p = h.Given.TransformToLocal(ref hit);
                Vec3 tip = hit + velocity;
                Vec3 v = h.Given.TransformToLocal(ref tip) - p;
                float back = float.MaxValue;                    // seconds since it was at the wall
                if (Math.Abs(v.x) > 0.01f)
                {
                    back = Math.Max(0f, (p.x * Math.Sign(v.x) + WoodHalfSize) / Math.Abs(v.x));
                }
                if (Math.Abs(v.y) > 0.01f)
                {
                    back = Math.Min(back, Math.Max(0f, (p.y * Math.Sign(v.y) + WoodHalfSize) / Math.Abs(v.y)));
                }
                if (back == float.MaxValue)
                {
                    return v.z > 0f;                            // straight up through the floor, or down
                }
                float height = p.z - v.z * back;
                if (height >= RimHeight)
                {
                    return false;
                }
                h.Blocked++;
                c.Note("the howdah's wood stopped a missile for " + man.Name + " (hit at "
                       + p.z.ToString("0.00") + " m, crossed the wall at " + height.ToString("0.00") + " m)");
                return true;
            }
            return false;
        }

        private static float Clamp(float v, float limit)
        {
            return Math.Max(-limit, Math.Min(limit, v));
        }

        private static int TotalAmmo(Agent a)
        {
            int n = 0;
            for (int i = 0; i < 4; i++)
            {
                MissionWeapon w = a.Equipment[(EquipmentIndex)((int)EquipmentIndex.Weapon0 + i)];
                if (!w.IsEmpty && w.IsAnyConsumable())          // a shield's Amount is its hit points
                {
                    n += w.Amount;
                }
            }
            return n;
        }

        /// <summary>
        /// Every change of a man's attack stage (channel 1), and every throw or
        /// shot (ammo going down). A windup that ends without a release is an abort,
        /// logged with his state, his movement-mode bits and where his target was.
        /// </summary>
        private void TrackThrow(Howdah h, Aboard b, MatrixFrame anchor)
        {
            Agent a = b.Agent;
            int ammo = TotalAmmo(a);
            if (b.Ammo >= 0 && ammo < b.Ammo)
            {
                b.Throws += b.Ammo - ammo;
            }
            b.Ammo = ammo;

            Agent.ActionStage stage = a.GetCurrentActionStage(1);
            if (stage == b.Stage)
            {
                return;
            }
            bool wasWindup = b.Stage == Agent.ActionStage.AttackReady
                             || b.Stage == Agent.ActionStage.AttackQuickReady;
            string what;
            if (stage == Agent.ActionStage.AttackRelease)
            {
                what = "RELEASE";
            }
            else if (stage == Agent.ActionStage.AttackReady || stage == Agent.ActionStage.AttackQuickReady)
            {
                what = "windup";
            }
            else if (wasWindup)
            {
                what = "ABORTED (to " + stage + ")";
                b.Aborts++;
            }
            else
            {
                what = stage.ToString();
            }
            b.Stage = stage;
            if (_stageNotes++ >= 150)
            {
                return;
            }
            Vec3 pos = a.Position;
            Vec3 local = anchor.TransformToLocal(ref pos);
            Log.Write("crew throw: " + b.Tag + " " + what + "  ammo " + ammo + ", thrown " + b.Throws
                      + ", aborts " + b.Aborts + "  | gravity " + (b.GravityOn ? "ON" : "off")
                      + ", mode " + (int)a.MovementMode + ", at " + local.x.ToString("0.00") + ", "
                      + local.y.ToString("0.00") + TargetInfo(h, a, anchor));
        }

        private static string TargetInfo(Howdah h, Agent a, MatrixFrame anchor)
        {
            Agent t = a.GetTargetAgent();
            if (t == null)
            {
                return "  | no target";
            }
            Vec2 fwd = anchor.rotation.f.AsVec2.Normalized();
            Vec2 to = (t.Position - a.Position).AsVec2;
            float dist = to.Length;
            float bearing = Bearing(fwd, to);
            string s = "  | target " + t.Name + " " + dist.ToString("0") + " m, bearing "
                       + bearing.ToString("0") + " deg, " + (t.Position.z - a.Position.z).ToString("0.0") + " m below/above";
            Agent rider = h.Elephant.RiderAgent;
            if (rider != null && dist > 0.1f)
            {
                Vec2 toRider = (rider.Position - a.Position).AsVec2;
                float off = Math.Abs(Bearing(to, toRider));
                if (off < 25f && toRider.Length < dist)
                {
                    s += ", RIDER IN LINE (" + off.ToString("0") + " deg off)";
                }
            }
            return s;
        }

        /// <summary>Signed angle from a to b, degrees, positive to the left.</summary>
        private static float Bearing(Vec2 a, Vec2 b)
        {
            double cross = a.x * b.y - a.y * b.x;
            double dot = a.x * b.x + a.y * b.y;
            return (float)(Math.Atan2(cross, dot) * 180.0 / Math.PI);
        }

        private void Note(string text)
        {
            if (_notes++ < 80)
            {
                Log.Write("crew: " + text);
            }
        }

        /// <summary>
        /// Per man: aboard or being lifted, gravity, movement-mode bits (1 = on
        /// land and able to shoot, 8 = no physics, the falling pose), where he is
        /// against the floor, the furthest his centre has got from it (the walls are
        /// at 0.68; past 0.31 he is touching one), the navmesh face group he stands
        /// on, and his shots, aborts, put-backs and falls so far. Every 2 s for the
        /// first 30 s, then every 10 s.
        /// </summary>
        private void Report(Howdah h, MatrixFrame anchor, float floorZ)
        {
            float now = Mission.CurrentTime;
            if (now < h.NextReport || _reports >= 150)
            {
                return;
            }
            h.NextReport = now + (now - h.Born < 30f ? 2f : 10f);
            _reports++;
            string line = "crew report " + (now - h.Born).ToString("0") + " s, elephant at "
                          + h.Elephant.Velocity.AsVec2.Length.ToString("0.0") + " m/s, walls "
                          + (h.WallsSolid ? "solid" : "OFF") + ", floor "
                          + ((anchor.origin - h.Now.origin).Length * 100f).ToString("0") + " cm ahead, wood stopped "
                          + h.Blocked + (h.Fleeing ? ", FLEEING" : "") + ":";
            foreach (Aboard b in h.Crew)
            {
                Agent a = b.Agent;
                Vec3 pos = a.Position;
                Vec3 local = anchor.TransformToLocal(ref pos);
                int face = a.GetCurrentNavigationFaceId();
                line += "  [" + b.Tag + (b.Lifted ? " aboard" : " LIFTING")
                        + " gravity " + (b.GravityOn ? "ON" : "off") + " mode " + (int)a.MovementMode
                        + " x " + local.x.ToString("0.00") + " y " + local.y.ToString("0.00")
                        + " up " + (pos.z - floorZ).ToString("0.00")
                        + " furthest " + b.MaxReach.ToString("0.00")
                        + " face " + face + (h.DeckGroups.Contains(face) ? "(DECK)" : "")
                        + " ammo " + b.Ammo + " shot " + b.Throws + " aborts " + b.Aborts
                        + " put back " + b.PutBacks + " falls " + b.Falls + "]";
            }
            Log.Write(line);
        }

        /// <summary>
        /// The elephant is crashing under them (ElephantCombatBehavior.Stab.cs): everyone aboard is let go
        /// where he stands, and the caller throws him. No new crew for this one.
        /// </summary>
        internal static List<Agent> ThrowOff(Agent elephant)
        {
            List<Agent> men = new List<Agent>();
            ElephantCrewBehavior c = Current;
            Howdah h;
            if (c == null || !c._howdahs.TryGetValue(elephant, out h))
            {
                return men;
            }
            foreach (Aboard b in h.Crew)
            {
                if (b.Agent != null && b.Agent.IsActive())
                {
                    men.Add(b.Agent);
                }
            }
            c._howdahs.Remove(elephant);
            c._noCrew.Add(elephant);
            c.Release(h, "thrown off the crashing elephant", false);
            return men;
        }

        private void Release(Howdah h, string why, bool stepOff)
        {
            Dictionary<Agent, AgentFlag> flags = new Dictionary<Agent, AgentFlag>();
            foreach (Aboard b in h.Crew)
            {
                if (b.Agent != null)
                {
                    flags[b.Agent] = b.Flags;
                }
            }
            // EVERYONE ever aboard is detached, CORPSES INCLUDED, before anything is destroyed
            // (2026-10-14). This loop used to walk h.Crew and skip agents that were not active,
            // which missed the dead twice over: a man killed aboard is dropped from h.Crew the
            // tick after he dies, and would have been skipped anyway. His corpse kept the engine
            // handle that SetForceAttachedEntity put on the anchor, and the anchor was then
            // destroyed under it.
            int detached = 0;
            foreach (Agent a in h.EverAboard.ToArray())
            {
                _crew.Remove(a);
                if (Unpin(a, "released: " + why))
                {
                    detached++;
                }
            }
            h.Crew.Clear();
            int side = -1;
            foreach (KeyValuePair<Agent, AgentFlag> kv in flags)
            {
                try
                {
                    SetFree(h, kv.Key, kv.Value, stepOff, side);
                }
                catch (Exception ex)
                {
                    Log.Write("crew: setting " + kv.Key.Name + " free failed: " + ex.GetType().Name + ": " + ex.Message);
                }
                side = 1;
            }
            // THE ENTITIES ARE DESTROYED AGAIN, as they were before 2026-10-13, now that nothing
            // is left attached to them by the loop above.
            //
            // They were parked instead (physics off, left for the scene) to cure the use-after-free
            // described above, and that worked, but a tester then reported a NEW crash: an
            // AccessViolation inside the engine's native FinalizeMission, the scene teardown at the
            // end of a battle (BUTR 7FJ4DD). It was the first teardown crash ever reported and it
            // appeared in the first build that kept these entities alive, which took the number
            // surviving to teardown from "only a living elephant's howdah" to every howdah built in
            // the battle. The user had asked about exactly that risk before we tried it.
            // So: destroy them here, where it was stable for weeks, and fix the dangling handle at
            // the source instead, by detaching every crewman, dead or alive, first.
            try
            {
                if (h.Walls != null)
                {
                    h.Walls.Remove(79);
                }
                if (h.Floor != null)
                {
                    h.Floor.Remove(79);
                }
                if (h.Deck != null)
                {
                    foreach (int g in h.DeckGroups)
                    {
                        Mission.Scene.SetAbilityOfFacesWithId(g, false);
                    }
                    h.Deck.DetachAllAttachedNavigationMeshFaces();
                    h.Deck.Remove(79);
                }
                if (h.Anchor != null)
                {
                    h.Anchor.Remove(79);
                }
            }
            catch (Exception ex)
            {
                Log.Write("anchor/deck/floor/walls removal failed: " + ex.Message);
            }
            Log.Write("crew released: " + why + " (" + h.EverAboard.Count + " ever aboard, "
                      + detached + " detached before the entities were removed)");
        }

        /// <summary>From here on he is a soldier like any other, or gone with his elephant.</summary>
        private void SetFree(Howdah h, Agent a, AgentFlag flags, bool stepOff, int side)
        {
            if (!a.IsActive())
            {
                return;
            }
            if (h.ElephantGone)
            {
                if (!a.IsFadingOut())
                {
                    a.StartFadingOut();
                }
                return;
            }
            a.SetAgentFlags(flags);                             // he may flee, and ride, again
            if (a.IsRunningAway)
            {
                SetRunningAway(a, false);                       // from now on the game decides
            }
            if (stepOff)
            {
                MatrixFrame e = h.Elephant.Frame;
                Vec3 beside = new Vec3(side * 2.8f, -0.6f, 0.5f);
                a.TeleportToPosition(e.TransformToParent(ref beside));
            }
            a.SetFiringOrder(FiringOrder.RangedWeaponUsageOrderEnum.FireAtWill);
            a.SetBehaviorValueSet(HumanAIComponent.BehaviorValueSet.Default);
            Formation to = FormationFor(a);
            if (to != null)
            {
                a.Formation = to;                               // which also gives him its orders
            }
            Note(a.Name + " is on foot" + (to != null ? ", joins formation " + (to.Index + 1) : ", no formation to join"));
        }

        /// <summary>The formation for his kind of troop, or else the nearest one there is, but not the elephants'.</summary>
        private Formation FormationFor(Agent a)
        {
            if (a.Team == null || a.Character == null)
            {
                return null;
            }
            Formation kind = a.Team.GetFormation(Mission.GetAgentTroopClass(a.Team.Side, a.Character));
            if (kind != null && kind.CountOfUnits > 0)
            {
                return kind;
            }
            Formation nearest = null;
            float best = float.MaxValue;
            foreach (Formation f in a.Team.FormationsIncludingEmpty)
            {
                if (f.CountOfUnits == 0 || f.Index == (int)ElephantFormationBehavior.ElephantClass)
                {
                    continue;
                }
                float d = f.CurrentPosition.DistanceSquared(a.Position.AsVec2);
                if (d < best)
                {
                    best = d;
                    nearest = f;
                }
            }
            return nearest;
        }

        /// <summary>
        /// Takes a man off the howdah on the engine's side: the force-attachment to the anchor
        /// cleared and his gravity back. Safe on a corpse, and that is the point of it: the handle
        /// SetForceAttachedEntity leaves inside the engine's agent state must be gone before the
        /// anchor is destroyed, and a dead crewman is never otherwise detached.
        /// </summary>
        /// <returns>true when there was an agent to detach.</returns>
        internal static bool Unpin(Agent a, string why)
        {
            if (a == null)
            {
                return false;
            }
            try
            {
                a.SetForceAttachedEntity(WeakGameEntity.Invalid);
                a.SetExcludedFromGravity(false, true);
                if (a.IsActive())
                {
                    a.ClearTargetFrame();
                }
                return true;
            }
            catch (Exception ex)
            {
                Log.Write("detaching " + a.Name + " (" + why + ") failed: " + ex.Message);
                return false;
            }
        }

        /// <summary>
        /// From ElephantCrewDeathPatch, before the engine is told an agent died: a crewman must
        /// not die glued to the anchor and weightless. See that class.
        /// </summary>
        internal static void OnCrewmanDying(Agent a)
        {
            ElephantCrewBehavior c = Current;
            if (c == null || a == null || !c._crew.Contains(a))
            {
                return;
            }
            c._crew.Remove(a);                  // his corpse is no longer crew
            bool detached = Unpin(a, "dying");
            if (detached && c._notes++ < 80)    // the same cap as Note
            {
                Log.Write("crew: " + a.Name + " is dying; detached from the howdah first");
            }
        }

        // ---------------------------------------------------------------------
        // frames

        private static sbyte _spine = -2;

        private static sbyte SpineIndex()
        {
            if (_spine == -2)
            {
                sbyte i = -1;
                try
                {
                    i = Skeleton.GetBoneIndexFromName(SkeletonName, SpineBoneName);
                }
                catch (Exception ex)
                {
                    Log.Write("crew: bone lookup threw: " + ex.Message);
                }
                if (i < 0)
                {
                    Log.Write("crew: " + SpineBoneName + " not found by name, using index "
                              + SpineBoneFallback);
                    i = SpineBoneFallback;
                }
                else
                {
                    Log.Write("crew: " + SpineBoneName + " is bone " + i);
                }
                _spine = i;
            }
            return _spine;
        }

        /// <summary>The howdah floor, in the world, this tick.</summary>
        private static MatrixFrame FloorFrame(Agent elephant)
        {
            MatrixFrame bone = elephant.GetBoneEntitialFrame(SpineIndex(), false);
            MatrixFrame onSpine = FloorOnSpine();
            MatrixFrame inEntity = bone.TransformToParent(ref onSpine);
            MatrixFrame world = elephant.Frame;
            return world.TransformToParent(ref inEntity);
        }

        /// <summary>
        /// The floor's position and heading, stood upright. People stand up
        /// straight whatever the elephant's back does; when the tower leans far, at its low side.
        /// </summary>
        private static MatrixFrame Upright(MatrixFrame floor)
        {
            Vec3 up = new Vec3(0f, 0f, 1f);
            Vec3 f = floor.rotation.f;
            f.z = 0f;
            if (f.LengthSquared < 1e-6f)
            {
                f = new Vec3(0f, 1f, 0f);
            }
            f.Normalize();
            MatrixFrame m = MatrixFrame.Identity;
            m.rotation.f = f;
            m.rotation.u = up;
            m.rotation.s = Vec3.CrossProduct(f, up);
            m.origin = floor.origin;
            Vec3 axis = floor.rotation.u;
            axis.Normalize();
            float lean = (float)(Math.Acos(Math.Max(-1f, Math.Min(1f, axis.z))) * 180.0 / Math.PI);
            if (lean > LeanStart)
            {
                Vec3 down = axis * axis.z - up;                 // straight down, along the floor
                down.Normalize();
                m.origin += down * (LowSide * Math.Min(1f, (lean - LeanStart) / (LeanFull - LeanStart)));
            }
            return m;
        }
    }

    /// <summary>
    /// Where a crewman comes from, as far as the battle is concerned: the rider's
    /// party, so every observer and the scoreboard see a real one, and nothing
    /// else -- every hook that would record a casualty, a wound, a rout or XP
    /// does nothing. The native BasicBattleAgentOrigin is the same idea but has no
    /// party, and BattleObserverMissionLogic passes an agent's party to the
    /// scoreboard without checking it.
    /// </summary>
    internal sealed class CrewAgentOrigin : IAgentOriginBase
    {
        private readonly BasicCharacterObject _troop;
        private readonly IAgentOriginBase _rider;
        private readonly bool _thrown, _spear, _shield, _heavy;
        private readonly int _seed;
        private Banner _banner;

        public CrewAgentOrigin(BasicCharacterObject troop, IAgentOriginBase rider)
        {
            _troop = troop;
            _rider = rider;
            _banner = rider != null ? rider.Banner : null;
            _seed = MBRandom.RandomInt(int.MaxValue);
            AgentOriginUtilities.GetDefaultTroopTraits(troop, out _thrown, out _spear, out _shield, out _heavy);
        }

        // not the player's to command: aboard they are in no formation, and only copy its hold fire order
        bool IAgentOriginBase.IsUnderPlayersCommand { get { return false; } }
        bool IAgentOriginBase.IsInSameArmyAsPlayer { get { return _rider != null && _rider.IsInSameArmyAsPlayer; } }
        uint IAgentOriginBase.FactionColor { get { return _rider != null ? _rider.FactionColor : 0u; } }
        uint IAgentOriginBase.FactionColor2 { get { return _rider != null ? _rider.FactionColor2 : 0u; } }
        IBattleCombatant IAgentOriginBase.BattleCombatant { get { return _rider != null ? _rider.BattleCombatant : null; } }
        int IAgentOriginBase.UniqueSeed { get { return _seed; } }
        int IAgentOriginBase.Seed { get { return _seed; } }
        Banner IAgentOriginBase.Banner { get { return _banner; } }
        BasicCharacterObject IAgentOriginBase.Troop { get { return _troop; } }
        bool IAgentOriginBase.HasThrownWeapon { get { return _thrown; } }
        bool IAgentOriginBase.HasHeavyArmor { get { return _heavy; } }
        bool IAgentOriginBase.HasShield { get { return _shield; } }
        bool IAgentOriginBase.HasSpear { get { return _spear; } }

        void IAgentOriginBase.SetWounded() { }
        void IAgentOriginBase.SetKilled() { }
        void IAgentOriginBase.SetRouted(bool isOrderRetreat) { }
        void IAgentOriginBase.OnAgentRemoved(float agentHealth) { }
        void IAgentOriginBase.OnScoreHit(BasicCharacterObject victim, BasicCharacterObject formationCaptain,
                                         int damage, bool isFatal, bool isTeamKill,
                                         WeaponComponentData attackerWeapon) { }
        void IAgentOriginBase.SetBanner(Banner banner) { _banner = banner; }

        TroopTraitsMask IAgentOriginBase.GetTraitsMask()
        {
            return AgentOriginUtilities.GetDefaultTraitsMask(this);
        }
    }
}
