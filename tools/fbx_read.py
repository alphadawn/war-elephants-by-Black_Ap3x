"""Minimal binary-FBX (Kaydara 7.x) reader.

Enough of the format to pull a skeleton out of TaleWorlds' reference rigs:
node records, the property typecodes they actually use, and zlib array decoding.
"""

import struct
import zlib


class Node:
    __slots__ = ("name", "props", "children")

    def __init__(self, name, props, children):
        self.name = name
        self.props = props
        self.children = children

    def find(self, name):
        for c in self.children:
            if c.name == name:
                return c
        return None

    def find_all(self, name):
        return [c for c in self.children if c.name == name]

    def __repr__(self):
        return f"<Node {self.name} props={len(self.props)} kids={len(self.children)}>"


def _read_prop(buf, pos):
    code = chr(buf[pos])
    pos += 1
    if code == "Y":
        return struct.unpack_from("<h", buf, pos)[0], pos + 2
    if code == "C":
        return bool(buf[pos]), pos + 1
    if code == "I":
        return struct.unpack_from("<i", buf, pos)[0], pos + 4
    if code == "F":
        return struct.unpack_from("<f", buf, pos)[0], pos + 4
    if code == "D":
        return struct.unpack_from("<d", buf, pos)[0], pos + 8
    if code == "L":
        return struct.unpack_from("<q", buf, pos)[0], pos + 8
    if code in "fdlib":
        length, encoding, comp_len = struct.unpack_from("<III", buf, pos)
        pos += 12
        raw = buf[pos : pos + comp_len]
        pos += comp_len
        if encoding == 1:
            raw = zlib.decompress(raw)
        fmt = {"f": "f", "d": "d", "l": "q", "i": "i", "b": "b"}[code]
        return list(struct.unpack("<%d%s" % (length, fmt), raw)), pos
    if code in "SR":
        length = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        raw = bytes(buf[pos : pos + length])
        pos += length
        if code == "S":
            return raw.decode("utf-8", "replace"), pos
        return raw, pos
    raise ValueError(f"unknown FBX property typecode {code!r} at {pos}")


def _read_node(buf, pos, wide):
    if wide:
        end_offset, num_props, prop_len = struct.unpack_from("<QQQ", buf, pos)
        pos += 24
        hdr = 25
    else:
        end_offset, num_props, prop_len = struct.unpack_from("<III", buf, pos)
        pos += 12
        hdr = 13

    name_len = buf[pos]
    pos += 1
    name = bytes(buf[pos : pos + name_len]).decode("utf-8", "replace")
    pos += name_len

    if end_offset == 0:
        return None, pos  # null record: end of a sibling list

    props = []
    for _ in range(num_props):
        val, pos = _read_prop(buf, pos)
        props.append(val)

    children = []
    if pos < end_offset:
        # nested list present, terminated by a null record
        while pos < end_offset - hdr:
            child, pos = _read_node(buf, pos, wide)
            if child is None:
                break
            children.append(child)
        pos = end_offset

    return Node(name, props, children), end_offset


def read(path):
    """Parse an FBX file, returning (version, [top-level nodes])."""
    with open(path, "rb") as fh:
        buf = fh.read()
    if not buf.startswith(b"Kaydara FBX Binary"):
        raise ValueError("not a binary FBX (ASCII FBX not supported here)")
    version = struct.unpack_from("<I", buf, 23)[0]
    wide = version >= 7500
    pos = 27
    top = []
    while pos < len(buf) - 16:
        node, pos = _read_node(buf, pos, wide)
        if node is None:
            break
        top.append(node)
    return version, top
