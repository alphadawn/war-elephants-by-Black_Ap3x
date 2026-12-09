"""Write an ASCII FBX 7.4 containing a skinned mesh bound to the horse rig.

The bone hierarchy is reproduced node-for-node from TaleWorlds'
horse_skeleton.fbx - same names (including the "_<index>" suffixes and the
"_nub_notused" helpers), same Lcl Translation / PreRotation - so the Bannerlord
modding kit recognises the rig as horse_skeleton and the stock `as_horse`
action set drives the mesh.
"""

import itertools

# Axis + unit block copied from horse_skeleton.fbx: Z up, +Y front, metres.
GLOBAL_SETTINGS = [
    ("UpAxis", "int", "Integer", "", 2),
    ("UpAxisSign", "int", "Integer", "", 1),
    ("FrontAxis", "int", "Integer", "", 1),
    ("FrontAxisSign", "int", "Integer", "", -1),
    ("CoordAxis", "int", "Integer", "", 0),
    ("CoordAxisSign", "int", "Integer", "", 1),
    ("UnitScaleFactor", "double", "Number", "", 1.0),
    ("OriginalUnitScaleFactor", "double", "Number", "", 1.0),
]

_ids = itertools.count(1000000)


def _nid():
    return next(_ids)


def _rigid_inverse(m):
    """Inverse of a rotation+translation 4x4 (row-major, translation in col 3)."""
    r = [[m[i][j] for j in range(3)] for i in range(3)]
    t = [m[0][3], m[1][3], m[2][3]]
    rt = [[r[j][i] for j in range(3)] for i in range(3)]
    ti = [-sum(rt[i][k] * t[k] for k in range(3)) for i in range(3)]
    return [[rt[0][0], rt[0][1], rt[0][2], ti[0]],
            [rt[1][0], rt[1][1], rt[1][2], ti[1]],
            [rt[2][0], rt[2][1], rt[2][2], ti[2]],
            [0.0, 0.0, 0.0, 1.0]]


def _fbx_matrix(m):
    """Row-major math matrix -> FBX's transposed 16-float layout."""
    return [m[c][r] for r in range(4) for c in range(4)]


def _arr(f, name, values, fmt="%.6f", per_line=12):
    f.write(f"\t\t\t{name}: *{len(values)} {{\n\t\t\t\ta: ")
    chunks = []
    for i in range(0, len(values), per_line):
        chunks.append(",".join(fmt % v if isinstance(v, float) else str(v)
                               for v in values[i:i + per_line]))
    f.write(("\n\t\t\t\t" + ",").join(chunks))
    f.write("\n\t\t\t}\n")


