#!/usr/bin/env python3
"""Play-out test: from the same winning positions, does Trinity win less often than
engines of her strength? (Scout, 24 December 2026; the referee's proposal of 2:20 pm,
the advisor's note of 2:25 pm; rule and forecast in scout/2026-12-24-3.md.)

  positions  the first winning-size position (+1.00 or better by the referee engine,
             looked at every second move of the game) of every game in which Trinity
             reached one, won or not. Each source is given with a letter for its set.
             python3 scout/play-out.py positions <a Trinity build> <out.json> <set>=<gathered.json>=<names,...>=<list of game files> [...]
             (gathered.json: scout/win-chain.py gather; names: the tournaments in it to take)

  play       every converter plays the winning side of every position against the same
             defender, <games> times. A stopped run started again with the same line goes on.
             python3 scout/play-out.py play <positions.json> <out.jsonl> games=2 workers=3 \\
                 tc=40/300 hash=64 defender=<name>=<program> <name>=<program> [<name>=<program> ...]
             nodes=40000 instead of tc= plays at a fixed number of nodes; a converter written
             <name>=<program>@<nodes> has its own number. part=2/15 plays the second of 15
             equal shares of the positions (for 15 machines). minutes=300 starts no game later.

  report     each converter's share of games won, and Trinity minus the plain average of
             the others, with 95% ranges from resampling the positions (positions that come
             from one opening are drawn together).
             python3 scout/play-out.py report <positions.json> <out.jsonl> [<out2.jsonl> ...] her=<name> [sets=A,B] [resamples=2000]

  selftest   checks the move rules used here against a Trinity build's own move count.
             python3 scout/play-out.py selftest <a Trinity build>

The rules of a game: mate, stalemate, threefold repetition (counted from the start
position), 50 moves, bare kings or one lone minor piece, 200 moves a side at most (a draw).
One thing ends a game early, and it is judged by the DEFENDER alone, which is the same
program for every converter: its own score at -10.00 or worse (or a mate against it) five
moves running is a win. No draw is ever agreed. An illegal move, a crash or a lost clock is
written down as a fault, and the game is left out of the shares and counted.
A clock overrun of up to one second is forgiven, for every engine alike, and written down too
(late=<seconds>, 1 unless given; scout/2026-12-24-3.md, section 8).
A clock starts full at the position. A measuring tool only: it changes nothing in the
engine or the tests. The move rules and all else here were written for this file.
"""
import importlib.util, json, math, os, queue, random, subprocess, sys, threading, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
WIN = 100
CAP = 200
RESIGN, RESIGN_MOVES = -1000, 5
KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
DIAG = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
LINE = [(1, 0), (-1, 0), (0, 1), (0, -1)]


