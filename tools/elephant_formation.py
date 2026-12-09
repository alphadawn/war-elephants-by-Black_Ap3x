#!/usr/bin/env python3
"""The elephants' own formation: explain it, check it, change its slot.

    python tools/elephant_formation.py              explain and check (changes nothing)
    python tools/elephant_formation.py --slot 7     move the elephants to formation 7, rebuild,
                                                    and rebuild the ER edition (game closed)
    python tools/elephant_formation.py --slot 7 --no-build    only edit the code

The work is done in the game by src/WarElephants/ElephantFormationBehavior.cs;
this script cannot place anyone itself. It reads that code, the module's items and
troops, and the other installed mods, and says whether everything is in place.
Full story: ELEPHANT_HANDOFF.md, "War elephants as their own formation".
"""
import argparse
import glob
import hashlib
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.join(ROOT, 'Modules', 'WarElephants')
SOURCE = os.path.join(ROOT, 'src', 'WarElephants', 'ElephantFormationBehavior.cs')
DLL = os.path.join(MODULE, 'bin', 'Win64_Shipping_Client', 'WarElephants.dll')
OVERLAY = os.path.join(ROOT, 'variants', 'ER_war-elephants', 'ModuleData')
GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord"
ER_DLL = os.path.join(GAME, 'Modules', 'ER_war-elephants', 'bin', 'Win64_Shipping_Client', 'WarElephants.dll')
OUR_MODULES = {'WarElephants', 'ER_war-elephants', 'elephant'}

# slot number shown in the game -> FormationClass name in the code
SLOTS = {1: 'Infantry', 2: 'Ranged', 3: 'Cavalry', 4: 'HorseArcher',
         5: 'Skirmisher', 6: 'HeavyInfantry', 7: 'LightCavalry', 8: 'HeavyCavalry'}
CLASS_RE = re.compile(r'(public const FormationClass ElephantClass = FormationClass\.)(\w+)(;)')
MONSTER_RE = re.compile(r'internal const string ElephantMonsterId = "([^"]+)";')

EXPLAIN = """HOW IT WORKS
The game has 8 formation slots, each with a class (FormationClass):
  1 Infantry  2 Ranged  3 Cavalry  4 HorseArcher  5 Skirmisher  6 HeavyInfantry  7 LightCavalry  8 HeavyCavalry
Only 1-4 are real troop types (icons, AI, the order bar); 5-8 exist as slots. A soldier
spawns in the slot of his troop class. Nothing in vanilla or Eagle Rising uses 6-8;
RBM's AI uses Skirmisher (5).

Three things in ElephantFormationBehavior.cs put an elephant rider in the elephant slot:
  1. At spawn: the game's own hook Mission.GetAgentTroopClass_Override answers the slot's
     class for any troop whose horse slot holds a mount of the elephant monster. It is
     subscribed in OnCreated, because a mod's behaviour never gets OnBehaviorInitialize.
     Siege, naval and sally-out attackers dismount, as in the game's own method.
  2. Spawn fallback: OnAgentBuild moves anyone actually riding one who landed elsewhere
     (never the player).
  3. The setup screen before a battle (order of battle) sorts troops by type, and a rider
     counts as cavalry: while deploying, every 15 ticks and when deployment ends, the
     player's riders are moved back. (Patching Team.RearrangeFormationsAccordingToFilter
     instead crashed every battle.)
The order card icon, the battlefield marker, the setup-screen icon and the shout recognise the
formation as the elephant slot with at least half its men on elephants.

A troop's default_group in XML is not used: the code decides at spawn, so anyone given an
elephant (heroes, companions) goes there. default_group="HeavyCavalry" on a troop would do the
same for that troop alone, and nothing for heroes."""


def read(path):
    """Text of a file in UTF-8 or, as some mods save their XML, UTF-16."""
    raw = open(path, 'rb').read()
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return raw.decode('utf-16', errors='replace')
    return raw.decode('utf-8-sig', errors='replace')


def xml_files(folder):
    for path in glob.glob(os.path.join(folder, '**', '*.xml'), recursive=True):
        if '.bak' in path or 'disabled' in path:
            continue
        try:
            yield path, ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            continue


def sha(path):
    return hashlib.sha1(open(path, 'rb').read()).hexdigest() if os.path.isfile(path) else None


