"""The extra layers, before any of it is built: what they brought on CCRL, the price of speed, a paper estimate of the speed.
No game. CCRL 40/15 complete list of 1 January 2027, one core. 53 points a doubling: our record, "a tenth less speed costs about 8" at 40/300."""
import math,random
V=[('Hobbes 1.0 to 2.1',3569,13,3585,12),('Alexandria 8.1.12 to 9.0.0',3598,11,3606,8),('Raphael 4.0 to 4.1.1',3556,17,3586,16),('Minke 6.0.0 to 7.0.0 (also king and output buckets)',3501,14,3576,15)]
for n,a,m,b,k in V:print(f'{n}: {b-a:+d} +/- {math.hypot(m,k):.0f}')
W=V[:3];print(f'first three, mean {sum(v[3]-v[1] for v in W)/3:+.0f} +/- {math.sqrt(sum(v[2]**2+v[4]**2 for v in W))/3:.0f}')
for l in(.05,.1,.15,.2,.25):
    p=53*math.log2(1/(1-l));print(f'{l:.0%} slower costs {p:.0f}; +15 at equal nodes leaves {15-p:+.0f}; for +10 after the cost she needs {p+10:.0f}')
now=2048/16*6;first=1024/32*2*7;dense=1024/4*2*3   # AVX2 steps: today's output layer; pairwise step; 1,024 inputs into 16
for z in(0,.5,.7,.85):
    t=first+dense*(1-z)+(z>0)*120+150;print(f'inputs that are zero and skipped {z:.0%}: last steps cost x{t/now:.1f}; speed {100/(.16*t/now+.84)-100:+.0f}%')
