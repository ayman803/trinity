#!/usr/bin/env python3
"""Where the wins go missing: six steps from the opening to a result, engine by
engine, set against the rating gap to the opponent.
(Scout, 22 December 2026; rule and forecast in scout/2026-12-22-4.md, written
before any of these numbers was looked at.)

  gather  read the games and the referee's scores once; keep one record a game
          (names, result, the referee's line at every second move, pieces left
          at moves 20, 30 and 40).
          python3 scout/win-chain.py gather <a Trinity build> <out.json> <name>=<scores.jsonl>=<list of game files> [...]

  report  the six steps for Trinity against the curve fitted to the other
          engines (logistic in the rating gap, own level per tournament); what
          the curves give an engine rated <target> against her opponents; the
          second looks (trades, first edge, nothing-happened draws).
          python3 scout/win-chain.py report <gathered.json> <ratings file> [target rating, default 3578] [resamples, default 2000]

  pc      the six counts in the PC's games (records whose name starts with
          "pc"), hers next to her opponents' in the same games.
          python3 scout/win-chain.py pc <gathered.json>

The scores are the referee's (Stockfish, used purely to score positions; the
files were made by scout/chances.py and scout/edge-keeping.py). The Trinity
build is used only to list the legal moves of a position. A measuring tool
only: it changes nothing in the engine or the tests.
"""
import importlib.util, json, math, os, random, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EDGE, WIN = 30, 100          # an edge: +0.30 or better; winning size: +1.00 or better
MARKS = (40, 60, 80)         # half-moves: after move 20, 30, 40


def gather(args):
    ek = load("ek", "edge-keeping.py")
    ch, tp = ek.ch, ek.ch.tp
    engine, out = args[0], args[1]
    rows = []
    for spec_ in args[2:]:
        name, scores, lst = spec_.split("=")
        paths = [l.strip() for l in open(lst) if l.strip()]
        games = ek.read_games(engine, paths)
        ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(scores)) if r["cp"] is not None}
        for g in games:
            res = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}.get(g["result"])
            if res is None:
                continue
            line = []
            for ply in ek.grid(g):
                cp = ref.get((g["file"], ply))
                if cp is None:
                    continue
                line.append([ply, cp if g["white_first"] == (ply % 2 == 0) else -cp])
            bd = ch.Board(g["fen"] or tp.START)
            left = {}
            for i, u in enumerate(g["moves"]):
                bd.push(u)
                if i + 1 in MARKS:
                    pcs = [c for c in bd.sq.values() if c.lower() not in "pk"]
                    left[str(i + 1)] = [len(pcs), sum(1 for c in pcs if c.lower() == "q")]
            rows.append(dict(t=name, file=g["file"], white=g["white"], black=g["black"], res=res,
                             first=g["first"], plies=len(g["moves"]), line=line, left=left))
        print("%s: %d games read" % (name, sum(1 for r in rows if r["t"] == name)), file=sys.stderr)
    json.dump(rows, open(out, "w"))


def is_her(name):
    return name.lower().startswith("trinity")


def sides(rows, rat):
    """One record per engine per game (both engines rated, at least one scored position)."""
    out, left = [], {}
    for r in rows:
        rw, rb = rat.get(r["white"]), rat.get(r["black"])
        if rw is None or rb is None or not r["line"]:
            left[r["t"]] = left.get(r["t"], 0) + 1
            continue
        vals = [v for _, v in r["line"]]
        for sign, me, gap in ((1, r["white"], rw - rb), (-1, r["black"], rb - rw)):
            mine = [sign * v for v in vals]
            first = next((p for (p, v) in r["line"] if sign * v >= EDGE), None)
            out.append(dict(t=r["t"], game=r["t"] + "/" + r["file"], engine=me, her=is_her(me), gap=gap,
                            peak=max(mine), trough=min(mine), out=sign * r["res"], first_edge=first,
                            book=r["first"]))
    return out, left


# The six steps: (label, who is at risk, did it happen, which way is good for the engine)
STEPS = [
    ("edges for", lambda s: True, lambda s: s["peak"] >= EDGE, +1),
    ("edge grows to winning size", lambda s: s["peak"] >= EDGE, lambda s: s["peak"] >= WIN, +1),
    ("winning size is won", lambda s: s["peak"] >= WIN, lambda s: s["out"] == 1, +1),
    ("edges against", lambda s: True, lambda s: s["trough"] <= -EDGE, -1),
    ("edge against grows to winning size", lambda s: s["trough"] <= -EDGE, lambda s: s["trough"] <= -WIN, -1),
    ("winning size against is lost", lambda s: s["trough"] <= -WIN, lambda s: s["out"] == -1, -1),
]


