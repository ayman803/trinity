"""Step 3 of the new ruler, recomputed for the referee's line of 1 January 2027, 4:10 pm: three pairs, the same SEVEN opponents
(usual five, SlowChess, Seer), 800 games a version; passed if the mean of the three misses is within 10 and each is within 30.
No game. CCRL 40/15 complete list as read 1 January 2027, one core."""
import math,random
el=lambda p:400*math.log10(p/(1-p));sc=lambda d:1/(1+10**(-d/400))
R={'akimbo':3473,'Patricia':3487,'Bread':3519,'Prune':3543,'Hobbes':3610,'SlowChess':3472,'Seer':3487,'Alexandria 9.1.0':3606}
PAIR={'rofChade 3.0 to 3.1':(3463,6,3525,7),'RubiChess 20220223 to 20240112':(3461,9,3561,7),'Alexandria 5.0 to 9.1.0':(3509,9,3606,12)}
def side(r,O):return el(sum(sc(r-R[o]) for o in O)/len(O))
SEVEN=[o for o in R if o!='Alexandria 9.1.0'];EIGHT=list(R)
K=400/math.log(10);VS=.23      # variance of a slow game as a share of p(1-p), from our 40/300 games (step2-margins.py)
def margin(a,b,O,n):
    v=0
    for r in(a,b):
        q=[sc(r-R[o]) for o in O];P=sum(q)/len(q);v+=VS*sum(p*(1-p) for p in q)/len(q)/n*(K/(P*(1-P)))**2
    return 1.96*math.sqrt(v)
T=[]
for n,(a,ma,b,mb) in PAIR.items():
    t=side(b,SEVEN)-side(a,SEVEN);T.append((t,math.hypot(ma,mb)))
    print(f'{n}: CCRL {b-a:+d} +/- {math.hypot(ma,mb):.0f}; as the pool test reads it: seven opponents {t:+.1f}, (eight: {side(b,EIGHT)-side(a,EIGHT):+.1f}); scores {100*sc(side(a,SEVEN)):.0f}% and {100*sc(side(b,SEVEN)):.0f}%; our margin at 800 games a version {margin(a,b,SEVEN,800):.1f}')
rng=random.Random(8);G=lambda s:rng.gauss(0,s/1.96);C7=9.5*math.sqrt(8/7)
def odds(line,pairs,n=800,bias=0,share=1,m=13.4,N=40000):
    k=0
    for _ in range(N):
        d=[bias+(share-1)*g+G(m*math.sqrt(800/n))+G(C7)+G(c) for g,c in pairs];k+=line(d)
    return 100*k/N
L=lambda d:abs(sum(d)/len(d))<=10 and all(abs(x)<=30 for x in d)
print(f'\nChance to PASS in 100, three pairs, seven opponents (margin for the choice of opponents {C7:.1f})')
print('games a version | true | 10 high | 15 high | 20 high | 30 high | 10 low | 20 low | gaps a third too big')
for n in(800,1200):print(f'{n:6d} | '+' | '.join(f'{odds(L,T,n,b,s):.0f}' for b,s in((0,1),(10,1),(15,1),(20,1),(30,1),(-10,1),(-20,1),(0,1.33))))
print('if our own margin were 16 instead of 13.4: true %.0f, 20 high %.0f'%(odds(L,T,m=16),odds(L,T,bias=20,m=16)))
