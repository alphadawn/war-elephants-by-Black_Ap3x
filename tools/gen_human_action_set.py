#!/usr/bin/env python3
"""SUPERSEDED by tools/rider_animations.py.

This was the scaffold that proved the rider mechanism on 2026-09-05. Its logic
now lives in tools/action_set_lib.py so there is one source of truth, and
rider_animations.py is the tool to use. This forwards the old flags so anything
that called it still works.

    --vanilla-rider  ->  rider_animations.py --preset vanilla
    --marker-rider   ->  rider_animations.py --preset marker
    (no flag)        ->  rider_animations.py --preset ours
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'rider_animations.py')

preset = 'ours'
if '--vanilla-rider' in sys.argv:
    preset = 'vanilla'
elif '--marker-rider' in sys.argv:
    preset = 'marker'

print('gen_human_action_set.py is superseded; forwarding to '
      'rider_animations.py --preset %s\n' % preset)
sys.exit(subprocess.call([sys.executable, TOOL, '--preset', preset]))
