#!/usr/bin/env python3
"""What the numbers of scout/sides-check.py read when nothing is wrong, and how sure they can be.
(Scout, 14 December 2026; asked for by the Visiting Referee's verdict on "converting leads" and
by Ayman's decision of 13 December on the slow-clock count)

sides-check.py compares what she makes of a lead with what her opponents make of the same lead,
with her overall standing taken out. On made-up games two of its numbers were not exactly zero
when nothing was wrong. This tool measures that on games made up from HER OWN data:

  1. it fits, to the real positions and results of one time control, a model in which nothing is
     wrong: against each opponent she has one standing, a lead is worth the same to whoever has
     it, and draws are as likely after her leads as after theirs. Three different draw models
     are fitted (wins and losses as log-odds; wins over losses; a normal curve);
  2. it plays the real games again under each fitted model (same games, same positions, same
     leads; one new result a game, drawn from the model at the game's last scored position);
  3. it prints, for each number of sides-check.py: the measured value, what the made-up games
     give on average and in 95% of cases, and the measured value with that average taken off.

  null    python3 scout/sides-null.py null <sides.txt> <referee scores.jsonl> <time control, e.g. 10+0.1> [made-up sets, default 200]

  power   how often a planted fault of a given size would show, at a given number of games
          (games drawn again and again from the real ones, results from the fitted model, with
          her leads made to end drawn more often, or played worse, by a set amount):

          python3 scout/sides-null.py power <sides.txt> <referee scores.jsonl> <time control> <games> [made-up sets, default 200]

  recover does the correction give back a fault that is really there? (the Visiting Referee's
          question of 14 December: the nothing-wrong model is fitted to her own games, so a real
          fault could be soaked up by the fit and the correction would then hide it.) Games are
          made up with a planted fault; each made-up set is then treated exactly like the real
          games (model fitted to it, made-up games from that fit, their average taken off). The
          corrected number is set against what the fault really moves the number by.

          python3 scout/sides-null.py recover <sides.txt> <referee scores.jsonl> <time control> [planted sets, default 20] [made-up sets for each, default 60]

DROP=11 in front leaves out game file 11, as in sides-check.py. A measuring tool only.
"""
import importlib.util, math, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("sc", os.path.join(HERE, "sides-check.py"))
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)
import numpy as np

EDGES = (0.3, 0.5, 1.0, 1.5, 2.5)             # sizes of lead: level, then five steps
J = sc.JUDGED
MODELS = (("a", "wins and losses as log-odds"), ("b", "wins over losses"), ("c", "normal curve"))
_phi = np.vectorize(lambda v: 0.5 * (1 + math.erf(v / math.sqrt(2))))


def band(lead):
    a = np.abs(lead)
    k = np.zeros(len(lead), dtype=int)
    for e in EDGES:
        k += (a >= e)
    return np.where(lead >= 0, k, -k)


def probs(model, x, c):
    """Win, draw, loss for standing x and draw term c."""
    if model == "a":
        pw, pl = 1 / (1 + np.exp(-(x - c))), 1 / (1 + np.exp(-(-x - c)))
    elif model == "b":
        z = np.exp(x) + np.exp(-x) + np.exp(c)
        pw, pl = np.exp(x) / z, np.exp(-x) / z
    else:
        pw, pl = _phi(x - c), _phi(-x - c)
    pd = np.clip(1 - pw - pl, 1e-9, 1)
    return np.clip(pw, 1e-9, 1), pd, np.clip(pl, 1e-9, 1)


