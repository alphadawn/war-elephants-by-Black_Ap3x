"""Step 3: give every unweighted howdah vertex the weights of its nearest weighted neighbours.

WHY
---
The user's howdah (elephant_howdah/er_elephant_howda_1a.fbx) arrived with 25 carpet
vertices carrying NO bone weights. An unweighted vertex does not follow the
skeleton: it stays where it was bound while the rest of the carpet moves with the
elephant, and the faces between them stretch into spikes. Measured over the clips,
as the worst edge stretch per piece of the howdah:

    piece (vertices)      walk before   walk after   swipe before   swipe after
    neck pad (64)            18.71x        1.04x        16.38x         1.39x
    rump piece (35)           6.92x        1.31x         8.22x         1.33x
    carpet (922)              8.78x        5.12x         8.98x         3.75x
    tower (609)               1.00x        1.00x         1.00x         1.00x

The 5x left on the big carpet is its flap over the right front shoulder, weighted
to RigRFLeg1_089; it sits behind the ear and never showed in any picture.

HOW
---
Each unweighted vertex walks the mesh's edges outward, ring by ring, until a ring
holds weighted vertices -- always on its own piece, since edges never cross
pieces -- and takes their weights, each counted by 1/distance and normalised to 1.
Nothing else is touched. The vertex list is kept in
scene["howdah_weight_fix_verts"]; to undo, remove those vertices from every group.

Needs 1_import.py and 2_preview_on_elephant.py first: the stretch figures come from
the howdah following the elephant's clips.

Run in the LIVE Blender through the MCP bridge (port 9877). Never headless. The fix
is the code that ran on 2026-09-12, without that session's screenshots.
It sets `result`.
"""
import bpy
from collections import Counter

scn = bpy.context.scene
el = bpy.data.objects["__CLEAN60_Rig"]
hrig, howdah = bpy.data.objects["HOWDAH_rig"], bpy.data.objects["HOWDAH_mesh"]
ead = el.animation_data
me0 = howdah.data
start_action, start_frame = ead.action, scn.frame_current
start_slot = ead.action_slot if ead.action else None


def use(ad, name):
    a = bpy.data.actions[name]; ad.action = a
    if a.slots: ad.action_slot = a.slots[0]


def evaluated(o):
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    pts = [o.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear(); return pts


bones = {b.name for b in hrig.data.bones}
gname = {g.index: g.name for g in howdah.vertex_groups}


def total_w(v):
    return sum(g.weight for g in me0.vertices[v].groups if gname[g.group] in bones)


unweighted = [v.index for v in me0.vertices if total_w(v.index) < 1e-4]
neigh = {i: set() for i in range(len(me0.vertices))}
for e in me0.edges:
    a, b = e.vertices; neigh[a].add(b); neigh[b].add(a)
isl_parent = list(range(len(me0.vertices)))


def find(i):
    while isl_parent[i] != i:
        isl_parent[i] = isl_parent[isl_parent[i]]; i = isl_parent[i]
    return i


for e in me0.edges:
    isl_parent[find(e.vertices[0])] = find(e.vertices[1])
isl_size = Counter(find(i) for i in range(len(me0.vertices)))
rest = [howdah.matrix_world @ v.co for v in me0.vertices]
edges = [(e.vertices[0], e.vertices[1]) for e in me0.edges]
rest_len = [(rest[a] - rest[b]).length for a, b in edges]


def stretch(act, frames):
    use(ead, act); worst = Counter(); over = Counter()
    for f in frames:
        scn.frame_set(f); bpy.context.view_layer.update(); p = evaluated(howdah)
        for i, (a, b) in enumerate(edges):
            if rest_len[i] < 0.005: continue
            r = (p[a] - p[b]).length / rest_len[i]; k = isl_size[find(a)]
            worst[k] = max(worst[k], r)
            if r > 1.35: over[k] += 1
    return {"worst_by_piece": {k: round(v, 2) for k, v in sorted(worst.items(), reverse=True)},
            "edges_over_35pct": dict(over)}


before_stretch = {"walk": stretch("Clean60_Walk_FIX", range(2, 60, 4)),
                  "stomp": stretch("Clean60_Attack_Stomp_FIX", range(2, 40, 4))}

# ---- the fix: an unweighted vertex takes the blended weights of the nearest
# weighted vertices on its own piece (first ring found by walking the edges),
# each counted by 1/distance, normalised to 1. Nothing else is touched.
fixed = {}
for v in unweighted:
    seen, ring = {v}, [v]; donors = []
    while ring and not donors:
        nxt = []
        for u in ring:
            for w in neigh[u]:
                if w not in seen:
                    seen.add(w); nxt.append(w)
        donors = [w for w in nxt if total_w(w) > 1e-4]
        ring = nxt
    acc = Counter()
    for d in donors:
        k = 1.0 / max((rest[d] - rest[v]).length, 1e-4)
        for g in me0.vertices[d].groups:
            if gname[g.group] in bones: acc[g.group] += g.weight * k
    s = sum(acc.values())
    fixed[v] = {gname[g]: w / s for g, w in acc.items() if w / s > 0.001}
for v, ws in fixed.items():
    for n, w in ws.items():
        howdah.vertex_groups[n].add([v], w, 'REPLACE')
if fixed:
    scn["howdah_weight_fix_verts"] = unweighted   # to undo: remove these verts from every group
howdah.data.update()

after_stretch = {"walk": stretch("Clean60_Walk_FIX", range(2, 60, 4)),
                 "stomp": stretch("Clean60_Attack_Stomp_FIX", range(2, 40, 4))}

ead.action = start_action
if start_action is not None and start_slot is not None:
    ead.action_slot = start_slot
scn.frame_set(start_frame)
result = {"fixed_verts": len(fixed),
          "still_unweighted": sum(1 for v in range(len(rest)) if total_w(v) < 1e-4),
          "before": before_stretch, "after": after_stretch}
