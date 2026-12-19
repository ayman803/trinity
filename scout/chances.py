#!/usr/bin/env python3
"""Winning chances: in how many games does the referee put an engine clearly ahead?
(Scout, 14 December 2026; used for scout/2026-12-14-3.md, the advisor's challenge
"she doesn't create winning chances", stage 1)

Reads a tester's game files of one event (each move's comment carries the
engine's own score; book moves are marked "(Book)"); every engine of the
event is treated alike. A game file may start from a set-up position (a
game the tester resumed); it is then read and scored from that position.

  score   the referee's score of every position from the first move out of
          the book to the last, kept in a file; a stopped run continues.
          Same record as scout/ccrl-games.py score, so one file can be
          filled by either. The referee is Stockfish as fetched by
          release/get_referee.sh (the program only), used purely to score
          positions (CLAUDE.md, Originality rule, the referee exception).

          REFEREE=<referee program> python3 scout/chances.py score \
              <a Trinity build> <referee nodes> <out.jsonl> <game.pgn> [...]

  report  from that file: for every engine, the games in which the referee
          had it at +1.00 or better at some position (a "chance"), how many
          of those it won, and the same against it; then Trinity against
          the rest of the field (Fisher's exact test, one side).

          python3 scout/chances.py report <a Trinity build> <out.jsonl> <game.pgn> [...]

  scale   each engine's own printed score (from the move comments) set
          against the referee's score of the same position after its move:
          how much larger or smaller an engine prints than the referee
          sees, when it is ahead and when it is behind (the advisor's
          question of 14 December: is a stretched score hers alone?).

          python3 scout/chances.py scale <a Trinity build> <out.jsonl> <game.pgn> [...]

The Trinity build is used only to list the legal moves of a position.
It is a measuring tool only: it changes nothing in the engine or the tests.
"""
import collections, importlib.util, json, math, os, re, subprocess, sys, threading

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tp", os.path.join(HERE, "table-pressure.py"))
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)
MATE = 90000


class Board(tp.Board):
    def __init__(s, fen):
        s.sq = {}
        for ri, row in enumerate(fen.split()[0].split("/")):
            f = 0
            for c in row:
                if c.isdigit():
                    f += int(c)
                else:
                    s.sq["abcdefgh"[f] + str(8 - ri)] = c
                    f += 1
        s.white = fen.split()[1] == "w"


def where(fen, moves):
    return ("position fen %s" % fen if fen else "position startpos") + (" moves " + " ".join(moves) if moves else "")


def legal(helper, fen, moves):
    helper.send(where(fen, moves))
    helper.send("go perft 1")
    out = []
    while True:
        l = helper.p.stdout.readline().strip()
        if l.startswith("Nodes searched"):
            return out
        m = re.match(r"^([a-h][1-8][a-h][1-8][qrbn]?):", l)
        if m:
            out.append(m.group(1))


def read(path, helper):
    text = open(path, encoding="utf-8", errors="replace").read()
    tag = lambda k: (re.search(r'\[%s "([^"]*)"' % k, text) or [None, ""])[1]
    fen = tag("FEN") or None
    body = text.split("\n\n", 1)[1]
    bd, moves, coms = Board(fen or tp.START), [], []
    white_first = bd.white
    for tok in re.findall(r"\{[^}]*\}|[^\s{}]+", body):
        if tok.startswith("{"):
            if moves and len(coms) == len(moves) - 1:
                coms.append(tok)
            continue
        tok = re.sub(r"^\d+\.+", "", tok)
        if not tok or set(tok) == {"."} or tok in ("1-0", "0-1", "1/2-1/2", "*"):
            continue
        while len(coms) < len(moves):
            coms.append("")
        u = tp.to_uci(tok, bd, legal(helper, fen, moves))
        bd.push(u)
        moves.append(u)
    while len(coms) < len(moves):
        coms.append("")
    first = next((i for i, c in enumerate(coms) if "(Book)" not in c), len(moves))
    return dict(file=os.path.basename(path), white=tag("White"), black=tag("Black"), result=tag("Result"),
                fen=fen, white_first=white_first, moves=moves, first=first, coms=coms)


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


