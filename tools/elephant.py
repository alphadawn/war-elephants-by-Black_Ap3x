"""Procedural Asian war elephant, modelled onto Bannerlord's horse rig.

Everything is authored in the rig's frame (+X right, +Y forward, +Z up, metres)
at *horse scale*: the back sits at z~1.52, the same saddle height a horse has,
so the stock riding animations line up. The mount is then enlarged as a whole
via skeleton_scales.xml (see ELEPHANT_SCALE), which grows bones, mesh, rider
seat and stride together.

The animal's whole midline - rump, back, neck, skull, face, trunk - is one
continuous lofted tube, so there are no seams down the silhouette. It is cut
into three named spans only so each can be weighted to different bones.

Tweak SPINE / PROPORTIONS below and re-run; nothing else needs to change.
"""

import json
import math
import os

import meshlib as M

HERE = os.path.dirname(os.path.abspath(__file__))

# The master midline: (y forward, z up, half-width, half-thickness).
# Rings are built perpendicular to the curve, so half-thickness reads as
# height along the body and as front-to-back depth down the trunk.
SPINE = [
    (-1.010, 1.142, 0.075, 0.105),   # 0  short tail dock, not a round cap
    (-0.985, 1.136, 0.245, 0.250),
    (-0.935, 1.148, 0.350, 0.340),   #    hip dome - rear half of the double hump
    (-0.840, 1.132, 0.398, 0.382),
    (-0.610, 1.096, 0.430, 0.420),
    (-0.250, 1.078, 0.443, 0.432),   # 5  saddle of the back between the two domes
    (0.070, 1.090, 0.440, 0.424),    #    deep chest and a slight hanging belly
    (0.360, 1.130, 0.425, 0.398),
    (0.610, 1.168, 0.394, 0.366),
    (0.785, 1.258, 0.362, 0.352),    # 9  shoulder dome - front half of the hump
    (0.920, 1.390, 0.338, 0.338),
    (1.025, 1.515, 0.320, 0.322),    # 11 top of neck -> torso/head split
    (1.120, 1.620, 0.338, 0.338),
    (1.220, 1.690, 0.360, 0.350),    # 13 broad twin-domed skull
    (1.325, 1.680, 0.350, 0.326),
    (1.405, 1.610, 0.300, 0.274),
    (1.455, 1.505, 0.232, 0.215),
    (1.475, 1.380, 0.184, 0.158),    # 17 trunk base -> head/trunk split
    (1.482, 1.225, 0.152, 0.128),
    (1.500, 1.035, 0.128, 0.104),
    (1.520, 0.830, 0.108, 0.085),
    (1.512, 0.630, 0.088, 0.064),
    (1.522, 0.470, 0.070, 0.046),
    (1.590, 0.385, 0.052, 0.031),    # 23 gently curled trunk tip
]
SPLIT_TORSO_HEAD = 11
SPLIT_HEAD_TRUNK = 17
SPINE_SAMPLES = 78

PROPORTIONS = {
    "tusk": {
        "line": [
            (0.145, 1.430, 1.435), (0.164, 1.565, 1.288), (0.184, 1.735, 1.170),
            (0.188, 1.895, 1.130), (0.178, 2.010, 1.170),
        ],
        "radii": [0.060, 0.050, 0.035, 0.021, 0.008],
    },
    "ear": {
        "origin": (0.300, 1.105, 1.775),
        "drop": 0.700,     # how far the ear hangs
        "span": 0.650,     # broad but still Asian, not African-sized
        "cup": 0.075,      # shallow outward bow
    },
    "eye": {"centre": (0.335, 1.365, 1.690), "radius": 0.027},
    "tail": {
        "line": [(0.0, -0.900, 1.300), (0.0, -0.952, 1.060),
                 (0.0, -0.960, 0.830), (0.0, -0.940, 0.625)],
        "radii": [0.056, 0.045, 0.035, 0.026],
    },
    # Leg radius profile, keyed by fraction from top of column to sole.
    "leg_front": [(0.00, 0.222), (0.14, 0.212), (0.34, 0.196), (0.58, 0.182),
                  (0.78, 0.180), (0.90, 0.204), (1.00, 0.246)],
    "leg_rear": [(0.00, 0.228), (0.14, 0.218), (0.34, 0.201), (0.58, 0.185),
                 (0.78, 0.181), (0.90, 0.207), (1.00, 0.248)],
    "leg_straighten": 0.66,   # retain a subtle live bend from the horse rig
    "leg_spread_front": 0.015,  # push the columns outboard of the horse bones
    "leg_spread_rear": 0.012,
    "leg_top_z": 1.100,       # buried inside the barrel so no seam shows
    "sole_z": 0.020,
}

