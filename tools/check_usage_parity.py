#!/usr/bin/env python3
"""Check our monster usage set against the vanilla one the elephant used to run on.

The elephant ran on monster_usage="horse" for weeks. Switching it to a custom set
derived from Alliance.Wargs silently DROPPED any key the warg does not use, and
ELEPHANT_RESEARCH.md is explicit that a MISSING usage-table key crashes while an
extra row is inert. This compares key-for-key against vanilla 'horse' and then
checks that everything the set dispatches is both defined as a type and bound on
the mount side.

Exit 0 = clean, 1 = problem found.

Usage:  python tools/check_usage_parity.py
"""
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(ROOT, 'Modules', 'WarElephants', 'ModuleData')
NATIVE = (r"C:\Program Files (x86)\Steam\steamapps\common"
          r"\Mount & Blade II Bannerlord\Modules\Native\ModuleData")

BASELINE = 'horse'      # what the elephant used to be
OURS = 'elephant'


def usage_set(path, wanted):
    for s in ET.parse(path).getroot().iter('monster_usage_set'):
        if s.get('id') == wanted:
            return s
    return None


def keyed_rows(s, tag):
    """Rows of one table, keyed by their non-action attributes."""
    table = s.find(tag)
    if table is None:
        return {}
    out = {}
    for e in table:
        key = tuple(sorted((k, v) for k, v in e.attrib.items()
                           if not v.startswith('act_')))
        out[key] = [v for v in e.attrib.values() if v.startswith('act_')]
    return out


def main():
    nat_path = os.path.join(NATIVE, 'monster_usage_sets.xml')
    if not os.path.exists(nat_path):
        print('PARITY: vanilla monster_usage_sets.xml not found, cannot compare')
        return 1

    base = usage_set(nat_path, BASELINE)
    ours = usage_set(os.path.join(MD, 'monster_usage_sets.xml'), OURS)
    if base is None or ours is None:
        print('PARITY: set not found (%s=%s, %s=%s)'
              % (BASELINE, base is not None, OURS, ours is not None))
        return 1

    problems = []

    # 1. top-level *_action attributes
    for k in base.attrib:
        if k != 'id' and k not in ours.attrib:
            problems.append('missing top-level attribute %s (horse: %s)'
                            % (k, base.attrib[k]))

    # 2. every table, key for key
    for table in sorted({c.tag for c in base}):
        b, o = keyed_rows(base, table), keyed_rows(ours, table)
        for key in b:
            if key not in o:
                problems.append('%s: missing key %s (horse: %s)'
                                % (table, dict(key), b[key]))

    # 3. everything dispatched must be a defined type
    defined = set()
    for f in (os.path.join(MD, 'action_types.xml'),
              os.path.join(NATIVE, 'action_types.xml')):
        if os.path.exists(f):
            defined |= {a.get('name') for a in ET.parse(f).getroot().iter('action')}

    # 4. ...and bound on the mount side
    bound = set()
    for s in ET.parse(os.path.join(MD, 'action_sets.xml')).getroot().iter('action_set'):
        if s.get('id') == 'as_elephant':
            bound = {a.get('type') for a in s.iter('action')}

    dispatched = set()
    for e in ours.iter():
        dispatched |= {v for v in e.attrib.values() if v.startswith('act_')}

    for a in sorted(dispatched):
        if a not in defined:
            problems.append('dispatches %s but no action_types.xml defines it' % a)
        # vanilla rider adders resolve on the RIDER's set, not the mount's
        elif a not in bound and not a.startswith('act_horse_') and a != 'act_run_forward_adder':
            problems.append('dispatches %s but as_elephant does not bind it' % a)

    if problems:
        print('PARITY: %d PROBLEM(S)' % len(problems))
        for p in problems:
            print('   !! %s' % p)
        return 1

    print('PARITY: OK - %d actions dispatched, all defined and bound; '
          'every vanilla %r key present' % (len(dispatched), BASELINE))
    return 0


if __name__ == '__main__':
    sys.exit(main())
