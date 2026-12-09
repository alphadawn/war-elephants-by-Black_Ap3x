#!/usr/bin/env python3
"""Sanity-check the elephant animation clips for the flag that caused the crash.

Background: on 2026-09-02 the game hard-crashed (native access violation at +0x10)
in every mount context because `war_elephant_look_right` carried the
`quad_movement` clip usage with its step points unset. In an action set declared
movement_system="quadrupedal", a gait-tagged clip with no step points builds a
null gait structure.

Rule enforced here:
  * war_elephant_walk and war_elephant_charge  MUST carry quad_movement
  * every other clip                           MUST NOT

Exit 0 = clean, 1 = problem found.

Usage:  python tools/check_clip_flags.py [animations-dir]
"""
import os
import re
import sys

DEFAULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           '..', 'Modules', 'WarElephants', 'Assets', 'animations')

# war_elephant_stand_for_movement_data (2026-09-13): the standing clip, copied from vanilla
# horse_stand_for_movement_data -- quad_movement, loop displacement 0, pace limits -0.4..0.4,
# step points unset, no flags. Vanilla's own standing clip has unset step points too.
# war_elephant_turn_left / _right (2026-09-13): the in-place pivots, bound to *_turn_left/_right --
# quad_movement loop 1.5, pace limits 0..0 (vanilla horse_turn_left's), step points set.
GAIT_CLIPS = {'war_elephant_walk', 'war_elephant_charge', 'war_elephant_stand_for_movement_data',
              'war_elephant_turn_left', 'war_elephant_turn_right'}


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DIR
    if not os.path.isdir(d):
        print(f'CLIPS: directory not found: {d}')
        return 1

    problems = []
    rows = []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('_anm.tpac'):
            continue
        name = fn[:-len('_anm.tpac')]
        blob = open(os.path.join(d, fn), 'rb').read()
        has_quad = b'quad_movement' in blob
        should = name in GAIT_CLIPS
        rows.append((name, has_quad, should))
        if has_quad and not should:
            problems.append(f'{name}: has quad_movement but is NOT a gait clip '
                            f'(this is the crash bug - remove the clip usage)')
        elif should and not has_quad:
            problems.append(f'{name}: is a gait clip but MISSING quad_movement '
                            f'(quadruped gaits will not resolve)')

    if not rows:
        print(f'CLIPS: no *_anm.tpac found in {d}')
        return 1

    if problems:
        print(f'CLIPS: {len(problems)} PROBLEM(S) in {len(rows)} clips')
        for p in problems:
            print(f'   !! {p}')
        return 1

    gait = sum(1 for _, q, _ in rows if q)
    print(f'CLIPS: OK - {len(rows)} clips, {gait} tagged quad_movement '
          f'({", ".join(sorted(GAIT_CLIPS))})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
