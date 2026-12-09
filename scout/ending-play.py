#!/usr/bin/env python3
"""Ending play, measured directly (Scout, 9 December 2026; used for scout/2026-12-09-2.md).

Three tools in one file. All play or score with a fixed number of nodes a
move, so speed is out of the comparison unless you put it in yourself.

  book     start positions from the held-out positions of
           measurements/2026-12-08-endings (Trinity's own calibration games),
           chosen by the referee's score there, so that the endings are
           neither dead level nor already decided.

           python3 scout/ending-play.py book <lo cp> <hi cp> <fewest pieces> <most pieces> <count> <seed> <out.txt>
           (the book of the report: 40 160 6 13 4000 1)

  match    a match from a book (one FEN a line); every position is played
           twice, colours reversed. Games are played out (mate, stalemate,
           repetition, fifty moves, bare material) unless the last word is
           "adj"; so two builds that print different numbers are treated
           alike. A node count may depend on the pieces on the board:
           "40000:2-13=80000" is 40,000 nodes a move, but 80,000 while 2 to
           13 pieces are on the board. That is how "what is a doubling of
           search worth in one phase of the game" was measured.

           python3 scout/ending-play.py match <A> <nodes A> <B> <nodes B> <pairs> <book.txt> <out.jsonl> [adj]
           (env WORKERS, default 4; a stopped run continues from its file)

  report   A's result with its margin (from the pairs), and by the pieces at
           the start when the book is given.

           python3 scout/ending-play.py report <out.jsonl> [book.txt]

  explain  how well a score tells the game's result: the share of the spread
           of results that the score explains, after the best rising
           re-reading of the score (fitted on half the positions, checked on
           the other half, both ways). It does not care about the size of a
           score, only about its order, so an honest table that shrinks all
           scores of one kind changes nothing here; knowing which single
           positions are won does. Score files: one JSON a line with "fen"
           and "cp" (side to move), as the files in measurements/ are.

           python3 scout/ending-play.py explain <positions.jsonl[.gz]> <fewest pieces> <most pieces> name=<scores.jsonl[.gz]> [...]

  score    writes such a score file with any UCI engine.

           python3 scout/ending-play.py score <engine> <nodes> <fens.txt> <out.jsonl>

It is a measuring tool only: it changes nothing in the engine or the tests.
"""
import bisect, collections, gzip, importlib.util, json, math, os, random, re, subprocess, sys, threading

HERE = os.path.dirname(os.path.abspath(__file__))
MEAS = os.path.join(HERE, "..", "measurements", "2026-12-08-endings")


def opened(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path)


def loadj(path):
    out = {}
    for l in opened(path):
        try:
            r = json.loads(l)
            out[r["fen"]] = r
        except Exception:
            pass
    return out


# ---------------------------------------------------------------- book

def book(args):
    lo, hi, pmin, pmax, n, seed, out = int(args[0]), int(args[1]), int(args[2]), int(args[3]), int(args[4]), int(args[5]), args[6]
    ref = loadj(os.path.join(MEAS, "referee-100k.jsonl.gz"))
    pos = loadj(os.path.join(MEAS, "positions.jsonl.gz"))
    rows = []
    for f, r in pos.items():
        if f not in ref or not (pmin <= r["pieces"] <= pmax):
            continue
        if int(f.split()[4]) >= 20:          # no position already far into the fifty-move count
            continue
        if lo <= abs(ref[f]["cp"]) <= hi:
            rows.append((f, ref[f]["cp"], r["pieces"], r["res_white"]))
    random.Random(seed).shuffle(rows)
    rows = rows[:n]
    with open(out, "w") as o:
        for f, _, _, _ in rows:
            o.write(f + "\n")
    fav = [(rw if (c > 0) == (f.split()[1] == "w") else 1 - rw) for f, c, _, rw in rows if c != 0]
    print(len(rows), "positions; by pieces:", sorted(collections.Counter(p for _, _, p, _ in rows).items()))
    print("in the games the side the referee favours scored %.1f%%" % (100 * sum(fav) / max(1, len(fav))))


# ---------------------------------------------------------------- match

def spec(t):
    base, _, rest = t.partition(":")
    rng = []
    for part in rest.split(";") if rest else []:
        r, n = part.split("=")
        lo, hi = r.split("-")
        rng.append((int(lo), int(hi), int(n)))
    return (int(base), rng)


def nodes_for(sp, pieces):
    for lo, hi, n in sp[1]:
        if lo <= pieces <= hi:
            return n, True
    return sp[0], False


