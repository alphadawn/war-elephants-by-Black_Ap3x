#!/usr/bin/env python3
"""Populate SkeletonUserData for the 60-bone `elephant_skeleton.001`.

This is a THIN WRAPPER around haterade22's `tpac_skeleton_transplant.py`
(TAOM, MIT licence — see ../Haterade_codes/). All the hard parts are his: the
tpac TOC parser, the LZ4 encoder, the segment offset updater and the safe
rewrite path. His file is kept byte-identical in Haterade_codes/tools/ and is
imported, not edited.

Only the two creature-specific pieces are overridden here:

  1. classify_bone()  — his is spider-shaped ('root_m', 'joint22_l', ...).
     Ours maps the elephant rig and, unlike his, also emits the `type` field.

  2. build_userdata() — copied from his with two changes, both marked CHANGED:
       a. writes cls['type'] instead of a hardcoded ''
       b. the axial-child rule picks the spine chain instead of matching '_m'
       c. supports 'disabled' bodies (mass/radius = -1), as native does
       d. writes no ragdoll joint to a disabled body, as native does (2026-12-12)

Values are modelled on native `sheep_skeleton`, the closest readable native
quadruped that renders correctly in world:

    sheeppelvis  type='quadruped_pelvis'  body_type='abdomen'           mass=30
    sheepspine2  type='quadruped_spine_2' body_type='chest'             mass=30
    sheepneck1   type='quadruped_neck_1'  body_type='neck'              mass=3
    sheep_head   type='quadruped_head'    body_type='head'              mass=10
    legs         type=''                  body_type='quadrupedal_legs'  mass=20->6
    sheep_mouth  type=''                  body_type='head'   mass=-1 radius=-1

Masses are ~4x sheep. They are engine units for the ragdoll solver, not real
kilograms — an elephant is ~80x a sheep, but very large masses destabilise the
solver. 4x is a deliberate, tunable starting point.

Usage:
  python tools/elephant_skeleton_transplant.py <tpac> [--dry-run] [--out <path>]
"""
import os
import sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
HIS = os.path.join(HERE, '..', 'Haterade_codes', 'tools', 'tpac_skeleton_transplant.py')

_spec = importlib.util.spec_from_file_location('taom_transplant', HIS)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

SKELETON_NAME = 'elephant_skeleton.001'

# Mass scale relative to native sheep_skeleton.
S = 4.0


