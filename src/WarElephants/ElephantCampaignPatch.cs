using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Xml;
using HarmonyLib;
using TaleWorlds.CampaignSystem;
using TaleWorlds.CampaignSystem.GameComponents;
using TaleWorlds.CampaignSystem.Party;
using TaleWorlds.CampaignSystem.Roster;
using TaleWorlds.Core;
using TaleWorlds.Localization;

namespace WarElephants
{
    /// <summary>
    /// What an elephant costs on the campaign map (the user, 2026-09-15), split into the
    /// player's clan and everyone else (the user, 2026-09-16: "easier for the AI to have
    /// elephants and harder for the player"). The numbers are in ModuleData/elephant_campaign.xml.
    ///
    /// "An elephant" is every troop in a party riding a war_elephant (heroes too) plus every
    /// spare War Elephant in its inventory. "The player" is the player's WHOLE CLAN
    /// (MobileParty.ActualClan == Clan.PlayerClan): the party the player controls, and any led
    /// by a companion or family member. Every other party, AI lords included, pays the lighter
    /// _ai numbers, because the AI cannot weigh a speed/food/wage cost against anything when it
    /// decides to upgrade a troop -- a cost heavy enough to matter to the player either starved
    /// the AI's elephants or, once its gold ran out, meant it never fielded any.
    ///
    /// Four postfixes on the game's default campaign models:
    ///
    ///   DefaultPartySpeedCalculatingModel.CalculateFinalSpeed    per elephant, added to the
    ///       game's other factors (night, forest, ...), floored at min_speed. The game floors at
    ///       its own MinimumSpeed (1) at the end of the method; the floor is set again after ours.
    ///   DefaultMobilePartyFoodConsumptionModel.CalculateDailyBaseFoodConsumptionf
    ///       per elephant, in the base, so the perks that cut food apply to it too.
    ///   DefaultPartyWageModel.GetTotalWage    adds (our wage - the troop's own tier wage) for
    ///       every elephant troop in the party. GetCharacterWage takes no party, so it cannot
    ///       tell the player's clan from the AI; GetTotalWage can.
    ///   DefaultPartyTroopUpgradeModel.GetGoldCostForUpgrade    fixed gold to upgrade into
    ///       our troops. AI parties pay it too, through the same model (PartyUpgraderCampaignBehavior).
    ///
    /// Before this, elephants made a party FASTER: the game's speed model counts any mounted
    /// troop as cavalry and a spare mount as a horse for a footman. That is left as it is; the
    /// penalty outweighs it.
    ///
    /// Applied in OnBeforeInitialModuleScreenSetAsRoot, like ElephantSelfDamagePatch. If another
    /// mod replaces one of these models with its own, the patch on the default does nothing;
    /// ReportModels logs which models are in use when a campaign starts.
    /// </summary>
    public static class ElephantCampaignPatch
    {
        private const string HarmonyId = "warelephants.campaign";
        private const string ElephantMonsterId = "war_elephant";
        private const string ConfigFile = "elephant_campaign.xml";

        private static bool _applied;
        private static float _speedPlayer = 0.10f, _speedAi = 0.03f;
        private static float _minSpeed = 1f;
        private static float _foodPlayer = 3f, _foodAi = 1f;
        private static int _wagePlayer = 100, _wageAi = 30;
        private static readonly Dictionary<string, int> UpgradeCostPlayer = new Dictionary<string, int>(StringComparer.Ordinal);
        private static readonly Dictionary<string, int> UpgradeCostAi = new Dictionary<string, int>(StringComparer.Ordinal);

        // troops (not heroes, whose equipment changes) -> do they ride an elephant
        // CONCURRENT, not a plain Dictionary (2026-12-25): the campaign computes party speeds from
        // several threads at once (CampaignTickCacheDataStore: TWParallel.For -> MobileParty.
        // CalculateSpeed -> CalculateFinalSpeed -> SpeedPostfix -> here). Two threads adding to a
        // Dictionary at once can corrupt it, and a lookup in a corrupted one can loop forever: a
        // frozen campaign map with nothing in the log.
        private static readonly ConcurrentDictionary<CharacterObject, bool> Rides =
            new ConcurrentDictionary<CharacterObject, bool>();
        private static TextObject _speedText, _foodText, _wageText;
        private static int _errors;

        public static void Apply()
        {
            if (_applied)
            {
                return;
            }
            _applied = true;
            Load();
            try
            {
                Harmony harmony = new Harmony(HarmonyId);
                Patch(harmony, typeof(DefaultPartySpeedCalculatingModel), "CalculateFinalSpeed", "SpeedPostfix");
                Patch(harmony, typeof(DefaultMobilePartyFoodConsumptionModel), "CalculateDailyBaseFoodConsumptionf", "FoodPostfix");
                Patch(harmony, typeof(DefaultPartyWageModel), "GetTotalWage", "WagePostfix");
                Patch(harmony, typeof(DefaultPartyTroopUpgradeModel), "GetGoldCostForUpgrade", "UpgradeCostPostfix");
            }
            catch (Exception ex)
            {
                Log.Write("campaign patch FAILED: " + ex);
            }
        }

