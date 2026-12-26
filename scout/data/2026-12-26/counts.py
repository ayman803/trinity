import numpy as np,sys
C='depth r n quiet pv cut imp oppw unsure inch gives h0 h1 h2 ch gain below rise nulltried thcap thmove same replymove tt ttcap danger piece own kd kd0 prevcap parred killer count raised red full'.split()
Xs=[np.loadtxt(f,dtype=np.int32) for f in sys.argv[1:]]
def tab(name,lab,key,extra=lambda X:X[:,0]>0):
    print('\n'+name)
    for l,f in lab:
        c=[];n=0
        for X in Xs:
            Q=X[(X[:,3]==1)&extra(X)];k=Q[f(Q[:,C.index(key)])]
            n+=len(k);c.append((np.mean((k[:,-1]==1)&(k[:,-2]==0)),np.mean(k[:,-1]),np.mean(k[:,1])))
        c=np.array(c);print('  %-16s %7d moves, missed %.2f%% +/- %.2f, good %.2f%%, shortened %.1f plies'%(l,n,100*c[:,0].mean(),196*c[:,0].std(ddof=1)/2,100*c[:,1].mean(),c[:,2].mean()))
G=[('<= -200',lambda g:g<=-200),('-200..-100',lambda g:(g>-200)&(g<=-100)),('-100..-50',lambda g:(g>-100)&(g<=-50)),('-50..-20',lambda g:(g>-50)&(g<=-20)),('-20..0',lambda g:(g>-20)&(g<=0)),('0..20',lambda g:(g>0)&(g<=20)),('20..50',lambda g:(g>20)&(g<=50)),('> 50',lambda g:(g>50)&(g<9000))]
i=C.index
tab('Evaluation change through the move itself',G,'gain')
near=lambda X:(X[:,i('below')]!=9999)&(X[:,i('below')]>-50)&(X[:,i('below')]<50)&(X[:,0]>=6)
tab('the same, depth 6+, evaluation within 0.50 of the target',G,'gain',near)
Y=[('no',lambda g:g==0),('yes',lambda g:g==1)]
tab('Opponent just captured',Y,'prevcap');tab('the same, depth 6+, within 0.50',Y,'prevcap',near)
P=[('%d'%k,(lambda k:lambda g:g==k)(k)) for k in range(5)]
tab('Plies the node itself was shortened by',P,'parred');tab('the same, depth 6+, within 0.50',P,'parred',near)
X=np.vstack(Xs);X=X[X[:,3]==1]
print('\nspread of the three tables (sd)',[int(X[:,i(k)].std()) for k in('h0','h1','h2')],'mean',[int(X[:,i(k)].mean()) for k in('h0','h1','h2')])