def fit(data, tours, iters=30):
    """Logistic fit of y on gap/100 with one level per tournament. data: (tournament, gap, y). Returns {t: level}, slope."""
    k = len(tours)
    idx = {t: i for i, t in enumerate(tours)}
    n1 = sum(y for _, _, y in data)
    if len(data) < 8 or n1 == 0 or n1 == len(data):
        p = (n1 + 0.5) / (len(data) + 1.0)
        return {t: math.log(p / (1 - p)) for t in tours}, 0.0
    b = [0.0] * (k + 1)
    for _ in range(iters):
        g = [0.0] * (k + 1)
        H = [[0.0] * (k + 1) for _ in range(k + 1)]
        for t, gap, y in data:
            i = idx[t]
            x = gap / 100.0
            z = max(-30.0, min(30.0, b[i] + b[k] * x))
            p = 1.0 / (1.0 + math.exp(-z))
            w = p * (1 - p)
            d = y - p
            g[i] += d
            g[k] += d * x
            H[i][i] += w
            H[i][k] += w * x
            H[k][i] += w * x
            H[k][k] += w * x * x
        for i in range(k + 1):
            H[i][i] += 1e-3          # a touch of damping: keeps a tournament with few cases steady
        A = [H[i][:] + [g[i]] for i in range(k + 1)]
        ok = True
        for c in range(k + 1):
            piv = max(range(c, k + 1), key=lambda r_: abs(A[r_][c]))
            if abs(A[piv][c]) < 1e-12:
                ok = False
                break
            A[c], A[piv] = A[piv], A[c]
            for r_ in range(k + 1):
                if r_ != c:
                    f = A[r_][c] / A[c][c]
                    A[r_] = [a - f * bb for a, bb in zip(A[r_], A[c])]
        if not ok:
            break
        step = [A[i][k + 1] / A[i][i] for i in range(k + 1)]
        b = [bi + max(-2.0, min(2.0, si)) for bi, si in zip(b, step)]
        if max(abs(s_) for s_ in step) < 1e-7:
            break
    return {t: b[idx[t]] for t in tours}, b[k]


def prob(model, t, gap):
    lv, sl = model
    z = max(-30.0, min(30.0, lv[t] + sl * gap / 100.0))
    return 1.0 / (1.0 + math.exp(-z))


def models(others, tours):
    return [fit([(s["t"], s["gap"], 1 if did(s) else 0) for s in others if risk(s)], tours) for _, risk, did, _ in STEPS]


def chain(ms, t, gap):
    """Expected score of one game by the six curves, and its parts. Returns (score, win prob, loss prob, probs)."""
    p = [prob(m, t, gap) for m in ms]
    win = p[0] * p[1] * p[2]
    loss = p[3] * p[4] * p[5]
    return 0.5 + 0.5 * win - 0.5 * loss, win, loss, p


def measure(hers, others, tours, target_gap):
    """Everything that is resampled: per step (count, expected), the points, and the target reading."""
    ms = models(others, tours)
    res = {}
    for i, (label, risk, did, good) in enumerate(STEPS):
        at = [s for s in hers if risk(s)]
        res["n%d" % i] = len(at)
        res["obs%d" % i] = sum(1 for s in at if did(s))
        res["exp%d" % i] = sum(prob(ms[i], s["t"], s["gap"]) for s in at)
    n = float(len(hers)) or 1.0
    # points per 44 games, taken by the wins and losses the steps lead to
    w_obs = sum(1 for s in hers if s["peak"] >= WIN and s["out"] == 1)
    l_obs = sum(1 for s in hers if s["trough"] <= -WIN and s["out"] == -1)
    w_exp = sum(chain(ms, s["t"], s["gap"])[1] for s in hers)
    l_exp = sum(chain(ms, s["t"], s["gap"])[2] for s in hers)
    res["for44"] = 0.5 * (w_obs - w_exp) / n * 44
    res["against44"] = -0.5 * (l_obs - l_exp) / n * 44
    res["w_obs"], res["w_exp"], res["l_obs"], res["l_exp"] = w_obs, w_exp, l_obs, l_exp
    # each step alone, in points per 44 games: her rate at that step put into the curve's chain
    for i in range(6):
        tot = 0.0
        for s in hers:
            p = chain(ms, s["t"], s["gap"])[3][:]
            base = p[0] * p[1] * p[2] if i < 3 else p[3] * p[4] * p[5]
            if res["exp%d" % i] > 0:
                p[i] = min(1.0, p[i] * res["obs%d" % i] / res["exp%d" % i])
            new = p[0] * p[1] * p[2] if i < 3 else p[3] * p[4] * p[5]
            tot += 0.5 * (new - base) * (1 if i < 3 else -1)
        res["step44_%d" % i] = tot / n * 44
    # an engine at the target rating against her opponents (gap moved by target_gap)
    dw = sum(chain(ms, s["t"], s["gap"] + target_gap)[1] - chain(ms, s["t"], s["gap"])[1] for s in hers)
    dl = sum(chain(ms, s["t"], s["gap"] + target_gap)[2] - chain(ms, s["t"], s["gap"])[2] for s in hers)
    res["t_for44"] = 0.5 * dw / n * 44
    res["t_against44"] = -0.5 * dl / n * 44
    for i in range(6):
        res["t_rate%d" % i] = sum(prob(ms[i], s["t"], s["gap"] + target_gap) for s in hers) / n
        res["c_rate%d" % i] = sum(prob(ms[i], s["t"], s["gap"]) for s in hers) / n
    res["slopes"] = [m[1] for m in ms]
    return res


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))]


