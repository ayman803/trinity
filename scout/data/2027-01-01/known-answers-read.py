#!/usr/bin/env python3
"""The new ruler, step 3 (docs/new-ruler.md): does it get known answers right? Fixed before any game (Scout, 1 January 2027, 4:30 pm).

    python3 known-answers-read.py <test-results folder>

Three pairs of outside engines, 720+8, each version against the same SEVEN opponents, about 800 games a version. The referee's line,
1 January 2027, 4:10 pm: PASSED if the mean of the three misses (our gap less CCRL's) is within 10 and each is within 30.
Targets: CCRL's ratings of 1 January 2027 turned into the pool test's way of adding up (known-answers-odds.py); not changed later.
No score is printed until all three pairs are complete: 760 games a version, 100 against each opponent, under 1 fault in 1,000."""
import glob,math,os,re,sys
SEVEN=('akimbo','Patricia','Bread','Prune','Hobbes','SlowChess','Seer')
PAIRS={('engine:rofChade-3.1','engine:rofChade-3.0'):61.0,('engine:RubiChess-20240112','engine:RubiChess-20220223'):98.3,('engine:Alexandria-9.1.0','engine:Alexandria-5.0'):95.3}
TRIALS=()   # names of machinery trials at 720+8, if any: never counted
sc=lambda v:sum((w+d/2)/(w+l+d) for w,l,d in v)/len(v);el=lambda p:400*math.log10(p/(1-p))
G={p:{} for p in PAIRS};F={p:[0,0] for p in PAIRS}
for f in sorted(glob.glob(os.path.join(sys.argv[1],'pool-*.txt'))):
    if os.path.basename(f) in TRIALS:continue
    x=open(f,encoding='utf-8').read();m=re.search(r"Test: '([^']+)' against '([^']+)'",x);p=m and m.groups()
    if p not in PAIRS or 'tc 720+8' not in x or int(re.search(r'on each of (\d+) Windows machines',x)[1])<100:continue   # small runs are trials
    if 'early-draw rule was OFF' not in x or 'hash 256' not in x:sys.exit(f'{os.path.basename(f)}: other settings (hash, early draws), not read')
    for o,*v in re.findall(r'^vs (\S+?): base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M):
        k=next((s for s in SEVEN if o.startswith(s)),None)
        if k:G[p][k]=[a+int(b) for a,b in zip(G[p].get(k,[0]*6),v)]
    g=re.search(r"^Games in the match program's logs: (\d+)",x,re.M);F[p][1]+=int(g[1])
    for a in re.findall(r'^Faults(?!: none).*',x,re.M):F[p][0]+=sum(map(int,re.findall(r': (\d+)',a)))
ok=True
for p in PAIRS:
    n=sum(sum(v[:3]) for v in G[p].values());low=min((sum(v[:3]) for v in G[p].values()),default=0)
    print(f'{p[0][7:]} over {p[1][7:]}: {n} games a version, {len(G[p])} of 7 opponents, faults {F[p][0]} in {F[p][1]} games')
    ok&=n>=760 and len(G[p])==7 and low>=100 and F[p][0]*1000<max(1,F[p][1])
if not ok:sys.exit('NOT READ: all three pairs must be complete first')
M=[]
for p,t in PAIRS.items():
    a=[v[:3] for v in G[p].values()];b=[v[3:] for v in G[p].values()];g=el(sc(b))-el(sc(a));v=0
    for s in(a,b):
        P=sc(s);N=sum(map(sum,s));W=sum(q[0] for q in s)/N;D=sum(q[2] for q in s)/N;v+=(W+D/4-P*P)/N*(400/math.log(10)/(P*(1-P)))**2
    M.append(g-t);print(f'  {p[0][7:]}: our gap {g:+.1f} +/- {1.96*math.sqrt(v):.1f}, CCRL {t:+.1f}, miss {g-t:+.1f}')
m=sum(M)/3;w=max(map(abs,M));print(f'mean miss {m:+.1f} (within 10), largest {w:.1f} (within 30): '+('PASSED' if abs(m)<=10 and w<=30 else 'NOT PASSED')+'\nA pass still allows a ruler that reads about 10 too high: quote the low end.')
