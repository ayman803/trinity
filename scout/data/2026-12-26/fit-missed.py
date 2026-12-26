import sys,numpy as np
q=int(sys.argv[1]);dmin=int(sys.argv[2]);files=sys.argv[3:]
C='depth r n quiet pv cut imp oppw unsure inch gives h0 h1 h2 ch gain below rise nulltried thcap thmove same replymove tt ttcap danger piece own kd kd0 prevcap parred killer count raised red full'.split()
def feats(X):
    g=lambda k:X[:,C.index(k)].astype(float)
    F={}
    d=g('depth')
    for lo,hi in((4,4),(5,5),(6,6),(7,8),(9,11),(12,99)):F['depth %d-%d'%(lo,hi)]=((d>=lo)&(d<=hi))*1.
    rr=g('r')
    for v in (2,3,4):F['shortened by %s'%(v if v<4 else '4+')]=((rr==v) if v<4 else (rr>=4))*1.
    n=g('n');F['log move number']=np.log(n);F['log move no. squared']=np.log(n)**2
    for k in('pv','cut','imp','inch','gives'):F[k]=g(k)
    if q:
        F['history /7860']=g('h0')/7860;F['cont-1 /7860']=g('h1')/7860;F['cont-2 /7860']=g('h2')/7860
        F['killer']=g('killer')
    else:F['capture history /7860']=g('ch')/7860
    F['UNSURE (known +10.8)']=g('unsure')
    F['HASH MOVE CAPTURE (known 0)']=g('ttcap');F['has hash move']=g('tt')
    F['opponent worse']=g('oppw')
    b=g('below');ok=b!=9999
    F['eval 200+ below']=ok*(b<=-200);F['eval 50-200 below']=ok*((b>-200)&(b<=-50));F['eval 50+ above']=ok*(b>50)
    x=g('gain');ok=x!=9999
    F['gain of the move, per 100']=np.where(ok,np.clip(x,-300,300)/100,0)
    F['parent had been shortened, per ply']=np.minimum(g('parred'),4)
    F['null move answered by a capture']=g('thcap');F['...and this move moves that piece']=g('thmove')
    s=g('same');F['last two replies the same']=(s==1)*1.;F['last three+ the same']=(s>=2)*1.
    F['moves the piece the last reply took']=g('replymove')
    if not q or 1:
        dn=g('danger');F['leaves an attacked square']=(dn>=2)*1.;F['goes to an attacked square']=(dn%2==1)*1.
    F['same piece as her last move']=g('own')
    kd,k0=g('kd'),g('kd0');F['lands within 2 of the king']=(kd<=2)*1.;F['steps nearer the king']=k0-kd
    F['opponent just captured']=g('prevcap');F['score already raised here']=g('raised')
    pc=g('piece')
    for i,nm in enumerate(('pawn','bishop+','rook','queen','king')):
        F[nm]=(pc==(0,2,3,4,5)[i])*1.
    F['pieces on board /8']=g('count')/8
    return np.column_stack([np.ones(len(X))]+list(F.values())),['const']+list(F)
def fit(M,y):
    mu=M.mean(0);sd=M.std(0);sd[sd==0]=1;mu[0]=0;Z=(M-mu)/sd
    w=np.zeros(M.shape[1]);pm=y.mean();w[0]=np.log(pm/(1-pm))
    def nll(w):
        e=Z@w;return np.logaddexp(0,e).sum()-y@e+.5*(w[1:]@w[1:])
    f=nll(w);I=np.eye(len(w));I[0,0]=0
    for _ in range(60):
        e=Z@w;p=1/(1+np.exp(-e));W=p*(1-p)
        H=(Z*W[:,None]).T@Z+I;s=np.linalg.solve(H+1e-9*np.eye(len(w)),Z.T@(y-p)-I@w);a=1.
        while nll(w+a*s)>f and a>1e-6:a/=2
        w=w+a*s;f2=nll(w)
        if f-f2<1e-5:break
        f=f2
    v=w/sd;v[0]=w[0]-(w[1:]*mu[1:]/sd[1:]).sum();return v
R=[]
tot=0
for f in files:
    X=np.loadtxt(f,dtype=np.int32);X=X[(X[:,3]==q)&(X[:,0]>=dmin)];M,nm=feats(X);y=((X[:,-1]==1)&(X[:,-2]==0)).astype(float)
    # two halves in time of each file: independent positions
    h=len(X)//2
    for a,b in((0,h),(h,len(X))):R.append(fit(M[a:b],y[a:b]));
    tot+=len(X);cnt=M.sum(0) if f==files[0] else cnt+M.sum(0);ys=y.mean()
R=np.array(R);m=R.mean(0);se=R.std(0,ddof=1)/len(R)**.5
bh=m[nm.index('history /7860' if q else 'capture history /7860')]
print(tot,'checked moves; MISSED by the shortened search %.2f%%; one ply is worth %.2f in log-odds'%(100*ys,bh))
for i,n in enumerate(nm):
    if n.startswith('depth') or n=='const':continue
    print('%-42s %+6.2f +/- %.2f   = %+5.2f plies  (share %4.1f%%)'%(n,m[i],1.96*se[i],m[i]/bh,100*cnt[i]/tot))
