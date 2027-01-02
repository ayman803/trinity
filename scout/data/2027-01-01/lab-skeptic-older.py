#!/usr/bin/env python3
"""Second look at line A with OTHER games: every older pool file in which a Trinity build met the usual five at 10+0.1, 60+0.6, 300+3
or 40/300 (not the lab's #36 to #49). Gap at the slow clock = c x gap at 10+0.1 + d, as in lab-repeat.py. d = her own loss.
    python3 lab-skeptic-older.py <test-results folder>"""
import re,sys,glob,os,random,importlib.util
h=os.path.dirname(os.path.abspath(__file__));s=importlib.util.spec_from_file_location('r',h+'/lab-repeat.py');R=importlib.util.module_from_spec(s);s.loader.exec_module(R)
SAME={'base-1222-shared':'freeze-1.2','base-1222':'freeze-1.2','main':None}
G={};used={}
for f in glob.glob(sys.argv[1]+'/pool-*.txt'):
    n=re.search(r'pool-(\d+)',f)[1]
    if 36<=int(n)<=53:continue
    x=open(f,encoding='utf-8').read();m=re.search(r"Test: '([^']+)' against '([^']+)'",x)
    if not m or 'five rated engines' not in x:continue
    t=re.search(r' tc ([^,]+),',x)[1];b=re.search(r'^Bench: base (\S+); candidate (\S+)',x,re.M)
    for i,w in((1,0),(0,3)):
        k=(b.groups()[i==0],t) if b else None
        if not k:continue
        used.setdefault(k,set()).add((int(n),m.groups()[i]))
        for o,*v in re.findall(r'^vs (\S+?): base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M):
            o=re.split(r'[-_]',o)[0];a=G.setdefault(k,{}).setdefault(o,[0]*3);G[k][o]=[p+int(q) for p,q in zip(a,v[w:w+3])]
r=random.Random(4)
for b in sorted({k[0] for k in G}):
    A=G.get((b,'10+0.1'))
    for t in('60+0.6','300+3','40/300'):
        B=G.get((b,t))
        if not A or not B or min(sum(v) for v in B.values())<150:continue
        N=len(set(A)&set(B))
        import math
        g=lambda X,k,f=tuple:-R.elo(*f(X[k]));K=sorted(set(A)&set(B));c,d=R.fit([(g(A,k),g(B,k)) for k in K])
        Q=[R.fit([(g(A,k,lambda *v:R.red(v[0],r)),g(B,k,lambda *v:R.red(v[0],r))) for k in K]) for _ in range(1500)];sd=lambda i:1.96*math.sqrt(sum((q[i]-sum(z[i] for z in Q)/1500)**2 for q in Q)/1500)
        print(f"bench {b} {sorted({n for _,n in used[(b,t)]})} 10+0.1 -> {t}: {sum(map(sum,A.values()))} and {sum(map(sum,B.values()))} games; c {c:.2f} +/- {sd(0):.2f}, her own loss d {d:+.0f} +/- {sd(1):.0f}")
        print('     '+', '.join(f'{k.split(chr(45))[0]} {g(A,k):+.0f}->{g(B,k):+.0f}' for k in K))
