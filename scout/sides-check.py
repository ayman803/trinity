#!/usr/bin/env python3
"""Does she make less of a lead than her opponents make of theirs?  By results, on her calibration games.
(Scout, 12 December 2026; the check announced in scout/2026-12-11-3.md, section 4)

Reads tools/net/data/calibration-sides.txt (made on the PC by
tools/net/Export-Sides.bat): middle-game positions of her calibration
games, each with the game's result, the colour Trinity played, the
opponent and the game.

  score    the referee's score of each position (or of a random sample of
           them), kept in a file; a stopped run continues from it. The
           referee is Stockfish as fetched by release/get_referee.sh (the
           program only), used purely to score positions.

           REFEREE=<referee> python3 scout/sides-check.py score <nodes> <sides.txt> <out.jsonl> [how many] [seed]

           DROP=11 in front of either mode leaves out game file 11 (a run
           that was cut short).

  report   for each size of lead by the referee: what Trinity scored when
           she had it and what her opponents scored when they had it, all
           opponents together and each alone, with margins from resampling
           the games; next to it her score from level positions against the
           same opponent (her overall standing against it). Then the rule
           written down before any number (scout/2026-12-11-3.md, section 4).

           python3 scout/sides-check.py report <sides.txt> <out.jsonl> [first N positions of the fixed order] [seed]

           Since 12 December (written down before any number, scout/2026-12-12-2.md)
           it also shows the same comparison with her overall standing
           against each opponent taken out, and the wins, draws and losses
           of every group.

Nothing here uses an engine's opinion of a move: only the referee's score of
a position and the result of the game it came from.
It is a measuring tool only.
"""
import collections, json, math, os, random, subprocess, sys, threading

BANDS = ((0.5, 1.0), (1.0, 1.5), (1.5, 2.5))
# game files to leave out, by their number in the "# file N:" lines (DROP=11: a run that was cut short, Session's note of 12 December)
DROP = set(int(x) for x in os.environ.get("DROP", "").split(",") if x.strip())


def read_sides(path):
    files, rows = {}, []
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            if line.startswith("# file "):
                # "# file 3: <name> ; 5000 games ; time control 10+0.1"
                head, _, rest = line[7:].partition(":")
                parts = [p.strip() for p in rest.split(";")]
                clock = parts[2].replace("time control", "").strip() if len(parts) > 2 else ""
                files[int(head)] = (parts[0], clock)
            continue
        p = [x.strip() for x in line.split(";")]
        if len(p) < 5:
            continue
        fnum = int(p[4].split(".")[0])
        if fnum in DROP:
            continue
        rows.append(dict(fen=p[0], white=float(p[1]), colour=p[2], opp=p[3], game=p[4], file=fnum))
    return files, rows


