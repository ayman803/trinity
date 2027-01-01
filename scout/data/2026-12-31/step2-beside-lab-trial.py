# made-up files: step 2's three runs plus the lab's five runs in one folder
import re,sys
t=open('test-results/pool-35.txt').read(); d=sys.argv[1]; lab=sys.argv[2]=='lab'
def f(n,c,b,tc,B,C):
    x=re.sub(r"Test: '[^']*' against '[^']*'","Test: '%s' against '%s'"%(c,b),t).replace('tc 40/300','tc '+tc)
    x=re.sub(r"ALL OPPONENTS: .*?;  ?candidate W \d+ / L \d+ / D \d+","ALL OPPONENTS: base W %d / L %d / D %d; candidate W %d / L %d / D %d"%(*B,*C),x)
    x=re.sub(r"logs: \d+","logs: 4200",x); x=re.sub(r"(base [+-][\d.]+ \+/- )[\d.]+( \(paired)",r"\g<1>16.0\2",x)
    open('%s/pool-%d.txt'%(d,n),'w').write(x)
b=(400,500,1200)
P=[("engine:rofChade-3.1","engine:rofChade-3.0"),("engine:Alexandria-9.1.0","engine:Alexandria-5"),("engine:RubiChess-20240112","engine:RubiChess-2022")]
for i,(c,o) in enumerate(P): f(90+i,c,o,'10+0.1',b,(800+10*i,200,1100-10*i))
if lab:
    k=100
    for tc in('2+0.02','depth=1'):
        for c,o in((P[1][0],'base-1226b'),(P[2][0],P[0][0])): f(k,c,o,tc,b,(100,900,1100)); k+=1
    f(k,P[0][0],'base-1226b','10+0.1',b,(100,900,1100))
    for j in range(6): f(110+j,'net-turn0','base-1226b','40/300',b,(100,900,1100))
