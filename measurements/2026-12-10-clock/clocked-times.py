import io, re, sys, statistics, collections
import chess, chess.pgn
T = re.compile(r"(\d+\.\d+)s, tl=(\d+\.\d+)s")
path, cand = sys.argv[1], sys.argv[2]
bands = [("own moves 1-10", 1, 10), ("11-20", 11, 20), ("21-30", 21, 30), ("31-40", 31, 40), ("41-50", 41, 50), ("51-60", 51, 60), ("61-80", 61, 80), ("81 on", 81, 999)]
phases = [("26 pieces or more", 26, 32), ("14 to 25", 14, 25), ("13 or fewer", 2, 13)]
t_band = {True: collections.defaultdict(list), False: collections.defaultdict(list)}
t_phase = {True: collections.defaultdict(list), False: collections.defaultdict(list)}
low = {True: [], False: []}
res = collections.Counter(); games = 0; timeouts = 0
h = io.StringIO(open(path).read())
while True:
    g = chess.pgn.read_game(h)
    if g is None: break
    games += 1
    if "time" in g.headers.get("Termination", "").lower(): timeouts += 1
    cw = g.headers["White"] == cand
    r = g.headers["Result"]
    res[("win" if (r == "1-0") == cw else "loss") if r in ("1-0", "0-1") else "draw"] += 1
    b = g.board(); own = {True: 0, False: 0}; lowest = {True: 99.0, False: 99.0}
    for node in g.mainline():
        m = T.search(node.comment or "")
        mine = (b.turn == chess.WHITE) == cw
        own[mine] += 1
        if m:
            t, tl = float(m.group(1)), float(m.group(2))
            n = own[mine]; pc = chess.popcount(b.occupied)
            for name, lo, hi in bands:
                if lo <= n <= hi: t_band[mine][name].append(t)
            for name, lo, hi in phases:
                if lo <= pc <= hi: t_phase[mine][name].append(t)
            lowest[mine] = min(lowest[mine], tl + t)   # clock at the start of the move
        b.push(node.move)
    for k in (True, False): low[k].append(lowest[k])
print("%d games; %s for %s: %s; games ended on time: %d" % (games, cand, "result", dict(res), timeouts))
print("%-18s %9s %9s %7s   (ms a move; n of the candidate's moves)" % ("", cand, "main", "ratio"))
for name, _, _ in bands + phases:
    src = t_band if name in [x[0] for x in bands] else t_phase
    a, c = src[True][name], src[False][name]
    if len(a) >= 10 and len(c) >= 10:
        print("%-18s %9.0f %9.0f %7.2f   (%d)" % (name, 1000 * statistics.mean(a), 1000 * statistics.mean(c), statistics.mean(a) / statistics.mean(c), len(a)))
print("lowest clock at the start of a move, s: %s %.2f (middle of the games %.2f); main %.2f (middle %.2f)" % (cand, min(low[True]), statistics.median(low[True]), min(low[False]), statistics.median(low[False])))
