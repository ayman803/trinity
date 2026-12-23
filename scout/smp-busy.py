#!/usr/bin/env python3
"""How much of the machine does Trinity keep busy while she thinks on
several threads?  (Scout, 23 December 2026; smp-work, part 1.)

    python3 scout/smp-busy.py <engine> <positions file> <threads> <ms> <count> [hash MB]

<positions file>: one UCI "position ..." line per row (as written by
scout/profile-positions.py).  For each of the first <count> positions
the engine thinks for <ms> milliseconds ("go movetime") on <threads>
threads.  Measured for each think:

  wall     clock time from "go" to "bestmove"
  busy     processor time the engine's process used in that time
           (/proc/<pid>/stat, user + system, all its threads, those
           that have ended included), divided by the clock time:
           4.00 means four processors busy all the time
  nodes    from her last "info" line, with that line's own time: nodes
           per second up to the last finished depth (the clock time of
           the whole think would undercount, because the last depth she
           started is not finished and not reported)

A second read locates idle time: every 50 ms during the think the
processor time of each of her threads is read (/proc/<pid>/task), so
the report can say how long after "go" each helper thread started
working.

With <engine> = "spin" no engine is run: <threads> plain counting
loops run for <ms> instead.  That is the ceiling the machine allows
(other tenants of a rented machine can take processor time away).

Nothing is written; the report goes to the screen.
"""
import os
import subprocess
import sys
import threading
import time

TICK = os.sysconf("SC_CLK_TCK")


def proc_ticks(pid):
    with open(f"/proc/{pid}/stat") as f:
        s = f.read()
    rest = s[s.rindex(")") + 2:].split()
    return int(rest[11]) + int(rest[12])        # utime + stime, whole process


def task_ticks(pid):
    out = {}
    try:
        tids = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return out
    for tid in tids:
        try:
            with open(f"/proc/{pid}/task/{tid}/stat") as f:
                s = f.read()
        except OSError:
            continue
        rest = s[s.rindex(")") + 2:].split()
        out[int(tid)] = int(rest[11]) + int(rest[12])
    return out


def steal_ticks():
    with open("/proc/stat") as f:
        parts = f.readline().split()
    return int(parts[8]) if len(parts) > 8 else 0


def spin(threads, ms):
    code = "import time\nend=time.time()+%f\nx=0\nwhile time.time()<end:\n    for _ in range(20000):\n        x+=1\n" % (ms / 1000.0)
    t0 = time.time()
    st0 = steal_ticks()
    ps = [subprocess.Popen([sys.executable, "-I", "-c", code]) for _ in range(threads)]
    cpu = 0.0
    for p in ps:
        _, _, ru = os.wait4(p.pid, 0)
        cpu += ru.ru_utime + ru.ru_stime
    wall = time.time() - t0
    print(f"spin: {threads} counting loops for {ms} ms: clock {wall:.2f} s, processor time {cpu:.2f} s, "
          f"busy {cpu / wall:.2f} of {threads}; taken by other tenants meanwhile {(steal_ticks() - st0) / TICK:.2f} s")


def main():
    engine, posfile, threads, ms, count = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    hash_mb = int(sys.argv[6]) if len(sys.argv) > 6 else 256
    if engine == "spin":
        spin(threads, ms)
        return
    positions = [l.strip() for l in open(posfile) if l.startswith("position")][:count]
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def send(s):
        p.stdin.write(s + "\n")
        p.stdin.flush()

    def wait_for(word):
        last_info = ""
        while True:
            line = p.stdout.readline()
            if not line:
                raise SystemExit("engine ended")
            if line.startswith("info") and " nodes " in line:
                last_info = line
            if line.startswith(word):
                return line, last_info

    send("uci")
    wait_for("uciok")
    send(f"setoption name Threads value {threads}")
    send(f"setoption name Hash value {hash_mb}")
    send("isready")
    wait_for("readyok")

    rows = []
    for pos in positions:
        send("ucinewgame")
        send(pos)
        send("isready")
        wait_for("readyok")
        samples = []
        done = threading.Event()

        def sampler():
            while not done.is_set():
                samples.append((time.time(), task_ticks(p.pid)))
                done.wait(0.05)

        before_tasks = task_ticks(p.pid)
        c0 = proc_ticks(p.pid)
        st0 = steal_ticks()
        t0 = time.time()
        th = threading.Thread(target=sampler)
        th.start()
        send(f"go movetime {ms}")
        best, info = wait_for("bestmove")
        t1 = time.time()
        c1 = proc_ticks(p.pid)
        st1 = steal_ticks()
        done.set()
        th.join()
        wall = t1 - t0
        cpu = (c1 - c0) / TICK
        nodes = 0
        depth = 0
        info_ms = 0
        f = info.split()
        if "nodes" in f:
            nodes = int(f[f.index("nodes") + 1])
        if "time" in f:
            info_ms = int(f[f.index("time") + 1])
        if "depth" in f:
            depth = int(f[f.index("depth") + 1])
        # helper threads: new thread ids seen during the think
        first_seen = {}
        first_work = {}
        last = {}
        for ts, tk in samples:
            for tid, v in tk.items():
                if tid in before_tasks:
                    continue
                if tid not in first_seen:
                    first_seen[tid] = (ts, v)
                elif tid not in first_work and v > first_seen[tid][1]:
                    first_work[tid] = ts
                last[tid] = (ts, v)
        helper_busy = []
        for tid in first_seen:
            ts0, v0 = first_seen[tid]
            ts1, v1 = last[tid]
            if ts1 > ts0:
                helper_busy.append((v1 - v0) / TICK / (ts1 - ts0))
        rows.append((wall, cpu, nodes, depth, (st1 - st0) / TICK, len(first_seen), helper_busy, info_ms))
        hb = " ".join(f"{x:.2f}" for x in helper_busy)
        print(f"  clock {wall:6.2f} s  processor {cpu:6.2f} s  busy {cpu / wall:4.2f}  depth {depth:3d}  nodes {nodes:11d}  "
              f"at {info_ms:6d} ms  knps {nodes / max(info_ms, 1):7.0f}  others took {(st1 - st0) / TICK:4.2f} s  new threads {len(first_seen)}  each busy {hb}",
              flush=True)
    send("quit")
    p.wait()
    W = sum(r[0] for r in rows)
    C = sum(r[1] for r in rows)
    N = sum(r[2] for r in rows)
    ST = sum(r[4] for r in rows)
    T = sum(r[7] for r in rows) / 1000.0
    print(f"TOTAL threads {threads}  movetime {ms} ms  hash {hash_mb}  positions {len(rows)}: clock {W:.2f} s, processor {C:.2f} s, "
          f"busy {C / W:.3f} of {threads} ({100 * C / W / threads:.1f}%), nodes {N} in {T:.2f} s to the last finished depth, knps {N / max(T, 0.001) / 1000:.0f}, "
          f"taken by other tenants {ST:.2f} s ({100 * ST / (W * threads):.1f}% of {threads} processors)")


if __name__ == "__main__":
    main()
