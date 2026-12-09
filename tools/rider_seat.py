"""Own the rider's seat position on the elephant, end to end.

WHAT THIS ENCODES
-----------------
Three rules, all learned the hard way, all verified in game on 2026-09-06.

1. THE CLIP IS READ RELATIVE TO ITS FIRST FRAME.
   Frame 0 is a reference frame and the engine applies the DELTA from it. A
   constant offset written onto every frame, frame 0 included, cancels to
   nothing. Six separate attempts at a seat offset died this way before anyone
   noticed. Every working warg rider clip excludes frame 0
   (rider_warg_forward_walk source1=1, rider_warg_idle source1=2), which is what
   put us onto it.

2. THE TRANSLATION IS Z-UP. THE ROTATIONS ARE BAKED.
   The exporter bakes a -90 X rotation into the bone data so the ROTATIONS match
   modding_resources/skeletons/human_skeleton.fbx. That bake must not reach the
   translation, which the engine reads in the mount's own Z-up frame. Sending
   the vertical in Y put the rider on the ground in FRONT of the elephant.

3. THE OFFSET LIVES IN THE CLIP, NOT IN monsters.xml.
   rider_sit_bone resolves correctly and is not the lever. Neither are
   rider_body_capsule_height_adder, body_capsule, standing_pelvis_height,
   mount_sit_bone_scale or the rein attributes. All were tried; all inert.

So the number the exporter needs is:

    delta = (seat.x, seat.y, seat.z - pelvis_rest_z)      Blender frame, no bake

written from frame 1 onward, against a frame 0 that carries no offset at all,
and imported with Source 1 = 1.

USAGE
-----
    python tools/rider_seat.py                  show the current seat and delta
    python tools/rider_seat.py --nudge 0 -0.3 -1.2
                                                move him back 0.3 and down 1.2
    python tools/rider_seat.py --set 0 0.955 4.16
                                                set the seat outright
    python tools/rider_seat.py --seat-bone      read RigSeat out of the compiled
                                                skeleton and aim at that
    --apply     re-export the clips through Blender afterwards
    --verify    check the exported FBXs put the lift in Z, not Y

Nudge axes are the elephant's: +x right, +y forward, +z up, metres.
"""
import argparse
import os
import re
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORTER = os.path.join(ROOT, 'tools', 'rider', '4_export_anim_clips.py')
RIDER_FBX = os.path.join(ROOT, 'art', 'bannerlord_export_reworked',
                         'war_elephant', 'rider')
ASSET_SRC = os.path.join(ROOT, 'Modules', 'WarElephants', 'AssetSources',
                         'animations')
GEO = os.path.join(ROOT, 'Modules', 'WarElephants', 'Assets', 'war_elephant',
                   'war_elephant_body_geo.tpac')
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"

SEAT_RE = re.compile(
    r'SEAT_IN_BLENDER = Vector\(\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)\)')
REST_RE = re.compile(
    r'Vector\(\(0\.0, 0\.0, ([\d.]+)\)\)')


def read_exporter():
    src = open(EXPORTER, encoding='utf-8').read()
    m = SEAT_RE.search(src)
    if not m:
        sys.exit('could not find SEAT_IN_BLENDER in %s' % EXPORTER)
    seat = tuple(float(g) for g in m.groups())
    r = REST_RE.search(src)
    rest = float(r.group(1)) if r else 0.915
    return src, seat, rest


def write_seat(src, seat):
    new = 'SEAT_IN_BLENDER = Vector((%.4f, %.4f, %.4f))' % seat
    src = SEAT_RE.sub(new, src, count=1)
    open(EXPORTER, 'w', encoding='utf-8').write(src)


def seat_bone_position():
    """RigSeat's rest position out of the COMPILED skeleton, not the FBX."""
    sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))
    import tpac_skeleton_dump as D
    _off, dseg, _useg = D.find_skeleton(GEO, 'elephant_skeleton.001')
    bones = D.parse_skeleton_definition(D.read_segment_data(GEO, dseg))['bones']
    by_name = {b['name']: b for b in bones}
    if 'RigSeat' not in by_name:
        return None
    # walk up the parent chain accumulating rest translations
    idx = [b['name'] for b in bones].index('RigSeat')
    x = y = z = 0.0
    while idx >= 0:
        f = bones[idx]['rest_frame']
        # rest_frame is a 4x4; translation is the last row or column depending
        # on convention, so take whichever row has a plausible magnitude
        t = f[3][:3] if len(f) == 4 else f[:3]
        x += t[0]
        y += t[1]
        z += t[2]
        idx = bones[idx]['parent_idx']
    return (x, y, z)


def pelvis_channels(path):
    """The three pelvis translation channels out of an exported FBX."""
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    from fbx_read import read
    _v, nodes = read(path)
    curves, cnodes, models, conns = {}, {}, {}, []

    def walk(ns):
        for n in ns:
            if n.name == 'AnimationCurve' and len(n.props) >= 1:
                kv = n.find('KeyValueFloat')
                if kv:
                    curves[n.props[0]] = list(kv.props[0])
            if n.name == 'AnimationCurveNode' and len(n.props) >= 2:
                nm = n.props[1]
                if isinstance(nm, bytes):
                    nm = nm.decode(errors='replace')
                cnodes[n.props[0]] = nm.replace('\x00\x01', '|').split('|')[0]
            if n.name == 'Model' and len(n.props) >= 3:
                nm = n.props[1]
                if isinstance(nm, bytes):
                    nm = nm.decode(errors='replace')
                models[n.props[0]] = nm.replace('\x00\x01', '|').split('|')[0]
            if n.name == 'C' and len(n.props) >= 3:
                conns.append((n.props[1], n.props[2]))
            walk(n.children)
    walk(nodes)
    c2n = {a: b for a, b in conns if a in curves and b in cnodes}
    n2m = {a: models[b] for a, b in conns if a in cnodes and b in models}
    return [curves[c] for c in curves
            if c2n.get(c) in n2m and n2m[c2n[c]] == 'bip01_pelvis_0'
            and cnodes.get(c2n[c]) == 'T']


