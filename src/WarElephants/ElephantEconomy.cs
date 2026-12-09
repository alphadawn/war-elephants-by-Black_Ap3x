using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Xml;
using TaleWorlds.CampaignSystem;
using TaleWorlds.CampaignSystem.Settlements;
using TaleWorlds.Core;
using TaleWorlds.ObjectSystem;

namespace WarElephants
{
    /// <summary>
    /// The War Elephant as something to buy and to upgrade onto (the user, 2026-09-15).
    ///
    /// CATEGORY. Troops that upgrade onto an elephant need one in the party's inventory
    /// (upgrade_requires="ItemCategory.war_elephant"), the way cavalry needs a horse. Item
    /// categories are C#, not XML: DefaultItemCategories makes them, and ItemCategory has no
    /// XML reader. Game.InitializeDefaultGameObjects calls every module's
    /// InitializeSubModuleGameObjects straight after DefaultItemCategories and before any
    /// XML is loaded, so the category is made there and the item's item_category and the
    /// troops' upgrade_requires resolve to it. Made late, it would be a "presumed" object and
    /// UnregisterNonReadyObjects would drop it. Settings are the noble horse's (an animal, not
    /// a trade good, so the market price stays 0.8 to 1.3 x value), with no demand, so towns
    /// never consume their elephants themselves. Campaign.AllItemCategories is the object
    /// manager's list, so the towns' daily demand table includes it.
    ///
    /// MARKET. Nothing produces elephants (market horses come from hard-coded village
    /// production), so ElephantMarketBehavior keeps some for sale in the towns
    /// ModuleData/elephant_market.xml lists.
    /// </summary>
    internal static class ElephantEconomy
    {
        internal const string CategoryId = "war_elephant";

