#!/usr/bin/env python3
"""The lab, line A repeated on new openings (written 1 January 2027, before any of its games).

    python3 lab-repeat.py <test-results folder> <pool>,<pool>,...     the reading
    (a pool is a number, or a number with the third build's ending: 60-third-branch; never also 60-third-base, those are the same games)
    python3 lab-repeat.py trial                                       what it can see, on made-up games

Games: today's main (base-1226b, 1.2.1) against all TEN rated engines at 10+0.1 (new openings) and at 720+8 (the new ruler's own games),
both with hash 256, the balanced book and the early-draw rule off.
Each engine's gap to her at the two clocks:   gap at 720+8 = c x gap at 10+0.1 + d
c: slow games shrink every gap. d: what an engine exactly as strong as she is gains on her: her own loss.
LINE: d is +20 or more and clear of its margin: she makes less of extra time than other engines. Anything else: not shown.
Margins 95%, 2,000 redraws of the games and of WHICH ten engines were used. No CCRL rating is used."""
import sys,re,math,random
T='base-1226b';elo=lambda w,l,d:400*math.log10((w+d/2)/(l+d/2))
def fit(P):
    """P: list of (gap fast, gap slow)"""
    n=len(P);mx=sum(a for a,b in P)/n;my=sum(b for a,b in P)/n
    c=sum((a-mx)*(b-my) for a,b in P)/sum((a-mx)**2 for a,b in P);return c,my-c*mx
def red(v,r):
    n=sum(v);w,l=v[0]/n,v[1]/n
    W=min(n,max(1,r.gauss(n*w,math.sqrt(n*w*(1-w)))));q=l/(1-w)
    L=min(n-W,max(1,r.gauss((n-W)*q,math.sqrt(max(0,(n-W)*q*(1-q))))));return W,L,n-W-L
def read(A,B,r,N=2000):
    K=sorted(set(A)&set(B));g=lambda X,k,f=tuple:-elo(*f(X[k]))
    c,d=fit([(g(A,k),g(B,k)) for k in K]);Q=[]
    for _ in range(N):
        while True:
            S=[r.choice(K) for _ in K]
            if len(set(S))>=5:break
        Q.append(fit([(-elo(*red(A[k],r)),-elo(*red(B[k],r))) for k in S]))
    sd=lambda i:1.96*math.sqrt(sum((q[i]-sum(x[i] for x in Q)/N)**2 for q in Q)/N)
    return c,sd(0),d,sd(1)
def made(gap,n,dr,r):
    p=1/(1+10**(gap/400));p=min(.97,max(.03,p));D=min(dr,2*min(p,1-p)*.97);w=p-D/2
    return red((n*w,n*(1-w-D),n*D),r)
if __name__=='__main__':
    r=random.Random(12)
    if sys.argv[1]=='trial':
        G=dict(akimbo=-137,Patricia=-116,Bread=-106,Prune=-52,Hobbes=112,rofChade=-93,RubiChess=-1,Alexandria=111,SlowChess=-125,Seer=-105)
        print('made-up runs, 200 a row; 420 games an engine at 10+0.1, slow games an engine as shown; every engine has its own way with time (+/- 16)')
        for ns in(162,324):
            for true in(0,20,30,40):
                k=m=b=0
                for _ in range(200):
                    A={e:made(g,420,.58,r) for e,g in G.items()};B={e:made(.65*g+true+r.gauss(0,8),ns,.75,r) for e,g in G.items()}
                    c,mc,d,md=read(A,B,r,200);k+=d>=20 and d>md;m+=md;b+=d
                print(f'  {ns} slow games an engine, her own loss {true}: read on average {b/200:+.0f} +/- {m/200:.0f}; line met {k/2:.0f} in 100')
        sys.exit()
    C={'10+0.1':{},'720+8':{}};bad=0;tot=0
    if len({n.split('-')[0] for n in sys.argv[2].split(',')})<len(sys.argv[2].split(',')):sys.exit('the same run twice')
    for n in sys.argv[2].split(','):
        x=open(f'{sys.argv[1]}/pool-{n}.txt',encoding='utf-8').read();c,b=re.search(r"Test: '([^']+)' against '([^']+)'",x).groups()
        t=re.search(r' tc ([^,]+),',x)[1]
        if T not in(c,b) or t not in C:sys.exit(f'pool {n}: not {T} at 10+0.1 or 720+8')
        if 'hash 256' not in x or 'early-draw rule was OFF' not in x:sys.exit(f'pool {n}: both clocks need hash 256 and the early-draw rule off')   # referee, 1 January: one change at a time
        if t=='720+8' and int(re.search(r'on each of (\d+) Windows',x)[1])<100:sys.exit(f'pool {n}: a trial')
        be=re.search(r'^Bench: base (\S+); candidate (\S+)',x,re.M).groups()
        if be[c==T]!='783984':sys.exit(f'pool {n}: another build')
        for o,*v in re.findall(r'^vs (\S+?): base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M):
            w=list(map(int,v))[3*(c==T):][:3];C[t][o]=[p+q for p,q in zip(C[t].get(o,[0]*3),w)]
        tot+=int(re.search(r"^Games in the match program's logs: (\d+)",x,re.M)[1])
        for a in re.findall(r'^Faults(?!: none).*',x,re.M):bad+=sum(map(int,re.findall(r': (\d+)',a)))
    A,B=C.values()
    if len(set(A)&set(B))<10 or min(map(sum,A.values()))<380 or min(map(sum,B.values()))<150:sys.exit('NOT READ: needs all ten engines, 380 games each at 10+0.1 and 150 each at 720+8')
    if bad*1000>=tot:sys.exit('NOT READ: 1 fault in 1,000 games or more')
    c,mc,d,md=read(A,B,r)
    for k in sorted(A,key=lambda k:elo(*A[k]),reverse=True):print(f'  {k:22s} gap {-elo(*A[k]):+5.0f} -> {-elo(*B[k]):+5.0f}')
    print(f'shrinking c {c:.2f} +/- {mc:.2f}; her own loss d {d:+.0f} +/- {md:.0f}: '+('MET: she makes less of extra time than other engines' if d>=20 and d>md else 'not shown'))
