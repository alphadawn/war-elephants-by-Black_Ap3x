#!/usr/bin/env python3
"""Find ragdoll joints that touch a DISABLED body, in any Bannerlord skeleton.

This is the check that found the War Elephants death crash (2026-12-12, see
RAGDOLL_JOINT_CRASH.md at the repository root). A disabled body is a bone whose
physics body has mass -1 (and usually radius -1): it has no collision or ragdoll
shape. A ragdoll joint (constraint) from a real body to a disabled one crashed the
game inside native Agent.Die when the creature was killed, typically by a missile
hit near that joint. Native creatures do not do this where blows land: the sheep's
mouth and the horse's hooves are disabled AND have no joint.

Usage:
  python tools/check_ragdoll_joints.py <file.tpac> [<skeleton name>]

Without a name, every skeleton in the tpac is checked. Works on your own geo tpac
(the Kit stores your skeleton there) and on Native/AssetPackages/skeletons.tpac.
Needs the lz4 package (pip install lz4), like the tool it builds on.

Exit 0 = no such joint, 1 = at least one found, 2 = could not read.

Built on haterade22's tpac_skeleton_dump.py (TAOM, MIT licence, Haterade_codes/).
"""
import importlib.util
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    'taom_dump', os.path.join(HERE, '..', 'Haterade_codes', 'tools', 'tpac_skeleton_dump.py'))
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)


def skeleton_names(path):
    """Every Skeleton item's name in a tpac, read with the same layout as D.find_skeleton."""
    names = []
    with open(path, 'rb') as f:
        if struct.unpack('<I', f.read(4))[0] != 0x43415054:
            raise ValueError('not a tpac')
        ver = struct.unpack('<I', f.read(4))[0]
        f.read(16)
        count = struct.unpack('<I', f.read(4))[0]
        f.read(8)
        for _ in range(count):
            type_guid = f.read(16)
            f.read(16)
            if ver > 1:
                f.read(4)
            n = struct.unpack('<i', f.read(4))[0]
            name = '' if n == 0 else f.read(n).decode('utf-8', 'replace')
            f.seek(struct.unpack('<q', f.read(8))[0], 1)       # metadata
            f.read(8)                                           # checksum
            segments = struct.unpack('<i', f.read(4))[0]
            f.seek(segments * (8 + 8 + 8 + 16 + 16 + 8 + 4 + 1), 1)
            f.seek(struct.unpack('<i', f.read(4))[0] * 48, 1)   # dependencies
            if type_guid == D.SKELETON_TYPE_GUID:
                names.append(name)
    return names


def check(path, name):
    """List of (joint name, bone1, bone2) touching a disabled body; None if unreadable."""
    _, _, userdata = D.find_skeleton(path, name)
    if userdata is None:
        return None
    u = D.parse_skeleton_userdata(D.read_segment_data(path, userdata))
    disabled = {b['bone_name'] for b in u['bodies'] if b['mass'] < 0}
    return [(c['name'], c['bone1'], c['bone2']) for c in u['constraints']
            if c['bone1'] in disabled or c['bone2'] in disabled]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    try:
        names = sys.argv[2:3] or skeleton_names(path)
    except (OSError, ValueError) as e:
        print('could not read %s: %s' % (path, e))
        return 2
    found = 0
    for name in names:
        try:
            bad = check(path, name)
        except Exception as e:                                  # a skeleton we cannot parse
            print('  %-32s could not read (%s)' % (name, type(e).__name__))
            continue
        if bad is None:
            print('  %-32s no physics data' % name)
        elif bad:
            found += 1
            print('  %-32s %d JOINT(S) ON A DISABLED BODY:' % (name, len(bad)))
            for joint, b1, b2 in bad:
                print('      %s  (%s <-> %s)' % (joint, b1, b2))
        elif len(names) <= 5:
            print('  %-32s ok' % name)
    print('%d of %d skeleton(s) have a ragdoll joint on a disabled body' % (found, len(names)))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