def classify_bone(name: str) -> dict:
    """Map an elephant bone to its engine body type + physics defaults.

    Returns: group, type, body_type, mass, radius_frac, swing1, swing2,
             and optionally disabled=True (emits mass/radius -1, as
             native sheep_mouth does for a non-physical bone).
    """
    n = name.lower()

    # --- eyes: non-physical, mirrors native sheep_mouth -------------------
    if 'eye' in n:
        return {'group': 'eye', 'type': '', 'body_type': 'head',
                'mass': -1.0, 'radius_frac': 0.0, 'swing1': 0.10,
                'swing2': 0.10, 'disabled': True}

    # --- ears: 18 bones, no native precedent. Light, loose ----------------
    if 'ear' in n:
        return {'group': 'ear', 'type': '', 'body_type': 'head',
                'mass': 1.0, 'radius_frac': 0.20, 'swing1': 0.40, 'swing2': 0.40}

    # --- trunk: 12 bones, no native precedent. Tapering, floppy -----------
    if 'trunk' in n:
        idx = 1
        for i in range(12, 0, -1):
            if n.startswith('rigtrunk%d_' % i):
                idx = i
                break
        mass = max(2.0, 20.0 - (idx - 1) * 1.6)      # 20 at the base -> 2 at the tip
        return {'group': 'trunk', 'type': '', 'body_type': 'head',
                'mass': mass, 'radius_frac': 0.35, 'swing1': 0.50, 'swing2': 0.50}

    if 'jaw' in n:
        return {'group': 'jaw', 'type': '', 'body_type': 'head',
                'mass': 4.0, 'radius_frac': 0.20, 'swing1': 0.20, 'swing2': 0.20}

    # --- head / neck ------------------------------------------------------
    if 'righead' in n:
        return {'group': 'head', 'type': 'quadruped_head', 'body_type': 'head',
                'mass': 10.0 * S, 'radius_frac': 0.35, 'swing1': 0.35, 'swing2': 0.35}
    if 'rigneck1' in n:
        return {'group': 'neck', 'type': 'quadruped_neck_1', 'body_type': 'neck',
                'mass': 3.0 * S, 'radius_frac': 0.30, 'swing1': 0.30, 'swing2': 0.30}
    if 'neck' in n:
        return {'group': 'neck', 'type': '', 'body_type': 'neck',
                'mass': 3.0 * S, 'radius_frac': 0.30, 'swing1': 0.30, 'swing2': 0.30}

    # --- legs: collarbone / upper / mid / ankle ---------------------------
    if 'collarbone' in n:
        return {'group': 'leg_collar', 'type': '', 'body_type': 'quadrupedal_legs',
                'mass': 20.0 * S, 'radius_frac': 0.25, 'swing1': 0.087, 'swing2': 0.175}
    # Foot bones added 2026-09-04 (RigLFLegFoot_092 etc). Must be matched BEFORE
    # 'ankle': without a rule they fall through to 'unknown' and get body_type
    # 'abdomen', giving the animal four torso-typed collision bodies at ground
    # level. Same physics as the ankle above them; they are the contact point.
    if 'foot' in n:
        return {'group': 'leg_foot', 'type': '', 'body_type': 'quadrupedal_legs',
                'mass': 6.0 * S, 'radius_frac': 0.18, 'swing1': 0.175, 'swing2': 0.262}
    if 'ankle' in n:
        return {'group': 'leg_ankle', 'type': '', 'body_type': 'quadrupedal_legs',
                'mass': 6.0 * S, 'radius_frac': 0.18, 'swing1': 0.175, 'swing2': 0.262}
    if 'leg2' in n:
        return {'group': 'leg_mid', 'type': '', 'body_type': 'quadrupedal_legs',
                'mass': 14.0 * S, 'radius_frac': 0.20, 'swing1': 0.175, 'swing2': 0.262}
    if 'leg1' in n:
        return {'group': 'leg_upper', 'type': '', 'body_type': 'quadrupedal_legs',
                'mass': 20.0 * S, 'radius_frac': 0.22, 'swing1': 0.175, 'swing2': 0.262}

    # --- body axis --------------------------------------------------------
    if 'pelvis' in n:
        return {'group': 'pelvis', 'type': 'quadruped_pelvis', 'body_type': 'abdomen',
                'mass': 30.0 * S, 'radius_frac': 0.40, 'swing1': 0.175, 'swing2': 0.175}
    if 'rigspine2' in n:
        return {'group': 'spine', 'type': 'quadruped_spine_2', 'body_type': 'chest',
                'mass': 30.0 * S, 'radius_frac': 0.40, 'swing1': 0.175, 'swing2': 0.175}
    if 'spine' in n or 'chest' in n:
        return {'group': 'spine', 'type': '', 'body_type': 'chest',
                'mass': 30.0 * S, 'radius_frac': 0.40, 'swing1': 0.175, 'swing2': 0.175}
    if 'rigroot' in n or 'rootjoint' in n:
        return {'group': 'root', 'type': '', 'body_type': 'abdomen',
                'mass': 30.0 * S, 'radius_frac': 0.30, 'swing1': 0.10, 'swing2': 0.10}

    return {'group': 'unknown', 'type': '', 'body_type': 'abdomen',
            'mass': 1.0 * S, 'radius_frac': 0.15, 'swing1': 0.30, 'swing2': 0.50}


# CHANGED (b): his rule prefers a child whose name ends '_m' (spider axial
# naming). Ours has no such convention, so the first child of the pelvis is a
# leg and the body capsule would run down the leg instead of along the spine.
_AXIAL_PRIORITY = ('spine1', 'spine2', 'spine3', 'chest', 'neck1', 'neck2',
                   'trunk1', 'jaw1', 'leg2', 'ankle', 'leg1', 'pelvis')


