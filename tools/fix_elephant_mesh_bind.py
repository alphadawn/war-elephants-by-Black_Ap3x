"""Check, and if needed repair, the elephant mesh being drawn below its skeleton.

    python tools/fix_elephant_mesh_bind.py            check; repair if it is wrong
    python tools/fix_elephant_mesh_bind.py --check    report only, never touches Blender
    python tools/fix_elephant_mesh_bind.py --force    re-export even if the check passes

WHAT GOES WRONG
---------------
In the Modding Kit the elephant's body sits well below its own bones, and in game
the feet sink into the floor and every animation looks janky.

A skinned FBX stores the skeleton twice: the pose the bones are in (which the Kit
compiles into the skeleton's rest), and the pose the mesh was attached to them in
(the skin bind). The game skins the mesh against the rest. If the two differ, the
mesh is drawn in its old bind pose underneath a skeleton standing in another.

Ours differed by 1.2 m. The bones were exported standing (feet 0, pelvis 3.008)
because the rig was posed at idle; the mesh was still bound in Blender's rest
pose for this rig, which is odd -- one front foot 1.207 m under the floor, pelvis
2.41 -- because RigRoot_02 carries an unkeyed 90 degree base rotation. The mesh
export was done by hand, so nothing caught it until the user saw it in the Kit.

WHAT THIS DOES
--------------
  1. tools/elephant_bind_check.py compares the mesh FBX's bind with the COMPILED
     skeleton the game has, for the four feet and the pelvis (2 cm tolerance).
  2. If the export is wrong, it dumps the compiled skeleton and sends
     tools/elephant_rebind_mesh.py into the LIVE Blender through the MCP bridge.
     That works on copies of the rig and mesh: it finds the idle frame that
     reproduces the compiled skeleton to the millimetre, bakes the mesh into it,
     makes that pose the rest, re-binds, exports, and only replaces the FBX if
     every bone comes out identical to the old file -- so the clips already
     imported stay valid -- and the bind now matches. The old FBX is backed up.
  3. Checks the result, and tells you what to do in the Kit.

It never starts Blender headless. Open the file and the MCP server yourself.

AFTERWARDS, IN THE KIT
----------------------
Re-import art/bannerlord_export_reworked/war_elephant/mesh/war_elephant_body.fbx
(unit m, Convert to Z-up ON, Import meshes ON, Import skeletons ON, animations
off), save, then run the skeleton transplant: a mesh import resets the skeleton's
Usage to 'other' and the elephant goes invisible. preflight check 7 says so.
"""
import argparse
import json
import os
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import elephant_bind_check as check_mod                        # noqa: E402

BLEND = os.path.join(ROOT, 'art', 'elephant_glb', 'war_elephant_RIDER_CANON.blend')
REBIND = os.path.join(HERE, 'elephant_rebind_mesh.py')


def blender(code, port, timeout=900):
    """Run code in the live Blender through the MCP bridge; return its result dict."""
    payload = json.dumps({"type": "execute", "strict_json": True, "code": code}) + "\0"
    s = socket.socket()
    s.settimeout(timeout)
    s.connect(("127.0.0.1", port))
    s.sendall(payload.encode("utf-8"))
    buf = b""
    while True:
        chunk = s.recv(65536)
        if not chunk:
            break
        buf += chunk
        if buf.endswith(b"\0"):
            break
    s.close()
    reply = json.loads(buf.rstrip(b"\0").decode("utf-8", errors="replace"))
    if reply.get("status") != "ok":
        raise RuntimeError(reply.get("message", reply))
    return reply.get("result", {})


def report(label, path, compiled):
    if not os.path.exists(path):
        print('  --    %s: not found' % label)
        return None
    ok, worst, off, offsets = check_mod.check(path, compiled)
    if ok is None:
        print('  ??    %s: no skinned feet or pelvis to compare' % label)
    elif ok:
        print('  ok    %s: bound in the rest pose (worst %.3f m)'
              % (label, max(abs(v) for v in offsets.values())))
    else:
        print('  FAIL  %s: %s bound %+.3f m from where the skeleton rests it'
              % (label, worst, off))
    return ok


def main():
    ap = argparse.ArgumentParser(
        description='Check, and repair, the elephant mesh being bound in a different '
                    'pose from its skeleton.')
    ap.add_argument('--check', action='store_true', help='report only')
    ap.add_argument('--force', action='store_true', help='re-export even if it passes')
    ap.add_argument('--port', type=int, default=9877, help='Blender MCP bridge port')
    a = ap.parse_args()

    if not os.path.exists(check_mod.GEO):
        sys.exit('No compiled elephant in the module yet (%s). Import the mesh in the '
                 'Kit first: this checks against the skeleton the game actually has.'
                 % os.path.relpath(check_mod.GEO, ROOT))
    compiled = check_mod.compiled_heights()
    print('Is the elephant mesh bound in the pose its skeleton rests in?')
    imported_ok = report('imported by the Kit', check_mod.IMPORTED, compiled)
    exported_ok = report('exported for import', check_mod.EXPORTED, compiled)

    if a.check or (exported_ok and not a.force):
        print()
        if exported_ok and imported_ok is False:
            print('The export is right; the Kit still has the old one. Re-import the mesh '
                  '(see "AFTERWARDS" in this file), save, then run the transplant.')
        elif exported_ok:
            print('Nothing to do.')
        else:
            print('Run without --check to repair it (needs Blender open, see below).')
        return 0 if (exported_ok and imported_ok is not False) else 1

    # ---- repair, in the live Blender only
    print('\nRepairing through the live Blender on port %d.' % a.port)
    import elephant_dump_compiled_skeleton as dump
    dump.main()
    try:
        state = blender("import bpy\nresult = {'file': bpy.data.filepath, "
                        "'rig': '__CLEAN60_Rig' in bpy.data.objects}", a.port, 30)
    except (ConnectionRefusedError, socket.timeout, OSError):
        sys.exit('\nBlender is not reachable on port %d. Open\n  %s\nand start the MCP '
                 'server, then run this again. (This tool never runs Blender headless.)'
                 % (a.port, BLEND))
    if os.path.normcase(os.path.abspath(state.get('file', ''))) != os.path.normcase(BLEND) \
            or not state.get('rig'):
        sys.exit('\nBlender has %r open, not the elephant file. Open\n  %s\nand run this '
                 'again.' % (state.get('file') or 'an unsaved file', BLEND))

    try:
        res = blender(open(REBIND, encoding='utf-8').read(), a.port)
    except RuntimeError as exc:
        sys.exit('\nThe rebind stopped before writing anything:\n%s' % str(exc)[-1500:])
    for k in ('pose_frame', 'engine_from_blender', 'pose_match_error_m',
              'helpers_snapped_to_compiled_m', 'mesh_lowest_point_z',
              'bone_lcl_change_vs_old', 'bind_heights_m', 'backup', 'wrote'):
        if k in res:
            print('  %-30s %s' % (k, res[k]))

    print('\nAfter the repair:')
    if not report('exported for import', check_mod.EXPORTED, compiled):
        sys.exit('The export still does not match. Do not import it.')
    print('\nNow, in the Modding Kit: re-import\n  %s\nwith unit m, Convert to Z-up ON, '
          'Import meshes ON, Import skeletons ON, animations off. Save, then run\n'
          '  python tools/elephant_skeleton_transplant.py %s\nand python tools/preflight.py.'
          % (os.path.relpath(check_mod.EXPORTED, ROOT), os.path.relpath(check_mod.GEO, ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
