"""Build slower, weight-bearing in-place elephant turns in the open Blender file.

Run inside Blender.  The source actions are left untouched; this creates
Clean60_TurnLeft_REALISM_TEST and Clean60_TurnRight_REALISM_TEST for review.
"""

import math

import bpy
from mathutils import Matrix, Quaternion, Vector


RIG_NAME = "__CLEAN60_Rig"
IDLE_NAME = "Clean60_Idle_FIX"
FRAME_END = 72
TURN_DEGREES = 30.0

LEGS = {
    "LF": {
        "upper": "RigLFLeg1_00",
        "lower": "RigLFLeg2_01",
        "ankle": "RigLFLegAnkle_027",
    },
    "RF": {
        "upper": "RigRFLeg1_089",
        "lower": "RigRFLeg2_090",
        "ankle": "RigRFLegAnkle_091",
    },
    "LH": {
        "upper": "RigLBLeg1_04",
        "lower": "RigLBLeg2_05",
        "ankle": "RigLBLegAnkle_06",
    },
    "RH": {
        "upper": "RigRBLeg1_013",
        "lower": "RigRBLeg2_014",
        "ankle": "RigRBLegAnkle_015",
    },
}

HEAD_CHAIN = ("RigNeck1_037", "RigNeck2_038", "RigHead_039")
TRUNK_CHAIN = tuple(f"RigTrunk{i}_{71 + i:03d}" for i in range(1, 13))


def smoothstep(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def action_channelbags(action):
    for slot in action.slots:
        for layer in action.layers:
            for strip in layer.strips:
                channelbag = strip.channelbag(slot)
                if channelbag is not None:
                    yield channelbag


def stretch_action(action, source_end, target_end):
    scale = target_end / source_end
    for channelbag in action_channelbags(action):
        for curve in channelbag.fcurves:
            for key in curve.keyframe_points:
                key.co.x *= scale
                key.handle_left.x *= scale
                key.handle_right.x *= scale


def assign_action(rig, action):
    animation_data = rig.animation_data_create()
    animation_data.action = action
    if action.slots:
        animation_data.action_slot = action.slots[0]


def key_pose_bone(bone, frame):
    bone.keyframe_insert("location", frame=frame, group=bone.name)
    if bone.rotation_mode == "QUATERNION":
        bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)
    else:
        bone.keyframe_insert("rotation_euler", frame=frame, group=bone.name)
    bone.keyframe_insert("scale", frame=frame, group=bone.name)


def rotate_pose_bone_world_z(bone, angle):
    if abs(angle) < 1.0e-8:
        return
    matrix = bone.matrix.copy()
    origin = matrix.translation.copy()
    around_head = (
        Matrix.Translation(origin)
        @ Matrix.Rotation(angle, 4, "Z")
        @ Matrix.Translation(-origin)
    )
    bone.matrix = around_head @ matrix


def world_point(rig, point):
    return rig.matrix_world @ point


def rotate_about(point, pivot, angle):
    rotation = Matrix.Rotation(angle, 4, "Z")
    return pivot + rotation @ (point - pivot)


def key_object_transform(obj, frame):
    obj.keyframe_insert("location", frame=frame)
    obj.keyframe_insert("rotation_quaternion", frame=frame)