class Board:
    """Squares are 0 (a1) to 63 (h8); pieces are the letters of a FEN."""

    def __init__(s, fen):
        p = fen.split()
        s.b = [None] * 64
        for i, row in enumerate(p[0].split("/")):
            f = 0
            for c in row:
                if c.isdigit():
                    f += int(c)
                else:
                    s.b[(7 - i) * 8 + f] = c
                    f += 1
        s.white = p[1] == "w"
        s.castle = set(p[2].replace("-", ""))
        s.ep = None if p[3] == "-" else sq(p[3])
        s.half, s.full = int(p[4]), int(p[5])

    def mine(s, c, white):
        return c is not None and c.isupper() == white

    def attacked(s, t, by_white):
        f, r = t % 8, t // 8
        want = (lambda c: c.upper()) if by_white else (lambda c: c.lower())
        for df, dr in KNIGHT:
            if 0 <= f + df < 8 and 0 <= r + dr < 8 and s.b[(r + dr) * 8 + f + df] == want("n"):
                return True
        for df in (-1, 0, 1):
            for dr in (-1, 0, 1):
                if (df or dr) and 0 <= f + df < 8 and 0 <= r + dr < 8 and s.b[(r + dr) * 8 + f + df] == want("k"):
                    return True
        pr = r - 1 if by_white else r + 1
        for df in (-1, 1):
            if 0 <= f + df < 8 and 0 <= pr < 8 and s.b[pr * 8 + f + df] == want("p"):
                return True
        for dirs, kinds in ((DIAG, "bq"), (LINE, "rq")):
            for df, dr in dirs:
                x, y = f + df, r + dr
                while 0 <= x < 8 and 0 <= y < 8:
                    c = s.b[y * 8 + x]
                    if c is not None:
                        if c in (want(kinds[0]), want(kinds[1])):
                            return True
                        break
                    x, y = x + df, y + dr
        return False

    def in_check(s, white):
        return s.attacked(s.b.index("K" if white else "k"), not white)

    def pseudo(s):
        w = s.white
        for a in range(64):
            c = s.b[a]
            if not s.mine(c, w):
                continue
            f, r, k = a % 8, a // 8, c.lower()
            if k == "p":
                d = 1 if w else -1
                last = 7 if w else 0
                to = []
                if s.b[a + 8 * d] is None:
                    to.append(a + 8 * d)
                    if r == (1 if w else 6) and s.b[a + 16 * d] is None:
                        to.append(a + 16 * d)
                for df in (-1, 1):
                    if 0 <= f + df < 8:
                        t = a + 8 * d + df
                        if (s.b[t] is not None and not s.mine(s.b[t], w)) or t == s.ep:
                            to.append(t)
                for t in to:
                    if t // 8 == last:
                        for q in "qrbn":
                            yield a, t, q
                    else:
                        yield a, t, ""
                continue
            if k in "nk":
                steps = KNIGHT if k == "n" else DIAG + LINE
                for df, dr in steps:
                    if 0 <= f + df < 8 and 0 <= r + dr < 8:
                        t = (r + dr) * 8 + f + df
                        if not s.mine(s.b[t], w):
                            yield a, t, ""
                if k == "k":
                    home = 4 if w else 60
                    if a == home and not s.attacked(home, not w):
                        if ("K" if w else "k") in s.castle and s.b[home + 1] is None and s.b[home + 2] is None \
                                and s.b[home + 3] == ("R" if w else "r") and not s.attacked(home + 1, not w):
                            yield a, home + 2, ""
                        if ("Q" if w else "q") in s.castle and s.b[home - 1] is None and s.b[home - 2] is None \
                                and s.b[home - 3] is None and s.b[home - 4] == ("R" if w else "r") \
                                and not s.attacked(home - 1, not w):
                            yield a, home - 2, ""
                continue
            for df, dr in (DIAG if k == "b" else LINE if k == "r" else DIAG + LINE):
                x, y = f + df, r + dr
                while 0 <= x < 8 and 0 <= y < 8:
                    t = y * 8 + x
                    if s.mine(s.b[t], w):
                        break
                    yield a, t, ""
                    if s.b[t] is not None:
                        break
                    x, y = x + df, y + dr

    def move(s, a, t, q):
        """Plays the move; returns what is needed to take it back."""
        old = (s.b[:], s.white, set(s.castle), s.ep, s.half, s.full)
        c, w = s.b[a], s.white
        took = s.b[t] is not None
        s.b[a] = None
        if c in "Pp" and t == s.ep and not took:
            s.b[t - 8 if w else t + 8] = None
            took = True
        s.b[t] = (q.upper() if w else q) if q else c
        if c in "Kk" and abs(a - t) == 2:
            if t > a:
                s.b[a + 1], s.b[a + 3] = s.b[a + 3], None
            else:
                s.b[a - 1], s.b[a - 4] = s.b[a - 4], None
        for flag, squares in (("K", (4, 7)), ("Q", (4, 0)), ("k", (60, 63)), ("q", (60, 56))):
            if a in squares or t in squares:
                s.castle.discard(flag)
        s.ep = None
        if c in "Pp" and abs(a - t) == 16:
            # kept only if an enemy pawn stands beside it
            for n in (t - 1, t + 1):
                if n // 8 == t // 8 and 0 <= n < 64 and s.b[n] == ("p" if w else "P"):
                    s.ep = (a + t) // 2
        s.half = 0 if (c in "Pp" or took) else s.half + 1
        s.full += 0 if w else 1
        s.white = not w
        return old

    def back(s, old):
        s.b, s.white, s.castle, s.ep, s.half, s.full = old

    def legal(s):
        out, w = [], s.white
        for a, t, q in list(s.pseudo()):
            old = s.move(a, t, q)
            if not s.in_check(w):
                out.append(name(a) + name(t) + q)
            s.back(old)
        return out

    def push(s, u):
        s.move(sq(u[:2]), sq(u[2:4]), u[4:])

    def key(s):
        return ("".join(c or "." for c in s.b), s.white, "".join(sorted(s.castle)), s.ep)

    def fen(s):
        rows = []
        for r in range(7, -1, -1):
            row, n = "", 0
            for c in s.b[r * 8:r * 8 + 8]:
                if c is None:
                    n += 1
                else:
                    row += (str(n) if n else "") + c
                    n = 0
            rows.append(row + (str(n) if n else ""))
        return "%s %s %s %s %d %d" % ("/".join(rows), "w" if s.white else "b", "".join(x for x in "KQkq" if x in s.castle) or "-",
                                      name(s.ep) if s.ep is not None else "-", s.half, s.full)

    def bare(s):
        rest = [c.lower() for c in s.b if c and c not in "Kk"]
        return not rest or (len(rest) == 1 and rest[0] in "nb")


