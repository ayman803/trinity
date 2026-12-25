#!/usr/bin/env python3
"""How much do the results in datagen files say? (Scout, 25 December 2026,
scout/2026-12-25-4.md.) For each folder: games, saved positions, how steeply
the game result follows the saved score, and the information in it (slope
over its standard error, squared; whole games are resampled, because the
positions of one game share one result).

    python3 -I scout/result-information.py <folder>[+<folder>...] ...

Each folder holds d/*.data as written by `trinity datagen ... out=<folder>/d`.
"""
import sys,struct,glob,math,random
sg=lambda s:1/(1+math.exp(-s/400))
random.seed(3)
def load(dirs):
    G=[]
    for dd in dirs:
        for f in sorted(glob.glob(dd+'/d/*.data')):
            d=open(f,'rb').read();prev=0;g=None
            for i in range(0,len(d)-31,32):
                occ,=struct.unpack_from('<Q',d,i);s,r=struct.unpack_from('<hB',d,i+24)
                c=bin(occ).count('1')
                if c>prev:g=[0]*6;G.append(g)
                prev=c;x=sg(s)-.5;y=r/2-.5
                g[0]+=1;g[1]+=x*x;g[2]+=x*y;g[3]+=y*y;g[4]+=r==1
    return G
def slope(G):return sum(g[2] for g in G)/sum(g[1] for g in G)
base=None
for name in sys.argv[1:]:
    G=load(name.split('+'));n=sum(g[0] for g in G);b=slope(G)
    # game-clustered standard error
    sxx=sum(g[1] for g in G);se=math.sqrt(sum((g[2]-b*g[1])**2 for g in G))/sxx
    info=(b/se)**2;base=base or info
    bs=[]
    for _ in range(200):
        H=[random.choice(G) for _ in G];bb=slope(H);xx=sum(g[1] for g in H)
        bs.append((bb*xx)**2/sum((g[2]-bb*g[1])**2 for g in H))
    bs.sort()
    print('%-14s games %5d, saved %7d (%.0f a game), drawn %.0f%%, result per point of score %.2f +/- %.2f, information %5.0f (%.0f to %.0f), x%.2f of the first'%(name,len(G),n,n/len(G),100*sum(g[4] for g in G)/n,b,1.96*se,info,bs[5],bs[194],info/base))
