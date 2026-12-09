#!/usr/bin/env python3
"""What Trinity's saved tournament games say: where the time goes, and where the points go.
(Scout, 9 December 2026; used for scout/2026-12-09.md)

Reads the game files in games/ccrl (the tester's PGN, with each move's
score, depth and seconds in its comment; book moves are marked "(Book)").

  times   seconds per move by move number, Trinity against her opponents in
          the same games, and how much of the clock each has left. No engine
          is run except a Trinity build that lists the legal moves.

          python3 scout/ccrl-games.py times <a Trinity build> <base s> <inc s> <game.pgn> [...]

  score   the referee's score of every position after the book (both sides'
          moves), kept in a file; a stopped run continues where it was.
          The referee is Stockfish as fetched by release/get_referee.sh (the
          program only), used purely to score positions (CLAUDE.md,
          Originality rule, the referee exception).

          REFEREE=<referee program> python3 scout/ccrl-games.py score \
              <a Trinity build> <referee nodes> <out.jsonl> <game.pgn> [...]

  report  from that file: how Trinity's expected result (the referee's score
          turned into game points with the curve of
          measurements/2026-12-08-endings: +0.69 is 67%, +1.00 is 76%, +2.00
          is 87%) rises and falls during a game, by the pieces on the board
          and by move number, split into her own moves and her opponents';
          margins are taken from game to game. Then her moves and her
          opponents' moves that gave away a tenth of a point or more.

          python3 scout/ccrl-games.py report <out.jsonl>

A referee's score also drifts by itself as a game goes on (it sees a lost
ending coming only gradually), and that drift lands on whoever moved. So
read "her expectation, change a game" first; the split by mover is rougher.

It is a measuring tool only: it changes nothing in the engine or the tests.
"""
import collections, importlib.util, json, math, os, re, subprocess, sys, threading

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tp", os.path.join(HERE, "table-pressure.py"))
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)
COMMENT = re.compile(r"(-?\d+\.\d+|[+-]?M\d+)/(\d+)\s+(\d+)\s*$")
MOVES = [(1, 15), (16, 25), (26, 35), (36, 45), (46, 60), (61, 80), (81, 999)]


def read(path, helper):
    text = open(path, encoding="utf-8", errors="replace").read()
    white = re.search(r'\[White "([^"]+)"', text).group(1)
    black = re.search(r'\[Black "([^"]+)"', text).group(1)
    result = re.search(r'\[Result "([^"]+)"', text).group(1)
    body = text.split("\n\n", 1)[1]
    bd, moves, sans, coms = tp.Board(), [], [], []
    for tok in re.findall(r"\{[^}]*\}|[^\s{}]+", body):
        if tok.startswith("{"):
            if moves and len(coms) == len(moves) - 1:
                coms.append(tok)
            continue
        tok = re.sub(r"^\d+\.+", "", tok)
        if not tok or tok in ("1-0", "0-1", "1/2-1/2", "*"):
            continue
        while len(coms) < len(moves):
            coms.append("")
        u = tp.to_uci(tok, bd, helper.legal(moves))
        bd.push(u)
        moves.append(u)
        sans.append(tok)
    while len(coms) < len(moves):
        coms.append("")
    return dict(file=os.path.basename(path), white=white, black=black, result=result,
                tri_white=white.lower().startswith("trinity"), moves=moves, sans=sans, coms=coms)


def read_all(engine, paths):
    helper = tp.Engine(engine)
    helper.send("uci")
    helper.ready()
    games = []
    for p in paths:
        try:
            games.append(read(p, helper))
        except Exception as ex:
            print("left out %s: %s" % (p, ex), file=sys.stderr)
    helper.send("quit")
    return games


def seconds(g, i):
    m = COMMENT.search(g["coms"][i].replace("\n", " ").rstrip("}").strip())
    return int(m.group(3)) if m else None


