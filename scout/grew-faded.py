#!/usr/bin/env python3
"""The edges she grows and the edges that fade: what differs between the two.
(Scout, 24 December 2026; rule, the 18 comparisons and the forecast are in
scout/2026-12-24-2.md, written and pushed before any of these numbers was
looked at. Asked in the advisor's note of 24 December, 8:55 am.)

  score   For Trinity's games only: first the positions on the usual grid
          (every second move from the first position out of the book) that
          have no score yet, then every position of the stretch from her
          first edge to the position that ended it. Written to
          <extra folder>/<name>.jsonl; the earlier score files are not
          changed. A stopped run continues.
          REFEREE=<referee program> python3 scout/grew-faded.py score \
              <a Trinity build> <referee nodes> <extra folder> \
              [sides=both] [count=only] [only=<file>] \
              <name>=<scores.jsonl>=<list of game files> [...]
          sides=both: her opponents' stretches in the same games too (the
          control). count=only: say how many positions, score none.

  report  python3 scout/grew-faded.py report <a Trinity build> <extra folder> \
              [ratings=<file>] [draws=<file>] [only=<file of game file names>] \
              [episodes=<out file>] [resamples=<n, default 2000>] \
              [json=<out file: every comparison's number and range>] \
              [check=<json of the search set> [codes=2a,3a]] \
              <name>=<scores.jsonl>=<list of game files> [...]
          control: control=2a,3a shows only the referee's control: those comparisons
                   for her opponents' edges against her in the same games.
          second:  second=2c adds the second look of section 5 (her edges against
                   the other engines' edges); second=only-2c shows nothing else.
          check:   only the comparisons that stood out in the search set (or the
                   ones named in codes) are computed and read by the rule's
                   lines; nothing else of the set is shown.
          ratings: lines "engine as named in the games | list entry | rating | ..."
          draws:   lines "engine | games | draws" (from the draws command); without
                   it the opponent's draw share is taken from its other games in
                   the same list.
          only:    her games are limited to the files named there (one a line).

  draws   Engine | games | draws, from the headers of big game files, Trinity's
          games left out.
          python3 -I scout/grew-faded.py draws <games.pgn> [...]

The referee is Stockfish as fetched by release/get_referee.sh (the program
only), used purely to score positions. The Trinity build is used only to list
the legal moves of a position. A measuring tool only: it changes nothing in
the engine or the tests.
"""
import importlib.util, json, math, os, random, re, subprocess, sys, threading

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EDGE, WIN = 30, 100            # an edge: +0.30 or better; winning size: +1.00 or better
LEAK = 20                      # a leak: a move that lost 0.20 or more
CAP = 200                      # scores capped at +/- 2.00 when a move's loss is taken
WINDOW = 20                    # "the ten moves after the edge appears", in half-moves
BANDS = [(30, 50), (50, 70), (70, 100)]
COMMENT = re.compile(r"([+-]?\d+\.\d+|[+-]?M\d+)/(\d+)\s+(\d+(?:\.\d+)?)\s*s?\s*\}?\s*$")


def is_her(name):
    return name.lower().startswith("trinity")


def parse_specs(args):
    specs, opts = [], {}
    for a in args:
        parts = a.split("=")
        if len(parts) == 3:
            specs.append(parts)
        elif len(parts) == 2:
            opts[parts[0]] = parts[1]
        else:
            sys.exit("not understood: " + a)
    return specs, opts


def read_set(ek, engine, extra, name, lst):
    """The games of one list, read once and kept beside the extra scores."""
    paths = [l.strip() for l in open(lst) if l.strip()]
    os.makedirs(extra, exist_ok=True)
    cache = os.path.join(extra, name + ".games.json")
    stamp = [os.path.abspath(lst), len(paths), os.path.getmtime(lst)]
    if os.path.exists(cache):
        c = json.load(open(cache))
        if c["stamp"] == stamp:
            return c["games"]
    games = ek.read_games(engine, paths)
    json.dump({"stamp": stamp, "games": games}, open(cache, "w"))
    return games


def read_scores(*files):
    ref = {}
    for f in files:
        if f and os.path.exists(f):
            for r in map(json.loads, open(f)):
                if r["cp"] is not None:
                    ref[(r["file"], r["ply"])] = r["cp"]
    return ref


def tried(out):
    """Positions already sent to the referee in an extra file (a position it could not score is not sent twice)."""
    if not os.path.exists(out):
        return set()
    return {(r["file"], r["ply"]) for r in map(json.loads, open(out))}


def white_view(g, ref, ply):
    cp = ref.get((g["file"], ply))
    if cp is None:
        return None
    return cp if g["white_first"] == (ply % 2 == 0) else -cp


def episode(ek, g, ref, sign):
    """The first edge of one side in one game, on the grid: (group, start, end) or ("BORN", ply) or None."""
    start = None
    for p in ek.grid(g):
        w = white_view(g, ref, p)
        if w is None:
            continue
        v = sign * w
        if start is None:
            if v >= WIN:
                return ("BORN", p, p)
            if v >= EDGE:
                start = p
        else:
            if v >= WIN:
                return ("GREW", start, p)
            if v <= 0:
                return ("FADED", start, p)
    if start is None:
        return None
    return ("OPEN", start, len(g["moves"]))


