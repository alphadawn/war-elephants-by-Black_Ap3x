<?xml version="1.0" encoding="utf-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
	<xsl:output omit-xml-declaration="yes" />

	<!--
	  THE ELEPHANTS IN THE ASERAI TROOP TREE, 2026-09-15.

	  The game runs this over every troop merged before War Elephants (the base
	  game's included) because it sits beside spnpccharacters_elephant.xml, which
	  SubModule.xml registers (TaleWorlds.ObjectSystem, MBObjectManager: a module's
	  <name>.xslt is applied to the merged XML before its own <name>.xml is merged).
	  Vanilla troops are extended in place, not replaced.

	    Aserai Mamluke Cavalry (L21)  ->  War Elephant Rider (L26, empty howdah)
	        -> Archer / Mixed / Javelin Howdah Elephant (L31)
	    Aserai Veteran Faris (L26)    ->  Elephant Killer (L31, lamellar armour)

	  Each keeps its own vanilla upgrade too (Mamluke Heavy Cavalry, Vanguard
	  Faris). Upgrading onto an elephant uses up a War Elephant from the party's
	  inventory (upgrade_requires="ItemCategory.war_elephant" on our troops).

	  The Eagle Rising edition replaces this file with a copy that changes nothing
	  (variants/ER_war-elephants/ModuleData/spnpccharacters_elephant.xslt).
	-->

	<xsl:template match="@*|node()">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="NPCCharacter[@id='aserai_mameluke_cavalry']/upgrade_targets">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
			<upgrade_target id="NPCCharacter.war_elephant_rider" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match="NPCCharacter[@id='aserai_veteran_faris']/upgrade_targets">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
			<upgrade_target id="NPCCharacter.we_elephant_killer" />
		</xsl:copy>
	</xsl:template>

</xsl:stylesheet>
