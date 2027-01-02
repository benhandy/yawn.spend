"""Render the silent Aster film from film_capture.sh output, never a live session."""
import io
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageDraw, ImageFont

from enterprise.agent_math import ASTER, calculate
from public.build import enterprise_sample

ROOT = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1])
variant = sys.argv[2]
mobile = variant == 'mobile'
assert variant in ('mobile', 'desktop')
out = source.parent
scene = json.loads((source / variant / 'scene.json').read_text())
brief = (source / 'brief.txt').read_text()
# The public handoff uses stable example codes. Never attribute them to a
# private export. Fail the edit if its source, date pair or wording changes.
sample = enterprise_sample()[2].split('\n\nSource records')[0]
finding = 'A01 rose $78,000.'
request = 'Request A01’s usage and unit rates for 17 Feb and 17 Mar.'
caveat = 'The cause remains unconfirmed.'
assert finding in sample and request + ' ' + caveat in sample

assert all(term in brief for term in (
    '248000.00', '312000.00', '+64000.00', '+78000.00', '-9000.00', '-5000.00',
    '2026-02-17 · row 50 · USD 5200.00', '2026-03-17 · row 50 · USD 23200.00',
    'Change on these two dates · USD +18000.00',
))
# Name the provider only while the separate April plan cites South’s contract.
assert ASTER['pool'] == 'South · Inbox triage' and 'S-04' in ASTER['source']
assert calculate(ASTER, 50)['scenario']['tasks_day'] == '900'
fit = calculate(ASTER, 25)['scenario']
assert (fit['tasks_day'], fit['fits'], fit['balance']) == ('750', True, '12,000')
assert not calculate(ASTER, 30)['scenario']['fits']
for export in ('1', '2'):
    reference = next(row for row in brief.splitlines() if f'Export {export} · source rows ' in row)
    assert '50' in reference.split('rows ')[1].split(', ')
W, H, VIEW = (780, 1152, 912) if mobile else (1600, 1000, 840)
PAPER, INK = '#f7f6f2', '#161616'
FPS = 25
DURATION = 58

