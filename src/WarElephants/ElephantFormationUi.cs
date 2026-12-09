using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using HarmonyLib;
using TaleWorlds.Core;
using TaleWorlds.Engine.GauntletUI;
using TaleWorlds.GauntletUI;
using TaleWorlds.GauntletUI.BaseTypes;
using TaleWorlds.GauntletUI.Data;
using TaleWorlds.Library;
using TaleWorlds.MountAndBlade;
using TaleWorlds.MountAndBlade.GauntletUI.Widgets.Mission.Order;
using TaleWorlds.MountAndBlade.GauntletUI.Widgets.Mission.OrderOfBattle;
using TaleWorlds.MountAndBlade.ViewModelCollection.HUD.FormationMarker;
using TaleWorlds.MountAndBlade.ViewModelCollection.Order;
using TaleWorlds.MountAndBlade.ViewModelCollection.OrderOfBattle;
using TaleWorlds.TwoDimension;
using NativeTexture = TaleWorlds.Engine.Texture;
using UiTexture = TaleWorlds.TwoDimension.Texture;

namespace WarElephants
{
    /// <summary>
    /// The elephant formation's face in battle (2026-09-13): the user's icon on its order card and
    /// on the marker over it, and the user's "War elephants!" shout when it is selected.
    ///
    /// Both places only know the 4 basic troop types, and an elephant rider counts as cavalry:
    ///   order card  OrderTroopItemVM gives the formation a cavalry icon item (class value 2);
    ///               its widget, OrderFormationClassVisualBrushWidget, turns 0-3 into a style of
    ///               the brush Order.Troop.Icon and anything else into "Infantry". Postfixes set
    ///               the value to 7 (HeavyCavalry) for the elephant formation and the widget's
    ///               state to our style "WarElephant", added to the brush.
    ///   marker      MissionFormationMarkerTargetVM names a layer of the brush Compass.Type.Icons
    ///               (FormationType, set once in its constructor); a postfix names our layer.
    ///   setup       The order of battle screen before a battle draws each formation's CLASS (the
    ///               one picked in its class dropdown) with OrderOfBattleFormationClassBrushWidget:
    ///               a class number 0-6 picks one of 7 brushes (Unset, Infantry, ..., Cavalry and
    ///               horse archers). The number also drives that screen's logic, and a changed
    ///               value is pushed to the widget as is, so it is left alone: a postfix on
    ///               SetBaseBrush finds the widget's formation through its data binding (each
    ///               widget's GauntletView, its private _viewModel, up the Parent chain to the
    ///               OrderOfBattleFormationItemVM or OrderOfBattleFormationClassVM) and, for the
    ///               elephant formation, gives it a copy of the cavalry class brush with our icon.
    ///               The dropdown's list of class choices (inside "SelectionList") is left alone.
    ///               The screen may sort the elephants out of slot 8 and ElephantFormationBehavior
    ///               sorts them back, so the widgets seen are re-checked on its deployment tick.
    ///   shout       OrderController.PlayFormationSelectedGesture shouts by logical class; a
    ///               prefix plays ElephantVoice for the elephant formation instead. Patched when
    ///               the first battle loads, not at startup (ApplyMissionPatches).
    ///
    /// The icon is loaded straight from GUI/WarElephantIcons/*.png at runtime, so no sprite sheet,
    /// Modding Kit import or SpriteData.xml is needed: an engine texture from the file's bytes,
    /// wrapped as a UI texture, drawn whole by LooseSprite. If anything here fails the formation
    /// simply keeps the cavalry icon; each step logs.
    /// </summary>
    public static class ElephantFormationUi
    {
        internal const string StyleName = "WarElephant";
        internal const int ElephantClassValue = (int)FormationClass.HeavyCavalry;
        private const string HarmonyId = "warelephants.formation";

        private static bool _applied;
        private static bool _missionApplied;
        private static bool _spritesTried;
        private static bool _brushesDone;
        private static Sprite _orderSprite;
        private static Sprite _markerSprite;

        private static Sprite _setupSprite;

        // keep the engine textures alive for the session
        private static NativeTexture _orderTexture;
        private static NativeTexture _markerTexture;
        private static NativeTexture _setupTexture;

        // the order of battle screen's class icon for the elephant formation
        private const string SetupBrushName = "WarElephants.OrderOfBattle.FormationClass";
        private static Brush _setupBrush;
        private static bool _restoring;
        private static readonly List<WeakReference> SetupWidgets = new List<WeakReference>();
        private static readonly FieldInfo ViewModelField = AccessTools.Field(typeof(GauntletView), "_viewModel");
        private static readonly MethodInfo SetBaseBrushMethod =
            AccessTools.Method(typeof(OrderOfBattleFormationClassBrushWidget), "SetBaseBrush");