def _axial_child(bones, kids):
    best, best_rank = None, len(_AXIAL_PRIORITY) + 1
    for k in kids:
        nm = bones[k]['name'].lower()
        for rank, token in enumerate(_AXIAL_PRIORITY):
            if token in nm and rank < best_rank:
                best, best_rank = k, rank
                break
    return best if best is not None else kids[0]


FINISHED = os.path.join(HERE, 'elephant_corpse_physics.bin')


def finished_userdata(names):
    if not os.path.exists(FINISHED):
        return None
    d = open(FINISHED, 'rb').read()
    r = T.Reader(d)
    r.f32(); r.vec4(); r.vec4(); r.sized_string(); r.sized_string(); r.guid()
    got = []
    for _ in range(r.i32()):
        got.append(r.sized_string()); r.b(); r.sized_string(); r.sized_string()
        r.f32(); r.vec4(); r.vec4(); r.f32(); r.vec4(); r.vec4(); r.f32(); r.f32()
    return d if got == list(names) else None


def build_userdata(parsed_def, original_userdata, usage='horse'):
    """Copied from haterade22's build_userdata; changes marked CHANGED."""
    bones = parsed_def['bones']
    # CHANGED (e), 2026-12-25: the finished data, as long as the skeleton still has the same bones.
    # The rules below put two 120 kg corpse bodies on the ground bones (_rootJoint, RigRoot_02), metres
    # under a lying elephant, and the corpse was dragged through the ground. The file is made by
    # for_review/corpse_2026-12-25/scripts/corpse_build.py; see ELEPHANT_HANDOFF.md, "The corpse that vanished".
    done = finished_userdata([b['name'] for b in bones])
    if done:
        print('  using ' + os.path.basename(FINISHED))
        return done
    print('  WARNING: the bones changed, so the finished corpse physics does not fit: corpses will vanish')
    w = T.Writer()
    if original_userdata:
        w.f32(original_userdata['bb_padding'])
        w.vec4(original_userdata['bb_min'])
        w.vec4(original_userdata['bb_max'])
    else:
        w.f32(0.0)
        w.vec4((0.0, 0.0, 0.0, 1.0))
        w.vec4((0.0, 0.0, 0.0, 1.0))

    w.sized_string(usage)

    if original_userdata:
        w.sized_string(original_userdata['unknown_str'])
        w.guid(original_userdata['unknown_guid'])
        unknown_int = original_userdata['unknown_int']
    else:
        w.sized_string('')
        w.guid(b'\x00' * 16)
        unknown_int = 0

    children = {}
    for idx, bn in enumerate(bones):
        if bn['parent_idx'] >= 0:
            children.setdefault(bn['parent_idx'], []).append(idx)

    def capsule_p2(i):
        kids = children.get(i, [])
        if kids:
            rf = bones[_axial_child(bones, kids)]['rest_frame']   # CHANGED (b)
            return (rf[12], rf[13], rf[14])
        rf = bones[i]['rest_frame']
        mag = (rf[12] ** 2 + rf[13] ** 2 + rf[14] ** 2) ** 0.5
        return (0.0, mag if mag > 1e-4 else 0.1, 0.0)

    w.i32(len(bones))
    group_counts = {}
    for i, b in enumerate(bones):
        cls = classify_bone(b['name'])
        group_counts[cls['group']] = group_counts.get(cls['group'], 0) + 1
        p2 = capsule_p2(i)
        seglen = (p2[0] ** 2 + p2[1] ** 2 + p2[2] ** 2) ** 0.5
        if cls.get('disabled'):                                   # CHANGED (c)
            mass, r, rmax = -1.0, -1.0, -1.0
        else:
            mass = cls['mass']
            r = max(0.02, cls['radius_frac'] * seglen)
            rmax = r * 1.2
        w.sized_string(b['name'])
        w.b(False)
        w.sized_string(cls['type'])                               # CHANGED (a)
        w.sized_string(cls['body_type'])
        w.f32(mass)
        w.vec4((0.0, 0.0, 0.0, 1.0))
        w.vec4((p2[0], p2[1], p2[2], 1.0))
        w.f32(r)
        w.vec4((0.0, 0.0, 0.0, 1.0))
        w.vec4((p2[0], p2[1], p2[2], 1.0))
        w.f32(r)
        w.f32(rmax)

    print('  Bone classification:')
    for g, c in sorted(group_counts.items()):
        print(f'    {g:12s}: {c} bones')

    w.i32(unknown_int)

    # CHANGED (d), 2026-12-12: no ragdoll joint touches a disabled body. Native never does
    # this on a creature where blows land: sheep_mouth and the horse's four hooves are
    # disabled AND jointless (of 716 native skeletons only camel_skeleton, at the tips of
    # its feet, and holster_skeleton have one). Ours joined both disabled eyes to the
    # head, the most-hit part of a charging elephant, and testers crashed inside native
    # Agent.Die reading through a missing object, on elephants killed from the front.
    def _disabled(name):
        return bool(classify_bone(name).get('disabled'))

    pairs = [(i, b) for i, b in enumerate(bones) if b['parent_idx'] >= 0
             and not _disabled(b['name']) and not _disabled(bones[b['parent_idx']]['name'])]
    w.i32(len(pairs))
    for i, b in pairs:
        parent_name = bones[b['parent_idx']]['name']
        child_name = b['name']
        cls = classify_bone(child_name)
        w.u32(0)
        w.sized_string('d6')
        w.sized_string(f'joint_{parent_name}_{child_name}')
        w.sized_string(child_name)
        w.sized_string(parent_name)
        w.quat((1.0, 0.0, 0.0, 0.0))
        w.vec4((0.0, 0.0, 0.0, 1.0))
        w.sized_string('locked')
        w.sized_string('locked')
        w.sized_string('locked')
        w.sized_string('locked')
        w.sized_string('limited')
        w.sized_string('limited')
        w.f32(0.010)
        w.f32(0.0)
        w.f32(0.0)
        w.f32(cls['swing1'])
        w.f32(cls['swing2'])

    return w.bytes_()