def write(path, mesh, bones, weights, nodes, mesh_name="mesh", texture_relative=None):
    """Write a skinned mesh, optionally referencing a diffuse texture beside it.

    ``texture_relative`` is deliberately relative to the FBX so the Modding Kit
    can resolve it when the whole ``art`` folder is imported or moved.
    """
    normals = mesh.vertex_normals(True)

    # ---- flatten polygons
    poly_idx, poly_nrm, poly_uv = [], [], []
    for _, corners in mesh.faces:
        for k, ci in enumerate(corners):
            poly_idx.append(ci if k < len(corners) - 1 else -(ci + 1))
            poly_nrm.extend(normals[ci])
            poly_uv.extend(mesh.vt[ci])

    verts = [c for p in mesh.v for c in p]

    # ---- ids
    geom_id, model_id, mat_id, skin_id, pose_id = (_nid() for _ in range(5))
    tex_id = video_id = None
    if texture_relative:
        tex_id, video_id = _nid(), _nid()
    node_ids = {uid: _nid() for uid in nodes}
    attr_ids = {uid: _nid() for uid in nodes}
    by_name = {n["raw"]: uid for uid, n in nodes.items()}

    # ---- per-bone cluster payloads
    clusters = {}
    for vi, wlist in enumerate(weights):
        for bone_name, w in wlist:
            if w <= 1e-5:
                continue
            clusters.setdefault(bone_name, ([], []))
            clusters[bone_name][0].append(vi)
            clusters[bone_name][1].append(float(w))
    cluster_ids = {b: _nid() for b in clusters}

    def bone_uid(bone_name):
        idx = bones[bone_name]["index"]
        return by_name[f"{bone_name}_{idx}"]

    with open(path, "w", encoding="utf-8") as f:
        f.write("; FBX 7.4.0 project file\n")
        f.write("; Generated for Mount & Blade II: Bannerlord - war elephant mount\n\n")
        f.write("FBXHeaderExtension:  {\n\tFBXHeaderVersion: 1003\n"
                "\tFBXVersion: 7400\n\tCreator: \"elephant-mod tools\"\n}\n")
        f.write("GlobalSettings:  {\n\tVersion: 1000\n\tProperties70:  {\n")
        for name, t1, t2, flag, val in GLOBAL_SETTINGS:
            v = ("%.6f" % val) if isinstance(val, float) else str(val)
            f.write(f'\t\tP: "{name}", "{t1}", "{t2}", "{flag}",{v}\n')
        f.write("\t}\n}\n\n")

        n_models = len(nodes) + 1
        f.write("Definitions:  {\n\tVersion: 100\n")
        f.write(f"\tCount: {n_models + len(clusters) + 4 + (2 if texture_relative else 0)}\n")
        for obj, cnt in (("GlobalSettings", 1), ("Geometry", 1),
                         ("Model", n_models), ("NodeAttribute", len(nodes)),
                         ("Material", 1), ("Deformer", 1 + len(clusters)),
                         ("Pose", 1)):
            f.write(f'\tObjectType: "{obj}" {{\n\t\tCount: {cnt}\n\t}}\n')
        if texture_relative:
            f.write('\tObjectType: "Texture" {\n\t\tCount: 1\n\t}\n'
                    '\tObjectType: "Video" {\n\t\tCount: 1\n\t}\n')
        f.write("}\n\n")

        f.write("Objects:  {\n")

        # ---- geometry
        f.write(f'\tGeometry: {geom_id}, "Geometry::{mesh_name}", "Mesh" {{\n')
        _arr(f, "Vertices", verts)
        _arr(f, "PolygonVertexIndex", poly_idx, per_line=20)
        f.write('\t\tGeometryVersion: 124\n')
        f.write('\t\tLayerElementNormal: 0 {\n\t\t\tVersion: 102\n'
                '\t\t\tName: ""\n\t\t\tMappingInformationType: "ByPolygonVertex"\n'
                '\t\t\tReferenceInformationType: "Direct"\n')
        _arr(f, "Normals", poly_nrm)
        f.write("\t\t}\n")
        f.write('\t\tLayerElementUV: 0 {\n\t\t\tVersion: 101\n'
                '\t\t\tName: "UVMap"\n\t\t\tMappingInformationType: "ByPolygonVertex"\n'
                '\t\t\tReferenceInformationType: "Direct"\n')
        _arr(f, "UV", poly_uv)
        f.write("\t\t}\n")
        f.write('\t\tLayerElementMaterial: 0 {\n\t\t\tVersion: 101\n'
                '\t\t\tName: ""\n\t\t\tMappingInformationType: "AllSame"\n'
                '\t\t\tReferenceInformationType: "IndexToDirect"\n'
                '\t\t\tMaterials: *1 {\n\t\t\t\ta: 0\n\t\t\t}\n\t\t}\n')
        f.write('\t\tLayer: 0 {\n\t\t\tVersion: 100\n'
                '\t\t\tLayerElement:  {\n\t\t\t\tType: "LayerElementNormal"\n'
                '\t\t\t\tTypedIndex: 0\n\t\t\t}\n'
                '\t\t\tLayerElement:  {\n\t\t\t\tType: "LayerElementUV"\n'
                '\t\t\t\tTypedIndex: 0\n\t\t\t}\n'
                '\t\t\tLayerElement:  {\n\t\t\t\tType: "LayerElementMaterial"\n'
                '\t\t\t\tTypedIndex: 0\n\t\t\t}\n\t\t}\n')
        f.write("\t}\n")

        # ---- mesh model
        f.write(f'\tModel: {model_id}, "Model::{mesh_name}", "Mesh" {{\n'
                '\t\tVersion: 232\n\t\tProperties70:  {\n'
                '\t\t\tP: "DefaultAttributeIndex", "int", "Integer", "",0\n'
                '\t\t}\n\t\tShading: T\n\t\tCulling: "CullingOff"\n\t}\n')

        f.write(f'\tMaterial: {mat_id}, "Material::elephant_hide", "" {{\n'
                '\t\tVersion: 102\n\t\tShadingModel: "phong"\n\t\tMultiLayer: 0\n'
                '\t\tProperties70:  {\n'
                '\t\t\tP: "DiffuseColor", "Color", "", "A",0.451,0.435,0.416\n'
                '\t\t\tP: "SpecularColor", "Color", "", "A",0.08,0.08,0.08\n'
                '\t\t\tP: "ShininessExponent", "Number", "", "A",6\n'
                '\t\t}\n\t}\n')
        if texture_relative:
            tex_name = texture_relative.replace("\\\\", "/")
            f.write(f'\tTexture: {tex_id}, "Texture::elephant_hide_albedo", "" {{\n'
                    '\t\tType: "TextureVideoClip"\n\t\tVersion: 202\n'
                    f'\t\tTextureName: "Texture::elephant_hide_albedo"\n'
                    f'\t\tMedia: "Video::elephant_hide_albedo"\n'
                    f'\t\tFileName: "{tex_name}"\n'
                    f'\t\tRelativeFilename: "{tex_name}"\n'
                    '\t\tModelUVTranslation: 0,0\n\t\tModelUVScaling: 1,1\n'
                    '\t\tTexture_Alpha_Source: "None"\n\t\tCropping: 0,0,0,0\n\t}\n'
                    f'\tVideo: {video_id}, "Video::elephant_hide_albedo", "Clip" {{\n'
                    '\t\tType: "Clip"\n\t\tUseMipMap: 1\n'
                    f'\t\tFilename: "{tex_name}"\n'
                    f'\t\tRelativeFilename: "{tex_name}"\n\t}}\n')

        # ---- skeleton: nodes copied verbatim from the reference rig
        for uid, n in nodes.items():
            is_root = n["parent"] is None
            kind = "Null" if is_root else "LimbNode"
            f.write(f'\tNodeAttribute: {attr_ids[uid]}, '
                    f'"NodeAttribute::", "{kind}" {{\n')
            if is_root:
                f.write('\t\tTypeFlags: "Null"\n')
            else:
                f.write('\t\tTypeFlags: "Skeleton"\n\t\tSize: 1\n')
            f.write("\t}\n")

            t, pre = n["t"], n["pre"]
            f.write(f'\tModel: {node_ids[uid]}, "Model::{n["raw"]}", "{kind}" {{\n'
                    '\t\tVersion: 232\n\t\tProperties70:  {\n'
                    '\t\t\tP: "RotationActive", "bool", "", "",1\n'
                    '\t\t\tP: "InheritType", "enum", "", "",1\n'
                    '\t\t\tP: "ScalingMax", "Vector3D", "Vector", "",0,0,0\n'
                    '\t\t\tP: "DefaultAttributeIndex", "int", "Integer", "",0\n'
                    f'\t\t\tP: "PreRotation", "Vector3D", "Vector", "",'
                    f'{pre[0]:.9f},{pre[1]:.9f},{pre[2]:.9f}\n'
                    f'\t\t\tP: "Lcl Translation", "Lcl Translation", "", "A",'
                    f'{t[0]:.9f},{t[1]:.9f},{t[2]:.9f}\n'
                    '\t\t}\n\t\tShading: T\n\t\tCulling: "CullingOff"\n\t}\n')

        # ---- skin + clusters
        f.write(f'\tDeformer: {skin_id}, "Deformer::skin_{mesh_name}", "Skin" {{\n'
                '\t\tVersion: 101\n\t\tLink_DeformAcceptance: 0.0\n'
                '\t\tSkinningType: "Linear"\n\t}\n')
        for bone_name, (idxs, wts) in clusters.items():
            uid = bone_uid(bone_name)
            world = nodes[uid]["world"]
            f.write(f'\tDeformer: {cluster_ids[bone_name]}, '
                    f'"SubDeformer::cluster_{bone_name}", "Cluster" {{\n'
                    '\t\tVersion: 100\n\t\tUserData: "", ""\n')
            _arr(f, "Indexes", idxs, per_line=20)
            _arr(f, "Weights", wts)
            _arr(f, "Transform", _fbx_matrix(_rigid_inverse(world)), per_line=4)
            _arr(f, "TransformLink", _fbx_matrix(world), per_line=4)
            f.write("\t}\n")

        # ---- bind pose
        f.write(f'\tPose: {pose_id}, "Pose::BIND_POSES", "BindPose" {{\n'
                '\t\tType: "BindPose"\n\t\tVersion: 100\n'
                f'\t\tNbPoseNodes: {len(nodes) + 1}\n')
        ident = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
        f.write('\t\tPoseNode:  {\n\t\t\tNode: %d\n' % model_id)
        _arr(f, "Matrix", _fbx_matrix(ident), per_line=4)
        f.write("\t\t}\n")
        for uid, n in nodes.items():
            f.write('\t\tPoseNode:  {\n\t\t\tNode: %d\n' % node_ids[uid])
            _arr(f, "Matrix", _fbx_matrix(n["world"]), per_line=4)
            f.write("\t\t}\n")
        f.write("\t}\n")
        f.write("}\n\n")

        # ---- connections
        f.write("Connections:  {\n")
        f.write(f'\tC: "OO",{model_id},0\n')
        f.write(f'\tC: "OO",{geom_id},{model_id}\n')
        f.write(f'\tC: "OO",{mat_id},{model_id}\n')
        if texture_relative:
            f.write(f'\tC: "OP",{tex_id},{mat_id},"DiffuseColor"\n'
                    f'\tC: "OO",{video_id},{tex_id}\n')
        for uid, n in nodes.items():
            parent = node_ids[n["parent"]] if n["parent"] is not None else 0
            f.write(f'\tC: "OO",{node_ids[uid]},{parent}\n')
            f.write(f'\tC: "OO",{attr_ids[uid]},{node_ids[uid]}\n')
        f.write(f'\tC: "OO",{skin_id},{geom_id}\n')
        for bone_name, cid in cluster_ids.items():
            f.write(f'\tC: "OO",{cid},{skin_id}\n')
            # connect the cluster to the Model node id we actually emitted for
            # the bone, not to the reference rig's uid (dangling id)
            f.write(f'\tC: "OO",{node_ids[bone_uid(bone_name)]},{cid}\n')
        f.write("}\n")

    return {"clusters": len(clusters), "verts": len(mesh.v),
            "polys": len(mesh.faces)}
