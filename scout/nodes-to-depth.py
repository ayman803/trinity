#!/usr/bin/env python3
"""How many positions does a trial version need to reach a fixed depth, against a base?
(Scout, 25 December 2026; written by Opus 5.6.)

    python3 scout/nodes-to-depth.py <depth> <positions> <base> <version> [<version> ...] [every=N] [hash=64]

Each version searches the same held-out positions to the same depth, every one from an
empty memory. Printed for each version: the geometric mean of (its nodes / the base's
nodes), with a 95% range from resampling the positions, the median, and how often it
chose the base's move. A screen, not a verdict: a change that only orders moves better
needs fewer nodes for the same depth, but a change that cuts more needs fewer too and may
play worse. Only for changes to the ORDER of moves is a lower number a good sign.
"""
import math, os, random, subprocess, sys, threading

HERE = os.path.dirname(os.path.abspath(__file__))
BOOK = os.path.join(HERE, "..", "tools", "net", "data", "heldout-positions.txt")


def run(engine, fens, depth, mb):
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def say(s):
        p.stdin.write(s + "\n")
        p.stdin.flush()

    def until(word):
        last = ""
        while True:
            line = p.stdout.readline()
            if not line:
                raise SystemExit(f"{engine} stopped")
            if line.startswith(word):
                return line, last
            if " nodes " in line:
                last = line
    say("uci"); until("uciok")
    say(f"setoption name Hash value {mb}")
    out = []
    for f in fens:
        say("ucinewgame"); say("isready"); until("readyok")
        say("position fen " + f); say(f"go depth {depth}")
        best, last = until("bestmove")
        w = last.split()
        out.append((int(w[w.index("nodes") + 1]), best.split()[1]))
    say("quit")
    return out


def main():
    opt = dict(a.split("=") for a in sys.argv[1:] if "=" in a and "/" not in a)
    arg = [a for a in sys.argv[1:] if not ("=" in a and "/" not in a)]
    depth, n, engines = int(arg[0]), int(arg[1]), arg[2:]
    fens = [l.split(";")[0].strip() for l in open(BOOK) if "/" in l]
    step = int(opt.get("every", max(1, len(fens) // n)))
    fens = fens[::step][:n]
    res, todo = {}, list(engines)
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not todo:
                    return
                e = todo.pop(0)
            res[e] = run(e, fens, depth, int(opt.get("hash", 64)))
    ts = [threading.Thread(target=work) for _ in range(int(opt.get("workers", 4)))]
    [t.start() for t in ts]; [t.join() for t in ts]
    base = res[engines[0]]
    rng = random.Random(1)
    print(f"depth {depth}, {len(fens)} positions, base {os.path.basename(engines[0])}: {sum(a for a, _ in base)} nodes")
    for e in engines[1:]:
        v = [math.log(a / b) for (a, _), (b, _) in zip(res[e], base) if a and b]
        m = sorted(sum(rng.choices(v, k=len(v))) / len(v) for _ in range(2000))
        same = sum(x[1] == y[1] for x, y in zip(res[e], base)) / len(base)
        pc = lambda x: f"{100 * (math.exp(x) - 1):+.1f}%"
        print(f"{os.path.basename(e):10s} {pc(sum(v) / len(v))} ({pc(m[50])} to {pc(m[1949])})  median {pc(sorted(v)[len(v) // 2])}  total {100 * (sum(a for a, _ in res[e]) / sum(a for a, _ in base) - 1):+.1f}%  same move {same:.0%}")


main()