# Install our overrides into his module, then run his main() unchanged.
T.classify_bone = classify_bone
T.build_userdata = build_userdata


def check(tpac_path):
    """Report whether the skeleton's userdata is populated.

    Exit 0 = already correct, 2 = needs the transplant, 3 = cannot read.
    """
    dump_path = os.path.join(HERE, '..', 'Haterade_codes', 'tools', 'tpac_skeleton_dump.py')
    spec = importlib.util.spec_from_file_location('taom_dump', dump_path)
    D = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(D)
    try:
        off, dseg, useg = D.find_skeleton(tpac_path, SKELETON_NAME)
        if off is None:
            print(f'CHECK: skeleton {SKELETON_NAME!r} not found in {tpac_path}')
            return 3
        u = D.parse_skeleton_userdata(D.read_segment_data(tpac_path, useg))
    except Exception as e:
        print(f'CHECK: could not read skeleton ({e})')
        return 3
    live = sum(1 for b in u['bodies'] if b['body_type'] not in ('', 'none'))
    # a skeleton written before CHANGED (d) still joins the disabled eyes: re-apply it
    disabled = {b['bone_name'] for b in u['bodies'] if b['mass'] < 0}
    bad_joints = [c['name'] for c in u['constraints']
                  if c['bone1'] in disabled or c['bone2'] in disabled]
    ok = (u['usage'] == 'horse' and live > 0 and len(u['constraints']) > 0 and not bad_joints)
    print('CHECK: usage=%r  bodies_with_type=%d/%d  constraints=%d  joints_on_disabled=%d  ->  %s'
          % (u['usage'], live, len(u['bodies']), len(u['constraints']), len(bad_joints),
             'OK' if ok else 'NEEDS TRANSPLANT'))
    return 0 if ok else 2


if __name__ == '__main__':
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        sys.exit(1)
    if '--check' in argv:
        sys.exit(check(argv[0]))
    sys.argv = [sys.argv[0], argv[0], SKELETON_NAME] + argv[1:]
    T.main()