# ---------------------------------------------------------------- scoring

def run_referee(todo, nodes, out, ch):
    referee = os.environ.get("REFEREE")
    if not referee:
        sys.exit("set REFEREE to the referee program (bash release/get_referee.sh <empty folder>)")
    lock = threading.Lock()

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
        p.stdin.write("quit\n")
        p.stdin.flush()

    ts = [threading.Thread(target=worker) for _ in range(int(os.environ.get("WORKERS", "4")))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def score(args):
    ek = load("ek", "edge-keeping.py")
    engine, nodes, extra = args[0], int(args[1]), args[2]
    specs, opts = parse_specs(args[3:])
    only = {l.strip() for l in open(opts["only"])} if "only" in opts else None
    for name, scores, lst in specs:
        games = [g for g in read_set(ek, engine, extra, name, lst)
                 if (is_her(g["white"]) or is_her(g["black"])) and g["result"] in ("1-0", "0-1", "1/2-1/2")
                 and (only is None or g["file"] in only)]
        out = os.path.join(extra, name + ".jsonl")
        # 1. the grid, where a game has no score yet
        done = set(read_scores(scores)) | tried(out)
        todo = [(g, p) for g in games for p in ek.grid(g) if (g["file"], p) not in done]
        print("%s: %d games of hers ; grid positions to score: %d" % (name, len(games), len(todo)), flush=True)
        run_referee(todo, nodes, out, ek.ch)
        # 2. every position from her first edge to the position that ended it
        ref = read_scores(scores, out)
        done = set(ref) | tried(out)
        todo = []
        for g in games:
            want = set()
            for sign in ((1, -1) if opts.get("sides") == "both" else (1 if is_her(g["white"]) else -1,)):
                ep = episode(ek, g, ref, sign)
                if ep and ep[0] != "BORN":
                    want |= set(range(ep[1], ep[2] + 1))
            todo += [(g, p) for p in sorted(want) if (g["file"], p) not in done]
        print("%s: positions inside %s stretches to score: %d" % (name, "both sides'" if opts.get("sides") == "both" else "her", len(todo)), flush=True)
        if opts.get("count") == "only":
            continue
        run_referee(todo, nodes, out, ek.ch)
        print("%s: done" % name, flush=True)


# ---------------------------------------------------------------- reading one game

def walk(ch, tp, g):
    """Per move: kind, pieces before it, and after each half-move the counts on the board."""
    bd = ch.Board(g["fen"] or tp.START)

    def key():
        return (tuple(sorted(bd.sq.items())), bd.white)

    def counts():
        v = list(bd.sq.values())
        pcs = sum(1 for c in v if c.lower() not in "pk")
        pawns = sum(1 for c in v if c.lower() == "p")
        queens = ("Q" in v) and ("q" in v)
        files = {s[0] for s, c in bd.sq.items() if c.lower() == "p"}
        wings = bool(files & set("abc")) and bool(files & set("fgh"))
        return pcs, pawns, queens, wings

    seen = {key()}
    board = [counts()]
    kinds = []
    for u in g["moves"]:
        a, b = u[:2], u[2:4]
        piece = bd.sq[a]
        capture = (b in bd.sq) or (piece in "Pp" and a[0] != b[0])
        bd.push(u)
        k = key()
        if capture:
            kind = "capture"
        elif piece in "Pp":
            kind = "pawn"
        elif k in seen:
            kind = "repetition"
        else:
            kind = "quiet"
        seen.add(k)
        kinds.append(kind)
        board.append(counts())
    return kinds, board


def printed(g, i):
    """The mover's own score (centipawns) and seconds for move i, from its comment."""
    if i < 0 or i >= len(g["coms"]):
        return None, None
    m = COMMENT.search(g["coms"][i].strip())
    if not m:
        return None, None
    s = m.group(1)
    cp = None if "M" in s else int(round(float(s) * 100))
    return cp, float(m.group(3))


def build(ek, games, ref, ratings, draw_share, name, hers_only_files=None):
    """One record per side with an edge (BORN ones are only counted)."""
    ch, tp = ek.ch, ek.ch.tp
    out, born, played = [], 0, 0
    for g in games:
        res = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}.get(g["result"])
        if res is None:
            continue
        cache = None
        for sign, me, opp in ((1, g["white"], g["black"]), (-1, g["black"], g["white"])):
            her = is_her(me)
            if (her or is_her(opp)) and hers_only_files is not None and g["file"] not in hers_only_files:
                continue
            if her:
                played += 1
            ep = episode(ek, g, ref, sign)
            if ep is None:
                continue
            if ep[0] == "BORN":
                born += her
                continue
            group, start, end = ep
            if cache is None:
                cache = walk(ch, tp, g)
            kinds, board = cache
            n = len(g["moves"])
            mine = lambda i: (g["white_first"] == (i % 2 == 0)) == (sign == 1)
            sv = lambda p: (lambda w: None if w is None else sign * w)(white_view(g, ref, p))
            capv = lambda p: (lambda v: None if v is None else max(-CAP, min(CAP, v)))(sv(p))
            w_end = min(start + WINDOW, n)
            rec = dict(t=name, game=name + "/" + g["file"], file=g["file"], engine=me, opp=opp, her=her, group=group,
                       start=start, end=end, out=sign * res, size=sv(start),
                       pieces=board[start][0], pawns=board[start][1], queens=board[start][2], wings=board[start][3],
                       book_edge=(start == next(iter(ek.grid(g)), None)),
                       traded=board[start][0] - board[w_end][0], queens_after=board[w_end][2],
                       opp_draws=draw_share(name, opp, me), gap=None)
            if ratings and me in ratings and opp in ratings:
                rec["gap"] = ratings[me] - ratings[opp]
            # 3a: her printed score minus the referee's, at the grid positions of the window
            diffs = []
            for p in range(start, min(start + WINDOW, n) + 1, 4):
                r = sv(p)
                if r is None:
                    continue
                i = p if mine(p) else p - 1
                pc, _ = printed(g, i)
                if pc is None or abs(pc) > 300 or abs(r) > 300:
                    continue
                diffs.append(pc - r)
            rec["own_minus_ref"] = sum(diffs) / len(diffs) if diffs else None
            # 4b: share of the two engines' thinking time in the window
            ts_me = [printed(g, i)[1] for i in range(start, w_end) if mine(i)]
            ts_op = [printed(g, i)[1] for i in range(start, w_end) if not mine(i)]
            a, b = sum(t for t in ts_me if t is not None), sum(t for t in ts_op if t is not None)
            rec["time_share"] = a / (a + b) if a + b > 0 and None not in ts_me + ts_op else None
            # every move of the stretch (hers and the opponent's) that has a score before and after
            moves = []
            for i in range(start, min(end, n)):
                v0, v1 = capv(i), capv(i + 1)
                if v0 is None or v1 is None:
                    continue
                pc, sec = printed(g, i)
                rel = None
                if mine(i) and sec is not None:
                    near = [printed(g, j)[1] for j in range(i - 10, i + 11, 2) if j != i]
                    near = sorted(t for t in near if t is not None)
                    if len(near) >= 4:
                        h = len(near) // 2
                        mid = near[h] if len(near) % 2 else (near[h - 1] + near[h]) / 2
                        rel = math.log((sec + 0.5) / (mid + 0.5))
                moves.append(dict(i=i, mine=mine(i), d=(v0 - v1) if mine(i) else (v1 - v0), kind=kinds[i],
                                  pieces=board[i][0], sec=sec, rel=rel))
            rec["moves"] = moves
            rec["v_start"], rec["v_end"] = capv(start), capv(min(end, n))
            out.append(rec)
    return out, born, played


