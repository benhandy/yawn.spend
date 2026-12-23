"""Render the silent Aster film from film_capture.sh output, never a live session."""
import io
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from textwrap import wrap
from xml.etree import ElementTree

from fontTools.ttLib import TTFont
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1])
variant = sys.argv[2]
mobile = variant == 'mobile'
assert variant in ('mobile', 'desktop')
out = source.parent
scene = json.loads((source / variant / 'scene.json').read_text())
brief = (source / 'brief.txt').read_text()
assert all(term in brief for term in ('522.00', '602.00', '+80.00', 'source rows 3, 6'))
W, H, VIEW = (780, 1152, 912) if mobile else (1600, 1000, 840)
PAPER, INK = '#f7f6f2', '#161616'
FPS = 25
DURATION = 58

# In seconds. Captions are part of the picture so they survive offline playback.
titles = [
    (0, '01   /   Import', 'Start with one AI bill.'),
    (3, '01   /   Import', 'Preview the daily charges.'),
    (7, '02   /   Check', 'The rows match the printed total.'),
    (11, '02   /   Check', 'Check the accounts before saving.'),
    (15, '03   /   Review', 'Five days in January cost $522.'),
    (19, '04   /   Compare', 'Compare another five days.'),
    (22, '04   /   Compare', 'Same accounts and filters. Now $602.'),
    (26, '04   /   Compare', 'The bill rose by $80. Where?'),
    (30, '05   /   Providers', 'South alone rose by $100.'),
    (34, '05   /   Providers', 'North and Harbor fell by $20 together.'),
    (38, '06   /   Evidence', 'On the first Tuesday, South billed $100.'),
    (42, '06   /   Evidence', 'Next Tuesday, $189.75. Up $89.75.'),
    (46, '07   /   Follow up', 'What changed? Check usage and rates.'),
    (50, '07   /   Follow up', 'Download a brief that cites the rows.'),
    (54, '08   /   Next review', 'Come back next month.'),
]

# Camera centre and width in CSS pixels, mobile vertical centre, pointer targets.
shots = [
    (0, 'empty', 640, 328, 1280, 372, 'choose'),
    (2.7, 'selected', 948, 444, 1010, 1264, 'file submit'),
    (6.8, 'preview', 332, 302, 650, 351, ''),
    (10.6, 'preview', 332, 535, 680, 523, 'scope'),
    (12.7, 'confirmed', 332, 535, 680, 523, 'scope save'),
    (14.8, 'saved', 948, 461, 650, 905, 'total'),
    (18.6, 'returning', 948, 1165, 960, 2094, 'submit'),
    (21.7, 'second', 332, 310, 680, 351, ''),
    (23.9, 'secondConfirmed', 332, 650, 720, 628, 'scope save'),
    (25.8, 'comparison', 640, 442, 1280, 454, ''),
    (29.5, 'comparison', 948, 553, 636, 1415, 'south'),
    (33.7, 'comparison', 948, 553, 636, 1415, 'north harbor'),
    (37.7, 'evidence', 332, 1320, 698, 1890, 'firstTues'),
    (41.7, 'evidence', 332, 1803, 698, 2365, 'secondTues'),
    (45.7, 'comparison', 332, 642, 610, 456, 'brief'),
    (49.8, 'brief', 0, 0, 0, 0, ''),
    (54, 'close', 0, 0, 0, 0, ''),
    (57.5, 'empty', 640, 328, 1280, 372, ''),
]
font_data = io.BytesIO()
inter = TTFont(ROOT / 'web/inter.woff2')
inter.flavor = None
inter.save(font_data)


@lru_cache
def font(size, weight=520):
    face = ImageFont.truetype(io.BytesIO(font_data.getvalue()), size)
    face.set_variation_by_axes([weight if axis['name'] == b'Weight' else axis['default']
                                for axis in face.get_variation_axes()])
    return face


def ease(x):
    x = max(0, min(1, x))
    return x*x*(3 - 2*x)