def make_empty(name):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.18
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_turn(rig, idle, name, direction):
    old_test = bpy.data.actions.get(name)
    if old_test is not None:
        bpy.data.actions.remove(old_test)

    action = idle.copy()
    action.name = name
    stretch_action(action, 40.0, float(FRAME_END))
    assign_action(rig, action)

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = FRAME_END
    scene.frame_set(0)
    bpy.context.view_layer.update()

    root = rig.pose.bones["_rootJoint"]

    # Preserve the untouched idle basis for the bones we layer motion onto.
    layered = ("_rootJoint",) + HEAD_CHAIN + TRUNK_CHAIN
    base_basis = {}
    for frame in range(FRAME_END + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        base_basis[frame] = {
            bone_name: rig.pose.bones[bone_name].matrix_basis.copy()
            for bone_name in layered
            if bone_name in rig.pose.bones
        }

    scene.frame_set(0)
    bpy.context.view_layer.update()

    # Initial foot, knee and ankle orientation in world space.
    initial = {}
    for key, names in LEGS.items():
        upper = rig.pose.bones[names["upper"]]
        lower = rig.pose.bones[names["lower"]]
        ankle = rig.pose.bones[names["ankle"]]
        hip = world_point(rig, upper.head)
        knee = world_point(rig, lower.head)
        foot = world_point(rig, ankle.head)

        line = foot - hip
        if line.length_squared > 1.0e-8:
            projected = hip + line * ((knee - hip).dot(line) / line.length_squared)
            bend = knee - projected
        else:
            bend = Vector((1.0, 0.0, 0.0))
        if bend.length < 0.03:
            # The elephant's legs are close to straight. Force a stable outward
            # bend hint rather than allowing the IK knee to flip planes.
            bend = Vector((1.0 if foot.x >= 0.0 else -1.0, 0.0, 0.15))
        bend.normalize()

        initial[key] = {
            "foot": foot,
            "knee": knee,
            "pole": knee + bend * 2.5,
            "rotation": (rig.matrix_world @ ankle.matrix).to_quaternion(),
        }

    pivot = sum((entry["foot"] for entry in initial.values()), Vector()) / 4.0
    pivot.z = 0.0

    # One foot at a time. Left/right versions are exact anatomical mirrors.
    if direction > 0:
        order = ("LF", "RH", "RF", "LH")
    else:
        order = ("RF", "LH", "LF", "RH")
    intervals = ((5, 18), (22, 35), (39, 52), (56, 69))
    schedules = dict(zip(order, intervals))

    targets = {}
    poles = {}
    constraints = []
    temp_actions = []
    total_angle = math.radians(TURN_DEGREES) * direction

    for key, names in LEGS.items():
        target = make_empty(f"__TURN_{name}_{key}_TARGET")
        target.rotation_mode = "QUATERNION"
        pole = make_empty(f"__TURN_{name}_{key}_POLE")
        targets[key] = target
        poles[key] = pole

        lower = rig.pose.bones[names["lower"]]
        ik = lower.constraints.new("IK")
        ik.name = "__ELEPHANT_TURN_IK"
        ik.target = target
        ik.pole_target = pole
        ik.chain_count = 2
        ik.iterations = 128
        ik.use_tail = True
        constraints.append((lower, ik))

        ankle = rig.pose.bones[names["ankle"]]
        copy_rotation = ankle.constraints.new("COPY_ROTATION")
        copy_rotation.name = "__ELEPHANT_TURN_FOOT_ROT"
        copy_rotation.target = target
        copy_rotation.target_space = "WORLD"
        copy_rotation.owner_space = "WORLD"
        copy_rotation.mix_mode = "REPLACE"
        constraints.append((ankle, copy_rotation))

    # Key target and pole trajectories before baking the constrained rig.
    for frame in range(FRAME_END + 1):
        body_t = smoothstep((frame - 2.0) / (FRAME_END - 4.0))
        body_angle = total_angle * body_t

        for key in LEGS:
            start, end = schedules[key]
            step_linear = (frame - start) / (end - start)
            step_t = smoothstep(step_linear)
            lift = math.sin(math.pi * max(0.0, min(1.0, step_linear)))

            source = initial[key]["foot"]
            destination = rotate_about(source, pivot, total_angle)
            location = source.lerp(destination, step_t)

            # Outside feet travel farther and lift a little more. Elephant feet
            # stay low; high arcs make the motion look horse-like.
            outside = (source.x * direction) < 0.0
            location.z += lift * (0.13 if outside else 0.09)
            targets[key].location = location
            targets[key].rotation_quaternion = (
                Quaternion((0.0, 0.0, 1.0), total_angle * step_t)
                @ initial[key]["rotation"]
            )
            key_object_transform(targets[key], frame)

            poles[key].location = rotate_about(initial[key]["pole"], pivot, body_angle)
            poles[key].rotation_mode = "QUATERNION"
            poles[key].rotation_quaternion = Quaternion()
            key_object_transform(poles[key], frame)

    # Add the mass motion to the idle action under the IK constraints.
    for frame in range(FRAME_END + 1):
        scene.frame_set(frame)
        for bone_name, basis in base_basis[frame].items():
            rig.pose.bones[bone_name].matrix_basis = basis.copy()
        bpy.context.view_layer.update()

        body_t = smoothstep((frame - 2.0) / (FRAME_END - 4.0))
        body_angle = total_angle * body_t

        # Shift away from the foot currently in the air, keeping the centre of
        # mass over the three-foot support triangle.
        shift = Vector((0.0, 0.0, 0.0))
        vertical = 0.0
        for key, (start, end) in schedules.items():
            phase = (frame - start) / (end - start)
            if 0.0 < phase < 1.0:
                weight = math.sin(math.pi * phase)
                foot_vector = initial[key]["foot"] - pivot
                horizontal = Vector((foot_vector.x, foot_vector.y, 0.0))
                if horizontal.length > 1.0e-5:
                    shift -= horizontal.normalized() * 0.065 * weight
                vertical -= 0.018 * weight

        rotation_z = Matrix.Rotation(body_angle, 4, "Z")
        forward_axis = rotation_z @ Vector((0.0, -1.0, 0.0))
        lean = math.radians(1.15) * direction * math.sin(math.pi * body_t)
        rotation_lean = Matrix.Rotation(lean, 4, forward_axis)
        root.matrix = Matrix.Translation(shift + Vector((0.0, 0.0, vertical))) @ rotation_lean @ rotation_z @ root.matrix
        key_pose_bone(root, frame)
        bpy.context.view_layer.update()

        # The head anticipates the turn while the trunk lags slightly behind.
        lead = math.radians(6.0) * direction
        for bone_name, fraction in zip(HEAD_CHAIN, (0.34, 0.33, 0.33)):
            bone = rig.pose.bones.get(bone_name)
            if bone is not None:
                rotate_pose_bone_world_z(bone, lead * fraction)
                key_pose_bone(bone, frame)
                bpy.context.view_layer.update()

        lag_envelope = 0.45 + 0.55 * math.sin(math.pi * body_t)
        for index, bone_name in enumerate(TRUNK_CHAIN, 1):
            bone = rig.pose.bones.get(bone_name)
            if bone is None:
                continue
            per_bone = -direction * math.radians(0.10 + 0.018 * index) * lag_envelope
            rotate_pose_bone_world_z(bone, per_bone)
            key_pose_bone(bone, frame)
            bpy.context.view_layer.update()

    # Bake the evaluated IK result into ordinary pose keys suitable for FBX.
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.nla.bake(
        frame_start=0,
        frame_end=FRAME_END,
        step=1,
        only_selected=False,
        visual_keying=True,
        clear_constraints=True,
        clear_parents=False,
        use_current_action=True,
        clean_curves=False,
        bake_types={"POSE"},
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # Remove temporary targets and their orphaned animation datablocks.
    for obj in tuple(targets.values()) + tuple(poles.values()):
        if obj.animation_data and obj.animation_data.action:
            temp_actions.append(obj.animation_data.action)
        bpy.data.objects.remove(obj, do_unlink=True)
    for temp_action in temp_actions:
        if temp_action.users == 0:
            bpy.data.actions.remove(temp_action)

    # Smooth baked curves without allowing overshoot at contact poses.
    for channelbag in action_channelbags(action):
        for curve in channelbag.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "BEZIER"
                key.handle_left_type = "AUTO_CLAMPED"
                key.handle_right_type = "AUTO_CLAMPED"

    return action


def main():
    rig = bpy.data.objects[RIG_NAME]
    idle = bpy.data.actions[IDLE_NAME]
    old_action = rig.animation_data.action if rig.animation_data else None
    old_slot = getattr(rig.animation_data, "action_slot", None) if rig.animation_data else None
    old_frame = bpy.context.scene.frame_current
    old_start = bpy.context.scene.frame_start
    old_end = bpy.context.scene.frame_end

    results = []
    try:
        results.append(make_turn(rig, idle, "Clean60_TurnLeft_REALISM_TEST", +1))
        results.append(make_turn(rig, idle, "Clean60_TurnRight_REALISM_TEST", -1))
    finally:
        if old_action is not None:
            assign_action(rig, old_action)
            if old_slot is not None:
                try:
                    rig.animation_data.action_slot = old_slot
                except RuntimeError:
                    pass
        bpy.context.scene.frame_start = old_start
        bpy.context.scene.frame_end = old_end
        bpy.context.scene.frame_set(old_frame)

    global result
    result = {
        "status": "created",
        "actions": [action.name for action in results],
        "ranges": [[float(value) for value in action.frame_range] for action in results],
    }


main()
