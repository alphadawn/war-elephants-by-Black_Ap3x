"""Re-export the elephant mesh with its skin bound in the pose its skeleton rests in.

WHY
---
Found 2026-09-11, by the user, in the Kit viewer: the elephant's mesh sat well
below its own skeleton, and in game the feet sank and the body moved janky.

The mesh FBX carried two different poses:

    bone Lcl (what the Kit compiles into the skeleton's REST)   standing idle
        feet z 0.000, pelvis 3.008
    skin bind (cluster TransformLink, where the mesh was BOUND)  Blender's rest
        front-left foot z -1.207, pelvis 2.410

The engine skins against the rest, so the mesh was drawn in its old bind pose
under a standing skeleton, and deformed from the wrong starting point once it
moved. Blender's rest for this rig is odd -- RigRoot_02 carries an unkeyed 90
degree base rotation and one front foot sits 1.2 m under the floor -- and the
previous export, done by hand, posed the rig at idle without re-binding the mesh.

WHAT THIS DOES
--------------
On COPIES of __CLEAN60_Rig and its mesh, so the working rig and all 21 actions
are untouched:

  1. find the Clean60_Idle_FIX frame whose pose reproduces the COMPILED skeleton
     (tools/elephant_compiled_skeleton.json) -- to the millimetre, or stop
  2. bake the mesh into that pose (apply its armature modifier)
  3. make that pose the armature's rest (Apply Pose as Rest)
  4. re-bind: bind = rest = geometry, so nothing can disagree
  5. export with the settings the working clips use
  6. verify the NEW file against the OLD one: every bone's Lcl identical (so the
     skeleton compiles the same and the imported clips stay valid), and the skin
     bind now matching the rest; only then back up the old file and replace it

Run it in the LIVE Blender session through the MCP bridge. Never headless.

  python tools/elephant_dump_compiled_skeleton.py          (system Python, first)
  then exec this file in Blender; it sets `result`.
"""
import json
import math
import os
import shutil
import sys
import time

import bpy
from mathutils import Matrix, Vector

# The project folder, found from this file. A script sent to a live Blender as text has no
# __file__: set WAR_ELEPHANTS_ROOT to the project folder for that.
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
sys.path.insert(0, ROOT + "/tools")
from fbx_read import read as fbx_read                          # noqa: E402

COMPILED = ROOT + "/tools/elephant_compiled_skeleton.json"
OUT = ROOT + "/art/bannerlord_export_reworked/war_elephant/mesh/war_elephant_body.fbx"
TMP = ROOT + "/art/bannerlord_export_reworked/war_elephant/mesh/_rebind_candidate.fbx"
SRC_RIG, ACTION = "__CLEAN60_Rig", "Clean60_Idle_FIX"
ARM_NAME, MESH_NAME = "elephant_skeleton.001", "war_elephant_body"
MAT_NAME = "africanelephant_main_material_002"
FEET = ("RigLFLegFoot_092", "RigRFLegFoot_093", "RigLBLegFoot_094", "RigRBLegFoot_095")

report = {}
scn = bpy.context.scene
src = bpy.data.objects[SRC_RIG]
src_mesh = next(o for o in src.children if o.type == 'MESH')
ad = src.animation_data
_keep = {"action": ad.action, "slot": ad.action_slot if ad.action else None,
         "frame": scn.frame_current,
         "active": bpy.context.view_layer.objects.active,
         "selected": list(bpy.context.selected_objects)}
made = []
made_mats = []
renamed = []            # (datablock, original name), restored on the way out


def _free_name(collection, name):
    """Move any datablock already called `name` aside, and remember it."""
    holder = collection.get(name)
    if holder is not None:
        renamed.append((holder, holder.name))
        holder.name = name + "__rebind_stash"


def _cleanup():
    for mat in made_mats:
        try:
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        except ReferenceError:
            pass
    for o in made:
        try:
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data is not None and data.users == 0:
                (bpy.data.armatures if isinstance(data, bpy.types.Armature)
                 else bpy.data.meshes).remove(data)
        except ReferenceError:
            pass
    for holder, name in renamed:
        try:
            holder.name = name
        except ReferenceError:
            pass
    ad.action = _keep["action"]
    if _keep["action"] is not None and _keep["slot"] is not None:
        ad.action_slot = _keep["slot"]
    scn.frame_set(_keep["frame"])
    for o in bpy.context.view_layer.objects:
        o.select_set(o in _keep["selected"])
    bpy.context.view_layer.objects.active = _keep["active"]


