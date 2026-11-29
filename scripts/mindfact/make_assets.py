"""Generates face-atlas PNGs and surface textures (Pillow). Run before Blender.
usage: python3 make_assets.py <out_dir> [specs.json]   (specs: {char: {skin:'#hex', faces:[{eyes,mouth,...}]}})"""
import json, math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter
K = 2; SZ = 256
def hx(h, a=255):
    h = h.lstrip('#'); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
class D:
    def __init__(s): s.im = Image.new('RGBA', (SZ*K, SZ*K), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def e(s, cx, cy, rx, ry, fill=None, out=None, w=0):
        s.d.ellipse([(cx-rx)*K, (cy-ry)*K, (cx+rx)*K, (cy+ry)*K], fill=fill, outline=out, width=int(w*K))
    def arc(s, cx, cy, rx, ry, a0, a1, w, col):
        s.d.arc([(cx-rx)*K, (cy-ry)*K, (cx+rx)*K, (cy+ry)*K], math.degrees(a0), math.degrees(a1), fill=col, width=int(w*K))
    def ln(s, pts, w, col):
        s.d.line([(x*K, y*K) for x, y in pts], fill=col, width=int(w*K), joint='curve')
        for x, y in (pts[0], pts[-1]): s.e(x, y, w/2, w/2, fill=col)
    def rect(s, x0, y0, x1, y1, fill=None, out=None, w=0, r=0):
        s.d.rounded_rectangle([x0*K, y0*K, x1*K, y1*K], radius=r*K, fill=fill, outline=out, width=int(w*K))
    def poly(s, pts, fill): s.d.polygon([(x*K, y*K) for x, y in pts], fill=fill)
    def out(s): return s.im.resize((SZ, SZ), Image.LANCZOS)
BLK = (17, 17, 17, 255); WHT = (255, 255, 255, 255)
def draw_face(sp, skin='#f0c8a0'):
    g = D(); eyes = sp.get('eyes', 'normal'); mouth = sp.get('mouth', 'smile'); ex = [88, 168]; ey = 104; my = 176; mx = 128
    brow = hx(sp.get('brow', '#2a1a10'))
    if sp.get('blush'):
        for x in (60, 196): g.e(x, 146, 20, 11, fill=(240, 90, 110, 115))
    if sp.get('flush'):
        for x in (58, 198): g.e(x, 150, 36, 21, fill=(235, 55, 70, 150))
        g.e(128, 134, 30, 13, fill=(235, 55, 70, 90))
    ang = eyes in ('angry', 'anime_angry')
    for i, x in enumerate(ex):
        L = i == 0; bw = 11 if ang else 7
        if ang: g.ln([(x-24, ey-52 if L else ey-30), (x+24, ey-30 if L else ey-52)], bw, brow)
        elif eyes == 'worry': g.ln([(x-22, ey-40 if L else ey-56), (x+22, ey-56 if L else ey-40)], bw, brow)
        elif eyes == 'wide': g.ln([(x-22, ey-52), (x+22, ey-52)], bw, brow)
        else: g.ln([(x-20, ey-38), (x+20, ey-38)], bw, brow)
    sk = hx(skin)
    for x in ex:
        if eyes in ('normal', 'angry'):
            g.e(x, ey, 11, 17, fill=BLK); g.e(x+3, ey-6, 4, 4, fill=WHT)
        elif eyes in ('wide', 'worry'):
            g.e(x, ey, 26, 26, fill=WHT, out=BLK, w=6); g.e(x+sp.get('look', 0), ey, 8, 8, fill=BLK)
        elif eyes == 'closed': g.arc(x, ey-8, 15, 15, 0.15*math.pi, 0.85*math.pi, 8, BLK)
        elif eyes == 'happy': g.arc(x, ey+10, 15, 15, 1.15*math.pi, 1.85*math.pi, 8, BLK)
        elif eyes == 'squint': g.ln([(x-16, ey), (x+16, ey)], 9, BLK)
        elif eyes in ('anime', 'anime_angry'):
            g.e(x, ey+2, 24, 28, fill=WHT)
            c0 = hx(sp.get('iris0', '#7a3a10')); c1 = hx(sp.get('iris1', '#f0b040'))
            for k in range(24):
                t = k/23; c = tuple(int(c0[j]+(c1[j]-c0[j])*t) for j in range(3))+(255,)
                yy = ey-19+k*1.9; hw = 17*math.sqrt(max(0, 1-((yy-(ey+4))/23)**2)); g.rect(x+1-hw, yy, x+1+hw, yy+2.1, fill=c)
            g.e(x+1, ey+3, 8, 12, fill=(26, 12, 8, 255)); g.e(x-6, ey-8, 6.5, 6.5, fill=WHT); g.e(x+7, ey+12, 3.2, 3.2, fill=WHT)
            g.arc(x, ey+2, 24, 28, 1.05*math.pi, 1.95*math.pi, 8, (21, 10, 6, 255)); s = 1 if x > 128 else -1
            g.ln([(x+s*20, ey-14), (x+s*34, ey-22)], 6, (21, 10, 6, 255))
        elif eyes == 'halflid':
            g.e(x, ey+4, 11, 13, fill=BLK); g.e(x+3, ey+1, 3, 3, fill=WHT); g.rect(x-22, ey-24, x+22, ey, fill=sk); g.ln([(x-17, ey-1), (x+17, ey-1)], 7, BLK)
        elif eyes == 'side':
            g.e(x, ey, 17, 20, fill=WHT, out=BLK, w=5); g.e(x+sp.get('look', 9), ey+2, 8, 8, fill=BLK)
    if sp.get('glasses'):
        gy = ey+sp.get('gdy', 0)
        for x in ex: g.e(x, gy, 30, 30, out=(34, 34, 34, 255), w=6)
        g.ln([(118, gy), (138, gy)], 6, (34, 34, 34, 255))
    if sp.get('mask'):
        g.rect(40, ey-30, 216, ey+22, fill=BLK)
    M = mouth
    if M == 'smile': g.arc(mx, my-16, 34, 34, 0.2*math.pi, 0.8*math.pi, 8, BLK)
    elif M == 'smirk': g.arc(mx+14, my-10, 28, 28, 0.15*math.pi, 0.7*math.pi, 8, BLK)
    elif M == 'grin': g.d.pieslice([(mx-44)*K, (my-64)*K, (mx+44)*K, (my+24)*K], 0, 180, fill=WHT, outline=BLK, width=8*K)
    elif M == 'open': g.e(mx, my+4, 26, 24, fill=BLK); g.e(mx, my+16, 16, 9, fill=(212, 68, 68, 255))
    elif M == 'scream': g.e(mx, my+10, 40, 46, fill=BLK); g.e(mx, my+32, 26, 14, fill=(212, 68, 68, 255))
    elif M == 'o': g.e(mx, my+4, 13, 17, fill=BLK)
    elif M == 'flat': g.ln([(mx-26, my), (mx+26, my)], 8, BLK)
    elif M == 'frown': g.arc(mx, my+26, 30, 30, 1.2*math.pi, 1.8*math.pi, 8, BLK)
    elif M == 'snore': g.e(mx, my+8, 30, 34, fill=BLK); g.e(mx, my+24, 18, 10, fill=(204, 51, 51, 255))
    elif M == 'sneer': g.ln([(mx-28, my+2), (mx-5, my+6), (mx+30, my-14)], 8, BLK)
    elif M == 'teeth':
        g.rect(mx-42, my-16, mx+42, my+20, fill=WHT, out=BLK, w=8, r=8)
        for k in range(-2, 3): g.ln([(mx+k*16, my-16), (mx+k*16, my+20)], 4, BLK)
    elif M == 'pout': g.arc(mx, my+22, 20, 20, 1.15*math.pi, 1.85*math.pi, 8, BLK)
    elif M == 'wobble': g.ln([(mx+k, my+14+math.sin(k*0.32)*6) for k in range(-30, 31, 3)], 8, BLK)
    if sp.get('stache'): 
        c = hx(sp.get('stacheC', '#3a2515')); g.e(mx-26, my-24, 30, 13, fill=c); g.e(mx+26, my-24, 30, 13, fill=c)
    if sp.get('sweat'):
        for x, y in ((34, 60), (222, 86)): g.poly([(x, y-16), (x+12, y+4), (x, y+14), (x-12, y+4)], (127, 208, 255, 255)); g.e(x, y+5, 12, 10, fill=(127, 208, 255, 255))
    return g.out()
def key(sp): return json.dumps({k: v for k, v in sorted(sp.items())}, sort_keys=True)
def build_atlas(char, skin, faces, outdir):
    n = len(faces); cols = max(1, math.ceil(math.sqrt(n))); rows = math.ceil(n/cols); at = Image.new('RGBA', (cols*SZ, rows*SZ), (0, 0, 0, 0)); idx = {}
    for i, sp in enumerate(faces):
        im = draw_face(sp, skin); at.paste(im, ((i % cols)*SZ, (i//cols)*SZ)); idx[key(sp)] = [i % cols, i//cols]
    p = os.path.join(outdir, f'face_{char}.png'); at.save(p); return {'png': p, 'cols': cols, 'rows': rows, 'idx': idx}
def tex(name, outdir, fn, size=512):
    im = Image.new('RGB', (size, size)); fn(ImageDraw.Draw(im), im, size); im.save(os.path.join(outdir, name+'.png'))
def noise(im, amt, seed=1):
    r = random.Random(seed); px = im.load(); w, h = im.size
    for _ in range(w*h//6):
        x, y = r.randrange(w), r.randrange(h); c = px[x, y]; d = int(r.uniform(-amt, amt)); px[x, y] = tuple(max(0, min(255, v+d)) for v in c)
def mk_wood(d, im, s):
    r = random.Random(3); rows = 8
    for i in range(rows):
        l = r.uniform(.78, 1.02); d.rectangle([0, i*s//rows, s, (i+1)*s//rows], fill=(int(176*l), int(120*l), int(70*l)))
        d.rectangle([0, i*s//rows, s, i*s//rows+3], fill=(70, 40, 18)); c = r.randrange(s); d.rectangle([c, i*s//rows, c+3, (i+1)*s//rows], fill=(70, 40, 18))
        for k in range(5): y0 = i*s//rows+6+k*9; d.line([(0, y0), (s, y0+r.randint(-4, 4))], fill=(int(150*l), int(100*l), int(58*l)), width=1)
    noise(im, 8)
def mk_carpet(d, im, s): d.rectangle([0, 0, s, s], fill=(150, 62, 70)); noise(im, 26, 2)
def mk_wall(d, im, s): d.rectangle([0, 0, s, s], fill=(236, 222, 186)); noise(im, 9, 4)
def mk_tile(d, im, s):
    d.rectangle([0, 0, s, s], fill=(232, 228, 220))
    for i in range(0, s+1, s//4): d.line([(i, 0), (i, s)], fill=(150, 150, 150), width=3); d.line([(0, i), (s, i)], fill=(150, 150, 150), width=3)
    noise(im, 8, 5)
def mk_blue(d, im, s): d.rectangle([0, 0, s, s], fill=(150, 176, 216)); noise(im, 20, 6)
if __name__ == '__main__':
    out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
    for n, f in (('wood', mk_wood), ('carpet', mk_carpet), ('wall', mk_wall), ('tile', mk_tile), ('blue', mk_blue)): tex(n, out, f)
    maps = {}
    if len(sys.argv) > 2:
        for ch, v in json.load(open(sys.argv[2])).items(): maps[ch] = build_atlas(ch, v['skin'], v['faces'], out)
    json.dump(maps, open(os.path.join(out, 'faces.json'), 'w'))
    print('assets ok', list(maps))
