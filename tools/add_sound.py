#!/usr/bin/env python3
"""Add a sound to War Elephants: convert it, level it, declare it.

Does what was done by hand for the elephant's trumpet, footsteps and the "War
elephants!" shout (ELEPHANT_HANDOFF.md, "Elephant sounds" and "War elephants as
their own formation"):

  1. ffmpeg: silence trimmed at BOTH ENDS only (the pauses inside a word are kept;
     the first shout conversion cut at the first pause and lost half of each
     word), levelled to an RMS target, limited at 0.595 (-4.5 dBFS, because
     Vorbis encoding overshoots by about 3 dB), mono 48 kHz Vorbis, written to
     Modules/WarElephants/ModuleSounds/<name>.ogg
  2. Modules/WarElephants/ModuleData/module_sounds.xml: the <module_sound> entry
     is added, or replaced if one of that name exists. It is a text edit, so the
     file's comments stay.
  3. Checks: the category is one the game knows, module_sounds.xml is registered
     in project.mbproj, and the new file reads back with its levels.

    python tools/add_sound.py sounds/roar.mp3 war_elephant_roar
    python tools/add_sound.py sounds/call.mp3 my_call --category ui --2d
    python tools/add_sound.py sounds/shout.mp3 my_shout --both
          (--both: a 3D <name> AND a 2D ui <name>_2d, the same file)
    python tools/add_sound.py sounds/steps.ogg my_steps --no-trim --gain 8 --category mission_horse_walk
          (a loop: keep its ends, a fixed gain instead of a level target)
    python tools/add_sound.py ... --dry-run      convert and report, change nothing

What we learnt about the categories (2026-09-13):
  - every mission_* category fades away in the order menu's slow motion
  - a ui (2D) sound played as a sound in the battle scene is not heard on the
    order-of-battle setup screen before a battle; a 3D one is
  - SoundEvent.PlaySound2D returns false for module sounds
  - a sound with no valid category never plays

A module sound only plays from C#: SoundEvent.GetEventIdFromString(name), then
SoundEvent.CreateEvent(id, Mission.Scene), SetPosition, Play, and Release once it
has ended (Release stops a sound still playing). It cannot go on an animation
clip (a clip's sound code must be an event:/ path).

Afterwards: restart the game (module_sounds.xml is read at startup), and run
tools/make_er_variant.py for the ER edition.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODULE = os.path.join(ROOT, 'Modules', 'WarElephants')

# docs.bannerlordmodding.lt/modding/sound, with its notes
CATEGORIES = {
    'mission_ambient_bed': 'persistent: general scene ambient',
    'mission_ambient_3d_big': 'persistent: loud ambient (a barn fire)',
    'mission_ambient_3d_medium': 'persistent: common ambient (a fireplace)',
    'mission_ambient_3d_small': 'persistent: quiet ambient (a torch)',
    'mission_material_impact': 'max 4 s: weapon clashes',
    'mission_combat_trivial': 'max 2 s: damage foley like armour',
    'mission_combat': 'max 8 s: damage, bow release',
    'mission_foley': 'max 4 s: motion fillers',
    'mission_voice_shout': 'max 8 s: war cries, shouted orders, whinnies (the trumpet, the shout 3D)',
    'mission_voice': 'max 4 s: grunts, exertions',
    'mission_voice_trivial': 'max 4 s: small exertions',
    'mission_siege_loud': 'max 8 s: explosions, destruction',
    'mission_footstep': 'max 1 s: human footsteps',
    'mission_footstep_run': 'max 1 s: human running',
    'mission_horse_gallop': 'max 2 s: loud mount gallop (the elephant run loop)',
    'mission_horse_walk': 'max 1 s: quiet mount footsteps (the elephant walk loop)',
    'ui': 'max 4 s: all UI sounds, not slowed (the shout 2D)',
    'alert': 'max 10 s: pseudo-3D in-mission alerts',
    'campaign_node': 'persistent: campaign map point sound',
    'campaign_bed': 'persistent: campaign ambient bed',
}

LIMIT = 0.595            # -4.5 dBFS
TRIM = ('silenceremove=start_periods=1:start_threshold={t}dB,areverse,'
        'silenceremove=start_periods=1:start_threshold={t}dB,areverse')


def fail(msg):
    print('FAIL  ' + msg)
    sys.exit(1)


def need(tool):
    if shutil.which(tool) is None:
        fail('%s not found on PATH' % tool)


def duration(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'csv=p=0', path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def levels(path, af=None):
    """(peak dB, RMS dB) of the file, after the filter chain af if given."""
    chain = (af + ',' if af else '') + 'astats=metadata=0'
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', chain, '-f', 'null', '-'],
                       capture_output=True, text=True)
    peak = rms = None
    for line in r.stderr.splitlines():          # the last ones are the "Overall" block
        if 'Peak level dB' in line:
            peak = float(line.split()[-1])
        elif 'RMS level dB' in line:
            rms = float(line.split()[-1])
    if peak is None or rms is None:
        fail('ffmpeg could not read %s:\n%s' % (path, r.stderr[-800:]))
    return peak, rms


def entry(name, is_2d, category, path, pitch):
    text = ('    <module_sound name="%s" is_2d="%s" sound_category="%s"\n'
            '                  path="%s"' % (name, 'true' if is_2d else 'false', category, path))
    if pitch:
        text += ' min_pitch_multiplier="%s" max_pitch_multiplier="%s"' % pitch
    return text + ' />'


def upsert(xml_text, name, new_entry, newline):
    """Replace the entry called name, or add it before </module_sounds>. Returns (text, action)."""
    new_entry = new_entry.replace('\n', newline)
    pattern = re.compile(r'[ \t]*<module_sound\s+name="%s"[^>]*/>' % re.escape(name))
    if pattern.search(xml_text):
        return pattern.sub(lambda m: new_entry, xml_text, count=1), 'replaced'
    close = xml_text.rfind('</module_sounds>')
    if close < 0:
        fail('module_sounds.xml has no </module_sounds>')
    line_start = xml_text.rfind('\n', 0, close) + 1
    return xml_text[:line_start] + new_entry + newline + xml_text[line_start:], 'added'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog='Categories:\n' + '\n'.join('  %-26s %s' % kv for kv in CATEGORIES.items()))
    ap.add_argument('source', help='the recording (mp3, wav, ogg, flac ...)')
    ap.add_argument('name', help='the sound\'s name in the game, letters/digits/_ (also the .ogg name)')
    ap.add_argument('--category', default='mission_voice_shout', help='sound_category (default mission_voice_shout)')
    ap.add_argument('--2d', dest='is_2d', action='store_true', help='is_2d="true": the same volume everywhere')
    ap.add_argument('--both', action='store_true',
                    help='declare it twice: 3D <name> in --category, and 2D ui <name>_2d')
    ap.add_argument('--level', type=float, default=-14.0, help='RMS target in dB after trimming (default -14)')
    ap.add_argument('--gain', type=float, help='a fixed gain in dB instead of --level (loops)')
    ap.add_argument('--no-trim', action='store_true', help='keep the silence at the ends (loops)')
    ap.add_argument('--threshold', type=float, default=-45.0, help='silence threshold for trimming, dB (default -45)')
    ap.add_argument('--pitch', nargs=2, metavar=('MIN', 'MAX'), help='random pitch range, e.g. 0.95 1.05')
    ap.add_argument('--module', default=DEFAULT_MODULE, help='module folder (default Modules/WarElephants)')
    ap.add_argument('--dry-run', action='store_true', help='convert to a temp file and report; change nothing')
    a = ap.parse_args()

    need('ffmpeg')
    need('ffprobe')
    if not re.match(r'^[A-Za-z0-9_]+$', a.name):
        fail('name must be letters, digits and _ only: %r' % a.name)
    if a.category not in CATEGORIES:
        fail('unknown category %r; the game knows: %s' % (a.category, ', '.join(CATEGORIES)))
    if a.both and a.is_2d:
        fail('--both already makes the 2D copy; leave out --2d')
    if not os.path.isfile(a.source):
        fail('source not found: %s' % a.source)
    sounds_dir = os.path.join(a.module, 'ModuleSounds')
    xml_path = os.path.join(a.module, 'ModuleData', 'module_sounds.xml')
    proj_path = os.path.join(a.module, 'ModuleData', 'project.mbproj')
    if not os.path.isfile(xml_path):
        fail('no module_sounds.xml at %s' % xml_path)

    # ---- 1. convert -------------------------------------------------------
    trim = '' if a.no_trim else TRIM.format(t=a.threshold)
    src_dur = duration(a.source)
    src_peak, src_rms = levels(a.source, trim or None)
    gain = a.gain if a.gain is not None else round(a.level - src_rms, 2)
    chain = ','.join(p for p in (trim, 'volume=%sdB' % gain, 'alimiter=limit=%s:level=0' % LIMIT,
                                 'apad=pad_dur=0.05') if p)
    out_name = a.name + '.ogg'
    target = os.path.join(tempfile.gettempdir(), out_name) if a.dry_run else os.path.join(sounds_dir, out_name)
    if not a.dry_run:
        os.makedirs(sounds_dir, exist_ok=True)
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', a.source, '-af', chain,
                    '-ac', '1', '-ar', '48000', '-c:a', 'libvorbis', '-q:a', '6', target], check=True)
    out_dur = duration(target)
    out_peak, out_rms = levels(target)
    print('source   %s: %.2f s, %s, RMS %.1f dB' % (a.source, src_dur or 0,
                                                     'trimmed' if trim else 'not trimmed', src_rms))
    print('gain     %+.2f dB%s' % (gain, '' if a.gain is not None else ' (to RMS %.1f dB)' % a.level))
    print('written  %s: %.2f s, peak %.1f dB, RMS %.1f dB' % (target, out_dur or 0, out_peak, out_rms))
    if out_peak > -3.0:
        print('warn     peak above -3 dB: may clip in the game')
    if out_dur and src_dur and out_dur < src_dur * 0.5 and trim:
        print('warn     the trimmed sound is under half the source: check it (try --threshold -55 or --no-trim)')

    # ---- 2. declare -------------------------------------------------------
    pitch = tuple(a.pitch) if a.pitch else None
    entries = [(a.name, a.is_2d, a.category)]
    if a.both:
        entries.append((a.name + '_2d', True, 'ui'))
    # byte for byte as it was, apart from the entries: its BOM and line endings are kept
    raw = open(xml_path, 'rb').read()
    bom = raw.startswith(b'\xef\xbb\xbf')
    text = raw.decode('utf-8-sig')
    newline = '\r\n' if '\r\n' in text else '\n'
    for name, is_2d, category in entries:
        text, action = upsert(text, name, entry(name, is_2d, category, out_name, pitch), newline)
        print('%-8s <module_sound name="%s" is_2d="%s" sound_category="%s" path="%s">'
              % (action, name, 'true' if is_2d else 'false', category, out_name))
    try:
        ET.fromstring(text.encode('utf-8'))
    except ET.ParseError as ex:
        fail('the edited module_sounds.xml does not parse (%s); nothing written' % ex)
    if a.dry_run:
        print('dry run: module_sounds.xml and ModuleSounds not changed')
    else:
        with open(xml_path, 'wb') as fh:
            fh.write((b'\xef\xbb\xbf' if bom else b'') + text.encode('utf-8'))

    # ---- 3. checks --------------------------------------------------------
    proj = open(proj_path, encoding='utf-8-sig').read() if os.path.isfile(proj_path) else ''
    if 'type="module_sound"' not in proj:
        print('FAIL  project.mbproj does not register module_sounds.xml: add\n'
              '      <file id="soln_module_sound" name="ModuleData/module_sounds.xml" type="module_sound" />')
        sys.exit(1)
    print('ok       module_sounds.xml is registered in project.mbproj')
    print()
    print('To play it from C# (see ElephantCombatBehavior.Sounds.cs, ElephantVoice):')
    print('    int id = SoundEvent.GetEventIdFromString("%s");' % a.name)
    print('    SoundEvent s = SoundEvent.CreateEvent(id, Mission.Scene);')
    print('    s.SetPosition(position); s.Play();          // Release() it once it has ended')
    print('Then restart the game, and run tools/make_er_variant.py for the ER edition.')


if __name__ == '__main__':
    main()