# ---------------------------------------------------------------- statistics

def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def band_of(size):
    for k, (a, b) in enumerate(BANDS):
        if a <= size < b:
            return k
    return None


def banded(eps, key):
    """GREW minus FADED among edges of like size, averaged over the bands; and the plain difference."""
    tot, wsum = 0.0, 0
    for k in range(len(BANDS)):
        gs = [key(e) for e in eps if e["group"] == "GREW" and band_of(e["size"]) == k]
        fs = [key(e) for e in eps if e["group"] == "FADED" and band_of(e["size"]) == k]
        gs, fs = [x for x in gs if x is not None], [x for x in fs if x is not None]
        if gs and fs:
            w = len(gs) + len(fs)
            tot += w * (sum(gs) / len(gs) - sum(fs) / len(fs))
            wsum += w
    gm, fm = mean([key(e) for e in eps if e["group"] == "GREW"]), mean([key(e) for e in eps if e["group"] == "FADED"])
    return (tot / wsum if wsum else None), (gm - fm if gm is not None and fm is not None else None), gm, fm


def move_rate(eps, attr):
    """Share of her moves that are leaks: with the attribute, without, and the difference."""
    a = [m["d"] >= LEAK for e in eps for m in e["moves"] if m["mine"] and attr(m)]
    b = [m["d"] >= LEAK for e in eps for m in e["moves"] if m["mine"] and not attr(m)]
    if not a or not b:
        return None, None, None, len(a)
    ra, rb = sum(a) / len(a), sum(b) / len(b)
    return ra - rb, ra, rb, len(a)


def time_rel(eps):
    a = [m["rel"] for e in eps for m in e["moves"] if m["mine"] and m["rel"] is not None and m["d"] >= LEAK]
    b = [m["rel"] for e in eps for m in e["moves"] if m["mine"] and m["rel"] is not None and m["d"] < LEAK]
    if not a or not b:
        return None, None, None, len(a)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return ma - mb, ma, mb, len(a)


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, int(q * len(v))))]


