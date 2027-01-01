"""The new ruler (docs/new-ruler.md): time a game, games a run, and how often a good or a faulty ruler passes the known answers.
Run from the repository's folder. No game of the new ruler is used: times come from her CCRL games at 12 minutes + 8 seconds."""
import re,glob,random,math,statistics as st
T=[]
for f in sorted(glob.glob('games/ccrl/**/*.pgn',recursive=True)):
    for g in re.split(r'(?=\[Site )',open(f,errors='ignore').read()):
        if '[Result' not in g:continue
        t=[int(x) for x in re.findall(r'\{\([^}]*?\)\s*[-+]?[#M\d.]+/\d+\s+(\d+)\s*\}',g[g.rfind(']\n')+2:].replace('\n',' '))]
        if len(t)>20:T.append(sum(t)/60)
T.sort();rng=random.Random(4);print(f'{len(T)} CCRL games at 12+8: mean {st.mean(T):.0f} minutes, 90% under {T[int(.9*len(T))]:.0f}, longest {T[-1]:.0f}')
print('\nGames in one job (3 at a time, 12 minutes to set up, stopped at 350)')
for n in(16,20,24,28):
    L=[]
    for _ in range(4000):
        s=[12]*3
        for _ in range(n):i=s.index(min(s));s[i]+=rng.choice(T)*1.05   # 5% for starting programs and slower ends
        L.append(max(s))
    L.sort();print(f'  {n} games: usually {L[2000]:.0f} minutes, over the limit {100*sum(x>350 for x in L)/4000:.1f}% of jobs; on 5 machines 3,200 games take {3200/(5*n)*L[3200]/60/24:.1f} days, on 15 {3200/(15*n)*L[3200]/60:.0f} hours')
G=lambda s:rng.gauss(0,s/1.96)
def play(n,bias,share=1.,pairs=((58.9,9.2),(94.9,11.4)),choice=9.5):
    """our gap less CCRL's gap (on the pool's scale) for each pair; margins: 13.4 at 800 games a version, 9.5 for the choice of eight opponents, CCRL's own"""
    return [bias+(share-1)*g+G(13.4*math.sqrt(800/n))+G(choice)+G(c) for g,c in pairs]
L1=lambda d:all(abs(x)<=15 for x in d) and not all(x>=10 for x in d)
L2=lambda d:abs(sum(d)/len(d))<=12 and all(abs(x)<=30 for x in d)
L3=lambda d:abs(sum(d)/len(d))<=10 and all(abs(x)<=30 for x in d)
P3=((58.9,9.2),(94.9,11.4),(92.1,15.0))
print('\nChance to PASS the known answers, in 100')
print('games a version | reads true | 10 too high | 20 too high | 30 too high | every gap a third too big')
for nm,f,pr in(('as written: each within 15, not both 10 or more high',L1,None),('mean within 12, each within 30',L2,None),('three pairs, mean within 10, each within 30',L3,P3)):
    print(nm)
    for n in(800,1200,1600,2400):
        r=[]
        for b,s in((0,1),(10,1),(20,1),(30,1),(0,1.3)):
            k=dict(pairs=pr) if pr else {};r.append(100*sum(f(play(n,b,s,**k)) for _ in range(20000))/20000)
        print(f'  {n:5d} | '+' | '.join(f'{x:.0f}' for x in r))
