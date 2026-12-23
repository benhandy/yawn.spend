"""Render the silent Aster film from film_capture.sh output, never a live session."""
import io
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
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

# A single timeline for both cuts. The vertical bar is a deliberate phone line break.
titles = [
    (0, '01   /   Import', 'Start with daily AI charges.'),
    (3, '01   /   Import', 'Use a CSV or a values-only|XLSX file.'),
    (7, '02   /   Check', 'The charges match the|printed total.'),
    (10, '02   /   Check', 'Check the accounts|before saving.'),
    (14, '03   /   Review', 'Five days in January|cost $522.'),
    (17, '04   /   Compare', 'Add the next export with|the same filters.'),
    (20, '04   /   Compare', 'Five days in February|cost $602.'),
    (23, '04   /   Compare', 'The bill rose by $80.|Where did it change?'),
    (27, '05   /   Providers', 'South alone rose by $100.'),
    (31, '05   /   Providers', 'North fell by $15.|Harbor fell by $5.'),
    (34, '05   /   Providers', 'Those two drops offset|$20 of the rise.'),
    (37, '06   /   Evidence', 'Compare South’s charges|on two Tuesdays.'),
    (41, '06   /   Evidence', 'Those rows explain $89.75|of South’s $100 rise.'),
    (45, '07   /   Follow up', 'Check usage and rates.|The cause is unknown.'),
    (49, '07   /   Follow up', 'The brief cites both exports.|South is Provider 1.'),
    (54, '08   /   Return', 'Explore the figures below.'),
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
    assert 0 <= left <= image.width-w, words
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


def excerpt(name, top, bottom, right=False):
    # Native-resolution CSS column from the actual owner workflow.
    x = 21 if mobile else (686 if right else 70)
    width = 348 if mobile else 525
    return screen(name).crop((2*x, 2*round(top), 2*(x+width), 2*round(bottom)))


@lru_cache
def shot(name):
    # Exclude adjacent headings and notes instead of zooming through them.
    crop = {
        'empty': ((169, 451), (192, 549)),
        'selected': ((1028, 1497), (290, 676)),
        'preview': ((169, 392), (161, 421)),
        'unchecked': ((432, 661), (457, 649)),
        'confirmed': ((432, 661), (457, 649)),
        'saved': ((778, 1035), (326, 614)),
        'returning': ((1846, 2338), (964, 1372)),
        'second': ((169, 392), (161, 421)),
        'comparison': ((451, 657), (517, 737)),
    }
    top, bottom = crop[name][0 if mobile else 1]
    if name == 'unchecked':
        name = 'preview'
    right = name in ('selected', 'saved', 'returning')
    image = excerpt(name, top, bottom, right)
    omitted = 0
    if mobile and name in ('selected', 'returning'):
        # Stack two real excerpts. Leave worker/queue instructions to the app
        # so the selected filename, preflight and action fit at native scale.
        rects = scene[name]['rects']
        first = excerpt(name, top, rects['file']['y'] + rects['file']['height'] + 11)
        last = excerpt(name, rects['precheck']['y'] - 6, bottom)
        joined = Image.new('RGB', (image.width, first.height + last.height + 36), PAPER)
        joined.paste(first)
        joined.paste(last, (0, first.height+36))
        omitted = image.height-joined.height
        image = joined
    scale = min((W-(74 if mobile else 330))/image.width,
                (VIEW-(72 if mobile else 116))/image.height)
    width, height = round(image.width*scale), round(image.height*scale)
    x, y = (W-width)//2, (VIEW-height)//2
    image = image.resize((width,height), Image.Resampling.LANCZOS)
    canvas = page()
    canvas.paste(image, (x,y))

    def target(key):
        box = scene[name]['rects'][key]
        dx = box['x']-(21 if mobile else 686 if right else 70)
        dy = box['y']-top-omitted/2
        return (x+2*scale*(dx+box['width']*.5), y+2*scale*(dy+box['height']*.55))

    targets = {}
    if name == 'confirmed':
        # The unchecked and checked states differ only at the checkbox.
        targets = {k:target(k) for k in ('scope','save')}
    elif name in ('empty','selected','returning','comparison'):
        key = {'empty':'choose', 'comparison':'brief'}.get(name, 'submit')
        targets[key] = target(key)
    return canvas, targets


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


def workspace(name, t):
    image, targets = shot(name)
    if name == 'confirmed' and t < 11.5:
        image = shot('unchecked')[0]
    image = image.copy()
    for key, target in targets.items():
        click = {'choose':2.7,'submit':6.7 if name=='selected' else 19.7,
                 'scope':11.5,'save':13.7,'brief':48.7}[key]
        pointer(image,target,t-click)
    return image


@lru_cache
def line(words, size, weight=540):
    layer = Image.new('RGB', (W, int(size*1.5)), PAPER)
    text(layer,(W/2,layer.height/2),words,size,weight,'mm')
    return layer


def headline(canvas, words, y, size, dt):
    layer = line(words,size)
    reveal(canvas,(layer,0,y-layer.height//2),dt)


@lru_cache
def providers():
    box = scene['comparison']['rects']['drivers']
    raw = excerpt('comparison',box['y']-5,box['y']+box['height']+5,True)
    width = 700 if mobile else 1060
    return raw.resize((width,round(width*raw.height/raw.width)),Image.Resampling.LANCZOS)


def breakdown(t):
    image = page()
    table = providers()
    x, y = (W-table.width)//2, 78 if mobile else 58
    image.paste(table,(x,y))
    rects = scene['comparison']['rects']
    for key, start in [('south',27.2),('north',31.1),('harbor',32.4)]:
        box = rects[key]
        bottom = box['y']+box['height']-rects['drivers']['y']+5
        stroke(image,y+bottom*table.height/(rects['drivers']['height']+10)-2,
               (t-start)/.64,x,table.width)
    # Keep the changes aligned with their providers as the equation accumulates.
    terms = [('$100',27.3),('− $15',31.1),('− $5',32.4),('= $80',34)]
    size = 49 if mobile else 76
    for j,(words,start) in enumerate(terms):
        layer = Image.new('RGB',(table.width//4,130),PAPER)
        text(layer,(layer.width/2,65),words,size,560,'mm')
        reveal(image,(layer,x+j*layer.width,677 if mobile else 672),t-start)
    return image


@lru_cache
def source_row(key):
    r = scene['evidence']['rects'][key]
    return excerpt('evidence',r['y']-1,r['y']+r['height']+1)


def evidence(t):
    image = page()
    headline(image,'South   /   Tuesdays in USD',92,41 if mobile else 54,t-37)
    for j, key in enumerate(('firstTues','secondTues')):
        row = source_row(key)
        y = (220 if mobile else 200)+j*202
        x = (W-row.width)//2
        start = 37.35+j*1.65
        caption = Image.new('RGB',(row.width,62),PAPER)
        text(caption,(0,29),('CSV','XLSX')[j]+'   /   Row 3',32 if mobile else 35,510,fill='#53534f')
        reveal(image,(caption,x,y-62),t-start)
        reveal(image,(row,x,y),t-start)
        stroke(image,y+row.height,(t-start-.46)/.64,x,row.width)
    headline(image,'$189.75 − $100 = $89.75',710 if mobile else 675,57 if mobile else 89,t-41)
    return image


def report(t):
    image = page()
    x = 47 if mobile else 215
    text(image,(x,114),'Billing review · USD',52 if mobile else 73,590)
    ImageDraw.Draw(image).line((x,184,W-x,184),fill=INK,width=2)
    lines = brief.splitlines()
    assert all(lines[i].strip().startswith(label) for i,label in
               [(9,'Net change'),(12,'Provider 1 '),(13,'Export 1'),(14,'Export 2')])
    for i,index in enumerate([9,12,13,14]):
        layer = Image.new('RGB',(W-x*2,90),PAPER)
        text(layer,(0,45),lines[index].strip().replace('→', 'to'),35 if mobile else 54,540 if i<2 else 430)
        reveal(image,(layer,x,233+i*122),t-49-i*.32)
    return image


def view(i,t):
    if t < 23:
        return workspace(['empty','selected','preview','confirmed','saved','returning','second'][i],t)
    if t < 27:
        image = page()
        headline(image,'26–30 Jan     /     2–6 Feb',180,41 if mobile else 53,t-23)
        headline(image,'$522 to $602',422,100 if mobile else 162,t-23)
        headline(image,'+$80',665,100 if mobile else 128,t-23.65)
        return image
    if t < 37:
        return breakdown(t)
    if t < 45:
        return evidence(t)
    if t < 49:
        return workspace('comparison',t)
    if t < 54:
        return report(t)
    image = page()
    for dot in ElementTree.parse(ROOT / 'web/mark.svg').getroot():
        x, y, r = [float(dot.attrib[k])*4 for k in ('cx','cy','r')]
        x += W/2-64
        y += VIEW/2-168
        ImageDraw.Draw(image).ellipse((x-r,y-r,x+r,y+r), '#000')
    headline(image,'yawn.spend',VIEW//2+42,74,t-54)
    headline(image,'Bring the next bill back.',VIEW//2+148,43 if mobile else 54,t-54.32)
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
    if i in (1, 2, 3, 4, 5, 6, 8, 13):
        offset = round(22*(1-ease((t-titles[i][0])/.4)))
        if offset:
            moving = page()
            moving.paste(image, (0, offset))
            image = moving
    if t >= 57.4:
        image = page() if t < 57.64 else workspace('empty',0)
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
    frame(title[0]+1.8).save(out/f'{variant}-{i:02}.png')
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
