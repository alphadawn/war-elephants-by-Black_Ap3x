#!/usr/bin/env python3
"""Shared machinery for writing our as_human_warrior.

THE FIND THIS EXISTS FOR (2026-09-05, proven in game)
-----------------------------------------------------
A mounted rider's pose comes from a rider overlay clip bound in
as_human_warrior for whatever action the MOUNT is playing. Vanilla binds
act_horse_* to rider_horse_* clips authored for a horse's back, and that
seat offset is baked into the animation where no XML field reaches it.
Six Monster fields were tried; none moved the rider.

The fix is to give the elephant its OWN action types, dispatch them from our
own monster usage set, and bind those types on the human side. Proven working:
the rider sat on an invisible throne while the elephant stood and threw both
arms up when it walked, driven entirely by our rows.

Two rules make or break it:

1. A module <action_set id="as_human_warrior"> REPLACES vanilla's rather than
   merging. Vanilla's has 4699 rows and is the root of the whole human tree, so
   we must ship it WHOLE and append ours. Copied here as raw text, never
   re-serialised, so nothing is lost.

2. Whatever clip a rider row names must be a real, loadable human clip. Naming
   a broken one crashes the campaign map party icon at
   MobilePartyVisual.AddCharacterToPartyIcon with a null read. That is what our
   own rider_elephant_* imports did.

Alliance.Wargs is NOT evidence that a small partial merges. It ships inside a
total conversion that declares its own as_human_warrior.
"""
import os
import re
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(ROOT, 'Modules', 'WarElephants', 'ModuleData')
ANIM_DIR = os.path.join(ROOT, 'Modules', 'WarElephants', 'Assets', 'animations')
NATIVE = (r"C:\Program Files (x86)\Steam\steamapps\common"
          r"\Mount & Blade II Bannerlord\Modules\Native\ModuleData")
ACTION_SETS = os.path.join(MD, 'action_sets.xml')
# The rider rows now live in an xslt that patches vanilla's as_human_warrior
# in place. Shipping our own copy of that set replaced vanilla's 4699 rows,
# which pinned every human animation to the day we copied them.
ACTION_XSLT = os.path.join(MD, 'action_sets.xslt')

BEGIN = '<!-- BEGIN GENERATED as_human_warrior : tools/rider_animations.py -->'
END = '<!-- END GENERATED as_human_warrior -->'

# One slot per thing the elephant can be doing. Ordered; first match wins.
# Keeps the choice down to 15 decisions instead of 81 rows.
GROUPS = [
    # before 'stand' and 'idle': the one clip where the elephant looks round, 13 s long
    ('alert',     'Looking round',            ('exact', ('stand_2', 'idle_2'))),
    ('stand',     'Standing still',           ('exact', ('stand_1',
                                                         'stand_for_movement_data',
                                                         'riderless_idle_1'))),
    ('idle',      'Idle fidget',              ('exact', ('idle_1',))),
    ('walk',      'Walking forward',          ('prefix', 'forward_walk')),
    ('walk_back', 'Walking backward',         ('prefix', 'backward_walk')),
    ('trot',      'Trot',                     ('prefix', 'forward_trot')),
    ('canter',    'Canter',                   ('prefix', 'forward_canter')),
    ('gallop',    'Gallop / charge',          ('prefix', 'forward_gallop')),
    # each turn has its own rider clip, frame for frame with the elephant's (2026-12-25)
    ('turn_left', 'Turning left, standing',   ('exact', ('turn_left',))),
    ('turn_right', 'Turning right, standing', ('exact', ('turn_right',))),
    ('walk_left', 'Turning left at a walk',   ('exact', ('turn_left_head', 'walk_turn_left_head'))),
    ('walk_right', 'Turning right at a walk', ('exact', ('turn_right_head', 'walk_turn_right_head'))),
    ('turn',      'Strafing',                 ('exact', ('strafe_left', 'strafe_right'))),
    # BEFORE 'look', which would take them by suffix. The body plays the CHARGE clip on all of
    # these, so the rider must play the run clip: with the walk clip the saddle rises through him
    # (27 cm, measured in Blender 2026-12-25). act_elephant_dash plays the charge clip too.
    ('run_left',  'Turning left at a run',    ('exact', (
        'trot_turn_left_head', 'canter_turn_left_head', 'gallop_turn_left_head'))),
    ('run_right', 'Turning right at a run',   ('exact', (
        'trot_turn_right_head', 'canter_turn_right_head', 'gallop_turn_right_head'))),
    ('run_look',  'Speeding up at a run', ('exact', (
        'gallop_acceleration_head', 'dash'))),
    ('look',      'Head turn while moving',   ('suffix', '_head')),
    ('jump',      'Jumping',                  ('prefix', 'jump')),
    ('fall',      'Falling and death',        ('prefix', 'fall_')),
    # the rear, the kick and the old attacks play the head ram's clips (2026-12-25): see 'ram'
    ('attack',    'Flinching from a hit',     ('exact', ('strike_back', 'strike_front',
                                                         'strike_back_while_moving',
                                                         'strike_front_while_moving'))),
    ('impact',    'Taking a hit',             ('prefix', 'hit_object')),
    ('stop',      'Quick stop',               ('exact', ('quick_stop',
                                                         'quick_stop_when_fast'))),
    ('adder',     'Walk-forward adder overlay', ('exact', ('rider_walk_forward_adder',))),
    ('kneel_down', 'Kneeling down',           ('exact', ('kneel_down',))),
    ('lying',     'Lying, after the kneel',   ('exact', ('lying',))),
    ('kneel_up',  'Standing up again',        ('exact', ('kneel_up',))),
    ('ram',       'Head ram, standing',       ('exact', ('head_ram', 'attack_stand', 'rear',
                                                         'rear_damaged', 'kick'))),
    ('ram_walk',  'Head ram, walking',        ('exact', ('head_ram_walk',))),
    ('ram_run',   'Head ram, running',        ('exact', ('head_ram_run', 'attack_running'))),
    ('throw',     'Trunk throw, standing',    ('exact', ('trunk_throw',))),
    ('throw_walk', 'Trunk throw, walking',    ('exact', ('trunk_throw_walk',))),
    ('throw_run', 'Trunk throw, running',     ('exact', ('trunk_throw_run',))),
    # not the rider: the soldier who is thrown. Same human action set, so the same file
    ('victim_held', 'Soldier held by the trunk', ('exact', ('victim_held',))),
    ('victim_held_walk', 'Soldier held, elephant walking', ('exact', ('victim_held_walk',))),
    ('victim_held_run', 'Soldier held, elephant running', ('exact', ('victim_held_run',))),
    ('victim_fly', 'Soldier flying',          ('exact', ('victim_fly',))),
]


