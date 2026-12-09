"""Tiny software renderer -> PNG. No dependencies; used to eyeball the model.

Usage: py tools/render.py [--rig] [--parts] [-o out.png]
"""

import math
import os
import struct
import sys
import zlib

import meshlib as M

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(HERE), "art")

PART_TINT = {
    "body": (0.52, 0.50, 0.48), "neck": (0.50, 0.48, 0.46),
    "skull": (0.55, 0.53, 0.50), "face": (0.53, 0.51, 0.48),
    "jaw": (0.50, 0.48, 0.45), "trunk": (0.48, 0.46, 0.44),
    "tusk_l": (0.90, 0.88, 0.80), "tusk_r": (0.90, 0.88, 0.80),
    "ear_l": (0.46, 0.44, 0.43), "ear_r": (0.46, 0.44, 0.43),
    "eye_l": (0.12, 0.10, 0.09), "eye_r": (0.12, 0.10, 0.09),
    "tail": (0.48, 0.46, 0.44), "tail_tuft": (0.20, 0.18, 0.17),
    "deck": (0.42, 0.30, 0.18), "rail": (0.38, 0.27, 0.16),
    "post": (0.36, 0.26, 0.15), "girth": (0.30, 0.22, 0.14),
}
DEFAULT_TINT = (0.50, 0.48, 0.46)
NAIL_TINT = (0.72, 0.70, 0.64)


def tint_for(part):
    if part.endswith("_nail"):
        return NAIL_TINT
    if part.startswith("leg_"):
        return (0.49, 0.47, 0.45)
    return PART_TINT.get(part, DEFAULT_TINT)


def write_png(path, w, h, pixels):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row = pixels[y * w * 3:(y + 1) * w * 3]
        raw.extend(row)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def rot_matrix(yaw, pitch):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    # world (x right, y forward, z up) -> view (x right, y up, z toward camera)
    return [
        [cy, -sy, 0.0],
        [sy * sp, cy * sp, cp],
        [sy * cp, cy * cp, -sp],
    ]


class Panel:
    def __init__(self, w, h, bg=(0.13, 0.14, 0.16)):
        self.w, self.h = w, h
        self.col = [list(bg) for _ in range(w * h)]
        self.z = [1e30] * (w * h)

    def shade(self, n, base):
        # View space: -Z points at the camera, so the lights do too.
        key = max(0.0, n[0] * -0.36 + n[1] * 0.42 + n[2] * -0.84)
        fill = max(0.0, n[0] * 0.62 + n[1] * 0.18 + n[2] * -0.38) * 0.34
        rim = max(0.0, n[0] * 0.18 + n[1] * -0.72 + n[2] * -0.20) ** 3
        out = []
        for c, w in zip(base, (1.02, 1.0, 0.97)):
            v = c * (0.30 + 1.00 * key + fill) * w + rim * 0.30
            out.append(max(0.0, min(1.0, v)))
        return out

    def tri(self, p0, p1, p2, n0, n1, n2, base):
        minx = max(0, int(min(p0[0], p1[0], p2[0])))
        maxx = min(self.w - 1, int(max(p0[0], p1[0], p2[0])) + 1)
        miny = max(0, int(min(p0[1], p1[1], p2[1])))
        maxy = min(self.h - 1, int(max(p0[1], p1[1], p2[1])) + 1)
        if minx > maxx or miny > maxy:
            return
        d = ((p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1]))
        if abs(d) < 1e-9:
            return
        for y in range(miny, maxy + 1):
            for x in range(minx, maxx + 1):
                px, py = x + 0.5, y + 0.5
                a = ((p1[1] - p2[1]) * (px - p2[0]) + (p2[0] - p1[0]) * (py - p2[1])) / d
                if a < 0 or a > 1:
                    continue
                b = ((p2[1] - p0[1]) * (px - p2[0]) + (p0[0] - p2[0]) * (py - p2[1])) / d
                if b < 0 or b > 1:
                    continue
                c = 1.0 - a - b
                if c < 0:
                    continue
                z = a * p0[2] + b * p1[2] + c * p2[2]
                i = y * self.w + x
                if z >= self.z[i]:
                    continue
                self.z[i] = z
                n = M.norm([a * n0[k] + b * n1[k] + c * n2[k] for k in range(3)])
                self.col[i] = self.shade(n, base)

    def line(self, p0, p1, rgb, ignore_z=True):
        steps = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))) + 1
        for s in range(steps + 1):
            t = s / float(steps)
            x, y = int(p0[0] + (p1[0] - p0[0]) * t), int(p0[1] + (p1[1] - p0[1]) * t)
            if 0 <= x < self.w and 0 <= y < self.h:
                i = y * self.w + x
                if ignore_z or (p0[2] + (p1[2] - p0[2]) * t) < self.z[i]:
                    self.col[i] = list(rgb)


