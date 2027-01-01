#!/usr/bin/env python3
"""The new ruler, step 2 (docs/new-ruler.md): release 1.2.0 over release 1.0.0 the way CCRL plays. Fixed before any game (Scout, 1 January 2027).

    python3 new-ruler-read.py <test-results folder>

Takes every pool file with freeze-1.2 against release-1.0.0 at 720+8. Refuses until each version has at least 800 games against
each group of five; until then it prints only how many games are in, no score. The three readings are the referee's, 1 January 2027:
1. all ten engines together: the answer, whatever it says;
2. the usual five here less the same five at 40/300 (+50.3 +/- 9.8): what CCRL's longer clock costs;
3. the usual five less the new five, both here: what our choice of opponents costs (with 12 more in the margin for the choice of any five)."""
import glob,math,os,re,sys
TRIALS=('pool-52.txt','pool-53.txt')   # machinery trials, never counted
NEED=800;OLD=(50.3,9.8);CHOICE=12.
elo=lambda w,l,d:-400*math.log10(1/((w+d/2)/(w+l+d))-1)
def gather(folder):
    S={g:dict(t=[0]*6,v=0.,n=0,runs=0,faults=0,logs=0,opp={}) for g in('usual','new')}
    for f in sorted(glob.glob(os.path.join(folder,'pool-*.txt'))):
        if os.path.basename(f) in TRIALS:continue
        x=open(f,encoding='utf-8').read()
        if "Test: 'freeze-1.2' against 'release-1.0.0'" not in x or 'tc 720+8' not in x:continue
        if 'Bench: base 780879; candidate 948275' not in x:sys.exit(f'{os.path.basename(f)}: another build (bench), not read')
        s=S['new' if 'second set of five' in x else 'usual']
        t=list(map(int,re.search(r'^ALL OPPONENTS: base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M).groups()))
        m=float(re.search(r'^POOL RESULT: candidate minus base [-+\d.]+ \+/- ([\d.]+)',x,re.M)[1]);n=sum(t[:3])
        s['t']=[a+b for a,b in zip(s['t'],t)];s['v']+=(n*m)**2;s['n']+=n;s['runs']+=1;s['logs']+=2*n
        for a in re.findall(r'^Faults(?!: none).*',x,re.M):s['faults']+=sum(map(int,re.findall(r': (\d+)',a)))
        for o,*v in re.findall(r'^vs (\S+?): base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M):s['opp'][o]=[a+int(b) for a,b in zip(s['opp'].get(o,[0]*6),v)]
    return S
if __name__=='__main__':
    S=gather(sys.argv[1]);short=False
    for g,s in S.items():
        print(f"{g} five: {s['runs']} runs, {s['n']} games a version (needs {NEED}), faults {s['faults']} in {s['logs']} games");short|=s['n']<NEED
        if s['faults']*1000>=max(1,s['logs']):short|=s['faults']>0
    if short:sys.exit('NOT READ: too few games, or 1 fault in 1,000 games and more')
    R={g:(elo(*s['t'][3:])-elo(*s['t'][:3]),math.sqrt(s['v'])/s['n']) for g,s in S.items()}
    for g,s in S.items():
        print('%s five: 1.0.0 W%d L%d D%d; 1.2.0 W%d L%d D%d; gap %+.1f +/- %.1f'%(g,*s['t'],*R[g]))
        for o,v in s['opp'].items():print('    %-22s %+.0f'%(o,elo(*v[3:])-elo(*v[:3])) if min(v[0]+v[2],v[1]+v[2],v[3]+v[5],v[4]+v[5]) else '    '+o)
    a=(R['usual'][0]+R['new'][0])/2,math.hypot(R['usual'][1],R['new'][1])/2
    print('\n1. ALL TEN, the answer: 1.2.0 over 1.0.0 %+.1f +/- %.1f; the low end is %+.0f'%(*a,a[0]-a[1]))
    c=R['usual'][0]-OLD[0],math.hypot(R['usual'][1],OLD[1]);print('2. CCRL\'s clock: %+.1f +/- %.1f against the same five at 40/300: %s'%(*c,'shown' if abs(c[0])>c[1] else 'not shown'))
    d=R['usual'][0]-R['new'][0],math.sqrt(R['usual'][1]**2+R['new'][1]**2+CHOICE**2);print('3. Our choice of opponents: usual less new %+.1f +/- %.1f: %s'%(*d,'shown' if abs(d[0])>d[1] else 'not shown'))
    print('"Not shown" is never "cleared".')