        internal static void RegisterCategory(Game game)
        {
            try
            {
                MBObjectManager objects = game != null ? game.ObjectManager : null;
                if (objects == null)
                {
                    Log.Write("item category: no object manager, " + CategoryId + " not made");
                    return;
                }
                ItemCategory category = objects.GetObject<ItemCategory>(CategoryId)
                                        ?? objects.RegisterPresumedObject(new ItemCategory(CategoryId));
                category.InitializeObject(false, 0, 0, ItemCategory.Property.None, null, 0f, true);
                Log.Write("item category " + CategoryId + " made (animal, not a trade good, no demand)");
            }
            catch (Exception ex)
            {
                Log.Write("item category " + CategoryId + " FAILED: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        /// <summary>The module's ModuleData folder, from the DLL in bin/Win64_Shipping_Client.</summary>
        internal static string ModuleDataPath(string file)
        {
            string bin = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            string module = Path.GetFullPath(Path.Combine(Path.Combine(bin, ".."), ".."));
            return Path.Combine(Path.Combine(module, "ModuleData"), file);
        }
    }

    /// <summary>
    /// Keeps War Elephants for sale in the markets of the towns elephant_market.xml lists: every
    /// such town starts a new campaign with `stock`, and while under it gains one on average
    /// every `restock_days`. A town's market is its settlement party's ItemRoster, the one
    /// TownMarketData and the trade screen read.
    /// </summary>
    internal sealed class ElephantMarketBehavior : CampaignBehaviorBase
    {
        private const string MarketFile = "elephant_market.xml";

        private bool _loaded;
        private ItemObject _item;
        private int _stock = 2;
        private float _restockDays = 5f;
        private readonly HashSet<string> _cultures = new HashSet<string>(StringComparer.Ordinal);
        private int _logged;

        public override void RegisterEvents()
        {
            CampaignEvents.OnNewGameCreatedEvent.AddNonSerializedListener(this, OnNewGame);
            CampaignEvents.DailyTickEvent.AddNonSerializedListener(this, OnDailyTick);
            // which campaign models are in use: the elephant costs patch the game's defaults
            CampaignEvents.OnSessionLaunchedEvent.AddNonSerializedListener(this,
                (CampaignGameStarter s) => ElephantCampaignPatch.ReportModels());
        }

        public override void SyncData(IDataStore dataStore)
        {
            // nothing of ours to save: the stock lives in the towns' own rosters
        }

        private void OnNewGame(CampaignGameStarter starter)
        {
            try
            {
                Load();
                int towns = 0;
                foreach (Town town in Towns())
                {
                    int have = town.Owner.ItemRoster.GetItemNumber(_item);
                    if (have < _stock)
                    {
                        town.Owner.ItemRoster.AddToCounts(_item, _stock - have);
                    }
                    towns++;
                }
                Log.Write("market: new campaign, " + towns + " towns stocked with " + _stock + " " + _item.StringId);
            }
            catch (Exception ex)
            {
                Log.Write("market: new-campaign stocking failed: " + ex.GetType().Name + ": " + ex.Message);
            }
        }

        private void OnDailyTick()
        {
            try
            {
                Load();
                float chance = 1f / Math.Max(1f, _restockDays);
                foreach (Town town in Towns())
                {
                    if (town.Owner.ItemRoster.GetItemNumber(_item) < _stock && MBRandom.RandomFloat < chance)
                    {
                        town.Owner.ItemRoster.AddToCounts(_item, 1);
                        if (_logged < 20)
                        {
                            _logged++;
                            Log.Write("market: one more " + _item.StringId + " for sale in " + town.Name);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                if (_logged < 20)
                {
                    _logged++;
                    Log.Write("market: restock failed: " + ex.GetType().Name + ": " + ex.Message);
                }
            }
        }

        /// <summary>The towns that sell elephants; none if the file lists none or the item is missing.</summary>
        private IEnumerable<Town> Towns()
        {
            if (_item == null || _cultures.Count == 0)
            {
                yield break;
            }
            foreach (Town town in Town.AllTowns)
            {
                Settlement s = town.Settlement;
                if (s != null && s.Culture != null && _cultures.Contains(s.Culture.StringId) && town.Owner != null)
                {
                    yield return town;
                }
            }
        }

        private void Load()
        {
            if (_loaded)
            {
                return;
            }
            _loaded = true;
            string itemId = "war_elephant";
            string path = ElephantEconomy.ModuleDataPath(MarketFile);
            try
            {
                if (File.Exists(path))
                {
                    XmlDocument doc = new XmlDocument();
                    doc.Load(path);
                    XmlElement root = doc.DocumentElement;
                    if (root != null)
                    {
                        if (root.HasAttribute("item"))
                        {
                            itemId = root.GetAttribute("item").Trim();
                        }
                        int stock;
                        if (int.TryParse(root.GetAttribute("stock"), out stock) && stock >= 0)
                        {
                            _stock = stock;
                        }
                        float days;
                        if (float.TryParse(root.GetAttribute("restock_days"), System.Globalization.NumberStyles.Float,
                                           System.Globalization.CultureInfo.InvariantCulture, out days) && days > 0f)
                        {
                            _restockDays = days;
                        }
                        foreach (XmlNode node in root.SelectNodes("Culture"))
                        {
                            XmlAttribute id = node.Attributes != null ? node.Attributes["id"] : null;
                            if (id != null && id.Value.Trim().Length > 0)
                            {
                                _cultures.Add(id.Value.Trim());
                            }
                        }
                    }
                }
                else
                {
                    Log.Write("market: " + path + " not found, no town sells elephants");
                }
            }
            catch (Exception ex)
            {
                _cultures.Clear();
                Log.Write("market: " + MarketFile + " unreadable (" + ex.Message + "), no town sells elephants");
            }
            _item = MBObjectManager.Instance.GetObject<ItemObject>(itemId);
            Log.Write("market: " + (_item != null ? itemId : itemId + " NOT FOUND") + ", stock " + _stock
                      + ", one more every " + _restockDays + " days, cultures [" + string.Join(", ", _cultures) + "]");
        }
    }
}
