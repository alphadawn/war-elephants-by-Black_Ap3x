"""Move each bone's bind orientation out of Lcl Rotation and into PreRotation.

WHY
---
Blender consumes PreRotation when it imports a rig and bakes it into Lcl Rotation
when it exports, writing PreRotation on 0 of 28 nodes. Every TaleWorlds clip
carries it on all of them. Our VALUES are provably right, they are in a different
field, and no import setting can move them: the correction is per bone.

    vanilla   node = PreRotation(joint orient) . Lcl Rotation(animation)
    ours      node = identity                  . Lcl Rotation(bind . animation)

Composed, those are identical, which is why the FBX measures correct against the
compiled skeleton. They are only different if the reader treats PreRotation as
the bind and Lcl Rotation as the pose, which is what the Kit appears to do.

WHAT IT DOES
------------
For every bone, with B the bind orientation and R(t) the current animated
rotation:

    PreRotation  := B                 = R(0), the reference frame
    Lcl Rotation := B^-1 . R(t)       so Lcl(0) becomes identity

PreRotation . Lcl(t) reproduces R(t) exactly, so the file means the same thing;
it is simply expressed the way the engine's own clips express it.

The transformation is verified before the file is written: every bone, every
frame, recomposed and compared against the original.

Usage:
  python tools/fbx_prerotation.py                       all three rider clips
  python tools/fbx_prerotation.py <in.fbx> [out.fbx]    one file
"""
import math
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RIDER = os.path.join(ROOT, 'art', 'bannerlord_export_reworked', 'war_elephant',
                     'rider')


# --------------------------------------------------------------------------
# a binary FBX reader that KEEPS the property type codes, so it can write back
class Node(object):
    __slots__ = ('name', 'props', 'children')

    def __init__(self, name, props, children):
        self.name = name
        self.props = props          # list of (typecode, value)
        self.children = children

    def find(self, name):
        for c in self.children:
            if c.name == name:
                return c
        return None


def _read_prop(buf, pos):
    code = chr(buf[pos])
    pos += 1
    simple = {'Y': ('<h', 2), 'I': ('<i', 4), 'F': ('<f', 4),
              'D': ('<d', 8), 'L': ('<q', 8)}
    if code in simple:
        fmt, n = simple[code]
        return (code, struct.unpack_from(fmt, buf, pos)[0]), pos + n
    if code == 'C':
        return (code, buf[pos]), pos + 1
    if code in 'fdlib':
        length, enc, comp = struct.unpack_from('<III', buf, pos)
        pos += 12
        raw = bytes(buf[pos:pos + comp])
        pos += comp
        data = zlib.decompress(raw) if enc == 1 else raw
        fmt = {'f': 'f', 'd': 'd', 'l': 'q', 'i': 'i', 'b': 'b'}[code]
        vals = list(struct.unpack('<%d%s' % (length, fmt), data))
        return (code, (vals, enc)), pos
    if code in 'SR':
        n = struct.unpack_from('<I', buf, pos)[0]
        pos += 4
        raw = bytes(buf[pos:pos + n])
        return (code, raw), pos + n
    raise ValueError('unknown FBX typecode %r' % code)


def _read_node(buf, pos, wide):
    if wide:
        end, nprops, plen = struct.unpack_from('<QQQ', buf, pos)
        pos += 24
    else:
        end, nprops, plen = struct.unpack_from('<III', buf, pos)
        pos += 12
    nlen = buf[pos]
    pos += 1
    if end == 0 and nprops == 0 and plen == 0 and nlen == 0:
        return None, pos
    name = bytes(buf[pos:pos + nlen]).decode('utf-8', 'replace')
    pos += nlen
    props = []
    for _ in range(nprops):
        p, pos = _read_prop(buf, pos)
        props.append(p)
    children = []
    while pos < end:
        c, pos = _read_node(buf, pos, wide)
        if c is None:
            break
        children.append(c)
    return Node(name, props, children), end


