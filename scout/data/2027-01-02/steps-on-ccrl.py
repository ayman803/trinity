"""What two announced steps brought on CCRL's own list (40/15, one core, complete list of 1 January 2027): the version before, the version with it.
Every version holds other changes too, so this is the most the step can have brought there. Who announced what: scout/2027-01-02.md, section 2."""
import math
T=[('Reckless 0.8.0 to 0.9.0',3606,9,3620,8),('Stormphrax 7.0.0 to 8.0.0',3581,9,3607,8),('Viridithas 19.0.1 to 20.0.0',3596,9,3610,8),('Integral v7 to v8',3582,7,3611,10),('Raphael 4.1.1 to 4.2',3586,16,3589,10)]
Y=[('Hobbes 1.0 to 2.1',3569,13,3585,12),('Alexandria 8.1.12 to 9.0.0',3598,11,3606,8),('Raphael 4.0 to 4.1.1',3556,17,3586,16),('Obsidian 15.0 to 16.0',3592,10,3604,7),('Tarnished 5.0 to 6.0',3585,10,3597,10)]
for n,V in(('THREAT INPUTS',T),('SMALL LAYERS',Y),('BOTH AT ONCE',[('pawnocchio 1.9.1 to 2.0.1',3587,9,3611,8)])):
    print(n)
    for a,x,m,y,k in V:print(f'  {a}: {x} to {y}, {y-x:+d} +/- {math.hypot(m,k):.0f}')
    print(f'  mean {sum(v[3]-v[1] for v in V)/len(V):+.0f} +/- {math.sqrt(sum(v[2]**2+v[4]**2 for v in V))/len(V):.0f}')
# The control: every other step between neighbouring versions of the same eighteen engines, older one 3550 to 3610, both with 1,000 games or more
# (by release number; the steps above left out; PlentyChess 6 to 7 and 7 to 8 left out, because it is not clear which of them brought its threat inputs).
O=[('Viridithas 16 to 17',3568,11,3577,10),('Viridithas 17 to 18',3577,10,3587,9),('Viridithas 18 to 19.0.1',3587,9,3596,9),('Stormphrax 6 to 7',3556,11,3581,9),('Integral v5 to v6',3566,10,3565,12),('Integral v6 to v7',3565,12,3582,7),
('PlentyChess 4.0.1 to 5',3590,11,3591,11),('PlentyChess 5 to 6',3591,11,3597,10),('Obsidian 10 to 11',3561,10,3557,9),('Obsidian 11 to 12',3557,9,3572,11),('Obsidian 12 to 13',3572,11,3582,10),('Obsidian 13 to 14',3582,10,3592,10),('Obsidian 14 to 15',3592,10,3592,10),
('Caissa 1.21 to 1.22',3580,9,3581,10),('Caissa 1.22 to 1.23',3581,10,3583,10),('Caissa 1.23 to 1.24',3583,10,3592,9),('Caissa 1.24 to 1.25',3592,9,3589,9),('Caissa 1.25 to 1.26',3589,9,3588,13),('Caissa 1.26 to 2.0',3588,13,3598,13),
('Clover 8.0 to 8.1',3557,11,3559,12),('Clover 9.0 to 9.1',3581,12,3584,8),('Berserk 12 to 13',3583,7,3585,5),('Berserk 13 to 14',3585,5,3601,9),('Quanticade 1.0 to 2.0',3556,13,3557,13),('Quanticade 2.0 to 3.0',3557,13,3587,9),('Horsie 1.0 to 1.1',3573,10,3578,8),('Alexandria 7.0 to 7.1',3567,9,3583,9),('Alexandria 7.1 to 8.0',3583,9,3587,10),('Cinder 0.4.1 to 0.5.2',3558,12,3600,12)]
v=[o[3]-o[1] for o in O];m=sum(v)/len(v);e=1.96*math.sqrt(sum((x-m)**2 for x in v)/(len(v)-1)/len(v));print(f'ORDINARY STEPS: {len(O)}, mean {m:+.0f} +/- {e:.0f}, half of them between {sorted(v)[len(v)//4]:+d} and {sorted(v)[3*len(v)//4]:+d}')
A=[x[3]-x[1] for x in T+Y];a=sum(A)/len(A);ea=1.96*math.sqrt(sum((x-a)**2 for x in A)/(len(A)-1)/len(A));print(f'THE TEN STEPS WITH ONE OF THE TWO: mean {a:+.0f} +/- {ea:.0f}; over an ordinary step {a-m:+.0f} +/- {math.hypot(e,ea):.0f}')