def lerp(a, b, t):
    return a + (b-a)*t


def at(entries, t):
    return max(i for i, entry in enumerate(entries) if entry[0] <= t)


@lru_cache(3)
def screen(name):
    return Image.open(source / variant / (name + '.png')).convert('RGB')


@lru_cache
def card(name):
    canvas = Image.new('RGB', (W, VIEW), PAPER)
    draw = ImageDraw.Draw(canvas)
    if name == 'close':
        for dot in ElementTree.parse(ROOT / 'web/mark.svg').getroot():
            x, y, r = [float(dot.attrib[k])*5 for k in ('cx', 'cy', 'r')]
            x += W/2 - 80
            y += VIEW/2 - 141
            draw.ellipse((x-r, y-r, x+r, y+r), '#000')
        draw.text((W/2, VIEW/2+91), 'yawn.spend', fill=INK, font=font(78, 720), anchor='mm')
    else:
        y = 85
        for line in brief.splitlines()[:10]:
            face = font(34 if mobile else 43, 600 if 'USD +' in line else 460)
            for text in wrap(line, 33 if mobile else 65) or ['']:
                draw.text((48 if mobile else 155, y), text, fill=INK, font=face)
                y += 51 if mobile else 68
        assert y <= VIEW
    return canvas


@lru_cache(4)
def crop(name, x, y, width):
    scale = scene[name]['scale']
    factor = W/width
    left = x-width/2
    top = y-width*VIEW/W/2
    image = screen(name).transform((W, VIEW), Image.Transform.AFFINE,
                                   (width*scale/W, 0, left*scale, 0, width*scale/W, top*scale),
                                   Image.Resampling.BICUBIC, fillcolor=PAPER)
    if not mobile and width < 1100:
        margin = int(W/2-302*W/width)
        draw = ImageDraw.Draw(image)
        if name == 'comparison' and x == 332:
            draw.rectangle((0, 0, W, int((509-top)*W/width)), PAPER)
        draw.rectangle((0, 0, margin, VIEW), PAPER)
        draw.rectangle((W-margin, 0, W, VIEW), PAPER)
    # Keep neighbouring sections out of the close-ups. In particular, the
    # previous export's row 7 note should never appear over Tuesday's row 3.
    if mobile and name == 'evidence' and y > 2200:
        edge = scene[name]['rects']['secondSummary']['y']
        ImageDraw.Draw(image).rectangle((0, 0, W, int((edge-top)*factor)-2), PAPER)
    if not mobile and name == 'saved':
        draw.rectangle((0, 0, W, int((320-top)*factor)), PAPER)
        draw.rectangle((0, int((616-top)*factor), W, VIEW), PAPER)
    if not mobile and name == 'comparison' and x == 332:
        draw.rectangle((0, int((752-top)*factor), W, VIEW), PAPER)
    # Feather the crop where an adjacent heading or paragraph leaves the shot.
    if name != 'empty' or mobile:
        for offset in (0, VIEW-60):
            band = Image.new('RGB', (W, 60), PAPER)
            mask = Image.new('L', (1, 60))
            mask.putdata([round(255*ease(1-i/60)) for i in (range(60) if not offset else reversed(range(60)))])
            image.paste(band, (0, offset), mask.resize((W, 60)))
    return image


