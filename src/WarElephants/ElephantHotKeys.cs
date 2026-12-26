using System;
using TaleWorlds.InputSystem;
using TaleWorlds.MountAndBlade;

namespace WarElephants
{
    /// <summary>
    /// The mod's own keys, so they can be rebound in Options > Keys: the kneel (2026-11-30) and the
    /// trunk's grab and throw (2026-12-25). They are listed in the Action group with the game's own.
    /// The head ram is on the game's own jump key, Space.
    ///
    /// For a few hours the ram had a key of its own (6802, Q) and the throw was on H. The throw's
    /// StringId was changed with its key, because a binding saved under the old one would win.
    ///
    /// The kneel used to be a hard-coded X, which is the game's ToggleWeaponMode: switching a lance to
    /// couched or a javelin to melee also knelt the elephant. Then it was Y,
    /// until 2026-12-25: keys are POSITIONS on a US keyboard, so on a German one the key marked Y is the
    /// game's Z, crouch, which dismounts a rider. Defaults must therefore not be Y or Z (Q is A on
    /// French boards: rebind it there), nor a letter that opens a campaign screen: those work in
    /// campaign battles too, and B C I J K L N P U V are all taken.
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
        public const int ThrowKeyId = 6803;
        public const int StabKeyId = 6804;

        public const InputKey DefaultKneelKey = InputKey.Comma;
        public const InputKey DefaultThrowKey = InputKey.Q;
        /// <summary>Beside the kneel key, unused by the game, and the same key on a German keyboard.</summary>
        public const InputKey DefaultStabKey = InputKey.Period;

        public ElephantHotKeys()
            : base(CategoryId, StabKeyId + 1, GameKeyContextType.Default)
        {
            RegisterGameKey(new GameKey(KneelKeyId, "KneelElephant", CategoryId, DefaultKneelKey,
                                        GameKeyMainCategories.ActionCategory));
            RegisterGameKey(new GameKey(ThrowKeyId, "ElephantGrabAndThrow", CategoryId, DefaultThrowKey,
                                        GameKeyMainCategories.ActionCategory));
            RegisterGameKey(new GameKey(StabKeyId, "StabOwnElephant", CategoryId, DefaultStabKey,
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
                Log.Write("hot keys: " + CategoryId + " registered (defaults: kneel " + DefaultKneelKey
                          + ", throw " + DefaultThrowKey + ", stab " + DefaultStabKey + ")");
            }
            catch (Exception ex)
            {
                Log.Write("hot keys: registering " + CategoryId + " FAILED: " + ex.Message);
            }
        }

        /// <summary>
        /// The key the player has bound: InputKey.Invalid if they unbound it on purpose,
        /// the default only if the category itself is missing.
        /// </summary>
        private static InputKey Bound(int id, InputKey fallback)
        {
            try
            {
                GameKeyContext category = Find();
                GameKey key = category != null ? category.GetGameKey(id) : null;
                if (key != null)
                {
                    return key.KeyboardKey != null ? key.KeyboardKey.InputKey : InputKey.Invalid;
                }
            }
            catch (Exception)
            {
            }
            return fallback;
        }

        internal static InputKey KneelKey
        {
            get { return Bound(KneelKeyId, DefaultKneelKey); }
        }

        internal static InputKey ThrowKey
        {
            get { return Bound(ThrowKeyId, DefaultThrowKey); }
        }

        internal static InputKey StabKey
        {
            get { return Bound(StabKeyId, DefaultStabKey); }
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
