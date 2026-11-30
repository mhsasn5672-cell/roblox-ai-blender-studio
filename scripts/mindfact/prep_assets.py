"""Derive per-character face atlases from story_data.json + generate effect textures. usage: prep_assets.py story_data.json out_dir"""
import json, os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_assets as MA
from facespec import spec_of, key, parse_face
from PIL import Image, ImageDraw, ImageFont
D = json.load(open(sys.argv[1])); out = os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True)
for n, f in (('wood', MA.mk_wood), ('carpet', MA.mk_carpet), ('wall', MA.mk_wall), ('tile', MA.mk_tile), ('blue', MA.mk_blue)): MA.tex(n, out, f)
specs = {c: {} for c in D['chars']}
for s in D['shots']:
    for c, a in (s.get('ch') or {}).items():
        cd = D['chars'][c]
        for (t, e, m, ex) in parse_face(a.get('face')):
            sp = spec_of(cd, e, m, ex); specs[c][key(sp)] = sp
            if a.get('talk'):
                for mm in (a.get('tm') or ['open', 'flat']): sp2 = spec_of(cd, e, mm, ex); specs[c][key(sp2)] = sp2
maps = {}
for c, d in specs.items():
    if not d: continue
    skin = '#%06x' % D['chars'][c]['skin']; maps[c] = MA.build_atlas(c, skin, list(d.values()), out)
json.dump(maps, open(os.path.join(out, 'faces.json'), 'w'))
def font(sz):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 'DejaVuSans-Bold.ttf'):
        try: return ImageFont.truetype(p, sz)
        except Exception: pass
    return ImageFont.load_default()
def save(name, im): im.save(os.path.join(out, name+'.png'))
im = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
    pts = [(128+sx*20, 128+sy*70), (128+sx*20, 128+sy*30), (128+sx*70, 128+sy*20)]; d.line(pts, fill=(224, 32, 42, 255), width=26, joint='curve')
save('vein', im)
im = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); d = ImageDraw.Draw(im); pts = []
for i in range(24):
    r = 120 if i % 2 == 0 else 62; a = i*math.pi/12; pts.append((128+math.cos(a)*r, 128+math.sin(a)*r))
d.polygon(pts, fill=(255, 255, 255, 255), outline=(255, 180, 0, 255)); save('burst', im)
W, H = 1080, 1920; im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); rnd = random.Random(7); cx, cy = W/2, H*0.42
for i in range(70):
    a = rnd.uniform(0, 2*math.pi); r0 = rnd.uniform(520, 760); r1 = r0+rnd.uniform(500, 1100); w = rnd.uniform(5, 20)
    p0 = (cx+math.cos(a)*r0, cy+math.sin(a)*r0*1.3); p1 = (cx+math.cos(a)*r1, cy+math.sin(a)*r1*1.3)
    nx, ny = -math.sin(a)*w/2, math.cos(a)*w/2; d.polygon([p0, (p1[0]+nx, p1[1]+ny), (p1[0]-nx, p1[1]-ny)], fill=(255, 255, 255, 235))
save('speedlines', im)
im = Image.new('RGBA', (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = font(110); d.text((64, 64), 'Z', font=f, fill=(255, 255, 255, 255), anchor='mm', stroke_width=8, stroke_fill=(30, 40, 70, 255)); save('z', im)
def card(name, w, h, bg, fg, lines, sizes, border=None):
    im = Image.new('RGBA', (w, h), bg); d = ImageDraw.Draw(im)
    if border: d.rectangle([5, 5, w-6, h-6], outline=border, width=8)
    y = h/(len(lines)+1)
    for i, (t, sz) in enumerate(zip(lines, sizes)): d.text((w/2, y*(i+1)), t, font=font(sz), fill=fg, anchor='mm')
    save(name, im)
card('tag', 256, 100, (255, 247, 216, 255), (192, 40, 40, 255), ['RESERVED'], [44], (176, 48, 48, 255))
card('overdue', 256, 100, (255, 255, 255, 255), (208, 32, 32, 255), ['OVERDUE'], [50], (208, 32, 32, 255))
card('monitor', 256, 128, (16, 58, 106, 255), (255, 255, 255, 255), ['MADISON', '214', 'BOOKS OVERDUE'], [22, 58, 20])
card('sign_silence', 256, 96, (244, 240, 224, 255), (34, 34, 34, 255), ['SILENCE'], [46], (34, 34, 34, 255))
card('sign_exit', 256, 96, (31, 157, 74, 255), (255, 255, 255, 255), ['EXIT'], [58], (255, 255, 255, 255))
card('sign_returns', 256, 96, (46, 111, 208, 255), (255, 255, 255, 255), ['RETURNS'], [40])
im = Image.new('RGBA', (128, 1024), (255, 255, 255, 255)); d = ImageDraw.Draw(im); d.text((64, 44), 'RECEIPT', font=font(24), fill=(51, 51, 51, 255), anchor='mm')
for i in range(22): d.rectangle([22, 80+i*34, 106, 88+i*34], fill=(70, 70, 70, 255))
d.text((64, 960), '214 BOOKS', font=font(22), fill=(208, 32, 32, 255), anchor='mm'); save('receipt', im)
print('assets', {c: len(v) for c, v in specs.items()})