def times(args):
    engine, base, inc = args[0], float(args[1]), float(args[2])
    games = read_all(engine, args[3:])
    used = {True: collections.defaultdict(list), False: collections.defaultdict(list)}
    clock = {True: collections.defaultdict(list), False: collections.defaultdict(list)}
    unused = {True: [], False: []}
    for g in games:
        for mine in (True, False):
            t, spent, n = base, 0, 0
            for i in range(len(g["moves"])):
                if "(Book)" in g["coms"][i] or ((i % 2 == 0) == g["tri_white"]) != mine:
                    continue
                s = seconds(g, i)
                if s is None:
                    continue
                band = next(k for k, (a, z) in enumerate(MOVES) if a <= i // 2 + 1 <= z)
                used[mine][band].append(s)
                clock[mine][band].append(t)
                t, spent, n = t - s + inc, spent + s, n + 1
            if n >= 25:
                unused[mine].append(1 - spent / (base + inc * n))
    head = "  ".join("%7s" % ("%d-%d" % b if b[1] < 999 else "81 on") for b in MOVES)
    mean = lambda d: "  ".join("%7.1f" % (sum(d[k]) / max(1, len(d[k]))) for k in range(len(MOVES)))
    med = lambda v: sorted(v)[len(v) // 2]
    print("%d games; clock rebuilt as %g s at the first move after the book, +%g s a move" % (len(games), base, inc))
    print("moves:                     " + head)
    print("Trinity, seconds a move:   " + mean(used[True]))
    print("opponents, seconds a move: " + mean(used[False]))
    print("Trinity's clock, s:        " + mean(clock[True]))
    print("opponents' clock, s:       " + mean(clock[False]))
    print("time unused at the end of the game (median): Trinity %.0f%%, opponents %.0f%%" % (100 * med(unused[True]), 100 * med(unused[False])))


def score(args):
    engine, nodes, out = args[0], int(args[1]), args[2]
    referee = os.environ.get("REFEREE")
    if not referee:
        sys.exit("set REFEREE to the referee program (bash release/get_referee.sh <empty folder>)")
    games = read_all(engine, args[3:])
    json.dump(games, open(out + ".games.json", "w"))
    done = set()
    if os.path.exists(out):
        done = {(r["file"], r["ply"]) for r in map(json.loads, open(out))}
    todo = []
    for g in games:
        first = next((i for i, c in enumerate(g["coms"]) if "(Book)" not in c), len(g["moves"]))
        todo += [(g, ply) for ply in range(first, len(g["moves"]) + 1) if (g["file"], ply) not in done]
    print("%d games, %d positions to score" % (len(games), len(todo)), flush=True)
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
            p.stdin.write("ucinewgame\nposition startpos moves %s\ngo nodes %d\n" % (" ".join(g["moves"][:ply]), nodes))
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

    ts = [threading.Thread(target=worker) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def expected(cp):
    return 1 / (1 + math.exp(-1.05 * max(-3000, min(3000, cp)) / 100))


def report(out):
    games = json.load(open(out + ".games.json"))
    ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(out))}
    byg = {}
    for g in games:
        f, n = g["file"], len(g["moves"])
        first = next((i for i, c in enumerate(g["coms"]) if "(Book)" not in c), n)
        if not all(ref.get((f, i)) is not None for i in range(first, n + 1)) or first >= n:
            continue
        bd, pcs = tp.Board(), []
        for u in g["moves"]:
            pcs.append(len(bd.sq))
            bd.push(u)
        rows = []
        for i in range(first, n):
            mine = (i % 2 == 0) == g["tri_white"]
            eb, ea = expected(ref[(f, i)]), expected(-ref[(f, i + 1)])
            rows.append(dict(file=f, move=i // 2 + 1, san=g["sans"][i], mine=mine, eb=eb, ea=ea, loss=eb - ea, pcs=pcs[i],
                             cap="x" in g["sans"][i], cpb=ref[(f, i)], cpa=-ref[(f, i + 1)]))
        res = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(g["result"])
        e0 = rows[0]["eb"] if rows[0]["mine"] else 1 - rows[0]["eb"]
        byg[f] = dict(rows=rows, e0=e0, res=None if res is None else (res if g["tri_white"] else 1 - res))

    def table(title, files, keyf, keys):
        print("\n  " + title)
        print("    %-18s| %-30s| %-30s| %-30s" % ("", "her expectation, change a game", "of it on her own moves", "on her opponents' moves"))
        for k in keys:
            cols = [[], [], []]
            for f in files:
                rs = [r for r in byg[f]["rows"] if keyf(r) == k]
                delta = lambda r: -r["loss"] if r["mine"] else r["loss"]
                cols[0].append(sum(delta(r) for r in rs))
                cols[1].append(sum(delta(r) for r in rs if r["mine"]))
                cols[2].append(sum(delta(r) for r in rs if not r["mine"]))

            def ms(v):
                m = sum(v) / len(v)
                se = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1) / len(v))
                return "%-30s" % ("%+.3f +/- %.3f" % (m, 1.96 * se))

            print("    %-18s| %s| %s| %s" % (k, ms(cols[0]), ms(cols[1]), ms(cols[2])))

    def phase(r):
        p = r["pcs"]
        return "26 to 32 pieces" if p >= 26 else ("20 to 25" if p >= 20 else ("14 to 19" if p >= 14 else ("6 to 13" if p >= 6 else "5 or fewer")))

    def band(r):
        m = r["move"]
        return "moves to 20" if m <= 20 else ("21 to 30" if m <= 30 else ("31 to 40" if m <= 40 else ("41 to 60" if m <= 60 else "61 on")))

    groups = collections.defaultdict(list)
    for f in byg:
        groups["all games"].append(f)
        groups["tournament " + f.split("-")[0]].append(f)
    for label, files in groups.items():
        if len(files) < 5:
            continue
        known = [f for f in files if byg[f]["res"] is not None]
        print("\n=== %s: %d games; after the book the referee gave Trinity %.1f%%; she scored %.1f%% ===" % (
            label, len(files), 100 * sum(byg[f]["e0"] for f in files) / len(files), 100 * sum(byg[f]["res"] for f in known) / max(1, len(known))))
        table("by pieces on the board", files, phase, ["26 to 32 pieces", "20 to 25", "14 to 19", "6 to 13", "5 or fewer"])
        table("by move number", files, band, ["moves to 20", "21 to 30", "31 to 40", "41 to 60", "61 on"])
    rows = [r for f in byg for r in byg[f]["rows"]]
    print("\nMoves that gave away a tenth of a game point or more (referee), in %d games:" % len(byg))
    for who, mine in (("Trinity", True), ("opponents", False)):
        big = [r for r in rows if r["mine"] == mine and r["loss"] >= 0.10]
        c = collections.Counter((("winning, 75%+" if r["eb"] >= 0.75 else ("better, 60 to 75%" if r["eb"] >= 0.60 else ("level, 40 to 60%" if r["eb"] >= 0.40 else "worse"))), phase(r)) for r in big)
        print("  %s: %d moves, %.2f points in all" % (who, len(big), sum(r["loss"] for r in big)))
        for st in ("winning, 75%+", "better, 60 to 75%", "level, 40 to 60%", "worse"):
            print("     from %-18s " % st + "  ".join("%s: %d" % (ph, c[(st, ph)]) for ph in ("26 to 32 pieces", "20 to 25", "14 to 19", "6 to 13", "5 or fewer")))
    print("\nTrinity's such moves from a winning position (75%+), largest first:")
    for r in sorted([r for r in rows if r["mine"] and r["loss"] >= 0.10 and r["eb"] >= 0.75], key=lambda r: -r["loss"]):
        print("   %-44s move %3d %-8s %s %2d pieces  referee %+.2f to %+.2f  (%.0f%% to %.0f%%)" % (
            r["file"][:44], r["move"], r["san"], "capture" if r["cap"] else "       ", r["pcs"], r["cpb"] / 100, r["cpa"] / 100, 100 * r["eb"], 100 * r["ea"]))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 5 and a[0] == "times":
        times(a[1:])
    elif len(a) >= 5 and a[0] == "score":
        score(a[1:])
    elif len(a) == 2 and a[0] == "report":
        report(a[1])
    else:
        print(__doc__)
        sys.exit(1)
