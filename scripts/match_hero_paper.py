#!/usr/bin/env python3
"""Colour-match only the bright paper pixels of BCOTN's approved homepage image.

The artwork, blue/purple/pink blocks, and marble statue are copied from source
pixels; no image generation, resizing, filtering, or retouching is performed.
"""
from pathlib import Path
import numpy as np
from PIL import Image
import pillow_avif  # noqa: F401: registers AVIF decoder

root=Path(__file__).resolve().parents[1]
src=root/'bcotn-approved-composition-v139.avif'
dst=root/'bcotn-approved-composition-v140.png'
im=Image.open(src).convert('RGB')
a=np.asarray(im,dtype=np.float32)
height,width=a.shape[:2]
# Characterise the paper using clean patches away from the statue and colour blocks.
patches=np.concatenate([a[0:height//10,0:width//8].reshape(-1,3),
                        a[0:height//10,7*width//8:width].reshape(-1,3),
                        a[height-height//10:height,0:width//9].reshape(-1,3),
                        a[height-height//10:height,8*width//9:width].reshape(-1,3)])
source_paper=np.median(patches,axis=0)
# Measured from the RIGHT SIDE of the user's screenshot (the website canvas).
target_paper=np.array([241.,234.,240.],dtype=np.float32)
delta=target_paper-source_paper

# Protect all image artwork and statue, including edges.
# Paper is pale near-neutral pink; sculpture is much darker, and blocks colourful.
dist=np.sqrt(np.sum((a-source_paper)**2,axis=2))
bright=np.min(a,axis=2)
chromatic=np.max(a,axis=2)-np.min(a,axis=2)
# Soft weight only where pixels are unambiguously paper-coloured.
weight=np.clip((44.-dist)/23.,0.,1.)
weight*=np.clip((bright-211.)/20.,0.,1.)
weight*=np.clip((25.-chromatic)/10.,0.,1.)
# Do not alter the colour blocks, even at their bright extreme corners:
# protection based on the original rectangular artwork geometry.
# At width 900: blue and wide purple blocks occupy the central portion.
Y,X=np.indices((height,width))
# Reference design: blue upper box x ~ .18 to .52, y ~ .08 to .52
# and wide violet-to-pink box x ~ .06 to .93, y ~ .27 to .89.
inside_blue=(X>=width*.18)&(X<width*.53)&(Y>=height*.075)&(Y<height*.53)
inside_purple=(X>=width*.06)&(X<width*.935)&(Y>=height*.27)&(Y<height*.895)
weight[inside_blue|inside_purple]=0
out=np.uint8(np.clip(a+weight[...,None]*delta,0,255).round())
Image.fromarray(out,'RGB').save(dst,optimize=True)
print('Source dimensions:',width,height)
print('Source paper median:',source_paper.tolist())
print('Website target paper:',target_paper.tolist())
print('Applied colour correction:',delta.tolist())
print('Paper pixels corrected:',int((weight>.4).sum()))
print('Output:',dst, dst.stat().st_size)