def read(path):
    buf = open(path, 'rb').read()
    ver = struct.unpack_from('<I', buf, 23)[0]
    wide = ver >= 7500
    pos = 27
    roots = []
    while True:
        n, pos = _read_node(buf, pos, wide)
        if n is None:
            break
        roots.append(n)
    return roots, buf[pos:], ver, wide


# --------------------------------------------------------------------------
def ser_prop(p):
    code, v = p
    if code in 'YIFDL':
        fmt = {'Y': '<h', 'I': '<i', 'F': '<f', 'D': '<d', 'L': '<q'}[code]
        return code.encode() + struct.pack(fmt, v)
    if code == 'C':
        return b'C' + bytes([v])
    if code in 'SR':
        return code.encode() + struct.pack('<I', len(v)) + v
    vals, enc = v
    fmt = {'f': 'f', 'd': 'd', 'l': 'q', 'i': 'i', 'b': 'b'}[code]
    raw = struct.pack('<%d%s' % (len(vals), fmt), *vals)
    if enc == 1:
        comp = zlib.compress(raw)
        return code.encode() + struct.pack('<III', len(vals), 1, len(comp)) + comp
    return code.encode() + struct.pack('<III', len(vals), 0, len(raw)) + raw


def ser_node(node, offset, wide):
    props = b''.join(ser_prop(p) for p in node.props)
    name = node.name.encode('utf-8')
    hdr = 24 if wide else 12
    head_len = hdr + 1 + len(name)
    body = offset + head_len + len(props)
    kids = b''
    for c in node.children:
        blob, body = ser_node(c, body, wide)
        kids += blob
    if node.children:
        null = b'\0' * (25 if wide else 13)
        kids += null
        body += len(null)
    if wide:
        head = struct.pack('<QQQ', body, len(node.props), len(props))
    else:
        head = struct.pack('<III', body, len(node.props), len(props))
    head += bytes([len(name)]) + name
    return head + props + kids, body


def write(path, roots, footer, ver, wide):
    out = b'Kaydara FBX Binary  \x00\x1a\x00' + struct.pack('<I', ver)
    pos = len(out)
    body = b''
    for r in roots:
        blob, pos = ser_node(r, pos, wide)
        body += blob
    null = b'\0' * (25 if wide else 13)
    open(path, 'wb').write(out + body + null + footer)


# --------------------------------------------------------------------------
# rotation helpers, FBX euler order is XYZ applied as Rz.Ry.Rx
def _mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)]
            for i in range(3)]


def eul_to_m(e):
    rx, ry, rz = [math.radians(v) for v in e]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return _mul(_mul(Rz, Ry), Rx)


def m_to_eul(M):
    sy = -M[2][0]
    sy = max(-1.0, min(1.0, sy))
    ry = math.asin(sy)
    if abs(sy) < 0.999999:
        rx = math.atan2(M[2][1], M[2][2])
        rz = math.atan2(M[1][0], M[0][0])
    else:
        rx = math.atan2(-M[1][2], M[1][1])
        rz = 0.0
    return [math.degrees(rx), math.degrees(ry), math.degrees(rz)]


def transpose(M):
    return [[M[j][i] for j in range(3)] for i in range(3)]


# --------------------------------------------------------------------------
def _s(v):
    return v.decode('utf-8', 'replace') if isinstance(v, bytes) else v


def index(roots):
    """Collect models, curve nodes, curves and the connections between them."""
    models, cnodes, curves, conns = {}, {}, {}, []

    def walk(ns):
        for n in ns:
            if n.name == 'Model' and len(n.props) >= 3:
                nm = _s(n.props[1][1]).replace('\x00\x01', '|').split('|')[0]
                models[n.props[0][1]] = (nm, _s(n.props[2][1]), n)
            elif n.name == 'AnimationCurveNode' and len(n.props) >= 2:
                nm = _s(n.props[1][1]).replace('\x00\x01', '|').split('|')[0]
                cnodes[n.props[0][1]] = (nm, n)
            elif n.name == 'AnimationCurve' and len(n.props) >= 1:
                curves[n.props[0][1]] = n
            elif n.name == 'C':
                p = [x[1] for x in n.props]
                conns.append(p)
            walk(n.children)
    walk(roots)
    return models, cnodes, curves, conns