def elephant_types():
    """Every act_elephant_* action type we define."""
    p = os.path.join(MD, 'action_types.xml')
    return re.findall(r'<action\s+name="(act_elephant_[a-z_0-9]+)"',
                      open(p, encoding='utf-8').read())


def group_of(action):
    suffix = action[len('act_elephant_'):]
    for name, _label, (kind, arg) in GROUPS:
        if kind == 'exact' and suffix in arg:
            return name
        if kind == 'prefix' and suffix.startswith(arg):
            return name
        if kind == 'suffix' and suffix.endswith(arg):
            return name
    return None


def grouped_types():
    """{group: [action types]}, plus any type that matched no group."""
    out = {name: [] for name, _l, _r in GROUPS}
    orphans = []
    for t in elephant_types():
        g = group_of(t)
        (out[g] if g else orphans).append(t)
    return out, orphans


def _native_path():
    return os.path.join(NATIVE, 'action_sets.xml')


def vanilla_human():
    """(raw body text, live row count, {type: clip}, {clip names})."""
    p = _native_path()
    raw = open(p, encoding='utf-8-sig', errors='replace').read()
    m = re.search(r'<action_set\b[^>]*?id="as_human_warrior"[^>]*>', raw, re.S)
    if not m:
        raise SystemExit('as_human_warrior not found in %s' % p)
    body = raw[m.end():raw.find('</action_set>', m.end())]

    rows, clips = {}, set()
    for s in ET.parse(p).getroot().iter('action_set'):
        if s.get('id') == 'as_human_warrior':
            for a in s.iter('action'):
                rows[a.get('type')] = a.get('animation')
                clips.add(a.get('animation'))
    return body, len(rows), rows, clips


def imported_clips():
    """Clips actually present in our module, split rider vs mount."""
    rider, mount = [], []
    if os.path.isdir(ANIM_DIR):
        for f in sorted(os.listdir(ANIM_DIR)):
            if f.endswith('_anm.tpac'):
                n = f[:-len('_anm.tpac')]
                (mount if n.startswith('war_elephant') else rider).append(n)
    return rider, mount


