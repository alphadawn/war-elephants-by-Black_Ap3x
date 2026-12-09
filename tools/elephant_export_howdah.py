"""Export the howdah (elephant_howdah/) as a harness mesh the Modding Kit can import.

WHY
---
The howdah the user supplied (elephant_howdah/er_elephant_howda_1a.fbx) is skinned
to our 60-bone skeleton and bound in its rest pose, but it could not go into the Kit
as it was:

  * 25 carpet vertices carried NO bone weights. They stayed where they were bound
    while the elephant moved, and stretched into spikes -- up to 18x on the pad the
    rider sits on, and a jagged corner on the rump in the trunk swipe. They were
    given the blended weights of the nearest weighted vertices on the same piece,
    in the live Blender, by tools/howdah/3_fix_unweighted.py (the vertex list is
    kept in scene["howdah_weight_fix_verts"]). This script checks the result: it
    stops if any vertex is still unweighted. Full sequence: tools/howdah/README.md.
  * 40 vertices carried a 5th weight (3% at most). The engine skins with 4; the
    smallest is dropped here and the rest renormalised.
  * Its armature is named exactly like the elephant's, elephant_skeleton.001.
    Imported with that name, the Kit would register a second skeleton over the
    real one. Native does the same job with throwaway names -- skeletons.tpac
    holds horse_skeleton_notused and camel_skeleton_notused, left by TaleWorlds'
    own saddle and harness imports -- so the armature goes out as
    elephant_skeleton_notused_howdah (the convention our animation FBXs use).

WHAT THIS DOES
--------------
On COPIES of HOWDAH_rig / HOWDAH_mesh (the live objects are not touched):

  1. drop the preview constraints, put the rig in its rest pose
  2. check the mesh does not move at rest (bind = rest = geometry)
  3. cap influences at 4
  4. export with the settings the elephant mesh uses (-Z forward, Y up, scale 1,
     no leaf bones, all 60 bones kept so the order matches the elephant)
  5. verify against the elephant's own FBX: same bones in the same order, every
     bone's Lcl identical (so it sits on the compiled skeleton exactly), every
     skin bind identical to the elephant's for the same bone, both materials,
     no vertex unweighted or over 4 -- only then move it into place

Run it in the LIVE Blender session through the MCP bridge. Never headless.
"""
import math
import os
import sys
from collections import defaultdict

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

BODY_FBX = ROOT + "/art/bannerlord_export_reworked/war_elephant/mesh/war_elephant_body.fbx"
OUT_DIR = ROOT + "/elephant_howdah/for_kit"
OUT = OUT_DIR + "/er_elephant_howdah_1a.fbx"
TMP = OUT_DIR + "/_candidate.fbx"
SRC_RIG, SRC_MESH = "HOWDAH_rig", "HOWDAH_mesh"
ARM_NAME, MESH_NAME = "elephant_skeleton_notused_howdah", "er_elephant_howdah_1a"
MATS = {"er_howdah_1a", "er_howdah_carpet_1a"}
MAX_INFLUENCES = 4

report = {}
rig, mesh = bpy.data.objects[SRC_RIG], bpy.data.objects[SRC_MESH]
_keep = {"active": bpy.context.view_layer.objects.active,
         "selected": list(bpy.context.selected_objects)}
made = []


def _cleanup():
    for o in made:
        try:
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data is not None and data.users == 0:
                (bpy.data.armatures if isinstance(data, bpy.types.Armature)
                 else bpy.data.meshes).remove(data)
        except ReferenceError:
            pass
    for o in bpy.context.view_layer.objects:
        o.select_set(o in _keep["selected"])
    bpy.context.view_layer.objects.active = _keep["active"]