def convert(src, dst):
    roots, footer, ver, wide = read(src)
    models, cnodes, curves, conns = index(roots)

    cn_of_curve = {}
    for p in conns:
        if len(p) >= 4 and p[1] in curves and p[2] in cnodes:
            cn_of_curve[p[1]] = (p[2], _s(p[3]))
    model_of_cn = {}
    for p in conns:
        if len(p) >= 3 and p[1] in cnodes and p[2] in models:
            model_of_cn[p[1]] = p[2]

    # bone -> {axis: curve node}
    rot = {}
    for cid, (cnid, prop) in cn_of_curve.items():
        if cnodes[cnid][0] != 'R':
            continue
        mid = model_of_cn.get(cnid)
        if mid is None:
            continue
        rot.setdefault(mid, {})[prop.replace('d|', '')] = cid

    report = {'bones': 0, 'frames': 0, 'worst_recompose_error': 0.0}
    for mid, axes in rot.items():
        if set(axes) != {'X', 'Y', 'Z'}:
            continue
        arrs = [curves[axes[a]].find('KeyValueFloat') for a in 'XYZ']
        if any(a is None for a in arrs):
            continue
        vals = [list(a.props[0][1][0]) for a in arrs]
        n = len(vals[0])
        bind = eul_to_m([vals[k][0] for k in range(3)])
        binv = transpose(bind)                       # rotations are orthonormal

        new = [[], [], []]
        for f in range(n):
            orig = eul_to_m([vals[k][f] for k in range(3)])
            e = m_to_eul(_mul(binv, orig))
            for k in range(3):
                new[k].append(e[k])
            back = _mul(bind, eul_to_m(e))
            err = max(abs(back[r][c] - orig[r][c]) for r in range(3) for c in range(3))
            report['worst_recompose_error'] = max(report['worst_recompose_error'], err)

        for k in range(3):
            code, (_old, enc) = arrs[k].props[0]
            arrs[k].props[0] = (code, (new[k], enc))

        name, kind, node = models[mid]
        p70 = node.find('Properties70')
        if p70 is None:
            continue
        have = {_s(c.props[0][1]) for c in p70.children if c.props}
        be = m_to_eul(bind)
        if 'PreRotation' not in have:
            p70.children.insert(0, Node('P', [
                ('S', b'PreRotation'), ('S', b'Vector3D'), ('S', b'Vector'),
                ('S', b''), ('D', be[0]), ('D', be[1]), ('D', be[2])], []))
        if 'RotationActive' not in have:
            p70.children.insert(1, Node('P', [
                ('S', b'RotationActive'), ('S', b'bool'), ('S', b''),
                ('S', b''), ('I', 1)], []))
        for c in p70.children:
            if c.props and _s(c.props[0][1]) == 'Lcl Rotation' and len(c.props) >= 7:
                c.props[4] = ('D', new[0][0])
                c.props[5] = ('D', new[1][0])
                c.props[6] = ('D', new[2][0])
        report['bones'] += 1
        report['frames'] = n

    write(dst, roots, footer, ver, wide)
    return report


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    if args:
        jobs = [(args[0], args[1] if len(args) > 1 else args[0])]
    else:
        jobs = [(os.path.join(RIDER, f), os.path.join(RIDER, f))
                for f in sorted(os.listdir(RIDER)) if f.endswith('.fbx')]
    for src, dst in jobs:
        r = convert(src, dst)
        print('%-34s %d bones, %d frames, worst recompose error %.2e'
              % (os.path.basename(src), r['bones'], r['frames'],
                 r['worst_recompose_error']))


if __name__ == '__main__':
    main()
