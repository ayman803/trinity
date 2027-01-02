# Trinity against herself at one clock (one core a game): how much of the clock she uses, move by move. python3 clock.py <exe> <base s> <inc s> <games> <seed>
import sys,subprocess,time,random,json
sys.path.insert(0,'/tmp/claude-0/s/133732970674/scratchpad/st/lib')
import chess
exe,base,inc,N,seed=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5])
P=[' '.join(l.split()[:4])+' 0 1' for l in open('/tmp/claude-0/s/133732970674/scratchpad/yard/o/speedpos.epd')]
r=random.Random(seed);R=[]
class E:
    def __init__(s):
        s.p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        s.w('uci');s.u('uciok');s.w('setoption name Hash value 16');s.w('isready');s.u('readyok')
    def w(s,x):s.p.stdin.write(x+'\n');s.p.stdin.flush()
    def u(s,x):
        l=''
        while True:
            a=s.p.stdout.readline().strip()
            if a.startswith(x):return a,l
            if a.startswith('info') and ' nodes ' in a and ' score ' in a:l=a
for g in range(N):
    b=chess.Board(r.choice(P));A=[E(),E()];c=[base,base];k=0;rec=[];low=0;stm0=b.turn
    for e in A:e.w('ucinewgame');e.w('isready');e.u('readyok')
    f=b.fen();mv=[]
    while not b.is_game_over(claim_draw=True) and k<240:
        i=0 if b.turn else 1;e=A[i];e.w(f'position fen {f} moves '+' '.join(mv));t=time.perf_counter()
        e.w('go wtime %d btime %d winc %d binc %d'%(c[0]*1000,c[1]*1000,inc*1000,inc*1000));a,l=e.u('bestmove');d=time.perf_counter()-t
        w=l.split();n=int(w[w.index('nodes')+1]);dp=int(w[w.index('depth')+1]);sc=w[w.index('score')+1:][:2]
        rec.append((k//2+1,d,c[i],n,dp,bin(b.occupied).count('1')));c[i]+=inc-d
        if c[i]<=0:break
        m=a.split()[1];mv.append(m);b.push_uci(m);k+=1
        low=low+1 if sc[0]=='cp' and abs(int(sc[1]))<=10 and k>80 else 0
        if low>=16 or (sc[0]=='mate') or abs(int(sc[1]))>=900:break
    for e in A:e.w('quit')
    R.append(rec)
print(json.dumps(R))
