#!/usr/bin/env python3
"""Prepare a sharper, Retina-resolution version of the approved homepage composition.

The approved composition is preserved, including colour grading and paper match.
We do not alter its statue or shapes. Native-source detail lost in the earlier
900-pixel export cannot be fully recovered by resampling.
"""
from pathlib import Path
from PIL import Image, ImageFilter

root=Path(__file__).resolve().parents[1]
src=root/'bcotn-approved-composition-v140.png'
dst=root/'bcotn-approved-composition-v141.png'
img=Image.open(src).convert('RGB')
assert img.size==(900,430),f'Unexpected previous artwork size: {img.size}'
# 2x-plus resolution, high quality resampling for Retina devices.
target=(1814,867)
img=img.resize(target,Image.Resampling.LANCZOS)
# Local contrast enhances edges without changing the pastel paper palette.
img=img.filter(ImageFilter.UnsharpMask(radius=1.05,percent=150,threshold=3))
img.save(dst,format='PNG',optimize=True)
assert Image.open(dst).size==target
print('Homepage artwork enhanced:',src.name,'→',dst.name,target)