def verify():
    bad = 0
    for f in sorted(os.listdir(RIDER_FBX)):
        if not f.endswith('.fbx'):
            continue
        ch = pelvis_channels(os.path.join(RIDER_FBX, f))
        if len(ch) != 3:
            print('  FAIL %s: %d translation channels, expected 3' % (f, len(ch)))
            bad += 1
            continue
        d = [c[1] - c[0] for c in ch]
        base = [c[0] for c in ch]
        if abs(d[1]) > abs(d[2]):
            print('  FAIL %s: the lift is in Y (%+.2f) not Z (%+.2f). Y puts him '
                  'in FRONT of the mount' % (f, d[1], d[2]))
            bad += 1
        elif max(abs(b) for b in base) > 1.0:
            print('  FAIL %s: frame 0 carries an offset %s; it must be the '
                  'grounded reference' % (f, [round(b, 3) for b in base]))
            bad += 1
        else:
            print('  ok   %s  lift %+.3f up, %+.3f forward, %+.3f side'
                  % (f, d[2], d[1], d[0]))
    return bad


def run_export():
    if not os.path.exists(BLENDER):
        sys.exit('Blender not found at %s' % BLENDER)
    print('re-exporting through Blender...')
    r = subprocess.run([BLENDER, '--background', '--factory-startup',
                        '--python', EXPORTER],
                       capture_output=True, text=True)
    if r.returncode != 0 or 'Error' in r.stderr:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        sys.exit('export failed')
    # PREROTATION IS OFF, and the game said why.
    #
    # Moving each bone's bind into PreRotation and leaving only the delta in
    # Lcl Rotation was tried on 2026-09-07. The rider came up UPRIGHT, which
    # killed the mangling, but un-posed and standing at the elephant's origin.
    #
    # That is exactly what happens if the engine IGNORES PreRotation and treats
    # Lcl Rotation as the absolute local rotation: strip the bind out and every
    # bone aligns with its parent, which is a straightened, standing figure.
    #
    # So Lcl Rotation must stay absolute, which is what Blender writes anyway.
    # Pass --prerotation to try the other way again.
    if '--prerotation' in sys.argv:
        import fbx_prerotation
        for f in sorted(os.listdir(RIDER_FBX)):
            if f.endswith('.fbx'):
                r = fbx_prerotation.convert(os.path.join(RIDER_FBX, f),
                                            os.path.join(RIDER_FBX, f))
                print('  PreRotation moved on %s: %d nodes, worst error %.1e'
                      % (f, r['bones'], r['worst_recompose_error']))
    for f in os.listdir(RIDER_FBX):
        if f.endswith('.fbx'):
            src = os.path.join(RIDER_FBX, f)
            dst = os.path.join(ASSET_SRC, f)
            open(dst, 'wb').write(open(src, 'rb').read())
    print('exported and copied into AssetSources')


def main():
    ap = argparse.ArgumentParser(
        description="Own the rider's seat position on the elephant.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='axes are the elephant\'s: +x right, +y forward, +z up, metres')
    ap.add_argument('--set', nargs=3, type=float, metavar=('X', 'Y', 'Z'),
                    help='set the seat outright')
    ap.add_argument('--nudge', nargs=3, type=float, metavar=('DX', 'DY', 'DZ'),
                    help='move the seat by this much')
    ap.add_argument('--seat-bone', action='store_true',
                    help='aim at RigSeat as the compiled skeleton reports it')
    ap.add_argument('--apply', action='store_true',
                    help='re-export the clips afterwards')
    ap.add_argument('--verify', action='store_true',
                    help='check the exported FBXs')
    a = ap.parse_args()

    src, seat, rest = read_exporter()
    print('pelvis rest height : %.3f' % rest)
    print('seat, elephant frame: x %+.3f   y %+.3f forward   z %+.3f up' % seat)
    delta = (seat[0], seat[1], seat[2] - rest)
    print('delta written from frame 1, Blender frame, NO bake:')
    print('                      x %+.3f   y %+.3f forward   z %+.3f up' % delta)
    print('import with Source 1 = 1 so frame 0 is not played')

    if a.seat_bone:
        p = seat_bone_position()
        if p:
            print('\nRigSeat in the compiled skeleton: %s'
                  % ' '.join('%+.3f' % v for v in p))
        else:
            print('\nRigSeat not found in the compiled skeleton')

    new = None
    if a.set:
        new = tuple(a.set)
    elif a.nudge:
        new = tuple(seat[i] + a.nudge[i] for i in range(3))
    if new:
        write_seat(src, new)
        d = (new[0], new[1], new[2] - rest)
        print('\nseat  -> x %+.3f   y %+.3f   z %+.3f' % new)
        print('delta -> x %+.3f   y %+.3f   z %+.3f' % d)

    if a.apply:
        print()
        run_export()
    if a.verify or a.apply:
        print('\nverifying the exported clips:')
        if verify():
            sys.exit(1)


if __name__ == '__main__':
    main()