def score(args):
    engine, nodes, out = args[0], int(args[1]), args[2]
    referee = os.environ.get("REFEREE")
    if not referee:
        sys.exit("set REFEREE to the referee program (bash release/get_referee.sh <empty folder>)")
    games = read_all(engine, args[3:])
    done = set()
    if os.path.exists(out):
        done = {(r["file"], r["ply"]) for r in map(json.loads, open(out))}
    todo = []
    for g in games:
        todo += [(g, ply) for ply in range(g["first"], len(g["moves"]) + 1) if (g["file"], ply) not in done]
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
            p.stdin.write("ucinewgame\n%s\ngo nodes %d\n" % (where(g["fen"], g["moves"][:ply]), nodes))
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
    print("done", flush=True)


def lower_tail(k, n1, K, N):
    """Fisher's exact test, one side: the chance of k or fewer marked games among n1 drawn from N of which K are marked."""
    return sum(math.comb(K, i) * math.comb(N - K, n1 - i) for i in range(0, k + 1) if n1 - i <= N - K) / math.comb(N, n1)


def view(games, ref):
    """For each game: the referee's scores from White's view, first scored position to the last (None if a score is missing)."""
    rows = []
    for g in games:
        line = []
        for ply in range(g["first"], len(g["moves"]) + 1):
            cp = ref.get((g["file"], ply))
            if cp is None:
                line = None
                break
            white_to_move = g["white_first"] == (ply % 2 == 0)
            line.append(cp if white_to_move else -cp)
        rows.append(line)
    return rows


def best(line, sign):
    return max(sign * v for v in line) if line else None


def run_of(line, sign, bar, need):
    n = 0
    for v in line:
        n = n + 1 if sign * v >= bar else 0
        if n >= need:
            return True
    return False


def short(name):
    return name.split()[0]


