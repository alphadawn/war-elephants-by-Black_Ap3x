<?xml version="1.0" encoding="utf-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
	<xsl:output omit-xml-declaration="yes" />

	<!--
	  DO NOT HAND EDIT. Regenerate with tools/rider_animations.py.

	  Binds our 83 act_elephant_* types to rider clips by patching
	  vanilla as_human_warrior (4699 rows) in place rather than
	  replacing it. A mounted rider takes his pose from the row in
	  that set matching the action the MOUNT is playing.

	  Declaring our own as_human_warrior REPLACES vanilla's, and that
	  set is the root of the whole human tree, as_human_map included,
	  which the campaign map party icon derives from. We used to copy
	  all 4699 rows verbatim; an xslt beside a ModuleData xml patches
	  the MERGED document instead, so vanilla stays authoritative and
	  human animation no longer needs re-copying after a game patch.

	  Alliance.Wargs does the same for its warg. Ours appends inside
	  the transform rather than relying on a partial merging.

	  Slots: adder=rider_elephant_walk, attack=rider_elephant_walk, canter=rider_elephant_run, fall=rider_fall_right, gallop=rider_elephant_run, idle=rider_elephant_idle, impact=rider_elephant_walk, jump=rider_elephant_walk, kneel=rider_elephant_walk, look=rider_elephant_walk, stand=rider_elephant_idle, stop=rider_elephant_walk, trot=rider_elephant_run, turn=rider_elephant_walk, walk=rider_elephant_walk, walk_back=rider_elephant_walk
	-->

	<xsl:template match="@*|node()">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:template>

	<xsl:template match='action_set[@id="as_human_warrior"]'>
		<xsl:copy>
			<xsl:copy-of select="@*" />
			<xsl:copy-of select="*" />
			<action type="act_elephant_attack_stand" animation="rider_elephant_walk" />
			<action type="act_elephant_attack_running" animation="rider_elephant_walk" />
			<action type="act_elephant_stand_for_movement_data" animation="rider_elephant_idle" />
			<action type="act_elephant_stand_1" animation="rider_elephant_idle" />
			<action type="act_elephant_stand_2" animation="rider_elephant_idle" />
			<action type="act_elephant_idle_1" animation="rider_elephant_idle" />
			<action type="act_elephant_riderless_idle_1" animation="rider_elephant_idle" />
			<action type="act_elephant_kneel_down" animation="rider_elephant_walk" />
			<action type="act_elephant_kneel_up" animation="rider_elephant_walk" />
			<action type="act_elephant_idle_2" animation="rider_elephant_idle" />
			<action type="act_elephant_rear" animation="rider_elephant_walk" />
			<action type="act_elephant_rear_damaged" animation="rider_elephant_walk" />
			<action type="act_elephant_kick" animation="rider_elephant_walk" />
			<action type="act_elephant_rider_walk_forward_adder" animation="rider_elephant_walk" />
			<action type="act_elephant_hit_object" animation="rider_elephant_walk" />
			<action type="act_elephant_hit_object_while_falling" animation="rider_elephant_walk" />
			<action type="act_elephant_gallop_acceleration_head" animation="rider_elephant_walk" />
			<action type="act_elephant_forward_walk_stand" animation="rider_elephant_walk" />
			<action type="act_elephant_forward_walk" animation="rider_elephant_walk" />
			<action type="act_elephant_forward_walk_strafe_right" animation="rider_elephant_walk" />
			<action type="act_elephant_forward_walk_strafe_left" animation="rider_elephant_walk" />
			<action type="act_elephant_forward_trot_stand" animation="rider_elephant_run" />
			<action type="act_elephant_forward_trot" animation="rider_elephant_run" />
			<action type="act_elephant_forward_trot_strafe_right" animation="rider_elephant_run" />
			<action type="act_elephant_forward_trot_strafe_left" animation="rider_elephant_run" />
			<action type="act_elephant_forward_canter_stand" animation="rider_elephant_run" />
			<action type="act_elephant_forward_canter" animation="rider_elephant_run" />
			<action type="act_elephant_forward_canter_strafe_right" animation="rider_elephant_run" />
			<action type="act_elephant_forward_canter_strafe_left" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_left_foot_stand" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_left_foot" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_left_foot_strafe_right" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_left_foot_strafe_left" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_right_foot_stand" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_right_foot" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_right_foot_strafe_right" animation="rider_elephant_run" />
			<action type="act_elephant_forward_gallop_right_foot_strafe_left" animation="rider_elephant_run" />
			<action type="act_elephant_turn_right" animation="rider_elephant_walk" />
			<action type="act_elephant_turn_left" animation="rider_elephant_walk" />
			<action type="act_elephant_backward_walk_stand" animation="rider_elephant_walk" />
			<action type="act_elephant_backward_walk" animation="rider_elephant_walk" />
			<action type="act_elephant_backward_walk_strafe_right" animation="rider_elephant_walk" />
			<action type="act_elephant_backward_walk_strafe_left" animation="rider_elephant_walk" />
			<action type="act_elephant_strike_back" animation="rider_elephant_walk" />
			<action type="act_elephant_strike_front" animation="rider_elephant_walk" />
			<action type="act_elephant_strike_back_while_moving" animation="rider_elephant_walk" />
			<action type="act_elephant_strike_front_while_moving" animation="rider_elephant_walk" />
			<action type="act_elephant_strafe_right" animation="rider_elephant_walk" />
			<action type="act_elephant_strafe_left" animation="rider_elephant_walk" />
			<action type="act_elephant_turn_right_head" animation="rider_elephant_walk" />
			<action type="act_elephant_walk_turn_right_head" animation="rider_elephant_walk" />
			<action type="act_elephant_trot_turn_right_head" animation="rider_elephant_walk" />
			<action type="act_elephant_canter_turn_right_head" animation="rider_elephant_walk" />
			<action type="act_elephant_gallop_turn_right_head" animation="rider_elephant_walk" />
			<action type="act_elephant_turn_left_head" animation="rider_elephant_walk" />
			<action type="act_elephant_walk_turn_left_head" animation="rider_elephant_walk" />
			<action type="act_elephant_trot_turn_left_head" animation="rider_elephant_walk" />
			<action type="act_elephant_canter_turn_left_head" animation="rider_elephant_walk" />
			<action type="act_elephant_gallop_turn_left_head" animation="rider_elephant_walk" />
			<action type="act_elephant_quick_stop" animation="rider_elephant_walk" />
			<action type="act_elephant_quick_stop_when_fast" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_start" animation="rider_elephant_walk" />
			<action type="act_elephant_dash" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_forward" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_forward_loop" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_forward_end" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_forward_end_hard" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_high" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_high_loop" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_high_end" animation="rider_elephant_walk" />
			<action type="act_elephant_jump_high_end_hard" animation="rider_elephant_walk" />
			<action type="act_elephant_fall_right" animation="rider_fall_right" />
			<action type="act_elephant_fall_left" animation="rider_fall_right" />
			<action type="act_elephant_fall_right_continue" animation="rider_fall_right" />
			<action type="act_elephant_fall_left_continue" animation="rider_fall_right" />
			<action type="act_elephant_fall_roll" animation="rider_fall_right" />
			<action type="act_elephant_fall_roll_continue" animation="rider_fall_right" />
			<action type="act_elephant_fall_backwards" animation="rider_fall_right" />
			<action type="act_elephant_fall_backwards_continue" animation="rider_fall_right" />
			<action type="act_elephant_fall_slow_right" animation="rider_fall_right" />
			<action type="act_elephant_fall_slow_right_continue" animation="rider_fall_right" />
			<action type="act_elephant_fall_slow_left" animation="rider_fall_right" />
			<action type="act_elephant_fall_slow_left_continue" animation="rider_fall_right" />
		</xsl:copy>
	</xsl:template>

</xsl:stylesheet>