def sq(t):
    return ord(t[0]) - 97 + (int(t[1]) - 1) * 8


def name(i):
    return "abcdefgh"[i % 8] + str(i // 8 + 1)


def positions(args):
    spec = importlib.util.spec_from_file_location("ek", os.path.join(HERE, "edge-keeping.py"))
    ek = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ek)
    engine, out, rows, seen = args[0], args[1], [], {}
    for a in args[2:]:
        label, gathered, names, lst = a.split("=")
        names = names.split(",")
        want = {}
        for r in json.load(open(gathered)):
            side = 1 if r["white"].lower().startswith("trinity") else -1 if r["black"].lower().startswith("trinity") else 0
            if r["t"] in names and side:
                hit = next(((p, side * v) for p, v in r["line"] if side * v >= WIN), None)
                if hit:
                    want[r["file"]] = (r, side, hit)
        paths = [l.strip() for l in open(lst) if l.strip()]
        paths = [p for p in paths if os.path.basename(p) in want]
        games = {g["file"]: g for g in ek.read_games(engine, paths)}
        for f in sorted(want):
            r, side, (ply, cp) = want[f]
            g = games[f]
            bd, book = Board(g["fen"] or START), None
            for i, u in enumerate(g["moves"][:ply]):
                if i == g["first"]:
                    book = bd.fen()
                bd.push(u)
            book = book or bd.fen()
            fen = bd.fen()
            here = " ".join(fen.split()[:4])
            if here in seen:
                seen[here]["also"] += 1
                continue
            row = dict(id=len(rows), set=label, file=f, ply=ply, fen=fen, side="w" if side == 1 else "b", cp=cp, also=0,
                       opening=" ".join(book.split()[:4]), was=side * r["res"], men=sum(1 for c in bd.b if c))
            seen[here] = row
            rows.append(row)
    json.dump(rows, open(out, "w"), indent=0)
    for s in sorted({r["set"] for r in rows}):
        v = [r for r in rows if r["set"] == s]
        print("set %s: %d positions from %d openings (%d games had the same position); she then won %d, drew %d, lost %d; referee's score %.2f on average; men on the board %.1f" % (
            s, len(v), len({r["opening"] for r in v}), sum(r["also"] for r in v), sum(r["was"] == 1 for r in v), sum(r["was"] == 0 for r in v),
            sum(r["was"] == -1 for r in v), sum(r["cp"] for r in v) / 100.0 / len(v), sum(r["men"] for r in v) / len(v)))
    print("all: %d positions, %d openings" % (len(rows), len({r["opening"] for r in rows})))


class Fault(Exception):
    pass


