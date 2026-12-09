"""Small pure-Python polygon-mesh toolkit: surface builders, normals, skinning, IO.

Coordinate frame matches the Bannerlord rigs: +X right, +Y forward, +Z up, metres.
"""

import json
import math

# ---------------------------------------------------------------- vector math


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def mul(a, s):
    return [a[0] * s, a[1] * s, a[2] * s]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def length(a):
    return math.sqrt(dot(a, a))


def norm(a):
    n = length(a)
    return [a[0] / n, a[1] / n, a[2] / n] if n > 1e-12 else [0.0, 0.0, 1.0]


def lerp(a, b, t):
    return [a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t]


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def catmull_rom(points, samples):
    """Resample a polyline as a smooth Catmull-Rom spline."""
    if len(points) < 3:
        return [lerp(points[0], points[-1], i / (samples - 1.0)) for i in range(samples)]
    pts = [points[0]] + list(points) + [points[-1]]
    out = []
    segs = len(pts) - 3
    for i in range(samples):
        u = i / (samples - 1.0) * segs
        k = min(int(u), segs - 1)
        t = u - k
        p0, p1, p2, p3 = pts[k], pts[k + 1], pts[k + 2], pts[k + 3]
        t2, t3 = t * t, t * t * t
        out.append([
            0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t
                   + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                   + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3)
            for c in range(3)])
    return out


def frames(points, up_hint=(0.0, 0.0, 1.0)):
    """Parallel-transport frames along a polyline: list of (tangent, n, b)."""
    n = len(points)
    tangents = []
    for i in range(n):
        if i == 0:
            t = sub(points[1], points[0])
        elif i == n - 1:
            t = sub(points[-1], points[-2])
        else:
            t = sub(points[i + 1], points[i - 1])
        tangents.append(norm(t))

    ref = list(up_hint)
    if abs(dot(ref, tangents[0])) > 0.95:
        ref = [1.0, 0.0, 0.0]
    nrm = norm(sub(ref, mul(tangents[0], dot(ref, tangents[0]))))

    out = []
    for i in range(n):
        t = tangents[i]
        if i > 0:  # transport previous normal onto the new tangent
            nrm = norm(sub(nrm, mul(t, dot(nrm, t))))
        b = norm(cross(t, nrm))
        out.append((t, nrm, b))
    return out


# --------------------------------------------------------------------- mesh


