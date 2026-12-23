#!/usr/bin/env python3
"""Run an engine under callgrind over a file of UCI position lines, <nodes> each, one hash table throughout.
   python3 -I profile-run.py <engine> <positions file> <nodes> <callgrind out file> [extra valgrind args]"""
import subprocess, sys, time
eng, posf, nodes, out = sys.argv[1:5]
cmd = ["valgrind", "--tool=callgrind", "--callgrind-out-file=" + out, "--dump-instr=no", "--collect-jumps=no"] + sys.argv[5:] + [eng]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
def send(s): p.stdin.write(s + "\n"); p.stdin.flush()
def until(word):
    last = ""
    while True:
        l = p.stdout.readline()
        if not l: raise SystemExit("engine stopped")
        if l.startswith("info") and " nodes " in l: last = l
        if l.startswith(word): return last
send("uci"); until("uciok"); send("setoption name Hash value 16"); send("isready"); until("readyok"); send("ucinewgame")
t0 = time.time(); tot = 0
for i, line in enumerate(open(posf)):
    send(line.strip()); send("go nodes %s" % nodes)
    last = until("bestmove").split()
    n = int(last[last.index("nodes") + 1]) if "nodes" in last else 0; d = last[last.index("depth") + 1] if "depth" in last else "?"
    tot += n
    print("position %d: depth %s, %d nodes, %.0f s so far" % (i + 1, d, n, time.time() - t0), flush=True)
send("quit"); p.wait()
print("TOTAL nodes", tot, "PROFDONE", flush=True)
