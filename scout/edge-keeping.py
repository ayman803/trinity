#!/usr/bin/env python3
"""Edge keeping: what is left of a small edge 10 and 20 moves later, engine by engine.
(Scout, 20 December 2026; rule and forecast in scout/2026-12-20-4.md, asked in the
advisor's note of 20 December, 12:35 pm.)

  split   cut a file of many games (the PC's calibration-slow-games.pgn) into one
          file per game.
          python3 scout/edge-keeping.py split <games.pgn> <out folder>

  score   the referee's score of every second move's position of each game (every
          position after a number of half-moves divisible by four), from the first
          one out of the opening book to the end; kept in a file, a stopped run
          continues. Same record as scout/chances.py score, whose file of every
          position can be used as it is. The referee is Stockfish as fetched by
          release/get_referee.sh (the program only), used purely to score positions.
          REFEREE=<referee program> python3 scout/edge-keeping.py score \
              <a Trinity build> <referee nodes> <out.jsonl> <game.pgn> [...]

  report  python3 scout/edge-keeping.py report <a Trinity build> <name>=<scores.jsonl>=<list of game files> [...]
          (<list of game files>: a text file, one path a line.) A name that starts
          with "pc" is the PC's calibration games: reported apart, she against her
          opponents in the same games.

  strength  (added 20 December, 6:55 pm, after the tournaments' result was seen: a
          second look, not the test.) Each engine's small-edge keeping set against
          its own results in the same tournament, since a stronger engine keeps
          edges better whatever its habits. Same arguments as report.
          python3 scout/edge-keeping.py strength <a Trinity build> <name>=<scores.jsonl>=<list of game files> [...]

The Trinity build is used only to list the legal moves of a position.
A measuring tool only: it changes nothing in the engine or the tests.
"""
import importlib.util, json, os, random, re, subprocess, sys, threading

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ch", os.path.join(HERE, "chances.py"))
ch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ch)

STEP = 4            # half-moves between scored positions
BAR = 30            # an edge: +0.30 or better
SMALL = 100         # a small edge: below +1.00
CAP = 200           # edges counted as at most +/- 2.00
BANDS = [(30, 50), (50, 70), (70, 100)]


def read_games(engine, paths):
    games = ch.read_all(engine, paths)
    for g in games:
        # the PC's games mark book moves "{book}", the tournaments' "(Book)"
        g["first"] = next((i for i, c in enumerate(g["coms"]) if "(Book)" not in c and c.strip("{} ").lower() != "book"), len(g["moves"]))
    return games


def grid(g):
    start = g["first"] + (-g["first"]) % STEP
    return range(start, len(g["moves"]) + 1, STEP)


def split(args):
    text = open(args[0], encoding="utf-8", errors="replace").read()
    os.makedirs(args[1], exist_ok=True)
    parts = re.split(r"\n(?=\[Event )", text)
    n = 0
    for p in parts:
        if "[White " not in p:
            continue
        n += 1
        with open(os.path.join(args[1], "pc_%04d.pgn" % n), "w") as f:
            f.write(p.strip() + "\n")
    print("%d games written" % n)