class Mesh:
    def __init__(self):
        self.v = []          # positions
        self.vt = []         # uvs
        self.faces = []      # (part, [(vi, ti), ...])
        self.part_of = []    # part name per vertex

    def add_vert(self, p, uv, part):
        self.v.append(list(p))
        self.vt.append(list(uv))
        self.part_of.append(part)
        return len(self.v) - 1

    def add_face(self, part, corners):
        self.faces.append((part, list(corners)))

    def part_verts(self, part):
        return [i for i, p in enumerate(self.part_of) if p == part]

    # ---- builders

    def tube(self, centerline, rx, rz, seg, part, uvbox=(0, 0, 1, 1),
             cap_start=True, cap_end=True, up_hint=(0, 0, 1), roll=0.0,
             squash=None):
        """Loft a closed tube. rx/rz are per-ring radii along the two frame axes.

        squash, if given, is a per-ring factor <=1 that flattens the ring in
        the B direction (rz *= squash). rx is widened by 1/sqrt(squash) so the
        cross-section keeps its area while its shape changes.
        """
        n = len(centerline)
        if squash is None:
            squash = [1.0] * n
        fr = frames(centerline, up_hint)
        u0, v0, u1, v1 = uvbox
        rings = []
        for i, c in enumerate(centerline):
            _, N, B = fr[i]
            sq = max(0.25, squash[i])
            rxi = rx[i] / math.sqrt(sq)
            rzi = rz[i] * sq
            ring = []
            for j in range(seg):
                a = 2.0 * math.pi * j / seg + roll
                p = add(c, add(mul(N, rxi * math.cos(a)), mul(B, rzi * math.sin(a))))
                uv = (u0 + (u1 - u0) * (j / float(seg)),
                      v0 + (v1 - v0) * (i / float(n - 1)))
                ring.append(self.add_vert(p, uv, part))
            # duplicate seam vertex for clean UVs
            p0 = self.v[ring[0]]
            ring.append(self.add_vert(p0, (u1, v0 + (v1 - v0) * (i / float(n - 1))), part))
            rings.append(ring)

        for i in range(n - 1):
            a, b = rings[i], rings[i + 1]
            for j in range(seg):
                self.add_face(part, [a[j], a[j + 1], b[j + 1], b[j]])

        if cap_start:
            self._cap(rings[0], centerline[0], part, seg, reverse=True)
        if cap_end:
            self._cap(rings[-1], centerline[-1], part, seg, reverse=False)
        return rings

    def _cap(self, ring, center, part, seg, reverse):
        c = self.add_vert(center, (0.5, 0.5), part)
        for j in range(seg):
            tri = [c, ring[j], ring[j + 1]]
            if reverse:
                tri.reverse()
            self.add_face(part, tri)

    def sheet(self, fn, nu, nv, part, uvbox=(0, 0, 1, 1), thickness=0.0):
        """Build a surface from fn(u,v)->(point, normal). Closed shell if thickness>0."""
        u0, v0, u1, v1 = uvbox
        half = thickness * 0.5

        def make(side):
            grid = []
            for i in range(nu):
                row = []
                for j in range(nv):
                    u, vv = i / (nu - 1.0), j / (nv - 1.0)
                    p, nvec = fn(u, vv)
                    # taper thickness to zero at the rim so the shell closes cleanly
                    edge = min(u, 1 - u, vv, 1 - vv) * 4.0
                    t = half * smoothstep(min(1.0, edge))
                    q = add(p, mul(nvec, t * side))
                    row.append(self.add_vert(
                        q, (u0 + (u1 - u0) * u, v0 + (v1 - v0) * vv), part))
                grid.append(row)
            return grid

        front = make(1.0)
        for i in range(nu - 1):
            for j in range(nv - 1):
                self.add_face(part, [front[i][j], front[i][j + 1],
                                     front[i + 1][j + 1], front[i + 1][j]])
        if thickness > 0:
            back = make(-1.0)
            for i in range(nu - 1):
                for j in range(nv - 1):
                    self.add_face(part, [back[i][j], back[i + 1][j],
                                         back[i + 1][j + 1], back[i][j + 1]])
        return front

    def ellipsoid(self, center, radii, seg_u, seg_v, part, uvbox=(0, 0, 1, 1),
                  warp=None):
        """UV-sphere scaled by `radii`; optional warp(p, u, v) for shaping."""
        u0, v0, u1, v1 = uvbox
        rows = []
        for j in range(seg_v + 1):
            phi = math.pi * j / seg_v
            row = []
            for i in range(seg_u + 1):
                th = 2.0 * math.pi * i / seg_u
                d = [math.sin(phi) * math.cos(th), math.sin(phi) * math.sin(th),
                     math.cos(phi)]
                p = [center[c] + d[c] * radii[c] for c in range(3)]
                if warp:
                    p = warp(p, i / float(seg_u), j / float(seg_v))
                row.append(self.add_vert(
                    p, (u0 + (u1 - u0) * i / seg_u, v0 + (v1 - v0) * j / seg_v), part))
            rows.append(row)
        for j in range(seg_v):
            for i in range(seg_u):
                a, b = rows[j], rows[j + 1]
                if j == 0:
                    self.add_face(part, [a[i], b[i + 1], b[i]])
                elif j == seg_v - 1:
                    self.add_face(part, [a[i], a[i + 1], b[i]])
                else:
                    self.add_face(part, [a[i], a[i + 1], b[i + 1], b[i]])
        return rows

    # ---- post-process

    def face_normal(self, corners):
        n = [0.0, 0.0, 0.0]
        k = len(corners)
        for i in range(k):  # Newell
            p, q = self.v[corners[i]], self.v[corners[(i + 1) % k]]
            n[0] += (p[1] - q[1]) * (p[2] + q[2])
            n[1] += (p[2] - q[2]) * (p[0] + q[0])
            n[2] += (p[0] - q[0]) * (p[1] + q[1])
        return n

    def orient_outward(self, part):
        """Flip a part's winding if its faces mostly point at its own centroid."""
        idx = [i for i, (p, _) in enumerate(self.faces) if p == part]
        if not idx:
            return
        vs = self.part_verts(part)
        c = [sum(self.v[i][k] for i in vs) / len(vs) for k in range(3)]
        score = 0.0
        for i in idx:
            corners = self.faces[i][1]
            n = self.face_normal(corners)
            mid = [sum(self.v[k][j] for k in corners) / len(corners) for j in range(3)]
            score += dot(n, sub(mid, c))
        if score < 0:
            for i in idx:
                self.faces[i][1].reverse()

    def vertex_normals(self, smooth_across_parts=False):
        nrm = [[0.0, 0.0, 0.0] for _ in self.v]
        for part, corners in self.faces:
            n = self.face_normal(corners)
            for ci in corners:
                nrm[ci] = add(nrm[ci], n)
        # weld coincident vertices so parts read as one surface where they touch
        if smooth_across_parts:
            buckets = {}
            for i, p in enumerate(self.v):
                key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
                buckets.setdefault(key, []).append(i)
            for group in buckets.values():
                if len(group) > 1:
                    s = [0.0, 0.0, 0.0]
                    for i in group:
                        s = add(s, nrm[i])
                    for i in group:
                        nrm[i] = s
        return [norm(n) for n in nrm]

    def stats(self):
        tris = sum(len(c) - 2 for _, c in self.faces)
        xs = [p[0] for p in self.v]
        ys = [p[1] for p in self.v]
        zs = [p[2] for p in self.v]
        return {
            "verts": len(self.v), "faces": len(self.faces), "tris": tris,
            "bounds": {"x": (min(xs), max(xs)), "y": (min(ys), max(ys)),
                       "z": (min(zs), max(zs))},
        }

    # ---- IO

    def write_obj(self, path, mtl=None):
        with open(path, "w", encoding="utf-8") as f:
            f.write("# Bannerlord war elephant - generated by tools/elephant.py\n")
            if mtl:
                f.write(f"mtllib {mtl}\n")
            for p in self.v:
                f.write("v %.5f %.5f %.5f\n" % (p[0], p[1], p[2]))
            for t in self.vt:
                f.write("vt %.5f %.5f\n" % (t[0], t[1]))
            for n in self.vertex_normals(True):
                f.write("vn %.5f %.5f %.5f\n" % (n[0], n[1], n[2]))
            cur = None
            for part, corners in self.faces:
                if part != cur:
                    f.write(f"g {part}\no_{part}\n")
                    if mtl:
                        f.write(f"usemtl {part}\n")
                    cur = part
                f.write("f " + " ".join(
                    f"{i + 1}/{i + 1}/{i + 1}" for i in corners) + "\n")

    def write_json(self, path, extra=None):
        """Triangulated, flat arrays - for the browser preview."""
        nrm = self.vertex_normals(True)
        parts = sorted({p for p in self.part_of})
        pid = {p: i for i, p in enumerate(parts)}
        tris = []
        for part, c in self.faces:
            for k in range(1, len(c) - 1):
                tris += [c[0], c[k], c[k + 1]]
        data = {
            "parts": parts,
            "position": [round(x, 4) for p in self.v for x in p],
            "normal": [round(x, 4) for n in nrm for x in n],
            "uv": [round(x, 4) for t in self.vt for x in t],
            "partIndex": [pid[p] for p in self.part_of],
            "index": tris,
        }
        if extra:
            data.update(extra)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        return data