# The realistic FBX is authored and imported at horse-compatible centimetre
# units. A modest enlargement makes it read as a war elephant rather than a
# horse, without the tenfold error caused by importing centimetres as mm.
ELEPHANT_SCALE = 1.35

SEG = 26        # radial segments on limbs
RING_SEG = 36   # enough resolution for readable skin deformation


def profile_at(profile, t):
    """Interpolate a list of (t, value) control points."""
    for i in range(len(profile) - 1):
        t0, v0 = profile[i]
        t1, v1 = profile[i + 1]
        if t0 <= t <= t1:
            k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return v0 + (v1 - v0) * M.smoothstep(k)
    return profile[-1][1]


# ------------------------------------------------------------------ the model


def spine_loft():
    """Densify the midline; return (points, rx, rz, station->sample index)."""
    pts = [[0.0, y, z] for y, z, _, _ in SPINE]
    rad = [[rx, rz, 0.0] for _, _, rx, rz in SPINE]
    n = SPINE_SAMPLES
    dense = M.catmull_rom(pts, n)
    drad = M.catmull_rom(rad, n)
    rx = [max(0.006, r[0]) for r in drad]
    rz = [max(0.006, r[1]) for r in drad]
    k = len(SPINE) - 1
    at = lambda station: int(round(station / k * (n - 1)))
    return dense, rx, rz, at


def build_midline(mesh, uv):
    """Rump -> back -> neck -> skull -> face -> trunk, as one unbroken surface.

    Built as three tubes that share their boundary rings exactly, so the
    duplicated vertices weld when normals are averaged by position: no crack,
    but each span can carry its own bone weights.
    """
    dense, rx, rz, at = spine_loft()
    a, b = at(SPLIT_TORSO_HEAD), at(SPLIT_HEAD_TRUNK)

    # Real trunks flatten front-to-back as they descend. The ring frame keeps N
    # sideways and B fore-aft along the whole trunk, so squash (which flattens
    # B) reads correctly. It must start at 1.0: the first trunk ring is shared
    # with the head span, and any mismatch there would crack the seam.
    n_trunk = len(dense) - b
    trunk_squash = [1.0 - 0.25 * (i / (n_trunk - 1.0)) ** 1.5
                    for i in range(n_trunk)]

    spans = [
        ("torso", 0, a, True, False, None),
        ("head", a, b, False, False, None),
        ("trunk", b, len(dense) - 1, False, True, trunk_squash),
    ]
    for part, i0, i1, cap0, cap1, squash in spans:
        seg = dense[i0:i1 + 1]
        mesh.tube(seg, rx[i0:i1 + 1], rz[i0:i1 + 1], RING_SEG, part, uv[part],
                  cap_start=cap0, cap_end=cap1, up_hint=(0, 0, 1), squash=squash)


def crease_forehead(mesh):
    """Sink a groove down the midline of the skull.

    Deforms the head surface itself rather than adding knobs, which is what
    turns one round dome into the twin-domed forehead of an Asian elephant.
    """
    for i, p in enumerate(mesh.v):
        if mesh.part_of[i] != "head":
            continue
        x, y, z = p
        if z < 1.78 or not (1.06 < y < 1.40):
            continue
        # how far into the crown we are, 0 at the sides, 1 on top
        cap = M.smoothstep((z - 1.78) / 0.16)
        along = M.smoothstep(min((y - 1.06) / 0.14, (1.40 - y) / 0.14))
        groove = 0.052 * math.exp(-(x / 0.085) ** 2)
        lobe = 0.022 * math.exp(-((abs(x) - 0.170) / 0.095) ** 2)
        mesh.v[i][2] = z + (lobe - groove) * cap * along