class Null:
    """x = standing against the opponent + worth of the lead against that opponent (the same size, with the other sign,
    for the other side); draw term = one for the opponent + one for the size of the lead (the same whoever has it).
    The worth of a lead may differ from opponent to opponent; where an opponent has few positions it is held
    close to the worth it has against all of them (a small penalty)."""
    PEN = float(os.environ.get("PEN", "2.0"))            # PEN=0 in front: no holding close (to see what the penalty does)

    def __init__(s, model, K):
        s.model, s.K = model, K
        s.theta = np.concatenate([np.zeros(K), np.full(K, 1.5 if model != "b" else 2.0), np.array([0.3, 0.7, 1.2, 2.0, 3.2]), np.zeros(5), np.zeros(5 * K)])

    def xc(s, theta, o, b, dx=0.0, dc=0.0):
        K = s.K
        g = np.concatenate([[0.0], theta[2 * K:2 * K + 5]])
        h = np.concatenate([[0.0], theta[2 * K + 5:2 * K + 10]])
        dg = np.concatenate([np.zeros((K, 1)), theta[2 * K + 10:].reshape(K, 5)], axis=1)
        ab = np.abs(b)
        x = theta[o] + np.sign(b) * (g[ab] + dg[o, ab]) + dx
        c = theta[K + o] + h[ab] + dc
        return x, c

    def loglik(s, theta, cells):
        o, b, n = cells
        x, c = s.xc(theta, o, b)
        pw, pd, pl = probs(s.model, x, c)
        return float((n[:, 0] * np.log(pw) + n[:, 1] * np.log(pd) + n[:, 2] * np.log(pl)).sum()) - s.PEN * float((theta[2 * s.K + 10:] ** 2).sum())

    def fit(s, cells):
        th = s.theta.copy()
        f = s.loglik(th, cells)
        P = len(th)
        I = np.eye(P)
        for it in range(100):
            e = 1e-4
            fp = np.array([s.loglik(th + e * I[i], cells) for i in range(P)])
            fm = np.array([s.loglik(th - e * I[i], cells) for i in range(P)])
            g = (fp - fm) / (2 * e)
            H = np.diag((fp - 2 * f + fm) / e ** 2)
            for i in range(P):
                for j in range(i):
                    H[i, j] = H[j, i] = (s.loglik(th + e * (I[i] + I[j]), cells) - fp[i] - fp[j] + f) / e ** 2
            lam, moved = 1e-3, False
            while lam < 1e9:
                try:
                    step = np.linalg.solve(-H + lam * I, g)
                except np.linalg.LinAlgError:
                    lam *= 10
                    continue
                fc = s.loglik(th + step, cells)
                if np.isfinite(fc) and fc > f:
                    gain = fc - f
                    th, f, moved = th + step, fc, True
                    break
                lam *= 10
            if not moved or gain < 1e-6:
                break
        s.theta, s.ll = th, f
        return s


def load(args):
    d = sc.load(args[:2])
    m = d["clock"] == args[2]
    if m.sum() < 200:
        sys.exit("too few positions at time control %s" % args[2])
    fen = [f for f, k in zip(d["fen"], m) if k]
    d = dict(lead=d["lead"][m], res=d["res"][m], opp=d["opp"][m], game=d["game"][m], clock=d["clock"][m])
    d["ply"] = np.array([2 * int(f.split()[5]) + (f.split()[1] == "b") for f in fen])
    return d


def structure(d):
    opps = sorted(set(d["opp"]))
    oi = np.array([opps.index(o) for o in d["opp"]])
    b = band(d["lead"])
    games, gi = np.unique(d["game"], return_inverse=True)
    last = np.zeros(len(games), dtype=int)                 # index of each game's last scored position
    order = np.argsort(d["ply"], kind="stable")
    last[gi[order]] = order
    return opps, oi, b, games, gi, last


def cells_of(oi, b, res, K):
    n = np.zeros((K, 11, 3))
    for j, r in enumerate((1.0, 0.5, 0.0)):
        np.add.at(n[:, :, j], (oi[res == r], b[res == r] + 5), 1)
    o, bb = np.meshgrid(np.arange(K), np.arange(-5, 6), indexing="ij")
    return o.ravel(), bb.ravel(), n.reshape(-1, 3)


def numbers(d, opps):
    """The numbers of sides-check.py for one set of positions and results (lead 0.5 to 1.5)."""
    out = {}
    allm = np.ones(len(d["lead"]), dtype=bool)
    S = sc.game_table(d, allm).sum(axis=0)
    tw, td, tl = sc.wdl(S, 1 + 2 * J)
    ow, od, ol = sc.wdl(S, 2 + 2 * J)
    out["rule: she minus her opponents at the same lead"] = 100 * (sc.score_of(tw, td, tl) - sc.score_of(ol, od, ow)) if min(tw + td + tl, ow + od + ol) else float("nan")
    acc = {k: [0.0, 0.0] for k in ("own a", "own b", "theirs a", "theirs b", "draw")}
    for o in opps:
        So = sc.game_table(d, d["opp"] == o).sum(axis=0)
        na, nb, nl = sum(sc.wdl(So, 1 + 2 * J)), sum(sc.wdl(So, 2 + 2 * J)), sum(sc.wdl(So, 0))
        if min(na, nb, nl) < 20:
            continue
        w = na + nb
        for form in "ab":
            acc["own " + form][0] += w * sc.adjusted(So, J, form, "own")
            acc["own " + form][1] += w
            acc["theirs " + form][0] += w * sc.adjusted(So, J, form, "theirs")
            acc["theirs " + form][1] += w
        acc["draw"][0] += w * (sc.standing(*sc.wdl(So, 1 + 2 * J), "a")[1] - sc.standing(*sc.wdl(So, 2 + 2 * J), "a")[1])
        acc["draw"][1] += w
    names = {"own a": "wins against losses only, form (a)", "own b": "wins against losses only, form (b)",
             "theirs a": "with draws, form (a)", "theirs b": "with draws, form (b)", "draw": "draw term, she ahead minus opponent ahead"}
    for k, v in acc.items():
        out[names[k]] = v[0] / v[1] if v[1] else float("nan")
    return out