        private static void Patch(Harmony harmony, Type type, string method, string postfix)
        {
            MethodInfo target = AccessTools.Method(type, method);
            if (target == null)
            {
                Log.Write("campaign patch: " + type.Name + "." + method + " NOT FOUND (game update?) - not patched");
                return;
            }
            harmony.Patch(target, postfix: new HarmonyMethod(AccessTools.Method(typeof(ElephantCampaignPatch), postfix)));
            Log.Write("campaign patch: applied to " + type.Name + "." + method);
        }

        /// <summary>Which campaign models are in use: ours only act on the game's defaults.</summary>
        internal static void ReportModels()
        {
            try
            {
                GameModels m = Campaign.Current != null ? Campaign.Current.Models : null;
                if (m == null)
                {
                    return;
                }
                Log.Write("campaign models: speed " + Name(m.PartySpeedCalculatingModel)
                          + ", food " + Name(m.MobilePartyFoodConsumptionModel)
                          + ", wage " + Name(m.PartyWageModel)
                          + ", upgrade " + Name(m.PartyTroopUpgradeModel)
                          + " (the elephant costs apply to the Default* ones and to mods' models built on them)");
            }
            catch (Exception ex)
            {
                Log.Write("campaign models: could not read (" + ex.Message + ")");
            }
        }

        private static string Name(object model)
        {
            return model != null ? model.GetType().FullName : "none";
        }

        /// <summary>The player's own clan: the party they control, and every companion's or family
        /// member's party. Everyone else -- AI lords included -- is "AI" for these costs.</summary>
        private static bool IsPlayerClan(MobileParty party)
        {
            return party != null && party.ActualClan != null && ReferenceEquals(party.ActualClan, Clan.PlayerClan);
        }

        // ---------------------------------------------------------------------
        // postfixes

        public static void SpeedPostfix(MobileParty mobileParty, ref ExplainedNumber __result)
        {
            try
            {
                if (mobileParty == null || mobileParty.IsCurrentlyAtSea)
                {
                    return;
                }
                int n = ElephantsIn(mobileParty);
                if (n > 0)
                {
                    float perElephant = IsPlayerClan(mobileParty) ? _speedPlayer : _speedAi;
                    if (_speedText == null)
                    {
                        _speedText = new TextObject("{=we_camp_01}War elephants");
                    }
                    __result.AddFactor(-perElephant * n, _speedText);
                    __result.LimitMin(_minSpeed);
                }
            }
            catch (Exception ex)
            {
                Error("speed", ex);
            }
        }

        public static void FoodPostfix(MobileParty party, ref ExplainedNumber __result)
        {
            try
            {
                if (party == null)
                {
                    return;
                }
                int n = ElephantsIn(party);
                if (n > 0)
                {
                    float perElephant = IsPlayerClan(party) ? _foodPlayer : _foodAi;
                    if (_foodText == null)
                    {
                        _foodText = new TextObject("{=we_camp_02}War elephants");
                    }
                    __result.Add(-perElephant * n, _foodText);
                }
            }
            catch (Exception ex)
            {
                Error("food", ex);
            }
        }

        /// <summary>
        /// Adds (our wage - the troop's own tier wage) for every elephant troop in the roster, on
        /// top of what the game already summed in __result. GetCharacterWage still runs first for
        /// every troop (unpatched now) and is what __result.BaseNumber already reflects.
        /// </summary>
        public static void WagePostfix(MobileParty mobileParty, TroopRoster troopRoster, ref ExplainedNumber __result)
        {
            try
            {
                if (mobileParty == null || troopRoster == null)
                {
                    return;
                }
                int wage = IsPlayerClan(mobileParty) ? _wagePlayer : _wageAi;
                int extra = 0;
                for (int i = 0; i < troopRoster.Count; i++)
                {
                    CharacterObject character = troopRoster.GetCharacterAtIndex(i);
                    if (character.IsHero || !RidesElephant(character))
                    {
                        continue;
                    }
                    extra += (wage - character.TroopWage) * troopRoster.GetElementNumber(i);
                }
                if (extra != 0)
                {
                    if (_wageText == null)
                    {
                        _wageText = new TextObject("{=we_camp_03}War elephants");
                    }
                    __result.Add(extra, _wageText);
                    __result.LimitMin(0f);
                }
            }
            catch (Exception ex)
            {
                Error("wage", ex);
            }
        }

        public static void UpgradeCostPostfix(PartyBase party, CharacterObject upgradeTarget, ref ExplainedNumber __result)
        {
            try
            {
                if (upgradeTarget == null)
                {
                    return;
                }
                Dictionary<string, int> table = IsPlayerClan(party != null ? party.MobileParty : null)
                    ? UpgradeCostPlayer : UpgradeCostAi;
                int gold;
                if (table.TryGetValue(upgradeTarget.StringId, out gold))
                {
                    __result = new ExplainedNumber(gold);
                }
            }
            catch (Exception ex)
            {
                Error("upgrade cost", ex);
            }
        }

        // ---------------------------------------------------------------------
        // counting