def shape_hide(mesh):
    """Give the procedural loft the landmarks that keep it from reading as a toy.

    This is intentionally broad, low-amplitude deformation: the high-frequency
    wrinkles belong in a normal map later, while these forms need to remain
    readable from Bannerlord's normal camera distance.
    """
    for i, p in enumerate(mesh.v):
        part = mesh.part_of[i]
        x, y, z = p
        side = 1.0 if x >= 0.0 else -1.0

        if part == "torso":
            # A heavy animal has a chest tucked behind the foreleg and a small
            # belly fall between the columns, rather than a perfect sausage.
            chest = math.exp(-((y - 0.63) / 0.20) ** 2)
            belly = math.exp(-((y + 0.18) / 0.42) ** 2)
            flank = M.smoothstep((abs(x) - 0.18) / 0.24)
            if z < 1.10:
                p[2] -= 0.030 * belly * (1.0 - abs(x) / 0.48) ** 2
            p[0] += side * 0.025 * chest * flank

            # Two shallow skin breaks at the shoulder and hip interrupt the
            # manufactured cylinder silhouette without turning into noise.
            for crease_y in (-0.68, 0.72):
                crease = math.exp(-((y - crease_y) / 0.035) ** 2)
                p[0] -= side * 0.012 * crease * flank

        elif part == "head":
            # Strong cheek and temple mass, then a narrower bridge where the
            # face flows into the trunk. It also gives the eye a socket.
            cheek = math.exp(-((y - 1.285) / 0.15) ** 2
                             -((z - 1.560) / 0.17) ** 2)
            socket = math.exp(-((y - 1.365) / 0.070) ** 2
                              -((z - 1.690) / 0.065) ** 2)
            bridge = math.exp(-((y - 1.445) / 0.080) ** 2
                              -((z - 1.545) / 0.18) ** 2)
            p[0] += side * (0.040 * cheek - 0.014 * socket - 0.022 * bridge)
            p[2] -= 0.016 * cheek

        elif part == "trunk":
            # Transverse rings are much more visible on the lower trunk than
            # on the face. Scale the local cross-section around its centreline
            # rather than pushing all vertices in one world direction.
            t = max(0.0, min(1.0, (1.370 - z) / 0.94))
            rings = max(0.0, math.sin(t * math.pi * 10.0))
            fade = M.smoothstep((t - 0.18) / 0.70)
            p[0] *= 1.0 - 0.055 * rings * fade
            p[1] = 1.515 + (p[1] - 1.515) * (1.0 - 0.040 * rings * fade)


def build_tusks(mesh, uv):
    p = PROPORTIONS["tusk"]
    n = 14
    src = [i / (len(p["radii"]) - 1.0) for i in range(len(p["radii"]))]
    prof = list(zip(src, p["radii"]))
    r = [profile_at(prof, i / (n - 1.0)) for i in range(n)]
    for side, tag in ((1.0, "tusk_r"), (-1.0, "tusk_l")):
        line = M.catmull_rom([[q[0] * side, q[1], q[2]] for q in p["line"]], n)
        mesh.tube(line, r, r, 14, tag, uv[tag], up_hint=(0, 0, 1))


def build_ears(mesh, uv):
    e = PROPORTIONS["ear"]
    ox, oy, oz = e["origin"]

    for side, tag in ((1.0, "ear_r"), (-1.0, "ear_l")):
        down = M.norm([0.16 * side, -0.20, -1.0])
        back = M.norm([0.30 * side, -1.0, 0.10])
        outw = M.norm(M.cross(down, back))
        if outw[0] * side < 0:
            outw = M.mul(outw, -1.0)
        origin = [ox * side, oy, oz]

        def fn(u, v, origin=origin, down=down, back=back, outw=outw):
            # u: top -> bottom, v: front edge -> back edge.
            # A leaf outline: broadest a quarter of the way down, then
            # tapering to the rounded lobe that hangs by the jaw.
            span = e["span"] * math.sin(math.pi * (0.20 + 0.72 * u)) ** 0.5 \
                * (1.0 - 0.55 * u * u)
            span = max(span, 0.010)
            drop = u * e["drop"]
            fwd = -0.05 * u              # front edge sweeps back as it descends
            lateral = (v - 0.28) * span
            cup = e["cup"] * math.sin(math.pi * min(1.0, max(0.0, v))) \
                * (0.30 + 0.70 * u)
            p = M.add(origin, M.add(M.mul(down, drop),
                                    M.add(M.mul(back, lateral + fwd),
                                          M.mul(outw, cup))))
            return p, outw

        mesh.sheet(fn, 20, 15, tag, uv[tag], thickness=0.032)


def build_eyes(mesh, uv):
    c = PROPORTIONS["eye"]["centre"]
    r = PROPORTIONS["eye"]["radius"]
    for side, tag in ((1.0, "eye_r"), (-1.0, "eye_l")):
        mesh.ellipsoid([c[0] * side, c[1], c[2]], (r, r * 0.85, r), 12, 8,
                       tag, uv[tag])


