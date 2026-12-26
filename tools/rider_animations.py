#!/usr/bin/env python3
"""Choose which rider animation plays for each thing the elephant does.

WHY THIS EXISTS
---------------
On 2026-09-05 we proved we can drive the PLAYER's animation from the elephant.
The rider sat on an invisible throne while the elephant stood still and threw
both arms up the moment it walked, entirely from our own XML. See
tools/action_set_lib.py for the two rules that make it work.

Doing that by hand means regenerating a 4780 row action set every time, so this
does it for you. You pick a clip for each of the 15 things the elephant can be
doing; it writes and verifies the file.

USAGE
-----
    python tools/rider_animations.py               pick clips, one slot at a time
    python tools/rider_animations.py --list        show what is bound right now
    python tools/rider_animations.py --apply       rewrite from the saved choices
                                                   (RUN THIS AFTER A GAME PATCH)
    python tools/rider_animations.py --preset marker    obvious test clips
    python tools/rider_animations.py --preset vanilla   behave like a horse rider
    python tools/rider_animations.py --preset ours      our own rider_elephant_* clips
    python tools/rider_animations.py --all <clip>       every slot to ONE clip (falls stay vanilla)

Your choices are saved to tools/rider_bindings.json, so --apply reproduces them
exactly. Nothing is written until you confirm.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import action_set_lib as lib

CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rider_bindings.json')

# Clips that could only have come from our rows. No mounted rider plays these,
# and they look nothing like each other, so a test is unambiguous.
MARKERS = {'still': 'anim_sit_idle_throne_1', 'moving': 'cheer_1'}

MOVING_GROUPS = {'walk', 'walk_back', 'trot', 'canter', 'gallop', 'turn', 'turn_left',
                 'turn_right', 'walk_left', 'walk_right', 'run_look',
                 'run_left', 'run_right',
                 'look', 'jump', 'attack', 'impact', 'stop', 'adder'}


# --------------------------------------------------------------------------
# presets
# --------------------------------------------------------------------------
def preset_marker(groups, van_rows, _rider):
    return {g: (MARKERS['moving'] if g in MOVING_GROUPS else MARKERS['still'])
            for g in groups}


def preset_vanilla(groups, van_rows, _rider):
    """Whatever vanilla gives the matching act_horse_* for the first row."""
    out = {}
    for g, types in groups.items():
        clip = None
        for t in types:
            suffix = t[len('act_elephant_'):]
            for cand in ('act_horse_' + suffix, 'act_mount_' + suffix):
                if cand in van_rows:
                    clip = van_rows[cand]
                    break
            if clip:
                break
        out[g] = clip or van_rows.get('act_horse_stand_1')
    return out


# which of our three authored clips suits each slot
OURS_BY_SLOT = {
    'stand': 'idle', 'idle': 'idle',
    'walk': 'walk', 'walk_back': 'walk', 'turn': 'walk', 'look': 'walk',
    'adder': 'walk', 'jump': 'walk', 'stop': 'walk',    # the elephant plays its walk clip
    'trot': 'run', 'canter': 'run', 'gallop': 'run', 'run_look': 'run',
    # the neck he holds swings away in a turn: each has its own clip, frame for frame with
    # the elephant's (2026-12-25)
    'run_left': 'run_turn_left', 'run_right': 'run_turn_right',
    # the saddle hardly drops in the attack and hit clips: the idle clip sinks him 0-6 cm in
    # them, the walk clip 22-29 (measured in Blender 2026-12-25)
    'attack': 'idle', 'impact': 'idle',
    # 2026-12-25: made from the elephant's own clips, frame for frame
    'turn_left': 'turn_left', 'turn_right': 'turn_right',
    'walk_left': 'walk_turn_left', 'walk_right': 'walk_turn_right',
    'kneel_down': 'kneel_down', 'lying': 'lying', 'kneel_up': 'kneel_up',
    'alert': 'idle_alert', 'ram': 'head_ram', 'throw': 'trunk_throw',
    'ram_walk': 'head_ram_walk', 'ram_run': 'head_ram_run',
    'throw_walk': 'trunk_throw_walk', 'throw_run': 'trunk_throw_run',
    'victim_held': 'victim_held', 'victim_held_walk': 'victim_held_walk',
    'victim_held_run': 'victim_held_run', 'victim_fly': 'victim_fly',
    # 'fall' deliberately absent: see below
}


def preset_ours(groups, van_rows, rider):
    """Our own clips where we have one, vanilla where we do not.

    Falls stay on vanilla's rider_fall_* clips. We have authored no falling
    rider animation, and forcing a seated pose onto a death would look wrong.

    A slot whose clip is not imported yet falls back to vanilla rather than
    naming a missing resource, because naming one crashes the campaign map.
    """
    have = {k: 'rider_elephant_' + k for k in sorted(set(OURS_BY_SLOT.values()))
            if 'rider_elephant_' + k in rider}
    fallback = preset_vanilla(groups, van_rows, rider)
    out = {}
    for g in groups:
        want = OURS_BY_SLOT.get(g)
        clip = have.get(want)
        if clip is None and want in ('run_turn_left', 'run_turn_right', 'head_ram_run',
                                     'trunk_throw_run'):
            clip = have.get('run')
        if clip is None and want in ('turn_left', 'turn_right', 'walk_turn_left', 'walk_turn_right',
                                     'head_ram_walk', 'trunk_throw_walk'):
            clip = have.get('walk')
        if clip is None and want in ('kneel_down', 'lying', 'kneel_up', 'idle_alert', 'head_ram',
                                     'trunk_throw'):
            clip = have.get('idle')
        if clip is None and want == 'run':
            clip = have.get('walk')          # run not imported yet
        out[g] = clip or fallback[g]
    return out


def preset_all(clip):
    """Bind every slot to ONE clip. Falls stay on vanilla's rider_fall_*.

    This is the right shape for a first test: one variable, so if it works you
    know the chain works, and if it breaks there is only one thing it can be.
    """
    def build(groups, van_rows, rider):
        fallback = preset_vanilla(groups, van_rows, rider)
        return {g: (fallback[g] if g == 'fall' else clip) for g in groups}
    return build


PRESETS = {'marker': preset_marker, 'vanilla': preset_vanilla, 'ours': preset_ours}


# --------------------------------------------------------------------------
# display
# --------------------------------------------------------------------------
def load_config():
    if os.path.exists(CONFIG):
        return json.load(open(CONFIG, encoding='utf-8'))
    return {}


def save_config(choices):
    json.dump(choices, open(CONFIG, 'w', encoding='utf-8'), indent=2, sort_keys=True)


def expand(choices, groups):
    """{group: clip} -> {action type: clip}"""
    out = {}
    for g, types in groups.items():
        clip = choices.get(g)
        if clip:
            for t in types:
                out[t] = clip
    return out


def show(choices, groups, rider, known):
    print()
    print('  %-11s %-28s %5s  %s' % ('SLOT', 'WHEN THE ELEPHANT IS', 'ROWS', 'RIDER PLAYS'))
    print('  ' + '-' * 76)
    for name, label, _rule in lib.GROUPS:
        clip = choices.get(name) or '(unset)'
        mark = ' '
        if clip != '(unset)':
            if clip in rider:
                mark = '*'          # our own imported clip
            elif clip not in known:
                mark = '!'          # not vanilla, not imported: will crash
        print('  %-11s %-28s %5d  %s%s' % (name, label, len(groups[name]), mark, clip))
    print()
    print('  * = a clip imported in our module    ! = NOT FOUND, would crash the map')


def choose_clip(label, current, rider, known, suggested):
    """One slot. Returns a clip name, or the current value if skipped."""
    options = []
    for c in rider:
        options.append((c, 'our imported rider clip'))
    for key, c in MARKERS.items():
        options.append((c, 'obvious test marker (%s)' % key))
    if suggested and suggested not in [o[0] for o in options]:
        options.append((suggested, 'what a horse rider uses here'))

    print()
    print('  --- %s ---' % label)
    print('      currently: %s' % (current or '(unset)'))
    for i, (c, why) in enumerate(options, 1):
        print('      %2d) %-34s %s' % (i, c, why))
    print('       s) skip, keep the current value')
    print('       t) type any vanilla clip name')

    while True:
        pick = input('      choose: ').strip().lower()
        if pick in ('s', ''):
            return current
        if pick == 't':
            name = input('      clip name: ').strip()
            if not name:
                continue
            if name not in known and name not in rider:
                print('      !! %r is not a vanilla human clip and is not imported.' % name)
                if input('      use it anyway? [y/N] ').strip().lower() != 'y':
                    continue
            return name
        if pick.isdigit() and 1 <= int(pick) <= len(options):
            return options[int(pick) - 1][0]
        print('      not a valid choice')


# --------------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    groups, orphans = lib.grouped_types()
    if orphans:
        print('WARNING: %d action types matched no slot: %s' % (len(orphans), orphans))

    _body, van_count, van_rows, known = lib.vanilla_human()
    rider, mount = lib.imported_clips()
    choices = load_config()

    print('War Elephant rider animations')
    print('  vanilla as_human_warrior : %d rows (patched in place by '
          'action_sets.xslt, never copied)' % van_count)
    print('  our rider clips imported : %s' % (', '.join(rider) or 'none'))
    print('  our mount clips imported : %d' % len(mount))

    if '--list' in args:
        show(choices, groups, rider, known)
        return 0

    if '--all' in args:
        clip = args[args.index('--all') + 1]
        if clip not in rider and clip not in known:
            print()
            print('%r is neither an imported clip nor a vanilla human clip.' % clip)
            print('Naming a clip that will not load crashes the campaign map.')
            return 1
        choices = preset_all(clip)(groups, van_rows, rider)
        print()
        print('binding every slot to %r (falls stay on vanilla)' % clip)
    elif '--preset' in args:
        name = args[args.index('--preset') + 1]
        if name not in PRESETS:
            print('unknown preset %r, pick one of: %s' % (name, ', '.join(PRESETS)))
            return 1
        choices = PRESETS[name](groups, van_rows, rider)
        print('\napplying preset %r' % name)
    elif '--apply' in args:
        if not choices:
            print('\nnothing saved yet, run without --apply first')
            return 1
        print('\nreapplying saved choices')
    else:
        # interactive
        show(choices, groups, rider, known)
        print('Pick a rider clip for each slot. Enter to skip.')
        for name, label, _rule in lib.GROUPS:
            suggested = preset_vanilla({name: groups[name]}, van_rows, rider)[name]
            choices[name] = choose_clip(label, choices.get(name), rider, known, suggested)

    unset = [g for g in groups if not choices.get(g)]
    if unset:
        print('\nThese slots have no clip and their rows will be left out: %s' % unset)

    show(choices, groups, rider, known)
    if not any(a in args for a in ('--preset', '--apply', '--all')):
        if input('Write action_sets.xml with these? [y/N] ').strip().lower() != 'y':
            print('nothing written')
            return 1

    assignments = expand(choices, groups)
    note = 'Slots: ' + ', '.join('%s=%s' % (g, choices[g]) for g in sorted(choices) if choices[g])
    path, van, ours = lib.write(assignments, note)
    print('\nwrote %s' % path)
    print('  %d vanilla rows + %d elephant rider rows' % (van, ours))

    van2, ours2, problems = lib.verify()
    if problems:
        print('\nVERIFY FAILED:')
        for p in problems:
            print('   !! %s' % p)
        return 1
    print('  verified: all %d vanilla rows intact and in order, %d rows added, '
          'every clip resolvable' % (van2, ours2))
    save_config(choices)
    print('  saved choices to %s' % CONFIG)
    return 0


if __name__ == '__main__':
    sys.exit(main())
