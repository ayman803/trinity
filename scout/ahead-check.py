#!/usr/bin/env python3
"""Does she play worse than her opponents when ahead (or behind)?  (Scout, 11 December 2026; scout/2026-12-11-3.md)

Works on the saved tournament games (games/ccrl). Two steps come first, with
scout/ccrl-games.py, which reads the game files and scores every position
after the book with the referee at 1 million nodes:

    REFEREE=<referee> python3 scout/ccrl-games.py score <a Trinity build> 1000000 <quick.jsonl> games/ccrl/*.pgn

(the referee is Stockfish as fetched by release/get_referee.sh, the program
only, used purely to score positions; it writes <quick.jsonl> and
<quick.jsonl>.games.json). Then:

  deep     the referee again, deeper, on every position with 14 pieces or
           more where the quick score has the side to move at 56.5% or more
           or at 43.5% or less, and on the position after that move. A
           stopped run continues from its file. About 2.7 hours for 88 games
           at 6 million nodes on 4 cores.

           REFEREE=<referee> python3 scout/ahead-check.py deep <quick.jsonl> <nodes> <deep.jsonl>

  report   from both files: the change of the mover's own expected result on
           its own moves, Trinity against her opponents, when the mover is
           ahead (60% or more) and when it is behind (40% or less), by the
           deep referee; and how each side scored in the games in which it
           reached a lasting lead. Margins from resampling the games.
           An optional last word limits the report to game files whose name
           starts with it (for example 16065).

           python3 scout/ahead-check.py report <quick.jsonl> <deep.jsonl> [prefix]

Expected result from a score: the curve of measurements/2026-12-08-endings
(+0.69 is 67%, +1.00 is 76%, +2.00 is 87%).

What it cannot do: the referee is not stronger than the players in these
games, and 88 games give wide margins. It is a measuring tool only.
"""
import collections, importlib.util, json, math, os, random, subprocess, sys, threading

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def E(cp):
    return 1 / (1 + math.exp(-1.05 * max(-3000, min(3000, cp)) / 100))


def moves_of(quick):
    """Every move after the book: who moved, the quick referee before and after (mover's side), pieces, result for the mover."""
    spec = importlib.util.spec_from_file_location("tp", os.path.join(HERE, "table-pressure.py"))
    tp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tp)
    games = json.load(open(quick + ".games.json"))
    ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(quick))}
    rows = []
    for g in games:
        f, n = g["file"], len(g["moves"])
        bd = tp.Board()
        first = next((i for i, c in enumerate(g["coms"]) if "(Book)" not in c), n)
        res = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(g["result"])
        tw = str(g["tri_white"]) == "True"
        for i, u in enumerate(g["moves"]):
            white, pcs = bd.white, len(bd.sq)
            bd.push(u)
            if i < first or (f, i) not in ref or (f, i + 1) not in ref:
                continue
            rows.append(dict(file=f, i=i, move=i // 2 + 1, mine=(white == tw), cpb=ref[(f, i)], cpa=-ref[(f, i + 1)], pcs=pcs,
                             res=None if res is None else (res if white else 1 - res)))
    return games, rows


