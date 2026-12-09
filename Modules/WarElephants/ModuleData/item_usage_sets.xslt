<?xml version="1.0" encoding="utf-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
	<xsl:output omit-xml-declaration="yes" />

	<!--
	  Give the elephant rider_idle rows, the way the chariot does.

	  item_usage_sets.xml carries a rider_idles table per weapon usage set, and
	  every row is keyed by mount_id. Vanilla ships 116 rows for "horse" and 96
	  for "camel" and nothing else, so a custom mount matches NOTHING here and
	  the rider gets no mounted idle or stand action for the weapon he holds.

	  Two kinds of row, copied from the horse set:
	    conditioned on required_mount_action, act_horse_idle_1..4 and
	    act_horse_stand_1..4, remapped onto the elephant actions we actually
	    declare, act_elephant_idle_1..2 and act_elephant_stand_1..2;
	    conditioned on pace 0 to 5, copied unchanged.

	  The rider actions themselves are vanilla and all 56 resolve in
	  as_human_warrior, so nothing new has to be authored.

	  mount_id is registered under both "elephant" (our monster_usage) and
	  "war_elephant" (our Monster id), because vanilla cannot disambiguate the
	  two: horse and camel use one string for both. An unmatched row is never
	  selected.
	-->

	<xsl:template match="@*|node()">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='twohanded_widegrip_axe']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="0" action="act_rider_stand_polearm_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_polearm_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="2" action="act_rider_stand_polearm_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="3" action="act_rider_stand_polearm_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="4" action="act_rider_stand_polearm_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="5" action="act_rider_stand_polearm_pace_5" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="0" action="act_rider_stand_polearm_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_polearm_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="2" action="act_rider_stand_polearm_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="3" action="act_rider_stand_polearm_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="4" action="act_rider_stand_polearm_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="5" action="act_rider_stand_polearm_pace_5" require_free_left_hand="True" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='polearm_block']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="0" action="act_rider_stand_polearm_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_polearm_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="2" action="act_rider_stand_polearm_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="3" action="act_rider_stand_polearm_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="4" action="act_rider_stand_polearm_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="5" action="act_rider_stand_polearm_pace_5" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="0" action="act_rider_stand_polearm_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_polearm_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="2" action="act_rider_stand_polearm_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="3" action="act_rider_stand_polearm_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="4" action="act_rider_stand_polearm_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="5" action="act_rider_stand_polearm_pace_5" require_free_left_hand="True" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='onehanded_polearm_block_long_rshield_thrust']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="0" action="act_rider_stand_lance_pace_0" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_pace_1" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="2" action="act_rider_stand_lance_pace_2" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="3" action="act_rider_stand_lance_pace_3" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="4" action="act_rider_stand_lance_pace_4" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="5" action="act_rider_stand_lance_pace_5" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="0" action="act_rider_stand_lance_pace_0" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_pace_1" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="2" action="act_rider_stand_lance_pace_2" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="3" action="act_rider_stand_lance_pace_3" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="4" action="act_rider_stand_lance_pace_4" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="5" action="act_rider_stand_lance_pace_5" require_free_left_hand="False" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='polearm_couch']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="0" action="act_rider_stand_lance_pace_0" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_lance_pace_1" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="2" action="act_rider_stand_lance_pace_2" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="3" action="act_rider_stand_lance_pace_3" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="4" action="act_rider_stand_lance_pace_4" require_free_left_hand="False" />
			<rider_idle mount_id="elephant" pace="5" action="act_rider_stand_lance_pace_5" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="0" action="act_rider_stand_lance_pace_0" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_lance_pace_1" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="2" action="act_rider_stand_lance_pace_2" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="3" action="act_rider_stand_lance_pace_3" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="4" action="act_rider_stand_lance_pace_4" require_free_left_hand="False" />
			<rider_idle mount_id="war_elephant" pace="5" action="act_rider_stand_lance_pace_5" require_free_left_hand="False" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='polearm_block_long_shield_swing_thrust']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='polearm_block_long_shield_thrust']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='polearm_block_long_swing']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='polearm_block_long_swing_thrust']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_1" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_2" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_3" require_free_left_hand="False" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_spear_4" require_free_left_hand="False" required_mount_action="act_elephant_stand_2" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='bow']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_bow_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_bow_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_bow_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_bow_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_bow_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_bow_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_bow_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_bow_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="0" action="act_rider_stand_bow_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_bow_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="2" action="act_rider_stand_bow_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="3" action="act_rider_stand_bow_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="4" action="act_rider_stand_bow_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="5" action="act_rider_stand_bow_pace_5" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_bow_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_bow_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_bow_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_bow_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_bow_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_bow_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_bow_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_bow_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="0" action="act_rider_stand_bow_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_bow_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="2" action="act_rider_stand_bow_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="3" action="act_rider_stand_bow_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="4" action="act_rider_stand_bow_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="5" action="act_rider_stand_bow_pace_5" require_free_left_hand="True" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="item_usage_sets/item_usage_set[@id='crossbow']/rider_idles">
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_crossbow_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_crossbow_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_crossbow_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_idle_crossbow_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_crossbow_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_crossbow_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_crossbow_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_crossbow_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="elephant" pace="0" action="act_rider_stand_crossbow_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="1" action="act_rider_stand_crossbow_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="2" action="act_rider_stand_crossbow_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="3" action="act_rider_stand_crossbow_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="4" action="act_rider_stand_crossbow_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="elephant" pace="5" action="act_rider_stand_crossbow_pace_5" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_crossbow_1" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_crossbow_2" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_crossbow_3" require_free_left_hand="True" required_mount_action="act_elephant_idle_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_idle_crossbow_4" require_free_left_hand="True" required_mount_action="act_elephant_idle_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_crossbow_1" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_crossbow_2" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_crossbow_3" require_free_left_hand="True" required_mount_action="act_elephant_stand_1" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_crossbow_4" require_free_left_hand="True" required_mount_action="act_elephant_stand_2" />
			<rider_idle mount_id="war_elephant" pace="0" action="act_rider_stand_crossbow_pace_0" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="1" action="act_rider_stand_crossbow_pace_1" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="2" action="act_rider_stand_crossbow_pace_2" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="3" action="act_rider_stand_crossbow_pace_3" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="4" action="act_rider_stand_crossbow_pace_4" require_free_left_hand="True" />
			<rider_idle mount_id="war_elephant" pace="5" action="act_rider_stand_crossbow_pace_5" require_free_left_hand="True" />
		</xsl:copy>
	</xsl:template>

</xsl:stylesheet>