def render_view(mesh, normals, w, h, yaw, pitch, bounds, label_grid=True,
                rig=None, part_colors=True, zoom=0.86):
    p = Panel(w, h)
    R = rot_matrix(yaw, pitch)

    (lx, hx), (ly, hy), (lz, hz) = bounds
    cx, cy, cz = (lx + hx) / 2, (ly + hy) / 2, (lz + hz) / 2
    span = max(hx - lx, hy - ly, hz - lz)
    scale = min(w, h) * zoom / span

    def project(v):
        d = [v[0] - cx, v[1] - cy, v[2] - cz]
        vx = R[0][0] * d[0] + R[0][1] * d[1] + R[0][2] * d[2]
        vy = R[1][0] * d[0] + R[1][1] * d[1] + R[1][2] * d[2]
        vz = R[2][0] * d[0] + R[2][1] * d[1] + R[2][2] * d[2]
        return [w / 2 + vx * scale, h / 2 - vy * scale, vz]

    def rot_n(n):
        return [R[0][0] * n[0] + R[0][1] * n[1] + R[0][2] * n[2],
                R[1][0] * n[0] + R[1][1] * n[1] + R[1][2] * n[2],
                R[2][0] * n[0] + R[2][1] * n[1] + R[2][2] * n[2]]

    # ground grid
    if label_grid:
        for gx in range(-3, 4):
            a = project([gx * 0.5, -2.0, 0.0])
            b = project([gx * 0.5, 2.0, 0.0])
            p.line(a, b, (0.19, 0.20, 0.23))
        for gy in range(-4, 5):
            a = project([-1.5, gy * 0.5, 0.0])
            b = project([1.5, gy * 0.5, 0.0])
            p.line(a, b, (0.19, 0.20, 0.23))

    proj = [project(v) for v in mesh.v]
    nrm = [rot_n(n) for n in normals]

    for part, corners in mesh.faces:
        base = tint_for(part) if part_colors else DEFAULT_TINT
        for k in range(1, len(corners) - 1):
            i0, i1, i2 = corners[0], corners[k], corners[k + 1]
            p.tri(proj[i0], proj[i1], proj[i2], nrm[i0], nrm[i1], nrm[i2], base)

    if rig:
        for a, b in rig:
            p.line(project(a), project(b), (1.0, 0.35, 0.15))

    return p


def compose(panels, cols, w, h, gap=4):
    rows = (len(panels) + cols - 1) // cols
    W, H = cols * w + (cols + 1) * gap, rows * h + (rows + 1) * gap
    buf = bytearray([26] * (W * H * 3))
    for k, p in enumerate(panels):
        r, c = k // cols, k % cols
        ox, oy = gap + c * (w + gap), gap + r * (h + gap)
        for y in range(h):
            base = ((oy + y) * W + ox) * 3
            for x in range(w):
                col = p.col[y * w + x]
                o = base + x * 3
                buf[o] = int(col[0] * 255)
                buf[o + 1] = int(col[1] * 255)
                buf[o + 2] = int(col[2] * 255)
    return W, H, buf


def main():
    import elephant
    import skeleton

    all_nodes, bone_nodes = skeleton.load(order="ZYX")
    bones = {n: {"index": b["index"], "parent": b["bone_parent"], "pos": b["pos"]}
             for n, b in bone_nodes.items()}

    mesh = elephant.build(bones)
    show_rig = "--rig" in sys.argv
    with_howdah = "--howdah" in sys.argv

    if with_howdah:
        how = elephant.build_howdah()
        off = len(mesh.v)
        mesh.v += how.v
        mesh.vt += how.vt
        mesh.part_of += how.part_of
        mesh.faces += [(p, [i + off for i in c]) for p, c in how.faces]

    rig = None
    if show_rig:
        segs = M.bone_segments(bones)
        rig = [segs[n] for n in bones]

    normals = mesh.vertex_normals(True)
    s = mesh.stats()
    bounds = (s["bounds"]["x"], s["bounds"]["y"], s["bounds"]["z"])
    # keep all views on one consistent cube so proportions are comparable
    cube = (bounds[0], bounds[1], bounds[2])

    size = 460
    views = [
        ("front",         math.radians(180), math.radians(3)),
        ("three-quarter", math.radians(140), math.radians(16)),
        ("side",          math.radians(90),  math.radians(0)),
        ("top",           math.radians(0),   math.radians(88)),
    ]
    panels = []
    for name, yaw, pitch in views:
        print(f"  rendering {name} ...")
        panels.append(render_view(mesh, normals, size, size, yaw, pitch, cube,
                                  rig=rig))

    W, H, buf = compose(panels, 2, size, size)
    out = os.path.join(ART, "preview.png")
    if "-o" in sys.argv:
        out = sys.argv[sys.argv.index("-o") + 1]
    write_png(out, W, H, buf)
    print(f"wrote {out}  ({W}x{H})")


if __name__ == "__main__":
    main()
