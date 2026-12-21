#!/usr/bin/env python3
"""Same positions, two builds, a referee judges (method B of the
faster-yardstick challenge; Scout, 20 December 2026; plan in
scout/2026-12-20-2.md). A measuring tool only.

  positions <out.jsonl> <max> <seed> <match.jsonl> [...]
      Take positions from games stored by `yardstick.py match ... moves=1`.
  traj <positions.jsonl> <out.jsonl> <engine> <nodes> [Hash=16] [workers=4]
      One search of <nodes> per position with a cleared hash table; stores,
      for each finished depth, the nodes used so far and the move it would
      play: so the build's move at ANY smaller budget is known from one run.
  referee <positions.jsonl> <cache.jsonl> <stockfish> <nodes> <floor> <traj.jsonl> [...]
      Referee scores for every move a build would play at <floor> nodes or
      more. One open look (3 best moves), then, if a build's move is not
      among them, a second look at exactly those moves with the referee's
      best as the anchor. Results are added to the cache; never recomputed.
  (the readings are computed by yardstick_read.py)

Resumable: every command continues from its own output file.
"""
import json, os, random, subprocess, sys, threading, time


def read_jsonl(path, key="id"):
    d = {}
    if os.path.exists(path):
        for l in open(path):
            try:
                r = json.loads(l)
                d[r[key]] = r
            except Exception:
                pass
    return d


def positions(argv):
    out, mx, seed = argv[0], int(argv[1]), int(argv[2])
    pos = []
    for gi, path in enumerate(argv[3:]):
        for l in open(path):
            r = json.loads(l)
            if "m1" not in r:
                continue
            for g, (mv, wres) in enumerate(((r["m1"], r["a1"]), (r["m2"], 1 - r["a2"]))):
                moves = mv.split()
                stm_white = r["fen"].split()[1] == "w"
                for j in range(len(moves)):
                    white_to_move = stm_white if j % 2 == 0 else not stm_white
                    res = wres if white_to_move else 1 - wres
                    pos.append({"id": f"{gi}.{r['i']}.{g}.{j}", "game": f"{gi}.{r['i']}.{g}", "fen": r["fen"],
                                "moves": moves[:j], "played": moves[j], "res": res, "ply": j, "len": len(moves)})
    random.Random(seed).shuffle(pos)
    pos = pos[:mx]
    with open(out, "w") as f:
        for p in pos:
            f.write(json.dumps(p) + "\n")
    print(f"{len(pos)} positions from {len(set(p['game'] for p in pos))} games -> {out}")


class Uci:
    def __init__(s, path, opts):
        s.p = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        s.send("uci")
        for k, v in opts.items():
            s.send(f"setoption name {k} value {v}")
        s.ready()

    def send(s, t):
        s.p.stdin.write(t + "\n")
        s.p.stdin.flush()

    def ready(s):
        s.send("isready")
        while s.p.stdout.readline().strip() != "readyok":
            pass

    def quit(s):
        try:
            s.send("quit")
        except Exception:
            pass


def score_of(t):
    k = t.index("score")
    if t[k + 1] == "cp":
        return int(t[k + 2])
    return 3000 if int(t[k + 2]) > 0 else -3000


