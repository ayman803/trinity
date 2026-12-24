#!/usr/bin/env python3
"""Checks beside the six-step count on CCRL's games: her rating gaps, drawn
games by the size of the gap, the opening book's part, the six steps with the
curve fitted on the comparison games alone, and trades by release.
(Scout, 23 December 2026; result in scout/2026-12-23-2.md. Exploratory: no
line was set for any of these.)

  python3 -I scout/ccrl-checks.py <gathered.json> <ratings file> [resamples for part D, default 1000]

<gathered.json> is the file made by "scout/win-chain.py gather". A measuring
tool only: it changes nothing in the engine or the tests.
"""
import importlib.util, json, math, os, random, sys
sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
gathered, ratings = sys.argv[1], sys.argv[2]
NBOOT = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
spec = importlib.util.spec_from_file_location("wc", os.path.join(here, "win-chain.py"))
wc = importlib.util.module_from_spec(spec); spec.loader.exec_module(wc)
ek = wc.load("ek", "edge-keeping.py")
rat = ek.read_ratings(ratings)
rows = [r for r in json.load(open(gathered)) if not r["t"].lower().startswith("pc")]
her_row = lambda r: wc.is_her(r["white"]) or wc.is_her(r["black"])
ss, left = wc.sides(rows, rat)
hers = [s for s in ss if s["her"]]
her_games = {s["game"] for s in hers}
opp = [s for s in ss if not s["her"] and s["game"] in her_games]
curve = [s for s in ss if s["game"] not in her_games]
print("sides: hers %d, her opponents' %d, the comparison games' %d" % (len(hers), len(opp), len(curve)))

# A. her gaps
g = sorted(s["gap"] for s in hers)
q = lambda p: g[int(p * (len(g) - 1))]
print("\nA. her rating minus the opponent's: min %d, quarter %d, median %d, three quarters %d, max %d ; within 50: %d of %d ; within 100: %d" % (
    g[0], q(.25), q(.5), q(.75), g[-1], sum(1 for x in g if abs(x) <= 50), len(g), sum(1 for x in g if abs(x) <= 100)))