class Engine:
    def __init__(s, label, spec, hash_mb):
        s.label = label
        s.path, _, n = spec.partition("@")
        s.nodes = int(n) if n else None
        s.p = subprocess.Popen([s.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1,
                               text=True, encoding="utf-8", errors="replace",
                               cwd=os.path.dirname(os.path.abspath(s.path)))
        # The text settings are fixed because Windows' own would differ: on
        # 25 December 2026 a letter in Hobbes's greeting that Windows' table
        # does not have stopped the reading thread, and all its 93 games
        # were "no answer" (found and fixed by the Session). The line ends
        # are plain for the same reason.
        s.p.stdin.reconfigure(newline="\n")
        s.q = queue.Queue()
        threading.Thread(target=s.read, daemon=True).start()
        s.send("uci")
        s.wait("uciok", 30)
        s.send("setoption name Hash value %d" % hash_mb)
        s.send("setoption name Threads value 1")
        s.ready()

    def read(s):
        for l in s.p.stdout:
            s.q.put((time.perf_counter(), l.strip()))
        s.q.put((time.perf_counter(), None))

    def send(s, t):
        try:
            s.p.stdin.write(t + "\n")
            s.p.stdin.flush()
        except OSError:
            raise Fault(s.label, "crash")

    def wait(s, word, secs):
        end = time.perf_counter() + secs
        info = None
        while True:
            try:
                at, l = s.q.get(timeout=max(0.01, end - time.perf_counter()))
            except queue.Empty:
                raise Fault(s.label, "no answer")
            if l is None:
                raise Fault(s.label, "crash")
            if l.startswith("info") and " score " in l:
                info = l.split()
            if l.split(" ")[0] == word:
                return at, l, info

    def ready(s):
        s.send("isready")
        s.wait("readyok", 60)

    def close(s):
        try:
            s.p.stdin.write("quit\n")
            s.p.stdin.flush()
            s.p.wait(timeout=5)
        except Exception:
            s.p.kill()


def game(conv, dfn, pos, tc, nodes, late, allow):
    """One game; returns (result for the converter 1/0.5/0, why, plies, the converter's and the defender's last scores).
    late: filled with every overrun of up to `allow` seconds that was forgiven, {engine: [seconds, ...]}."""
    bd = Board(pos["fen"])
    conv_white = pos["side"] == "w"
    who = {conv_white: conv, (not conv_white): dfn}
    clock = {True: tc[1], False: tc[1]} if tc else None
    togo = {True: tc[0], False: tc[0]} if tc else None
    moves, seen, bad = [], {bd.key(): 1}, 0
    for e in (conv, dfn):
        e.send("ucinewgame")
        e.ready()
    while True:
        w = bd.white
        legal = bd.legal()
        if not legal:
            if not bd.in_check(w):
                return 0.5, "stalemate", len(moves)
            return (0.0 if w == conv_white else 1.0), "mate", len(moves)
        if seen[bd.key()] >= 3:
            return 0.5, "repetition", len(moves)
        if bd.half >= 100:
            return 0.5, "fifty", len(moves)
        if bd.bare():
            return 0.5, "material", len(moves)
        if len(moves) >= 2 * CAP:
            return 0.5, "length", len(moves)
        e = who[w]
        e.send("position fen " + pos["fen"] + (" moves " + " ".join(moves) if moves else ""))
        t0 = time.perf_counter()
        if tc:
            ms = {c: max(1, int(clock[c] * 1000)) for c in clock}
            e.send("go wtime %d btime %d winc %d binc %d%s" % (ms[True], ms[False], tc[2] * 1000, tc[2] * 1000, " movestogo %d" % togo[w] if tc[0] else ""))
            at, l, info = e.wait("bestmove", clock[w] + 10)
            clock[w] -= at - t0
            if clock[w] < -allow:
                raise Fault(e.label, "lost on time")
            if clock[w] < 0:
                # Forgiven, the same for every engine: a shared machine can
                # hold a program up for a moment (scout/2026-12-24-3.md, 8).
                late.setdefault(e.label, []).append(round(-clock[w], 3))
                clock[w] = 0.0
            clock[w] += tc[2]
            if tc[0]:
                togo[w] -= 1
                if togo[w] == 0:
                    togo[w] = tc[0]
                    clock[w] += tc[1]
        else:
            e.send("go nodes %d" % (e.nodes or nodes))
            at, l, info = e.wait("bestmove", 600)
        u = l.split()[1]
        if u not in legal:
            raise Fault(e.label, "illegal move")
        if e is dfn and info:
            k = info.index("score")
            v = int(info[k + 2])
            v = v if info[k + 1] == "cp" else (30000 if v > 0 else -30000)
            bad = bad + 1 if v <= RESIGN else 0
        bd.push(u)
        moves.append(u)
        seen[bd.key()] = seen.get(bd.key(), 0) + 1
        if bad >= RESIGN_MOVES:
            return 1.0, "given up", len(moves)


def parse_tc(t):
    n, _, rest = t.rpartition("/")
    base, _, inc = rest.partition("+")
    return (int(n) if n else 0, float(base), float(inc or 0))


def play(args):
    pos, out = json.load(open(args[0])), args[1]
    opt = dict(games="1", workers="3", hash="64", tc="", nodes="", part="1/1", minutes="0", sets="", redo="", late="1")
    conv, dfn = [], None
    for a in args[2:]:
        k, v = a.split("=", 1)
        if k == "defender":
            dfn = v.split("=", 1)
        elif k in opt:
            opt[k] = v
        else:
            conv.append((k, v))
    if not dfn or not conv or bool(opt["tc"]) == bool(opt["nodes"]):
        sys.exit("need defender=, at least one converter, and either tc= or nodes=")
    for label, spec in conv + [tuple(dfn)]:
        if not os.path.isfile(spec.partition("@")[0]):
            sys.exit("no program at %s (%s)" % (spec, label))
    tc = parse_tc(opt["tc"]) if opt["tc"] else None
    nodes = int(opt["nodes"] or 0)
    k, n = map(int, opt["part"].split("/"))
    if opt["sets"]:
        pos = [p for p in pos if p["set"] in opt["sets"].split(",")]
    pos = pos[k - 1::n]
    done = set()
    if os.path.exists(out) and opt["redo"]:
        # redo=<name>: that engine's "no answer" faults of an earlier piece
        # were the tool's own; their games are played again.
        rows = [l for l in open(out) if l.strip()]
        # redo=late: the games lost on time before one second of delay was
        # forgiven are played again under that rule (referee, 25 December).
        def again(r):
            if opt["redo"] == "late":
                return r.get("why") == "lost on time"
            return r.get("why") == "no answer" and r.get("by") == opt["redo"]
        keep = [l for l in rows if not again(json.loads(l))]
        open(out, "w").writelines(keep)
        print("%d games of the earlier piece are played again (%s, no answer)" % (len(rows) - len(keep), opt["redo"]), flush=True)
    if os.path.exists(out):
        done = {(r["id"], r["c"], r["g"]) for r in map(json.loads, open(out))}
    todo = [(p, c, g) for g in range(int(opt["games"])) for p in pos for c, _ in conv if (p["id"], c, g) not in done]
    print("%d positions, %d converters, %d games to play (%d done)" % (len(pos), len(conv), len(todo), len(done)), flush=True)
    end = time.time() + 60 * float(opt["minutes"]) if float(opt["minutes"]) else None
    lock, count, t0 = threading.Lock(), [0], time.time()
    path = dict(conv)

    def worker():
        eng = {}

        def get(key, label, spec):
            if key not in eng:
                eng[key] = Engine(label, spec, int(opt["hash"]))
            return eng[key]
        while True:
            with lock:
                if not todo or (end and time.time() > end):
                    break
                p, c, g = todo.pop(0)
            row = dict(id=p["id"], c=c, g=g)
            began, late = time.time(), {}
            try:
                r, why, plies = game(get("c:" + c, c, path[c]), get("d", dfn[0], dfn[1]), p, tc, nodes, late, float(opt["late"]))
                row.update(r=r, why=why, plies=plies)
            except Fault as f:
                row.update(r=None, why=f.args[1], by=f.args[0])
                for e in eng.values():
                    e.close()
                eng = {}
            row["s"] = round(time.time() - began, 1)
            if late:
                row["late"] = late
            with lock:
                with open(out, "a") as fh:
                    fh.write(json.dumps(row) + "\n")
                count[0] += 1
                if count[0] % 50 == 0:
                    print("%d games, %.0f minutes" % (count[0], (time.time() - t0) / 60), flush=True)
        for e in eng.values():
            e.close()

    ts = [threading.Thread(target=worker) for _ in range(int(opt["workers"]))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    print("PLAYED %d games in %.0f minutes, %d left" % (count[0], (time.time() - t0) / 60, len(todo)), flush=True)


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))]