def leg_column(bones, chain, straighten, spread, top_z, sole_z):
    """Turn a horse bone chain into a straightened, outboard elephant column."""
    pts = [list(bones[b]["pos"]) for b in chain]
    ax = sum(p[0] for p in pts) / len(pts)
    ay = sum(p[1] for p in pts) / len(pts)
    side = 1.0 if ax >= 0 else -1.0
    col = [[p[0] + (ax - p[0]) * straighten + side * spread,
            p[1] + (ay - p[1]) * straighten,
            p[2]] for p in pts]
    col.sort(key=lambda p: -p[2])
    # Discard bone joints that sit above the shoulder/hip line, otherwise the
    # column's wide top ring breaches the flank of the barrel.
    col = [p for p in col if p[2] < top_z]
    col.insert(0, [col[0][0], col[0][1], top_z])
    col.append([col[-1][0], col[-1][1], sole_z])
    return M.catmull_rom(col, 13)


def build_legs(mesh, bones, uv):
    chains = {
        "leg_fl": (["horselleg1", "horselleg2", "horselleg3", "horselleg4",
                    "horsellegankle", "horselfronthoof"], "leg_front", True),
        "leg_fr": (["horserleg1", "horserleg2", "horserleg3", "horserleg4",
                    "horserlegankle", "horserfronthoof"], "leg_front", True),
        "leg_rl": (["horselfemur", "horseltibia", "horsellargecannon",
                    "horselphalanx", "horselrearhoof"], "leg_rear", False),
        "leg_rr": (["horserfemur", "horsertibia", "horserlargecannon",
                    "horserphalanx", "horserrearthoof"], "leg_rear", False),
    }
    p = PROPORTIONS
    for tag, (chain, prof_name, is_front) in chains.items():
        spread = p["leg_spread_front"] if is_front else p["leg_spread_rear"]
        line = leg_column(bones, chain, p["leg_straighten"], spread,
                          p["leg_top_z"], p["sole_z"])
        n = len(line)
        prof = p[prof_name]
        r = [profile_at(prof, i / (n - 1.0)) for i in range(n)]
        mesh.tube(line, r, r, SEG, tag, uv[tag], up_hint=(0, 1, 0),
                  cap_start=True, cap_end=True)

        # Cushion-pad feet: a real elephant's foot spreads into a low dome on
        # the ground, it does not end in the tube's hemispherical cap. Flatten
        # everything within pad height of the sole and widen the footprint.
        foot, rad = line[-1], r[-1]
        pad_h = 0.055
        for i in mesh.part_verts(tag):
            q = mesh.v[i]
            if q[2] >= foot[2] + pad_h:
                continue
            t = 1.0 - (q[2] - foot[2]) / pad_h      # 1 at the sole, 0 at the rim
            q[2] = foot[2] + (q[2] - foot[2]) * (1.0 - 0.75 * t)
            flare = 1.0 + 0.10 * t
            q[0] = foot[0] + (q[0] - foot[0]) * flare
            q[1] = foot[1] + (q[1] - foot[1]) * flare

        # Toenails: Asian elephants carry five on the front feet, four behind.
        count = 5 if is_front else 4
        for k in range(count):
            a = (k - (count - 1) / 2.0) * (1.00 / max(count - 1, 1))
            mesh.ellipsoid([foot[0] + math.sin(a) * rad * 0.82,
                            foot[1] + math.cos(a) * rad * 0.95,
                            foot[2] + 0.082],
                           (0.040, 0.027, 0.027), 10, 6,
                           tag + "_nail", uv["nail"])


def build_tail(mesh, uv):
    p = PROPORTIONS["tail"]
    n = 10
    line = M.catmull_rom([list(q) for q in p["line"]], n)
    src = [i / (len(p["radii"]) - 1.0) for i in range(len(p["radii"]))]
    prof = list(zip(src, p["radii"]))
    r = [profile_at(prof, i / (n - 1.0)) for i in range(n)]
    mesh.tube(line, r, r, 12, "tail", uv["tail"], up_hint=(0, 1, 0))
    tip = line[-1]
    tuft = [[tip[0], tip[1], tip[2]],
            [tip[0], tip[1] - 0.02, tip[2] - 0.09],
            [tip[0], tip[1] - 0.03, tip[2] - 0.17]]
    mesh.tube(tuft, [0.030, 0.048, 0.030], [0.030, 0.030, 0.020],
              10, "tail_tuft", uv["tail"], up_hint=(0, 1, 0))


