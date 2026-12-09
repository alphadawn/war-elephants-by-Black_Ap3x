using System;
using TaleWorlds.InputSystem;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The mod's own key, so the kneel can be rebound in Options > Keys (2026-11-30). It is listed
    /// in the Action group with the game's own keys, as "Kneel / stand elephant".
    ///
    /// It used to be a hard-coded X, which is the game's ToggleWeaponMode: switching a lance to
    /// couched or a javelin to melee also knelt the elephant. The default is now Y, unbound in
    /// vanilla and in RTS Camera, Cinematic Camera and RBM.
    ///
    /// How the game handles a mod's key, read from the game's own code (v1.5.7):
    ///   * HotKeyManager.RegisterContext adds the category and loads the player's saved binding.
    ///     Bindings are saved by name (StringId), so a rebind survives restarts.
    ///   * HotKeyManager.RegisterInitialContexts clears every category, so this one is registered
    ///     after the game's startup (OnBeforeInitialModuleScreenSetAsRoot) and checked again at
    ///     each mission (EnsureRegistered), never only once in OnSubModuleLoad.
    ///   * The options screen lists a key under its MainCategoryId, and only for the game's fixed
    ///     list of groups; GameKeyMainCategories.ActionCategory is one of them.
    ///   * Rebinding a key in the options screen rebinds EVERY key with the same numeric Id, in
    ///     every category (GameKeyOptionCategoryVM.UpdateKeysOfGamekeysWithID). The game's own ids
    ///     are 0-115 (GameKeyDefinition.TotalGameKeyCount = 116), so ours sits far above them: a
    ///     vanilla id here would rebind that vanilla key as well (0 is "Up", walking forward).
    ///   * The option's label is str_key_name.{GroupId}_{(GameKeyDefinition)Id}, and an Id outside
    ///     that enum prints as its number: str_key_name.WarElephantsHotKeyCategory_6801, in
    ///     elephant_strings.xml.
    /// </summary>
    public sealed class ElephantHotKeys : GameKeyContext
    {
        public const string CategoryId = "WarElephantsHotKeyCategory";

        /// <summary>Far above the game's ids; see the class comment. Never change it: the label uses it.</summary>
        public const int KneelKeyId = 6801;

        public const InputKey DefaultKneelKey = InputKey.Y;

        public ElephantHotKeys()
            : base(CategoryId, KneelKeyId + 1, GameKeyContextType.Default)
        {
            RegisterGameKey(new GameKey(KneelKeyId, "KneelElephant", CategoryId, DefaultKneelKey,
                                        GameKeyMainCategories.ActionCategory));
        }

        /// <summary>Registers the category if it is not there. Safe to call any number of times.</summary>
        internal static void EnsureRegistered()
        {
            try
            {
                if (Find() != null)
                {
                    return;
                }
                HotKeyManager.RegisterContext(new ElephantHotKeys());
                Log.Write("hot keys: " + CategoryId + " registered (kneel, default " + DefaultKneelKey + ")");
            }
            catch (Exception ex)
            {
                Log.Write("hot keys: registering " + CategoryId + " FAILED: " + ex.Message);
            }
        }

        /// <summary>
        /// The key the player has bound to the kneel: InputKey.Invalid if they unbound it on purpose,
        /// the default only if the category itself is missing.
        /// </summary>
        internal static InputKey KneelKey
        {
            get
            {
                try
                {
                    GameKeyContext category = Find();
                    GameKey key = category != null ? category.GetGameKey(KneelKeyId) : null;
                    if (key != null)
                    {
                        return key.KeyboardKey != null ? key.KeyboardKey.InputKey : InputKey.Invalid;
                    }
                }
                catch (Exception)
                {
                }
                return DefaultKneelKey;
            }
        }

        /// <summary>HotKeyManager.GetCategory throws for an unknown id, so look it up by hand.</summary>
        private static GameKeyContext Find()
        {
            foreach (GameKeyContext category in HotKeyManager.GetAllCategories())
            {
                if (category != null && category.GameKeyCategoryId == CategoryId)
                {
                    return category;
                }
            }
            return null;
        }
    }
}