def traj(argv):
    ppath, out, engine, nodes = argv[0], argv[1], argv[2], int(argv[3])
    opts, nworkers = {"Hash": "16"}, 4
    for a in argv[4:]:
        if a.startswith("workers="):
            nworkers = int(a[8:])
        else:
            k, v = a.split("=")
            opts[k] = v
    pos = list(read_jsonl(ppath).values())
    done = read_jsonl(out)
    todo = [p for p in pos if p["id"] not in done]
    lock = threading.Lock()
    print(f"{engine} {nodes} nodes {opts}: {len(pos)} positions, {len(done)} done", flush=True)
    count = [len(done)]

    def worker():
        e = Uci(engine, opts)
        while True:
            with lock:
                if not todo:
                    break
                p = todo.pop()
            e.send("ucinewgame")
            e.ready()
            e.send("position fen " + p["fen"] + (" moves " + " ".join(p["moves"]) if p["moves"] else ""))
            t0 = time.perf_counter()
            e.send(f"go nodes {nodes}")
            tr = []
            best = None
            while True:
                l = e.p.stdout.readline()
                if not l:
                    raise RuntimeError("engine died")
                if l.startswith("info") and " pv " in l and " score " in l:
                    t = l.split()
                    tr.append([int(t[t.index("nodes") + 1]), t[t.index("pv") + 1], score_of(t), int(t[t.index("depth") + 1])])
                elif l.startswith("bestmove"):
                    best = l.split()[1]
                    break
            row = {"id": p["id"], "t": tr, "best": best, "secs": round(time.perf_counter() - t0, 4)}
            with lock:
                with open(out, "a") as f:
                    f.write(json.dumps(row) + "\n")
                count[0] += 1
                if count[0] % 2000 == 0:
                    print(f"{count[0]} done", flush=True)
        e.quit()

    ts = [threading.Thread(target=worker) for _ in range(nworkers)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("TRAJDONE", flush=True)


def move_at(tr, n):
    """The move a build would play if stopped at n nodes: last finished depth."""
    m = None
    for nodes, mv, sc, d in tr:
        if nodes <= n:
            m = mv
        else:
            break
    return m


def ref_look(e, p, nodes, multipv, searchmoves=None):
    e.send(f"setoption name MultiPV value {multipv}")
    e.send("position fen " + p["fen"] + (" moves " + " ".join(p["moves"]) if p["moves"] else ""))
    e.send(f"go nodes {nodes}" + (" searchmoves " + " ".join(searchmoves) if searchmoves else ""))
    by_depth = {}
    while True:
        l = e.p.stdout.readline()
        if not l:
            raise RuntimeError("referee died")
        if l.startswith("info") and " multipv " in l and " pv " in l and "bound" not in l:
            t = l.split()
            idx = int(t[t.index("multipv") + 1])
            by_depth.setdefault(int(t[t.index("depth") + 1]), {})[idx] = (t[t.index("pv") + 1], score_of(t))
        elif l.startswith("bestmove"):
            break
    if not by_depth:
        return {}, 0
    # The deepest depth the referee finished for every line asked. (Until 20 December, 9:12 pm, this kept
    # only the lines of the very last depth, which the node limit usually cuts short: moves were lost.)
    most = max(len(v) for v in by_depth.values())
    top = max(d for d, v in by_depth.items() if len(v) == most)
    return {mv: sc for mv, sc in by_depth[top].values()}, top


def referee(argv):
    ppath, cache, sf, nodes, floor = argv[0], argv[1], argv[2], int(argv[3]), int(argv[4])
    pos = read_jsonl(ppath)
    need = {pid: set() for pid in pos}
    for tp in argv[5:]:
        for pid, r in read_jsonl(tp).items():
            if pid in need:
                for n, mv, sc, d in r["t"]:
                    if n >= floor:
                        need[pid].add(mv)
                m0 = move_at(r["t"], floor)
                if m0:
                    need[pid].add(m0)
    have = read_jsonl(cache)
    todo = [pid for pid in pos if pid not in have or (need[pid] - set(have[pid]["v"]))]
    lock = threading.Lock()
    print(f"referee {nodes} nodes: {len(pos)} positions, {len(todo)} need a look", flush=True)
    count = [0]

    def worker():
        e = Uci(sf, {"Threads": "1", "Hash": "64"})
        while True:
            with lock:
                if not todo:
                    break
                pid = todo.pop()
            p = pos[pid]
            row = have.get(pid)
            e.send("ucinewgame")
            e.ready()
            if row is None:
                v, d = ref_look(e, p, nodes, 3)
                if not v:
                    row = {"id": pid, "v": {}, "best": None, "n": 0}
                else:
                    best = max(v, key=lambda m: v[m])
                    row = {"id": pid, "v": v, "best": best, "n": len(v), "d": d}
            missing = sorted(need[pid] - set(row["v"]))
            if missing and row["best"]:
                sm = [row["best"]] + missing
                v2, d2 = ref_look(e, p, nodes * len(sm) // 2, len(sm), sm)
                if row["best"] in v2:
                    for m in missing:
                        if m in v2:
                            row["v"][m] = row["v"][row["best"]] + (v2[m] - v2[row["best"]])
            with lock:
                have[pid] = row
                with open(cache, "a") as f:
                    f.write(json.dumps(row) + "\n")
                count[0] += 1
                if count[0] % 1000 == 0:
                    print(f"{count[0]} looked at", flush=True)
        e.quit()

    ts = [threading.Thread(target=worker) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    print("REFDONE", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "positions":
        positions(sys.argv[2:])
    elif cmd == "traj":
        traj(sys.argv[2:])
    elif cmd == "referee":
        referee(sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(1)