        private static readonly FieldInfo CavalryItemField =
            AccessTools.Field(typeof(OrderTroopItemVM), "_cachedCavalryItem");

        private static int _logs;
        private static int _refreshLogs;

        /// <summary>From OnBeforeInitialModuleScreenSetAsRoot, like the self-damage patch.</summary>
        public static void Apply()
        {
            if (_applied)
            {
                return;
            }
            _applied = true;
            // Only methods that read no game class's static data: patching compiles the method,
            // and compiling can run a class's static setup there and then (see ApplyMissionPatches).
            Harmony harmony = new Harmony(HarmonyId);
            Patch(harmony, AccessTools.Method(typeof(OrderTroopItemVM), "SetFormationClassFromFormation"),
                  "SetFormationClassPostfix", false, "OrderTroopItemVM.SetFormationClassFromFormation");
            Patch(harmony, AccessTools.Method(typeof(OrderFormationClassVisualBrushWidget), "UpdateVisual"),
                  "UpdateVisualPostfix", false, "OrderFormationClassVisualBrushWidget.UpdateVisual");
            Patch(harmony, AccessTools.Constructor(typeof(MissionFormationMarkerTargetVM), new[] { typeof(Formation) }),
                  "MarkerPostfix", false, "MissionFormationMarkerTargetVM(Formation)");
            // Refresh only sets Size = Formation.CountOfUnits: no static game data, safe at startup
            PatchLast(harmony, AccessTools.Method(typeof(MissionFormationMarkerTargetVM), "Refresh"),
                      "MarkerRefreshPostfix", "MissionFormationMarkerTargetVM.Refresh (after RBM's)");
            Patch(harmony, SetBaseBrushMethod, "SetBaseBrushPostfix", false, "OrderOfBattleFormationClassBrushWidget.SetBaseBrush");
            EnsureInstalled();
        }

        /// <summary>
        /// From ElephantFormationBehavior.OnCreated, once a battle is loading, NOT at
        /// startup (OnBehaviorInitialize never runs for a behaviour a module adds). PlayFormationSelectedGesture reads SkinVoiceManager.VoiceType, whose static setup
        /// looks every voice up in the game's sound data. The first build patched it, and
        /// Team.RearrangeFormationsAccordingToFilter, at startup: compiling the patched Team method
        /// ran MovementOrder's static setup outside a battle, it threw, and every battle then
        /// crashed adding its first team (TypeInitializationException, read from the dump).
        /// </summary>
        internal static void ApplyMissionPatches()
        {
            if (_missionApplied)
            {
                return;
            }
            _missionApplied = true;
            Patch(new Harmony(HarmonyId), AccessTools.Method(typeof(OrderController), "PlayFormationSelectedGesture"),
                  "GesturePrefix", true, "OrderController.PlayFormationSelectedGesture");
        }

        private static void Patch(Harmony harmony, MethodBase target, string handler, bool prefix, string what)
        {
            try
            {
                if (target == null)
                {
                    Log.Write("elephant formation ui: " + what + " NOT FOUND (game update?) - not patched");
                    return;
                }
                HarmonyMethod method = new HarmonyMethod(AccessTools.Method(typeof(ElephantFormationUi), handler));
                if (prefix)
                {
                    harmony.Patch(target, prefix: method);
                }
                else
                {
                    harmony.Patch(target, postfix: method);
                }
                Log.Write("elephant formation ui: patched " + what);
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: patching " + what + " FAILED: " + ex.Message);
            }
        }

        /// <summary>A postfix that runs after every other mod's postfix on the same method (Priority.Last).</summary>
        private static void PatchLast(Harmony harmony, MethodBase target, string handler, string what)
        {
            try
            {
                if (target == null)
                {
                    Log.Write("elephant formation ui: " + what + " NOT FOUND (game update?) - not patched");
                    return;
                }
                HarmonyMethod method = new HarmonyMethod(AccessTools.Method(typeof(ElephantFormationUi), handler));
                method.priority = Priority.Last;
                harmony.Patch(target, postfix: method);
                Log.Write("elephant formation ui: patched " + what);
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: patching " + what + " FAILED: " + ex.Message);
            }
        }