def boot(eps, fn, n, seed=24):
    """95% range of fn's first value from resampling games."""
    rnd = random.Random(seed)
    vals = []
    for _ in range(n):
        s = [eps[rnd.randrange(len(eps))] for _ in eps]
        v = fn(s)[0]
        if v is not None:
            vals.append(v)
    if len(vals) < n * 0.9:
        return None, None
    return pct(vals, 0.025), pct(vals, 0.975)


def flag(lo, hi):
    if lo is None:
        return "too few to say"
    return "CLEAR OF ZERO" if (lo > 0 or hi < 0) else "not clear"


KINDS = [("1a", "a capture", lambda m: m["kind"] == "capture"),
         ("1b", "a pawn move (no capture)", lambda m: m["kind"] == "pawn"),
         ("1c", "a repetition", lambda m: m["kind"] == "repetition"),
         ("1d", "another quiet piece move", lambda m: m["kind"] == "quiet"),
         ("1e", "ten or more pieces on", lambda m: m["pieces"] >= 10),
         ("1f", "six to nine pieces on", lambda m: 6 <= m["pieces"] <= 9),
         ("1g", "five or fewer pieces on", lambda m: m["pieces"] <= 5)]

SPLITS = [("2a", "pieces traded in the ten moves after the edge", lambda e: e["traded"], "%+.2f", 1, None),
          ("2b", "both queens still on ten moves later (edges that begin with both on)", lambda e: (1.0 if e["queens_after"] else 0.0) if e["queens"] else None, "%+.0f pts", 100, None),
          ("3a", "her printed score minus the referee's, first ten moves (pawns)", lambda e: e["own_minus_ref"], "%+.2f", 0.01, "hers"),
          ("4b", "share of the two engines' thinking time, first ten moves", lambda e: e["time_share"], "%+.1f pts", 100, None),
          ("5b", "pieces on the board when the edge appears", lambda e: e["pieces"], "%+.2f", 1, None),
          ("5c", "both queens on when the edge appears", lambda e: 1.0 if e["queens"] else 0.0, "%+.0f pts", 100, None),
          ("5d", "the edge is there at the first position out of the book", lambda e: 1.0 if e["book_edge"] else 0.0, "%+.0f pts", 100, None),
          ("5e", "pawns on the board when the edge appears", lambda e: e["pawns"], "%+.2f", 1, None),
          ("6a", "the opponent's share of draws in its other games", lambda e: e["opp_draws"], "%+.1f pts", 100, None)]


def plain_size(s):
    gm, fm = mean([e["size"] for e in s if e["group"] == "GREW"]), mean([e["size"] for e in s if e["group"] == "FADED"])
    return ((gm - fm) if gm is not None and fm is not None else None,)


def registry():
    """Every comparison of the rule: code -> (label, function of her edges giving the number first, kind, how to print it)."""
    reg = {}
    for code, label, attr in KINDS:
        reg[code] = (label + ": leak rate against her other moves", (lambda s, attr=attr: move_rate(s, attr)), "move",
                     lambda x: "%+.1f pts" % (100 * x))
    reg["4a"] = ("seconds on her leaks against her other moves (ratio)", time_rel, "move", lambda x: "%.2f times" % math.exp(x))
    reg["5a"] = ("the size of the edge when it appears", plain_size, "plain", lambda x: "%+.3f" % (x / 100))
    for code, label, key, fmt, unit, who in SPLITS:
        reg[code] = (label, (lambda s, key=key: banded(s, key)), "banded", lambda x, fmt=fmt, unit=unit: fmt % (x * unit))
    return reg


def results(hers, gf, n):
    """The number and its 95% range for each comparison, hers."""
    out = {}
    for code, (label, fn, kind, show) in registry().items():
        src = hers if kind == "move" else gf
        v = fn(src)[0]
        lo, hi = (None, None) if v is None else boot(src, fn, n)
        out[code] = dict(label=label, value=v, lo=lo, hi=hi, clear=bool(lo is not None and (lo > 0 or hi < 0)))
    return out


def shuffled(src, kind, rnd):
    """The same edges with the thing compared shuffled: group labels (within a size band), or the moves' losses (within a game)."""
    if kind == "move":
        out = []
        for e in src:
            mine = [m for m in e["moves"] if m["mine"]]
            ds = [m["d"] for m in mine]
            rnd.shuffle(ds)
            out.append(dict(e, moves=[dict(m, d=d) for m, d in zip(mine, ds)]))
        return out
    out = []
    groups = [None] if kind == "plain" else list(range(len(BANDS)))
    for k in groups:
        es = [e for e in src if k is None or band_of(e["size"]) == k]
        labels = [e["group"] for e in es]
        rnd.shuffle(labels)
        out += [dict(e, group=l) for e, l in zip(es, labels)]
    return out


