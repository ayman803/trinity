#!/usr/bin/env python3
"""How we measure: what step 2's slow part (nine runs at 40/300) could still say, now that its first part is read (Scout, Opus 5.6,
1 January 2027). Paper only: no game, no line moved. The model, the lines and the margins are those on file (step2-margins.py,
read-step2.py, read-step3.py); new is only that the MEASURED fast gaps (pools #42 to #44) are put in, where the older tables
guessed them from a share. Every share kept from 10+0.1 to 40/300 is equally likely beforehand, then weighed by how well it gives the
measured mean. A fault adds the same at both clocks.   python3 step2-after-first-part.py"""
import importlib.util, math, os, random
h = os.path.dirname(os.path.abspath(__file__))
def load(n, *p):
    s = importlib.util.spec_from_file_location(n, os.path.join(h, "..", *p)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
P = load("s3", "2026-12-29", "read-step3.py"); S, M, Q = P.S, P.M, P.Q
R, bad = S.theirs(os.path.join(h, "..", "..", "..", "test-results"), "10+0.1", 1, 1900); assert not bad, bad
g1, m1 = S.mean(R); random.seed(101)
print("measured mean at 10+0.1 %+.1f +/- %.1f; CCRL on the same scale %+.1f +/- %.1f" % (g1, m1, S.C1, M.CC))
print("fault | share kept at 40/300 that fits (middle 95%) | 40/300 gap to expect (middle 95%) | proven | not proven: fault of 20 not ruled out | first line met | at fault beyond the clock")
for fault in (0, 10, 20, 30, 40):
    T = [(k / 100, M.table(1 - (k / 100) ** (1 / M.D), bias=fault)) for k in range(30, 111)]; rows = []
    for _ in range(60000):
        k, G = random.choice(T); c = random.gauss(0, M.CC / 1.96)
        w = math.exp(-.5 * ((g1 - G[0] - c) / (m1 / 1.96)) ** 2)
        if random.random() > w: continue
        g3 = random.gauss(G[2] + c, G[3] / 1.96); p = P.proof(g1, m1, g3, G[3])[3]
        o = S.decide(g1, m1, g3, G[3], 50.3, 9.8, 49.0, 9.4, S.CCRL)
        rows.append((k, g3, p.startswith("THE FIX"), "FAULT OF 20" in p, o["line"][2], o["c"][2].startswith("OUR")))
    n = len(rows); q = lambda i, f: sorted(r[i] for r in rows)[int(f * n)]
    print("%2d | %.2f (%.2f to %.2f) | %+.0f (%+.0f to %+.0f) | %2.0f%% | %2.0f%% | %2.0f%% | %2.0f%%   [%d plays]" % (fault, q(0, .5), q(0, .025), q(0, .975), q(1, .5), q(1, .025), q(1, .975), *(100 * sum(r[i] for r in rows) / n for i in (2, 3, 4, 5)), n))
print("\nPAIR BY PAIR: CCRL's gap x %.3f over the fast gap (report only)" % (S.C1 / M.T0)); f = S.C1 / M.T0; sh = []
for (nm, a, b, cm), r in zip(M.PAIRS, R):
    s = f * (b - a) / r["g"]; e = s * Q((cm / (b - a), r["m"] / r["g"])); sh.append((s, e))
    print("  %-24s CCRL %+d +/- %.0f, fast %+.1f +/- %.1f: %.2f +/- %.2f" % (nm, b - a, cm, r["g"], r["m"], s, e))
w = [1 / e ** 2 for _, e in sh]; mu = sum(x * s for x, (s, _) in zip(w, sh)) / sum(w); chi = sum(x * 1.96 ** 2 * (s - mu) ** 2 for x, (s, _) in zip(w, sh))
m = sum(s for s, _ in sh) / 3; sd = math.sqrt(sum((s - m) ** 2 for s, _ in sh) / 2)
print("  chi-square %.1f for 2 degrees of freedom, chance %.3f; plain mean %.2f, spread between pairs %.2f, margin for ANY three engines (t, 2 df) +/- %.2f" % (chi, math.exp(-chi / 2), m, sd, 4.303 * sd / math.sqrt(3)))