        /// <summary>Loads the icons and adds them to the two brushes; retried at each battle until done.</summary>
        internal static void EnsureInstalled()
        {
            try
            {
                if (!_spritesTried)
                {
                    _spritesTried = true;
                    string dir = System.IO.Path.GetFullPath(System.IO.Path.Combine(
                        System.IO.Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location),
                        "..", "..", "GUI", "WarElephantIcons"));
                    _orderSprite = LoadSprite(dir, "war_elephant_order_icon.png", "WarElephants\\order_icon", out _orderTexture);
                    _markerSprite = LoadSprite(dir, "war_elephant_marker_icon.png", "WarElephants\\marker_icon", out _markerTexture);
                    _setupSprite = LoadSprite(dir, "war_elephant_oob_icon.png", "WarElephants\\oob_icon", out _setupTexture);
                }
                if (_brushesDone)
                {
                    return;
                }
                BrushFactory brushes = UIResourceManager.BrushFactory;
                if (brushes == null)
                {
                    Log.Write("elephant formation ui: brushes not loaded yet, retrying at the next battle");
                    return;
                }
                if (_orderSprite != null)
                {
                    Brush order = brushes.GetBrush("Order.Troop.Icon");
                    if (order != null)
                    {
                        AddOrderStyle(order);
                    }
                }
                if (_markerSprite != null)
                {
                    Brush marker = brushes.GetBrush("Compass.Type.Icons");
                    if (marker != null && marker.GetLayer(StyleName) == null)
                    {
                        BrushLayer layer = new BrushLayer();
                        layer.Name = StyleName;
                        layer.Sprite = _markerSprite;
                        marker.AddLayer(layer);
                    }
                }
                _brushesDone = true;
                Log.Write("elephant formation ui: icons installed (order card " + (_orderSprite != null ? "yes" : "NO")
                          + ", marker " + (_markerSprite != null ? "yes" : "NO")
                          + ", setup screen " + (_setupSprite != null ? "yes" : "NO") + ")");
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: installing icons FAILED: " + ex);
            }
        }

        private static Sprite LoadSprite(string dir, string file, string name, out NativeTexture texture)
        {
            texture = null;
            string path = System.IO.Path.Combine(dir, file);
            try
            {
                if (!File.Exists(path))
                {
                    Log.Write("elephant formation ui: icon missing: " + path);
                    return null;
                }
                byte[] bytes = File.ReadAllBytes(path);
                int width = (bytes[16] << 24) | (bytes[17] << 16) | (bytes[18] << 8) | bytes[19];   // PNG IHDR
                int height = (bytes[20] << 24) | (bytes[21] << 16) | (bytes[22] << 8) | bytes[23];
                try
                {
                    texture = NativeTexture.CreateFromMemory(bytes);
                }
                catch (Exception ex)
                {
                    Log.Write("elephant formation ui: CreateFromMemory(" + file + ") threw: " + ex.Message);
                }
                if (texture == null)
                {
                    texture = NativeTexture.LoadTextureFromPath(file, dir + "\\");
                }
                if (texture == null)
                {
                    Log.Write("elephant formation ui: could not load " + path);
                    return null;
                }
                try
                {
                    texture.PreloadTexture(true);
                }
                catch (Exception)
                {
                }
                Log.Write("elephant formation ui: loaded " + file + " (" + width + "x" + height + ", engine "
                          + texture.Width + "x" + texture.Height + ")");
                return new LooseSprite(name, new UiTexture(new EngineTexture(texture)), width, height);
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: loading " + file + " FAILED: " + ex.Message);
                return null;
            }
        }

