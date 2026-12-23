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
    (0, '01   /   Review', 'Aster’s AI charges rose|$64,000 between bills.'),
    (4, '02   /   Compare', 'South alone added $78,000.'),
    (7, '02   /   Compare', 'North and Harbor offset|$14,000 of the rise.'),
    (11, '03   /   Evidence', 'Trace South’s change|to the original charges.'),
    (14, '03   /   Evidence', 'Row 50 accounts for|$18,000 of the rise.'),
    (17, '03   /   Evidence', 'Check usage and rates.|The cause is unknown.'),
    (20, '04   /   Import', 'To try it, use two fictional|daily billing exports.'),
    (23, '04   /   Import', 'February’s CSV matches|the printed total.'),
    (25, '04   /   Import', 'Check the accounts.|Save the first bill.'),
    (27.5, '04   /   Import', 'Same scope for March.|Use a values-only XLSX.'),
    (30, '05   /   Brief', 'Download the comparison|with source rows.'),
    (32, '05   /   Brief', 'Names are omitted.|South is Provider 1.'),
    (35, '06   /   Capacity', 'Can we run 900 agent|tasks a day in April?'),
    (39, '06   /   Capacity', 'At 60 credits each,|9,200 more tasks could fit.'),
    (42, '07   /   Forecast', 'Test a busier inbox.|Start at 600 tasks a day.'),
    (43, '07   /   Forecast', '750 tasks a day still fit.'),
    (45, '07   /   Forecast', 'At +50%, credits run short|on 29 April.'),
    (49, '07   /   Forecast', 'If overage is allowed,|it could cost $2,400.'),
    (54.5, '08   /   Return', 'Try fictional files only.|Recheck the next bill.'),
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
    if t < 23:
        target = place(image, 'selected', 'upload', 'submit', height=VIEW-90)
        pointer(image, target('submit', .86), t-22.74)
    elif t < 25:
        place(image, 'preview', 'headline', 'status', width=710 if mobile else 1340)
    elif t < 27.5:
        headline(image, '1–28 Feb    /    $248,000', 165, 52 if mobile else 80, 1)
        stroke(image, 275, (t-25)/.42, W*.08, W*.84)
        target = place(image, 'preview' if t < 26 else 'confirmed', 'form', 'save',
                       y=385, height=393, width=710 if mobile else 1160)
        if t < 26.3:
            pointer(image, target('scope'), t-26)
        else:
            start, finish = target('scope'), target('save')
            point = tuple(lerp(a, b, ease((t-26.3)/.76)) for a, b in zip(start, finish))
            pointer(image, point, max(t-27.22, -.16))
    elif t < 30:
        place(image, 'second', 'headline', 'status')
    else:
        headline(image, '1–28 Mar    /    $312,000', 159, 52 if mobile else 80, 1)
        stroke(image, 261, (t-30)/.4, W*.08, W*.84)
        target = place(image, 'comparison', 'actions', 'key', y=354, height=415,
                       width=710 if mobile else 1300)
        pointer(image, target('brief', .89), t-31.74)
    return image


@lru_cache
def line(words, size, weight=540):
    layer = Image.new('RGB', (W, int(size*1.5)), PAPER)
    text(layer,(W/2,layer.height/2),words,size,weight,'mm')
    return layer