def replay(model, rng, oi, b, gi, last, dx_ahead=0.0, dc_ahead=0.0):
    """One new result a game from the fitted model at the game's last scored position."""
    o, bb = oi[last], b[last]
    ahead = (bb >= 2) & (bb <= 3)                           # she is ahead by 0.5 to 1.5 there
    x, c = model.xc(model.theta, o, bb, dx_ahead * ahead, dc_ahead * ahead)
    pw, pd, pl = probs(model.model, x, c)
    u = rng.random(len(o))
    r = np.where(u < pw, 1.0, np.where(u < pw + pd, 0.5, 0.0))
    return r[gi]


def boot_margin(d, opps, rng, reps=300):
    games, gi = np.unique(d["game"], return_inverse=True)
    idx_of = [np.nonzero(gi == k)[0] for k in range(len(games))]
    by_opp = {}
    for k, ix in enumerate(idx_of):
        by_opp.setdefault(d["opp"][ix[0]], []).append(k)
    vals = []
    for _ in range(reps):
        pick = np.concatenate([rng.choice(v, size=len(v)) for v in by_opp.values()])
        ix = np.concatenate([idx_of[k] for k in pick])
        g2 = np.repeat(np.arange(len(pick)), [len(idx_of[k]) for k in pick])
        vals.append(numbers(dict(lead=d["lead"][ix], res=d["res"][ix], opp=d["opp"][ix], game=g2, clock=d["clock"][ix]), opps))
    return {k: (np.nanpercentile([v[k] for v in vals], 2.5), np.nanpercentile([v[k] for v in vals], 97.5)) for k in vals[0]}


def null(args):
    d = load(args)
    reps = int(args[3]) if len(args) > 3 else 200
    rng = np.random.default_rng(14)
    opps, oi, b, games, gi, last = structure(d)
    print("time control %s: %d positions of %d games; opponents %s" % (args[2], len(d["lead"]), len(games), ", ".join(opps)))
    real = numbers(d, opps)
    marg = boot_margin(d, opps, rng)
    cells = cells_of(oi, b, d["res"], len(opps))
    sims = {}
    for m, name in MODELS:
        mod = Null(m, len(opps)).fit(cells)
        vals = []
        for _ in range(reps):
            dd = dict(d)
            dd["res"] = replay(mod, rng, oi, b, gi, last)
            vals.append(numbers(dd, opps))
        sims[m] = vals
        print("  draw model (%s) %s: fitted, log-likelihood %.1f; her standing by opponent %s" % (m, name, mod.ll, " ".join("%+.2f" % v for v in mod.theta[:len(opps)])))
    print("\n%-48s %9s %22s | when nothing is wrong (mean; 95%% of made-up sets), by draw model, and the measured value with that mean taken off" % ("lead 0.5 to 1.5", "measured", "95% (games resampled)"))
    for k in real:
        line = "%-48s %+9.2f   (%+6.2f to %+6.2f)   |" % (k, real[k], marg[k][0], marg[k][1])
        for m, _ in MODELS:
            v = np.array([x[k] for x in sims[m]])
            mu = np.nanmean(v)
            line += "  (%s) %+.2f (%+.2f to %+.2f) -> %+.2f (%+.2f to %+.2f) |" % (m, mu, np.nanpercentile(v, 2.5), np.nanpercentile(v, 97.5), real[k] - mu, marg[k][0] - mu, marg[k][1] - mu)
        print(line)