        private static bool HasStyle(Brush brush)
        {
            foreach (Style style in brush.Styles)
            {
                if (style != null && style.Name == StyleName)
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>A copy of the brush's default look with our icon, built as BrushFactory builds styles.</summary>
        private static void AddOrderStyle(Brush brush)
        {
            if (_orderSprite == null || HasStyle(brush))
            {
                return;
            }
            Style style = new Style(brush.Layers);
            style.Name = StyleName;
            style.DefaultStyle = brush.DefaultStyle;
            StyleLayer layer = style.GetLayer("Default");
            if (layer != null)
            {
                layer.Sprite = _orderSprite;
            }
            brush.AddStyle(style);
        }

        // ---- patches -----------------------------------------------------

        public static bool GesturePrefix(Formation formation, Agent agent)
        {
            try
            {
                if (agent != null && ElephantFormationBehavior.IsElephantFormation(formation) && ElephantVoice.Play(agent))
                {
                    return false;
                }
            }
            catch (Exception ex)
            {
                Log.Write("order shout failed: " + ex.Message);
            }
            return true;
        }

        public static void SetFormationClassPostfix(OrderTroopItemVM __instance, Formation formation)
        {
            try
            {
                if (_orderSprite == null || CavalryItemField == null)
                {
                    return;
                }
                OrderTroopItemFormationClassVM cavalry = CavalryItemField.GetValue(__instance) as OrderTroopItemFormationClassVM;
                if (cavalry == null)
                {
                    return;
                }
                int want = ElephantFormationBehavior.IsElephantFormation(formation)
                    ? ElephantClassValue : (int)FormationClass.Cavalry;
                if (cavalry.FormationClassValue != want)
                {
                    cavalry.FormationClassValue = want;
                    if (_logs++ < 20)
                    {
                        Log.Write("elephant formation ui: formation " + (formation.Index + 1) + " card shows "
                                  + (want == ElephantClassValue ? "war elephants" : "cavalry"));
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: card postfix failed: " + ex.Message);
            }
        }

        public static void UpdateVisualPostfix(OrderFormationClassVisualBrushWidget __instance)
        {
            try
            {
                if (__instance.FormationClassValue != ElephantClassValue)
                {
                    return;
                }
                Brush brush = __instance.Brush;             // the widget's own copy of the brush
                if (brush != null && !HasStyle(brush))
                {
                    AddOrderStyle(brush);
                }
                __instance.SetState(StyleName);
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: icon postfix failed: " + ex.Message);
            }
        }

        // ---- the order of battle screen before a battle ------------------

        public static void SetBaseBrushPostfix(OrderOfBattleFormationClassBrushWidget __instance)
        {
            if (_restoring || _setupSprite == null)
            {
                return;
            }
            try
            {
                Remember(__instance);
                ApplySetupIcon(__instance);
            }
            catch (Exception ex)
            {
                if (_logs++ < 40)
                {
                    Log.Write("elephant formation ui: setup icon failed: " + ex.Message);
                }
            }
        }

        /// <summary>From ElephantFormationBehavior's deployment tick, after it regroups the elephants.</summary>
        internal static void RefreshSetupIcons()
        {
            if (_setupSprite == null || SetupWidgets.Count == 0)
            {
                return;
            }
            for (int i = SetupWidgets.Count - 1; i >= 0; i--)
            {
                OrderOfBattleFormationClassBrushWidget widget = SetupWidgets[i].Target as OrderOfBattleFormationClassBrushWidget;
                if (widget == null)
                {
                    SetupWidgets.RemoveAt(i);
                    continue;
                }
                try
                {
                    ApplySetupIcon(widget);
                }
                catch (Exception)
                {
                    SetupWidgets.RemoveAt(i);
                }
            }
        }

        internal static void ForgetSetupWidgets()
        {
            SetupWidgets.Clear();
        }

        private static void Remember(OrderOfBattleFormationClassBrushWidget widget)
        {
            for (int i = SetupWidgets.Count - 1; i >= 0; i--)
            {
                object target = SetupWidgets[i].Target;
                if (target == null)
                {
                    SetupWidgets.RemoveAt(i);
                }
                else if (target == widget)
                {
                    return;
                }
            }
            SetupWidgets.Add(new WeakReference(widget));
        }

        private static void ApplySetupIcon(OrderOfBattleFormationClassBrushWidget widget)
        {
            if (IsDropdownChoice(widget))
            {
                return;
            }
            bool elephants = false;
            Formation formation = null;
            if (widget.FormationClass != 0)             // 0 = unset: an empty second class slot keeps its look
            {
                formation = FormationOf(widget);
                elephants = formation != null && ElephantFormationBehavior.IsElephantFormation(formation);
            }
            bool showing = ShowsElephant(widget);
            if (elephants && !showing)
            {
                Brush brush = SetupBrush(widget);
                if (brush == null)
                {
                    return;
                }
                widget.Brush = brush;
                if (widget.IsErrored)
                {
                    widget.Brush.Color = widget.ErroredColor;        // as the widget's own SetColor does
                }
                if (_logs++ < 40)
                {
                    Log.Write("elephant formation ui: setup screen, formation " + (formation.Index + 1)
                              + " shows war elephants (class " + widget.FormationClass + ")");
                }
            }
            else if (!elephants && showing && SetBaseBrushMethod != null)
            {
                _restoring = true;
                try
                {
                    SetBaseBrushMethod.Invoke(widget, null);         // the game's own brush for its class
                }
                finally
                {
                    _restoring = false;
                }
            }
        }

        /// <summary>
        /// By the icon itself: the widget keeps a copy of the brush it is given, and the brush's
        /// name did not survive the copy (the first build re-applied the icon every refresh).
        /// </summary>
        private static bool ShowsElephant(OrderOfBattleFormationClassBrushWidget widget)
        {
            Brush current = widget.Brush;
            BrushLayer layer = current != null ? current.GetLayer("Default") : null;
            return layer != null && layer.Sprite == _setupSprite;
        }

        /// <summary>A class choice in the dropdown list: those name classes, not formations.</summary>
        private static bool IsDropdownChoice(Widget widget)
        {
            for (Widget w = widget.ParentWidget; w != null; w = w.ParentWidget)
            {
                if (w.Id == "SelectionList")
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>The formation a setup-screen widget shows, through the data it is bound to.</summary>
        private static Formation FormationOf(Widget widget)
        {
            if (ViewModelField == null)
            {
                return null;
            }
            GauntletView view = null;
            for (Widget w = widget; w != null && view == null; w = w.ParentWidget)
            {
                view = w.GetComponent<GauntletView>();
            }
            for (int guard = 0; view != null && guard < 30; guard++)
            {
                object viewModel = ViewModelField.GetValue(view);
                OrderOfBattleFormationItemVM item = viewModel as OrderOfBattleFormationItemVM;
                if (item != null)
                {
                    return item.Formation;
                }
                OrderOfBattleFormationClassVM classRow = viewModel as OrderOfBattleFormationClassVM;
                if (classRow != null && classRow.BelongedFormationItem != null)
                {
                    return classRow.BelongedFormationItem.Formation;
                }
                view = view.Parent;
            }
            return null;
        }

        /// <summary>The widget's cavalry class brush, once, with our icon on its Default layer and styles.</summary>
        private static Brush SetupBrush(OrderOfBattleFormationClassBrushWidget widget)
        {
            if (_setupBrush != null)
            {
                return _setupBrush;
            }
            Brush source = widget.CavalryBrush ?? widget.UnsetBrush;
            if (source == null)
            {
                return null;
            }
            Brush brush = source.Clone();
            brush.Name = SetupBrushName;
            BrushLayer layer = brush.GetLayer("Default");
            if (layer != null)
            {
                layer.Sprite = _setupSprite;
            }
            foreach (Style style in brush.Styles)
            {
                StyleLayer styleLayer = style != null ? style.GetLayer("Default") : null;
                if (styleLayer != null)
                {
                    styleLayer.Sprite = _setupSprite;
                }
            }
            _setupBrush = brush;
            return brush;
        }

        /// <summary>
        /// RBM (RBMAI, Tactics.OverrideRefresh) postfixes this same Refresh and re-picks every
        /// marker's icon from the formation's troops, which replaced ours when RBM is on (the ER
        /// edition). This postfix runs after it (Priority.Last) and puts ours back.
        /// </summary>
        public static void MarkerRefreshPostfix(MissionFormationMarkerTargetVM __instance)
        {
            try
            {
                Formation formation = __instance.Formation;
                if (_markerSprite == null || formation == null
                    || formation.FormationIndex != ElephantFormationBehavior.ElephantClass
                    || __instance.FormationType == StyleName
                    || !ElephantFormationBehavior.IsElephantFormation(formation))
                {
                    return;
                }
                __instance.FormationType = StyleName;
                if (_refreshLogs++ < 5)
                {
                    Log.Write("elephant formation ui: marker for formation 8 (" + formation.Team.Side
                              + ") set back to war elephants after its refresh");
                }
            }
            catch (Exception)
            {
            }
        }

        public static void MarkerPostfix(MissionFormationMarkerTargetVM __instance)
        {
            try
            {
                if (_markerSprite != null && ElephantFormationBehavior.IsElephantFormation(__instance.Formation))
                {
                    __instance.FormationType = StyleName;
                    if (_logs++ < 20)
                    {
                        Log.Write("elephant formation ui: marker for formation " + (__instance.Formation.Index + 1)
                                  + " (" + __instance.Formation.Team.Side + ") shows war elephants");
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Write("elephant formation ui: marker postfix failed: " + ex.Message);
            }
        }

    }

    /// <summary>A sprite that is a whole texture of its own, not a part of a sprite sheet.</summary>
    internal sealed class LooseSprite : Sprite
    {
        private readonly UiTexture _texture;

        public LooseSprite(string name, UiTexture texture, int width, int height)
            : base(name, width, height, SpriteNinePatchParameters.Empty)
        {
            _texture = texture;
        }

        public override UiTexture Texture
        {
            get { return _texture; }
        }

        public override Vec2 GetMinUvs()
        {
            return new Vec2(0f, 0f);
        }

        public override Vec2 GetMaxUvs()
        {
            return new Vec2(1f, 1f);
        }
    }
}