def report(args):
    engine, out = args[0], args[1]
    games = read_all(engine, args[2:])
    ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(out)) if r["cp"] is not None}
    lines = view(games, ref)
    missing = [g["file"] for g, l in zip(games, lines) if l is None]
    if missing:
        print("NOT COMPLETE: %d games still without all their scores; they are left out below" % len(missing))
    use = [(g, l) for g, l in zip(games, lines) if l is not None]
    print("%d games, %d positions scored; %d of the games start from a set-up position (%s)" % (
        len(use), sum(len(l) for _, l in use), sum(1 for g, _ in use if g["fen"]),
        ", ".join(g["file"].split("_")[0] for g, _ in use if g["fen"]) or "none"))
    res = collections.Counter(g["result"] for g, _ in use)
    print("results: White wins %d, draws %d, Black wins %d, other %d" % (
        res["1-0"], res["1/2-1/2"], res["0-1"], len(use) - res["1-0"] - res["1/2-1/2"] - res["0-1"]))

    def table(bar, need, title, show=True, pool=None):
        # one record per engine and game: (engine, opponent, chance for, chance against, points)
        recs = []
        for g, l in (use if pool is None else pool):
            for name, opp, sign, win in ((g["white"], g["black"], 1, "1-0"), (g["black"], g["white"], -1, "0-1")):
                pts = 1.0 if g["result"] == win else 0.5 if g["result"] == "1/2-1/2" else 0.0
                recs.append((short(name), short(opp), run_of(l, sign, bar, need), run_of(l, -sign, bar, need), pts, g["file"]))
        names = sorted({r[0] for r in recs})
        stat = {}
        for n in names:
            mine = [r for r in recs if r[0] == n]
            stat[n] = dict(games=len(mine), pts=sum(r[4] for r in mine), cf=sum(r[2] for r in mine),
                           won=sum(1 for r in mine if r[2] and r[4] == 1.0), ca=sum(r[3] for r in mine),
                           lost=sum(1 for r in mine if r[3] and r[4] == 0.0),
                           wins=sum(1 for r in mine if r[4] == 1.0), losses=sum(1 for r in mine if r[4] == 0.0))
        if show:
            print("\n" + title)
            print("%-13s %5s %6s  %-12s %-9s %-13s %-7s %s" % ("engine", "games", "points", "chances for", "won", "chances agst", "lost", "for+agst"))
            for n in sorted(names, key=lambda n: (-stat[n]["cf"] / stat[n]["games"], n)):
                s = stat[n]
                print("%-13s %5d %6.1f  %2d (%3.0f%%)    %2d        %2d (%3.0f%%)     %2d      %2d" % (
                    n, s["games"], s["pts"], s["cf"], 100 * s["cf"] / s["games"], s["won"], s["ca"], 100 * s["ca"] / s["games"], s["lost"], s["cf"] + s["ca"]))
        tri = next((n for n in names if n.lower().startswith("trinity")), None)
        if not tri:
            return
        t = stat[tri]
        field = [r for r in recs if r[0] != tri]
        fk, fn = sum(r[2] for r in field), len(field)
        fwon = sum(1 for r in field if r[2] and r[4] == 1.0)
        p = lower_tail(t["cf"], t["games"], t["cf"] + fk, t["games"] + fn)
        rank = 1 + sum(1 for n in names if stat[n]["cf"] / stat[n]["games"] > t["cf"] / t["games"])
        ties = sum(1 for n in names if n != tri and stat[n]["cf"] / stat[n]["games"] == t["cf"] / t["games"])
        both = 1 + sum(1 for n in names if (stat[n]["cf"] + stat[n]["ca"]) / stat[n]["games"] > (t["cf"] + t["ca"]) / t["games"])
        print("%s: Trinity %d of %d games (%.0f%%), won %d of them; against her %d of %d; the other %d engines %d of %d (%.0f%%), won %d of them (%.0f%%)" % (
            "  at this bar" if show else title, t["cf"], t["games"], 100 * t["cf"] / t["games"], t["won"], t["ca"], t["games"],
            len(names) - 1, fk, fn, 100 * fk / fn, fwon, 100 * fwon / max(1, fk)))
        print("    Fisher, one side: %.3f  (gap if below 0.025). Her place by chance rate: %d of %d%s; by chances for plus against: %d of %d" % (
            p, rank, len(names), " (level with %d more)" % ties if ties else "", both, len(names)))
        return stat

    table(100, 1, "A chance = the referee has the engine at +1.00 or better at one position or more (the test)")
    table(70, 1, "bar +0.70", show=False)
    table(150, 1, "bar +1.50", show=False)
    table(100, 4, "bar +1.00 at four positions in a row (a chance that lasts)", show=False)
    table(100, 1, "bar +1.00, without the games that start from a set-up position", show=False, pool=[x for x in use if not x[0]["fen"]])
    tri_games = [(g, l) for g, l in use if "trinity" in (g["white"] + g["black"]).lower()]
    print("\nTrinity's own games (referee's best and worst for her, in pawns):")
    for g, l in sorted(tri_games, key=lambda x: int(x[0]["file"].split("_")[0])):
        sign = 1 if g["white"].lower().startswith("trinity") else -1
        print("  game %-3s %-5s vs %-12s %-7s best %+5.2f  worst %+5.2f" % (
            g["file"].split("_")[0], "White" if sign == 1 else "Black", short(g["black"] if sign == 1 else g["white"]), g["result"],
            best(l, sign) / 100, -best(l, -sign) / 100))
    tb = sorted(best(l, 1 if g["white"].lower().startswith("trinity") else -1) for g, l in tri_games)
    fb = sorted(best(l, s) for g, l in use for s, n in ((1, g["white"]), (-1, g["black"])) if not n.lower().startswith("trinity") and l)
    med = lambda v: (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2 if v else float("nan")
    print("median of the best score an engine reached in a game: Trinity %+.2f (%d games), the others %+.2f (%d engine-games)" % (
        med(tb) / 100, len(tb), med(fb) / 100, len(fb)))
    # not part of the test: colour, and what her own opponents and colours would give an average engine
    recs = []
    for g, l in use:
        for name, opp, sign, win, col in ((g["white"], g["black"], 1, "1-0", "White"), (g["black"], g["white"], -1, "0-1", "Black")):
            pts = 1.0 if g["result"] == win else 0.5 if g["result"] == "1/2-1/2" else 0.0
            recs.append(dict(e=short(name), o=short(opp), col=col, ch=run_of(l, sign, 100, 1), pts=pts, game=g["file"].split("_")[0], best=best(l, sign)))
    field = [r for r in recs if not r["e"].lower().startswith("trinity")]
    hers = [r for r in recs if r["e"].lower().startswith("trinity")]
    print("\nNot part of the test. Chances (+1.00) by colour, the other engines: " + "; ".join(
        "%s %d of %d games (%.0f%%)" % (c, sum(r["ch"] for r in field if r["col"] == c), sum(1 for r in field if r["col"] == c),
                                      100 * sum(r["ch"] for r in field if r["col"] == c) / max(1, sum(1 for r in field if r["col"] == c))) for c in ("White", "Black")))
    exp, none = 0.0, 1.0
    for r in sorted(hers, key=lambda r: int(r["game"])):
        same = [x for x in field if x["o"] == r["o"] and x["col"] == r["col"]]
        k = sum(x["ch"] for x in same)
        q = k / len(same) if same else 0.0
        exp, none = exp + q, none * (1 - q)
        print("  game %-3s %s vs %-12s the other engines with that colour against that opponent: %d chances in %d games; her best %+.2f" % (
            r["game"], r["col"], r["o"], k, len(same), r["best"] / 100))
    print("an average engine with her opponents and colours: %.1f chances in %d games; none at all: probability %.2f (she: %d)" % (
        exp, len(hers), none, sum(r["ch"] for r in hers)))
    print("the other engines' chances, game by game:")
    for r in sorted(field, key=lambda r: int(r["game"])):
        if r["ch"]:
            print("   game %-3s %-12s %s vs %-12s best %+6.2f  %s" % (r["game"], r["e"], r["col"], r["o"], min(r["best"], 9999) / 100,
                                                                 {1.0: "won", 0.5: "draw", 0.0: "lost"}[r["pts"]]))
    # live games: either side at +1.00 or better at one position or more (the "quiet games" test of scout/2026-12-15-3.md)
    live = lambda l: run_of(l, 1, 100, 1) or run_of(l, -1, 100, 1)
    hers_l = [live(l) for g, l in use if "trinity" in (g["white"] + g["black"]).lower()]
    rest_l = [live(l) for g, l in use if "trinity" not in (g["white"] + g["black"]).lower()]
    if hers_l and rest_l:
        print("\nlive games (either side at +1.00 or better): her games %d of %d (%.0f%%); games without her %d of %d (%.0f%%); Fisher, one side: %.4f (quiet if below 0.025)" % (
            sum(hers_l), len(hers_l), 100 * sum(hers_l) / len(hers_l), sum(rest_l), len(rest_l), 100 * sum(rest_l) / len(rest_l),
            lower_tail(sum(hers_l), len(hers_l), sum(hers_l) + sum(rest_l), len(hers_l) + len(rest_l))))
    no_tri = [g for g, l in use if "trinity" not in (g["white"] + g["black"]).lower()]
    d = sum(1 for g in no_tri if g["result"] == "1/2-1/2")
    print("draws in the games without her: %d of %d (%.0f%%)" % (d, len(no_tri), 100 * d / max(1, len(no_tri))))


PRINTED = re.compile(r"(-?\d+\.\d+)/(\d+)\s+\d+\s*\}?\s*$")


def scale(args):
    engine, out = args[0], args[1]
    games = read_all(engine, args[2:])
    ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(out)) if r["cp"] is not None}
    rows = collections.defaultdict(list)          # engine -> (referee's score for it after its move, its printed score), in pawns
    for g in games:
        for i in range(g["first"], len(g["moves"])):
            m = PRINTED.search(g["coms"][i].replace("\n", " "))
            cp = ref.get((g["file"], i + 1))
            if not m or cp is None or abs(cp) > 1000:
                continue
            mover_white = g["white_first"] == (i % 2 == 0)
            rows[short(g["white"] if mover_white else g["black"])].append((-cp / 100, float(m.group(1))))
    print("An engine's printed score against the referee's score of the position after its move (pawns).")
    print("ratio = printed / referee, fitted through zero over the moves where the referee has it 0.30 to 2.00 ahead, or behind.")
    print("%-13s %6s | %-28s | %-28s" % ("engine", "moves", "ahead: moves, ratio, median", "behind: moves, ratio, median"))

    def side(v, sign):
        s = [(r, p) for r, p in v if 0.30 <= sign * r <= 2.00]
        if len(s) < 20:
            return "%4d   too few" % len(s), float("nan")
        k = sum(r * p for r, p in s) / sum(r * r for r, p in s)
        q = sorted(p / r for r, p in s)
        return "%4d   %4.2f   %4.2f" % (len(s), k, q[len(q) // 2]), k

    out_rows = []
    for e, v in rows.items():
        a, ka = side(v, 1)
        b, kb = side(v, -1)
        out_rows.append((ka if ka == ka else -1, e, len(v), a, b))
    for _, e, n, a, b in sorted(out_rows, reverse=True):
        print("%-13s %6d | %-28s | %-28s" % (e, n, a, b))


if __name__ == "__main__":
    modes = {"score": score, "report": report, "scale": scale}
    if len(sys.argv) < 5 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    modes[sys.argv[1]](sys.argv[2:])