def deep(args):
    quick, nodes, out = args[0], int(args[1]), args[2]
    referee = os.environ.get("REFEREE")
    if not referee:
        sys.exit("set REFEREE to the referee program (bash release/get_referee.sh <empty folder>)")
    games, rows = moves_of(quick)
    byname = {g["file"]: g for g in games}
    need = set()
    for r in rows:
        if r["pcs"] >= 14 and (E(r["cpb"]) >= 0.565 or E(r["cpb"]) <= 0.435):
            need.add((r["file"], r["i"]))
            need.add((r["file"], r["i"] + 1))
    done = set()
    if os.path.exists(out):
        for l in open(out):
            d = json.loads(l)
            done.add((d["file"], d["ply"]))
    todo = sorted(need - done)
    print(len(need), "positions,", len(todo), "to do", flush=True)
    lock = threading.Lock()

    def worker():
        p = subprocess.Popen([referee], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

        def send(t):
            p.stdin.write(t + "\n")
            p.stdin.flush()

        send("uci"); send("setoption name Hash value 512"); send("setoption name Threads value 1"); send("isready")
        while p.stdout.readline().strip() != "readyok":
            pass
        while True:
            with lock:
                if not todo:
                    break
                f, ply = todo.pop()
            send("ucinewgame"); send("position startpos moves " + " ".join(byname[f]["moves"][:ply])); send("go nodes %d" % nodes)
            sc = None
            while True:
                l = p.stdout.readline()
                if l.startswith("info") and " score " in l and "bound" not in l:
                    t = l.split()
                    k = t.index("score")
                    sc = int(t[k + 2]) if t[k + 1] == "cp" else (30000 if int(t[k + 2]) > 0 else -30000)
                if l.startswith("bestmove"):
                    break
            with lock:
                open(out, "a").write(json.dumps({"file": f, "ply": ply, "cp": sc}) + "\n")
        send("quit")

    ts = [threading.Thread(target=worker) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("done", flush=True)


def report(args):
    quick, deepf = args[0], args[1]
    prefix = args[2] if len(args) > 2 else ""
    _, rows = moves_of(quick)
    rows = [r for r in rows if r["file"].startswith(prefix)]
    dp = {}
    for l in open(deepf):
        d = json.loads(l)
        dp[(d["file"], d["ply"])] = d["cp"]
    files = sorted(set(r["file"] for r in rows))
    byf = collections.defaultdict(list)
    allf = collections.defaultdict(list)
    for r in rows:
        allf[r["file"]].append(r)
        f = r["file"]
        if r["pcs"] < 14 or (f, r["i"]) not in dp or (f, r["i"] + 1) not in dp:
            continue
        d = dict(r)
        d["eb"] = E(dp[(f, r["i"])])
        d["ea"] = E(-dp[(f, r["i"] + 1)])
        byf[f].append(d)
    print("%d games%s; deep referee on %d moves (14 pieces or more, one side ahead or behind by the quick referee)" % (
        len(files), (" (files starting with " + prefix + ")") if prefix else "", sum(len(v) for v in byf.values())))
    rnd = random.Random(6)

    def table(label, sel):
        def val(fs):
            a = [r for f in fs for r in byf[f] if r["mine"] and sel(r)]
            b = [r for f in fs for r in byf[f] if not r["mine"] and sel(r)]
            g = lambda x: (100 * sum(r["ea"] - r["eb"] for r in x) / len(x)) if x else 0.0
            return g(a), len(a), g(b), len(b)
        v = val(files)
        bs = sorted((lambda y: y[0] - y[2])(val([rnd.choice(files) for _ in files])) for _ in range(2000))
        print("  %-28s Trinity %+.3f per 100 own moves (%4d) | opponents %+.3f (%4d) | difference %+.3f (95%%: %+.3f to %+.3f)" % (
            label, v[0], v[1], v[2], v[3], v[0] - v[2], bs[50], bs[1949]))

    print("change of the mover's own expected result on its own moves:")
    table("mover ahead (60% or more)", lambda r: r["eb"] >= 0.60)
    table("mover ahead 60 to 75%", lambda r: 0.60 <= r["eb"] < 0.75)
    table("mover ahead 75% or more", lambda r: r["eb"] >= 0.75)
    table("mover behind (40% or less)", lambda r: r["eb"] <= 0.40)
    big = lambda r: r["eb"] >= 0.60 and r["eb"] - r["ea"] >= 0.10
    print("single moves that gave away 0.10 or more while ahead: Trinity %d, opponents %d" % (
        sum(1 for f in files for r in byf[f] if r["mine"] and big(r)), sum(1 for f in files for r in byf[f] if not r["mine"] and big(r))))
    print("games in which a side reached a lasting lead (the deep referee where there is one), and how it scored:")
    for thr, need in ((0.60, 3), (0.65, 3), (0.70, 3)):
        for who, mine in (("Trinity", True), ("opponents", False)):
            x = []
            for f in files:
                own = sorted([r for r in allf[f] if r["mine"] == mine], key=lambda r: r["i"])
                run = []
                for r in own:
                    e = E(dp[(f, r["i"])]) if (f, r["i"]) in dp else E(r["cpb"])
                    run = run + [e] if (r["pcs"] >= 14 and e >= thr) else []
                    if len(run) >= need:
                        if r["res"] is not None:
                            x.append((sum(run[-need:]) / need, r["res"]))
                        break
            if not x:
                continue
            exp = sum(a for a, _ in x) / len(x)
            got = sum(b for _, b in x) / len(x)
            bs = sorted((lambda s: sum(b - a for a, b in s) / len(s))([rnd.choice(x) for _ in x]) for _ in range(2000))
            print("  %d%% or more for %d own moves: %-9s %2d games; referee expected %.1f%%, scored %.1f%% (%+.1f; 95%%: %+.1f to %+.1f); wins %d, draws %d, losses %d" % (
                100 * thr, need, who, len(x), 100 * exp, 100 * got, 100 * (got - exp), 100 * bs[50], 100 * bs[1949],
                sum(1 for _, b in x if b == 1), sum(1 for _, b in x if b == 0.5), sum(1 for _, b in x if b == 0)))


if __name__ == "__main__":
    modes = {"deep": deep, "report": report}
    if len(sys.argv) < 4 or sys.argv[1] not in modes:
        print(__doc__)
        sys.exit(1)
    modes[sys.argv[1]](sys.argv[2:])
