"""Build the rider clips end to end, the way that actually works in game.

One command replaces four scripts and seven rules that were each learned the hard
way. Run this instead of touching the individual steps.

    python tools/rider_pipeline.py              build, verify, stage
    python tools/rider_pipeline.py --check      verify what is already built
    python tools/rider_pipeline.py --seat 0 0.955 4.16
    python tools/rider_pipeline.py --nudge 0 0 -0.2

THE CHAIN

    1  dump_canonical_skeleton.py   the engine's 28-bone bip01_notused, out of
                                    Native/AssetPackages/skeletons.tpac, to JSON,
                                    because Blender's Python has no lz4
    2  1_retarget_pose.py           ENGINE_HUMAN's own rest REBUILT from that
                                    skeleton and grounded, then the approved pose
                                    moved onto it by AIMING each bone at its child
    3  4_export_anim_clips.py       frame 0 the bind, the ride from frame 1, the
                                    seat as a Z-up delta, no basis bake
    4  verify                       every rule re-checked against the files
    5  stage                        copied into AssetSources for the Kit

0_build_canonical_rig.py is no longer in the chain. It built a SECOND armature,
CANON_HUMAN, in the correct basis while ENGINE_HUMAN kept the mesh, so the rig you
could see was never the rig that shipped. Step 2 now rebuilds ENGINE_HUMAN's rest
in place instead. The script is kept only as a standalone check that the JSON
reproduces the compiled skeleton.

WHY EACH STEP IS SHAPED THIS WAY

The rig must come from the COMPILED skeleton. human_skeleton.fbx is an authoring
file and 9 of its 27 bones are permuted against the runtime basis, thighs X<->Z
and spine X<->Y, which arrives as twisted knees and a twisted torso.

The root must be GROUNDED. ENGINE_HUMAN's rest pelvis had the elephant's seat
height baked into it, (0, -0.878, 4.026), so a clip that lifts the pelvis onto the
seat stacked 4.026 + 3.4 and the rider previewed 7.3 m in the air. The rest sits
at the compiled skeleton's own (0, -0.0202, 0.9145) and the seat lives only in the
animation.

The pose must transfer by AIM, not by copying orientations. Copying orientation
forces the roll to match too, and rigs with different bone axes then come out with
flipped arms, legs and neck. Aiming each bone at its child dropped the worst bone
position error from 0.140 m to 0.017 m, which is inside the 0.06 m the two rests
differ by.

Frame 0 must be the BIND pose. The engine reads the clip relative to its first
frame, rotations included, so a seated frame 0 cancels the seated pose and a
lifted frame 0 cancels the lift. Both happened.

The bind must stay in Lcl Rotation. The engine reads that as the absolute local
rotation and ignores PreRotation; moving the bind there left the rider upright but
un-posed and standing.

AFTERWARDS, IN THE MODDING KIT

    Source 1 = 1                 so the reference frame is never played
    Source 2 = frames - 1        printed at the end of this script
    Convert to Z-up = OFF        the file already declares Up axis : z
    Import meshes / skeletons    off; skeletal animations on
"""
import argparse
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RIDER_DIR = os.path.join(ROOT, 'tools', 'rider')
FBX_DIR = os.path.join(ROOT, 'art', 'bannerlord_export_reworked', 'war_elephant',
                       'rider')
ASSET_SRC = os.path.join(ROOT, 'Modules', 'WarElephants', 'AssetSources',
                         'animations')
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
EXPORTER = os.path.join(RIDER_DIR, '4_export_anim_clips.py')
SEAT_RE = re.compile(
    r'SEAT_IN_BLENDER = Vector\(\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)\)')

OK, FAIL = 'ok  ', 'FAIL'
problems = []


def say(good, msg):
    global problems
    print('  %s %s' % (OK if good else FAIL, msg))
    if not good:
        problems.append(msg)


def blender(script, label):
    if not os.path.exists(BLENDER):
        sys.exit('Blender not found at %s' % BLENDER)
    r = subprocess.run([BLENDER, '--background', '--factory-startup',
                        '--python', script], capture_output=True, text=True)
    out = r.stdout
    if r.returncode != 0 or 'Traceback' in r.stderr or 'Traceback' in out:
        print(out[-3000:])
        print(r.stderr[-3000:])
        sys.exit('%s failed' % label)
    return out


def seat():
    src = open(EXPORTER, encoding='utf-8').read()
    m = SEAT_RE.search(src)
    return (tuple(float(g) for g in m.groups()), src) if m else (None, src)


def set_seat(v):
    _cur, src = seat()
    open(EXPORTER, 'w', encoding='utf-8').write(
        SEAT_RE.sub('SEAT_IN_BLENDER = Vector((%.4f, %.4f, %.4f))' % v, src, 1))


