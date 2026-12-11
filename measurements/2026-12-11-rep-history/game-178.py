import io, subprocess, sys, chess, chess.pgn
g = chess.pgn.read_game(open("/home/user/trinity/games/ccrl/16065-178-clevergirl-vs-trinity.pgn"))
b = g.board(); moves = []; cases = []
want = {(22, "Bc6"), (23, "Bb7"), (46, "Rd5"), (47, "Rg5"), (50, "Rg5"), (51, "Rg6")}
start = "startpos" if g.headers.get("FEN") is None else "fen " + g.headers["FEN"]
for node in g.mainline():
    san = b.san(node.move)
    if b.turn == chess.BLACK and (b.fullmove_number, san) in want:
        cases.append((b.fullmove_number, san, list(moves), node.move.uci()))
    moves.append(node.move.uci()); b.push(node.move)
for engine in sys.argv[2:]:
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def send(x): p.stdin.write(x + "\n"); p.stdin.flush()
    send("uci")
    while "uciok" not in p.stdout.readline(): pass
    send("setoption name Hash value 256"); send("setoption name RawScore value true"); send("isready")
    while "readyok" not in p.stdout.readline(): pass
    for mv, san, hist, played in cases:
        send("ucinewgame"); send("position %s moves %s" % (start, " ".join(hist))); send("go nodes %s" % sys.argv[1])
        last = ""
        while True:
            l = p.stdout.readline()
            if l.startswith("bestmove"): best = l.split()[1]; break
            if " pv " in l: last = l
        w = last.split(); pv = w[w.index("pv") + 1:]
        print("%-12s %d...%-4s plays %-5s%s score %s %s depth %s, line of %d move(s)" % (engine.split("/")[-1], mv, san, best, " (the game's move)" if best == played else "", w[w.index("score") + 1], w[w.index("score") + 2], w[w.index("depth") + 1], len(pv)))
    send("quit"); p.wait()