def score(args):
    engine, nodes, out = args[0], int(args[1]), args[2]
    referee = os.environ.get("REFEREE")
    if not referee:
        sys.exit("set REFEREE to the referee program (bash release/get_referee.sh <empty folder>)")
    games = read_games(engine, args[3:])
    done = set()
    if os.path.exists(out):
        done = {(r["file"], r["ply"]) for r in map(json.loads, open(out))}
    todo = []
    for g in games:
        todo += [(g, ply) for ply in grid(g) if (g["file"], ply) not in done]
    print("%d games, %d positions to score" % (len(games), len(todo)), flush=True)
    lock = threading.Lock()
    count = [0]

    def worker():
        p = subprocess.Popen([referee], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        p.stdin.write("uci\nsetoption name Hash value 64\nsetoption name Threads value 1\nisready\n")
        p.stdin.flush()
        while p.stdout.readline().strip() != "readyok":
            pass
        while True:
            with lock:
                if not todo:
                    break
                g, ply = todo.pop(0)
            p.stdin.write("ucinewgame\n%s\ngo nodes %d\n" % (ch.where(g["fen"], g["moves"][:ply]), nodes))
            p.stdin.flush()
            sc = None
            while True:
                l = p.stdout.readline()
                if l.startswith("info") and " score " in l:
                    t = l.split()
                    k = t.index("score")
                    v = int(t[k + 2])
                    sc = v if t[k + 1] == "cp" else (-100000 if v == 0 else (100000 - abs(v)) * (1 if v > 0 else -1))
                elif l.startswith("bestmove"):
                    break
            with lock:
                with open(out, "a") as f:
                    f.write(json.dumps({"file": g["file"], "ply": ply, "cp": sc}) + "\n")
                count[0] += 1
                if count[0] % 2000 == 0:
                    print("%d scored" % count[0], flush=True)
        p.stdin.write("quit\n")
        p.stdin.flush()

    ts = [threading.Thread(target=worker) for _ in range(int(os.environ.get("WORKERS", "4")))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("done", flush=True)


def cap(v):
    return max(-CAP, min(CAP, v))


def episodes(g, ref, every=False):
    """Episodes of one game: dicts with side, engine, start edge, edge after 10 and 20 moves (capped, centipawns)."""
    res = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}.get(g["result"])
    if res is None:
        return []
    line = {}
    for ply in grid(g):
        cp = ref.get((g["file"], ply))
        if cp is None:
            continue
        white_to_move = g["white_first"] == (ply % 2 == 0)
        line[ply] = cp if white_to_move else -cp
    out = []
    last = len(g["moves"])
    for sign, name in ((1, g["white"]), (-1, g["black"])):
        for ply in sorted(line):
            e = sign * line[ply]
            if e < BAR:
                continue
            later = []
            for d in (20, 40):
                q = ply + d
                if q <= last and q in line:
                    later.append(cap(sign * line[q]))
                elif q > last:
                    later.append(CAP * sign * res)
                else:
                    later.append(None)
            if None not in later:
                out.append(dict(game=g["file"], engine=ch.short(name), start=e, a10=later[0], a20=later[1]))
            if not every:
                break
    return out


def band(s):
    for i, (a, b) in enumerate(BANDS):
        if a <= s < b:
            return i
    return None


def compare(eps, is_her, key):
    """Her average minus the field's, the field weighted to her mix of (tournament, band) cells."""
    cells = {}
    for e in eps:
        b = band(e["start"])
        if b is None:
            continue
        c = cells.setdefault((e["t"], b), [[], []])
        c[0 if is_her(e) else 1].append(e[key])
    w = hs = fs = 0.0
    for her, field in cells.values():
        if her and field:
            w += len(her)
            hs += sum(her)
            fs += len(her) * sum(field) / len(field)
    if w == 0:
        return None
    return hs / w, fs / w, int(w)


def bootstrap(games_by_t, eps_of, is_her, key, n=2000, seed=11):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        eps = []
        for t, names in games_by_t.items():
            for _ in range(len(names)):
                eps += eps_of.get((t, names[rng.randrange(len(names))]), [])
        r = compare(eps, is_her, key)
        if r:
            out.append(r[0] - r[1])
    out.sort()
    return out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1]


def mean(v):
    return sum(v) / len(v) if v else float("nan")