# --------------------------------------------------------------------------
def check():
    """Re-check every rule against the built files."""
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    from fbx_read import read

    def channels(path, bone, chan):
        _v, nodes = read(path)
        curves, cn, models, conns = {}, {}, {}, []

        def walk(ns):
            for n in ns:
                if n.name == 'AnimationCurve' and n.props:
                    kv = n.find('KeyValueFloat')
                    if kv:
                        curves[n.props[0]] = list(kv.props[0])
                if n.name == 'AnimationCurveNode' and len(n.props) >= 2:
                    nm = n.props[1]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    cn[n.props[0]] = nm.replace('\x00\x01', '|').split('|')[0]
                if n.name == 'Model' and len(n.props) >= 3:
                    nm = n.props[1]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    models[n.props[0]] = nm.replace('\x00\x01', '|').split('|')[0]
                if n.name == 'C' and len(n.props) >= 3:
                    conns.append(tuple(n.props[1:]))
                walk(n.children)
        walk(nodes)
        c2n = {p[0]: p[1] for p in conns
               if len(p) >= 2 and p[0] in curves and p[1] in cn}
        n2m = {p[0]: models[p[1]] for p in conns
               if len(p) >= 2 and p[0] in cn and p[1] in models}
        by_axis = {}
        for p in conns:
            if len(p) < 3 or p[0] not in curves or p[1] not in cn:
                continue
            cnid = p[1]
            if cnid not in n2m or n2m[cnid] != bone or cn.get(cnid) != chan:
                continue
            axis = p[2]
            if isinstance(axis, bytes):
                axis = axis.decode(errors='replace')
            by_axis[axis.replace('d|', '')] = curves[p[0]]
        return [by_axis[a] for a in 'XYZ' if a in by_axis]

    def euler_matrix(degrees):
        rx, ry, rz = [math.radians(value) for value in degrees]
        cx, sx = math.cos(rx), math.sin(rx)
        cy, sy = math.cos(ry), math.sin(ry)
        cz, sz = math.cos(rz), math.sin(rz)
        return (
            (cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
            (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
            (-sy, cy * sx, cy * cx),
        )

    def rotation_delta_degrees(a, b):
        # trace(transpose(a) @ b) = 1 + 2*cos(theta)
        trace = sum(a[k][i] * b[k][i] for i in range(3) for k in range(3))
        cosine = max(-1.0, min(1.0, (trace - 1.0) * 0.5))
        return math.degrees(math.acos(cosine))

    def prerot_count(path):
        _v, nodes = read(path)
        tot = nz = 0

        def walk(ns):
            nonlocal tot, nz
            for n in ns:
                if n.name == 'Model' and len(n.props) >= 3:
                    kind = n.props[2]
                    if isinstance(kind, bytes):
                        kind = kind.decode(errors='replace')
                    if kind in ('LimbNode', 'Limb'):
                        tot += 1
                        p70 = n.find('Properties70')
                        if p70:
                            for c in p70.children:
                                v = [x for x in c.props if isinstance(x, (bytes, str))]
                                k = v[0].decode() if v and isinstance(v[0], bytes) else (v[0] if v else '')
                                if k == 'PreRotation':
                                    nums = [x for x in c.props if isinstance(x, float)][-3:]
                                    if max(abs(x) for x in nums) > 0.01:
                                        nz += 1
                walk(n.children)
        walk(nodes)
        return tot, nz

    frames = {}
    for f in sorted(os.listdir(FBX_DIR)):
        if not f.endswith('.fbx'):
            continue
        p = os.path.join(FBX_DIR, f)
        print('\n%s' % f)

        T = channels(p, 'bip01_pelvis_0', 'T')
        if len(T) != 3:
            say(False, 'pelvis has %d translation channels, expected 3' % len(T))
            continue
        frames[f] = len(T[0])
        d = [c[1] - c[0] for c in T]
        base = [c[0] for c in T]
        say(abs(d[2]) > abs(d[1]),
            'the lift is in Z (%+.2f), not Y (%+.2f)' % (d[2], d[1]))
        say(d[2] > 1.0, 'the ride lifts %+.2f m from the reference frame' % d[2])
        say(max(abs(b) for b in base) < 1.0,
            'frame 0 carries no seat offset, it is the grounded reference')

        # THE ENGINE'S FORWARD IS +Y, AND THE RIDER ALREADY FACES IT.
        #
        # This check used to REQUIRE a 170-190 degree pelvis turn, enforcing a
        # "facing correction" computed against Blender's -Y facing elephant. In
        # game it sat the rider over the rear facing the tail (2026-09-11). The
        # clip the user confirmed in game, b8c5b36, had the seat at y +0.933 and
        # a 0.3 degree turn. Both numbers are checked against that.
        say(d[1] > 0.2,
            'the seat is FORWARD of the mount origin in the engine frame '
            '(y %+.2f; b8c5b36, confirmed in game, had +0.93)' % d[1])
        pelvis_r = channels(p, 'bip01_pelvis_0', 'R')
        pelvis_turn = (rotation_delta_degrees(
            euler_matrix([c[0] for c in pelvis_r]),
            euler_matrix([c[1] for c in pelvis_r]))
            if len(pelvis_r) == 3 else 0.0)
        say(pelvis_turn < 30.0,
            'the rider is not spun round: pelvis turns %.1f deg from the bind '
            '(b8c5b36 had 0.3; a 180 here faces him at the tail)' % pelvis_turn)

        worst = 0.0
        for b in ('bip01_l_thigh_1', 'bip01_l_calf_2', 'bip01_spine_9'):
            R = channels(p, b, 'R')
            if len(R) == 3:
                worst = max(worst, max(abs(c[1] - c[0]) for c in R))
        say(worst > 10.0,
            'frame 0 is the bind pose, the ride is a %.0f deg delta from it' % worst)

        tot, nz = prerot_count(p)
        say(nz == 0,
            'no PreRotation on %d bones, the engine reads Lcl Rotation as absolute'
            % tot)
        say(tot == 28, '%d bones, matching the compiled skeleton' % tot)

    return frames


def main():
    ap = argparse.ArgumentParser(
        description='Build the rider clips end to end.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="seat axes are the elephant's: +x right, +y forward, +z up, metres")
    ap.add_argument('--check', action='store_true',
                    help='verify what is already built, build nothing')
    ap.add_argument('--seat', nargs=3, type=float, metavar=('X', 'Y', 'Z'))
    ap.add_argument('--nudge', nargs=3, type=float, metavar=('DX', 'DY', 'DZ'))
    ap.add_argument('--skip-rig', action='store_true',
                    help='reuse the canonical rig instead of rebuilding it')
    a = ap.parse_args()

    cur, _src = seat()
    if a.seat:
        set_seat(tuple(a.seat))
    elif a.nudge:
        set_seat(tuple(cur[i] + a.nudge[i] for i in range(3)))
    cur, _src = seat()
    print('seat, elephant frame: x %+.3f  y %+.3f forward  z %+.3f up' % cur)

    if not a.check:
        if not a.skip_rig:
            print('\n1. dumping the engine skeleton')
            subprocess.run([sys.executable,
                            os.path.join(RIDER_DIR, 'dump_canonical_skeleton.py')],
                           check=True)
        print('2. grounding ENGINE_HUMAN and retargeting the approved pose')
        out = blender(os.path.join(RIDER_DIR, '1_retarget_pose.py'), 'retarget')
        for key, limit, label in (
                ('rest_orientation_error_deg', 1e-3,
                 'rest reproduces the compiled skeleton to %.1e deg'),
                ('rest_position_error_m', 1e-5,
                 'rest offsets reproduce it to %.1e m'),
                ('mesh_deform_at_rest_m', 1e-4,
                 'the mesh is undisturbed by the rest rebuild, %.1e m')):
            m = re.search(r'"%s": ([\d.e+-]+)' % key, out)
            if m:
                say(float(m.group(1)) < limit, label % float(m.group(1)))
        m = re.search(r'"rest_pelvis": \[\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)', out)
        if m:
            z = float(m.group(3))
            say(abs(z - 0.9145) < 0.01,
                'the root is grounded at z %.4f, not up on the seat' % z)
        m = re.search(r'"worst_bone_position_error_m": ([\d.e-]+)', out)
        if m:
            say(float(m.group(1)) < 0.06,
                'pose transferred, worst bone off by %.3f m' % float(m.group(1)))
        m = re.search(r'"armatures_left": \[([^\]]*)\]', out, re.S)
        if m:
            say('CANON_HUMAN' not in m.group(1),
                'one human rig only, the one wearing the mesh')
        m = re.search(r'"gaze_pitch_after": ([-\d.]+)', out)
        if m:
            g = float(m.group(1))
            say(-45.0 < g < 0.0,
                'the rider looks %.1f degrees BELOW the horizon' % -g)
        print('3. exporting the clips')
        blender(EXPORTER, 'export')

    print('\n5. verifying')
    frames = check()

    if not a.check:
        print('\n6. staging into AssetSources')
        for f in os.listdir(FBX_DIR):
            if f.endswith('.fbx'):
                open(os.path.join(ASSET_SRC, f), 'wb').write(
                    open(os.path.join(FBX_DIR, f), 'rb').read())
                print('  ok   %s' % f)

    print('\n' + '=' * 70)
    if problems:
        print('%d PROBLEM(S), do not import:' % len(problems))
        for p in problems:
            print('   * %s' % p)
        return 1
    print('READY. In the Modding Kit, for each clip:')
    for f in sorted(frames):
        print('   %-28s Source 1 = 1    Source 2 = %d'
              % (f.replace('.fbx', ''), frames[f] - 1))
    print('   Convert to Z-up OFF, import skeletal animations only.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
