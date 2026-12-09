"""Quick dump of the user's Blender-exported elephant FBX (fast, no Blender)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fbx_read
import fbx_binary

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "art", "elephant_glb", "Elephant.fbx")

with open(PATH, "rb") as fh:
    head = fh.read(24)
if head.startswith(b"Kaydara FBX Binary"):
    ver, top = fbx_read.read(PATH)
else:
    with open(PATH, "r", encoding="utf-8", errors="replace") as fh:
        top = fbx_binary.parse(fh.read())
    ver = "ascii"
print("version", ver)


def P(node):
    """Unwrap (type, value) tuples from the ASCII parser; binary is plain."""
    out = []
    for p in node.props:
        out.append(p[1] if isinstance(p, tuple) else p)
    return out


objs = next(n for n in top if n.name == "Objects")
for c in objs.children:
    pr = P(c)
    kind = pr[2] if len(pr) > 2 else "?"
    if c.name == "Geometry":
        v = c.find("Vertices")
        nv = len(P(v)[0]) // 3 if v else 0
        print(f"MESH id={pr[0]} verts={nv}")
    elif c.name == "Model":
        print(f"MODEL id={pr[0]} name={pr[1]!r} kind={kind!r}")
    elif c.name == "Deformer":
        extra = ""
        idx = c.find("Indexes")
        if idx is not None:
            extra = f" nverts={len(P(idx)[0])}"
        print(f"DEFORMER id={pr[0]} name={pr[1]!r} type={kind!r}{extra}")
conns = next((n for n in top if n.name == "Connections"), None)
print("connections:", len(conns.children) if conns else 0)
