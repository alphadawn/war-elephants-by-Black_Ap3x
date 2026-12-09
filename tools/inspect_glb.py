"""Dump the metadata of the downloaded elephant GLB (pure Python, instant).

A GLB file is a tiny header + a JSON chunk (all names/hierarchy/animations)
+ a binary chunk (the actual numbers). We only need the JSON here.
"""
import json
import os
import struct

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "art", "elephant_glb", "source", "african_bush_elephant.glb")

with open(PATH, "rb") as fh:
    buf = fh.read()

magic, ver, length = struct.unpack_from("<III", buf, 0)
assert magic == 0x46546C67, "not a GLB"
pos = 12
data = None
while pos < length:
    clen, ctype = struct.unpack_from("<II", buf, pos)
    if ctype == 0x4E4F534A:                      # 'JSON'
        data = json.loads(buf[pos + 8:pos + 8 + clen])
    pos += 8 + clen
assert data, "no JSON chunk"

acc = data.get("accessors", [])
meshes = data.get("meshes", [])
nodes = data.get("nodes", [])
skins = data.get("skins", [])
anims = data.get("animations", [])
mats = data.get("materials", [])
imgs = data.get("images", [])

print(f"GLB v{ver}, {length / 1e6:.1f} MB")
print(f"-- meshes: {len(meshes)}")
for m in meshes:
    for p in m.get("primitives", []):
        vi = p["attributes"].get("POSITION")
        ii = p.get("indices")
        nj = len(p["attributes"].get("JOINTS_0", [])) if "JOINTS_0" in p["attributes"] else 0
        print(f"   {m.get('name')!r} verts={acc[vi]['count']} tris={acc[ii]['count'] // 3 if ii is not None else 0} skinned={'JOINTS_0' in p['attributes']} mat={p.get('material')}")
print(f"-- skins (rigs): {len(skins)}")
for s in skins:
    names = [nodes[j].get("name") for j in s["joints"]]
    print(f"   {len(names)} joints: {names[:20]}{' ...' if len(names) > 20 else ''}")
print(f"-- animations: {len(anims)}")
for a in anims:
    print(f"   {a.get('name')!r} channels={len(a.get('channels', []))}")
print(f"-- materials: {[m.get('name') for m in mats]}")
print(f"-- images: {[(i.get('name'), i.get('mimeType')) for i in imgs]}")
print("-- node tree (top 40):")
for i, n in enumerate(nodes[:40]):
    print(f"   [{i}] {n.get('name')!r} mesh={n.get('mesh')} skin={n.get('skin')} kids={n.get('children')}")
