"""Dump the COMPILED elephant skeleton, the one the game actually has, to JSON.

Blender's bundled Python has no lz4, and the skeleton lives in an LZ4 segment of
the Kit's war_elephant_body_geo.tpac, so system Python extracts it here and
elephant_rebind_mesh.py reads the JSON.

The rest frames are the ENGINE's: Z up, forward +Y. Blender's elephant faces -Y,
so Blender = Rz(180) of this. elephant_rebind_mesh.py measures that mapping rather
than assuming it.

Usage:
  python tools/elephant_dump_compiled_skeleton.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))
import tpac_skeleton_dump as D                                   # noqa: E402

GEO = os.path.join(ROOT, 'Modules', 'WarElephants', 'Assets', 'war_elephant',
                   'war_elephant_body_geo.tpac')
NAME = 'elephant_skeleton.001'
OUT = os.path.join(ROOT, 'tools', 'elephant_compiled_skeleton.json')


def main():
    if not os.path.exists(GEO):
        sys.exit('mesh tpac not found: %s' % GEO)
    _off, dseg, _useg = D.find_skeleton(GEO, NAME)
    bones = D.parse_skeleton_definition(D.read_segment_data(GEO, dseg))['bones']
    json.dump({'source': '%s : %s' % (os.path.relpath(GEO, ROOT), NAME),
               'bone_count': len(bones),
               'bones': [{'name': b['name'], 'parent': b['parent_idx'],
                          'rest': list(b['rest_frame'])} for b in bones]},
              open(OUT, 'w', encoding='utf-8'), indent=1)
    print('wrote %s  (%d bones)' % (OUT, len(bones)))


if __name__ == '__main__':
    main()
