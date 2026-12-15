#!/usr/bin/env python3
"""Draw share: does an engine draw more than its neighbours do at the same rating gap?
(Scout, 15 December 2026; the Visiting Referee's check on "she doesn't create winning chances":
the steepness of scout/steepness.py counts a draw as half, so an engine that turns some wins AND
some losses into draws keeps its steepness; this counts wins, draws and losses separately.)

Reads the table saved by the steepness run (scout/data/2026-12-14/ccrl-results-by-opponent.json:
each engine's wins, draws and losses against each opponent, with the rating gap). Results only.

For each engine three numbers are fitted to its results by opponent:
    x = k (d + c) ln(10) / 400      d = its rating minus the opponent's, c its own offset, k its steepness
    win  = 1 / (1 + exp(-(x - a)))
    loss = 1 / (1 + exp(-(-x - a)))
    draw = the rest
a is its DRAW NUMBER: the larger, the more of its games are drawn at any given gap.
Shown beside it: the draw share that a gives against an equal opponent. Margins: the engine's
games drawn again at random.

    python3 scout/draw-share.py <ccrl-results-by-opponent.json> [engine name starts with, default Trinity]

It is a measuring tool only: it changes nothing in the engine or the tests.
"""
import json, math, random, sys

sys.dont_write_bytecode = True
SETS = 1000
LN = math.log(10) / 400


def logistic(z):
    return 1 / (1 + math.exp(-max(-700.0, min(700.0, z))))


def probs(k, c, a, d):
    x = k * (d + c) * LN
    pw, pl = logistic(x - a), logistic(-x - a)
    return pw, max(1e-12, 1 - pw - pl), pl


def loglik(th, rows):
    k, c, a = th
    if a <= 0.01 or k <= 0.01:
        return -1e18
    s = 0.0
    for d, w, dr, l in rows:
        pw, pd, pl = probs(k, c, a, d)
        s += w * math.log(max(pw, 1e-300)) + dr * math.log(pd) + l * math.log(max(pl, 1e-300))
    return s


def fit(rows, start=(1.0, 0.0, 2.0), fixed=None):
    """Newton with numerical derivatives; fixed = {index: value} holds a number still."""
    th = list(start)
    for i, v in (fixed or {}).items():
        th[i] = v
    free = [i for i in range(3) if i not in (fixed or {})]
    step = (1e-3, 0.05, 1e-3)
    f = loglik(th, rows)
    for _ in range(80):
        g, H = [], [[0.0] * len(free) for _ in free]
        for a_, i in enumerate(free):
            tp, tm = th[:], th[:]
            tp[i] += step[i]
            tm[i] -= step[i]
            fp, fm = loglik(tp, rows), loglik(tm, rows)
            g.append((fp - fm) / (2 * step[i]))
            H[a_][a_] = (fp - 2 * f + fm) / step[i] ** 2
            for b_ in range(a_):
                j = free[b_]
                tpp = th[:]
                tpp[i] += step[i]
                tpp[j] += step[j]
                H[a_][b_] = H[b_][a_] = (loglik(tpp, rows) - fp - loglik([th[q] + (step[q] if q == j else 0) for q in range(3)], rows) + f) / (step[i] * step[j])
        lam, moved = 1e-6, False
        while lam < 1e8:
            A = [[-H[r][q] + (lam * (1 + abs(H[r][r])) if r == q else 0.0) for q in range(len(free))] for r in range(len(free))]
            try:
                dx = solve(A, g)
            except ZeroDivisionError:
                lam *= 10
                continue
            new = th[:]
            for a_, i in enumerate(free):
                new[i] += dx[a_]
            fn = loglik(new, rows)
            if fn > f:
                gain, th, f, moved = fn - f, new, fn, True
                break
            lam *= 10
        if not moved or gain < 1e-9:
            break
    return th


def solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        if abs(M[c][c]) < 1e-14:
            raise ZeroDivisionError
        for r in range(n):
            if r != c:
                m = M[r][c] / M[c][c]
                M[r] = [x - m * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def again(rows, rng):
    flat, weights = [], []
    for i, (d, w, dr, l) in enumerate(rows):
        for j, n in enumerate((w, dr, l)):
            if n:
                flat.append((i, j))
                weights.append(n)
    new = {}
    for i, j in rng.choices(flat, weights=weights, k=sum(weights)):
        new.setdefault(i, [0, 0, 0])[j] += 1
    return [(rows[i][0], v[0], v[1], v[2]) for i, v in new.items()]


def equal_draw(a):
    return 1 - 2 / (1 + math.exp(a))


def main(args):
    data = json.load(open(args[0]))
    who = args[1] if len(args) > 1 else "Trinity"
    rng = random.Random(15122026)
    out = []
    for e in data["engines"]:
        rows = [(o["rating_gap"], o["wins"], o["draws"], o["losses"]) for o in e["by_opponent"] if o["wins"] + o["draws"] + o["losses"]]
        th = fit(rows)
        boots = sorted(fit(again(rows, rng), start=th)[2] for _ in range(SETS))
        n = sum(w + d + l for _, w, d, l in rows)
        out.append(dict(name=e["engine"], rows=rows, k=th[0], c=th[1], a=th[2], lo=boots[int(0.025 * SETS)], hi=boots[int(0.975 * SETS) - 1],
                        games=n, draws=sum(r[2] for r in rows) / n, four="4CPU" in e["engine"]))
    her = next(e for e in out if e["name"].startswith(who))
    others = [e for e in out if e is not her]
    print("%-34s %5s %6s  %-24s %s" % ("engine", "games", "draws", "draw number a (95%)", "draw share against an equal opponent"))
    for e in sorted(out, key=lambda e: -e["a"]):
        print("%-34s %5d %5.1f%%  %5.2f (%4.2f to %4.2f)      %5.1f%%%s" % (
            e["name"][:34], e["games"], 100 * e["draws"], e["a"], e["lo"], e["hi"], 100 * equal_draw(e["a"]), "   <-- her" if e is her else ""))
    for label, pool in (("all %d neighbours" % len(others), others), ("the %d one-CPU neighbours" % sum(1 for e in others if not e["four"]), [e for e in others if not e["four"]])):
        aa = [e["a"] for e in pool]
        mean = sum(aa) / len(aa)
        sd = (sum((x - mean) ** 2 for x in aa) / (len(aa) - 1)) ** 0.5
        place = 1 + sum(1 for x in aa if x > her["a"])
        verdict = "DRAWISH: her whole range lies above their average" if her["lo"] > mean else (
            "fewer draws than they, whole range" if her["hi"] < mean else "not shown: her range includes their average")
        print("\n%s: average a %.3f (draw share against an equal %.1f%%), standard deviation %.3f" % (label, mean, 100 * equal_draw(mean), sd))
        print("   her a %.3f (%.3f to %.3f), draw share against an equal %.1f%% (%.1f%% to %.1f%%); her place %d of %d (1 = most draws); rule: %s" % (
            her["a"], her["lo"], her["hi"], 100 * equal_draw(her["a"]), 100 * equal_draw(her["lo"]), 100 * equal_draw(her["hi"]), place, len(aa) + 1, verdict))
    # her results by band against what the one-CPU neighbours' average draw number and steepness give (her own offset refitted)
    pool = [e for e in others if not e["four"]]
    ka, aa = sum(e["k"] for e in pool) / len(pool), sum(e["a"] for e in pool) / len(pool)
    th = fit(her["rows"], start=(ka, her["c"], aa), fixed={0: ka, 2: aa})
    print("\nher games by opponent rating; expected = the one-CPU neighbours' average curve and draw number (%.2f), her own offset refitted (%+.0f)" % (aa, th[1]))
    print("%-32s %5s  %-16s %-22s" % ("opponents rated", "games", "her W / D / L", "expected W / D / L"))
    for title, keep in (("50 or more above her", lambda d: d <= -50), ("within 50", lambda d: -50 < d < 50), ("50 or more below her", lambda d: d >= 50), ("all", lambda d: True)):
        rs = [r for r in her["rows"] if keep(r[0])]
        n = sum(r[1] + r[2] + r[3] for r in rs)
        ew = ed = el = 0.0
        for d, w, dr, l in rs:
            pw, pd, pl = probs(th[0], th[1], th[2], d)
            m = w + dr + l
            ew, ed, el = ew + m * pw, ed + m * pd, el + m * pl
        print("%-32s %5d  %3d / %3d / %3d   %5.1f / %5.1f / %5.1f" % (title, n, sum(r[1] for r in rs), sum(r[2] for r in rs), sum(r[3] for r in rs), ew, ed, el))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