def power(args):
    d = load(args)
    n_games = int(args[3])
    reps = int(args[4]) if len(args) > 4 else 200
    rng = np.random.default_rng(15)
    opps, oi, b, games, gi, last = structure(d)
    cells = cells_of(oi, b, d["res"], len(opps))
    idx_of = [np.nonzero(gi == k)[0] for k in range(len(games))]
    by_opp = {}
    for k in range(len(games)):
        by_opp.setdefault(oi[idx_of[k][0]], []).append(k)
    print("time control %s: fitted on %d games; made-up sets of %d games (%d sets each)" % (args[2], len(games), n_games, reps))
    for m, name in MODELS:
        mod = Null(m, len(opps)).fit(cells)
        # what a planted fault is worth in points of a hundred, in the positions where she is ahead by 0.5 to 1.5
        sel = (b >= 2) & (b <= 3)
        def worth(dx, dc):
            x, c = mod.xc(mod.theta, oi[sel], b[sel], dx, dc)
            pw, pd, pl = probs(m, x, c)
            return 100 * float(np.mean(pw + pd / 2))
        base = worth(0, 0)
        print("draw model (%s) %s" % (m, name))
        for label, dx, dc in (("nothing wrong", 0.0, 0.0), ("her leads end drawn more often", 0.0, 0.35), ("her leads end drawn more often, twice that", 0.0, 0.7),
                              ("she plays a lead worse", -0.35, 0.0), ("she plays a lead worse, twice that", -0.7, 0.0)):
            size = worth(dx, dc) - base
            vals = []
            for _ in range(reps):
                pick = np.concatenate([rng.choice(v, size=max(1, round(n_games * len(v) / len(games)))) for v in by_opp.values()])
                ix = np.concatenate([idx_of[k] for k in pick])
                g2 = np.repeat(np.arange(len(pick)), [len(idx_of[k]) for k in pick])
                l2 = np.zeros(len(pick), dtype=int)
                pos = np.cumsum([0] + [len(idx_of[k]) for k in pick])
                for q, k in enumerate(pick):
                    l2[q] = pos[q] + int(np.nonzero(idx_of[k] == last[k])[0][0])
                res = replay(mod, rng, oi[ix], b[ix], g2, l2, dx, dc)
                vals.append(numbers(dict(lead=d["lead"][ix], res=res, opp=d["opp"][ix], game=g2, clock=d["clock"][ix]), opps))
            txt = []
            for k in vals[0]:
                v = np.array([x[k] for x in vals])
                txt.append("%s %+.1f (%+.1f to %+.1f)" % (k.split(",")[0] + ("" if "form" not in k else " " + k[-3:]), np.nanmean(v), np.nanpercentile(v, 2.5), np.nanpercentile(v, 97.5)))
            print("   %-44s (true size %+.1f points): %s" % (label, size, " | ".join(txt)))


def recover(args):
    d = load(args)
    n_plant = int(args[3]) if len(args) > 3 else 20
    n_made = int(args[4]) if len(args) > 4 else 60
    rng = np.random.default_rng(16)
    opps, oi, b, games, gi, last = structure(d)
    K = len(opps)
    gm = os.environ.get("PLANT", "a")                             # PLANT=b in front: the faults are planted with draw model (b), corrected with (a)
    gen = Null(gm, K).fit(cells_of(oi, b, d["res"], K))           # the world the planted sets are made in
    sel = (b >= 2) & (b <= 3)

    def worth(dx, dc):
        x, c = gen.xc(gen.theta, oi[sel], b[sel], dx, dc)
        pw, pd, pl = probs(gm, x, c)
        return 100 * float(np.mean(pw + pd / 2))

    def made(mod, dx=0.0, dc=0.0):
        dd = dict(d)
        dd["res"] = replay(mod, rng, oi, b, gi, last, dx, dc)
        return dd

    print("time control %s: %d positions of %d games; faults planted with draw model (%s), corrected with (a); %d planted sets a fault, %d made-up sets for each" % (
        args[2], len(d["lead"]), len(games), gm, n_plant, n_made), flush=True)
    base_sets = [numbers(made(gen), opps) for _ in range(200)]
    base = {k: float(np.nanmean([v[k] for v in base_sets])) for k in base_sets[0]}
    for label, dx, dc in (("nothing wrong", 0.0, 0.0), ("her leads end drawn more often", 0.0, 0.35), ("her leads end drawn more often, twice that", 0.0, 0.7),
                          ("she plays a lead worse", -0.35, 0.0), ("she plays a lead worse, twice that", -0.7, 0.0)):
        raw, cor = [], []
        for _ in range(n_plant):
            di = made(gen, dx, dc)
            mod = Null("a", K)
            if gm == "a":
                mod.theta = gen.theta.copy()
            mod.fit(cells_of(oi, b, di["res"], K))
            sims = [numbers(made(mod), opps) for _ in range(n_made)]
            r = numbers(di, opps)
            raw.append(r)
            cor.append({k: r[k] - float(np.nanmean([v[k] for v in sims])) for k in r})
        print("%s (true size %+.1f points of a hundred where she is ahead by 0.5 to 1.5)" % (label, worth(dx, dc) - worth(0, 0)), flush=True)
        for k in base:
            moved = np.array([v[k] for v in raw]) - base[k]
            c = np.array([v[k] for v in cor])
            se = lambda v: float(np.nanstd(v, ddof=1) / math.sqrt(len(v)))
            print("   %-48s the fault moves it by %+6.2f (+/- %.2f)   the correction gives back %+6.2f (+/- %.2f)" % (
                k, float(np.nanmean(moved)), 1.96 * se(moved), float(np.nanmean(c)), 1.96 * se(c)), flush=True)


if __name__ == "__main__":
    modes = {"null": null, "power": power, "recover": recover}
    if len(sys.argv) < 5 or sys.argv[1] not in modes:
        print(__doc__)
        sys.exit(1)
    modes[sys.argv[1]](sys.argv[2:])