def view(i, t):
    start, name, x, y, width, my, moves = shots[i]
    if name in ('close', 'brief'):
        return card(name)
    previous = shots[i-1]
    if previous[1] == name:
        k = ease((t-start)/1.05)
        x, y, width, my = [lerp(a, b, k) for a, b in zip(previous[2:6], shots[i][2:6])]
    if mobile:
        x, y, width = 195, my, {'selected': 450, 'returning': 482}.get(name, 390)
    image = crop(name, x, y, width).copy()
    if not moves:
        return image
    draw = ImageDraw.Draw(image)
    points = moves.split()
    length = shots[i+1][0]-start
    pos = None
    for j, key in enumerate(points):
        r = scene[name]['rects'][key]
        factor = W/width
        left = (r['x']-x)*factor+W/2
        top = (r['y']-y)*factor+VIEW/2
        w, h = r['width']*factor, r['height']*factor
        if key in ('south', 'north', 'total', 'harbor', 'firstTues', 'secondTues'):
            k = ease((t-start-1.05-j*.9)/.55)
            if k:
                draw.line((left, top+h-2, left+k*w, top+h-2), fill=INK, width=4)
            continue
        dest = (left+min(w*.72, 180), top+h*.57)
        if j == 0:
            pos = dest if name in ('confirmed', 'secondConfirmed', 'selected') else (W*.73, VIEW*.72)
        end = start+length-.28 if j == len(points)-1 else start+.85
        k = ease((t-end+min(1.15, length*.58))/(min(1.15, length*.58)))
        pos = tuple(lerp(a, b, k) for a, b in zip(pos, dest))
    if pos is None:
        return image
    a, b = pos
    pulse = ease((t-end)/.28)
    if pulse:
        r = 9+31*pulse
        draw.ellipse((a-r, b-r, a+r, b+r), outline='#888882', width=3)
    cursor = [(a+u*1.45, b+v*1.45) for u,v in [(0,0),(0,28),(7,21),(13,33),(18,30),(12,19),(23,19),(0,0)]]
    if mobile:
        draw.ellipse((a-14, b-14, a+14, b+14), fill='#777773', outline='white', width=3)
        return image
    draw.polygon(cursor, fill=INK)
    draw.line(cursor, fill='white', width=2)
    return image


@lru_cache
def caption(i):
    _, label, words = titles[i]
    layer = Image.new('RGB', (W, H-VIEW), INK)
    draw = ImageDraw.Draw(layer)
    draw.text((45 if mobile else 65, 44 if mobile else 80), label, anchor='lm',
              font=font(27), fill='#cccac3')
    face = font(39 if mobile else 47, 510)
    lines = wrap(words, 32) if mobile else [words]
    for j, line in enumerate(lines):
        x = 45 if mobile else 410
        assert draw.textlength(line, font=face) < W-x-38, line
        draw.text((x, 111+52*j if mobile else 80), line, anchor='lm', font=face, fill=PAPER)
    return layer


def frame(t):
    i = at(shots, t)
    image = view(i, t)
    dt = t-shots[i][0]
    if i and dt < .35 and shots[i][1] != shots[i-1][1]:
        image = Image.blend(view(i-1, shots[i][0]-.001), image, ease(dt/.35))
    canvas = Image.new('RGB', (W,H), INK)
    canvas.paste(image)
    index = at(titles, t)
    layer = caption(index)
    if t >= 57.5:
        layer = Image.blend(layer, caption(0), ease((t-57.5)/.35))
    canvas.paste(layer, (0, VIEW))
    return canvas


for i, shot in enumerate(shots[:-1]):
    frame(shot[0]+1.4).save(out/f'{variant}-{i:02}.png')
frame(0).resize((W//2,H//2)).save(out/f'{variant}.webp', quality=85)
if '--proof' not in sys.argv:
    cmd = [get_ffmpeg_exe(), '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-an', '-pix_fmt', 'yuv420p',
           '-c:v', 'libx264', '-preset', 'fast', '-crf', '21', '-movflags', '+faststart', str(out/f'{variant}.mp4')]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for n in range(FPS*DURATION):
            encoder.stdin.write(frame(n/FPS).tobytes())
        encoder.stdin.close()
        assert encoder.wait() == 0
    subprocess.run([get_ffmpeg_exe(), '-loglevel', 'error', '-y', '-i', str(out/f'{variant}.mp4'),
                    '-an', '-c:v', 'libvpx-vp9', '-row-mt', '1', '-threads', '6',
                    '-crf', '29', '-b:v', '0', '-cpu-used', '4', str(out/f'{variant}.webm')], check=True)