try:
    # ----------------------------------------------------------------------
    # 1. the pose the compiled skeleton rests in
    data = json.load(open(COMPILED, encoding="utf-8"))

    def _m(r):
        return Matrix(((r[0], r[4], r[8], r[12]), (r[1], r[5], r[9], r[13]),
                       (r[2], r[6], r[10], r[14]), (0, 0, 0, 1)))

    W = []
    for b in data["bones"]:
        W.append(W[b["parent"]] @ _m(b["rest"]) if b["parent"] >= 0 else _m(b["rest"]))
    compiled = {b["name"]: W[i] for i, b in enumerate(data["bones"])}
    missing = [n for n in compiled if n not in src.pose.bones]
    assert not missing, "compiled bones missing from %s: %s" % (SRC_RIG, missing)

    # which mapping takes Blender's frame to the engine's -- measured, not assumed
    MAPS = {"Rz180": Matrix.Rotation(math.pi, 4, 'Z'), "identity": Matrix.Identity(4),
            "mirrorY": Matrix.Scale(-1, 4, (0, 1, 0)), "mirrorX": Matrix.Scale(-1, 4, (1, 0, 0))}
    act = bpy.data.actions[ACTION]
    ad.action = act
    if act.slots:
        ad.action_slot = act.slots[0]
    # Match on the bones that DEFORM the mesh. Helpers that deform nothing may
    # legitimately have moved since the last export -- RigSeat was raised 16 cm on
    # 2026-09-10 -- and they are snapped back to the compiled skeleton below.
    deforming = [n for n in compiled if src.data.bones[n].use_deform]
    best = (9e9, None, None)
    for f in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        scn.frame_set(f)
        bpy.context.view_layer.update()
        for k, M in MAPS.items():
            e = max((M @ (src.matrix_world @ src.pose.bones[n].matrix)).to_translation()
                    .__sub__(compiled[n].to_translation()).length for n in deforming)
            if e < best[0]:
                best = (e, f, k)
    err, frame, mapk = best
    report["pose_frame"], report["engine_from_blender"] = frame, mapk
    report["pose_match_error_m"] = round(err, 6)
    assert err < 0.002, (
        "no %s frame reproduces the compiled skeleton (best %.4f m at frame %s): "
        "the rig's base pose may have been disturbed" % (ACTION, err, frame))
    scn.frame_set(frame)
    bpy.context.view_layer.update()

    # ----------------------------------------------------------------------
    # 2. copies, posed exactly as the source is now
    # The Kit names the skeleton from the armature node AND its attribute, which
    # Blender takes from the object and the armature data respectively; the old
    # file has "elephant_skeleton.001" for both, and action_sets.xml hardcodes it.
    _free_name(bpy.data.objects, ARM_NAME)
    _free_name(bpy.data.objects, MESH_NAME)
    _free_name(bpy.data.armatures, ARM_NAME)
    rig = src.copy()
    rig.data = src.data.copy()
    rig.data.name = ARM_NAME
    rig.animation_data_clear()
    rig.name = ARM_NAME
    assert rig.name == ARM_NAME and rig.data.name == ARM_NAME, "could not claim the name"
    scn.collection.objects.link(rig)
    made.append(rig)
    for pb in rig.pose.bones:
        pb.matrix_basis = src.pose.bones[pb.name].matrix_basis.copy()
    bpy.context.view_layer.update()

    # Snap non-deforming helpers onto the compiled skeleton, ON THE COPY ONLY, so
    # the exported skeleton is the one already imported and every clip bound to it
    # stays valid. A DEFORMING bone that disagrees is a real problem: stop.
    to_blender = rig.matrix_world.inverted() @ MAPS[mapk].inverted()
    snapped = {}
    for n in sorted(compiled, key=lambda x: [b["name"] for b in data["bones"]].index(x)):
        pb = rig.pose.bones[n]
        want = to_blender @ compiled[n]
        off = (pb.matrix.to_translation() - want.to_translation()).length
        if off > 0.002:
            assert not rig.data.bones[n].use_deform, (
                "deforming bone %s is %.4f m off the compiled skeleton" % (n, off))
            pb.matrix = want
            bpy.context.view_layer.update()
            snapped[n] = round(off, 4)
    report["helpers_snapped_to_compiled_m"] = snapped
    mesh = src_mesh.copy()
    mesh.data = src_mesh.data.copy()
    mesh.name = MESH_NAME
    scn.collection.objects.link(mesh)
    made.append(mesh)
    mesh.parent = rig
    mesh.matrix_parent_inverse = src_mesh.matrix_parent_inverse.copy()
    arm_mods = [md for md in mesh.modifiers if md.type == 'ARMATURE']
    assert len(arm_mods) == 1, "expected one armature modifier, got %d" % len(arm_mods)
    others = [md.type for md in mesh.modifiers if md.type != 'ARMATURE']
    assert not others, "unexpected modifiers on the mesh: %s" % others
    assert not mesh.data.shape_keys, "shape keys would block applying the modifier"
    arm_mods[0].object = rig
    bpy.context.view_layer.update()
    worst_pose = max((rig.pose.bones[n].matrix.to_translation()
                      - src.pose.bones[n].matrix.to_translation()).length
                     for n in compiled if n not in snapped)
    assert worst_pose < 1e-5, "the copy is not posed like the source (%.6f)" % worst_pose

    # material under the name the module expects
    m0 = mesh.material_slots[0].material if mesh.material_slots else None
    if m0 is not None and m0.name != MAT_NAME:
        existing = bpy.data.materials.get(MAT_NAME)
        if existing is None:
            existing = m0.copy()
            existing.name = MAT_NAME
            made_mats.append(existing)
            report["material_renamed_from"] = m0.name
        mesh.material_slots[0].material = existing
    report["material"] = mesh.material_slots[0].material.name if mesh.material_slots else None

    # ----------------------------------------------------------------------
    # 3. bake the mesh into the pose, 4. make the pose the rest, re-bind
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = mesh
    mesh.select_set(True)
    groups_before = [g.name for g in mesh.vertex_groups]
    bpy.ops.object.modifier_apply(modifier=arm_mods[0].name)
    assert [g.name for g in mesh.vertex_groups] == groups_before, "vertex groups changed"

    mesh.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    md = mesh.modifiers.new("Armature", 'ARMATURE')
    md.object = rig
    bpy.context.view_layer.update()

    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(dg)
    me = ev.to_mesh()
    moved = max((me.vertices[i].co - v.co).length for i, v in enumerate(mesh.data.vertices))
    zmin = min((mesh.matrix_world @ v.co).z for v in mesh.data.vertices)
    ev.to_mesh_clear()
    report["mesh_moves_at_new_rest_m"] = round(moved, 7)
    report["mesh_lowest_point_z"] = round(zmin, 4)
    assert moved < 1e-4, "bind != rest after the re-bind (%.5f m)" % moved
    rest_err = max((rig.matrix_world @ rig.data.bones[n].matrix_local).to_translation()
                   .__sub__((MAPS[mapk].inverted() @ cw).to_translation()).length
                   for n, cw in compiled.items())
    report["new_rest_vs_compiled_m"] = round(rest_err, 6)
    assert rest_err < 0.002, "the new rest drifted from the compiled skeleton"
    report["feet_rest_z"] = {n: round((rig.matrix_world @ rig.data.bones[n].matrix_local)
                                      .to_translation().z, 4) for n in FEET}

    # ----------------------------------------------------------------------
    # 5. export, with the settings the working clips were exported with
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=TMP, use_selection=True, object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False, add_leaf_bones=False, use_armature_deform_only=False,
        bake_anim=False, global_scale=1.0, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Z", axis_up="Y", path_mode='AUTO', embed_textures=False)

    # ----------------------------------------------------------------------
    # 6. verify the candidate against the file it replaces
    def _s(v):
        return v.decode('utf-8', 'replace') if isinstance(v, bytes) else v

    def _scan(path):
        _v, nodes = fbx_read(path)
        models, lcl, clus, links, mats, nverts = {}, {}, {}, [], [], 0

        def walk(ns):
            nonlocal nverts
            for n in ns:
                if n.name == 'Model' and len(n.props) >= 3:
                    name = _s(n.props[1]).replace('\x00\x01', '|').split('|')[0]
                    models[n.props[0]] = (name, _s(n.props[2]))
                    p70, d = n.find('Properties70'), {}
                    if p70:
                        for c in p70.children:
                            k = _s(c.props[0]) if c.props else ''
                            if k.startswith('Lcl '):
                                d[k] = [x for x in c.props if isinstance(x, float)][-3:]
                    lcl[name] = d
                if n.name == 'Deformer' and len(n.props) >= 3 and _s(n.props[2]) == 'Cluster':
                    tl = n.find('TransformLink')
                    if tl:
                        clus[n.props[0]] = list(tl.props[0])
                if n.name == 'Material' and len(n.props) >= 2:
                    mats.append(_s(n.props[1]).replace('\x00\x01', '|').split('|')[0])
                if n.name == 'Geometry' and n.find('Vertices') is not None:
                    nverts += len(n.find('Vertices').props[0]) // 3
                if n.name == 'C' and len(n.props) >= 3:
                    links.append((n.props[1], n.props[2]))
                walk(n.children)
        walk(nodes)
        bind = {}
        for a, b in links:
            if a in clus and b in models:
                bind[models[b][0]] = clus[a]
            elif b in clus and a in models:
                bind[models[a][0]] = clus[b]
        return {"models": [v for v in models.values()], "lcl": lcl, "bind": bind,
                "mats": mats, "verts": nverts}

    def _local(d):
        t = d.get('Lcl Translation', [0, 0, 0])
        r = [math.radians(v) for v in d.get('Lcl Rotation', [0, 0, 0])]
        s = d.get('Lcl Scaling', [1, 1, 1])
        R = (Matrix.Rotation(r[2], 4, 'Z') @ Matrix.Rotation(r[1], 4, 'Y')
             @ Matrix.Rotation(r[0], 4, 'X'))
        S = Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        return Matrix.Translation(Vector(t)) @ R @ S

    new, old = _scan(TMP), _scan(OUT)
    new_bones = [n for n, k in new["models"] if k == 'LimbNode']
    old_bones = [n for n, k in old["models"] if k == 'LimbNode']
    assert new_bones == old_bones, "bone names or ORDER changed"
    # every bone AND the armature node itself: its transform scales everything
    lcl_diff = max(max(abs(a - b) for ra, rb in zip(_local(new["lcl"][n]), _local(old["lcl"][n]))
                       for a, b in zip(ra, rb)) for n in new_bones + [ARM_NAME])
    report["bone_lcl_change_vs_old"] = round(lcl_diff, 7)
    assert lcl_diff < 1e-4, (
        "the skeleton would compile differently (%.5f): the imported clips would "
        "no longer match it" % lcl_diff)
    report["nodes"] = [m for m in new["models"] if m[1] != 'LimbNode']
    report["materials"], report["verts"] = new["mats"], new["verts"]
    assert (ARM_NAME, 'Null') in report["nodes"] and (MESH_NAME, 'Mesh') in report["nodes"]
    assert new["mats"] == [MAT_NAME], "material names: %s" % new["mats"]
    assert new["verts"] == old["verts"], "vertex count changed"
    report["bind_heights_m"] = {n: {"old": round(old["bind"][n][13] / 100.0, 3),
                                    "new": round(new["bind"][n][13] / 100.0, 3)}
                                for n in FEET + ("RigPelvis_03",) if n in new["bind"]}
    for n in FEET:
        if n in new["bind"]:
            assert abs(new["bind"][n][13] / 100.0) < 0.02, "%s still bound off the ground" % n

    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    backup = OUT[:-4] + ".pre_rebind_%s.fbx" % stamp
    shutil.copy2(OUT, backup)
    os.replace(TMP, OUT)
    report["backup"], report["wrote"] = backup, OUT
finally:
    if os.path.exists(TMP):
        os.remove(TMP)
    _cleanup()

result = report