cg = sorted(abs(s["gap"]) for s in curve[::2])
print("   comparison games, size of the gap: median %d, three quarters %d, max %d" % (cg[len(cg)//2], cg[int(.75*(len(cg)-1))], cg[-1]))

# B. draws, plainly: by size of the gap
print("\nB. drawn games by the size of the rating gap (no model)")
bk = lambda a: 0 if a < 25 else (1 if a < 50 else (2 if a < 100 else 3))
names = ("under 25", "25 to 49", "50 to 99", "100 or more")
tot_h = tot_e = 0.0
for b in range(4):
    h = [s for s in hers if bk(abs(s["gap"])) == b]
    c = [s for s in curve[::2] if bk(abs(s["gap"])) == b]
    hd = sum(1 for s in h if s["out"] == 0); cd = sum(1 for s in c if s["out"] == 0)
    rate = cd / len(c) if c else float("nan")
    print("   gap %-12s hers %3d of %3d drawn (%.0f%%) ; the comparison games %3d of %3d (%.0f%%)" % (
        names[b], hd, len(h), 100.0 * hd / max(1, len(h)), cd, len(c), 100 * rate))
    if c:
        tot_h += hd; tot_e += rate * len(h)
print("   her draws %d ; the comparison games' rates at her mix of gaps give %.1f" % (tot_h, tot_e))
# draw by logistic in |gap| on comparison games, read at her gaps, resampled
def fit1(data):
    return wc.fit([("x", a, y) for a, y in data], ["x"])
def exp_draws(cs, hs):
    m = fit1([(abs(s["gap"]), 1 if s["out"] == 0 else 0) for s in cs])
    return sum(wc.prob(m, "x", abs(s["gap"])) for s in hs)
cgames = curve[::2]
base = exp_draws(cgames, hers)
rng = random.Random(3); ds = []
for _ in range(1000):
    hb = [rng.choice(hers) for _ in hers]; cb = [rng.choice(cgames) for _ in cgames]
    ds.append(sum(1 for s in hb if s["out"] == 0) - exp_draws(cb, hb))
print("   by a curve in the size of the gap: her draws %d, the curve %.1f, difference %+.1f (95%%: %+.1f to %+.1f)" % (
    sum(1 for s in hers if s["out"] == 0), base, sum(1 for s in hers if s["out"] == 0) - base, wc.pct(ds, .025), wc.pct(ds, .975)))

# C. the book
print("\nC. the book's part")
def book_stats(rs, hero=None):
    lvl = [r for r in rs if abs(r["line"][0][1]) < wc.EDGE]
    noedge = [r for r in lvl if max(abs(v) for _, v in r["line"]) < wc.EDGE]
    return len(rs), len(rs) - len(lvl), len(lvl), len(noedge)
used = {s["game"] for s in ss}
hr = [r for r in rows if r["t"] + "/" + r["file"] in her_games]
cr = [r for r in rows if r["t"] + "/" + r["file"] in used and r["t"] + "/" + r["file"] not in her_games]
for nm, rs in (("hers", hr), ("the comparison games", cr)):
    n, bookedge, lvl, noedge = book_stats(rs)
    dr = sum(1 for r in rs if r["res"] == 0)
    print("   %-21s %4d games ; the book ends with an edge of 0.30 or more: %d (%.0f%%) ; level at the book's end: %d, of which no edge ever: %d (%.0f%%) ; drawn %d (%.0f%%)" % (
        nm, n, bookedge, 100.0 * bookedge / n, lvl, noedge, 100.0 * noedge / max(1, lvl), dr, 100.0 * dr / n))
# her games level at the book's end: who gets the first edge
fh = fo = 0
hg = hw = og = ow = 0
for r in hr:
    sign = 1 if wc.is_her(r["white"]) else -1
    line = [(p, sign * v) for p, v in r["line"]]
    if abs(line[0][1]) >= wc.EDGE: continue
    f = next(((i, v) for i, (p, v) in enumerate(line) if abs(v) >= wc.EDGE), None)
    if f is None: continue
    side = 1 if f[1] > 0 else -1
    after = [side * v for _, v in line[f[0]:]]
    if side == 1:
        fh += 1; hg += max(after) >= wc.WIN; hw += (sign * r["res"] == 1)
    else:
        fo += 1; og += max(after) >= wc.WIN; ow += (sign * r["res"] == -1)
print("   her games level at the book's end: first edge hers %d (winning size %d, won %d), the opponent's %d (winning size %d, won by the opponent %d)" % (fh, hg, hw, fo, og, ow))
# the same in the comparison games: the first edge's fate, per first edge
n1 = g1 = w1 = 0
for r in cr:
    line = r["line"]
    if abs(line[0][1]) >= wc.EDGE: continue
    f = next(((i, v) for i, (p, v) in enumerate(line) if abs(v) >= wc.EDGE), None)
    if f is None: continue
    side = 1 if f[1] > 0 else -1
    after = [side * v for _, v in line[f[0]:]]
    n1 += 1; g1 += max(after) >= wc.WIN; w1 += (side * r["res"] == 1)
print("   comparison games level at the book's end: first edges %d, reached winning size %d (%.0f%%), won %d (%.0f%%)" % (n1, g1, 100.0 * g1 / max(1, n1), w1, 100.0 * w1 / max(1, n1)))
# book edges: what became of them, hers for / against, and the comparison games
def book_fate(rs, pick):
    n = g_ = w = l = 0
    for r in rs:
        v0 = r["line"][0][1]
        if abs(v0) < wc.EDGE: continue
        side = 1 if v0 > 0 else -1
        ok = pick(r, side)
        if not ok: continue
        vals = [side * v for _, v in r["line"]]
        n += 1; g_ += max(vals) >= wc.WIN; w += (side * r["res"] == 1); l += (side * r["res"] == -1)
    return n, g_, w, l
hs_ = lambda r, side: (1 if wc.is_her(r["white"]) else -1) == side
os_ = lambda r, side: (1 if wc.is_her(r["white"]) else -1) != side
for nm, rs, pk in (("the book's edge was hers", hr, hs_), ("the book's edge was the opponent's", hr, os_), ("comparison games, the side with the book's edge", cr, lambda r, s: True)):
    n, g_, w, l = book_fate(rs, pk)
    print("   %-48s %4d ; reached winning size %3d (%.0f%%) ; won %3d (%.0f%%) ; lost %d" % (nm, n, g_, 100.0 * g_ / max(1, n), w, 100.0 * w / max(1, n), l))

# D. the six steps with the curve from the comparison games alone
print("\nD. the six steps with the curve fitted on the comparison games alone (her opponents' sides left out of the fit)")
tours = sorted({s["t"] for s in ss})
her_r = wc.mean([rat[s["engine"]] for s in hers])
tgap = 3578 - her_r
b0 = wc.measure(hers, curve, tours, tgap)
by_game = {}
for s in ss: by_game.setdefault(s["game"], []).append(s)
gl = sorted(by_game)
rng = random.Random(11); boots = []
for _ in range(NBOOT):
    bs = [s for g_ in (rng.choice(gl) for _ in gl) for s in by_game[g_]]
    boots.append(wc.measure([s for s in bs if s["her"]], [s for s in bs if s["game"] not in her_games], tours, tgap))
for i, (label, risk, did, good) in enumerate(wc.STEPS):
    f = lambda b: b["obs%d" % i] - b["exp%d" % i]
    v = [f(b) for b in boots]
    print("   %-38s cases %3d hers %3d curve %6.1f diff %+6.1f  95%%: %+6.1f to %+6.1f  99%%: %+6.1f to %+6.1f" % (
        label, b0["n%d" % i], b0["obs%d" % i], b0["exp%d" % i], f(b0), wc.pct(v, .025), wc.pct(v, .975), wc.pct(v, .005), wc.pct(v, .995)))
print("   wins by the chain: hers %d, the curve %.1f ; losses: hers %d, the curve %.1f ; for44 %+.2f against44 %+.2f" % (
    b0["w_obs"], b0["w_exp"], b0["l_obs"], b0["l_exp"], b0["for44"], b0["against44"]))
tf, ta = b0["t_for44"], b0["t_against44"]
print("   rank 50: from more wins %+.2f, from fewer losses %+.2f ; share from the 'for' side %.0f%%" % (tf, ta, 100 * tf / (tf + ta)))

# E. trades by release
print("\nE. pieces other than pawns and kings after move 20, by release")
for nm, pick in (("1.0.0", lambda r: "Trinity 1.0.0" in r["white"] + r["black"]), ("1.2.0", lambda r: "Trinity 1.2.0" in r["white"] + r["black"]),
                 ("the comparison games", lambda r: not her_row(r))):
    v = [r["left"]["40"][0] for r in rows if pick(r) and "40" in r["left"]]
    v30 = [r["left"]["60"][0] for r in rows if pick(r) and "60" in r["left"]]
    sd = (sum((x - wc.mean(v)) ** 2 for x in v) / max(1, len(v) - 1)) ** .5
    print("   %-21s move 20: %.2f (n %d, +/- %.2f) ; move 30: %.2f" % (nm, wc.mean(v), len(v), 1.96 * sd / len(v) ** .5, wc.mean(v30)))
