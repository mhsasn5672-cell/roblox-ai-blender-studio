import sys, os, glob
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]; os.makedirs(dst, exist_ok=True)
for f in sorted(glob.glob(os.path.join(src, '*', '*.png'))):
    im = Image.open(f).convert('RGB'); im.thumbnail((540, 960)); im.save(os.path.join(dst, os.path.basename(os.path.dirname(f))+'_'+os.path.basename(f)[:-4]+'.jpg'), quality=90)