def report(args):
    pos = {p["id"]: p for p in json.load(open(args[0]))}
    files = [a for a in args[1:] if "=" not in a]
    opt = dict(a.split("=", 1) for a in args[1:] if "=" in a)
    her, nboot = opt["her"], int(opt.get("resamples", 2000))
    sets = opt["sets"].split(",") if "sets" in opt else None
    one = {}
    for f in files:
        for r in map(json.loads, open(f)):
            if not sets or pos[r["id"]]["set"] in sets:
                one.setdefault((r["id"], r["c"], r["g"]), r)          # a game written twice counts once
    rows = list(one.values())
    names = sorted({r["c"] for r in rows}, key=lambda c: (c != her, c))
    faults = [r for r in rows if r["r"] is None]
    won, drawn = {}, {}
    for r in rows:
        if r["r"] is not None:
            won.setdefault(r["id"], {}).setdefault(r["c"], []).append(r["r"] == 1)
            drawn.setdefault(r["id"], {}).setdefault(r["c"], []).append(r["r"] == 0.5)
    full = [i for i in won if all(c in won[i] for c in names)]      # only positions every converter played
    print("%d games; %d positions played by all of: %s" % (len(rows), len(full), ", ".join(names)))
    print("faults (left out): %s" % (", ".join("%s by %s in %s's game" % (f["why"], f["by"], f["c"]) for f in faults[:12]) or "none"))
    over = {}
    for r in rows:
        for e, v in r.get("late", {}).items():
            over.setdefault(e, []).append(v)
    print("late by up to the allowed second, forgiven: %s" % (", ".join("%s in %d games (longest %.2f s)" % (e, len(v), max(map(max, v))) for e, v in sorted(over.items())) or "none"))
    m = lambda v: sum(v) / float(len(v))
    share = {i: {c: m(won[i][c]) for c in names} for i in full}
    groups = {}
    for i in full:
        groups.setdefault(pos[i]["opening"], []).append(i)
    keys, rng = sorted(groups), random.Random(7)
    boots = []
    for _ in range(nboot):
        ids = [i for _ in keys for i in groups[rng.choice(keys)]]
        boots.append({c: m([share[i][c] for i in ids]) for c in names})
    base = {c: m([share[i][c] for i in full]) for c in names}
    print("%-12s %7s %7s %7s %7s  %-16s %6s" % ("converter", "games", "won", "drawn", "lost", "95% range (won)", "plies"))
    for c in names:
        n = sum(len(won[i][c]) for i in full)
        w, d = sum(sum(won[i][c]) for i in full), sum(sum(drawn[i][c]) for i in full)
        pl = [r["plies"] for r in rows if r["c"] == c and r["r"] is not None]
        print("%-12s %7d %6.1f%% %6.1f%% %6.1f%%  %5.1f%% to %5.1f%% %6.0f" % (
            c, n, 100 * base[c], 100.0 * d / n, 100.0 * (n - w - d) / n, 100 * pct([b[c] for b in boots], .025), 100 * pct([b[c] for b in boots], .975), m(pl)))
    others = [c for c in names if c != her]

    def line(label, f):
        v = [f(b) for b in boots]
        print("%-40s %+5.1f points (95%%: %+.1f to %+.1f; margin %.1f)" % (label, 100 * f(base), 100 * pct(v, .025), 100 * pct(v, .975), 50 * (pct(v, .975) - pct(v, .025))))
    for c in others:
        line("%s minus %s" % (her, c), lambda b, c=c: b[her] - b[c])
    if len(others) > 1:
        line("%s minus the average of the others" % her, lambda b: b[her] - m([b[c] for c in others]))
    ends = {}
    for r in rows:
        ends[r["why"]] = ends.get(r["why"], 0) + 1
    print("how the games ended: " + ", ".join("%s %d" % kv for kv in sorted(ends.items(), key=lambda kv: -kv[1])))
    print("seconds a game: %.0f on average" % m([r["s"] for r in rows]))


