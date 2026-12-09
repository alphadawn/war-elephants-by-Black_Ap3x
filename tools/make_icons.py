#!/usr/bin/env python3
"""Make the formation icons from one picture.

The mod shows three icons for the elephant formation. ElephantFormationUi loads
them at runtime from Modules/WarElephants/GUI/WarElephantIcons/, so there is no
sprite sheet and no Modding Kit step (ELEPHANT_HANDOFF.md, "War elephants as
their own formation"):

  <prefix>_order_icon.png   164x158  the formation's order card in battle (2x the game's 82x79)
  <prefix>_marker_icon.png   90x90   the marker over the formation in battle (2x 45x45)
  <prefix>_oob_icon.png     300x120  the order-of-battle setup screen (2x 150x60)

What the picture must be: a WHITE shape on a TRANSPARENT background, flat, with no
shading and no outline. The game tints its icons (the order card cream, #fcf5ea).
It is shown as small as about 29x28 pixels, so keep it bold and simple. Any size
will do (the elephant's was 1254x1254).

    python tools/make_icons.py art/War_elephant_icon.png
    python tools/make_icons.py art/camel.png --prefix war_camel --preview
    python tools/make_icons.py art/icon_on_black.png --remove-background

The picture is made white (keeping its transparency) unless --keep-colors is
given. The near-invisible halo some generators leave (alpha under 8) is removed,
and the shape is cropped and centred on each canvas.

The code loads the war_elephant_* names. Icons with another prefix are made but
not shown until the code names them. Afterwards, restart the game (the icons are
loaded once) and run tools/make_er_variant.py for the ER edition.
"""
import argparse
import os
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit('FAIL  Pillow is needed: python -m pip install pillow')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, 'Modules', 'WarElephants', 'GUI', 'WarElephantIcons')
PREVIEW_DIR = os.path.join(ROOT, 'art', 'icon_previews')
CODE_PREFIX = 'war_elephant'

# suffix, width, height, padding, what it is
ICONS = [
    ('order_icon', 164, 158, 10, 'order card in battle (game 82x79)'),
    ('marker_icon', 90, 90, 8, 'marker over the formation (game 45x45)'),
    ('oob_icon', 300, 120, 8, 'order-of-battle setup screen (game 150x60)'),
]


def remove_background(im, tolerance):
    """Clear every pixel close to the average corner colour."""
    px = im.load()
    w, h = im.size
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
    cleared = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if abs(r - bg[0]) <= tolerance and abs(g - bg[1]) <= tolerance and abs(b - bg[2]) <= tolerance:
                px[x, y] = (r, g, b, 0)
                cleared += 1
    print('removed  background colour %s: %.0f%% of the picture' % (bg, 100.0 * cleared / (w * h)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', help='the picture (PNG with transparency, ideally)')
    ap.add_argument('--prefix', default=CODE_PREFIX, help='file name prefix (default war_elephant, the one the code loads)')
    ap.add_argument('--out', default=DEFAULT_OUT, help='output folder (default the module\'s GUI/WarElephantIcons)')
    ap.add_argument('--remove-background', action='store_true', help='make the corner colour transparent')
    ap.add_argument('--tolerance', type=int, default=40, help='colour tolerance for --remove-background (default 40)')
    ap.add_argument('--keep-colors', action='store_true', help='keep the picture\'s colours instead of making it white')
    ap.add_argument('--preview', action='store_true',
                    help='also write art/icon_previews/<prefix>_preview.png on a dark background')
    a = ap.parse_args()

    if not os.path.isfile(a.source):
        sys.exit('FAIL  not found: %s' % a.source)
    im = Image.open(a.source).convert('RGBA')
    print('source   %s: %dx%d' % (a.source, im.width, im.height))
    if a.remove_background:
        remove_background(im, a.tolerance)

    alpha = im.getchannel('A')
    hist = alpha.histogram()
    opaque = sum(hist[250:]) / float(im.width * im.height)
    if opaque > 0.9:
        print('warn     %.0f%% of the picture is opaque: it has no transparent background, so the icon '
              'will be a filled box. Use --remove-background, or give a picture with transparency.' % (100 * opaque))

    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, al = px[x, y]
            al = 0 if al < 8 else al
            px[x, y] = (r, g, b, al) if a.keep_colors else (255, 255, 255, al)
    box = im.getchannel('A').getbbox()
    if box is None:
        sys.exit('FAIL  the picture is fully transparent')
    shape = im.crop(box)
    print('shape    %dx%d after cropping%s' % (shape.width, shape.height, '' if a.keep_colors else ', made white'))

    os.makedirs(a.out, exist_ok=True)
    made = []
    for suffix, w, h, pad, what in ICONS:
        s = min((w - 2 * pad) / float(shape.width), (h - 2 * pad) / float(shape.height))
        fitted = shape.resize((max(1, round(shape.width * s)), max(1, round(shape.height * s))), Image.LANCZOS)
        canvas = Image.new('RGBA', (w, h), (255, 255, 255, 0))
        canvas.alpha_composite(fitted, ((w - fitted.width) // 2, (h - fitted.height) // 2))
        path = os.path.join(a.out, '%s_%s.png' % (a.prefix, suffix))
        canvas.save(path)
        made.append((canvas, what))
        print('written  %s  %dx%d  (%s)' % (path, w, h, what))

    if a.preview:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        gap = 20
        width = sum(c.width for c, _ in made) + gap * (len(made) + 1)
        height = max(c.height for c, _ in made) + 2 * gap
        sheet = Image.new('RGBA', (width, height), (43, 43, 43, 255))
        x = gap
        for canvas, _ in made:
            tinted = canvas.copy()
            if not a.keep_colors:           # the order card's cream tint
                tinted = Image.merge('RGBA', (tinted.getchannel('R').point(lambda v: v * 252 // 255),
                                              tinted.getchannel('G').point(lambda v: v * 245 // 255),
                                              tinted.getchannel('B').point(lambda v: v * 234 // 255),
                                              tinted.getchannel('A')))
            sheet.alpha_composite(tinted, (x, (height - canvas.height) // 2))
            x += canvas.width + gap
        path = os.path.join(PREVIEW_DIR, '%s_preview.png' % a.prefix)
        sheet.save(path)
        print('preview  %s' % path)

    if a.prefix != CODE_PREFIX:
        print('note     the code loads %s_*; these %s_* icons are not shown until ElephantFormationUi names them'
              % (CODE_PREFIX, a.prefix))
    print('Restart the game to see them, and run tools/make_er_variant.py for the ER edition.')


if __name__ == '__main__':
    main()