try:
    for name in (ARM_NAME, MESH_NAME):
        assert name not in bpy.data.objects, "an object is already called %s" % name
    os.makedirs(OUT_DIR, exist_ok=True)

    # ----------------------------------------------------------------------
    # 1. copies, rig at rest
    rc = rig.copy()
    rc.data = rig.data.copy()
    rc.animation_data_clear()
    bpy.context.scene.collection.objects.link(rc)
    made.append(rc)
    for pb in rc.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
        pb.matrix_basis = Matrix.Identity(4)
    rc.name = rc.data.name = ARM_NAME

    mc = mesh.copy()
    mc.data = mesh.data.copy()
    bpy.context.scene.collection.objects.link(mc)
    made.append(mc)
    mc.parent = rc
    mc.matrix_parent_inverse = mesh.matrix_parent_inverse.copy()
    arm = [m for m in mc.modifiers if m.type == 'ARMATURE']
    assert len(arm) == 1, "expected one armature modifier, found %d" % len(arm)
    arm[0].object = rc
    mc.name = mc.data.name = MESH_NAME
    bpy.context.view_layer.update()

    # ----------------------------------------------------------------------
    # 2. bind = rest = geometry
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mc.evaluated_get(dg)
    em = ev.to_mesh()
    moved = max((em.vertices[i].co - v.co).length for i, v in enumerate(mc.data.vertices))
    ev.to_mesh_clear()
    report["mesh_moves_at_rest_m"] = round(moved, 7)
    assert moved < 1e-4, "the howdah is not bound in its rest pose (%.5f m)" % moved

    # ----------------------------------------------------------------------
    # 3. at most 4 influences, weights summing to 1
    bones = {b.name for b in rc.data.bones}
    gname = {g.index: g.name for g in mc.vertex_groups}
    assert set(gname.values()) <= bones, "vertex groups with no bone: %s" % (set(gname.values()) - bones)
    trimmed, worst_dropped = 0, 0.0
    for v in mc.data.vertices:
        ws = sorted(((g.weight, g.group) for g in v.groups if g.weight > 0), reverse=True)
        assert ws, "vertex %d has no weights" % v.index
        keep, drop = ws[:MAX_INFLUENCES], ws[MAX_INFLUENCES:]
        for w, gi in drop:
            mc.vertex_groups[gi].remove([v.index])
            worst_dropped = max(worst_dropped, w)
        total = sum(w for w, _ in keep)
        if drop or abs(total - 1.0) > 1e-4:
            for w, gi in keep:
                mc.vertex_groups[gi].add([v.index], w / total, 'REPLACE')
        trimmed += bool(drop)
    report["verts_trimmed_to_4"] = trimmed
    report["largest_weight_dropped"] = round(worst_dropped, 4)

    # ----------------------------------------------------------------------
    # 4. export, with the settings the elephant mesh was exported with
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rc.select_set(True)
    mc.select_set(True)
    bpy.context.view_layer.objects.active = rc
    bpy.ops.export_scene.fbx(
        filepath=TMP, use_selection=True, object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False, add_leaf_bones=False, use_armature_deform_only=False,
        bake_anim=False, global_scale=1.0, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Z", axis_up="Y", path_mode='AUTO', embed_textures=False)

    # ----------------------------------------------------------------------
    # 5. verify against the elephant's own mesh FBX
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
                    tl, ix, wt = n.find('TransformLink'), n.find('Indexes'), n.find('Weights')
                    clus[n.props[0]] = {
                        "link": list(tl.props[0]) if tl else None,
                        "idx": list(ix.props[0]) if ix else [],
                        "w": list(wt.props[0]) if wt else []}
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
        return {"models": list(models.values()), "lcl": lcl, "bind": bind,
                "mats": mats, "verts": nverts}

    def _local(d):
        t = d.get('Lcl Translation', [0, 0, 0])
        r = [math.radians(v) for v in d.get('Lcl Rotation', [0, 0, 0])]
        s = d.get('Lcl Scaling', [1, 1, 1])
        R = (Matrix.Rotation(r[2], 4, 'Z') @ Matrix.Rotation(r[1], 4, 'Y')
             @ Matrix.Rotation(r[0], 4, 'X'))
        return Matrix.Translation(Vector(t)) @ R @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))

    def _mdiff(a, b):
        return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb))

    new, body = _scan(TMP), _scan(BODY_FBX)
    new_bones = [n for n, k in new["models"] if k == 'LimbNode']
    body_bones = [n for n, k in body["models"] if k == 'LimbNode']
    assert new_bones == body_bones, "bone names or ORDER differ from the elephant"
    report["bones"] = len(new_bones)

    body_arm = next(n for n, k in body["models"] if k == 'Null')
    lcl_diff = max(_mdiff(_local(new["lcl"][n]), _local(body["lcl"][n])) for n in new_bones)
    lcl_diff = max(lcl_diff, _mdiff(_local(new["lcl"][ARM_NAME]), _local(body["lcl"][body_arm])))
    report["bone_lcl_vs_elephant"] = round(lcl_diff, 7)
    assert lcl_diff < 1e-4, "the howdah's skeleton differs from the elephant's (%.5f)" % lcl_diff

    def _link(c):
        return [c["link"][i * 4:(i + 1) * 4] for i in range(4)]
    shared = [n for n in new["bind"] if n in body["bind"]]
    assert len(shared) == len(new["bind"]), "a bound bone the elephant does not bind"
    bind_diff = max(_mdiff(_link(new["bind"][n]), _link(body["bind"][n])) for n in shared)
    report["skin_bind_vs_elephant"] = round(bind_diff, 5)
    report["bound_bones"] = sorted(new["bind"])
    assert bind_diff < 1e-2, "the howdah is bound differently from the elephant (%.4f)" % bind_diff

    per_vert = defaultdict(float)
    count = defaultdict(int)
    for c in new["bind"].values():
        for i, w in zip(c["idx"], c["w"]):
            if w > 0:
                per_vert[i] += w
                count[i] += 1
    report["verts"] = new["verts"]
    report["weighted_verts"] = len(per_vert)
    report["max_influences"] = max(count.values())
    report["weight_sum_range"] = [round(min(per_vert.values()), 4), round(max(per_vert.values()), 4)]
    assert len(per_vert) == new["verts"], "%d vertices unweighted" % (new["verts"] - len(per_vert))
    assert report["max_influences"] <= MAX_INFLUENCES

    report["nodes"] = [m for m in new["models"] if m[1] != 'LimbNode']
    assert (ARM_NAME, 'Null') in report["nodes"] and (MESH_NAME, 'Mesh') in report["nodes"]
    report["materials"] = sorted(new["mats"])
    assert set(new["mats"]) == MATS, "material names: %s" % new["mats"]

    os.replace(TMP, OUT)
    report["wrote"] = OUT
finally:
    if os.path.exists(TMP):
        os.remove(TMP)
    _cleanup()

result = report