def mean(v):
    return sum(v) / len(v) if v else float("nan")


def report(args):
    rows = json.load(open(args[0]))
    ek = load("ek", "edge-keeping.py")
    rat = ek.read_ratings(args[1])
    target = int(args[2]) if len(args) > 2 else 3578
    nboot = int(args[3]) if len(args) > 3 else 2000
    rows = [r for r in rows if not r["t"].lower().startswith("pc")]
    ss, left = sides(rows, rat)
    tours = sorted({s["t"] for s in ss})
    hers = [s for s in ss if s["her"]]
    others = [s for s in ss if not s["her"]]
    print("games with both engines rated and scored: %d (left out: %s)" % (len(ss) // 2, left))
    print("her games: %d (%s); other engines' game-sides: %d" % (
        len(hers), ", ".join("%s %d" % (t, sum(1 for s in hers if s["t"] == t)) for t in tours), len(others)))
    her_r = {t: rat[next(s["engine"] for s in hers if s["t"] == t)] for t in tours if any(s["t"] == t for s in hers)}
    print("her rating by tournament: %s ; target rating %d" % (her_r, target))
    tgap = target - mean([her_r[s["t"]] for s in hers])
    print("her average gap to her opponents: %+.0f ; her result: W%d D%d L%d (%.1f%%)" % (
        mean([s["gap"] for s in hers]), sum(1 for s in hers if s["out"] == 1), sum(1 for s in hers if s["out"] == 0),
        sum(1 for s in hers if s["out"] == -1), 100 * mean([0.5 + 0.5 * s["out"] for s in hers])))
    base = measure(hers, others, tours, tgap)

    by_game = {}
    for s in ss:
        by_game.setdefault(s["game"], []).append(s)
    games_t = {t: sorted(g for g in by_game if by_game[g][0]["t"] == t) for t in tours}
    rng = random.Random(11)
    boots = []
    for _ in range(nboot):
        pick = []
        for t in tours:
            gl = games_t[t]
            pick += [rng.choice(gl) for _ in gl]
        bs = [s for g in pick for s in by_game[g]]
        boots.append(measure([s for s in bs if s["her"]], [s for s in bs if not s["her"]], tours, tgap))

    def rng_of(fn, lo, hi):
        v = [fn(b) for b in boots]
        return pct(v, lo), pct(v, hi)

    print("\nThe six steps: her count against the curve of the other engines (an engine of her rating in her games)")
    print("%-38s %5s %5s %7s %7s  %-17s %-17s %8s" % ("step", "cases", "hers", "curve", "diff", "95% range", "99% range", "pts/44"))
    for i, (label, risk, did, good) in enumerate(STEPS):
        d = base["obs%d" % i] - base["exp%d" % i]
        f = lambda b, i=i: b["obs%d" % i] - b["exp%d" % i]
        l95, h95 = rng_of(f, 0.025, 0.975)
        l99, h99 = rng_of(f, 0.005, 0.995)
        s44 = base["step44_%d" % i]
        print("%-38s %5d %5d %7.1f %+7.1f  %+6.1f to %+6.1f  %+6.1f to %+6.1f %+8.2f%s" % (
            label + (" (fewer is better)" if good < 0 else ""), base["n%d" % i], base["obs%d" % i], base["exp%d" % i], d,
            l95, h95, l99, h99, s44, ""))
    print("slope of each curve (change in log-odds per 100 rating points): " + ", ".join("%+.2f" % s_ for s_ in base["slopes"]))
    print("\nPoints per 44 games against the curve")
    for key, name in (("for44", "the three 'for' steps together (wins from winning size)"),
                      ("against44", "the three 'against' steps together (losses avoided)")):
        l, h = rng_of(lambda b, key=key: b[key], 0.025, 0.975)
        print("  %-58s %+5.2f  (95%%: %+.2f to %+.2f)" % (name, base[key], l, h))
    print("  wins by this chain: hers %d, the curve %.1f ; losses: hers %d, the curve %.1f" % (
        base["w_obs"], base["w_exp"], base["l_obs"], base["l_exp"]))
    l, h = rng_of(lambda b: b["against44"] - b["for44"], 0.025, 0.975)
    print("  'against' minus 'for': %+.2f (95%%: %+.2f to %+.2f)" % (base["against44"] - base["for44"], l, h))

    print("\nAn engine rated %d against her opponents, by the same curves (her rating %+.0f)" % (target, tgap))
    for i, (label, _, _, _) in enumerate(STEPS):
        print("  %-38s curve at her rating %5.1f%% ; at %d %5.1f%%" % (label, 100 * base["c_rate%d" % i], target, 100 * base["t_rate%d" % i]))
    tf, ta = base["t_for44"], base["t_against44"]
    share = lambda b: b["t_for44"] / (b["t_for44"] + b["t_against44"]) if (b["t_for44"] + b["t_against44"]) else float("nan")
    l, h = rng_of(share, 0.025, 0.975)
    print("  extra points per 44 games: from more wins %+.2f, from fewer losses %+.2f, together %+.2f" % (tf, ta, tf + ta))
    print("  share from the 'for' side: %.0f%% (95%%: %.0f%% to %.0f%%)" % (100 * share(base), 100 * l, 100 * h))

    # second looks
    print("\nSecond looks (exploratory)")
    her_games = {s["game"] for s in hers}
    row_of = {r["t"] + "/" + r["file"]: r for r in rows}
    used = set(by_game)
    wts = {t: sum(1 for g in her_games if by_game[g][0]["t"] == t) for t in tours}
    tot = float(sum(wts.values()))

    def weighted(fn, games):
        """Mean of fn over games, the tournaments weighted to her mix."""
        acc, wsum = 0.0, 0.0
        for t in tours:
            v = [fn(row_of[g]) for g in games if by_game[g][0]["t"] == t]
            v = [x for x in v if x is not None]
            if v and wts[t]:
                acc += wts[t] * mean(v)
                wsum += wts[t]
        return acc / wsum if wsum else float("nan")

    def boot_diff(fn, n=1000):
        r2 = random.Random(5)
        ds = []
        for _ in range(n):
            hg, og = [], []
            for t in tours:
                gl = games_t[t]
                for g in (r2.choice(gl) for _ in gl):
                    (hg if g in her_games else og).append(g)
            a, b = weighted(fn, hg), weighted(fn, og)
            if a == a and b == b:
                ds.append(a - b)
        return pct(ds, 0.025), pct(ds, 0.975)

    other_games = [g for g in used if g not in her_games]
    print("a. trades: pieces other than pawns and kings on the board (both sides), her games against the other games (weighted to her tournaments)")
    for m in MARKS:
        fn = lambda r, m=m: (r["left"].get(str(m)) or [None])[0]
        a, b = weighted(fn, her_games), weighted(fn, other_games)
        l, h = boot_diff(fn)
        print("   after move %d: hers %.2f, the others %.2f, difference %+.2f (95%%: %+.2f to %+.2f)" % (m // 2, a, b, a - b, l, h))
    fn = lambda r: (None if "60" not in r["left"] else (1.0 if r["left"]["60"][1] == 2 else 0.0))
    a, b = weighted(fn, her_games), weighted(fn, other_games)
    l, h = boot_diff(fn)
    print("   both queens still on after move 30: hers %.0f%%, the others %.0f%%, difference %+.0f points (95%%: %+.0f to %+.0f)" % (
        100 * a, 100 * b, 100 * (a - b), 100 * l, 100 * h))
    fn = lambda r: 1.0 if r["plies"] >= 60 else 0.0
    print("   (games that reached move 30: hers %.0f%%, the others %.0f%%)" % (100 * weighted(fn, her_games), 100 * weighted(fn, other_games)))

    print("b. the move at which the first edge (+0.30) appears, games with an edge only")
    hf = [(s["first_edge"] + 1) // 2 for s in hers if s["first_edge"] is not None]
    of = [(s["first_edge"] + 1) // 2 for s in others if s["first_edge"] is not None]
    med = lambda v: sorted(v)[len(v) // 2] if v else float("nan")
    print("   hers: median move %s (n %d), by move 25: %.0f%% ; the others: median move %s (n %d), by move 25: %.0f%%" % (
        med(hf), len(hf), 100 * mean([1.0 if x <= 25 else 0.0 for x in hf]), med(of), len(of), 100 * mean([1.0 if x <= 25 else 0.0 for x in of])))
    hb = [(s["first_edge"] - s["book"]) / 2.0 for s in hers if s["first_edge"] is not None]
    ob = [(s["first_edge"] - s["book"]) / 2.0 for s in others if s["first_edge"] is not None]
    print("   moves after the end of the book: hers median %.0f, the others %.0f" % (med(hb), med(ob)))

    print("c. drawn games in which neither side ever reached 0.30 at a scored position, as a share of drawn games")
    quiet = lambda g: max(abs(v) for _, v in row_of[g]["line"]) < EDGE
    hd = [g for g in her_games if row_of[g]["res"] == 0]
    od = [g for g in other_games if row_of[g]["res"] == 0]
    for t in tours:
        h_ = [g for g in hd if by_game[g][0]["t"] == t]
        o_ = [g for g in od if by_game[g][0]["t"] == t]
        if h_:
            print("   %-24s hers %d of %d (%.0f%%) ; the others %d of %d (%.0f%%)" % (
                t, sum(map(quiet, h_)), len(h_), 100 * mean([1.0 if quiet(g) else 0.0 for g in h_]),
                sum(map(quiet, o_)), len(o_), 100 * mean([1.0 if quiet(g) else 0.0 for g in o_]) if o_ else float("nan")))
    fn = lambda r: None if r["res"] != 0 else (1.0 if max(abs(v) for _, v in r["line"]) < EDGE else 0.0)
    a, b = weighted(fn, her_games), weighted(fn, other_games)
    l, h = boot_diff(fn)
    print("   all, weighted to her tournaments: hers %.0f%%, the others %.0f%%, difference %+.0f points (95%%: %+.0f to %+.0f)" % (
        100 * a, 100 * b, 100 * (a - b), 100 * l, 100 * h))
    fn = lambda r: None if r["res"] != 0 else r["plies"] / 2.0
    print("   length of drawn games (moves): hers %.0f, the others %.0f" % (weighted(fn, her_games), weighted(fn, other_games)))

    print("\nBy tournament: her counts (cases/hers/curve) for the six steps")
    ms = models(others, tours)
    for t in tours:
        ht = [s for s in hers if s["t"] == t]
        if not ht:
            continue
        cells = []
        for i, (label, risk, did, good) in enumerate(STEPS):
            at = [s for s in ht if risk(s)]
            cells.append("%d/%d/%.1f" % (len(at), sum(1 for s in at if did(s)), sum(prob(ms[i], s["t"], s["gap"]) for s in at)))
        print("   %-24s (%d games, W%d D%d L%d) %s" % (t, len(ht), sum(1 for s in ht if s["out"] == 1),
              sum(1 for s in ht if s["out"] == 0), sum(1 for s in ht if s["out"] == -1), "  ".join(cells)))


def pc(args):
    rows = [r for r in json.load(open(args[0])) if r["t"].lower().startswith("pc") and r["line"]]
    hs, os_ = [], []
    for r in rows:
        vals = [v for _, v in r["line"]]
        for sign, me in ((1, r["white"]), (-1, r["black"])):
            mine = [sign * v for v in vals]
            (hs if is_her(me) else os_).append(dict(peak=max(mine), trough=min(mine), out=sign * r["res"]))
    print("the PC's games: %d ; she W%d D%d L%d" % (len(rows), sum(1 for s in hs if s["out"] == 1),
          sum(1 for s in hs if s["out"] == 0), sum(1 for s in hs if s["out"] == -1)))
    print("%-38s %-22s %-22s" % ("step", "she", "her opponents (same games)"))
    for label, risk, did, good in STEPS:
        cell = lambda v: "%d of %d (%.0f%%)" % (sum(1 for s in v if risk(s) and did(s)), sum(1 for s in v if risk(s)),
                                               100.0 * sum(1 for s in v if risk(s) and did(s)) / max(1, sum(1 for s in v if risk(s))))
        print("%-38s %-22s %-22s" % (label, cell(hs), cell(os_)))


if __name__ == "__main__":
    {"gather": gather, "report": report, "pc": pc}[sys.argv[1]](sys.argv[2:])
