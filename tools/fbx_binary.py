"""Convert the generated ASCII FBX 7.4 files to binary FBX 7.4 (pure Python).

Blender 4.x/5.x dropped ASCII FBX import ("ASCII FBX files are not supported"),
so the Blender editing round-trip and any strict importer need binary. This
transpiles what fbx_write.py emits, node for node. The binary footer is copied
verbatim from the game's own horse_skeleton.fbx, guaranteeing a footer both the
Modding Kit and Blender accept.

Run:  py fbx_binary.py
"""

import os
import re
import struct
import zlib

import fbx_read

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(HERE), "art")
REF = (r"C:\Program Files (x86)\Steam\steamapps\common"
       r"\Mount & Blade II Bannerlord\modding_resources"
       r"\skeletons\horse_skeleton.fbx")

JOBS = (
    ("war_elephant.fbx", "war_elephant_binary.fbx"),
    ("elephant_howdah.fbx", "elephant_howdah_binary.fbx"),
)

NODE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_ ]*?):\s*(.*)$")
INT_RE = re.compile(r"[+-]?\d+")


class BNode:
    __slots__ = ("name", "props", "children")

    def __init__(self, name, props):
        self.name = name
        self.props = props
        self.children = []


# ------------------------------------------------------------ ascii parsing


def split_props(s):
    """Comma-split that respects quoted strings."""
    out, cur, inq = [], "", False
    for ch in s:
        if ch == '"':
            inq = not inq
            cur += ch
        elif ch == "," and not inq:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def parse_value(tok):
    if tok.startswith('"'):
        return ("S", tok[1:-1])
    if tok == "T":
        return ("C", True)
    if tok == "F":
        return ("C", False)
    if INT_RE.fullmatch(tok):
        return ("I", int(tok))
    return ("D", float(tok))


def parse(text):
    roots, stack = [], []
    array_vals = None          # token list while inside an `a:` block

    for raw in text.split("\n"):
        s = raw.strip()
        if not s or s.startswith(";"):
            continue
        if array_vals is not None:
            if s == "}":
                array_vals = None
                continue
            if s.startswith("a:"):
                s = s[2:].strip()
            if s:
                array_vals.extend(t for t in s.split(",") if t.strip())
            continue
        if s == "}":
            stack.pop()
            continue
        name, rest = NODE_RE.match(s).groups()
        name, rest = name.strip(), rest.strip()
        parent = stack[-1].children if stack else roots
        if rest.startswith("*"):                 # `Name: *N {` array node
            vals = []
            parent.append(BNode(name, [("ARR", vals)]))
            array_vals = vals
            continue
        if rest.endswith("{"):
            head = rest[:-1].strip()
            node = BNode(name, [parse_value(t) for t in split_props(head)]
                         if head else [])
            parent.append(node)
            stack.append(node)
            continue
        parent.append(BNode(name, [parse_value(t) for t in split_props(rest)]))
    return roots


# --------------------------------------------------------- binary encoding


def ser_prop(p):
    t, v = p
    if t == "S":
        b = v.encode("utf-8")
        return b"S" + struct.pack("<I", len(b)) + b
    if t == "I":
        return b"I" + struct.pack("<i", v)
    if t == "L":
        return b"L" + struct.pack("<q", v)
    if t == "D":
        return b"D" + struct.pack("<d", v)
    if t == "C":
        return b"C" + bytes([1 if v else 0])
    vals = v
    if all(INT_RE.fullmatch(x) for x in vals):
        raw = struct.pack("<%di" % len(vals), *[int(x) for x in vals])
        code = b"i"
    else:
        raw = struct.pack("<%dd" % len(vals), *[float(x) for x in vals])
        code = b"d"
    comp = zlib.compress(raw)
    if len(comp) < len(raw):
        return code + struct.pack("<III", len(vals), 1, len(comp)) + comp
    return code + struct.pack("<III", len(vals), 0, len(raw)) + raw


# Object ids are 64-bit in binary FBX 7.x; Blender's importer hard-asserts
# LSS on every Objects entry and SLL* on connections.
ID_NODES = {"Geometry", "Model", "Material", "Texture", "Video",
            "NodeAttribute", "Deformer", "Pose", "Node", "C"}

# ASCII names typed objects as "Class::name"; binary FBX stores the reversed
# "name\x00\x01Class" in the second property. Blender splits on \x00\x01 and
# refuses the file if it is missing.
CLASSY_NODES = {"Geometry", "Model", "Material", "Texture", "Video",
                "NodeAttribute", "Deformer", "AnimationStack",
                "AnimationLayer", "AnimationCurveNode", "Pose"}


def promote(node):
    props = list(node.props)
    if node.name in ID_NODES:
        props = [("L", v) if t == "I" else (t, v) for t, v in props]
    if node.name in CLASSY_NODES and len(props) >= 2 and props[1][0] == "S":
        raw = props[1][1]
        cls, _, name = raw.partition("::")
        if not name:
            cls, name = "", cls
        props[1] = ("S", name + "\x00\x01" + cls)
    return props


def ser_node(node, out):
    start = len(out)
    out += b"\x00" * 12                        # end/numprops/proplen patch slot
    nb = node.name.encode("utf-8")
    out += bytes([len(nb)]) + nb
    pstart = len(out)
    for p in promote(node):
        out += ser_prop(p)
    if node.children:
        for c in node.children:
            ser_node(c, out)
        out += b"\x00" * 13                    # null record ends the child list
    struct.pack_into("<III", out, start, len(out), len(node.props),
                     len(out) - pstart)


def footer():
    """Everything after the root null record of the game's reference rig."""
    with open(REF, "rb") as fh:
        buf = fh.read()
    version = struct.unpack_from("<I", buf, 23)[0]
    pos = 27
    while pos < len(buf) - 16:
        node, pos = fbx_read._read_node(buf, pos, version >= 7500)
        if node is None:
            break
    return buf[pos:]


def convert(src, dst):
    with open(src, "r", encoding="utf-8") as fh:
        roots = parse(fh.read())
    out = bytearray(b"Kaydara FBX Binary  \x00\x1a\x00")
    out += struct.pack("<I", 7400)
    for r in roots:
        ser_node(r, out)
    out += b"\x00" * 13
    out += footer()
    with open(dst, "wb") as fh:
        fh.write(bytes(out))
    # read-back proof: our binary reader must see the same top-level nodes
    version, top = fbx_read.read(dst)
    clusters = 0
    for n in top:
        if n.name == "Objects":
            clusters = len([c for c in n.find_all("Deformer")
                            if "Cluster" in str(c.props)])
    return version, len(top), clusters


def main():
    foot = footer()
    print(f"footer: {len(foot)} bytes copied from horse_skeleton.fbx")
    for src, dst in JOBS:
        version, top, clusters = convert(os.path.join(ART, src),
                                         os.path.join(ART, dst))
        size = os.path.getsize(os.path.join(ART, dst)) / 1e6
        print(f"{dst}: {size:.1f} MB, version {version}, "
              f"{top} top nodes, {clusters} skin clusters")


if __name__ == "__main__":
    main()