# ------------------------------------------------------------------ skinning


def bone_segments(bones):
    """Segment (a, b) representing each bone's body, plus a stub for leaves."""
    kids = {}
    for name, b in bones.items():
        if b["parent"]:
            kids.setdefault(b["parent"], []).append(name)
    segs = {}
    for name, b in bones.items():
        a = b["pos"]
        ch = kids.get(name, [])
        if ch:
            tip = [sum(bones[c]["pos"][k] for c in ch) / len(ch) for k in range(3)]
        elif b["parent"]:
            tip = add(a, mul(norm(sub(a, bones[b["parent"]]["pos"])), 0.12))
        else:
            tip = add(a, [0, 0, 0.12])
        segs[name] = (a, tip)
    return segs


def dist_to_segment(p, a, b):
    ab = sub(b, a)
    denom = dot(ab, ab)
    t = 0.0 if denom < 1e-12 else max(0.0, min(1.0, dot(sub(p, a), ab) / denom))
    return length(sub(p, add(a, mul(ab, t))))


def skin(mesh, bones, part_bones, falloff=3.0, max_influences=4):
    """Distance-weighted skin. part_bones maps a part name to its allowed bones."""
    segs = bone_segments(bones)
    out = []
    for i, p in enumerate(mesh.v):
        allowed = part_bones.get(mesh.part_of[i]) or list(bones.keys())
        scored = []
        for name in allowed:
            a, b = segs[name]
            d = dist_to_segment(p, a, b)
            scored.append((1.0 / (d ** falloff + 1e-6), name))
        scored.sort(reverse=True)
        top = scored[:max_influences]
        total = sum(w for w, _ in top)
        out.append([(n, w / total) for w, n in top])
    return out
