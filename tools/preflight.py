#!/usr/bin/env python3
"""One command that answers: is the module safe to launch?

Every check here exists because something in this list once cost us a crash and
an hour of bisecting. Run it after any Kit save or publish, and after any XML
change.

    python tools/preflight.py            report only
    python tools/preflight.py --fix      also disable a returned pack0.tpac

Exit code 0 = go, 1 = do not launch.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# --module <folder> checks another edition built from this one -- the Eagle
# Rising edition that tools/make_er_variant.py writes to <game>/Modules/
# ER_war-elephants. Without it, WarElephants itself.
_mi = sys.argv.index('--module') if '--module' in sys.argv else -1
MODULE = (os.path.abspath(sys.argv[_mi + 1]) if 0 <= _mi < len(sys.argv) - 1
          else os.path.join(ROOT, 'Modules', 'WarElephants'))
MD = os.path.join(MODULE, 'ModuleData')
ANIM = os.path.join(MODULE, 'Assets', 'animations')
PACKS = os.path.join(MODULE, 'AssetPackages')
EXPORT = os.path.join(ROOT, 'art', 'bannerlord_export_reworked', 'war_elephant')
REFERENCE = (r"C:\Program Files (x86)\Steam\steamapps\common"
             r"\Mount & Blade II Bannerlord\modding_resources\skeletons\human_skeleton.fbx")

FIX = '--fix' in sys.argv
problems, notes = [], []


def ok(msg):
    print('  ok    %s' % msg)


def bad(msg):
    problems.append(msg)
    print('  FAIL  %s' % msg)


def warn(msg):
    notes.append(msg)
    print('  note  %s' % msg)


# --------------------------------------------------------------------------
print('\n0. which edition, and never both')
# ER_war-elephants (tools/make_er_variant.py) is a 1:1 copy of this module for
# Eagle Rising: the same DLL and every asset name. Enabled together they
# collide, so this reads the launcher's own list.
print('  module: %s' % MODULE)
_ld = os.path.join(os.path.expanduser('~'), 'Documents', 'Mount and Blade II Bannerlord',
                   'Configs', 'LauncherData.xml')
try:
    _sp = open(_ld, encoding='utf-8', errors='replace').read()
    _sp = _sp.split('<SingleplayerData>')[-1].split('</SingleplayerData>')[0]
    _on = [m for m, s in re.findall(r'<UserModData>\s*<Id>([^<]+)</Id>.*?<IsSelected>([^<]+)</IsSelected>',
                                    _sp, re.S) if s.strip().lower() == 'true']
    if 'WarElephants' in _on and 'ER_war-elephants' in _on:
        bad('the launcher has BOTH War Elephants and ER_war-elephants enabled -- they share a DLL '
            'and every asset name; enable one')
    elif 'ER_war-elephants' in _on and 'EagleRising_IIPW' not in _on:
        bad('ER_war-elephants is enabled without Eagle Rising, which it is built for')
    else:
        ok('launcher: %s' % (', '.join(m for m in ('EagleRising_IIPW', 'WarElephants', 'ER_war-elephants')
                                        if m in _on) or 'neither edition enabled'))
        if 'WarElephants' in _on and 'EagleRising_IIPW' in _on:
            warn('War Elephants is enabled WITH Eagle Rising. Eagle Rising deletes the base-game weapons '
                 'the crews and the test rider carry; for Eagle Rising use ER_war-elephants instead '
                 '(python tools/make_er_variant.py)')
except OSError:
    warn('launcher list not found (%s); edition check skipped' % _ld)


# --------------------------------------------------------------------------
print('\n1. cooked asset package')
# Publishing recreates pack0.tpac. It claims the same resource names as the
# loose Assets tree, and two things claiming one name is a documented crash.
live = os.path.join(PACKS, 'pack0.tpac')
if os.path.exists(live):
    if FIX:
        dst = live + '.disabled'
        if os.path.exists(dst):
            os.remove(dst)
        os.rename(live, dst)
        ok('pack0.tpac was back after a publish; disabled it')
    else:
        bad('pack0.tpac is live and collides with the loose Assets tree '
            '(re-run with --fix, or rename it to pack0.tpac.disabled)')
else:
    ok('no live pack0.tpac')


# --------------------------------------------------------------------------
print('\n2. XML parses')
import xml.etree.ElementTree as ET
import glob
for p in sorted(glob.glob(os.path.join(MD, '**', '*.xml'), recursive=True)) + \
        [os.path.join(MD, 'project.mbproj'), os.path.join(MODULE, 'SubModule.xml')]:
    try:
        ET.parse(p)
    except Exception as exc:
        bad('%s does not parse: %s' % (os.path.relpath(p, ROOT), exc))
if not problems:
    ok('every ModuleData XML, project.mbproj and SubModule.xml parse')


# --------------------------------------------------------------------------
print('\n3. action set integrity')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import action_set_lib as lib
    van_rows, extra, issues = lib.verify()
    if issues:
        for i in issues:
            bad(i)
    else:
        ok('%d vanilla as_human_warrior rows intact and in order, %d elephant '
           'rows appended, every clip resolvable' % (van_rows, extra))
except Exception as exc:
    bad('could not verify as_human_warrior: %s' % exc)


# --------------------------------------------------------------------------
print('\n4. clips every action set names actually exist')
imported = {f[:-len('_anm.tpac')] for f in os.listdir(ANIM) if f.endswith('_anm.tpac')}
# A CLIP IS TWO FILES, AND ONLY ONE OF THEM IS THE ANIMATION.
#
# <clip>_anm.tpac is the clip DEFINITION -- source range, flags, step points.
# <clip>_geo.tpac holds the skeleton animation it plays. Deleting the skeleton
# animations in the Kit leaves every definition behind, pointing at nothing, and
# the inspector shows "Assigned skeleton animation not found". This check used to
# look at the definitions alone, so on 2026-09-11 it reported every clip resolving
# while five clips the action sets use had no animation data at all.
animated = {f[:-len('_geo.tpac')] for f in os.listdir(ANIM) if f.endswith('_geo.tpac')}
# A clip may play ANOTHER clip's skeleton animation, as vanilla's own
# horse_stand_for_movement_data plays anim_horse_all. Ours that do, and whose:
BORROWED_ANIMATION = {'war_elephant_stand_for_movement_data': 'war_elephant_idle'}
for _clip, _source in BORROWED_ANIMATION.items():
    if _source in animated:
        animated.add(_clip)
_b, _n, _r, vanilla_clips = lib.vanilla_human()
missing, hollow, referenced = set(), set(), set()
root = ET.parse(os.path.join(MD, 'action_sets.xml')).getroot()
for s in root.iter('action_set'):
    for a in s.iter('action'):
        clip = a.get('animation')
        ours = clip.startswith(('war_elephant', 'rider_elephant'))
        if ours:
            referenced.add(clip)
        if ours and clip not in imported:
            missing.add(clip)
        elif ours and clip not in animated:
            hollow.add(clip)
        elif not ours and clip not in vanilla_clips and clip not in imported:
            missing.add(clip)
# The RIDER rows are not in action_sets.xml at all: action_sets.xslt patches them
# into vanilla as_human_warrior. Leaving them out made check 5 call the rider
# clip unreferenced and wave a stale, backwards-facing rider through as a note.
_xslt = os.path.join(MD, 'action_sets.xslt')
if os.path.exists(_xslt):
    for clip in re.findall(r'animation="((?:war|rider)_elephant_[A-Za-z0-9_]+)"',
                           open(_xslt, encoding='utf-8').read()):
        referenced.add(clip)
        if clip not in imported:
            missing.add(clip)
        elif clip not in animated:
            hollow.add(clip)
if missing:
    bad('named but not imported and not a vanilla clip: %s' % sorted(missing))
if hollow:
    bad('the clip exists but its skeleton animation does not ("Assigned skeleton '
        'animation not found"); import the FBX and re-point it: %s' % sorted(hollow))
if not missing and not hollow:
    ok('every clip named in an action set resolves and has animation data')

# THE COMPILED ANIMATION LIVES IN THE RUNTIME DATA CACHE, NOT IN THE PACKAGES.
#
# Found 2026-09-11. Galloping crashed the game (native null read at +0x48 on an
# animation worker thread) the moment the rider switched to the newly imported
# rider_elephant_run. Its clip definition and animation packages were perfect.
# But every clip that works has a RuntimeDataCache/<package id>.rdc keyed by its
# _anm.tpac package, holding the compiled keys and sized with the clip's length,
# and rider_elephant_run's was a 0-byte .rdc.rtemp: the Kit started writing it on
# save and never finished. The Kit's inspector had shown "Size in KB: 0.000" for
# it. The game then sampled a clip with no data.
#
# So every clip something can play must have a non-empty .rdc.
try:
    import uuid as _uuid
    sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))
    import tpac_skeleton_transplant as _TP
    _rdc_dir = os.path.join(MODULE, 'RuntimeDataCache')
    # The Kit writes <id>.rdc.rtemp first and renames it when it finishes, and it
    # compiles when it LOADS an asset, not necessarily on save (the elephant clips
    # re-pointed at 19:15 were cached together at 19:31). A finished .rdc wins over
    # a leftover temp with the same id.
    _cache = {}
    for _f in sorted(os.listdir(_rdc_dir)) if os.path.isdir(_rdc_dir) else []:
        _k = _f.split('.')[0].upper()
        if _k not in _cache or _f.endswith('.rdc'):
            _cache[_k] = _f
    _uncompiled = []
    for _clip in sorted(referenced):
        _p = os.path.join(ANIM, _clip + '_anm.tpac')
        if not os.path.exists(_p):
            continue                                    # reported as missing above
        _pkg = _TP.parse_tpac_items(_p)[2]
        _gid = str(_uuid.UUID(bytes_le=bytes(_pkg))).upper()
        _f = _cache.get(_gid)
        if _f is None:
            _uncompiled.append('%s (no cache entry)' % _clip)
        elif not _f.endswith('.rdc') or os.path.getsize(os.path.join(_rdc_dir, _f)) == 0:
            _uncompiled.append('%s (%s, %d bytes)' % (_clip, _f[-9:], os.path.getsize(
                os.path.join(_rdc_dir, _f))))
    if _uncompiled:
        bad('the Kit never compiled these clips\' animation data -- their runtime '
            'cache entry is missing or an empty temp file, the Kit inspector shows '
            '"Size in KB: 0.000", and the game crashes the moment one plays: %s'
            % _uncompiled)
    else:
        ok('every clip something can play has compiled animation data in the '
           'runtime cache')
except Exception as _e4:
    warn('runtime cache check skipped: %s' % _e4)


# --------------------------------------------------------------------------
print('\n5. imported clips are not stale')
# A Kit import writes the tpac. If the source FBX is NEWER, the Kit has not
# been told about the latest export and the game will run the old animation.
stale = []
for kind, folder in (('animations', os.path.join(EXPORT, 'animations')),
                     ('rider', os.path.join(EXPORT, 'rider'))):
    if not os.path.isdir(folder):
        continue
    for f in sorted(os.listdir(folder)):
        if not f.endswith('.fbx'):
            continue
        name = f[:-4]
        tpac = os.path.join(ANIM, name + '_anm.tpac')
        if not os.path.exists(tpac):
            continue                       # not imported at all; not "stale"
        # the motion itself is in _geo; _anm holds only the clip's settings, and an export
        # that swaps the motion without the Kit leaves _anm alone (2026-12-25)
        geo = os.path.join(ANIM, name + '_geo.tpac')
        tpac = geo if os.path.exists(geo) else tpac
        if os.path.getmtime(os.path.join(folder, f)) > os.path.getmtime(tpac):
            stale.append(name)
# Only a clip something can PLAY is worth blocking a launch over. Clips no action
# set names are imported on purpose later, one batch at a time, and a stale one of
# those cannot reach the game.
live = [c for c in stale if c in referenced]
idle = [c for c in stale if c not in referenced]
if live:
    bad('FBX newer than the imported clip, re-import these: %s' % live)
if idle:
    warn('%d clips are stale but no action set names them, so nothing plays them: %s'
         % (len(idle), idle))
if not live:
    ok('no clip an action set can play is older than its source FBX')


# --------------------------------------------------------------------------
print('\n6. rider clips are grounded')
# The rider clip binds against the engine's own human_skeleton. A root bone
# parked on the elephant instead of on the ground is a null in the campaign
# map party icon.
try:
    from fbx_read import read

    def pelvis_offset(path):
        _v, nodes = read(path)
        found = []

        def walk(ns):
            for n in ns:
                if n.name == 'Model' and len(n.props) >= 3:
                    nm, kind = n.props[1], n.props[2]
                    nm = nm.decode(errors='replace') if isinstance(nm, bytes) else nm
                    kind = kind.decode(errors='replace') if isinstance(kind, bytes) else kind
                    if kind in ('LimbNode', 'Limb') and \
                            nm.replace('\x00\x01', '|').split('|')[0] == 'bip01_pelvis_0':
                        p70 = n.find('Properties70')
                        if p70:
                            for c in p70.children:
                                v = [x for x in c.props if isinstance(x, (bytes, str))]
                                key = v[0].decode() if v and isinstance(v[0], bytes) else (v[0] if v else '')
                                if key == 'Lcl Translation':
                                    nums = [x for x in c.props if isinstance(x, float)][-3:]
                                    found.append(sum(x * x for x in nums) ** 0.5)
                walk(n.children)
        walk(nodes)
        return found[0] if found else None

    # Two legitimate values, and they mean different things:
    #   ~0.915  the engine reference's standing pelvis, which is CORRECT. The
    #           guide says the engine parents the rider to the mount's
    #           rider_sit_bone, and a dump of the compiled elephant skeleton
    #           confirms ours resolves: 61 bones, RigSeat index 60, matching the
    #           RiderSitBoneIndex the game logs. The clip carries no offset.
    #   ~4.28   the seat baked into the clip. Tried, and it fights the sit bone.
    # Anything else is a stale or broken export.
    ref = pelvis_offset(REFERENCE)
    # Which of the two the export is currently aiming at is decided by
    # REST_AT_SEAT in the export script, so read that rather than guess.
    seat_expect = None
    rest_at_seat = None
    try:
        src = open(os.path.join(ROOT, 'tools', 'rider', '4_export_anim_clips.py'),
                   encoding='utf-8').read()
        m = re.search(r'REST_AT_SEAT\s*=\s*(True|False)', src)
        if m:
            rest_at_seat = m.group(1) == 'True'
        m = re.search(r'SEAT_IN_BLENDER = Vector\(\(([-\d.]+), ([-\d.]+), ([-\d.]+)\)\)',
                      src)
        if m:
            seat_expect = sum(float(g) ** 2 for g in m.groups()) ** 0.5
    except Exception:
        pass

    rider_dir = os.path.join(EXPORT, 'rider')
    if ref is None:
        warn('could not read the reference skeleton, skipping the root check')
    elif os.path.isdir(rider_dir):
        for f in sorted(os.listdir(rider_dir)):
            if not f.endswith('.fbx'):
                continue
            got = pelvis_offset(os.path.join(rider_dir, f))
            if got is None:
                warn('%s has no pelvis track' % f)
            elif abs(got - ref) < 0.01:
                if rest_at_seat:
                    bad('%s root grounded at %.3f but REST_AT_SEAT is on; '
                        'the export did not take (stale file?)' % (f, got))
                else:
                    ok('%s root at the engine reference %.3f, rotations only; '
                       'rider_sit_bone does the placing' % (f, got))
            elif seat_expect is not None and abs(got - seat_expect) < 0.1:
                # The seat now lives in the ANIMATION, so this static value is
                # frame 0 and carries the sway, a couple of centimetres off the
                # nominal seat. 6e is the check that actually matters.
                ok('%s pelvis at %.3f, on the seat (nominal %.3f); the offset is '
                   'animated, see 6e' % (f, got, seat_expect))
            else:
                # Since the seat moved into an animated delta from a reference
                # frame, this static value is just whichever frame the node was
                # left on. 6e is the check that matters.
                ok('%s pelvis static value %.3f; the seat is an animated delta '
                   'now, see 6e' % (f, got))
except Exception as exc:
    warn('root-bone check skipped: %s' % exc)


# --------------------------------------------------------------------------
print('\n6b. rider clips use the engine reference\'s bone basis')
# Blender writes bone data in its own space and compensates with Lcl Rotation
# -90 X on the armature NODE. If the Kit imports the bone hierarchy alone, that
# compensation is lost and the skeleton arrives 90 degrees out: twisted pose,
# and the root translation pushes the rider along the wrong axis. The export
# bakes the rotation into the bones so no node rotation is needed.
try:
    from fbx_read import read as _read

    def basis(path):
        _v, nodes = _read(path)
        g, node_rot = {}, None

        def walk(ns):
            nonlocal node_rot
            for n in ns:
                if n.name == 'GlobalSettings':
                    p70 = n.find('Properties70')
                    if p70:
                        for c in p70.children:
                            k = c.props[0]
                            k = k.decode(errors='replace') if isinstance(k, bytes) else k
                            if k in ('UpAxis', 'FrontAxis', 'FrontAxisSign'):
                                nums = [x for x in c.props if isinstance(x, (int, float))]
                                g[k] = nums[-1] if nums else None
                if n.name == 'Model' and len(n.props) >= 3:
                    kind = n.props[2]
                    kind = kind.decode(errors='replace') if isinstance(kind, bytes) else kind
                    if kind not in ('LimbNode', 'Limb'):
                        p70 = n.find('Properties70')
                        if p70:
                            for c in p70.children:
                                v = [x for x in c.props if isinstance(x, (bytes, str))]
                                k = v[0].decode() if v and isinstance(v[0], bytes) else (v[0] if v else '')
                                if k == 'Lcl Rotation':
                                    node_rot = [round(x, 3) for x in c.props
                                                if isinstance(x, float)][-3:]
                walk(n.children)
        walk(nodes)
        return g, node_rot

    ref_axes, ref_rot = basis(REFERENCE)
    rider_dir = os.path.join(EXPORT, 'rider')
    for f in sorted(os.listdir(rider_dir)) if os.path.isdir(rider_dir) else []:
        if not f.endswith('.fbx'):
            continue
        axes, rot = basis(os.path.join(rider_dir, f))
        spun = rot is not None and any(abs(v) > 0.01 for v in rot)
        if axes != ref_axes:
            bad('%s axes %s do not match the engine reference %s' % (f, axes, ref_axes))
        elif spun:
            bad('%s leaves a %s rotation on the armature node; the bone basis '
                'was not baked (re-run 4_export_anim_clips.py)' % (f, rot))
        else:
            ok('%s authored Z-up like the elephant clips, no node rotation' % f)
except Exception as exc:
    warn('bone-basis check skipped: %s' % exc)


# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
print(chr(10) + "6e. rider clips carry a MOVING pelvis translation")
# Both the TAOM and chariot authors say the rider's z lives in the animation.
# Ours did not survive the Kit: the cooked clip came back with 29 tracks, every
# one a quaternion, no translation at all, even when we keyed the pelvis to the
# seat. The offset was written as the SAME value on every frame, and a constant
# channel is what an importer folds away. All three components must move.
try:
    from fbx_read import read as _r2

    def _pelvis_T(path):
        _v, _ns = _r2(path)
        curves, cnodes, models, conns = {}, {}, {}, []

        def walk(nodes):
            for n in nodes:
                if n.name == 'AnimationCurve' and len(n.props) >= 1:
                    kv = n.find('KeyValueFloat')
                    if kv:
                        curves[n.props[0]] = list(kv.props[0])
                if n.name == 'AnimationCurveNode' and len(n.props) >= 2:
                    nm = n.props[1]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    cnodes[n.props[0]] = nm.replace(chr(0) + chr(1), '|').split('|')[0]
                if n.name == 'Model' and len(n.props) >= 3:
                    nm = n.props[1]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    models[n.props[0]] = nm.replace(chr(0) + chr(1), '|').split('|')[0]
                if n.name == 'C' and len(n.props) >= 3:
                    conns.append((n.props[1], n.props[2]))
                walk(n.children)
        walk(_ns)
        c2n = {a: b for a, b in conns if a in curves and b in cnodes}
        n2m = {a: models[b] for a, b in conns if a in cnodes and b in models}
        return [curves[c] for c in curves
                if c2n.get(c) in n2m and n2m[c2n[c]] == 'bip01_pelvis_0'
                and cnodes.get(c2n[c]) == 'T']

    _rd = os.path.join(EXPORT, 'rider')
    if os.path.isdir(_rd):
        for _f in sorted(os.listdir(_rd)):
            if not _f.endswith('.fbx'):
                continue
            ch = _pelvis_T(os.path.join(_rd, _f))
            if len(ch) != 3:
                bad('%s has %d pelvis translation channels, expected 3' % (_f, len(ch)))
                continue
            # Frame 0 is a reference frame: the rider grounded, no seat offset.
            # Every warg rider clip excludes frame 0 (walk source1 1, idle
            # source1 2), which says the importer expresses the clip relative to
            # its first frame. The seat offset has to be the DELTA from it.
            # The channels are X, Y, Z in order. The engine reads this delta in
            # the mount's Z-UP space: sending the 3.2 m up-offset in Y put the
            # rider 3.2 m in FRONT of the elephant, on the ground, instead of on
            # its back. Vertical belongs in Z.
            d = [c[1] - c[0] for c in ch]
            base = [c[0] for c in ch]
            if abs(d[1]) > abs(d[2]):
                bad('%s: the big offset is in Y (%+.2f) not Z (%+.2f). The engine '
                    'reads this delta Z-up, so Y puts him in front of the mount '
                    'rather than on it' % (_f, d[1], d[2]))
            elif d[2] < 1.0:
                bad('%s: frame 1 is only %+.3f above the reference frame; the '
                    'seat offset has to be the delta from frame 0' % (_f, d[2]))
            elif max(abs(b) for b in base) > 1.0:
                bad('%s: frame 0 is at %s, not the grounded reference; it must '
                    'carry no seat offset' % (_f, [round(b, 3) for b in base]))
            # The engine's forward is +Y (Blender's elephant faces -Y; the Kit
            # turns it round). A seat behind the origin is a clip built in
            # Blender's frame, and in game it sat the rider over the rear facing
            # the tail on 2026-09-11. b8c5b36, confirmed in game, had +0.93.
            elif d[1] < 0.2:
                bad('%s: the seat is at y %+.2f, BEHIND the mount origin. The '
                    'engine\'s forward is +Y; this clip was built in Blender\'s '
                    'frame and will seat the rider over the rear, facing the tail'
                    % (_f, d[1]))
            else:
                ok('%s reference frame grounded, ride lifts %+.2f m in Z and '
                   '%+.2f m forward in Y (import with Source 1 = 1)'
                   % (_f, d[2], d[1]))
except Exception as _e2:
    warn('pelvis translation check skipped: %s' % _e2)



# --------------------------------------------------------------------------
print(chr(10) + "6g. frame 0 is the bind pose, so the seated pose survives")
# The engine reads the clip as a DELTA from frame 0, rotations included. Frame 0
# used to carry the full seated BASE pose, so the seated pose cancelled and only
# a few degrees of sway survived: the rider arrived limp and folded rather than
# sitting. Frame 0 must be the neutral bind pose so the whole pose is a delta.
try:
    import glob as _g2
    from fbx_read import read as _r3

    def _rot_deltas(path):
        _v, _ns = _r3(path)
        curves, cnodes, models, conns = {}, {}, {}, []

        def walk(nodes):
            for n in nodes:
                if n.name == 'AnimationCurve' and len(n.props) >= 1:
                    kv = n.find('KeyValueFloat')
                    if kv:
                        curves[n.props[0]] = list(kv.props[0])
                if n.name == 'AnimationCurveNode' and len(n.props) >= 2:
                    nm = n.props[1]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    cnodes[n.props[0]] = nm.replace(chr(0) + chr(1), '|').split('|')[0]
                if n.name == 'Model' and len(n.props) >= 3:
                    nm = n.props[1]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    models[n.props[0]] = nm.replace(chr(0) + chr(1), '|').split('|')[0]
                if n.name == 'C' and len(n.props) >= 3:
                    conns.append((n.props[1], n.props[2]))
                walk(n.children)
        walk(_ns)
        c2n = {a: b for a, b in conns if a in curves and b in cnodes}
        n2m = {a: models[b] for a, b in conns if a in cnodes and b in models}
        out = {}
        for c in curves:
            node = c2n.get(c)
            if node in n2m and cnodes.get(node) == 'R':
                out.setdefault(n2m[node], []).append(curves[c])
        return out

    LIMBS = ('bip01_l_thigh_1', 'bip01_l_calf_2', 'bip01_r_thigh_5',
             'bip01_r_calf_6', 'bip01_spine_9')
    _rd2 = os.path.join(EXPORT, 'rider')
    if os.path.isdir(_rd2):
        for _f in sorted(os.listdir(_rd2)):
            if not _f.endswith('.fbx'):
                continue
            r = _rot_deltas(os.path.join(_rd2, _f))
            worst = 0.0
            for b in LIMBS:
                ch = r.get(b)
                if not ch or len(ch) != 3 or len(ch[0]) < 2:
                    continue
                worst = max(worst, max(abs(c[1] - c[0]) for c in ch))
            if worst < 10.0:
                bad('%s: frame 1 rotations are only %.1f deg from frame 0. The '
                    'seated pose is cancelling; frame 0 must be the BIND pose, '
                    'not the seated one' % (_f, worst))
            else:
                ok('%s seated pose is a %.0f deg delta from the bind reference'
                   % (_f, worst))
except Exception as _e4:
    warn('bind-pose check skipped: %s' % _e4)



print(chr(10) + "6c. rider clips carry the reference rig's PreRotation")
# The engine's human_skeleton.fbx stores every bone's bind orientation in
# PreRotation, 31 of 31 bones, with Lcl Rotation identity at rest. Blender bakes
# the bind into Lcl Rotation instead and writes no PreRotation at all. The
# composed orientation is the same either way, so this is a defect only if the
# Kit reads PreRotation as the joint orient. Recorded, not enforced, until that
# is proven. The elephant escapes it because we author both sides of its rig:
# 0 of 60 on the skeleton and 0 on its clips, so they agree.
try:
    from fbx_read import read as _fread

    def _prerot(path):
        _v, _ns = _fread(path)
        stat = [0, 0]

        def walk(nodes):
            for n in nodes:
                if n.name == 'Model' and len(n.props) >= 3:
                    kind = n.props[2]
                    if isinstance(kind, bytes):
                        kind = kind.decode(errors='replace')
                    if kind in ('LimbNode', 'Limb'):
                        stat[0] += 1
                        p70 = n.find('Properties70')
                        if p70:
                            for c in p70.children:
                                v = [x for x in c.props if isinstance(x, (bytes, str))]
                                key = v[0].decode() if v and isinstance(v[0], bytes) else (v[0] if v else '')
                                if key == 'PreRotation':
                                    nums = [x for x in c.props if isinstance(x, float)][-3:]
                                    if max(abs(x) for x in nums) > 0.01:
                                        stat[1] += 1
                walk(n.children)
        walk(_ns)
        return stat[0], stat[1]

    _rt, _rn = _prerot(REFERENCE)
    _rider_dir = os.path.join(EXPORT, 'rider')
    if os.path.isdir(_rider_dir):
        for _f in sorted(os.listdir(_rider_dir)):
            if not _f.endswith('.fbx'):
                continue
            _t, _n = _prerot(os.path.join(_rider_dir, _f))
            if _n == 0 and _rn > 0:
                ok('%s has no PreRotation, which is what the engine wants. Moving '
                   'the bind there left the rider upright but un-posed, so it '
                   'reads Lcl Rotation as the absolute local rotation' % _f)
            else:
                warn('%s carries PreRotation on %d of %d bones. The engine ignores '
                     'it and reads Lcl Rotation as absolute, so the bind must stay '
                     'in Lcl Rotation; re-export' % (_f, _n, _t))
except Exception as _exc:
    warn('PreRotation check skipped: %s' % _exc)



# --------------------------------------------------------------------------
print(chr(10) + "6d. monster bone attributes resolve in the COMPILED skeleton")
# Every *_bone attribute is looked up BY NAME in the skeleton's bone array. A
# name that does not match yields index -1 silently: no error, no warning. The
# guide's symptom for a bad rider_sit_bone is a rider seated at the origin.
#
# Check against the compiled skeleton in the tpac, not the FBX, because that is
# what the engine loads. Also check the convention every working mount follows:
# horse pelvis_bone=horsepelvis, camel pelvis_bone=camel_root, warg
# pelvis_bone=Root_M, all of them bone 0. Ours pointed at RigPelvis_03, index 2.
try:
    import xml.etree.ElementTree as _ET
    sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))
    import tpac_skeleton_dump as _SK

    _geo = os.path.join(ROOT, 'Modules', 'WarElephants', 'Assets',
                        'war_elephant', 'war_elephant_body_geo.tpac')
    _mon = os.path.join(ROOT, 'Modules', 'WarElephants', 'ModuleData',
                        'monsters.xml')
    _off, _dseg, _useg = _SK.find_skeleton(_geo, 'elephant_skeleton.001')
    _bones = [b['name'] for b in
              _SK.parse_skeleton_definition(_SK.read_segment_data(_geo, _dseg))['bones']]
    _root = _bones[0]

    _m = None
    for _e in _ET.parse(_mon).getroot().iter('Monster'):
        if _e.get('id') == 'war_elephant':
            _m = _e
    if _m is None:
        warn('war_elephant not found in monsters.xml')
    else:
        _bad = []
        for _k, _v in sorted(_m.attrib.items()):
            # *_index attributes are numeric, not names
            if _k.endswith('_index'):
                continue
            if not _k.endswith('_bone') and '_bone_' not in _k:
                continue
            if _v not in _bones:
                _bad.append('%s="%s"' % (_k, _v))
        if _bad:
            for _b in _bad:
                bad('%s does not name a bone in the compiled skeleton, so it '
                    'resolves to -1' % _b)
        else:
            _n = sum(1 for k in _m.attrib
                     if not k.endswith('_index')
                     and (k.endswith('_bone') or '_bone_' in k))
            ok('all %d *_bone attributes resolve in the %d bone skeleton'
               % (_n, len(_bones)))
        _pel = _m.get('pelvis_bone')
        if _pel == _root:
            ok('pelvis_bone is %r, bone 0, matching horse, camel and warg' % _root)
        else:
            warn('pelvis_bone is %r (index %s); every working mount points it at '
                 'bone 0, which here is %r'
                 % (_pel, _bones.index(_pel) if _pel in _bones else '-1', _root))
        _sit = _m.get('rider_sit_bone')
        if _sit in _bones:
            ok('rider_sit_bone %r resolves to index %d' % (_sit, _bones.index(_sit)))
except Exception as _exc:
    warn('compiled-skeleton bone check skipped: %s' % _exc)



# --------------------------------------------------------------------------
print(chr(10) + "6f. imported clips carry vanilla's pre-flag metadata byte")
# Each _anm.tpac holds an uncompressed metadata blob ending with
#     [00 ff 00 XX][u32 0][u32 flag_count][flag strings][u32 0]
# XX is 0 in 3251 of the 3253 vanilla clips that parse, and in all 17 of our
# elephant clips. The only vanilla exceptions are ready_continue_crossbow and
# inventory_idle. rider_elephant_walk came back from the Kit with XX = 1, the
# one clip that was misbehaving, so it is checked on every run now.
try:
    import glob as _glob
    import struct

    def _flagblock(m):
        for o in range(8, len(m) - 8):
            n = struct.unpack_from('<I', m, o)[0]
            if not (0 <= n <= 12):
                continue
            q, ok = o + 4, True
            for _ in range(n):
                if q + 4 > len(m):
                    ok = False
                    break
                L = struct.unpack_from('<I', m, q)[0]
                if not (1 <= L <= 64) or q + 4 + L > len(m):
                    ok = False
                    break
                s = m[q + 4:q + 4 + L]
                if not all(32 <= c < 127 for c in s):
                    ok = False
                    break
                q += 4 + L
            if ok and q == len(m) - 4 and n > 0:
                return o
        return None

    _anm = os.path.join(ROOT, 'Modules', 'WarElephants', 'Assets', 'animations')
    _bad = []
    _n = 0
    for _f in sorted(_glob.glob(os.path.join(_anm, '*_anm.tpac'))):
        _b = open(_f, 'rb').read()
        _o = 8 + 16 + 4 + 8 + 16 + 16 + 4
        _ln = struct.unpack_from('<i', _b, _o)[0]
        _nm = _b[_o + 4:_o + 4 + _ln].decode('utf-8', 'replace')
        _o += 4 + _ln
        _ms = struct.unpack_from('<q', _b, _o)[0]
        _m = _b[_o + 8:_o + 8 + _ms]
        _fo = _flagblock(_m)
        if _fo is None or _fo < 8:
            continue
        _n += 1
        if _m[_fo - 5] != 0:
            _bad.append((_nm, _m[_fo - 8:_fo - 4].hex()))
    for _nm, _hx in _bad:
        warn('%s has the pre-flag metadata byte set (%s); vanilla uses 00ff0000 '
             'on all but 2 of 3253 clips. The Kit sets it on every import of '
             'this clip, so it is recorded rather than blocking' % (_nm, _hx))
    if not _bad:
        ok('all %d parsed clips match vanilla at 00ff0000' % _n)
except Exception as _e3:
    warn('metadata byte check skipped: %s' % _e3)



# --------------------------------------------------------------------------
print(chr(10) + "6h. rider rig is in the COMPILED skeleton's basis")
# THE DEFINITION OF DONE for the mangled pose. Our elephant rig was built from
# its compiled skeleton and 9 of 9 bone rest offsets match exactly, which is why
# it animates correctly. The rider rig was built from
# modding_resources/skeletons/human_skeleton.fbx, whose bone axes are NOT the
# runtime basis: bip01_l_thigh is (0.1, 0, 0) there and (0, 0, 0.1001) in the
# compiled skeleton. Rotations then arrive valid but applied around the wrong
# per-bone axes, which is a twisted knee, spine, neck and shoulder.
try:
    sys.path.insert(0, os.path.join(ROOT, 'Haterade_codes', 'tools'))
    import tpac_skeleton_dump as _SK2
    from fbx_read import read as _r4

    _SKEL = os.path.join(os.path.dirname(os.path.dirname(REFERENCE)), '..',
                         'Modules', 'Native', 'AssetPackages', 'skeletons.tpac')
    _SKEL = os.path.normpath(_SKEL)
    _o, _ds, _us = _SK2.find_skeleton(_SKEL, 'bip01_notused')
    _eng = {b['name']: b for b in
            _SK2.parse_skeleton_definition(_SK2.read_segment_data(_SKEL, _ds))['bones']}

    def _rest(path):
        _v, _ns = _r4(path)
        out = {}

        def walk(nodes):
            for n in nodes:
                if n.name == 'Model' and len(n.props) >= 3:
                    nm, kind = n.props[1], n.props[2]
                    if isinstance(nm, bytes):
                        nm = nm.decode(errors='replace')
                    if isinstance(kind, bytes):
                        kind = kind.decode(errors='replace')
                    nm = nm.replace(chr(0) + chr(1), '|').split('|')[0]
                    if kind in ('LimbNode', 'Limb'):
                        p70 = n.find('Properties70')
                        if p70:
                            for c in p70.children:
                                v = [x for x in c.props if isinstance(x, (bytes, str))]
                                k = v[0].decode() if v and isinstance(v[0], bytes) else (v[0] if v else '')
                                if k == 'Lcl Translation':
                                    out[nm] = [x for x in c.props if isinstance(x, float)][-3:]
                walk(n.children)
        walk(_ns)
        return out

    _f = os.path.join(EXPORT, 'rider', 'rider_elephant_walk.fbx')
    if os.path.exists(_f):
        _ours = _rest(_f)
        _match = _mis = 0
        _examples = []
        for _en, _b in _eng.items():
            _cand = [k for k in _ours if k.rsplit('_', 1)[0] == _en]
            if not _cand:
                continue
            _rf = _b['rest_frame']
            _et = (_rf[12], _rf[13], _rf[14])
            _ot = _ours[_cand[0]]
            # the pelvis carries the animated seat offset, so it is not comparable
            if _en == 'bip01_pelvis':
                continue
            if all(abs(a - b) < 0.003 for a, b in zip(_et, _ot)):
                _match += 1
            else:
                _mis += 1
                if len(_examples) < 3:
                    _examples.append('%s compiled %s vs ours %s'
                                     % (_en, [round(v, 4) for v in _et],
                                        [round(v, 4) for v in _ot]))
        if _mis:
            bad('rider rig is NOT in the compiled skeleton basis: %d of %d bones '
                'differ. %s. Build the rig from the 28-bone bip01_notused in '
                'skeletons.tpac, the way the elephant rig was built'
                % (_mis, _mis + _match, '; '.join(_examples)))
        else:
            ok('all %d rider bones match the compiled skeleton basis' % _match)
except Exception as _e5:
    warn('rider basis check skipped: %s' % _e5)



print('\n7. skeleton transplant')
# A Kit save regenerates war_elephant_body_geo.tpac from the FBX, which has no
# SkeletonUserData, and the elephant goes invisible.
geo = os.path.join(MODULE, 'Assets', 'war_elephant', 'war_elephant_body_geo.tpac')
if os.path.exists(geo):
    # CHECK THE USAGE, NOT JUST THE SIZE.
    #
    # This used to pass on "more than 1000 bytes", and on 2026-09-11 it passed a
    # Kit-regenerated skeleton at 6757 bytes whose Usage was 'other' -- exactly the
    # state that makes the elephant invisible in world. The Kit does not write an
    # EMPTY block, it writes a default one, so size proves nothing. The transplant's
    # own dry run reads the block that is there now, so ask it.
    out = subprocess.run([sys.executable,
                          os.path.join(ROOT, 'tools', 'elephant_skeleton_transplant.py'),
                          geo, '--dry-run'], capture_output=True, text=True).stdout
    before = out.split('NEW UserData')[0]
    usage = re.search(r"Usage:\s*'([^']*)'", before)
    size = re.search(r'segment storage=\s*\d+\s+actual=\s*(\d+)', before)
    usage = usage.group(1) if usage else None
    if usage == 'horse':
        ok("SkeletonUserData transplanted: Usage 'horse' (%s bytes uncompressed)"
           % (size.group(1) if size else '?'))
    else:
        bad("SkeletonUserData Usage is %r, not 'horse' -- a Kit save reset it and the "
            "elephant will be INVISIBLE in world. Run: python "
            "tools/elephant_skeleton_transplant.py %s"
            % (usage, os.path.relpath(geo, ROOT)))
else:
    warn('elephant mesh tpac not found, skipping transplant check')


# --------------------------------------------------------------------------
print('\n7b. the mesh is bound in the pose the skeleton rests in')
# FOUND 2026-09-11, by the user, in the Kit viewer: the elephant's mesh sat 1.2 m
# below its own skeleton, so the feet sank and the body deformed from the wrong
# start. The test lives in tools/elephant_bind_check.py, shared with the repair
# tool tools/fix_elephant_mesh_bind.py, so the gate and the fix cannot drift apart.
try:
    import elephant_bind_check as _BC
    _ch = _BC.compiled_heights(geo) if os.path.exists(geo) else {}
    for _mp in (_BC.IMPORTED, _BC.EXPORTED):
        if not os.path.exists(_mp) or not _ch:
            continue
        _ok, _w, _o, _offs = _BC.check(_mp, _ch)
        _label = os.path.relpath(_mp, ROOT)
        if _ok is None:
            warn('%s: no skinned foot or pelvis bones to compare' % _label)
        elif not _ok:
            bad('%s: the mesh is bound in a different pose from the skeleton\'s rest '
                '(%s bound %+.3f m from where the skeleton rests it). The Kit will '
                'draw the body below its bones and the feet sink. Fix it with: '
                'python tools/fix_elephant_mesh_bind.py' % (_label, _w, _o))
        else:
            ok('%s: bind matches the skeleton rest within %.3f m on the feet and '
               'pelvis' % (_label, max(abs(v) for v in _offs.values())))
except Exception as _e7:
    warn('mesh bind check skipped: %s' % _e7)


# --------------------------------------------------------------------------
print('\n7c. every mesh an item asks for is in the Kit, with skinned materials')
# An item whose mesh no loaded AssetPackage holds faults natively instead of
# failing gracefully -- that is why the August howdah item had to be removed.
# The howdah item (2026-09-12) is written before the Kit import, so this is what
# stops a launch in between. Asset names sit in plain text in a tpac's header,
# so a byte search is safe here (unlike the LZ4 data, see "Method errors").
#
# Materials: a skinned mesh on a material without skinning never deforms, and
# once crashed the game ("Material had Skinning disabled"). The Kit writes each
# material as <name>_mtl.tpac with its enabled flags in plain text.
MESH_MATERIALS = {
    'war_elephant_body': ['africanelephant_main_material_002'],
    'er_elephant_howdah_1a': ['er_howdah_1a', 'er_howdah_carpet_1a'],
    'we_elephant_armour_1a': ['we_armour_metal', 'we_armour_cloth'],
    # the Dendra panoply (2026-09-19, from armor_pieces-ER_mod): one baked
    # material per item, named like its mesh; files in Assets/human_armor/
    'dendra_armor_helmet': ['dendra_armor_helmet'],
    'dendra_armor_cuirass': ['dendra_armor_cuirass'],
    'dendra_armor_greaves': ['dendra_armor_greaves'],
}
_tp = {}
for _base in (os.path.join(MODULE, 'Assets'), PACKS):
    for _dp, _dn, _fn in os.walk(_base):
        for _f in _fn:
            if _f.endswith('.tpac'):
                with open(os.path.join(_dp, _f), 'rb') as _fh:
                    _tp[os.path.join(_dp, _f)] = _fh.read()
try:
    import xml.etree.ElementTree as _ET
    _items = []
    for _x in sorted(os.listdir(os.path.join(MD, 'items'))):
        if _x.endswith('.xml'):
            _items += [(i.get('id'), i.get('mesh'))
                       for i in _ET.parse(os.path.join(MD, 'items', _x)).getroot().iter('Item')
                       if i.get('mesh')]
    for _id, _mesh in _items:
        # not materials or textures: a texture named <mesh>_d contains the mesh's
        # name too, and would pass for the mesh when the mesh was never imported
        _where = [p for p, d in _tp.items() if _mesh.encode() in d
                  and not p.endswith(('_mtl.tpac', '_tex.tpac'))]
        if not _where:
            bad('item %s asks for mesh %s, which is in no tpac under Assets -- import '
                'it in the Kit and Save before launching' % (_id, _mesh))
            continue
        _missing = []
        for _mat in MESH_MATERIALS.get(_mesh, []):
            _mf = [p for p in _tp if os.path.basename(p) == _mat + '_mtl.tpac']
            if not _mf:
                _missing.append('%s (no %s_mtl.tpac)' % (_mat, _mat))
            elif b'skinning' not in _tp[_mf[0]]:
                _missing.append('%s (Skinning is OFF: Material Inspector -> Vertex '
                                'Layout -> Skinning, Compile Shader, Save)' % _mat)
        if _missing:
            bad('item %s: mesh %s is imported but its material %s' % (
                _id, _mesh, '; '.join(_missing)))
        else:
            ok('item %s: mesh %s in %s%s' % (
                _id, _mesh, os.path.relpath(_where[0], MODULE),
                ', materials skinned' if MESH_MATERIALS.get(_mesh) else ''))
except Exception as _e7c:
    bad('item mesh check could not run: %s' % _e7c)


# --------------------------------------------------------------------------
print('\n7c2. the wound and the blood on the skin (ElephantCombatBehavior.Gore.cs asks for them by name)')
try:
    import glob as _glob
    _cs = os.path.join(MODULE, 'Assets', 'war_elephant')
    if not _glob.glob(os.path.join(_cs, 'we_blood_*')):
        ok('this edition has none')
    else:
        for _mesh, _mat in (('we_blood_head', 'we_blood'), ('we_blood_tusks', 'we_blood'), ('we_wound_1', 'we_wound'),
                            ('we_wound_2', 'we_wound'), ('we_wound_3', 'we_wound')):
            _g = os.path.join(_cs, _mesh + '_geo.tpac')
            _m = os.path.join(_cs, _mat + '_mtl.tpac')
            if not (os.path.isfile(_g) and os.path.isfile(_m)):
                bad('%s or its material %s is not in Assets/war_elephant' % (_mesh, _mat))
                continue
            _gb, _mb = open(_g, 'rb').read(), open(_m, 'rb').read()
            if _mb[0x34:0x44] not in _gb:
                bad('%s does not use the material %s that is there' % (_mesh, _mat))
            elif b'skinning' not in _mb or b'alpha_test' not in _mb:
                bad('%s: skinning or alpha_test is off' % _mat)
            else:
                ok('%s with %s' % (_mesh, _mat))
except Exception as _e7g:
    bad('blood mesh check could not run: %s' % _e7g)


# --------------------------------------------------------------------------
print('\n7d. howdah crews: every howdah, troop and weapon they name exists')
# ModuleData/howdah_crews.xml is read by WarElephants.dll at the start of every
# battle, and anything it cannot resolve is only logged -- a mistyped troop just
# leaves that man out of the howdah. Catch it here instead. The crew troops in
# the module's own NPCCharacters files are checked too: their gear must exist, and
# their face must be a BodyProperty template (an NPCCharacter.x face once made
# every character in the game render squished).
try:
    import glob
    import xml.etree.ElementTree as _ET
    _GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord"

    def _ids(files, tags):
        out = set()
        for f in files:
            try:
                txt = open(f, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            for t in tags:
                out.update(re.findall(r'<%s\s[^>]*?\bid="([^"]+)"' % t, txt))
        return out

    _mod_item_files = glob.glob(os.path.join(MD, 'items', '*.xml'))
    _base_items = _ids(glob.glob(os.path.join(_GAME, 'Modules', 'SandBoxCore', 'ModuleData', 'items', '*.xml')),
                       ('Item', 'CraftedItem'))
    _harness = set()
    for _f in _mod_item_files:
        for _i in _ET.parse(_f).getroot().iter('Item'):
            if _i.get('Type') == 'HorseHarness':
                _harness.add(_i.get('id'))
    _sub = _ET.parse(os.path.join(MODULE, 'SubModule.xml')).getroot()
    _troop_files = [os.path.join(MD, n.get('path') + '.xml') for n in _sub.iter('XmlName')
                    if n.get('id') == 'NPCCharacters']
    _troops = (_ids(glob.glob(os.path.join(_GAME, 'Modules', 'SandBoxCore', 'ModuleData', '*.xml')),
                    ('NPCCharacter',))
               | _ids(_troop_files, ('NPCCharacter',)))

    # The mods this module depends on (Eagle Rising, for ER_war-elephants): what
    # they define exists -- and the base-game items their XSLT patches delete do
    # NOT. The game (ObjectSystem CreateMergedXmlFile) runs a mod's XSLT over
    # everything merged before it, then merges the mod's own XML; a patch only
    # runs when a same-named .xml sits beside it, as Eagle Rising's
    # er_native_items/*.xslt do. Our own items merge after, untouched.
    _std = {'Native', 'SandBoxCore', 'Sandbox', 'StoryMode', 'CustomBattle', 'Bannerlord.Harmony'}
    _deps = [d.get('Id') for d in _sub.iter('DependedModule') if d.get('Id') not in _std]
    _dep_items, _deleted = set(), set()
    for _dep in _deps:
        _dmd = os.path.join(_GAME, 'Modules', _dep, 'ModuleData')
        if not os.path.isdir(_dmd):
            continue
        _dfiles = glob.glob(os.path.join(_dmd, '**', '*.xml'), recursive=True)
        _dep_items |= _ids(_dfiles, ('Item', 'CraftedItem'))
        _troops |= _ids(_dfiles, ('NPCCharacter',))
        for _x in glob.glob(os.path.join(_dmd, '**', '*.xslt'), recursive=True):
            if os.path.exists(_x[:-5] + '.xml'):
                _deleted |= set(re.findall(r"<xsl:template\s+match=\"(?:Crafted)?Item\[@id='([^']+)'\]\"\s*/>",
                                           open(_x, encoding='utf-8', errors='replace').read()))
    _items = (_base_items - _deleted) | _dep_items | _ids(_mod_item_files, ('Item', 'CraftedItem'))
    if _deps:
        ok('also counted, as this module depends on them: %s (%d items defined; %d base-game items '
           'deleted by their patches, so those count as missing)'
           % (', '.join(_deps), len(_dep_items), len(_deleted & _base_items)))

    # the module's own troops: gear that exists, and a BodyProperty face
    for _f in _troop_files:
        if not os.path.exists(_f):
            bad('SubModule.xml registers %s, which does not exist' % os.path.relpath(_f, MODULE))
            continue
        for _c in _ET.parse(_f).getroot().iter('NPCCharacter'):
            _cid = _c.get('id')
            for _fk in _c.iter('face_key_template'):
                if not (_fk.get('value') or '').startswith('BodyProperty.'):
                    bad('troop %s: face %s is not a BodyProperty template (this once made every '
                        'character render squished)' % (_cid, _fk.get('value')))
            for _e in _c.iter('equipment'):
                _it = (_e.get('id') or '').replace('Item.', '', 1)
                if _it not in _items:
                    bad('troop %s: %s item %s does not exist' % (_cid, _e.get('slot'), _it))

    _cf = os.path.join(MD, 'howdah_crews.xml')
    if not os.path.exists(_cf):
        warn('no ModuleData/howdah_crews.xml: the DLL uses its built-in crews')
    else:
        _n = 0
        for _h in _ET.parse(_cf).getroot().iter('Howdah'):
            _item = (_h.get('item') or '').strip()
            _men = list(_h.iter('Crewman'))
            if _item not in _harness:
                bad('howdah_crews.xml: %r is not a HorseHarness item in items/*.xml' % _item)
            if not _men or len(_men) > 2:
                bad('howdah_crews.xml: %s has %d crewmen; the tower holds 1 or 2' % (_item, len(_men)))
            for _m in _men:
                _t = (_m.get('troop') or '').strip()
                if _t not in _troops:
                    warn('howdah_crews.xml: %s: troop %r is in neither this module nor the base '
                         'game (fine only if another loaded mod defines it)' % (_item, _t))
                _ws = [(_w.get('id') or '').strip() for _w in _m.iter('Weapon')]
                if len(_ws) > 4:
                    bad('howdah_crews.xml: %s: %s lists %d weapons; a man has 4 slots'
                        % (_item, _t, len(_ws)))
                for _w in _ws:
                    if _w not in _items:
                        warn('howdah_crews.xml: %s: weapon %r is in neither this module nor the base '
                             'game (fine only if another loaded mod defines it)' % (_item, _w))
            _n += 1
        _crewed = set(h.get('item') for h in _ET.parse(_cf).getroot().iter('Howdah'))
        for _hid in sorted(_harness - _crewed):
            if _hid != 'war_elephant_howdah':
                warn('%s is a howdah item with no crew in howdah_crews.xml (it will carry none)' % _hid)
        ok('howdah_crews.xml: %d crewed howdah(s) read; troops checked in %d file(s)'
           % (_n, len(_troop_files)))
except Exception as _e7d:
    bad('howdah crew check could not run: %s' % _e7d)


# --------------------------------------------------------------------------
print('\n8. delegated checks')
for script, label in (('check_usage_parity.py', 'monster usage set vs vanilla horse'),
                      ('check_clip_flags.py', 'quad_movement only on gait clips')):
    p = os.path.join(ROOT, 'tools', script)
    if not os.path.exists(p):
        continue
    r = subprocess.run([sys.executable, p], capture_output=True, text=True)
    line = (r.stdout.strip().splitlines() or [''])[0]
    if r.returncode == 0:
        ok('%s: %s' % (label, line))
        continue

    # A bad clip usage only matters if an action actually resolves to that
    # clip. An unbound clip with a stray flag is worth cleaning but cannot
    # crash anything, and calling it a blocker makes the verdict noise.
    bound = {a.get('animation') for s in root.iter('action_set')
             for a in s.iter('action')}
    for l in r.stdout.strip().splitlines():
        l = l.strip()
        if not l.startswith('!!'):
            continue
        clip = l[2:].split(':')[0].strip()
        if clip and clip not in bound:
            warn('%s (no action resolves to this clip, so it cannot crash; '
                 'still worth clearing in the Kit)' % l[2:].strip())
        else:
            bad(l)


# --------------------------------------------------------------------------
print()
if problems:
    print('DO NOT LAUNCH -- %d problem(s):' % len(problems))
    for p in problems:
        print('   * %s' % p)
    sys.exit(1)
if notes:
    print('%d note(s):' % len(notes))
    for n in notes:
        print('   - %s' % n)
print('GO. Nothing blocking a launch.')
sys.exit(0)