def headline(canvas, words, y, size, dt):
    layer = line(words,size)
    reveal(canvas,(layer,0,y-layer.height//2),dt)


def ledger(t):
    image = page()
    headline(image, 'Aster Studio    /    Fictional    /    USD', 92, 36 if mobile else 50, 1)
    headline(image, '1–28 Feb    /    1–28 Mar 2026', 208, 41 if mobile else 56, 1)
    headline(image, '$248,000 to $312,000', 350, 64 if mobile else 126, 1)
    stroke(image, 475, t/.8, W*.08, W*.84)
    headline(image, '+$64,000', 644, 122 if mobile else 164, 1)
    return image


def breakdown(t):
    image = page()
    target = place(image, 'comparison', 'drivers', 'drivers', y=75, height=555)
    for key, start in [('south', 4.2), ('north', 6.7), ('harbor', 7.4)]:
        x, y = target(key, 0, 1)
        stroke(image, y-2, (t-start)/.55, x, W-2*x)
    terms = [('$78k', 4.45), (' − $9k', 6.8), (' − $5k', 7.5), (' = $64k', 8.2)]
    size = 51 if mobile else 96
    face = font(size, 560)
    x = round((W-sum(face.getlength(term) for term, _ in terms))/2)
    for words, start in terms:
        layer = Image.new('RGB', (round(face.getlength(words))+1, 132), PAPER)
        text(layer, (0, 66), words, size, 560)
        reveal(image, (layer, x, 684 if mobile else 626), t-start)
        x += layer.width-1
    return image


def evidence(t):
    image = page()
    if t < 12.4:
        headline(image, 'South    /    +$78,000', 221, 54 if mobile else 89, 1)
        target = place(image, 'comparison', 'actions', 'brief', width=714 if mobile else 1280)
        pointer(image, target('trace'), t-12.16)
    else:
        place(image, 'matched', 'matched', 'pair', y=90, height=520, width=734 if mobile else 1240)
        headline(image, '$23,200 − $5,200 = $18,000', 716 if mobile else 685,
                 51 if mobile else 85, t-13.45)
    return image


def capacity(t):
    image = page()
    if t < 42:
        headline(image, 'April    /    Separate task log', 86, 47 if mobile else 55, 1)
        place(image, 'capacity', 'plan', 'balance', y=158, height=440, width=704 if mobile else 1040)
        headline(image, '1,200,000 credits included', 660 if mobile else 636,
                 43 if mobile else 64, t-35.45)
        headline(image, '552,000 ÷ 60 = 9,200 tasks', 784 if mobile else 756,
                 51 if mobile else 78, t-38.7)
    else:
        # Each stop is a real workspace calculation, including its exact cost.
        # Pause at the highest step inside the pool before crossing it.
        stop = round(5*ease((t-42.2)/.76) + 5*ease((t-44.16)/.76))
        name = 'growth'+str(stop*5) if stop else 'capacity'
        if t < 45:
            place(image, name, 'legend', 'balance', y=36, height=216, width=704 if mobile else 900)
        slider_y = round(279 - 225*ease((t-44.96)/.48))
        target = place(image, name, 'sliderLabel', 'outlook', y=slider_y, height=482)
        if t < 45:
            pointer(image, target('growth', .5+.024*stop), min(t-42.25, 0) if t < 44.88 else t-44.88)
        else:
            subtotal = '900 × 12 days × 60 credits' if t < 49 else '96,000 credits above the plan'
            headline(image, subtotal, 620 if mobile else 594,
                     44 if mobile else 61, t-(45.3 if t < 49 else 49))
            if t < 49:
                headline(image, '648,000 − 552,000 = 96,000', 745 if mobile else 714,
                         48 if mobile else 78, t-46)
            else:
                headline(image, '96,000 × $0.025 = $2,400', 745 if mobile else 714,
                         52 if mobile else 86, t-49)
    return image


def report(t):
    image = page()
    headline(image, 'Billing review · USD', 125, 50 if mobile else 66, t-32)
    stroke(image, 211, (t-32)/.5, W*.08, W*.84)
    for i, words in enumerate(['Net change   +$64,000', 'Provider 1   +$78,000', 'CSV + XLSX   /   Row 50']):
        headline(image, words, 332+i*159, 52 if mobile else 78, t-32.15-i*.16)
    return image


def view(t):
    if t < 4:
        return ledger(t)
    if t < 11:
        return breakdown(t)
    if t < 20:
        return evidence(t)
    if t < 32:
        return workspace(t)
    if t < 35:
        return report(t)
    if t < 54.5:
        return capacity(t)
    image = page()
    logo = box('empty', 'brand')
    bounds = [logo['x']-3, logo['y']-4, logo['x']+logo['width']+3, end(logo)+4]
    lockup = screen('empty').crop(tuple(round(v*2) for v in bounds))
    lockup = lockup.resize((round(lockup.width*1.55), round(lockup.height*1.55)), Image.Resampling.LANCZOS)
    reveal(image, (lockup, (W-lockup.width)//2, VIEW//2-110), t-54.5)
    headline(image, 'Open South in the example', VIEW//2+75, 43 if mobile else 55, t-54.8)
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
    image = view(t)
    if i in (1, 3, 6, 7, 8, 9, 10, 14):
        offset = round(22*(1-ease((t-titles[i][0])/.4)))
        if offset:
            moving = page()
            moving.paste(image, (0, offset))
            image = moving
    if t >= 57.4:
        image = page() if t < 57.64 else ledger(0)
        if t < 57.64:
            image = Image.blend(view(57.39),image,ease((t-57.4)/.24))
        else:
            image = Image.blend(page(),image,ease((t-57.64)/.32))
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
