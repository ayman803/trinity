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

  opponents  (added 20 December, about 10 pm, asked in the advisor's note of 4:15 pm;
          rule in scout/2026-12-20-6.md, written before these numbers were looked
          at, but after the tournaments' overall result: exploratory.) The
          edge-keeping result split by opponent (rated below or above the engine
          on CCRL), and the count of missed wins against lower-rated opponents.
          python3 scout/edge-keeping.py opponents <a Trinity build> <ratings file> <name>=<scores.jsonl>=<list of game files> [...]
          <ratings file>: lines "engine as named in the games | list entry | rating | ...".

  pairings  (added 21 December; rule in scout/2026-12-20-6.md, section 6, written
          before the PC games' scores were read.) The PC's games opponent by
          opponent: games in which the referee had a side at +1.00 (and +2.00) or
          better at some scored position, and how they ended, hers next to that
          opponent's against her; then all pairings together.
          python3 scout/edge-keeping.py pairings <a Trinity build> <name>=<scores.jsonl>=<list of game files> [...]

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


GAPCUT = 30                                                  # "clearly" weaker or stronger: at least this many rating points
GAPBINS = [(0, 30), (30, 75), (75, 150), (150, 10 ** 6)]     # size of the rating gap, for weighting the missed-wins count


def read_ratings(path):
    r = {}
    for l in open(path):
        if l.startswith("#"):
            continue
        p = [x.strip() for x in l.split("|")]
        if len(p) >= 3 and p[2].isdigit():
            r[p[0]] = int(p[2])
    return r


def fit_line(rows):
    """Least squares y = c + g * gap + s * start over rows (gap, start, y). None if too few rows or no spread."""
    if len(rows) < 10:
        return None
    X = [(1.0, float(r[0]), float(r[1])) for r in rows]
    A = [[sum(x[i] * x[j] for x in X) for j in range(3)] + [sum(x[i] * r[2] for x, r in zip(X, rows))] for i in range(3)]
    for c in range(3):
        piv = max(range(c, 3), key=lambda k: abs(A[k][c]))
        if abs(A[piv][c]) < 1e-9:
            return None
        A[c], A[piv] = A[piv], A[c]
        for k in range(3):
            if k != c:
                f = A[k][c] / A[c][c]
                A[k] = [a - f * b for a, b in zip(A[k], A[c])]
    return [A[i][3] / A[i][i] for i in range(3)]


def line_resid(eps, is_her):
    """Her cases minus what a line through the others' cases of the same tournament gives for her gap and starting edge."""
    by_t = {}
    for e in eps:
        by_t.setdefault(e["t"], []).append(e)
    out, fits = [], {}
    for t, es in by_t.items():
        field = [e for e in es if not is_her(e)]
        f10 = fit_line([(e["gap"], e["start"], e["a10"]) for e in field])
        f20 = fit_line([(e["gap"], e["start"], e["a20"]) for e in field])
        if not f10 or not f20:
            continue
        fits[t] = (f10, f20, len(field))
        for e in es:
            if is_her(e):
                out.append((e["gap"], e["a10"] - (f10[0] + f10[1] * e["gap"] + f10[2] * e["start"]),
                            e["a20"] - (f20[0] + f20[1] * e["gap"] + f20[2] * e["start"])))
    return out, fits


def gapbin(g):
    for i, (a, b) in enumerate(GAPBINS):
        if a <= g < b:
            return i
    return None


def missed(sides, is_her, bar, cls):
    """Games of the higher-rated side in which the referee had it at <bar> or better at some scored position:
    her share drawn, the others' pooled, and the others weighted to her mix of tournament and size of gap."""
    use = [x for x in sides if cls(x["gap"]) and x["peak"] >= bar]
    her = [x for x in use if is_her(x)]
    oth = [x for x in use if not is_her(x)]
    cells = {}
    for x in use:
        c = cells.setdefault((x["t"], gapbin(abs(x["gap"]))), [[], []])
        c[0 if is_her(x) else 1].append(1.0 if x["out"] == 0 else 0.0)
    w = hs = fs = 0.0
    for h, f in cells.values():
        if h and f:
            w += len(h)
            hs += sum(h)
            fs += len(h) * sum(f) / len(f)
    return dict(her=her, oth=oth, w=int(w), her_w=(hs / w if w else None), oth_w=(fs / w if w else None))


def boot(games_by_t, fn, n=2000, seed=11):
    """95% interval of fn(list of (tournament, game) keys) when whole games are drawn again, tournament by tournament."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        keys = []
        for t, names in games_by_t.items():
            keys += [(t, names[rng.randrange(len(names))]) for _ in range(len(names))]
        v = fn(keys)
        if v is not None:
            out.append(v)
    if len(out) < 100:
        return None
    out.sort()
    return out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1]


def opponents(args):
    engine, rat = args[0], read_ratings(args[1])
    games_by_t, eps_of, sides_of, left = {}, {}, {}, {}
    for spec_ in args[2:]:
        name, scores, lst = spec_.split("=")
        paths = [l.strip() for l in open(lst) if l.strip()]
        games = read_games(engine, paths)
        ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(scores)) if r["cp"] is not None}
        for g in games:
            res = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}.get(g["result"])
            if res is None:
                continue
            rw, rb = rat.get(g["white"]), rat.get(g["black"])
            if rw is None or rb is None:
                left[name] = left.get(name, 0) + 1
                continue
            sw, sb = ch.short(g["white"]), ch.short(g["black"])
            assert sw != sb
            games_by_t.setdefault(name, []).append(g["file"])
            es = []
            for e in episodes(g, ref, False):
                if band(e["start"]) is None:
                    continue
                e["t"] = name
                e["gap"] = (rw - rb) if e["engine"] == sw else (rb - rw)
                es.append(e)
            eps_of[(name, g["file"])] = es
            pw = pb = None
            for ply in grid(g):
                cp = ref.get((g["file"], ply))
                if cp is None:
                    continue
                w = cp if g["white_first"] == (ply % 2 == 0) else -cp
                pw = w if pw is None else max(pw, w)
                pb = -w if pb is None else max(pb, -w)
            sides_of[(name, g["file"])] = [] if pw is None else [
                dict(t=name, engine=sw, gap=rw - rb, peak=pw, out=res), dict(t=name, engine=sb, gap=rb - rw, peak=pb, out=-res)]
        print("%s: %d games with both engines rated, %d left out (a version not on the list)" % (name, len(games_by_t.get(name, [])), left.get(name, 0)))
    her = lambda e: e["engine"].lower().startswith("trinity")
    classes = [("against weaker opponents (rated below the engine)", lambda g: g > 0),
               ("against clearly weaker opponents (at least %d below)" % GAPCUT, lambda g: g >= GAPCUT),
               ("against stronger opponents (rated above the engine)", lambda g: g < 0),
               ("against clearly stronger opponents (at least %d above)" % GAPCUT, lambda g: g <= -GAPCUT)]
    all_eps = [e for v in eps_of.values() for e in v]
    print("\nsmall-edge cases with both engines rated: %d (hers %d, the others' %d)" % (len(all_eps), sum(1 for e in all_eps if her(e)), sum(1 for e in all_eps if not her(e))))

    print("\n=== Part 1: edge keeping by opponent (first small edge of a game, +0.30 to +0.99; what is left 10 and 20 moves later) ===")
    _, fits = line_resid(all_eps, her)
    print("The line through the others' cases, tournament by tournament (edge 10 moves later = c + g x rating gap + s x starting edge):")
    for t, (f10, f20, n_) in fits.items():
        print("  %-26s n %4d ; 100 rating points are worth %+.2f after 10 moves, %+.2f after 20" % (t, n_, f10[1], f20[1]))
    for title, cls in classes:
        sub = {k: [e for e in v if cls(e["gap"])] for k, v in eps_of.items()}
        flat = [e for v in sub.values() for e in v]
        hers, oth = [e for e in flat if her(e)], [e for e in flat if not her(e)]
        print("\n-- %s --" % title)
        if not hers or not oth:
            print("  no cases of hers" if not hers else "  no cases of the others")
            continue
        print("  hers %d (average gap %+.0f, start %+.2f, after 10 %+.2f, after 20 %+.2f) ; the others' %d (average gap %+.0f, start %+.2f, after 10 %+.2f, after 20 %+.2f)"
              % (len(hers), mean([e["gap"] for e in hers]), mean([e["start"] for e in hers]) / 100, mean([e["a10"] for e in hers]) / 100, mean([e["a20"] for e in hers]) / 100,
                 len(oth), mean([e["gap"] for e in oth]), mean([e["start"] for e in oth]) / 100, mean([e["a10"] for e in oth]) / 100, mean([e["a20"] for e in oth]) / 100))
        for key, label in (("a10", "10 moves later"), ("a20", "20 moves later")):
            r = compare(flat, her, key)
            if not r:
                print("  %s, plain: no cell with both her and the others" % label)
                continue
            iv = bootstrap(games_by_t, sub, her, key)
            print("  %s, plain (as the test, the others weighted to her mix): Trinity %+.2f, the others %+.2f, difference %+.2f (95%%: %+.2f to %+.2f), on %d cases of hers"
                  % (label, r[0] / 100, r[1] / 100, (r[0] - r[1]) / 100, iv[0] / 100, iv[1] / 100, r[2]))
        for idx, label in ((1, "10 moves later"), (2, "20 moves later")):
            def stat(keys, idx=idx, cls=cls):
                rs, _ = line_resid([e for k in keys for e in eps_of.get(k, [])], her)
                v = [r[idx] for r in rs if cls(r[0])]
                return mean(v) if v else None
            rs, _ = line_resid(all_eps, her)
            v = [r[idx] for r in rs if cls(r[0])]
            iv = boot(games_by_t, stat)
            print("  %s, against the line (rating gap allowed for): Trinity minus the line %+.2f (95%%: %s), on %d cases of hers"
                  % (label, mean(v) / 100, ("%+.2f to %+.2f" % (iv[0] / 100, iv[1] / 100)) if iv else "too few", len(v)))

    print("\n=== Part 2: missed wins (games against a lower-rated opponent in which the referee had the engine at the bar or better at some scored position) ===")
    all_sides = [x for v in sides_of.values() for x in v]
    for title, cls in classes[:2]:
        hs = [x for x in all_sides if her(x) and cls(x["gap"])]
        print("\n-- %s --" % title)
        print("  her games: %d (won %d, drawn %d, lost %d), average gap %+.0f ; the others' games from the higher-rated side: %d (won %d%%, drawn %d%%, lost %d%%), average gap %+.0f"
              % (len(hs), sum(1 for x in hs if x["out"] == 1), sum(1 for x in hs if x["out"] == 0), sum(1 for x in hs if x["out"] == -1), mean([x["gap"] for x in hs]) if hs else 0,
                 sum(1 for x in all_sides if not her(x) and cls(x["gap"])),
                 round(100 * mean([x["out"] == 1 for x in all_sides if not her(x) and cls(x["gap"])])),
                 round(100 * mean([x["out"] == 0 for x in all_sides if not her(x) and cls(x["gap"])])),
                 round(100 * mean([x["out"] == -1 for x in all_sides if not her(x) and cls(x["gap"])])),
                 mean([x["gap"] for x in all_sides if not her(x) and cls(x["gap"])])))
        for bar in (100, 200):
            m = missed(all_sides, her, bar, cls)
            h, o = m["her"], m["oth"]
            if not h or not o:
                print("  from %+.2f: no such games of hers" % (bar / 100))
                continue
            def stat(keys, bar=bar, cls=cls):
                mm = missed([x for k in keys for x in sides_of.get(k, [])], her, bar, cls)
                return None if mm["her_w"] is None else mm["her_w"] - mm["oth_w"]
            iv = boot(games_by_t, stat)
            print("  from %+.2f or better: hers %d games: won %d, drawn %d (%d%%), lost %d ; the others' %d games: won %d, drawn %d (%d%%), lost %d"
                  % (bar / 100, len(h), sum(1 for x in h if x["out"] == 1), sum(1 for x in h if x["out"] == 0), round(100 * mean([x["out"] == 0 for x in h])), sum(1 for x in h if x["out"] == -1),
                     len(o), sum(1 for x in o if x["out"] == 1), sum(1 for x in o if x["out"] == 0), round(100 * mean([x["out"] == 0 for x in o])), sum(1 for x in o if x["out"] == -1)))
            if m["her_w"] is not None:
                print("      the others weighted to her mix of tournament and size of gap: she drew %d%%, they %d%%, difference %+d points (95%%: %s), on %d games of hers"
                      % (round(100 * m["her_w"]), round(100 * m["oth_w"]), round(100 * (m["her_w"] - m["oth_w"])),
                         ("%+d to %+d" % (round(100 * iv[0]), round(100 * iv[1]))) if iv else "too few", m["w"]))
    # tournament by tournament, from +1.00, opponents rated below: listed only
    print("\nBy tournament, from +1.00 or better against opponents rated below (listed only):")
    for t in games_by_t:
        m = missed([x for x in all_sides if x["t"] == t], her, 100, lambda g: g > 0)
        h, o = m["her"], m["oth"]
        print("  %-26s hers %2d games, drawn %2d ; the others' %3d games, drawn %3d (%s)"
              % (t, len(h), sum(1 for x in h if x["out"] == 0), len(o), sum(1 for x in o if x["out"] == 0), ("%d%%" % round(100 * mean([x["out"] == 0 for x in o]))) if o else "-"))


def pairings(args):
    """The PC's games, opponent by opponent: games in which the referee had a side at the bar or better at some
    scored position, and how they ended; then all pairings together, her drawn share minus her opponents'."""
    engine = args[0]
    her = lambda n_: n_.lower().startswith("trinity")
    sides_of, games_by_t = {}, {}
    for spec_ in args[1:]:
        name, scores, lst = spec_.split("=")
        paths = [l.strip() for l in open(lst) if l.strip()]
        ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(scores)) if r["cp"] is not None}
        for g in read_games(engine, paths):
            res = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}.get(g["result"])
            sw, sb = ch.short(g["white"]), ch.short(g["black"])
            if res is None or her(sw) == her(sb):
                continue
            pw = pb = None
            for ply in grid(g):
                cp = ref.get((g["file"], ply))
                if cp is None:
                    continue
                w = cp if g["white_first"] == (ply % 2 == 0) else -cp
                pw = w if pw is None else max(pw, w)
                pb = -w if pb is None else max(pb, -w)
            if pw is None:
                continue
            opp = sb if her(sw) else sw
            games_by_t.setdefault(name, []).append(g["file"])
            sides_of[(name, g["file"])] = [dict(opp=opp, her=her(sw), peak=pw, out=res), dict(opp=opp, her=her(sb), peak=pb, out=-res)]
    flat = [x for v in sides_of.values() for x in v]
    opps = sorted(set(x["opp"] for x in flat))

    def line(rows):
        n = len(rows)
        d = sum(1 for x in rows if x["out"] == 0)
        return "%3d games: won %3d, drawn %3d (%s), lost %d" % (n, sum(1 for x in rows if x["out"] == 1), d, ("%d%%" % round(100.0 * d / n)) if n else "-",
                                                             sum(1 for x in rows if x["out"] == -1))

    def diff(rows, bar):
        h = [x["out"] == 0 for x in rows if x["her"] and x["peak"] >= bar]
        o = [x["out"] == 0 for x in rows if not x["her"] and x["peak"] >= bar]
        return (mean(h) - mean(o)) if h and o else None

    print("games with a result and scored positions: %d" % len(sides_of))
    for bar in (100, 200):
        print("\n=== the referee had the side at %+.2f or better at some scored position ===" % (bar / 100))
        for o in opps:
            rows = [x for x in flat if x["opp"] == o]
            print("  %-10s (%3d games)  she: %s" % (o, len(rows) // 2, line([x for x in rows if x["her"] and x["peak"] >= bar])))
            print("  %-10s              it:  %s" % ("", line([x for x in rows if not x["her"] and x["peak"] >= bar])))
        print("  all pairings          she: %s" % line([x for x in flat if x["her"] and x["peak"] >= bar]))
        print("                        they: %s" % line([x for x in flat if not x["her"] and x["peak"] >= bar]))
        d = diff(flat, bar)
        iv = boot(games_by_t, lambda keys, bar=bar: diff([x for k in keys for x in sides_of.get(k, [])], bar))
        if d is not None:
            print("  her drawn share minus theirs: %+d points (95%%: %s)" % (round(100 * d), ("%+d to %+d" % (round(100 * iv[0]), round(100 * iv[1]))) if iv else "too few"))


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
    elif len(a) >= 5 and a[1] == "opponents":
        opponents(a[2:])
    elif len(a) >= 4 and a[1] == "pairings":
        pairings(a[2:])
    else:
        print(__doc__)
        sys.exit(1)