def _uv_atlas(parts):
    """Give every part its own horizontal band in UV space."""
    n = len(parts)
    return {p: (0.0, i / n, 1.0, (i + 1) / n) for i, p in enumerate(parts)}


def _rebalance_uv(mesh, parts):
    """Rescale each part's UV band so texel density tracks surface area.

    Every part is built into an equal-height band; that wastes texture on the
    toenails and starves the torso, which is where the hide albedo has to read.
    Bands are stretched or squeezed in v (the along-body direction of tubes)
    around their own span, so no island overlaps another.
    """
    area = {}
    for part, corners in mesh.faces:
        area[part] = area.get(part, 0.0) + M.length(mesh.face_normal(corners)) * 0.5
    w = {p: max(area.get(p, 0.0), 0.012) for p in parts}
    total = sum(w.values())
    n = len(parts)
    acc = 0.0
    for i, p in enumerate(parts):
        h = w[p] / total
        lo0, hi0 = i / n, (i + 1) / n          # the equal band it was built in
        for vi, part in enumerate(mesh.part_of):
            if part != p:
                continue
            v = mesh.vt[vi][1]
            mesh.vt[vi][1] = acc + (v - lo0) / (hi0 - lo0) * h
        acc += h


PARTS = [
    "torso", "head", "trunk", "tusk_l", "tusk_r",
    "ear_l", "ear_r", "eye_l", "eye_r", "leg_fl", "leg_fr", "leg_rl", "leg_rr",
    "leg_fl_nail", "leg_fr_nail", "leg_rl_nail", "leg_rr_nail", "nail",
    "tail", "tail_tuft",
]


def build(bones):
    uv = _uv_atlas(PARTS)
    mesh = M.Mesh()
    build_midline(mesh, uv)
    crease_forehead(mesh)
    shape_hide(mesh)
    build_tusks(mesh, uv)
    build_ears(mesh, uv)
    build_eyes(mesh, uv)
    build_legs(mesh, bones, uv)
    build_tail(mesh, uv)
    _rebalance_uv(mesh, PARTS)
    for part in {p for p in mesh.part_of}:
        mesh.orient_outward(part)
    return mesh


# ------------------------------------------------------------------- skinning

SPINE_BONES = ["horsepelvis", "horsespine1", "horsespine2", "horsespine3",
               "horseneck1", "horseneck2"]
HEAD = ["horse_head", "horseneck2"]
HEAD_ONLY = ["horse_head"]
FL = ["horselleg1", "horselleg2", "horselleg3", "horselleg4",
      "horsellegankle", "horselfronthoof", "horsespine3"]
FR = ["horserleg1", "horserleg2", "horserleg3", "horserleg4",
      "horserlegankle", "horserfronthoof", "horsespine3"]
RL = ["horselfemur", "horseltibia", "horsellargecannon", "horselphalanx",
      "horselrearhoof", "horsepelvis"]
RR = ["horserfemur", "horsertibia", "horserlargecannon", "horserphalanx",
      "horserrearthoof", "horsepelvis"]
TAIL = ["horsetail1", "horsetail2", "horsetail3", "horsepelvis"]

PART_BONES = {
    "torso": SPINE_BONES,
    "head": HEAD,
    "trunk": HEAD_ONLY, "tusk_l": HEAD_ONLY, "tusk_r": HEAD_ONLY,
    "ear_l": HEAD, "ear_r": HEAD, "eye_l": HEAD_ONLY, "eye_r": HEAD_ONLY,
    "leg_fl": FL, "leg_fr": FR, "leg_rl": RL, "leg_rr": RR,
    "leg_fl_nail": FL, "leg_fr_nail": FR, "leg_rl_nail": RL, "leg_rr_nail": RR,
    "tail": TAIL, "tail_tuft": TAIL,
}


# ---------------------------------------------------------------------- howdah