def check(hers, gf, others_gf, search, codes, n):
    """The rule of scout/2026-12-24-2.md, section 2.4: each standout of the search set, computed again here."""
    reg = registry()
    for code in codes:
        label, fn, kind, show = reg[code]
        s = search[code]
        src = hers if kind == "move" else gf
        v = fn(src)[0]
        print("\n%s %s" % (code, label))
        print("  search set: %s (95%%: %s to %s)" % (show(s["value"]), show(s["lo"]), show(s["hi"])))
        if v is None:
            print("  check set: too few to say")
            continue
        lo, hi = boot(src, fn, n)
        print("  check set:  %s (95%%: %s)" % (show(v), "too few" if lo is None else "%s to %s" % (show(lo), show(hi))))
        if kind != "move" and others_gf and code != "3a":
            ov = fn(others_gf)[0]
            if ov is not None:
                olo, ohi = boot(others_gf, fn, max(200, n // 4))
                print("  the other engines in the same list's games (background): %s (95%%: %s to %s)" % (show(ov), show(olo), show(ohi)))
        same = v * s["value"] > 0
        rnd = random.Random(7)
        hits = tries = 0
        for _ in range(n):
            d = fn(shuffled(src, kind, rnd))[0]
            if d is not None:
                tries += 1
                hits += d * s["value"] > 0 and abs(d) >= abs(s["value"]) / 2
        luck = hits / tries if tries else None
        strict = same and lo is not None and (lo > 0 or hi < 0)
        weak = same and abs(v) >= abs(s["value"]) / 2
        print("  same direction: %s ; clear of zero: %s ; at least half the search set's size: %s" %
              ("yes" if same else "no", "yes" if strict else "no", "yes" if weak else "no"))
        if luck is not None:
            print("  chance of \"same direction and at least half the size\" by luck alone (shuffled %d times): %.1f%%" % (tries, 100 * luck))
        print("  READING: " + ("REAL (same direction, clear of zero)" if strict else
                               "REAL BY THE WEAKER LINE (same direction, at least half the size, not clear of zero)" if weak else "LUCK"))


def versus(eps, key):
    """Her edges minus the other engines' edges among edges of like size (the others weighted to her mix of sizes)."""
    tot, wsum = 0.0, 0
    for k in range(len(BANDS)):
        hs = [key(e) for e in eps if e["her"] and band_of(e["size"]) == k]
        os_ = [key(e) for e in eps if not e["her"] and band_of(e["size"]) == k]
        hs, os_ = [x for x in hs if x is not None], [x for x in os_ if x is not None]
        if hs and os_:
            tot += len(hs) * (sum(hs) / len(hs) - sum(os_) / len(os_))
            wsum += len(hs)
    return (tot / wsum if wsum else None, mean([key(e) for e in eps if e["her"]]), mean([key(e) for e in eps if not e["her"]]))


def second_look(hers, others, n):
    """2c (scout/2026-12-24-2.md, section 5): a second look outside the 18 comparisons, defined before it was computed."""
    eps = [e for e in hers + others if e["group"] in ("GREW", "FADED")]
    key = lambda e: e["traded"]
    d, hm, om = versus(eps, key)
    print("\n2c (second look, outside the 18). Pieces traded in the ten moves after the edge appears: her edges minus the other engines' edges of like size")
    if d is None:
        print("  too few")
        return
    lo, hi = boot(eps, lambda s: versus(s, key), n)
    print("  her edges %.2f (n %d) ; the others' %.2f (n %d) ; like size: %+.2f (95%%: %s) ; %s"
          % (hm, sum(1 for e in eps if e["her"]), om, sum(1 for e in eps if not e["her"]), d,
             "too few" if lo is None else "%+.2f to %+.2f" % (lo, hi), flag(lo, hi)))
    for grp in ("GREW", "FADED"):
        sub = [e for e in eps if e["group"] == grp]
        d, hm, om = versus(sub, key)
        if d is not None:
            lo, hi = boot(sub, lambda s: versus(s, key), n)
            print("  %-5s only: hers %.2f, the others' %.2f ; like size %+.2f (95%%: %s)"
                  % (grp, hm, om, d, "too few" if lo is None else "%+.2f to %+.2f" % (lo, hi)))


def control(all_eps, codes, n):
    """The referee's control (scout/2026-12-24-2.md, section 7): the same comparisons for her opponents' small
    edges against her, in the same games, and hers minus theirs. Games are resampled whole, so both sides move together."""
    reg = registry()
    rows = [e for e in all_eps if e["group"] in ("GREW", "FADED") and (e["her"] or is_her(e["opp"]))]
    games = {}
    for e in rows:
        games.setdefault(e["game"], []).append(e)
    games = list(games.values())
    print("\nThe control: her opponents' edges against her, in the same games")
    for who, f in (("hers", True), ("her opponents'", False)):
        s = [e for e in rows if e["her"] == f]
        print("  %-15s edges %d: GREW %d, FADED %d" % (who, len(s), sum(e["group"] == "GREW" for e in s), sum(e["group"] == "FADED" for e in s)))
    for code in codes:
        label, fn, kind, show = reg[code]
        if kind == "move" and not any(m["mine"] for e in rows if not e["her"] for m in e["moves"]):
            print("  %s %s: her opponents' stretches are not scored move by move yet" % (code, label))
            continue
        side = lambda s, f: fn([e for e in s if e["her"] == f])[0]
        a, b = side(rows, True), side(rows, False)
        rnd, va, vb, vd = random.Random(24), [], [], []
        for _ in range(n):
            s = [e for g in (games[rnd.randrange(len(games))] for _ in games) for e in g]
            x, y = side(s, True), side(s, False)
            if x is not None and y is not None:
                va.append(x)
                vb.append(y)
                vd.append(x - y)
        rng = lambda v: (pct(v, 0.025), pct(v, 0.975))
        print("  %s %s" % (code, label))
        for who, v, r in (("hers", a, rng(va)), ("her opponents'", b, rng(vb)), ("hers minus theirs", a - b, rng(vd))):
            print("     %-18s %s (95%%: %s to %s) ; %s" % (who, show(v), show(r[0]), show(r[1]), flag(*r)))


def report(args):
    ek = load("ek", "edge-keeping.py")
    engine, extra = args[0], args[1]
    specs, opts = parse_specs(args[2:])
    n = int(opts.get("resamples", 2000))
    ratings = None
    if "ratings" in opts:
        ratings = {}
        for l in open(opts["ratings"]):
            p = [x.strip() for x in l.split("|")]
            if len(p) >= 3 and p[2].lstrip("-").isdigit():
                ratings[p[0]] = int(p[2])
    given = None
    if "draws" in opts:
        given = {}
        for l in open(opts["draws"]):
            p = [x.strip() for x in l.split("|")]
            if len(p) >= 3 and p[1].isdigit() and int(p[1]) > 0:
                given[p[0]] = int(p[2]) / int(p[1])
    only = {l.strip() for l in open(opts["only"]) if l.strip()} if "only" in opts else None
    eps, born, played = [], 0, 0
    for name, scores, lst in specs:
        games = read_set(ek, engine, extra, name, lst)
        ref = read_scores(scores, os.path.join(extra, name + ".jsonl"))
        tally = {}
        for g in games:
            if g["result"] in ("1-0", "0-1", "1/2-1/2"):
                for a, b in ((g["white"], g["black"]), (g["black"], g["white"])):
                    t = tally.setdefault(a, {})
                    c = t.setdefault(b, [0, 0])
                    c[0] += 1
                    c[1] += g["result"] == "1/2-1/2"

        def draw_share(_, opp, me, tally=tally):
            if given is not None:
                return given.get(opp)
            gs = sum(c[0] for o, c in tally.get(opp, {}).items() if o != me and not is_her(o))
            ds = sum(c[1] for o, c in tally.get(opp, {}).items() if o != me and not is_her(o))
            return ds / gs if gs >= 5 else None

        e, b, p = build(ek, games, ref, ratings, draw_share, name, only)
        eps += e
        born += b
        played += p
    hers = [e for e in eps if e["her"]]
    others = [e for e in eps if not e["her"]]
    cnt = lambda grp, src=hers: sum(1 for e in src if e["group"] == grp)
    print("her games read: %d ; with an edge (+0.30 to +0.99 at its first position): %d ; first plus already +1.00 or more (left out): %d"
          % (played, len(hers), born))
    print("GREW %d ; FADED %d ; OPEN %d" % (cnt("GREW"), cnt("FADED"), cnt("OPEN")))
    for grp in ("GREW", "FADED", "OPEN"):
        g = [e for e in hers if e["group"] == grp]
        if g:
            print("  %-5s results W%d D%d L%d ; middle length of the stretch %d moves ; mean size at the start %+.2f"
                  % (grp, sum(e["out"] == 1 for e in g), sum(e["out"] == 0 for e in g), sum(e["out"] == -1 for e in g),
                     sorted((min(e["end"], 10 ** 6) - e["start"]) // 2 for e in g)[len(g) // 2], mean([e["size"] for e in g]) / 100))
    by_t = {}
    for e in hers:
        by_t.setdefault(e["t"], []).append(e["group"])
    print("  by set: " + " ; ".join("%s G%d F%d O%d" % (t, v.count("GREW"), v.count("FADED"), v.count("OPEN")) for t, v in sorted(by_t.items())))
    gf = [e for e in hers if e["group"] in ("GREW", "FADED")]
    if "json" in opts:
        json.dump(results(hers, gf, n), open(opts["json"], "w"), indent=1)
    if "check" in opts:
        search = json.load(open(opts["check"]))
        codes = opts["codes"].split(",") if "codes" in opts else [c for c in search if search[c]["clear"]]
        mv = [m for e in hers for m in e["moves"] if m["mine"]]
        print("her moves while ahead with a score before and after: %d" % len(mv))
        check(hers, gf, [e for e in others if e["group"] in ("GREW", "FADED")], search, codes, n)
        if opts.get("second") == "2c":
            second_look(hers, others, n)
        return
    if "control" in opts:
        control(eps, opts["control"].split(","), n)
        return
    if opts.get("second") == "only-2c":
        second_look(hers, others, n)
        return

    print("\n1. Where the edge leaks: her moves while ahead (GREW, FADED and OPEN together)")
    mv = [m for e in hers for m in e["moves"] if m["mine"]]
    leaks = [m for m in mv if m["d"] >= LEAK]
    print("  her moves with a score before and after: %d ; leaks (lost 0.20 or more): %d (%.1f%%)"
          % (len(mv), len(leaks), 100.0 * len(leaks) / max(1, len(mv))))
    # how sure the measure is (added after the trial run on Funplex, before the search set was read): a move
    # cannot improve a position, so her moves that "gained" 0.20 or more show how often the referee changes its mind
    gains = [m for m in mv if m["d"] <= -LEAK]
    omv = [m for e in hers for m in e["moves"] if not m["mine"]]
    print("  the measure's own noise: her moves that \"gained\" 0.20 or more (the referee changing its mind): %d (%.1f%%)"
          % (len(gains), 100.0 * len(gains) / max(1, len(mv))))
    print("  the opponents' moves in the same stretches: %d ; lost 0.20 or more: %d (%.1f%%) ; \"gained\" 0.20 or more: %d (%.1f%%)"
          % (len(omv), sum(m["d"] >= LEAK for m in omv), 100.0 * sum(m["d"] >= LEAK for m in omv) / max(1, len(omv)),
             sum(m["d"] <= -LEAK for m in omv), 100.0 * sum(m["d"] <= -LEAK for m in omv) / max(1, len(omv))))
    for code, label, attr in KINDS:
        d, ra, rb, k = move_rate(hers, attr)
        if d is None:
            print("  %s %-28s too few moves" % (code, label))
            continue
        lo, hi = boot(hers, lambda s, attr=attr: move_rate(s, attr), n)
        rng = "too few" if lo is None else "%+.1f to %+.1f" % (100 * lo, 100 * hi)
        print("  %s %-28s leaks %4.1f%% of %4d moves ; her other moves %4.1f%% ; difference %+.1f pts (95%%: %s) ; %s"
              % (code, label, 100 * ra, k, 100 * rb, 100 * d, rng, flag(lo, hi)))
    for grp in ("GREW", "FADED", "OPEN"):
        g = [e for e in hers if e["group"] == grp]
        m = [x for e in g for x in e["moves"] if x["mine"]]
        if g and m:
            print("  %-5s leaks a game %.2f ; share of her moves %.1f%% (%d moves)"
                  % (grp, sum(x["d"] >= LEAK for x in m) / len(g), 100.0 * sum(x["d"] >= LEAK for x in m) / len(m), len(m)))
    # description: the fall of FADED edges and the rise of GREW edges, by where it happened
    for grp, word in (("FADED", "fall"), ("GREW", "rise")):
        g = [e for e in hers if e["group"] == grp and e["v_start"] is not None and e["v_end"] is not None]
        if not g:
            continue
        sgn = 1 if grp == "FADED" else -1      # positive numbers = in the direction of the fall / the rise
        total = sum(sgn * (e["v_start"] - e["v_end"]) for e in g)
        her_big = sum(sgn * m["d"] for e in g for m in e["moves"] if m["mine"] and m["d"] >= LEAK)
        her_small = sum(sgn * m["d"] for e in g for m in e["moves"] if m["mine"] and m["d"] < LEAK)
        opp_big = sum(-sgn * m["d"] for e in g for m in e["moves"] if not m["mine"] and m["d"] >= LEAK)
        opp_small = sum(-sgn * m["d"] for e in g for m in e["moves"] if not m["mine"] and m["d"] < LEAK)
        seen_ = her_big + her_small + opp_big + opp_small
        print("  %s games (description): the %s, start to end, summed over %d games: %.2f pawns (scored move by move: %.2f)"
              % (grp, word, len(g), total / 100, seen_ / 100))
        if abs(total) > 0:
            print("     in pawns: her leaks %+.2f ; the opponent's moves that lost 0.20 or more %+.2f ; all the smaller steps together (hers and the opponent's) %+.2f"
                  % (her_big / 100, opp_big / 100, (her_small + opp_small) / 100))
            print("     as shares of the %s: her leaks %+.0f%% ; the opponent's slips %+.0f%% ; the smaller steps %+.0f%% (hers alone %+.0f%%, the opponent's alone %+.0f%%)"
                  % (word, 100 * her_big / total, 100 * opp_big / total, 100 * (her_small + opp_small) / total,
                     100 * her_small / total, 100 * opp_small / total))
        if grp == "FADED":
            none = sum(1 for e in g if not any(m["mine"] and m["d"] >= LEAK for m in e["moves"]))
            print("     FADED games with no leak of hers at all: %d of %d" % (none, len(g)))

    print("\n4a. Seconds on her leaks against her other moves while ahead (log of seconds over the middle value of her moves within five moves either side)")
    d, ma, mb, k = time_rel(hers)
    if d is None:
        print("  too few")
    else:
        lo, hi = boot(hers, time_rel, n)
        print("  leaks %.2f times her usual (%d moves) ; other moves %.2f times ; ratio %.2f (95%%: %s) ; %s"
              % (math.exp(ma), k, math.exp(mb), math.exp(d),
                 "too few" if lo is None else "%.2f to %.2f" % (math.exp(lo), math.exp(hi)), flag(lo, hi)))

    print("\n5a. The size of the edge when it appears (pawns), GREW minus FADED, plain")
    for label, src in (("hers", gf), ("the others (background)", [e for e in others if e["group"] in ("GREW", "FADED")])):
        f = lambda s: (lambda gm, fm: ((gm - fm) if gm is not None and fm is not None else None, gm, fm))(
            mean([e["size"] for e in s if e["group"] == "GREW"]), mean([e["size"] for e in s if e["group"] == "FADED"]))
        d, gm, fm = f(src)
        if d is None:
            print("  %s: too few" % label)
            continue
        lo, hi = boot(src, f, n if label == "hers" else max(200, n // 4))
        print("  %-24s GREW %+.2f (n %d) ; FADED %+.2f (n %d) ; difference %+.3f (95%%: %s) ; %s"
              % (label, gm / 100, sum(e["group"] == "GREW" for e in src), fm / 100, sum(e["group"] == "FADED" for e in src), d / 100,
                 "too few" if lo is None else "%+.3f to %+.3f" % (lo / 100, hi / 100), flag(lo, hi)))
    print("  bands (hers): " + " ; ".join("%+.2f to %+.2f: GREW %d, FADED %d" % (a / 100, (b - 1) / 100,
          sum(1 for e in gf if e["group"] == "GREW" and band_of(e["size"]) == k), sum(1 for e in gf if e["group"] == "FADED" and band_of(e["size"]) == k))
          for k, (a, b) in enumerate(BANDS)))

    print("\nGREW minus FADED among edges of like size (the number that counts), the plain difference beside it")
    for code, label, key, fmt, unit, who in SPLITS:
        for lab, src in (("hers", gf), ("others", [e for e in others if e["group"] in ("GREW", "FADED")])):
            if lab == "others" and (who == "hers" or not src):
                continue
            f = lambda s, key=key: banded(s, key)
            d, plain, gm, fm = f(src)
            nG = sum(1 for e in src if e["group"] == "GREW" and key(e) is not None)
            nF = sum(1 for e in src if e["group"] == "FADED" and key(e) is not None)
            if d is None:
                print("  %s %-6s %s: too few (GREW %d, FADED %d)" % (code, lab, label, nG, nF))
                continue
            lo, hi = boot(src, f, n if lab == "hers" else max(200, n // 4))
            show = lambda x: fmt % (x * unit)
            print("  %s %-6s %s\n       GREW %s (n %d) ; FADED %s (n %d) ; like size: %s (95%%: %s) ; plain: %s ; %s"
                  % (code, lab, label, show(gm).lstrip("+"), nG, show(fm).lstrip("+"), nF, show(d),
                     "too few" if lo is None else "%s to %s" % (show(lo), show(hi)), show(plain),
                     flag(lo, hi) if lab == "hers" else "background"))
    w = [e["wings"] for e in hers]
    print("  pawns on both wings (files a to c and f to h) when the edge appears: %d of %d of her edges" % (sum(w), len(w)))
    if ratings:
        f = lambda s: banded(s, lambda e: e["gap"])
        d, plain, gm, fm = f(gf)
        if d is not None:
            lo, hi = boot(gf, f, n)
            print("  background, the rating gap to the opponent: GREW %+.0f ; FADED %+.0f ; like size %+.0f (95%%: %s) ; plain %+.0f"
                  % (gm, fm, d, "too few" if lo is None else "%+.0f to %+.0f" % (lo, hi), plain))
    if opts.get("second") == "2c":
        second_look(hers, others, n)
    if "episodes" in opts:
        with open(opts["episodes"], "w") as f:
            f.write("set/game | group | edge appears at move | ends at move | size at the start | result for her | leaks of hers\n")
            for e in sorted(hers, key=lambda e: e["game"]):
                f.write("%s | %s | %d | %d | %+.2f | %s | %d\n" % (e["game"], e["group"], e["start"] // 2 + 1, min(e["end"], 10 ** 6) // 2 + 1,
                        e["size"] / 100, {1: "win", 0: "draw", -1: "loss"}[e["out"]], sum(1 for m in e["moves"] if m["mine"] and m["d"] >= LEAK)))


def draws(args):
    tally = {}
    for path in args:
        w = b = None
        for l in open(path, encoding="utf-8", errors="replace"):
            if l.startswith("[White "):
                w = l.split('"')[1]
            elif l.startswith("[Black "):
                b = l.split('"')[1]
            elif l.startswith("[Result ") and w and b:
                r = l.split('"')[1]
                if r in ("1-0", "0-1", "1/2-1/2") and not is_her(w) and not is_her(b):
                    for e in (w, b):
                        c = tally.setdefault(e, [0, 0])
                        c[0] += 1
                        c[1] += r == "1/2-1/2"
                w = b = None
    for e in sorted(tally):
        print("%s | %d | %d" % (e, tally[e][0], tally[e][1]))


if __name__ == "__main__":
    {"score": score, "report": report, "draws": draws}[sys.argv[1]](sys.argv[2:])
