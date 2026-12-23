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

ROOT = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1])
variant = sys.argv[2]
mobile = variant == 'mobile'
assert variant in ('mobile', 'desktop')
out = source.parent
scene = json.loads((source / variant / 'scene.json').read_text())
brief = (source / 'brief.txt').read_text()
assert all(term in brief for term in ('248000.00', '312000.00', '+64000.00', '+78000.00'))
for export in ('1', '2'):
    reference = next(row for row in brief.splitlines() if f'Export {export} · source rows ' in row)
    assert '50' in reference.split('rows ')[1].split(', ')
W, H, VIEW = (780, 1152, 912) if mobile else (1600, 1000, 840)
PAPER, INK = '#f7f6f2', '#161616'
FPS = 25
DURATION = 58

# A single timeline for both cuts. The vertical bar is a deliberate phone line break.
titles = [
    (0, '01   /   Import', 'Compare AI bills.|Start with daily charges.'),
    (4, '02   /   Check', 'February matches|the printed total.'),
    (7, '02   /   Check', 'Confirm the accounts.|Save the first bill.'),
    (10, '03   /   Compare', 'Add March with the|same accounts and filters.'),
    (14, '03   /   Compare', 'Compare two four-week|billing periods.'),
    (19, '04   /   Providers', 'South added $78,000.'),
    (23, '04   /   Providers', 'North and Harbor offset|$14,000 of that rise.'),
    (28, '05   /   Evidence', 'Row 50: $18,000 of|South’s $78,000 rise.'),
    (31, '05   /   Evidence', 'Check usage and rates.|The cause is still open.'),
    (35, '06   /   Capacity', 'Plan April’s agent work|from a separate log.'),
    (39, '06   /   Capacity', 'At 60 credits each,|9,200 more tasks could fit.'),
    (42, '06   /   Capacity', 'Test a 50% increase|in daily tasks.'),
    (45, '06   /   Capacity', 'At $0.025 per credit,|that could cost $2,400.'),
    (49, '07   /   Brief', 'Back to March.|Download the billing brief.'),
    (51.5, '07   /   Brief', 'Names are omitted.|South is Provider 1.'),
    (55, '08   /   Return', 'Explore South below.|Recheck next month.'),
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


def reveal(image, at, delta, duration=.46):
    """Lift a complete line off the paper. Never dissolve one amount into another."""
    progress = ease(delta/duration)
    if progress:
        layer = at[0]
        image.paste(layer, (at[1], at[2]+round(26*(1-progress))),
                    Image.new('L', layer.size, round(progress*255)))


def box(name, key):
    return scene[name]['rects'][key]


def end(rect):
    return rect['y'] + rect['height']


@lru_cache
def crop(name, first, last, *, width=None, height=None):
    """Crop a complete column between measured elements at the captured scale."""
    a, b = box(name, first), box(name, last)
    left, top = round(a['x']) - 2, round(a['y']) - 5
    right, bottom = round(a['x']+a['width']) + 2, round(end(b)) + 5
    raw = screen(name).crop((left*2, top*2, right*2, bottom*2))
    k = min((width or (704 if mobile else 1140))/raw.width,
            (height or VIEW-90)/raw.height)
    size = round(raw.width*k), round(raw.height*k)
    return raw.resize(size, Image.Resampling.LANCZOS), (left, top, 2*k)


def place(image, name, first, last, *, y=None, **options):
    raw, (left, top, scale) = crop(name, first, last, **options)
    x = (W-raw.width)//2
    if y is None:
        y = (VIEW-raw.height)//2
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


def workspace(t):
    image = page()
    if t < 4:
        name = 'empty' if t < 1.45 else 'selected'
        target = place(image, name, 'upload', 'submit', y=64, height=VIEW-90)
        pointer(image, target('file', .16), t-1.45)
        pointer(image, target('submit', .86), t-3.72)
    elif t < 7:
        place(image, 'preview', 'headline', 'status')
    elif t < 10:
        target = place(image, 'preview' if t < 8 else 'confirmed', 'form', 'save')
        pointer(image, target('scope'), t-8)
        pointer(image, target('save'), t-9.74)
    elif t < 12:
        target = place(image, 'returning', 'file', 'submit')
        pointer(image, target('submit', .86), t-11.76)
    elif t < 14:
        place(image, 'second', 'headline', 'status')
    else:
        target = place(image, 'comparison', 'headline', 'brief')
        pointer(image, target('brief', .89), t-51.2)
    return image


@lru_cache
def line(words, size, weight=540):
    layer = Image.new('RGB', (W, int(size*1.5)), PAPER)
    text(layer,(W/2,layer.height/2),words,size,weight,'mm')
    return layer


def headline(canvas, words, y, size, dt):
    layer = line(words,size)
    reveal(canvas,(layer,0,y-layer.height//2),dt)


def breakdown(t):
    image = page()
    target = place(image, 'comparison', 'drivers', 'drivers', y=75, height=570)
    for key, start in [('south', 19.25), ('north', 23.1), ('harbor', 24.2)]:
        x, y = target(key, 0, 1)
        stroke(image, y-2, (t-start)/.64, x, W-2*x)
    # One consistent unit for every term. The complete dollars remain above.
    start = 19.45
    terms = [('$78k', 0), ('− $9k', 3.65), ('− $5k', 4.75), ('= $64k', 5.6)]
    if t < 26.6:
        for i, (words, delay) in enumerate(terms):
            layer = Image.new('RGB', (W//4, 125), PAPER)
            size = 50 if mobile else 83
            if i:
                op, amount = words.split()
                text(layer, (layer.width*.115, 62), op, size, 520, 'mm')
                text(layer, (layer.width*.59, 62), amount, size, 560, 'mm')
            else:
                text(layer, (layer.width*.54, 62), words, size, 560, 'mm')
            reveal(image, (layer, i*layer.width, 678 if mobile else 660), t-start-delay)
    if t >= 26.6:
        # Show how to get from the totals to the two source rows.
        target = place(image, 'comparison', 'actions', 'brief', y=672, height=131)
        pointer(image, target('trace'), t-27.78)
    return image


def evidence(t):
    image = page()
    place(image, 'matched', 'matched', 'matched', y=72, height=575)
    headline(image, '$23,200 − $5,200 = $18,000', 750 if mobile else 717,
             51 if mobile else 85, t-30.6)
    return image


def capacity(t):
    image = page()
    if t < 42:
        headline(image, 'Agent capacity   /   April', 92, 46 if mobile else 55, t-35)
        place(image, 'capacity', 'plan', 'balance', y=173, height=420, width=700 if mobile else 980)
        headline(image, '648,000 credits ÷ 10,800 tasks', 659 if mobile else 640,
                 43 if mobile else 64, t-35.35)
        headline(image, '552,000 ÷ 60 = 9,200 tasks', 778 if mobile else 757,
                 51 if mobile else 78, t-38.7)
    else:
        # Each of the eleven stops was calculated by the workspace and captured
        # in a browser after moving its real range control.
        u = ease((t-43.05)/1.6)
        stop = round(10*u)
        name = 'growth'+str(stop*5) if stop else 'capacity'
        target = place(image, name, 'sliderLabel', 'outlook', y=92, height=485)
        if t < 45:
            pointer(image, target('growth', .5+.24*u), min(t-43.05, 0) if t < 44.65 else t-44.65)
        headline(image, f'{600+stop*30} tasks a day' if t < 45 else '96,000 × $0.025 = $2,400',
                 720 if mobile else 685, 52 if mobile else 85, t-(42 if t < 45 else 45))
    return image


def report(t):
    image = page()
    headline(image, 'Billing review · USD', 125, 50 if mobile else 66, t-51.5)
    stroke(image, 211, (t-51.5)/.5, W*.08, W*.84)
    # Typeset excerpt. Both references and totals are checked above.
    for i, words in enumerate(['Net change   +$64,000', 'Provider 1   +$78,000', 'CSV + XLSX   /   Row 50']):
        headline(image, words, 332+i*159, 52 if mobile else 78, t-51.68-i*.19)
    return image


def view(i, t):
    if t < 14:
        return workspace(t)
    if t < 19:
        image = page()
        headline(image, '1–28 Feb    /    1–28 Mar 2026', 176, 43 if mobile else 58, t-14)
        headline(image, '$248,000 to $312,000', 400, 64 if mobile else 129, t-14)
        headline(image, '+$64,000', 638, 121 if mobile else 158, t-15)
        return image
    if t < 28:
        return breakdown(t)
    if t < 35:
        return evidence(t)
    if t < 49:
        return capacity(t)
    if t < 51.5:
        return workspace(t)
    if t < 55:
        return report(t)
    image = page()
    # Render the actual header lockup, preserving the variable font's tracking.
    logo = box('empty', 'brand')
    bounds = [logo['x']-3, logo['y']-4, logo['x']+logo['width']+3, end(logo)+4]
    lockup = screen('empty').crop(tuple(round(v*2) for v in bounds))
    lockup = lockup.resize((round(lockup.width*1.55), round(lockup.height*1.55)), Image.Resampling.LANCZOS)
    reveal(image, (lockup, (W-lockup.width)//2, (VIEW-lockup.height)//2), t-55)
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
        text(layer,(42 if mobile else 366,121+54*j if mobile else 80),words,42 if mobile else 49,fill=PAPER)
    return layer


def frame(t):
    i = at(titles,t)
    # Match the paper and caption rail across cuts. No superimposed ledgers.
    image = view(i,t)
    if i in (1, 2, 3, 5, 7, 11, 13):
        offset = round(22*(1-ease((t-titles[i][0])/.4)))
        if offset:
            moving = page()
            moving.paste(image, (0, offset))
            image = moving
    if t >= 57.4:
        image = page() if t < 57.64 else workspace(0)
        if t < 57.64:
            image = Image.blend(view(i,57.39),image,ease((t-57.4)/.24))
        else:
            image = Image.blend(page(),image,ease((t-57.64)/.32))
            i = 0
    canvas = Image.new('RGB',(W,H),INK)
    canvas.paste(image)
    canvas.paste(caption(i),(0,VIEW))
    return canvas


for i, title in enumerate(titles):
    frame(title[0]+(2.95 if i == 6 else 1.8)).save(out/f'{variant}-{i:02}.png')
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
