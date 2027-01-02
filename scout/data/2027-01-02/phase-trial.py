#!/usr/bin/env python3
"""The lab, exam 3 (phases): what it can see, on made-up games, before any real one (Scout, 2 January 2027).

Three sets of starting positions (opening, middlegame, ending); in each, four engines (1.2.1, rofChade 3.1, RubiChess 20240112, Alexandria 9.1.0)
play the usual five, n games a pairing. One strength an engine and phase is fitted (lab-read.py's fit). For a phase P:
   gap in P = c x mean gap in the other two + d        gap = engine less Trinity, over the eight other engines
c: endings are drawn more, so gaps shrink. d: what an equal engine gains on her in P: her own loss there.
LINE: d is 20 or more and clear of a margin widened for three looks (2.4 in place of 1.96). Every engine has its own taste for phases (sd below)."""
import sys,os,math,random,importlib.util
from multiprocessing import Pool
h=os.path.dirname(os.path.abspath(__file__));s=importlib.util.spec_from_file_location('L',h+'/../2026-12-31/lab-read.py');L=importlib.util.module_from_spec(s);s.loader.exec_module(L)
S=dict(akimbo=-145,Patricia=-122,Bread=-108,Prune=-52,Hobbes=104,rofChade=-98,RubiChess=-6,Alexandria=112,main=0)   # fast games, #42 to #49, #57, #58
OPP=('akimbo','Patricia','Bread','Prune','Hobbes');PL=('main','rofChade','RubiChess','Alexandria')
C=dict(opening=1.0,middle=.9,ending=.6);DR=dict(opening=.58,middle=.60,ending=.72)
def cd(x,y):
    K=list(x);n=len(K);mx=sum(x.values())/n;my=sum(y.values())/n;c=sum((x[k]-mx)*(y[k]-my) for k in K)/sum((x[k]-mx)**2 for k in K);return c,my-c*mx
def one(a):
    seed,n,phase,w,taste=a;r=random.Random(seed);G={}
    for p in C:
        st={e:C[p]*v+(r.gauss(0,taste) if e!='main' else 0) for e,v in S.items()};st['main']-=w if p==phase else 0;M={}
        for e in PL:
            for o in OPP:
                q=1/(1+10**((st[o]-st[e])/400));d=min(DR[p],1.9*min(q,1-q));M[(e,o)]=L.redraw([n*(q-d/2),n*(1-q-d/2),n*d],r)
        f=L.fit(M);G[p]={e:f[e]-f['main'] for e in S if e!='main'}
    out=[]
    for p in C:
        o=[q for q in C if q!=p];out.append(cd({e:(G[o[0]][e]+G[o[1]][e])/2 for e in G[p]},G[p]))
    return out
if __name__=='__main__':
    sd=lambda v:math.sqrt(sum((x-sum(v)/len(v))**2 for x in v)/len(v));N=240
    with Pool(4) as P:
        for taste in(0,12):
            for n in(420,840):
                base=P.map(one,[(i,n,'ending',0,taste) for i in range(N)],chunksize=20);m=[sd([b[k][1] for b in base]) for k in range(3)]
                fa=sum(any(b[k][1]>=20 and b[k][1]>2.4*m[k] for k in range(3)) for b in base)/N
                print(f'{n} games a pairing, taste {taste}: margins (three looks) '+', '.join(f'{p} {2.4*m[k]:.0f}' for k,p in enumerate(C))+f'; ending c {sum(b[2][0] for b in base)/N:.2f}; false alarm in any phase {100*fa:.0f} in 100')
                for p in('middle','ending'):
                    for w in(20,30,40):
                        k=list(C).index(p);R=P.map(one,[(1000+i,n,p,w,taste) for i in range(N)],chunksize=20);print(f'    {p} {w} weaker: read {sum(b[k][1] for b in R)/N:+.0f}; line met {100*sum(b[k][1]>=20 and b[k][1]>2.4*m[k] for b in R)/N:.0f} in 100')