        internal static int ElephantsIn(MobileParty party)
        {
            int n = 0;
            TroopRoster troops = party.MemberRoster;
            if (troops != null)
            {
                for (int i = 0; i < troops.Count; i++)
                {
                    if (RidesElephant(troops.GetCharacterAtIndex(i)))
                    {
                        n += troops.GetElementNumber(i);
                    }
                }
            }
            ItemRoster items = party.ItemRoster;
            if (items != null)
            {
                for (int i = 0; i < items.Count; i++)
                {
                    ItemRosterElement e = items[i];
                    if (IsElephant(e.EquipmentElement.Item))
                    {
                        n += e.Amount;
                    }
                }
            }
            return n;
        }

        private static bool RidesElephant(CharacterObject c)
        {
            if (c == null)
            {
                return false;
            }
            if (c.IsHero)
            {
                return c.Equipment != null && IsElephant(c.Equipment[EquipmentIndex.Horse].Item);
            }
            bool rides;
            if (!Rides.TryGetValue(c, out rides))
            {
                rides = c.Equipment != null && IsElephant(c.Equipment[EquipmentIndex.Horse].Item);
                Rides[c] = rides;
            }
            return rides;
        }

        private static bool IsElephant(ItemObject item)
        {
            return item != null && item.HorseComponent != null && item.HorseComponent.Monster != null
                   && string.Equals(item.HorseComponent.Monster.StringId, ElephantMonsterId, StringComparison.Ordinal);
        }

        private static void Error(string what, Exception ex)
        {
            if (_errors < 20)
            {
                _errors++;
                Log.Write("campaign patch (" + what + ") threw: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        // ---------------------------------------------------------------------
        // the numbers

        private static void Load()
        {
            string path = ElephantEconomy.ModuleDataPath(ConfigFile);
            try
            {
                if (!File.Exists(path))
                {
                    Log.Write("campaign: " + path + " not found, using the built-in numbers");
                }
                else
                {
                    XmlDocument doc = new XmlDocument();
                    doc.Load(path);
                    XmlElement root = doc.DocumentElement;
                    _speedPlayer = Float(root, "speed_per_elephant", _speedPlayer);
                    _speedAi = Float(root, "speed_per_elephant_ai", _speedAi);
                    _minSpeed = Float(root, "min_speed", _minSpeed);
                    _foodPlayer = Float(root, "food_per_elephant", _foodPlayer);
                    _foodAi = Float(root, "food_per_elephant_ai", _foodAi);
                    _wagePlayer = (int)Math.Round(Float(root, "wage_per_elephant_troop", _wagePlayer));
                    _wageAi = (int)Math.Round(Float(root, "wage_per_elephant_troop_ai", _wageAi));
                    foreach (XmlNode node in root.SelectNodes("UpgradeCost"))
                    {
                        XmlElement e = node as XmlElement;
                        if (e == null || e.GetAttribute("troop").Length == 0)
                        {
                            continue;
                        }
                        string troop = e.GetAttribute("troop").Trim();
                        int gold, goldAi;
                        if (int.TryParse(e.GetAttribute("gold"), NumberStyles.Integer, CultureInfo.InvariantCulture, out gold) && gold >= 0)
                        {
                            UpgradeCostPlayer[troop] = gold;
                        }
                        if (int.TryParse(e.GetAttribute("gold_ai"), NumberStyles.Integer, CultureInfo.InvariantCulture, out goldAi) && goldAi >= 0)
                        {
                            UpgradeCostAi[troop] = goldAi;
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Write("campaign: " + ConfigFile + " unreadable (" + ex.Message + "), using the built-in numbers");
            }
            if (UpgradeCostPlayer.Count == 0)
            {
                foreach (string t in new[] { "war_elephant_rider", "we_elephant_howdah_archers", "we_elephant_howdah_mixed",
                                             "we_elephant_howdah_javelins", "we_elephant_howdah_pike" })
                {
                    UpgradeCostPlayer[t] = 2000;
                    UpgradeCostAi[t] = 500;
                }
                UpgradeCostPlayer["we_elephant_killer"] = 3000;
                UpgradeCostAi["we_elephant_killer"] = 750;
            }
            Log.Write("campaign: player clan -" + (_speedPlayer * 100f).ToString("0.#", CultureInfo.InvariantCulture)
                      + "%/elephant, " + _foodPlayer.ToString(CultureInfo.InvariantCulture) + " food, wage " + _wagePlayer
                      + "; AI -" + (_speedAi * 100f).ToString("0.#", CultureInfo.InvariantCulture) + "%/elephant, "
                      + _foodAi.ToString(CultureInfo.InvariantCulture) + " food, wage " + _wageAi
                      + "; never slower than " + _minSpeed.ToString(CultureInfo.InvariantCulture)
                      + "; upgrade costs for " + UpgradeCostPlayer.Count + " troops (player), " + UpgradeCostAi.Count + " (AI)");
        }

        private static float Float(XmlElement e, string attribute, float fallback)
        {
            float v;
            return e != null && float.TryParse(e.GetAttribute(attribute), NumberStyles.Float, CultureInfo.InvariantCulture, out v)
                ? v : fallback;
        }
    }
}
