"""How much of her network's error do attacks explain? y = winning chance after 8,000 positions less the first look (one ply), points.
Control: every piece on every square (own view, 768 numbers) plus the first look itself and its size. Then attack pairs are added:
attacker's side x attacker's type x victim's type x victim defended or not (2x6x5x2 = 120 counts). Check: the same 120 counts taken
from another position with the same number of pieces. Ridge regression, five-fold by whole games."""
import sys,glob,math,numpy as np
from multiprocessing import Pool
sys.path.insert(0,'/tmp/claude-0/s/133732970674/scratchpad/st/lib');import chess
P=lambda s:1/(1+math.exp(-max(-3000,min(3000,s))/309))
def feat(l):
    k,g,a,b,f=l.split(' ',4);a,b=int(a),int(b);B=chess.Board(f.strip());us=B.turn
    psq=np.zeros(768,np.float32);att=np.zeros(120,np.float32);pm=B.piece_map();occ=len(pm)
    for s,p in pm.items():
        q=s if us else s^56;psq[(0 if p.color==us else 384)+(p.piece_type-1)*64+q]=1
    mask={c:B.occupied_co[c] for c in(True,False)}
    for s,p in pm.items():
        m=int(B.attacks(s))&mask[not p.color]
        while m:
            t=(m&-m).bit_length()-1;m&=m-1;v=pm[t].piece_type
            if v==6:continue
            d=B.is_attacked_by(not p.color,t)
            att[(0 if p.color==us else 60)+(p.piece_type-1)*10+(v-1)*2+d]+=1
    return k,int(g),P(a),P(b),occ,psq,att
if __name__=='__main__':
    L=[l for f in sorted(glob.glob('lab.[0-3]')) for l in open(f) if l.count(' ')>6]
    with Pool(4) as p:R=p.map(feat,L,chunksize=500)
    kind=np.array([r[0] for r in R]);g=np.array([r[1] for r in R]);A=np.array([r[2] for r in R]);Y=np.array([r[3] for r in R])
    occ=np.array([r[4] for r in R]);X=np.stack([r[5] for r in R]);T=np.stack([r[6] for r in R]);y=100*(Y-A)
    n=len(y);base=np.column_stack([np.ones(n),A,A*A,A**3,occ,occ*(A-.5)])
    rng=np.random.default_rng(1);sh=np.arange(n)
    for o in np.unique(occ):i=np.where(occ==o)[0];sh[i]=rng.permutation(i)
    wp=np.column_stack([T*1.0, T*((A-.5)[:,None])])
    def cv(F,lam):
        F=F.astype(np.float64);m=F.mean(0);s=F.std(0)+1e-6;F=(F-m)/s;pr=np.zeros(n)
        for k in range(5):
            te=g%5==k;tr=~te;Z=F[tr];my=y[tr].mean();w=np.linalg.solve(Z.T@Z+lam*np.eye(F.shape[1]),Z.T@(y[tr]-my));pr[te]=F[te]@w+my
        return pr
    def show(nm,pr,ref):
        out=[]
        for k in('all','outside','real','random'):
            i=np.ones(n,bool) if k=='all' else kind==k
            e=(y[i]-pr[i])**2;e0=(y[i]-ref[i])**2;gg=g[i];u,inv=np.unique(gg,return_inverse=True);a=np.bincount(inv,e);b=np.bincount(inv,e0)
            bs=[];r=np.random.default_rng(2)
            for _ in range(300):
                j=r.integers(0,len(u),len(u));bs.append(1-a[j].sum()/b[j].sum())
            out.append(f'{k} {100*(1-e.sum()/e0.sum()):+.2f}% +/- {196*np.std(bs):.2f}')
        print(f'{nm}: squared error less by '+' | '.join(out))
    print(n,'positions; typical error (root mean square, points): '+', '.join(f'{k} {math.sqrt((y[kind==k]**2).mean()):.1f}' for k in('outside','real','random')))
    zero=np.zeros(n)
    p0=cv(base,10);show('her own score and piece count alone',p0,zero)
    for lam in(300,3000):
        p1=cv(np.column_stack([base,X]),lam);show(f'ridge {lam}: + every piece on its square',p1,p0)
        p2=cv(np.column_stack([base,X,T]),lam);show(f'ridge {lam}: + who attacks whom (120 counts)',p2,p1)
        p3=cv(np.column_stack([base,X,T[sh]]),lam);show(f'ridge {lam}: + the same counts from other positions (check)',p3,p1)
    F=np.column_stack([base,X,T]);m=F.mean(0);s=F.std(0)+1e-6;Z=(F-m)/s;w=np.linalg.solve(Z.T@Z+3000*np.eye(Z.shape[1]),Z.T@(y-y.mean()))[-120:]
    N='pawn knight bishop rook queen king'.split();cnt=T.sum(0)
    print('largest single effects (points for one such attack; seen in % of positions)')
    for i in sorted(range(120),key=lambda i:-abs(w[i]))[:14]:
        a=i%60;print(f"  {'her' if i<60 else 'their'} {N[a//10]} attacks a {'defended' if a%2 else 'loose'} {N[a%10//2]}: {w[i]/s[-120:][i]:+.1f}  ({100*(T[:,i]>0).mean():.1f}%)")