def check(slot_class, monster):
    ok = True
    slot = next((n for n, c in SLOTS.items() if c == slot_class), None)
    print('CHECK')
    print('  code     elephant slot = formation %s (%s), mount = monster "%s"' % (slot, slot_class, monster))

    # the DLL against the source
    newest = max(os.path.getmtime(p) for p in glob.glob(os.path.join(ROOT, 'src', 'WarElephants', '*.cs')))
    if not os.path.isfile(DLL):
        print('  FAIL     no WarElephants.dll: run build_patch.ps1 (game closed)')
        ok = False
    elif os.path.getmtime(DLL) < newest:
        print('  FAIL     WarElephants.dll is older than the source: run build_patch.ps1 (game closed)')
        ok = False
    else:
        print('  ok       WarElephants.dll is newer than the source')
    if sha(ER_DLL) is None:
        print('  note     no ER edition installed')
    elif sha(ER_DLL) != sha(DLL):
        print('  warn     the ER edition\'s DLL differs from the base: run tools/make_er_variant.py')
    else:
        print('  ok       the ER edition has the same DLL')

    # the mounts of that monster
    items = []
    for path, root in xml_files(os.path.join(MODULE, 'ModuleData')):
        for item in root.iter('Item'):
            for horse in item.iter('Horse'):
                if horse.get('monster') == 'Monster.' + monster:
                    items.append(item.get('id'))
    if items:
        print('  ok       mounts with that monster: %s' % ', '.join(items))
    else:
        print('  FAIL     no item in ModuleData uses Monster.%s: nobody can ride into the slot' % monster)
        ok = False

    # the troops that ride them
    riders = []
    for folder, label in ((os.path.join(MODULE, 'ModuleData'), 'base'), (OVERLAY, 'ER overlay')):
        for path, root in xml_files(folder):
            for troop in root.iter('NPCCharacter'):
                mounts = {e.get('id', '').replace('Item.', '') for e in troop.iter('equipment')
                          if e.get('slot') == 'Horse'}
                if mounts & set(items):
                    riders.append((troop.get('id'), troop.get('default_group'), label, os.path.basename(path)))
    if riders:
        for tid, group, label, fname in riders:
            print('  ok       rider %-26s default_group %-12s (%s, %s) -> formation %s at spawn'
                  % (tid, group, label, fname, slot))
    else:
        print('  note     no troop in our XML rides one; heroes given an elephant still go to formation %s' % slot)

    # who else uses that slot's class
    users = {}
    modules = os.path.join(GAME, 'Modules')
    for mod in sorted(os.listdir(modules)) if os.path.isdir(modules) else []:
        if mod in OUR_MODULES:
            continue
        data = os.path.join(modules, mod, 'ModuleData')
        if not os.path.isdir(data):
            continue
        count = 0
        for path in glob.glob(os.path.join(data, '**', '*.xml'), recursive=True):
            try:
                count += len(re.findall(r'default_group="%s"' % slot_class, read(path), re.I))
            except OSError:
                pass
        if count:
            users[mod] = count
    if users:
        for mod, count in users.items():
            print('  warn     %s: %d troop(s) with default_group="%s" share formation %s' % (mod, count, slot_class, slot))
    else:
        print('  ok       no other installed mod\'s troops use %s (formation %s)' % (slot_class, slot))
    if slot is not None and slot <= 4:
        print('  warn     formation %s is a real troop type: the elephants share it with that type\'s soldiers' % slot)
    if slot == 5:
        print('  warn     RBM\'s AI uses Skirmisher (formation 5)')
    return ok


def set_slot(src_text, new_slot, build):
    new_class = SLOTS[new_slot]
    old = CLASS_RE.search(src_text).group(2)
    if old == new_class:
        print('The elephant slot is already formation %d (%s).' % (new_slot, new_class))
        return
    with open(SOURCE, 'w', encoding='utf-8') as fh:
        fh.write(CLASS_RE.sub(r'\g<1>%s\g<3>' % new_class, src_text, count=1))
    print('edited   %s: ElephantClass %s -> %s (formation %d)' % (os.path.relpath(SOURCE, ROOT), old, new_class, new_slot))
    print('note     the log messages still say "formation 8"; the behaviour follows the new slot')
    if not build:
        print('Next: build_patch.ps1 (game closed), then tools/make_er_variant.py.')
        return
    r = subprocess.run(['powershell', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(ROOT, 'build_patch.ps1')])
    if r.returncode != 0:
        sys.exit('FAIL  the build failed (is the game still open? the DLL is locked while it runs)')
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'make_er_variant.py')])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--slot', type=int, choices=sorted(SLOTS), help='move the elephants to this formation (1-8)')
    ap.add_argument('--no-build', action='store_true', help='with --slot: edit the code only')
    ap.add_argument('--quiet', action='store_true', help='skip the explanation')
    a = ap.parse_args()

    src_text = read(SOURCE)
    cls = CLASS_RE.search(src_text)
    mon = MONSTER_RE.search(src_text)
    if not cls or not mon:
        sys.exit('FAIL  ElephantClass / ElephantMonsterId not found in %s (renamed?)' % SOURCE)
    if a.slot:
        set_slot(src_text, a.slot, not a.no_build)
        src_text = read(SOURCE)
        cls = CLASS_RE.search(src_text)
    if not a.quiet and not a.slot:
        print(EXPLAIN)
        print()
    sys.exit(0 if check(cls.group(2), mon.group(1)) else 1)


if __name__ == '__main__':
    main()
