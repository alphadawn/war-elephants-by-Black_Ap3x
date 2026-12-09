"""Is the elephant mesh bound in the pose its skeleton rests in?

Shared by tools/preflight.py (check 7b) and tools/fix_elephant_mesh_bind.py, so
the launch gate and the repair tool use exactly the same test.

THE FAULT THIS DETECTS (found 2026-09-11, by the user, in the Kit viewer)
-------------------------------------------------------------------------
A skinned FBX stores the skeleton twice:

  bone Lcl transforms     the pose the bones are in. The Kit compiles THESE into
                          the skeleton's rest.
  skin bind (cluster      the pose the mesh was attached to the bones in.
  TransformLink)

The engine skins the mesh against the compiled rest. If the two poses differ, the
mesh is drawn in its old bind pose underneath a skeleton standing in another one.
Ours differed by 1.2 m: the bones stood (feet at 0, pelvis 3.008) while the mesh
was bound in Blender's odd rest (front feet 1.207 m under the floor, pelvis 2.41).
In game the feet sank and every animation deformed the body from the wrong start.

The test: for the four foot bones and the pelvis, the bind height in the FBX must
match the rest height in the COMPILED skeleton, within 2 cm.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))

GEO = os.path.join(ROOT, 'Modules', 'WarElephants', 'Assets', 'war_elephant',
                   'war_elephant_body_geo.tpac')
EXPORTED = os.path.join(ROOT, 'art', 'bannerlord_export_reworked', 'war_elephant',
                        'mesh', 'war_elephant_body.fbx')
IMPORTED = os.path.join(ROOT, 'Modules', 'WarElephants', 'AssetSources',
                        'war_elephant', 'war_elephant_body.fbx')
SKELETON = 'elephant_skeleton.001'
CHECKED = ('RigLFLegFoot_092', 'RigRFLegFoot_093', 'RigLBLegFoot_094',
           'RigRBLegFoot_095', 'RigPelvis_03')
TOLERANCE_M = 0.02


def compiled_heights(geo=GEO):
    """Rest height of every bone in the skeleton the game actually has."""
    import tpac_skeleton_dump as D
    _o, dseg, _u = D.find_skeleton(geo, SKELETON)
    bones = D.parse_skeleton_definition(D.read_segment_data(geo, dseg))['bones']
    world = []
    for b in bones:
        r = b['rest_frame']                       # column major, like the human
        L = [[r[0], r[4], r[8], r[12]], [r[1], r[5], r[9], r[13]],
             [r[2], r[6], r[10], r[14]], [0, 0, 0, 1]]
        P = world[b['parent_idx']] if b['parent_idx'] >= 0 else None
        world.append([[sum(P[i][k] * L[k][j] for k in range(4)) for j in range(4)]
                      for i in range(4)] if P else L)
    return {b['name']: world[i][2][3] for i, b in enumerate(bones)}


def bind_heights(fbx_path):
    """Height each bone was BOUND at, from the skin clusters' TransformLink."""
    from fbx_read import read

    def s(v):
        return v.decode('utf-8', 'replace') if isinstance(v, bytes) else v
    _v, nodes = read(fbx_path)
    models, clusters, links = {}, {}, []

    def walk(ns):
        for n in ns:
            if n.name == 'Model' and len(n.props) >= 3:
                models[n.props[0]] = s(n.props[1]).replace('\x00\x01', '|').split('|')[0]
            if n.name == 'Deformer' and len(n.props) >= 3 and s(n.props[2]) == 'Cluster':
                tl = n.find('TransformLink')
                if tl:
                    clusters[n.props[0]] = list(tl.props[0])
            if n.name == 'C' and len(n.props) >= 3:
                links.append((n.props[1], n.props[2]))
            walk(n.children)
    walk(nodes)
    out = {}
    for a, b in links:                   # a bone is linked TO its cluster
        if a in clusters and b in models:
            out[models[b]] = clusters[a][13] / 100.0         # file is Y-up, cm
        elif b in clusters and a in models:
            out[models[a]] = clusters[b][13] / 100.0
    return out


def check(fbx_path, compiled=None):
    """Returns (ok, worst_bone, worst_offset_m, offsets) for one mesh FBX."""
    compiled = compiled if compiled is not None else compiled_heights()
    bind = bind_heights(fbx_path)
    offsets = {b: bind[b] - compiled[b] for b in CHECKED if b in bind and b in compiled}
    if not offsets:
        return None, None, None, {}
    worst = max(offsets, key=lambda k: abs(offsets[k]))
    return abs(offsets[worst]) <= TOLERANCE_M, worst, offsets[worst], offsets


if __name__ == '__main__':
    comp = compiled_heights()
    for path in (IMPORTED, EXPORTED):
        if not os.path.exists(path):
            continue
        ok, worst, off, offsets = check(path, comp)
        print('%-4s %s' % ('ok' if ok else 'FAIL', os.path.relpath(path, ROOT)))
        for b, o in offsets.items():
            print('       %-18s bound %+.3f m from its rest' % (b, o))
