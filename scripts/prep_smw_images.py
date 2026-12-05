"""Clean up Sports Media Watch chart images for OCR: keep the white text, drop the page background, enlarge 2x.
Usage: python prep_smw_images.py <image_dir> <out_dir>   (then scripts/ocr_image.ps1 on each, see the README)"""
import sys,os,numpy as np
from PIL import Image
src,dst=sys.argv[1:3]
for f in sorted(os.listdir(src)):
    if not f.endswith('.png'): continue
    a=np.asarray(Image.open(os.path.join(src,f)).convert('RGB')).astype(int)
    m=(a.min(2)>200)&((a.max(2)-a.min(2))<40)   # white-ish text
    # drop long white runs (page background) row by row
    out=m.copy()
    for y in range(m.shape[0]):
        r=m[y];
        if not r.any(): continue
        d=np.diff(np.r_[0,r.astype(int),0]);s=np.where(d==1)[0];e=np.where(d==-1)[0]
        for i,j in zip(s,e):
            if j-i>80: out[y,i:j]=False
    img=Image.fromarray(np.where(out,0,255).astype('uint8'))
    sc=2 if max(img.size)*2<=9000 else 1
    if sc>1: img=img.resize((img.size[0]*sc,img.size[1]*sc),Image.LANCZOS)
    img.save(os.path.join(dst,f))
print('done')