# A single timeline for both cuts. The vertical bar is a deliberate phone line break.
titles = [
    (0, '01  /  March', 'March’s charges match|the printed total.'),
    (4, '01  /  March', 'Confirm the same accounts|before saving.'),
    (8, '02  /  Review', 'Aster spent $64,000 more|than in February.'),
    (12, '02  /  Review', 'North and Harbor offset|$14,000 of South’s rise.'),
    (17, '03  /  Trace', 'Check row 50|in both exports.'),
    (20, '03  /  Trace', 'Of South’s $78,000 rise,|$18,000 was on 17 March.'),
    (24, '03  /  Trace', 'The bills alone can’t|tell us why.'),
    (28, '04  /  Brief', 'Ask South for usage and|rates on both dates.'),
    (32, '04  /  Brief', 'April has a separate|agent allowance.'),
    (35, '05  /  April', 'How many tasks fit|in April’s last 12 days?'),
    (39, '05  /  April', 'Try 900 tasks a day|with the same task mix.'),
    (43, '05  /  April', 'At 900 a day, the team|would go over on 29 April.'),
    (47, '05  /  April', 'If South allows it,|overage could cost $2,400.'),
    (51, '06  /  Plan', 'Try the highest step|within the allowance.'),
    (54, '06  /  Plan', 'At this task mix,|750 tasks a day fit.'),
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


def text(image, xy, words, size, weight=520, anchor='lm', fill=INK):
    draw = ImageDraw.Draw(image)
    assert all(ord(c) in inter.getBestCmap() for c in words), words
    face = font(size, weight)
    x, y = xy
    w = draw.textlength(words, font=face)
    left = x - {'m': .5, 'l': 0, 'r': 1}[anchor[0]]*w
    assert 0 <= left and left + w <= image.width, words
    draw.text(xy, words, font=face, fill=fill, anchor=anchor)


def page():
    return Image.new('RGB', (W, VIEW), PAPER)


def stroke(image, y, fraction, start, length):
    if fraction > 0:
        ImageDraw.Draw(image).line((start, y, start+length*ease(fraction), y), fill=INK, width=4)


def box(name, key):
    return scene[name]['rects'][key]


def end(rect):
    return rect['y'] + rect['height']


@lru_cache
def crop(name, first, last, *, width=None, height=None):
    """Crop a complete column between measured elements at the captured scale."""
    a, b = box(name, first), box(name, last)
    left, top = round(a['x']) - 2, round(a['y']) - 5
    right, bottom = round(a['x']+a['width']) + 2, round(end(b)) + (1 if last == 'cost' else 5)
    raw = screen(name).crop((left*2, top*2, right*2, bottom*2))
    k = min((width or (704 if mobile else 1140))/raw.width,
            (height or VIEW-90)/raw.height)
    size = round(raw.width*k), round(raw.height*k)
    return raw.resize(size, Image.Resampling.LANCZOS), (left, top, 2*k)


def place(image, name, first, last, *, y=None, **options):
    raw, (left, top, scale) = crop(name, first, last, **options)
    x = (W-raw.width)//2
    if y is None:
        y = (VIEW + HEADER - raw.height)//2
    assert y >= 0 and y+raw.height <= VIEW
    image.paste(raw, (x, y))

    def target(key, fraction=.5, vertical=.5):
        b = box(name, key)
        return (x+scale*(b['x']-left+b['width']*fraction),
                y+scale*(b['y']-top+b['height']*vertical))
    return target


def pointer(image, point, elapsed):
    # No hovering touch indicator. Desktop glides in from the nearest margin.
    if elapsed < (-.15 if mobile else -1.1) or elapsed > .32:
        return
    x, y = point
    k = ease((elapsed+1.08)/.92)
    if mobile:
        radius = 20+ease((elapsed+.15)/.47)*24
        ImageDraw.Draw(image).ellipse((x-radius,y-radius,x+radius,y+radius),outline='#888882',width=4)
        return
    a, b = x+lerp(230, 6, k), y+lerp(-88, 2, k)
    draw = ImageDraw.Draw(image)
    if elapsed >= 0:
        r = 12+25*ease(elapsed/.32)
        draw.ellipse((x-r,y-r,x+r,y+r),outline='#888882',width=3)
    shape = [(a+u*1.45,b+v*1.45) for u,v in
             [(0,0),(0,28),(7,21),(13,33),(18,30),(12,19),(23,19),(0,0)]]
    draw.polygon(shape,fill=INK)
    draw.line(shape,fill='white',width=2)


HEADER = 110 if mobile else 116


@lru_cache
def masthead():
    # Keep the workspace lockup and account context fixed while the view changes.
    image = page()
    mark = box('empty', 'brand')
    bounds = (mark['x']-3, mark['y']-4, mark['x']+mark['width']+3, end(mark)+4)
    lockup = screen('empty').crop(tuple(round(v*2) for v in bounds))
    w = 243 if mobile else 266
    h = round(w * lockup.height / lockup.width)
    margin = 42 if mobile else 66
    image.paste(lockup.resize((w, h), Image.Resampling.LANCZOS), (margin, (HEADER-h)//2))
    text(image, (W-margin, HEADER//2), 'Aster Studio   /   Fictional', 28 if mobile else 31,
         500, 'rm', '#494944')
    ImageDraw.Draw(image).line((margin, HEADER, W-margin, HEADER), fill='#c3c2bc', width=2)
    return image


def preview(image, t):
    # Open on the bill alone, then make room for the confirmation.
    width = 694 if mobile else 1130
    y = lerp(318 if mobile else 310, 161 if mobile else 148, ease((t-3.56)/.44))
    place(image, 'second', 'headline', 'status', width=width, y=round(y))
    if t < 4:
        return
    # The unchecked and checked declarations come from the same import.
    state = 'secondConfirmed' if t >= 5.6 else 'second'
    target = place(image, state, 'form', 'save', y=474 if mobile else 491, width=width)
    pointer(image, target('scope'), t-5.6)
    pointer(image, target('save', .87), t-7.68)


def sample_brief(image):
    left = 45 if mobile else 148
    text(image, (left, 237), 'Sample brief   /   South (A01)', 36 if mobile else 43, 520)
    text(image, (left, 365), finding, 72 if mobile else 102, 630)
    lines = (['Request A01’s usage and unit', 'rates for 17 Feb and 17 Mar.']
             if mobile else [request])
    assert ' '.join(lines) == request
    for i, words in enumerate(lines):
        text(image, (left, 523 + i*65), words, 43 if mobile else 44, 510)
    text(image, (left, 716 if mobile else 650), caveat, 38 if mobile else 42, 480, fill='#494944')


def comparison(image, t):
    width = 702 if mobile else 1170
    if t < 12:
        start = 'billPair' if mobile else 'headline'
        target = place(image, 'comparison', start, 'contribution', width=width)
        pointer(image, target('providerLink'), t-11.76)
    elif t < 17:
        target = place(image, 'comparison', 'drivers', 'drivers', width=width)
        x, y = target('south', .81, 1)
        stroke(image, y-3, (t-12.5)/.44, x, target('south', 1, 1)[0]-x)
    elif t < 20:
        target = place(image, 'comparison', 'contribution', 'trace', width=width)
        pointer(image, target('trace', .86), t-19.76)
    elif t < 25.5:
        target = place(image, 'matched', 'matched', 'pair', width=width)
        x, y = target('pair', 0, 1)
        stroke(image, y-3, (t-21)/.54, x, W-2*x)
    elif t < 28:
        target = place(image, 'comparison', 'contribution', 'status', width=width)
        pointer(image, target('brief', .88), t-27.72)
    elif t < 32:
        sample_brief(image)
    else:
        target = place(image, 'comparison', 'keyLine', 'capacityLink', width=width)
        pointer(image, target('capacityLink', .87), t-34.72)


def capacity(image, t):
    if t < 39:
        place(image, 'capacity', 'plan', 'plan', width=702 if mobile else 1100)
        return
    # Each slider step and the fit shortcut come from the workspace.
    # End the crop at the cost. Keep its condition in the caption.
    step = round(10 * ease((t-40.2)/2))
    name = 'fit' if t >= 53.5 else 'growth' + str(step*5) if step else 'capacity'
    target = place(image, name, 'sliderLabel', 'cost', width=706 if mobile else 968,
                   height=VIEW-HEADER-52)
    if t < 43:
        pointer(image, target('growth', .5+.024*step), min(t-40.2, 0) if t < 42.2 else t-42.2)
    else:
        pointer(image, target('fits', .78), t-53.5)


def view(t):
    image = masthead().copy()
    if t < 8:
        preview(image, t)
    elif t < 35:
        comparison(image, t)
    else:
        capacity(image, t)
    return image


@lru_cache
def caption(i):
    _, label, words = titles[i]
    layer = Image.new('RGB',(W,H-VIEW),INK)
    if not mobile:
        assert ImageDraw.Draw(layer).textlength(label,font=font(32,480)) < 260, label
    text(layer,(42 if mobile else 66,46 if mobile else 80),label,30 if mobile else 32,480,fill='#cccac3')
    lines = words.split('|') if mobile else [words.replace('|',' ')]
    for j, words in enumerate(lines):
        text(layer,(42 if mobile else 366,121+54*j if mobile else 80),words,42 if mobile else 47,fill=PAPER)
    return layer


def frame(t):
    i = at(titles,t)
    image = view(t)
    # Pause on the lower workload. Loop through clean paper
    # rather than blending amounts from unrelated billing periods.
    if t >= 57.4:
        if t < 57.68:
            image = Image.blend(image, masthead(), ease((t-57.4)/.28))
        else:
            image = Image.blend(masthead(), view(0), ease((t-57.68)/.32))
            i = 0
    canvas = Image.new('RGB',(W,H),INK)
    canvas.paste(image)
    canvas.paste(caption(i),(0,VIEW))
    return canvas


cuts = [title[0] for title in titles] + [DURATION]
for i, (start, finish) in enumerate(zip(cuts, cuts[1:])):
    frame((start + finish)/2).save(out/f'{variant}-{i:02}.png')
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

    # GitHub can display an animated WebP without embedding a player.
    # Keep it separate from the public site's static, reduced-motion poster.
    pixels = 650 if mobile else 1104
    subprocess.run([get_ffmpeg_exe(), '-loglevel', 'error', '-y', '-i', str(out/f'{variant}.mp4'),
                    '-vf', f'fps=10,scale={pixels}:-2:flags=lanczos,format=yuv420p',
                    '-c:v', 'libwebp_anim', '-q:v', '84', '-compression_level', '5', '-loop', '0',
                    str(out/f'readme-{variant}.webp')], check=True)
