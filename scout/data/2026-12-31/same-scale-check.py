#!/usr/bin/env python3
"""How we measure: what the referee's fix of 31 December does (CCRL's gap on the pool test's scale in every line of step 2), worked
out on paper and tried just beside each edge, before any game of step 2. Scout, Opus 5.6. python3 same-scale-check.py"""
import importlib.util, os, random
h = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("s3", os.path.join(h, "..", "2026-12-29", "read-step3.py")); P = importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
S, M, Q = P.S, P.M, P.Q; N = 20000; keep = S.C1, S.C3
print("in use: %+.2f at 10+0.1, %+.1f at 40/300, raw %+.1f; 86.33 x 107.4/113.16 = %.2f" % (S.C1, S.C3, M.T0, M.T0 * S.SHRINK))
SC = (("raw", M.T0, M.T0), ("+84.0", S.C1, 84.0), ("+81.9 (in use)", *keep))
print("share kept | fault | " + " | ".join("%s: proven, first line met, at fault beyond the clock" % s[0] for s in SC))
random.seed(1231)
for sh in (1, .9, .75, .62, .5):
    for fault in (0, 20, 40):
        G = M.table(1 - sh ** (1 / M.D), bias=fault); n = [[0] * 3 for _ in SC]
        for _ in range(N):
            c = random.gauss(0, M.CC / 1.96); g1 = random.gauss(G[0], G[1] / 1.96) + c; g3 = random.gauss(G[2], G[3] / 1.96) + c
            for k, (_, a, b) in enumerate(SC):
                S.C1, S.C3 = a, b; o = S.decide(g1, G[1], g3, G[3], 50.3, 9.8, 49.0, 9.4, S.CCRL)
                n[k][0] += P.proof(g1, G[1], g3, G[3])[3].startswith("THE FIX"); n[k][1] += o["line"][2]; n[k][2] += o["c"][2].startswith("OUR")
        print("  %.2f | %2d | " % (sh, fault) + " | ".join("%2.0f%%, %2.0f%%, %2.0f%%" % tuple(100 * v / N for v in r) for r in n))
S.C1, S.C3 = keep; m1, m3 = 9.4, 9.9; w1, w3 = Q((m1, M.CC)), Q((m3, M.CC))
print("BESIDE THE EDGES (margins 9.4 and 9.9)")
for what, g1, g3 in (("first line, just under", 149, S.C3 + 19.9), ("first line, just over", 149, S.C3 + 20.1), ("40/300 just inside", 149, S.C3 + w3 - .1), ("40/300 just outside", 149, S.C3 + w3 + .1), ("10+0.1 just inside", S.C1 + w1 - .1, S.C3), ("10+0.1 just outside", S.C1 + w1 + .1, S.C3)):
    o = S.decide(g1, m1, g3, m3, 50.3, 9.8, 49.0, 9.4, S.CCRL); print("  %-24s first line met: %-5s | proof: %s" % (what, o["line"][2], P.proof(g1, m1, g3, m3)[3]))
