#!/usr/bin/env python3
"""The lab's line A, a skeptic's second look (made AFTER the two readings, so it cannot replace them).

    python3 lab-skeptic.py <test-results folder>

If slow games only SHRINK every gap, engines below Trinity come closer and so do engines above her.
If she makes less of extra time, EVERY engine gains on her, also the stronger ones. So fit
   gap at the second clock = c x gap at the first clock + d      (gap = engine less Trinity)
c = general stretching or shrinking, d = what all engines gain on her at equal strength (her own loss).
CCRL ratings are not used. Margins 95%, 600 redraws."""
import sys,importlib.util,random,math,os
here=os.path.dirname(os.path.abspath(__file__))
sp=importlib.util.spec_from_file_location('lab',here+'/../2026-12-31/lab-read.py');L=importlib.util.module_from_spec(sp);sp.loader.exec_module(L)
def cd(x,y):
    K=sorted(x);n=len(K);mx=sum(x[k] for k in K)/n;my=sum(y[k] for k in K)/n
    c=sum((x[k]-mx)*(y[k]-my) for k in K)/sum((x[k]-mx)**2 for k in K);return c,my-c*mx
def gaps(s,K):return {k:s[k]-s['main'] for k in K}
def m(v):a=sum(v)/len(v);return 1.96*math.sqrt(sum((q-a)**2 for q in v)/len(v))
def run(F,name,a,b):
    A,B=L.load(F,a),L.load(F,b);rng=random.Random(11)
    K={x for k in A for x in k}&{x for k in B for x in k}-{'main'}
    boot=[(L.fit({k:L.redraw(v,rng) for k,v in A.items()}),L.fit({k:L.redraw(v,rng) for k,v in B.items()})) for _ in range(600)]
    sa,sb=L.fit(A),L.fit(B);print('\n'+name)
    for k in sorted(K,key=lambda k:sa[k]):
        print(f'  {k:20s} gap {sa[k]-sa["main"]:+5.0f} -> {sb[k]-sb["main"]:+5.0f}   gains on her {sb[k]-sb["main"]-sa[k]+sa["main"]:+4.0f} +/- {m([q[k]-q["main"]-p[k]+p["main"] for p,q in boot]):.0f}')
    for t,U in (('all engines',K),('without the two strong ones',K-set(L.STRONG))):
        c,d=cd(gaps(sa,U),gaps(sb,U));v=[cd(gaps(p,U),gaps(q,U)) for p,q in boot]
        print(f'  {t}: stretch c {c:.2f} +/- {m([x[0] for x in v]):.2f}; her own loss d {d:+.0f} +/- {m([x[1] for x in v]):.0f}')
F=sys.argv[1]
run(F,'2+0.02 -> 10+0.1',['47','48'],['49','42','43','44'])
run(F,'10+0.1 -> 40/300',['49','42','43','44'],['36','37','38','39','40','41'])
run(F,'2+0.02 -> 40/300',['47','48'],['36','37','38','39','40','41'])
