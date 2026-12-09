"""Dump the engine's compiled human skeleton to JSON, for the rig builder.

Blender's bundled Python has no lz4, and the skeleton lives in an LZ4 segment
inside Native/AssetPackages/skeletons.tpac, so system Python extracts it here and
0_build_canonical_rig.py reads the JSON.

The skeleton is stored under the name of its ROOT NODE, bip01_notused, not
"human_skeleton", and it has 28 bones with unsuffixed names. The trailing _<N>
in modding_resources/skeletons/human_skeleton.fbx IS the bone index, and all 28
line up in order, which is why the rig builder re-attaches the suffix.

Usage:
  python tools/rider/dump_canonical_skeleton.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))
import tpac_skeleton_dump as D                                   # noqa: E402

SKEL = (r"C:\Program Files (x86)\Steam\steamapps\common"
        r"\Mount & Blade II Bannerlord\Modules\Native\AssetPackages\skeletons.tpac")
OUT = os.path.join(ROOT, 'tools', 'rider', 'canonical_human_skeleton.json')


def main():
    if not os.path.exists(SKEL):
        sys.exit('skeletons.tpac not found at %s' % SKEL)
    _off, dseg, _useg = D.find_skeleton(SKEL, 'bip01_notused')
    bones = D.parse_skeleton_definition(D.read_segment_data(SKEL, dseg))['bones']
    data = {
        'source': 'Native/AssetPackages/skeletons.tpac : bip01_notused',
        'bone_count': len(bones),
        'bones': [{'name': b['name'], 'parent': b['parent_idx'],
                   'rest': list(b['rest_frame'])} for b in bones],
    }
    json.dump(data, open(OUT, 'w', encoding='utf-8'), indent=1)
    print('wrote %s' % OUT)
    print('  %d bones, root %r' % (len(bones), bones[0]['name']))
    for b in bones[:6]:
        r = b['rest_frame']
        print('    %-24s parent=%-3d offset=%s'
              % (b['name'], b['parent_idx'],
                 [round(r[12], 4), round(r[13], 4), round(r[14], 4)]))


if __name__ == '__main__':
    main()
