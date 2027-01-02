#!/usr/bin/env python3
"""The new ruler, step 2 (docs/new-ruler.md): release 1.2.0 over release 1.0.0 the way CCRL plays. Fixed before any game (Scout, 1 January 2027).

    python3 new-ruler-read.py <test-results folder>

Takes every pool file with freeze-1.2 against release-1.0.0 at 720+8. Refuses until each version has at least 770 games against
each group of five (95% of the 810 planned: the referee's line of 1 January, 4:10 pm; no game was played before this was changed from 800); until then it prints only how many games are in, no score. The three readings are the referee's, 1 January 2027:
1. all ten engines together: the answer, whatever it says;
2. the usual five here less the same five at 40/300 (+50.3 +/- 9.8): what CCRL's longer clock costs;
3. the usual five less the new five, both here: what our choice of opponents costs (with 12 more in the margin for the choice of any five).
Added 1 January, 4:30 pm, before any game (Ayman, 4:09 pm; the referee, 4:15 pm): with the word 1.2.1 at the end it reads (from pool-<n>-third-branch.txt) base-1226b (1.2.1)
against freeze-1.2 the same way: "better" only if clear of the margin, otherwise "not shown". The two weaker engines (Leorik 3.2, Tucano 12.00; added
5:10 pm, before any game) are printed beside the ten when they are in, and all twelve together; the ten stay the answer. With 1.2.1-over-1.0.0 it reads the third number, which is only reported beside them."""
import glob,math,os,re,sys
TRIALS=('pool-52.txt','pool-53.txt')   # machinery trials, never counted
NEED=770;OLD=(50.3,9.8);CHOICE=12.
elo=lambda w,l,d:-400*math.log10(1/((w+d/2)/(w+l+d))-1)
PAIRS={'1.2.0':('freeze-1.2','release-1.0.0',780879,948275,'1.0.0'),'1.2.1':('base-1226b','freeze-1.2',948275,783984,'1.2.0'),'1.2.1-over-1.0.0':('base-1226b','release-1.0.0',780879,783984,'1.0.0')}
def gather(folder,who='1.2.0'):
    cand,base,bb,bc,_=PAIRS[who]
    S={g:dict(t=[0]*6,v=0.,n=0,runs=0,faults=0,logs=0,opp={}) for g in('usual','new','weaker')}
    for f in sorted(glob.glob(os.path.join(folder,'pool-*.txt'))):
        if os.path.basename(f) in TRIALS:continue
        x=open(f,encoding='utf-8').read()
        if f"Test: '{cand}' against '{base}'" not in x or 'tc 720+8' not in x:continue
        g='new' if 'against the second set of five' in x else 'weaker' if 'against the two weaker engines' in x else 'usual' if 'against the five rated engines' in x else None
        m=int(re.search(r'on each of (\d+) Windows machines',x)[1])
        if not g or m<(20 if g=='weaker' else 100):continue   # only the real runs; trials are small
        if f'Bench: base {bb}; candidate {bc}' not in x:sys.exit(f'{os.path.basename(f)}: another build (bench), not read')
        s=S[g]
        t=list(map(int,re.search(r'^ALL OPPONENTS: base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M).groups()))
        m=float(re.search(r'^POOL RESULT: candidate minus base [-+\d.]+ \+/- ([\d.]+)',x,re.M)[1]);n=sum(t[:3])
        s['t']=[a+b for a,b in zip(s['t'],t)];s['v']+=(n*m)**2;s['n']+=n;s['runs']+=1;s['logs']+=2*n
        for a in re.findall(r'^Faults(?!: none).*',x,re.M):s['faults']+=sum(map(int,re.findall(r': (\d+)',a)))
        for o,*v in re.findall(r'^vs (\S+?): base W (\d+) / L (\d+) / D (\d+); candidate W (\d+) / L (\d+) / D (\d+)',x,re.M):s['opp'][o]=[a+int(b) for a,b in zip(s['opp'].get(o,[0]*6),v)]
    return S
if __name__=='__main__':
    who=sys.argv[2] if len(sys.argv)>2 else '1.2.0';old=PAIRS[who][4];S=gather(sys.argv[1],who);short=False
    W=S.pop('weaker');names={'usual':'usual five','new':'new five'}
    for g,s in S.items():
        print(f"{g} five: {s['runs']} runs, {s['n']} games a version (needs {NEED}), faults {s['faults']} in {s['logs']} games");short|=s['n']<NEED
        if s['faults']*1000>=max(1,s['logs']):short|=s['faults']>0
    if short:sys.exit('NOT READ: too few games, or 1 fault in 1,000 games and more')
    R={g:(elo(*s['t'][3:])-elo(*s['t'][:3]),math.sqrt(s['v'])/s['n']) for g,s in S.items()}
    for g,s in S.items():
        print('%s five: %s W%d L%d D%d; %s W%d L%d D%d; gap %+.1f +/- %.1f'%(g,old,*s['t'][:3],who,*s['t'][3:],*R[g]))
        for o,v in s['opp'].items():print('    %-22s %+.0f'%(o,elo(*v[3:])-elo(*v[:3])) if min(v[0]+v[2],v[1]+v[2],v[3]+v[5],v[4]+v[5]) else '    '+o)
    a=(R['usual'][0]+R['new'][0])/2,math.hypot(R['usual'][1],R['new'][1])/2
    print('\n1. ALL TEN, the answer: %s over %s %+.1f +/- %.1f; the low end is %+.0f'%(who[:5],old,*a,a[0]-a[1]))
    if W['n']>=300 and W['faults']*1000<W['logs']:
        w=elo(*W['t'][3:])-elo(*W['t'][:3]),math.sqrt(W['v'])/W['n'];z=(10*a[0]+2*w[0])/12,math.hypot(10*a[1],2*w[1])/12
        print('   beside it, against the two weaker engines (%d games a version): %+.1f +/- %.1f; all twelve %+.1f +/- %.1f'%(W['n'],*w,*z))
    else:print('   the two weaker engines: not complete (%d games a version, needs 300)'%W['n'])
    if who!='1.2.0':sys.exit(f'{who[:5]} is '+('BETTER than ' if a[0]>a[1] else 'WORSE than ' if -a[0]>a[1] else 'NOT SHOWN to be better than ')+old)
    c=R['usual'][0]-OLD[0],math.hypot(R['usual'][1],OLD[1]);print('2. CCRL\'s clock: %+.1f +/- %.1f against the same five at 40/300: %s'%(*c,'shown' if abs(c[0])>c[1] else 'not shown'))
    d=R['usual'][0]-R['new'][0],math.sqrt(R['usual'][1]**2+R['new'][1]**2+CHOICE**2);print('3. Our choice of opponents: usual less new %+.1f +/- %.1f: %s'%(*d,'shown' if abs(d[0])>d[1] else 'not shown'))
    print('"Not shown" is never "cleared".')