def show(title, games_by_t, eps_of, is_her, unit="episodes (first position at +0.30 or better)"):
    eps = [e for v in eps_of.values() for e in v]
    small = [e for e in eps if band(e["start"]) is not None]
    her = [e for e in small if is_her(e)]
    field = [e for e in small if not is_her(e)]
    print("\n== %s ==" % title)
    print("games %d ; %s: %d, of them with a small starting edge (+0.30 to +0.99): %d (hers %d, the others' %d)"
          % (sum(len(v) for v in games_by_t.values()), unit, len(eps), len(small), len(her), len(field)))
    for name, grp in (("Trinity", her), ("the others, as they are", field)):
        if grp:
            print("  %-24s start %+.2f ; 10 moves later %+.2f ; 20 moves later %+.2f ; edge gone (+0.10 or less) after 10: %d%% ; +1.00 or more after 10: %d%% ; n %d"
                  % (name, mean([e["start"] for e in grp]) / 100, mean([e["a10"] for e in grp]) / 100, mean([e["a20"] for e in grp]) / 100,
                     round(100 * mean([e["a10"] <= 10 for e in grp])), round(100 * mean([e["a10"] >= 100 for e in grp])), len(grp)))
    for key, label in (("a10", "10 moves later (the test)"), ("a20", "20 moves later")):
        r = compare(small, is_her, key)
        if not r:
            print("  %s: no cell with both her and the others" % label)
            continue
        lo, hi = bootstrap(games_by_t, eps_of, is_her, key)
        verdict = ""
        if key == "a10":
            verdict = " ; TEST: " + ("she leaks small edges faster than the field" if hi < 0 else ("she keeps them better than the field" if lo > 0 else "no sign either way"))
        print("  %s: Trinity %+.2f, the others weighted to her mix %+.2f, difference %+.2f (95%%: %+.2f to %+.2f), on %d episodes of hers%s"
              % (label, r[0] / 100, r[1] / 100, (r[0] - r[1]) / 100, lo / 100, hi / 100, r[2], verdict))
    big = [e for e in eps if e["start"] >= SMALL]
    print("  larger starting edges (+1.00 or more), listed only: hers %d, the others' %d" % (sum(1 for e in big if is_her(e)), sum(1 for e in big if not is_her(e))))
    return small


def report(args):
    engine = args[0]
    tour_games, tour_eps, tour_all = {}, {}, {}
    pc_games, pc_eps, pc_all = {}, {}, {}
    per_t = {}
    for spec_ in args[1:]:
        name, scores, lst = spec_.split("=")
        paths = [l.strip() for l in open(lst) if l.strip()]
        games = read_games(engine, paths)
        ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(scores)) if r["cp"] is not None}
        ok = [g for g in games if g["result"] in ("1-0", "0-1", "1/2-1/2")]
        tg, te, ta = (pc_games, pc_eps, pc_all) if name.lower().startswith("pc") else (tour_games, tour_eps, tour_all)
        tg[name] = [g["file"] for g in ok]
        n_scored = 0
        for g in ok:
            n_scored += sum(1 for ply in grid(g) if (g["file"], ply) in ref)
            for store, every in ((te, False), (ta, True)):
                es = episodes(g, ref, every)
                for e in es:
                    e["t"] = name
                store[(name, g["file"])] = es
        per_t[name] = (len(games), len(ok), n_scored)
        print("%s: %d game files, %d with a result, %d positions scored" % (name, len(games), len(ok), n_scored))
    her = lambda e: e["engine"].lower().startswith("trinity")
    if tour_games:
        small = show("The tournaments together (first position per game and engine)", tour_games, tour_eps, her)
        for t in tour_games:
            show("Tournament: " + t, {t: tour_games[t]}, {k: v for k, v in tour_eps.items() if k[0] == t}, her)
        print("\nEngine by engine, small starting edges, all tournaments (not weighted):")
        by = {}
        for e in small:
            by.setdefault(e["engine"], []).append(e)
        for n_, grp in sorted(by.items(), key=lambda kv: -mean([e["a10"] for e in kv[1]])):
            if len(grp) >= 8:
                print("  %-16s n %3d  start %+.2f  after 10 %+.2f  after 20 %+.2f" % (n_, len(grp), mean([e["start"] for e in grp]) / 100,
                                                                                    mean([e["a10"] for e in grp]) / 100, mean([e["a20"] for e in grp]) / 100))
        show("The tournaments together, every qualifying position (not the test)", tour_games, tour_all, her, "positions at +0.30 or better")
    if pc_games:
        show("The PC's 40/300 games: she against her opponents in the same games (kept apart)", pc_games, pc_eps, her)
        show("The PC's games, every qualifying position (not the test)", pc_games, pc_all, her, "positions at +0.30 or better")


