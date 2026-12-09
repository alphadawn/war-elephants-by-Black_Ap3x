<?xml version="1.0" encoding="utf-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
	<xsl:output omit-xml-declaration="yes" />

	<!--
	  Register the war elephant as a mount the HUMAN usage set knows about.

	  Why this file exists. monster_usage_mountings, monster_usage_strikes and
	  monster_usage_falls live only in monster_usage_set id="human", and each row
	  is keyed by mount_id. Vanilla ships rows for "horse" and "camel" only. Our
	  elephant had none, so the human side of mounting had nothing to dispatch.

	  This is the same mechanism the working Alliance.Wargs mount uses
	  (lotr_monster_usage_warg.xslt) and the chariot in chariot_xml_files. An
	  xslt beside a ModuleData xml patches the MERGED document, so vanilla is
	  extended in place instead of being replaced wholesale.

	  mount_id is registered under both "elephant" (our monster_usage) and
	  "war_elephant" (our Monster id). Vanilla cannot disambiguate the two
	  because horse and camel use the same string for both. A row whose mount_id
	  never matches is simply never selected, so carrying both is harmless.

	  Actions are the stock human mount and dismount clips, exactly as the warg
	  does it. Bespoke elephant mount and dismount animations replace them later.
	-->

	<xsl:template match="@*|node()">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match='monster_usage_set[@id="human"]/monster_usage_mountings'>
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
		<!-- mount_id "elephant" -->
		<monster_usage_mounting mount_id="elephant" is_mounted="False" is_fast="False" direction="left" action="act_mount_horse_from_left" />
		<monster_usage_mounting mount_id="elephant" is_mounted="False" is_fast="True" direction="left" action="act_mount_horse_fast_from_left" />
		<monster_usage_mounting mount_id="elephant" is_mounted="False" is_fast="False" direction="right" action="act_mount_horse_from_right" />
		<monster_usage_mounting mount_id="elephant" is_mounted="False" is_fast="True" direction="right" action="act_mount_horse_fast_from_right" />
		<monster_usage_mounting mount_id="elephant" is_mounted="True" is_fast="False" direction="left" action="act_dismount_horse_to_left" />
		<monster_usage_mounting mount_id="elephant" is_mounted="True" is_fast="False" direction="right" action="act_dismount_horse_to_right" />
		<!-- mount_id "war_elephant" -->
		<monster_usage_mounting mount_id="war_elephant" is_mounted="False" is_fast="False" direction="left" action="act_mount_horse_from_left" />
		<monster_usage_mounting mount_id="war_elephant" is_mounted="False" is_fast="True" direction="left" action="act_mount_horse_fast_from_left" />
		<monster_usage_mounting mount_id="war_elephant" is_mounted="False" is_fast="False" direction="right" action="act_mount_horse_from_right" />
		<monster_usage_mounting mount_id="war_elephant" is_mounted="False" is_fast="True" direction="right" action="act_mount_horse_fast_from_right" />
		<monster_usage_mounting mount_id="war_elephant" is_mounted="True" is_fast="False" direction="left" action="act_dismount_horse_to_left" />
		<monster_usage_mounting mount_id="war_elephant" is_mounted="True" is_fast="False" direction="right" action="act_dismount_horse_to_right" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match='monster_usage_set[@id="human"]/monster_usage_strikes'>
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
		<!-- mount_id "elephant" -->
		<monster_usage_strike mount_id="elephant" is_heavy="False" is_left_stance="False" direction="front_right" body_part="chest" impact="5" action="act_rider_only_fall_right_front" />
		<monster_usage_strike mount_id="elephant" is_heavy="False" is_left_stance="False" direction="front_left" body_part="chest" impact="5" action="act_rider_only_fall_left_front" />
		<monster_usage_strike mount_id="elephant" is_heavy="False" is_left_stance="False" direction="back_right" body_part="chest" impact="5" action="act_rider_only_fall_right_back" />
		<monster_usage_strike mount_id="elephant" is_heavy="False" is_left_stance="False" direction="back_left" body_part="chest" impact="5" action="act_rider_only_fall_left_back" />
		<monster_usage_strike mount_id="elephant" is_heavy="True" is_left_stance="False" direction="front_right" body_part="chest" impact="5" action="act_rider_only_fall_right_front_heavy" />
		<monster_usage_strike mount_id="elephant" is_heavy="True" is_left_stance="False" direction="front_left" body_part="chest" impact="5" action="act_rider_only_fall_left_front_heavy" />
		<monster_usage_strike mount_id="elephant" is_heavy="True" is_left_stance="False" direction="back_right" body_part="chest" impact="5" action="act_rider_only_fall_right_back_heavy" />
		<monster_usage_strike mount_id="elephant" is_heavy="True" is_left_stance="False" direction="back_left" body_part="chest" impact="5" action="act_rider_only_fall_left_back_heavy" />
		<!-- mount_id "war_elephant" -->
		<monster_usage_strike mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="front_right" body_part="chest" impact="5" action="act_rider_only_fall_right_front" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="front_left" body_part="chest" impact="5" action="act_rider_only_fall_left_front" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="back_right" body_part="chest" impact="5" action="act_rider_only_fall_right_back" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="back_left" body_part="chest" impact="5" action="act_rider_only_fall_left_back" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="front_right" body_part="chest" impact="5" action="act_rider_only_fall_right_front_heavy" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="front_left" body_part="chest" impact="5" action="act_rider_only_fall_left_front_heavy" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="back_right" body_part="chest" impact="5" action="act_rider_only_fall_right_back_heavy" />
		<monster_usage_strike mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="back_left" body_part="chest" impact="5" action="act_rider_only_fall_left_back_heavy" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match='monster_usage_set[@id="human"]/monster_usage_falls'>
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
		<!-- mount_id "elephant" -->
		<monster_usage_fall mount_id="elephant" is_heavy="False" is_left_stance="False" direction="right" body_part="none" death_type="other" action="act_fall_rider_forward_left" />
		<monster_usage_fall mount_id="elephant" is_heavy="False" is_left_stance="False" direction="left" body_part="none" death_type="other" action="act_fall_rider_forward_right" />
		<monster_usage_fall mount_id="elephant" is_heavy="True" is_left_stance="False" direction="right" body_part="none" death_type="other" action="act_fall_rider_forward_left" />
		<monster_usage_fall mount_id="elephant" is_heavy="True" is_left_stance="False" direction="left" body_part="none" death_type="other" action="act_fall_rider_forward_right" />
		<monster_usage_fall mount_id="elephant" is_heavy="True" is_left_stance="False" direction="front" body_part="none" death_type="other" action="act_fall_rider_back" />
		<monster_usage_fall mount_id="elephant" is_heavy="False" is_left_stance="False" direction="front" body_part="none" death_type="other" action="act_fall_rider_back" />
		<monster_usage_fall mount_id="elephant" is_heavy="False" is_left_stance="False" direction="back" body_part="none" death_type="other" action="act_fall_rider_forward_right_slow" />
		<monster_usage_fall mount_id="elephant" is_heavy="True" is_left_stance="False" direction="back" body_part="none" death_type="other" action="act_fall_rider_forward_right_slow" />
		<!-- mount_id "war_elephant" -->
		<monster_usage_fall mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="right" body_part="none" death_type="other" action="act_fall_rider_forward_left" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="left" body_part="none" death_type="other" action="act_fall_rider_forward_right" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="right" body_part="none" death_type="other" action="act_fall_rider_forward_left" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="left" body_part="none" death_type="other" action="act_fall_rider_forward_right" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="front" body_part="none" death_type="other" action="act_fall_rider_back" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="front" body_part="none" death_type="other" action="act_fall_rider_back" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="False" is_left_stance="False" direction="back" body_part="none" death_type="other" action="act_fall_rider_forward_right_slow" />
		<monster_usage_fall mount_id="war_elephant" is_heavy="True" is_left_stance="False" direction="back" body_part="none" death_type="other" action="act_fall_rider_forward_right_slow" />
		</xsl:copy>
	</xsl:template>

</xsl:stylesheet>
