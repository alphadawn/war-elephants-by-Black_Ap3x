"""Export the lamellar elephant armour (BANNERLORD_ARMOR_GAMEREADY) as one harness mesh for the Kit.

Adapted from tools/elephant_export_howdah.py; the same rules apply (ELEPHANT_HANDOFF.md, "The howdah"):
  * the armature goes out as elephant_skeleton_notused_armour, never under the elephant's own name
  * all 60 bones in the elephant's order, every bone's Lcl and every skin bind equal to war_elephant_body.fbx
  * the mesh does not move at rest (bind = rest = geometry)
  * every vertex weighted, at most 4 influences, sums of 1
  * -Z forward, Y up, scale 1, no leaf bones

WHAT THIS DOES (on COPIES; the scene is left as it was)
  1. copy the armour rig, drop constraints/animation, rest pose
  2. copy every GR_ piece, give it its game material (we_armour_metal / we_armour_cloth), keep only
     the UVMap_Game layer (renamed UVMap), join them into we_elephant_armour_1a on the rig copy
  3. check rest = bind, cap influences at 4
  4. export, verify against the elephant's FBX, and only then move the file into place

Textures (baked by the scratchpad bake scripts) sit next to the FBX in elephant_armour/for_kit/.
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
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    ROOT = os.environ.get("WAR_ELEPHANTS_ROOT", "")
    if not ROOT:
        raise RuntimeError("set WAR_ELEPHANTS_ROOT to the project folder")
ROOT = ROOT.replace("\\", "/")
sys.path.insert(0, ROOT + "/tools")
from fbx_read import read as fbx_read                          # noqa: E402

BODY_FBX = ROOT + "/art/bannerlord_export_reworked/war_elephant/mesh/war_elephant_body.fbx"
OUT_DIR = ROOT + "/elephant_armour/for_kit"
OUT = OUT_DIR + "/we_elephant_armour_1a.fbx"
TMP = OUT_DIR + "/_candidate.fbx"
SRC_RIG = "BANNERLORD_ARMOR_Rig"
ARM_NAME, MESH_NAME = "elephant_skeleton_notused_armour", "we_elephant_armour_1a"
PIECES = {  # game piece -> game material
    "GR_Helmet": "we_armour_metal", "GR_Strap_Fittings": "we_armour_metal",
    "GR_Lamellar": "we_armour_metal", "GR_Leg_Lamellar": "we_armour_metal",
    "GR_Padding": "we_armour_cloth", "GR_Leg_Padding": "we_armour_cloth",
    "GR_Ear_L": "we_armour_cloth", "GR_Ear_R": "we_armour_cloth", "GR_Strap": "we_armour_cloth",
}
MATS = {"we_armour_metal", "we_armour_cloth"}
TEXTURES = ["we_armour_metal_d.png", "we_armour_metal_n.png", "we_armour_metal_s.png",
            "we_armour_cloth_d.png", "we_armour_cloth_n.png", "we_armour_cloth_s.png"]
MAX_INFLUENCES = 4

report = {}
rig = bpy.data.objects[SRC_RIG]
_keep = {"active": bpy.context.view_layer.objects.active, "selected": list(bpy.context.selected_objects)}
made = []


def _cleanup():
    for o in made:
        try:
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data is not None and data.users == 0:
                (bpy.data.armatures if isinstance(data, bpy.types.Armature) else bpy.data.meshes).remove(data)
        except ReferenceError:
            pass
    for o in bpy.context.view_layer.objects:
        o.select_set(o in _keep["selected"])
    bpy.context.view_layer.objects.active = _keep["active"]


try:
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for name in (ARM_NAME, MESH_NAME):
        assert name not in bpy.data.objects, "an object is already called %s" % name
    for t in TEXTURES:
        assert os.path.isfile(OUT_DIR + "/" + t), "missing texture %s (run the bakes first)" % t
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. rig copy at rest
    rc = rig.copy(); rc.data = rig.data.copy(); rc.animation_data_clear()
    bpy.context.scene.collection.objects.link(rc); made.append(rc)
    for pb in rc.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
        pb.matrix_basis = Matrix.Identity(4)
    rc.name = rc.data.name = ARM_NAME

    # 2. piece copies with their game material and only the game UVs, joined
    copies = []
    for n, mat_name in PIECES.items():
        src = bpy.data.objects[n]
        c = src.copy(); c.data = src.data.copy(); c.animation_data_clear()
        bpy.context.scene.collection.objects.link(c); made.append(c); copies.append(c)
        c.hide_set(False)
        me = c.data
        assert "UVMap_Game" in me.uv_layers, "%s has no UVMap_Game" % n
        for ul in [u for u in me.uv_layers if u.name != "UVMap_Game"]:
            me.uv_layers.remove(ul)
        me.uv_layers["UVMap_Game"].name = "UVMap"
        for a in [a for a in me.attributes if a.name in ("plate_tint", "edge_dist", "binding")]:
            me.attributes.remove(a)
        for ca in list(me.color_attributes):
            me.color_attributes.remove(ca)
        me.materials.clear(); me.materials.append(bpy.data.materials[mat_name])
        me.polygons.foreach_set("material_index", [0] * len(me.polygons))
        for m in list(c.modifiers):
            c.modifiers.remove(m)
        c.parent = None
        c.matrix_world = src.matrix_world.copy()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    mc = copies[0]
    made[:] = [rc, mc]              # join removed the other copies; only these two are left to clean up
    mc.name = mc.data.name = MESH_NAME
    # into the rig copy's space, parented like the howdah
    mw = mc.matrix_world.copy()
    mc.parent = rc
    mc.matrix_parent_inverse = rc.matrix_world.inverted()
    mc.matrix_world = mw
    am = mc.modifiers.new("Armature", 'ARMATURE'); am.object = rc
    bpy.context.view_layer.update()
    report["materials_on_mesh"] = [m.name for m in mc.data.materials]
    report["uv_layers"] = [u.name for u in mc.data.uv_layers]

    # 3a. bind = rest = geometry
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mc.evaluated_get(dg); em = ev.to_mesh()
    moved = max((em.vertices[i].co - v.co).length for i, v in enumerate(mc.data.vertices))
    ev.to_mesh_clear()
    report["mesh_moves_at_rest_m"] = round(moved, 7)
    assert moved < 1e-4, "the armour is not bound in the rig's rest pose (%.5f m)" % moved

    # 3b. at most 4 influences, weights summing to 1, every vertex weighted
    bones = {b.name for b in rc.data.bones}
    for g in [g for g in mc.vertex_groups if g.name not in bones]:
        mc.vertex_groups.remove(g)
    trimmed, worst_dropped = 0, 0.0
    for v in mc.data.vertices:
        ws = sorted(((g.weight, g.group) for g in v.groups if g.weight > 0), reverse=True)
        assert ws, "vertex %d has no weights" % v.index
        keep, drop = ws[:MAX_INFLUENCES], ws[MAX_INFLUENCES:]
        for w, gi in drop:
            mc.vertex_groups[gi].remove([v.index]); worst_dropped = max(worst_dropped, w)
        total = sum(w for w, _ in keep)
        if drop or abs(total - 1.0) > 1e-4:
            for w, gi in keep:
                mc.vertex_groups[gi].add([v.index], w / total, 'REPLACE')
        trimmed += bool(drop)
    report["verts_trimmed_to_4"] = trimmed
    report["largest_weight_dropped"] = round(worst_dropped, 4)
    mc.data.calc_loop_triangles()
    report["mesh_verts"] = len(mc.data.vertices); report["mesh_tris"] = len(mc.data.loop_triangles)

    # 4. export
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rc.select_set(True); mc.select_set(True); bpy.context.view_layer.objects.active = rc
    bpy.ops.export_scene.fbx(
        filepath=TMP, use_selection=True, object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False, add_leaf_bones=False, use_armature_deform_only=False,
        bake_anim=False, global_scale=1.0, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Z", axis_up="Y", path_mode='AUTO', embed_textures=False)

    # 5. verify against the elephant's own mesh FBX (same checks as the howdah)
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
                    clus[n.props[0]] = {"link": list(tl.props[0]) if tl else None,
                                        "idx": list(ix.props[0]) if ix else [], "w": list(wt.props[0]) if wt else []}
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
        return {"models": list(models.values()), "lcl": lcl, "bind": bind, "mats": mats, "verts": nverts}

    def _local(d):
        t = d.get('Lcl Translation', [0, 0, 0]); r = [math.radians(v) for v in d.get('Lcl Rotation', [0, 0, 0])]
        s = d.get('Lcl Scaling', [1, 1, 1])
        R = Matrix.Rotation(r[2], 4, 'Z') @ Matrix.Rotation(r[1], 4, 'Y') @ Matrix.Rotation(r[0], 4, 'X')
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
    assert lcl_diff < 1e-4, "the armour's skeleton differs from the elephant's (%.5f)" % lcl_diff

    def _link(c):
        return [c["link"][i * 4:(i + 1) * 4] for i in range(4)]
    shared = [n for n in new["bind"] if n in body["bind"]]
    assert len(shared) == len(new["bind"]), "a bound bone the elephant does not bind: %s" % sorted(set(new["bind"]) - set(body["bind"]))
    bind_diff = max(_mdiff(_link(new["bind"][n]), _link(body["bind"][n])) for n in shared)
    report["skin_bind_vs_elephant"] = round(bind_diff, 5)
    report["bound_bones"] = sorted(new["bind"])
    assert bind_diff < 1e-2, "the armour is bound differently from the elephant (%.4f)" % bind_diff

    per_vert, count = defaultdict(float), defaultdict(int)
    for c in new["bind"].values():
        for i, w in zip(c["idx"], c["w"]):
            if w > 0:
                per_vert[i] += w; count[i] += 1
    report["fbx_verts"] = new["verts"]; report["weighted_verts"] = len(per_vert)
    report["max_influences"] = max(count.values())
    report["weight_sum_range"] = [round(min(per_vert.values()), 4), round(max(per_vert.values()), 4)]
    assert len(per_vert) == new["verts"], "%d vertices unweighted" % (new["verts"] - len(per_vert))
    assert report["max_influences"] <= MAX_INFLUENCES
    report["nodes"] = [m for m in new["models"] if m[1] != 'LimbNode']
    assert (ARM_NAME, 'Null') in report["nodes"] and (MESH_NAME, 'Mesh') in report["nodes"]
    report["materials"] = sorted(set(new["mats"]))
    assert set(new["mats"]) == MATS, "material names: %s" % new["mats"]

    os.replace(TMP, OUT)
    report["wrote"] = OUT
    report["size_mb"] = round(os.path.getsize(OUT) / 1e6, 2)
finally:
    if os.path.exists(TMP):
        os.remove(TMP)
    _cleanup()

result = report
