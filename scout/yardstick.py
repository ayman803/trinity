#!/usr/bin/env python3
"""Short-game matches for the faster-yardstick challenge (Scout, 20 December 2026).

Plan and scoring rules: scout/2026-12-20-2.md. A measuring tool only: it
changes nothing in the engine, the tests or the scripts.

    python3 scout/yardstick.py match <out.jsonl> <pairs> <seed> <A> <B> [book=<file>] [moves=1] [workers=4] [jitter=0.1]

    <A>, <B>   one side each, written  path:nodes[:Option=Value[,Option=Value...]]
               for example  bin/main:20000:Hash=2   or   bin/tune:20000:Hash=2,RFP_MARGIN=120
    pairs      openings to play; each is played twice, colours reversed
    seed       picks the openings (the same seed gives the same openings)
    book=      an EPD or FEN file of openings; default: Trinity's own held-out
               positions at moves 9 and 10 (tools/net/data/heldout-positions.txt)
    moves=1    also store every game's moves (to take positions from them)
    jitter=    (added 20 December, 2 pm) each pair's nodes are multiplied, for both
               sides alike, by a number drawn evenly between 1-jitter and 1+jitter.
               At a fixed number of nodes the engine always plays the same game from
               the same opening, so without this a run longer than the book (5,292
               openings) would only replay games it has already played. With it an
               opening that comes round again gives a new game. The margin is then
               worked out over openings, not over pairs.

    python3 scout/yardstick.py report <out.jsonl> [<out.jsonl> ...]

    python3 scout/yardstick.py speed <A> <B> <nodes> <positions> <rounds>
               the two builds' speeds on the same positions and nodes, taking turns
               (<A>, <B> as above; the nodes written there are ignored).
               <rounds> is a number, or  min-max@margin  (for example 12-60@0.003:
               at least 12 rounds, then on until the 95% margin of the ratio is
               0.003 or less, at most 60). Time is the processor time the kernel
               counts for each build. Two settings from the environment:
               YARD_SPEED_CORE=<n> puts both builds on that one processor core
               (what slows the core slows both alike; on this cloud machine the
               ratio wobbled 2% a round without it and 0.8% with it), and
               YARD_SPEED_BOOK=<file> takes the positions from that file.

One line per pair in out.jsonl; a run that is started again with the same
line continues where it stopped. Rules of the games are those of
scout/fixed-nodes-match.py (the full test's adjudication on the printed
scores, repetition, 50 moves, bare material). Each line also holds the
seconds each side spent searching and the nodes it was given, so the two
builds' speeds can be compared on the same games.
"""
import json, math, os, random, re, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
HELDOUT = os.path.join(HERE, "..", "tools", "net", "data", "heldout-positions.txt")


