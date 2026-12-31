#!/usr/bin/env python3
"""Host arithmetic/counter controls for device-only fixtures. No GPU invocation."""
from fractions import Fraction as F
import struct
assert struct.calcsize('<4fff8s')==32
assert struct.calcsize('<4f2f8s4fi4s2ff12s')==80
def bayer(x,y):
 x%=8;y^=x
 return (y&1)*32+(x&1)*16+(y&2)*4+(x&2)*2+((y&4)>>1)+((x&4)>>2)
def unorm(v):return max(0,min(255,int(v*255+F(1,2))))
def color(i):return (F(17+(i*7)%83,128),F(13+(i*11)%89,128),F(19+(i*13)%79,128))
def weights(x):
 t=F(5,8)+F(1,1024)+F(1,2)*(2*(F(x)+F(1,2))/16-1)
 j=int(t*512);ratio=t*512-j
 return j,ratio
def render(swap):
 pixels=[];indices=set();dither=set()
 for y in range(16):
  for x in range(16):
   if not (4<=x<12 and 4<=y<12):pixels.append((0,0,0,0));continue
   j,ratio=weights(x);assert ratio==F(1,2);indices.add(j);indices.add(j+1)
   m=bayer(x,y);dither.add(m);noise=(F(m,64)-F(63,128))/64
   a=color(j);b=color(j+1)
   rgb=tuple(unorm(a[k]+(b[k]-a[k])*ratio+noise) for k in range(3))
   pixels.append((rgb[2],rgb[1],rgb[0],255) if swap else (*rgb,255))
 assert len(indices)==16 and max(indices)>256 and dither==set(range(64)) and sum(p[3]==255 for p in pixels)==64
 return pixels,sorted(indices)
a,indices=render(False);b,_=render(True)
assert a!=b and all(x[0]==y[2] and x[2]==y[0] and x[1]==y[1] and x[3]==y[3] for x,y in zip(a,b))
glyph=[(s,swap,(192 if not swap else 64) if s!=0 else (64 if not swap else 192)) for s in (-1,1,0,1) for swap in (0,1)]
assert [x[2] for x in glyph]==[192,64,192,64,64,192,192,64]
for d in ((0,255,0),(0,0,255),(255,255,255)):
 screen=tuple(255-(255-x)*(255-y)//255 for x,y in zip(d,(255,0,0)))
 multiply=tuple(x*y//255 for x,y in zip(d,(255,0,0)))
 assert screen==(255,d[1],d[2]) and multiply==(d[0],0,0) and screen!=multiply
print('HOST_REFERENCE_ONLY: Glyph 8 controls; Modern 513 storage rows, exact index range',min(indices),max(indices),'64 dither thresholds, two distinct images; FB 12 controls. No GPU execution.')