def build_howdah():
    """The fighting tower, as a separate mesh -> shipped as a HorseHarness."""
    uv = _uv_atlas(["deck", "rail", "post", "girth"])
    m = M.Mesh()

    deck_z = 1.560
    m.tube([[0.0, -0.54, deck_z], [0.0, 0.52, deck_z]], [0.46, 0.46],
           [0.045, 0.045], 4, "deck", uv["deck"], up_hint=(0, 0, 1),
           roll=math.pi / 4)

    rail_z = deck_z + 0.32
    for sx in (-0.44, 0.44):
        m.tube([[sx, -0.52, rail_z], [sx, 0.50, rail_z]],
               [0.036, 0.036], [0.036, 0.036], 6, "rail", uv["rail"],
               up_hint=(0, 0, 1))
    for sy in (-0.52, 0.50):
        m.tube([[-0.44, sy, rail_z], [0.44, sy, rail_z]],
               [0.036, 0.036], [0.036, 0.036], 6, "rail", uv["rail"],
               up_hint=(0, 0, 1))
    for px in (-0.42, 0.42):
        for py in (-0.50, -0.17, 0.16, 0.48):
            m.tube([[px, py, deck_z], [px, py, rail_z + 0.03]],
                   [0.030, 0.026], [0.030, 0.026], 6, "post", uv["post"],
                   up_hint=(0, 1, 0))

    # Girth straps passing under the barrel, holding the deck on.
    for gy in (-0.34, 0.36):
        ring = []
        for k in range(29):
            a = math.pi * (-0.5 + k / 28.0 * 2.0)
            ring.append([math.sin(a) * 0.442, gy, 1.120 + math.cos(a) * 0.418])
        m.tube(ring, [0.032] * 29, [0.014] * 29, 6, "girth", uv["girth"],
               up_hint=(0, 1, 0), cap_start=False, cap_end=False)

    for part in {p for p in m.part_of}:
        m.orient_outward(part)
    return m


HOWDAH_BONES = {
    "deck": ["horsespine1", "horsespine2", "horsespine3"],
    "rail": ["horsespine1", "horsespine2", "horsespine3"],
    "post": ["horsespine1", "horsespine2", "horsespine3"],
    "girth": ["horsespine1", "horsespine2", "horsespine3"],
}


# ------------------------------------------------------------------------ main


def load_bones():
    import skeleton
    all_nodes, bone_nodes = skeleton.load(order="ZYX")
    bones = {n: {"index": b["index"], "parent": b["bone_parent"], "pos": b["pos"]}
             for n, b in bone_nodes.items()}
    return all_nodes, bones


def main():
    all_nodes, bones = load_bones()

    out = os.path.join(os.path.dirname(HERE), "art")
    os.makedirs(out, exist_ok=True)

    mesh = build(bones)
    s = mesh.stats()
    print(f"elephant : {s['verts']:>6} verts  {s['tris']:>6} tris")
    for ax in "xyz":
        lo, hi = s["bounds"][ax]
        print(f"   {ax}: {lo:7.3f} .. {hi:7.3f}   (span {hi - lo:.3f})")
    k = ELEPHANT_SCALE
    print(f"   at skeleton scale {k}: {s['bounds']['z'][1] * k:.2f} m to the crown,"
          f" {(s['bounds']['y'][1] - s['bounds']['y'][0]) * k:.2f} m long,"
          f" {(s['bounds']['x'][1] - s['bounds']['x'][0]) * k:.2f} m wide")

    mesh.write_obj(os.path.join(out, "war_elephant.obj"))
    mesh.write_json(os.path.join(out, "war_elephant.json"), {"scale": k})

    how = build_howdah()
    hs = how.stats()
    print(f"howdah   : {hs['verts']:>6} verts  {hs['tris']:>6} tris")
    how.write_obj(os.path.join(out, "elephant_howdah.obj"))
    how.write_json(os.path.join(out, "elephant_howdah.json"))

    weights = M.skin(mesh, bones, PART_BONES)
    hweights = M.skin(how, bones, HOWDAH_BONES)
    used = {}
    for w in weights:
        for name, val in w:
            used[name] = used.get(name, 0.0) + val
    with open(os.path.join(out, "skin_report.json"), "w", encoding="utf-8") as f:
        json.dump({"bone_influence_mass":
                   {k2: round(v, 1) for k2, v in
                    sorted(used.items(), key=lambda kv: -kv[1])}}, f, indent=2)
    print(f"skinned  : {len(weights)} + {len(hweights)} verts across "
          f"{len(used)} bones")

    import fbx_write
    r1 = fbx_write.write(os.path.join(out, "war_elephant.fbx"), mesh, bones,
                         weights, all_nodes, mesh_name="war_elephant",
                         texture_relative="textures/elephant_hide_albedo_v2.png")
    fbx_write.write(os.path.join(out, "elephant_howdah.fbx"), how, bones,
                    hweights, all_nodes, mesh_name="elephant_howdah")
    print(f"fbx      : {r1['clusters']} skin clusters")
    print(f"\nwrote -> {out}")


if __name__ == "__main__":
    main()