def match(args):
    s = importlib.util.spec_from_file_location("fnm", os.path.join(HERE, "fixed-nodes-match.py"))
    fnm = importlib.util.module_from_spec(s)
    s.loader.exec_module(fnm)
    pa, na, pb, nb, pairs, bookf, out = args[0], spec(args[1]), args[2], spec(args[3]), int(args[4]), args[5], args[6]
    adj = len(args) > 7 and args[7] == "adj"
    workers = int(os.environ.get("WORKERS", "4"))

    def play(white, black, fen):
        bd = fnm.Bd(fen)
        moves = []
        seen = {bd.key(): 1}
        hist = {"w": [], "b": []}
        eng = {"w": white, "b": black}
        for _ in range(800):
            side = bd.stm
            e = eng[side]
            e.nodes, special = nodes_for(e.spec, len(bd.sq))
            e.special += int(special)
            mv, sc = e.go(fen, moves)
            if mv in ("0000", "(none)") or not re.match(r"^[a-h][1-8][a-h][1-8][qrbn]?$", mv):
                other = "b" if side == "w" else "w"
                last = hist[other][-1] if hist[other] else 0
                if last >= 29000:
                    return (1.0 if other == "w" else 0.0), "mate", len(moves)
                return 0.5, "stalemate", len(moves)
            hist[side].append(sc if sc is not None else 0)
            bd.push(mv)
            moves.append(mv)
            k = bd.key()
            seen[k] = seen.get(k, 0) + 1
            if seen[k] >= 3:
                return 0.5, "repetition", len(moves)
            if bd.half >= 100:
                return 0.5, "fifty", len(moves)
            if bd.insufficient():
                return 0.5, "material", len(moves)
            w, b = hist["w"], hist["b"]
            if adj and len(w) >= 3 and len(b) >= 3:
                if all(x >= 600 for x in w[-3:]) and all(x <= -600 for x in b[-3:]):
                    return 1.0, "resign", len(moves)
                if all(x <= -600 for x in w[-3:]) and all(x >= 600 for x in b[-3:]):
                    return 0.0, "resign", len(moves)
            if adj and bd.full >= 40 and len(w) >= 8 and len(b) >= 8 and all(abs(x) <= 10 for x in w[-8:]) and all(abs(x) <= 10 for x in b[-8:]):
                return 0.5, "draw-adj", len(moves)
        return 0.5, "length", len(moves)

    fens = [l.strip() for l in open(bookf) if l.strip()]
    done = {}
    if os.path.exists(out):
        for l in open(out):
            try:
                r = json.loads(l)
                done[r["i"]] = r
            except Exception:
                pass
    todo = [i for i in range(min(pairs, len(fens))) if i not in done]
    lock = threading.Lock()
    rows = list(done.values())
    print(f"A = {pa} at {args[1]} ; B = {pb} at {args[3]} ; {pairs} pairs, {len(done)} done", flush=True)

    def worker(_):
        A, B = fnm.Eng(pa, na[0]), fnm.Eng(pb, nb[0])
        A.spec, B.spec = na, nb
        A.special = B.special = 0
        while True:
            with lock:
                if not todo:
                    break
                i = todo.pop(0)
            fen = fens[i]
            A.special = 0
            A.newgame(); B.newgame()
            r1, w1, n1 = play(A, B, fen)
            A.newgame(); B.newgame()
            r2, w2, n2 = play(B, A, fen)
            row = {"i": i, "a1": r1, "a2": 1 - r2, "why": [w1, w2], "len": [n1, n2], "special": A.special}
            with lock:
                rows.append(row)
                with open(out, "a") as f:
                    f.write(json.dumps(row) + "\n")
                if len(rows) % 200 == 0:
                    print(stat(rows), flush=True)
        A.quit(); B.quit()

    ts = [threading.Thread(target=worker, args=(k,)) for k in range(workers)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("FINAL " + stat(rows), flush=True)
    why = collections.Counter(w for r in rows for w in r["why"])
    print("games ended by:", dict(why), "; plies a game %.0f" % (sum(sum(r["len"]) for r in rows) / (2 * max(1, len(rows)))))
    print("A's moves a game at its special node count: %.1f" % (sum(r.get("special", 0) for r in rows) / (2 * max(1, len(rows)))))


# ---------------------------------------------------------------- report

def stat(rows):
    n = len(rows)
    if n < 2:
        return "%d pairs" % n
    ps = [(r["a1"] + r["a2"]) / 2 for r in rows]
    mu = sum(ps) / n
    se = math.sqrt(sum((x - mu) ** 2 for x in ps) / (n - 1) / n)
    g = [r["a1"] for r in rows] + [r["a2"] for r in rows]
    dr = 100 * sum(1 for x in g if x == 0.5) / len(g)
    if not 0 < mu < 1:
        return "%d pairs: A %.2f%%" % (n, 100 * mu)
    elo = -400 * math.log10(1 / mu - 1)
    err = 1.96 * se * 400 / (math.log(10) * mu * (1 - mu))
    return "%4d pairs: A %.2f%% ; Elo %+.1f +/- %.1f ; draws %.0f%%" % (n, 100 * mu, elo, err, dr)


def report(args):
    rows = [json.loads(l) for l in open(args[0])]
    print(os.path.basename(args[0]), stat(rows))
    if len(args) > 1:
        fens = [l.strip() for l in open(args[1])]
        pc = lambda f: sum(c.isalpha() for c in f.split()[0])
        for lo, hi in ((6, 9), (10, 13), (14, 17), (18, 32)):
            sub = [r for r in rows if lo <= pc(fens[r["i"]]) <= hi]
            if len(sub) > 30:
                print("    start with %d to %d pieces: %s" % (lo, hi, stat(sub)))


# ---------------------------------------------------------------- explain

def white(fen, cp):
    return cp if fen.split()[1] == "w" else -cp


def rising_fit(xs, ys):
    """The best rising step function of x for y (pool adjacent violators), blocks of 40 or more."""
    blocks = []
    for x, y in sorted(zip(xs, ys)):
        blocks.append([x, y, 1])
        while len(blocks) > 1 and blocks[-2][1] / blocks[-2][2] > blocks[-1][1] / blocks[-1][2]:
            b = blocks.pop()
            blocks[-1][0] = b[0]
            blocks[-1][1] += b[1]
            blocks[-1][2] += b[2]
    out = []
    acc = [None, 0.0, 0]
    for x, s, n in blocks:
        acc = [x, acc[1] + s, acc[2] + n]
        if acc[2] >= 40:
            out.append((acc[0], acc[1] / acc[2]))
            acc = [None, 0.0, 0]
    if acc[2]:
        out.append((float("inf"), acc[1] / acc[2]))
    out[-1] = (float("inf"), out[-1][1])
    return [u for u, _ in out], [v for _, v in out]


def explained(xs, ys, seed):
    idx = list(range(len(xs)))
    random.Random(seed).shuffle(idx)
    h = len(idx) // 2
    tot = res = 0.0
    for tr, te in ((idx[:h], idx[h:]), (idx[h:], idx[:h])):
        ups, vals = rising_fit([xs[i] for i in tr], [ys[i] for i in tr])
        m = sum(ys[i] for i in tr) / len(tr)
        for i in te:
            p = vals[min(bisect.bisect_left(ups, xs[i]), len(vals) - 1)]
            tot += (ys[i] - m) ** 2
            res += (ys[i] - p) ** 2
    return 1 - res / tot


def share(pos, scores, fens):
    ys = [pos[f]["res_white"] for f in fens]
    xs = [white(f, scores[f]["cp"]) for f in fens]
    return 100 * sum(explained(xs, ys, seed) for seed in (1, 2, 3, 4, 5)) / 5


def explain(args):
    pos = loadj(args[0])
    lo, hi = int(args[1]), int(args[2])
    scorers = [(a.split("=", 1)[0], loadj(a.split("=", 1)[1])) for a in args[3:]]
    fens = sorted(f for f, p in pos.items() if lo <= p["pieces"] <= hi and all(f in s and s[f].get("cp") is not None for _, s in scorers))
    print("%d positions with %d to %d pieces (those every score file has)" % (len(fens), lo, hi))
    base = None
    for name, s in scorers:
        v = share(pos, s, fens)
        line = "  %-24s explains %.1f%% of the results" % (name, v)
        if base is not None:
            # margin of the difference to the first score, from 200 resamplings of the positions
            rnd = random.Random(7)
            diffs = []
            ys = [pos[f]["res_white"] for f in fens]
            xa = [white(f, scorers[0][1][f]["cp"]) for f in fens]
            xb = [white(f, s[f]["cp"]) for f in fens]
            for _ in range(200):
                pick = [rnd.randrange(len(fens)) for _ in fens]
                ya = [ys[i] for i in pick]
                diffs.append(explained([xb[i] for i in pick], ya, 1) - explained([xa[i] for i in pick], ya, 1))
            diffs.sort()
            line += " ; against %s %+.1f (95%% of resamplings %+.1f to %+.1f)" % (scorers[0][0], v - base, 100 * diffs[5], 100 * diffs[194])
        else:
            base = v
        print(line, flush=True)


# ---------------------------------------------------------------- score

def score(args):
    eng, nodes, fens, out = args[0], int(args[1]), args[2], args[3]
    done = set(loadj(out)) if os.path.exists(out) else set()
    p = subprocess.Popen([eng], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def send(t):
        p.stdin.write(t + "\n")
        p.stdin.flush()

    send("uci"); send("setoption name Hash value 64"); send("setoption name Threads value 1"); send("isready")
    while p.stdout.readline().strip() != "readyok":
        pass
    with open(out, "a") as o:
        for l in open(fens):
            fen = l.strip()
            if not fen or fen in done:
                continue
            send("ucinewgame"); send("position fen " + fen); send("go nodes %d" % nodes)
            sc = mv = None
            while True:
                t = p.stdout.readline()
                if not t:
                    raise RuntimeError("engine died")
                if t.startswith("info") and " score " in t:
                    w = t.split()
                    k = w.index("score")
                    sc = int(w[k + 2]) if w[k + 1] == "cp" else (30000 if int(w[k + 2]) > 0 else -30000)
                elif t.startswith("bestmove"):
                    mv = t.split()[1]
                    break
            o.write(json.dumps({"fen": fen, "cp": sc, "mv": mv}) + "\n")
            o.flush()
    send("quit")


if __name__ == "__main__":
    modes = {"book": book, "match": match, "report": report, "explain": explain, "score": score}
    if len(sys.argv) < 3 or sys.argv[1] not in modes:
        print(__doc__)
        sys.exit(1)
    modes[sys.argv[1]](sys.argv[2:])