class Bd:
    def __init__(s, fen):
        p = fen.split()
        s.sq = {}
        for ri, row in enumerate(p[0].split("/")):
            f = 0
            for c in row:
                if c.isdigit():
                    f += int(c)
                else:
                    s.sq["abcdefgh"[f] + str(8 - ri)] = c
                    f += 1
        s.stm = p[1]
        s.cast = p[2].replace("-", "")
        s.ep = p[3]
        s.half = int(p[4])
        s.full = int(p[5])

    def key(s):
        return "".join(sorted(k + v for k, v in s.sq.items())) + s.stm + s.cast + s.ep

    def push(s, u):
        a, b, pr = u[:2], u[2:4], u[4:]
        p = s.sq.pop(a)
        cap = b in s.sq
        if p in "Pp" and a[0] != b[0] and not cap:
            s.sq.pop(b[0] + a[1])
            cap = True
        if p in "Kk" and abs(ord(a[0]) - ord(b[0])) == 2:
            if b[0] == "g":
                s.sq["f" + a[1]] = s.sq.pop("h" + a[1])
            else:
                s.sq["d" + a[1]] = s.sq.pop("a" + a[1])
        s.sq[b] = (pr.upper() if p == "P" else pr) if pr else p
        for k, sqs in (("K", ("e1", "h1")), ("Q", ("e1", "a1")), ("k", ("e8", "h8")), ("q", ("e8", "a8"))):
            if a in sqs or b in sqs:
                s.cast = s.cast.replace(k, "")
        s.ep = "-"
        if p in "Pp" and abs(int(a[1]) - int(b[1])) == 2:
            s.ep = a[0] + str((int(a[1]) + int(b[1])) // 2)
        s.half = 0 if (p in "Pp" or cap) else s.half + 1
        if s.stm == "b":
            s.full += 1
        s.stm = "b" if s.stm == "w" else "w"

    def insufficient(s):
        others = [v.lower() for v in s.sq.values() if v.lower() != "k"]
        return len(others) == 0 or (len(others) == 1 and others[0] in "nb")


def parse_side(text):
    parts = text.split(":")
    path, nodes = parts[0], int(parts[1])
    opts = {}
    if len(parts) > 2 and parts[2]:
        for kv in parts[2].split(","):
            k, v = kv.split("=")
            opts[k] = v
    if "Hash" not in opts:
        opts["Hash"] = "16"
    return path, nodes, opts


class Eng:
    def __init__(s, path, nodes, opts):
        s.nodes = nodes
        s.secs = 0.0
        s.searches = 0
        s.p = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        s.send("uci")
        for k, v in opts.items():
            s.send(f"setoption name {k} value {v}")
        s.send("isready")
        while s.p.stdout.readline().strip() != "readyok":
            pass

    def send(s, t):
        s.p.stdin.write(t + "\n")
        s.p.stdin.flush()

    def newgame(s):
        s.send("ucinewgame")
        s.send("isready")
        while s.p.stdout.readline().strip() != "readyok":
            pass

    def go(s, fen, moves):
        s.send("position fen " + fen + (" moves " + " ".join(moves) if moves else ""))
        t0 = time.perf_counter()
        s.send(f"go nodes {s.nodes}")
        score = None
        while True:
            l = s.p.stdout.readline()
            if not l:
                raise RuntimeError("engine died")
            if l.startswith("info") and " score " in l:
                t = l.split()
                k = t.index("score")
                score = int(t[k + 2]) if t[k + 1] == "cp" else (30000 if int(t[k + 2]) > 0 else -30000)
            elif l.startswith("bestmove"):
                s.secs += time.perf_counter() - t0
                s.searches += 1
                return l.split()[1], score

    def cpu(s):
        """Processor seconds this engine has used so far, all its threads (the kernel's own count), or None."""
        try:
            with open(f"/proc/{s.p.pid}/stat") as f:
                t = f.read().rsplit(")", 1)[1].split()
            return (int(t[11]) + int(t[12])) / os.sysconf("SC_CLK_TCK")
        except Exception:
            return None

    def quit(s):
        try:
            s.send("quit")
        except Exception:
            pass


def play(white, black, fen):
    """Result for White (1, 0.5 or 0), how the game ended, and its moves."""
    bd = Bd(fen)
    moves = []
    seen = {bd.key(): 1}
    hist = {"w": [], "b": []}
    eng = {"w": white, "b": black}
    for _ in range(600):
        side = bd.stm
        mv, sc = eng[side].go(fen, moves)
        if mv in ("0000", "(none)") or not re.match(r"^[a-h][1-8][a-h][1-8][qrbn]?$", mv):
            other = "b" if side == "w" else "w"
            last = hist[other][-1] if hist[other] else 0
            if last >= 29000:
                return (1.0 if other == "w" else 0.0), "mate", moves
            return 0.5, "stalemate", moves
        hist[side].append(sc if sc is not None else 0)
        bd.push(mv)
        moves.append(mv)
        k = bd.key()
        seen[k] = seen.get(k, 0) + 1
        if seen[k] >= 3:
            return 0.5, "repetition", moves
        if bd.half >= 100:
            return 0.5, "fifty", moves
        if bd.insufficient():
            return 0.5, "material", moves
        w, b = hist["w"], hist["b"]
        if len(w) >= 3 and len(b) >= 3:
            if all(x >= 600 for x in w[-3:]) and all(x <= -600 for x in b[-3:]):
                return 1.0, "resign", moves
            if all(x <= -600 for x in w[-3:]) and all(x >= 600 for x in b[-3:]):
                return 0.0, "resign", moves
        if bd.full >= 40 and len(w) >= 8 and len(b) >= 8:
            if all(abs(x) <= 10 for x in w[-8:]) and all(abs(x) <= 10 for x in b[-8:]):
                return 0.5, "draw-adj", moves
    return 0.5, "length", moves


def stats(rows):
    """A's score, Elo and 95% margin from the pairs."""
    n = len(rows)
    ps = [(r["a1"] + r["a2"]) / 2 for r in rows]
    mu = sum(ps) / n
    var = sum((x - mu) ** 2 for x in ps) / max(1, n - 1)
    se = math.sqrt(var / n)
    groups = {}
    for r, x in zip(rows, ps):
        groups.setdefault(r.get("o", r["i"]), []).append(x - mu)
    if 1 < len(groups) < n:
        # openings played more than once: the margin is taken over openings
        g = len(groups)
        se = math.sqrt(g / (g - 1) * sum(sum(v) ** 2 for v in groups.values())) / n
    penta = [sum(1 for r in rows if r["a1"] + r["a2"] == v) for v in (0, 0.5, 1, 1.5, 2)]
    games = [r["a1"] for r in rows] + [r["a2"] for r in rows]
    w = sum(1 for g in games if g == 1.0)
    l = sum(1 for g in games if g == 0.0)
    d = len(games) - w - l
    if 0 < mu < 1:
        elo = -400 * math.log10(1 / mu - 1)
        err = 1.96 * se * 400 / (math.log(10) * mu * (1 - mu))
    else:
        elo, err = float("nan"), float("nan")
    return dict(pairs=n, games=2 * n, w=w, l=l, d=d, mu=mu, elo=elo, err=err, penta=penta, sd_pair=math.sqrt(var))


def summary(rows):
    if not rows:
        return "no pairs yet"
    s = stats(rows)
    out = (f"pairs {s['pairs']} (games {s['games']}): A W{s['w']} L{s['l']} D{s['d']} ; {100 * s['mu']:.2f}% ; "
           f"Elo {s['elo']:+.2f} +/- {s['err']:.2f} ; pairs 0-2 {s['penta']} ; draws {100 * s['d'] / s['games']:.0f}%")
    ta = sum(r.get("ta", 0) for r in rows)
    tb = sum(r.get("tb", 0) for r in rows)
    if ta and tb:
        plies = sum(r.get("plies", 0) for r in rows)
        out += f" ; search seconds A {ta:.0f} B {tb:.0f} (A/B {ta / tb:.4f}) ; plies/game {plies / s['games']:.0f}"
    return out


def load_book(path):
    fens = []
    if path is None:
        with open(HELDOUT) as f:
            for line in f:
                fen = line.rsplit(";", 1)[0].strip()
                if int(fen.split()[5]) in (9, 10):
                    fens.append(fen)
        return fens
    with open(path) as f:
        for line in f:
            t = line.strip().split(";")[0].split()
            if len(t) < 4:
                continue
            if len(t) >= 6 and t[4].isdigit() and t[5].isdigit():
                fens.append(" ".join(t[:6]))
            else:
                fens.append(" ".join(t[:4]) + " 0 1")
    return fens


def read_rows(path):
    done = {}
    if os.path.exists(path):
        for l in open(path):
            try:
                r = json.loads(l)
                done[r["i"]] = r
            except Exception:
                pass
    return done


def match(argv):
    out, pairs, seed = argv[0], int(argv[1]), int(argv[2])
    A, B = parse_side(argv[3]), parse_side(argv[4])
    book, keep, nworkers, jitter = None, False, 4, 0.0
    for a in argv[5:]:
        if a.startswith("book="):
            book = a[5:]
        elif a == "moves=1":
            keep = True
        elif a.startswith("workers="):
            nworkers = int(a[8:])
        elif a.startswith("jitter="):
            jitter = float(a[7:])
    fens = load_book(book)
    random.Random(seed).shuffle(fens)
    done = read_rows(out)
    todo = [i for i in range(pairs) if i not in done]
    lock = threading.Lock()
    rows = list(done.values())
    print(f"A = {argv[3]} ; B = {argv[4]} ; {pairs} pairs planned, {len(done)} already done ; {len(fens)} openings", flush=True)

    def worker(idx):
        a, b = Eng(*A), Eng(*B)
        while True:
            with lock:
                if not todo:
                    break
                i = todo.pop(0)
            fen = fens[i % len(fens)]
            a.secs = b.secs = 0.0
            a.searches = b.searches = 0
            f = 1.0
            if jitter:
                f = 1 + jitter * (2 * random.Random(seed * 1000003 + i).random() - 1)
            a.nodes, b.nodes = max(1, round(A[1] * f)), max(1, round(B[1] * f))
            a.newgame(); b.newgame()
            r1, why1, m1 = play(a, b, fen)
            a.newgame(); b.newgame()
            r2, why2, m2 = play(b, a, fen)
            row = {"i": i, "a1": r1, "a2": 1 - r2, "why": [why1, why2], "plies": len(m1) + len(m2),
                   "ta": round(a.secs, 3), "tb": round(b.secs, 3), "na": a.searches, "nb": b.searches}
            if jitter or pairs > len(fens):
                row["o"] = i % len(fens)
                row["f"] = round(f, 5)
            if keep:
                row["fen"] = fen
                row["m1"] = " ".join(m1)
                row["m2"] = " ".join(m2)
            with lock:
                rows.append(row)
                with open(out, "a") as f:
                    f.write(json.dumps(row) + "\n")
                if len(rows) % 200 == 0:
                    print(summary(rows), flush=True)
        a.quit(); b.quit()

    ts = [threading.Thread(target=worker, args=(k,)) for k in range(nworkers)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("FINAL " + summary(rows), flush=True)
    why = {}
    for r in rows:
        for w in r["why"]:
            why[w] = why.get(w, 0) + 1
    print("endings:", why, flush=True)


def report(paths):
    for p in paths:
        rows = list(read_rows(p).values())
        print(os.path.basename(p) + ": " + summary(rows))


def speed(argv):
    """speed <A> <B> <nodes> <positions> <rounds>: seconds for the same nodes on the same positions, the two builds taking turns."""
    A, B = parse_side(argv[0] + ":0" if ":" not in argv[0] else argv[0]), parse_side(argv[1] + ":0" if ":" not in argv[1] else argv[1])
    nodes, npos = int(argv[2]), int(argv[3])
    target = None
    if "@" in argv[4]:
        span, target = argv[4].split("@")
        rmin, rounds = (int(x) for x in span.split("-"))
        target = float(target)
    else:
        rmin = rounds = int(argv[4])
    fens = load_book(os.environ.get("YARD_SPEED_BOOK"))
    random.Random(7).shuffle(fens)
    fens = fens[:npos]
    a, b = Eng(A[0], nodes, A[2]), Eng(B[0], nodes, B[2])
    core = os.environ.get("YARD_SPEED_CORE")
    if core:
        # both builds on one and the same processor core, taking turns: whatever slows that core slows both alike
        for e in (a, b):
            subprocess.run(["taskset", "-a", "-cp", core, str(e.p.pid)], stdout=subprocess.DEVNULL)
    ratios = []
    for r in range(rounds):
        ta = tb = 0.0
        ca, cb = a.cpu(), b.cpu()
        for k, fen in enumerate(fens):
            order = (a, b) if (k + r) % 2 == 0 else (b, a)
            for e in order:
                e.newgame()
                e.secs = 0.0
                e.go(fen, [])
                if e is a:
                    ta += e.secs
                else:
                    tb += e.secs
        if ca is not None and cb is not None and a.cpu() > ca and b.cpu() > cb:
            # processor time over the whole round (not disturbed by other jobs waiting for a core) in place of the clock
            ta, tb = a.cpu() - ca, b.cpu() - cb
        ratios.append(tb / ta)
        print(f"round {r + 1}: A {ta:.2f} s, B {tb:.2f} s for {npos} x {nodes} nodes ; A's speed / B's speed {tb / ta:.4f}", flush=True)
        if target is not None and len(ratios) >= max(rmin, 3):
            m = sum(ratios) / len(ratios)
            sd = math.sqrt(sum((x - m) ** 2 for x in ratios) / (len(ratios) - 1))
            if 1.96 * sd / math.sqrt(len(ratios)) <= target:
                break
    m = sum(ratios) / len(ratios)
    sd = math.sqrt(sum((x - m) ** 2 for x in ratios) / max(1, len(ratios) - 1))
    print(f"SPEED A/B {m:.4f} +/- {1.96 * sd / math.sqrt(len(ratios)):.4f} (95%, {len(ratios)} rounds)")
    a.quit(); b.quit()


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "speed":
        speed(sys.argv[2:])
    elif len(sys.argv) >= 7 and sys.argv[1] == "match":
        match(sys.argv[2:])
    elif len(sys.argv) >= 3 and sys.argv[1] == "report":
        report(sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(1)
