#!/usr/bin/env python3
"""How many nodes does main need to reach the depth it reached in its slow games on the PC?
(Scout, 15 December 2026; for the Visiting Referee's question on the wide-network check)

Takes her own moves from the newest slow-clock games (depth and seconds are in the move comments),
sets up the same position and lets a build of main search to the same depth, counting nodes.
The count does not depend on the machine. It is a lower bound for the nodes of that move on the PC:
the move ended somewhere inside the next, unfinished depth.

  python3 nodes_at_depth.py <a build of main> <calibration-slow-games.pgn> <earliest Source date, e.g. 2026-12-08> <positions> <out.jsonl>
"""
import importlib.util, json, os, random, re, subprocess, sys, threading
spec = importlib.util.spec_from_file_location("sg", "/home/user/trinity/scout/slow-games.py")
sg = importlib.util.module_from_spec(spec); spec.loader.exec_module(sg)
tp = sg.tp
engine, pgn, since, want, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
text = open(pgn, encoding="utf-8", errors="replace").read()
helper = tp.Engine(engine); helper.send("uci"); helper.ready()
cands = []
for chunk in re.split(r"\n\n(?=\[Event )", text.strip()):
    head, _, body = chunk.partition("\n\n")
    tags = dict(re.findall(r'\[(\w+) "([^"]*)"\]', head))
    src = tags.get("Source", "")
    if src[:10] < since:
        continue
    tri_white = tags.get("White", "").lower().startswith("trinity")
    bd, moves = tp.Board(), []
    try:
        for tok in re.findall(r"\{[^}]*\}|[^\s{}]+", body):
            if tok.startswith("{"):
                m = re.match(r"\{\s*([+-]?\d+\.\d+)/(\d+)\s+([\d.]+)s", tok)
                if m and moves and ((len(moves) % 2 == 1) == tri_white):
                    cands.append(dict(src=src, ply=len(moves) - 1, before=moves[:-1], depth=int(m.group(2)), secs=float(m.group(3)), score=float(m.group(1))))
                continue
            tok = re.sub(r"^\d+\.+", "", tok)
            if not tok or tok in ("1-0", "0-1", "1/2-1/2", "*"):
                continue
            u = tp.to_uci(tok, bd, helper.legal(moves)); bd.push(u); moves.append(u)
    except Exception as ex:
        print("left out a game of %s: %s" % (src, ex), file=sys.stderr)
helper.send("quit")
random.Random(15).shuffle(cands)
todo = [c for c in cands if c["depth"] <= 45 and abs(c["score"]) < 3.0][:want]
print("%d of her moves in games since %s; %d taken" % (len(cands), since, len(todo)), flush=True)
lock = threading.Lock()
def worker():
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    p.stdin.write("uci\nsetoption name Hash value 256\nisready\n"); p.stdin.flush()
    while p.stdout.readline().strip() != "readyok": pass
    while True:
        with lock:
            if not todo: break
            c = todo.pop()
        p.stdin.write("ucinewgame\nposition startpos moves %s\ngo depth %d\n" % (" ".join(c["before"]), c["depth"])); p.stdin.flush()
        nodes = None
        while True:
            l = p.stdout.readline()
            if l.startswith("info") and " nodes " in l:
                t = l.split(); nodes = int(t[t.index("nodes") + 1])
            elif l.startswith("bestmove"): break
        with lock:
            open(out, "a").write(json.dumps(dict(src=c["src"], ply=c["ply"], depth=c["depth"], secs=c["secs"], nodes=nodes)) + "\n")
    p.stdin.write("quit\n"); p.stdin.flush()
ts = [threading.Thread(target=worker) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
print("done", flush=True)