def write(assignments, note=''):
    """Regenerate action_sets.xslt: vanilla's as_human_warrior plus our rows.

    assignments: {action type: clip name}
    Returns (path, vanilla_rows, our_rows).
    """
    _body, vanilla_rows, _rows, _clips = vanilla_human()

    ours = ['			<action type="%s" animation="%s" />' % (t, assignments[t])
            for t in elephant_types() if t in assignments]

    doc = []
    doc.append('<?xml version="1.0" encoding="utf-8"?>')
    doc.append('<xsl:stylesheet version="1.0" '
               'xmlns:xsl="http://www.w3.org/1999/XSL/Transform">')
    doc.append('	<xsl:output omit-xml-declaration="yes" />')
    doc.append('')
    doc.append('	<!--')
    doc.append('	  DO NOT HAND EDIT. Regenerate with tools/rider_animations.py.')
    doc.append('')
    doc.append('	  Binds our %d act_elephant_* types to rider clips by patching'
               % len(ours))
    doc.append('	  vanilla as_human_warrior (%d rows) in place rather than'
               % vanilla_rows)
    doc.append('	  replacing it. A mounted rider takes his pose from the row in')
    doc.append('	  that set matching the action the MOUNT is playing.')
    doc.append('')
    doc.append("	  Declaring our own as_human_warrior REPLACES vanilla's, and that")
    doc.append('	  set is the root of the whole human tree, as_human_map included,')
    doc.append('	  which the campaign map party icon derives from. We used to copy')
    doc.append('	  all %d rows verbatim; an xslt beside a ModuleData xml patches'
               % vanilla_rows)
    doc.append('	  the MERGED document instead, so vanilla stays authoritative and')
    doc.append('	  human animation no longer needs re-copying after a game patch.')
    doc.append('')
    doc.append('	  Alliance.Wargs does the same for its warg. Ours appends inside')
    doc.append('	  the transform rather than relying on a partial merging.')
    if note:
        doc.append('')
        for l in note.splitlines():
            doc.append('	  %s' % l)
    doc.append('	-->')
    doc.append('')
    doc.append('	<xsl:template match="@*|node()">')
    doc.append('		<xsl:copy>')
    doc.append('			<xsl:apply-templates select="@*|node()" />')
    doc.append('		</xsl:copy>')
    doc.append('	</xsl:template>')
    doc.append('')
    match = 'action_set[@id="as_human_warrior"]'
    doc.append("	<xsl:template match='%s'>" % match)
    doc.append('		<xsl:copy>')
    doc.append('			<xsl:copy-of select="@*" />')
    doc.append('			<xsl:copy-of select="*" />')
    doc.extend(ours)
    doc.append('		</xsl:copy>')
    doc.append('	</xsl:template>')
    doc.append('')
    doc.append('</xsl:stylesheet>')

    open(ACTION_XSLT, 'w', encoding='utf-8').write('\n'.join(doc) + '\n')
    return ACTION_XSLT, vanilla_rows, len(ours)


def verify():
    """Apply the xslt to vanilla and prove only our rows were added."""
    from lxml import etree

    native = _native_path()
    src = etree.parse(native)
    out = etree.XSLT(etree.parse(ACTION_XSLT))(src)

    def rows_of(root, set_id):
        for s in root.iter('action_set'):
            if s.get('id') == set_id:
                return [tuple(sorted(a.attrib.items())) for a in s.iter('action')]
        return []

    van = rows_of(src.getroot(), 'as_human_warrior')
    our = rows_of(out.getroot(), 'as_human_warrior')
    problems = []
    if our[:len(van)] != van:
        problems.append('vanilla rows were NOT preserved exactly')
    extra = [dict(r) for r in our[len(van):]]
    for e in extra:
        if not e['type'].startswith('act_elephant_'):
            problems.append('non-elephant row appended: %s' % e['type'])

    # the transform must not disturb any other set
    before = {s.get('id'): len(s.findall('action'))
              for s in src.getroot().findall('action_set')}
    after = {s.get('id'): len(s.findall('action'))
             for s in out.getroot().findall('action_set')}
    if set(before) != set(after):
        problems.append('the transform added or dropped an action_set')
    for k in before:
        if k != 'as_human_warrior' and before[k] != after.get(k):
            problems.append('%s changed row count, %d to %d'
                            % (k, before[k], after.get(k)))

    # our own module xml must no longer declare the set at all
    mine = ET.parse(ACTION_SETS).getroot()
    if any(s.get('id') == 'as_human_warrior' for s in mine.iter('action_set')):
        problems.append('action_sets.xml still declares as_human_warrior, which '
                        'REPLACES vanilla and defeats the xslt')

    _b, _n, _r, known = vanilla_human()
    rider, _mount = imported_clips()
    available = known | set(rider)
    for e in extra:
        if e['animation'] not in available:
            problems.append('%s names %r, which is neither a vanilla human clip '
                            'nor imported in our module' % (e['type'], e['animation']))
    return len(van), len(extra), problems