def score(args):
    nodes, sides, out = int(args[0]), args[1], args[2]
    referee = os.environ.get("REFEREE")
    if not referee:
        sys.exit("set REFEREE to the referee program (bash release/get_referee.sh <empty folder>)")
    _, rows = read_sides(sides)
    fens = sorted(set(r["fen"] for r in rows))
    if len(args) > 3:
        random.Random(int(args[4]) if len(args) > 4 else 1).shuffle(fens)
        fens = fens[:int(args[3])]
    done = set()
    if os.path.exists(out):
        for l in open(out):
            try:
                done.add(json.loads(l)["fen"])
            except Exception:
                pass
    todo = [f for f in fens if f not in done]
    print(len(fens), "positions,", len(todo), "to do", flush=True)
    lock = threading.Lock()

    def worker():
        p = subprocess.Popen([referee], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

        def send(t):
            p.stdin.write(t + "\n")
            p.stdin.flush()

        send("uci"); send("setoption name Hash value 256"); send("setoption name Threads value 1"); send("isready")
        while p.stdout.readline().strip() != "readyok":
            pass
        while True:
            with lock:
                if not todo:
                    break
                fen = todo.pop()
            send("ucinewgame"); send("position fen " + fen); send("go nodes %d" % nodes)
            sc = None
            while True:
                l = p.stdout.readline()
                if not l:
                    raise RuntimeError("the referee stopped")
                if l.startswith("info") and " score " in l and "bound" not in l:
                    t = l.split()
                    k = t.index("score")
                    sc = int(t[k + 2]) if t[k + 1] == "cp" else (30000 if int(t[k + 2]) > 0 else -30000)
                if l.startswith("bestmove"):
                    break
            with lock:
                open(out, "a").write(json.dumps({"fen": fen, "cp": sc}) + "\n")
        send("quit")

    ts = [threading.Thread(target=worker) for _ in range(int(os.environ.get("WORKERS", "4")))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("done", flush=True)


def load(args):
    """The positions that have a referee score, as arrays."""
    import numpy as np
    files, rows = read_sides(args[0])
    ref = {}
    for l in open(args[1]):
        try:
            d = json.loads(l)
            if d["cp"] is not None:
                ref[d["fen"]] = d["cp"]
        except Exception:
            pass
    only = None
    if len(args) > 2:                                   # judge on the first N positions of the fixed order only
        fens = sorted(set(r["fen"] for r in rows))
        random.Random(int(args[3]) if len(args) > 3 else 1).shuffle(fens)
        only = set(fens[:int(args[2])])
    lead, res, opp, game, clock, fen = [], [], [], [], [], []
    for r in rows:
        if r["fen"] not in ref or (only is not None and r["fen"] not in only):
            continue
        stm_white = r["fen"].split()[1] == "w"
        tri_white = r["colour"] == "w"
        lead.append(ref[r["fen"]] / 100.0 * (1 if stm_white == tri_white else -1))   # the referee's score from Trinity's side, pawns
        res.append(r["white"] if tri_white else 1 - r["white"])                      # the game's result for Trinity
        opp.append(r["opp"]); game.append(r["game"]); clock.append(files.get(r["file"], ("", ""))[1]); fen.append(r["fen"])
    return dict(lead=np.array(lead), res=np.array(res), opp=np.array(opp), game=np.array(game), clock=np.array(clock), fen=fen)


ALLB = BANDS + ((0.5, 1.5),)
JUDGED = len(ALLB) - 1                                  # the band the rule is about: 0.5 to 1.5


def game_table(d, mask):
    """One row a game: wins, draws, losses (Trinity's) of its positions in each group: level, then for each band 'she is ahead' and 'the opponent is ahead'."""
    import numpy as np
    names, inv = np.unique(d["game"][mask], return_inverse=True)
    lead, res = d["lead"][mask], d["res"][mask]
    groups = [np.abs(lead) < 0.3]
    for lo, hi in ALLB:
        groups.append((lead >= lo) & (lead < hi))
        groups.append((-lead >= lo) & (-lead < hi))
    M = np.zeros((len(names), 3 * len(groups)))
    for k, g in enumerate(groups):
        for j, r in enumerate((1.0, 0.5, 0.0)):
            np.add.at(M[:, 3 * k + j], inv[g & (res == r)], 1)
    return M


def wdl(S, k):
    return S[3 * k], S[3 * k + 1], S[3 * k + 2]


def score_of(w, d, l):
    n = w + d + l
    return (w + d / 2) / n if n else float("nan")


def standing(w, d, l, form):
    """Her standing in a group of positions on a scale for games with draws, and that group's draw term. Half a game is added to each count."""
    n = w + d + l + 1.5
    pw, pd, pl = (w + .5) / n, (d + .5) / n, (l + .5) / n
    if form == "a":                                     # win and loss each as log-odds
        lw, ll = math.log(pw / (1 - pw)), math.log(pl / (1 - pl))
        return (lw - ll) / 2, -(lw + ll) / 2, pw + pd / 2
    return math.log(pw / pl) / 2, pd / math.sqrt(pw * pl), pw + pd / 2      # wins over losses


def predicted(x, term, form):
    if form == "a":
        pw, pl = 1 / (1 + math.exp(-(x - term))), 1 / (1 + math.exp(-(-x - term)))
    else:
        z = math.exp(x) + math.exp(-x) + term
        pw, pl = math.exp(x) / z, math.exp(-x) / z
    return (1 + pw - pl) / 2


def adjusted(S, b, form, draws="own"):
    """Points of a hundred she scored when ahead (band b) above (+) or below (-) what her level standing and her standing when behind predict.
    draws="own": the prediction keeps the draw term of her own "ahead" group, so only wins against losses count (the number written
    down on 12 December). draws="theirs": the prediction takes the draw term of the group where the opponent is ahead, so a lead that
    ends drawn more often than the opponents' leads counts as well (added at noon, before any number; see the plan)."""
    x0, _, _ = standing(*wdl(S, 0), form)
    xa, ta, sa = standing(*wdl(S, 1 + 2 * b), form)
    xb, tb, _ = standing(*wdl(S, 2 + 2 * b), form)
    return 100 * (sa - predicted(2 * x0 - xb, ta if draws == "own" else tb, form))


def report(args):
    import numpy as np
    d = load(args)
    rng = np.random.default_rng(12)
    print("%d positions with a referee score, from %d games" % (len(d["lead"]), len(set(d["game"]))))
    clocks = collections.Counter(d["clock"])
    print("time controls:", dict(clocks))
    REPS = 1000

    def pct(v):
        v = np.sort(np.array(v))
        return v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]

    def lines(title, M):
        S = M.sum(axis=0)
        lw, ld, ll = wdl(S, 0)
        print("%s: from level positions (referee within 0.30) Trinity scored %.1f%% (%d positions: W %d / D %d / L %d)" % (
            title, 100 * score_of(lw, ld, ll), lw + ld + ll, lw, ld, ll))
        idx = rng.integers(0, len(M), size=(REPS, len(M)))
        B = np.array([M[i].sum(axis=0) for i in idx])
        out = {}
        for b, (lo, hi) in enumerate(ALLB):
            tw, td, tl = wdl(S, 1 + 2 * b)
            ow, od, ol = wdl(S, 2 + 2 * b)              # Trinity's wins, draws, losses where the opponent is ahead
            nt, no = tw + td + tl, ow + od + ol
            tag = "lead %.1f to %.1f" % (lo, hi) + (" (the two smaller bands together)" if b == JUDGED else "")
            if nt < 20 or no < 20:
                print("    %-48s too few positions (%d and %d)" % (tag, nt, no))
                out[b] = None
                continue
            ts, os_ = 100 * score_of(tw, td, tl), 100 * score_of(ol, od, ow)
            bs = [100 * (score_of(*wdl(s, 1 + 2 * b)) - score_of(wdl(s, 2 + 2 * b)[2], wdl(s, 2 + 2 * b)[1], wdl(s, 2 + 2 * b)[0])) for s in B]
            lo95, hi95 = pct(bs)
            print("    %-48s Trinity ahead: %.1f%% (%d: won %.0f%%, drew %.0f%%, lost %.0f%%) | opponent ahead: %.1f%% (%d: won %.0f%%, drew %.0f%%, lost %.0f%%) | Trinity minus opponent %+.1f (95%%: %+.1f to %+.1f)" % (
                tag, ts, nt, 100 * tw / nt, 100 * td / nt, 100 * tl / nt, os_, no, 100 * ol / no, 100 * od / no, 100 * ow / no, ts - os_, lo95, hi95))
            out[b] = (ts - os_, lo95, hi95)
        return out, B

    for clock in sorted(clocks, key=lambda c: -clocks[c]):
        cm = d["clock"] == clock
        if cm.sum() < 500:
            print("\ntime control %s: only %d positions, not reported" % (clock or "?", cm.sum()))
            continue
        print("\n=== time control %s ===" % (clock or "?"))
        allv, _ = lines("all opponents", game_table(d, cm))
        opps = sorted(set(d["opp"][cm]))
        below, named, per = 0, 0, {}
        for o in opps:
            M = game_table(d, cm & (d["opp"] == o))
            v, B = lines("against " + o, M)
            per[o] = (M.sum(axis=0), B)
            if v[JUDGED] is not None:
                named += 1
                below += v[JUDGED][0] < 0
        print("\nThe rule written down on 11 December, before any number: real if, at a lead of 0.5 to 1.5, she scores 3 points or more")
        print("below her opponents at the same lead, outside the margin, with at least three of the five opponents in the same direction.")
        if allv[JUDGED] is None:
            print("  -> cannot be judged: too few positions")
        else:
            diff, lo95, hi95 = allv[JUDGED]
            ok = diff <= -3 and hi95 < 0 and below >= 3
            print("  -> difference %+.1f (95%%: %+.1f to %+.1f); opponents with Trinity below: %d of %d  =>  %s" % (
                diff, lo95, hi95, below, named, "REAL by the rule" if ok else "NOT shown by the rule"))

        print("\nThe same with her overall standing against each opponent taken out (written down on 12 December, before any number):")
        print("points of a hundred she scored when ahead above (+) or below (-) what her standing from level positions and from")
        print("positions where the opponent is ahead predicts. Form (a): wins and losses as log-odds; form (b): wins over losses.")
        for b, (lo, hi), draws in [(b, band, "own") for b, band in enumerate(ALLB)] + [(JUDGED, ALLB[JUDGED], "theirs")]:
            tag = "lead %.1f to %.1f" % (lo, hi) + (" (judged)" if b == JUDGED and draws == "own" else "") + (" WITH draws" if draws == "theirs" else "")
            if draws == "theirs":
                print("  The same at 0.5 to 1.5 with the draw term taken from the group where the opponent is ahead (a lead that ends drawn counts too;")
                print("  on made-up games with nothing wrong this number is 0 to 1 point below zero, depending on the draw model):")
            for form in "ab":
                vals, w, boots = [], [], np.zeros(REPS)
                wsum = np.zeros(REPS)
                txt = []
                for o in opps:
                    S, B = per[o]
                    n = sum(wdl(S, 1 + 2 * b)) + sum(wdl(S, 2 + 2 * b))
                    if min(sum(wdl(S, 1 + 2 * b)), sum(wdl(S, 2 + 2 * b)), sum(wdl(S, 0))) < 20:
                        continue
                    g = adjusted(S, b, form, draws)
                    gb = np.array([adjusted(s, b, form, draws) for s in B])
                    nb = np.array([sum(wdl(s, 1 + 2 * b)) + sum(wdl(s, 2 + 2 * b)) for s in B])
                    vals.append(g); w.append(n); boots += gb * nb; wsum += nb
                    lo95, hi95 = pct(gb)
                    txt.append("%s %+.1f (%+.1f to %+.1f)" % (o, g, lo95, hi95))
                if not vals:
                    continue
                tot = sum(v * x for v, x in zip(vals, w)) / sum(w)
                lo95, hi95 = pct(boots / wsum)
                print("    %-28s form (%s): all opponents %+.2f (95%%: %+.2f to %+.2f); below in %d of %d | %s" % (
                    tag, form, tot, lo95, hi95, sum(v < 0 for v in vals), len(vals), "; ".join(txt)))
        print("Reading fixed beforehand: 3 or more below, outside the margin under both forms, at least three opponents below = the rule")
        print("missed something real; a margin that rules out 3 below under both forms = nothing of that size.")
        # Drawn rather than won? The draw term of form (a) where she is ahead against where the opponent is ahead (lead 0.5 to 1.5).
        # A weaker player when ahead shows as fewer wins and more losses (the number above); a lead that fizzles out shows as
        # fewer wins and fewer losses: a larger draw term in her "ahead" group than in her opponents'. (Added 12 December at noon,
        # before any number; a description, not part of the rule.)
        num, den, bn, bd = 0.0, 0.0, np.zeros(REPS), np.zeros(REPS)
        txt = []
        for o in opps:
            S, B = per[o]
            n = sum(wdl(S, 1 + 2 * JUDGED)) + sum(wdl(S, 2 + 2 * JUDGED))
            if min(sum(wdl(S, 1 + 2 * JUDGED)), sum(wdl(S, 2 + 2 * JUDGED))) < 20:
                continue
            dt = standing(*wdl(S, 1 + 2 * JUDGED), "a")[1] - standing(*wdl(S, 2 + 2 * JUDGED), "a")[1]
            db = np.array([standing(*wdl(s, 1 + 2 * JUDGED), "a")[1] - standing(*wdl(s, 2 + 2 * JUDGED), "a")[1] for s in B])
            num += dt * n; den += n; bn += db * n; bd += n
            txt.append("%s %+.2f" % (o, dt))
        if den:
            lo95, hi95 = pct(bn / bd)
            print("Draw term where she is ahead minus where the opponent is ahead (lead 0.5 to 1.5; above 0 = her leads end drawn more often")
            print("than strength alone explains): %+.3f (95%%: %+.3f to %+.3f) | %s" % (num / den, lo95, hi95, "; ".join(txt)))


if __name__ == "__main__":
    modes = {"score": score, "report": report}
    if len(sys.argv) < 4 or sys.argv[1] not in modes:
        print(__doc__)
        sys.exit(1)
    modes[sys.argv[1]](sys.argv[2:])