def selftest(args):
    """Counts of legal move sequences here against the engine's own count (its 'go perft' or 'perft' command)."""
    fens = [START, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8"]

    def count(bd, d):
        v = bd.legal()
        if d == 1:
            return len(v)
        n = 0
        for u in v:
            old = bd.move(sq(u[:2]), sq(u[2:4]), u[4:])
            n += count(bd, d - 1)
            bd.back(old)
        return n
    wrong = 0
    for f in fens:
        mine = count(Board(f), 3)
        o = subprocess.run([args[0]], input="position fen %s\ngo perft 3\nquit\n" % f, capture_output=True, text=True, timeout=60).stdout
        nums = [int(t) for l in o.splitlines() for t in l.replace(":", " ").split() if t.isdigit()]
        ok = mine in nums
        wrong += not ok
        print("%-75s %8d %s" % (f, mine, "same" if ok else "NOT FOUND in the engine's answer: %s" % o.strip()[-200:]))
    print("selftest: %d positions, %d wrong" % (len(fens), wrong))
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    cmd = dict(positions=positions, play=play, report=report, selftest=selftest)
    if len(sys.argv) < 3 or sys.argv[1] not in cmd:
        print(__doc__)
        sys.exit(1)
    cmd[sys.argv[1]](sys.argv[2:])
