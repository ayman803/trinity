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

           python3 scout/sides-check.py report <sides.txt> <out.jsonl>

Nothing here uses an engine's opinion of a move: only the referee's score of
a position and the result of the game it came from.
It is a measuring tool only.
"""
import collections, json, os, random, subprocess, sys, threading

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


def report(args):
    files, rows = read_sides(args[0])
    ref = {}
    for l in open(args[1]):
        try:
            d = json.loads(l)
            if d["cp"] is not None:
                ref[d["fen"]] = d["cp"]
        except Exception:
            pass
    data = []
    for r in rows:
        if r["fen"] not in ref:
            continue
        stm_white = r["fen"].split()[1] == "w"
        tri_white = r["colour"] == "w"
        lead = ref[r["fen"]] / 100.0 * (1 if stm_white == tri_white else -1)     # the referee's score from Trinity's side, pawns
        res = r["white"] if tri_white else 1 - r["white"]                        # the game's result for Trinity
        data.append(dict(lead=lead, res=res, opp=r["opp"], game=r["game"], clock=files.get(r["file"], ("", ""))[1]))
    print("%d positions with a referee score, from %d games" % (len(data), len(set(d["game"] for d in data))))
    clocks = collections.Counter(d["clock"] for d in data)
    print("time controls:", dict(clocks))
    rnd = random.Random(12)

    def cell(sub):
        return (100 * sum(sub) / len(sub)) if sub else float("nan")

    def compare(pool, lo, hi):
        """Trinity's score with a lead of lo..hi, her opponents' score with the same lead, the difference and its margin (games resampled)."""
        bygame = collections.defaultdict(list)
        for d in pool:
            bygame[d["game"]].append(d)
        games = list(bygame)

        def val(gs):
            t = [d["res"] for g in gs for d in bygame[g] if lo <= d["lead"] < hi]
            o = [1 - d["res"] for g in gs for d in bygame[g] if lo <= -d["lead"] < hi]
            return cell(t), len(t), cell(o), len(o)
        v = val(games)
        if v[1] < 20 or v[3] < 20:
            return v, None
        bs = []
        for _ in range(1000):
            w = val([rnd.choice(games) for _ in games])
            if w[1] and w[3]:
                bs.append(w[0] - w[2])
        bs.sort()
        return v, (bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1])

    def block(title, pool):
        level = [d["res"] for d in pool if abs(d["lead"]) < 0.3]
        print("%s: %d positions; from level positions (referee within 0.30) Trinity scored %.1f%% (%d positions)" % (title, len(pool), cell(level), len(level)))
        out = {}
        for lo, hi in BANDS + ((0.5, 1.5),):
            v, ci = compare(pool, lo, hi)
            tag = "lead %.1f to %.1f" % (lo, hi) + (" (the two smaller bands together)" if (lo, hi) == (0.5, 1.5) else "")
            if ci is None:
                print("    %-48s too few positions (%d and %d)" % (tag, v[1], v[3]))
            else:
                print("    %-48s Trinity ahead: %.1f%% (%d) | opponent ahead: %.1f%% (%d) | Trinity minus opponent %+.1f (95%%: %+.1f to %+.1f)" % (
                    tag, v[0], v[1], v[2], v[3], v[0] - v[2], ci[0], ci[1]))
            out[(lo, hi)] = (v, ci)
        return out

    for clock in sorted(clocks, key=lambda c: -clocks[c]):
        pool = [d for d in data if d["clock"] == clock]
        if len(pool) < 500:
            print("\ntime control %s: only %d positions, not reported" % (clock or "?", len(pool)))
            continue
        print("\n=== time control %s ===" % (clock or "?"))
        allv = block("all opponents", pool)
        same = 0
        named = 0
        for opp in sorted(set(d["opp"] for d in pool)):
            o = block("against " + opp, [d for d in pool if d["opp"] == opp])
            v, ci = o[(0.5, 1.5)]
            if ci is not None:
                named += 1
                same += (v[0] - v[2]) < 0
        v, ci = allv[(0.5, 1.5)]
        print("\nThe rule written down on 11 December, before any number: real if, at a lead of 0.5 to 1.5, she scores 3 points or more")
        print("below her opponents at the same lead, outside the margin, with at least three of the five opponents in the same direction.")
        if ci is None:
            print("  -> cannot be judged: too few positions")
        else:
            diff = v[0] - v[2]
            ok = diff <= -3 and ci[1] < 0 and same >= 3
            print("  -> difference %+.1f (95%%: %+.1f to %+.1f); opponents with Trinity below: %d of %d  =>  %s" % (
                diff, ci[0], ci[1], same, named, "REAL by the rule" if ok else "NOT shown: by the rule this line of work is closed as chance"))
        print("Read each opponent's line next to her score from level positions against it: against a weaker engine she should make")
        print("more of a lead than it does, against a stronger one less. (Added 12 December, also before any number.)")


if __name__ == "__main__":
    modes = {"score": score, "report": report}
    if len(sys.argv) < 4 or sys.argv[1] not in modes:
        print(__doc__)
        sys.exit(1)
    modes[sys.argv[1]](sys.argv[2:])