def strength(args):
    """A second look, not the test: edge keeping against results in the same tournament."""
    engine = args[0]
    pts = []
    for spec_ in args[1:]:
        name, scores, lst = spec_.split("=")
        paths = [l.strip() for l in open(lst) if l.strip()]
        games = read_games(engine, paths)
        ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(scores)) if r["cp"] is not None}
        sc, by = {}, {}
        for g in games:
            r = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(g["result"])
            if r is None:
                continue
            for nm, pt in ((ch.short(g["white"]), r), (ch.short(g["black"]), 1 - r)):
                a = sc.setdefault(nm, [0.0, 0])
                a[0] += pt
                a[1] += 1
            for e in episodes(g, ref):
                if band(e["start"]) is not None:
                    by.setdefault(e["engine"], []).append(e)
        order = sorted(sc, key=lambda n_: -sc[n_][0] / sc[n_][1])
        for nm in sc:
            grp = by.get(nm, [])
            if len(grp) >= 8:
                v = [e["a10"] / 100 for e in grp]
                m = mean(v)
                sd = (sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5
                pts.append(dict(t=name, engine=nm, score=sc[nm][0] / sc[nm][1], games=sc[nm][1], place=order.index(nm) + 1, of=len(order),
                                n=len(grp), a10=m, se=sd / len(v) ** 0.5, a20=mean([e["a20"] / 100 for e in grp])))
    # one straight line through all engines but her: edge after 10 moves against score in the tournament, weighted by episodes
    her = lambda q: q["engine"].lower().startswith("trinity")
    rest = [q for q in pts if not her(q)]
    w = sum(q["n"] for q in rest)
    mx = sum(q["n"] * q["score"] for q in rest) / w
    my = sum(q["n"] * q["a10"] for q in rest) / w
    sxx = sum(q["n"] * (q["score"] - mx) ** 2 for q in rest)
    sxy = sum(q["n"] * (q["score"] - mx) * (q["a10"] - my) for q in rest)
    syy = sum(q["n"] * (q["a10"] - my) ** 2 for q in rest)
    slope = sxy / sxx
    print("\nA second look, not the test: edge 10 moves after a small edge, against the engine's score in the same tournament")
    print("engines with 8 or more small-edge episodes in a tournament: %d points without her; weighted line: %+.2f at a 50%% score, %+.3f for each 10 points of score ; correlation %.2f"
          % (len(rest), my + slope * (0.5 - mx), slope / 10, sxy / (sxx * syy) ** 0.5))
    # scatter of the others around the line, beyond their own sampling noise, in pawns
    extra = max(0.0, sum((q["a10"] - (my + slope * (q["score"] - mx))) ** 2 - q["se"] ** 2 for q in rest) / len(rest)) ** 0.5
    print("engines differ around the line by about %.2f beyond chance" % extra)
    tw = ts = tv = 0.0
    for q in pts:
        if her(q):
            line = my + slope * (q["score"] - mx)
            print("  %-24s her score %4.1f%% (place %d of %d, %d games) ; edge after 10: %+.2f +/- %.2f (n %d) ; the line at her score: %+.2f ; she minus the line: %+.2f"
                  % (q["t"], 100 * q["score"], q["place"], q["of"], q["games"], q["a10"], 1.96 * q["se"], q["n"], line, q["a10"] - line))
            tw += q["n"]
            ts += q["n"] * (q["a10"] - line)
            tv += (q["n"] * q["se"]) ** 2
    if tw:
        print("  all her tournaments: she minus the line %+.2f +/- %.2f (her own sampling margin only, n %d)" % (ts / tw, 1.96 * tv ** 0.5 / tw, int(tw)))
    below = sum(1 for q in rest if q["a10"] - (my + slope * (q["score"] - mx)) < 0)
    print("  of the others' %d points, %d lie below the line" % (len(rest), below))


if __name__ == "__main__":
    a = sys.argv
    if len(a) == 4 and a[1] == "split":
        split(a[2:])
    elif len(a) >= 6 and a[1] == "score":
        score(a[2:])
    elif len(a) >= 4 and a[1] == "report":
        report(a[2:])
    elif len(a) >= 4 and a[1] == "strength":
        strength(a[2:])
    else:
        print(__doc__)
        sys.exit(1)
