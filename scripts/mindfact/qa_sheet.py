import sys, glob
from PIL import Image, ImageDraw
fs = sorted(glob.glob(sys.argv[1]+'/qa_*.png')); w, h = 216, 384; cols = 6; rows = (len(fs)+cols-1)//cols
c = Image.new('RGB', (w*cols, h*rows))
for i, f in enumerate(fs):
    im = Image.open(f).convert('RGB').resize((w, h)); ImageDraw.Draw(im).text((4, 4), str(i), fill=(255, 255, 0)); c.paste(im, ((i % cols)*w, (i//cols)*h))
c.save(sys.argv[2]); print('qa frames', len(fs))
