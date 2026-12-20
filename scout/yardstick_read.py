#!/usr/bin/env python3
"""Readings of method B (same positions, two builds, a referee judges).
Faster-yardstick challenge, Scout, 20 December 2026; plan in
scout/2026-12-20-2.md. Reads the files written by yardstick_positions.py.

  curve <positions> <referee-cache>
      Fits the curve from the referee's score to the expected game result
      (one number, the scale in centipawns), on the games the positions
      came from. Prints it; the other commands take it as <scale>.
  quality <positions> <cache> <scale> <traj> [budgets...]
      One build's average regret (expected score lost against the referee's
      best move) at each budget, and what a doubling of nodes is worth.
  b1 <positions> <cache> <scale> <traj-base> <traj-dev> <nodes-base> <nodes-dev>
      Reading B1: average worth of the two builds' move differences.
  b2 <positions> <cache> <scale> <traj-selector> <traj-base> <traj-dev> <lo> <hi> <gap> <speed>
      Reading B2: nodes each build needs to find the referee's clearly
      best move (gap = least expected-score lead over the second move),
      on positions the selector build finds between <lo> and <hi> nodes.
      <speed> = dev's nodes per second / base's (1 for equal speed).

Margins are 95%, from the games the positions came from (positions of one
game are not independent, so whole games are resampled).
"""
import json, math, os, random, sys


def read_jsonl(path, key="id"):
    d = {}
    for l in open(path):
        try:
            r = json.loads(l)
            d[r[key]] = r
        except Exception:
            pass
    return d


def move_at(tr, n):
    m = None
    for nodes, mv, sc, d in tr:
        if nodes <= n:
            m = mv
        else:
            break
    return m


def expect(cp, scale):
    x = max(-40.0, min(40.0, cp / scale))
    return 1.0 / (1.0 + math.exp(-x))


def fit_scale(pos, ref):
    data = []
    for pid, p in pos.items():
        r = ref.get(pid)
        if r and r.get("best"):
            data.append((r["v"][r["best"]], p["res"]))

    def nll(s):
        t = 0.0
        for cp, res in data:
            e = min(1 - 1e-9, max(1e-9, expect(cp, s)))
            t -= res * math.log(e) + (1 - res) * math.log(1 - e)
        return t

    lo, hi = 30.0, 1500.0
    for _ in range(60):
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if nll(a) < nll(b):
            hi = b
        else:
            lo = a
    return (lo + hi) / 2, len(data)


def by_game(pos, per_pos):
    """per_pos: id -> value (or None). Returns ratio estimate, 95% margin, counts."""
    g = {}
    for pid, v in per_pos.items():
        if v is None:
            continue
        a = g.setdefault(pos[pid]["game"], [0.0, 0])
        a[0] += v
        a[1] += 1
    S = sum(a[0] for a in g.values())
    N = sum(a[1] for a in g.values())
    if N == 0:
        return float("nan"), float("nan"), 0, 0
    r = S / N
    G = len(g)
    var = sum((a[0] - r * a[1]) ** 2 for a in g.values()) / (N * N) * G / max(1, G - 1)
    return r, 1.96 * math.sqrt(var), N, G


def game_len(pos):
    g = {}
    for p in pos.values():
        g[p["game"]] = p["len"]
    return sum(g.values()) / len(g)


def elo_of(theta):
    mu = 0.5 + theta
    return -400 * math.log10(1 / mu - 1)


def cmd_curve(a):
    pos, ref = read_jsonl(a[0]), read_jsonl(a[1])
    s, n = fit_scale(pos, ref)
    print(f"scale {s:.1f} centipawns (expected result = 1/(1+exp(-score/scale))), fitted on {n} positions")
    for cp in (0, 50, 100, 200, 400):
        print(f"  referee {cp:+d}: expected {100 * expect(cp, s):.1f}%")
    rows = sorted((ref[pid]["v"][ref[pid]["best"]], p["res"]) for pid, p in pos.items() if pid in ref and ref[pid].get("best"))
    k = len(rows) // 10
    print("  check by tenths of the positions (mean referee score: actual result, curve):")
    for i in range(10):
        part = rows[i * k:(i + 1) * k]
        print(f"   {sum(c for c, _ in part) / len(part):+8.0f}: {100 * sum(r for _, r in part) / len(part):5.1f}% , {100 * sum(expect(c, s) for c, _ in part) / len(part):5.1f}%")


def regret(ref_row, mv, scale):
    v = ref_row["v"]
    if mv not in v or not ref_row.get("best"):
        return None
    top = max(v.values())
    return expect(v[mv], scale) - expect(top, scale)


def cmd_quality(a):
    pos, ref, scale, tr = read_jsonl(a[0]), read_jsonl(a[1]), float(a[2]), read_jsonl(a[3])
    budgets = [int(x) for x in a[4:]] or [11250, 22500, 45000, 90000, 180000, 360000, 720000]
    half = game_len(pos) / 2
    print(f"moves a side in a game: {half:.1f} ; scale {scale}")
    prev = None
    for n in budgets:
        per, miss = {}, 0
        for pid in pos:
            if pid in ref and pid in tr:
                m = move_at(tr[pid]["t"], n)
                rg = regret(ref[pid], m, scale) if m else None
                if rg is None:
                    miss += 1
                per[pid] = rg
        r, m95, N, G = by_game(pos, per)
        line = f"  {n:>7} nodes: regret a move {1000 * r:8.3f} +/- {1000 * m95:.3f} (per 1000) on {N} positions, {miss} unscored"
        if prev is not None:
            # paired gain of the doubling
            d = {}
            for pid in per:
                if per[pid] is not None and prev.get(pid) is not None:
                    d[pid] = per[pid] - prev[pid]
            r2, m2, N2, _ = by_game(pos, d)
            line += f" ; gain over the previous budget {elo_of(r2 * half):+.1f} +/- {695 * m2 * half:.1f} Elo"
        print(line)
        prev = per


def b1_values(pos, ref, scale, trb, trd, nb, nd):
    per, flips, miss = {}, 0, 0
    for pid in pos:
        if pid not in trb or pid not in trd:
            continue
        mb, md = move_at(trb[pid]["t"], nb), move_at(trd[pid]["t"], nd)
        if mb is None or md is None:
            continue
        if mb == md:
            # the same move is worth the same: no referee needed (so the referee may be asked about the differing positions only)
            per[pid] = 0.0
            continue
        if pid not in ref or not ref[pid].get("best"):
            miss += 1
            continue
        v = ref[pid]["v"]
        if mb not in v or md not in v:
            miss += 1
            continue
        flips += 1
        per[pid] = expect(v[md], scale) - expect(v[mb], scale)
    return per, flips, miss


def cmd_b1(a):
    pos, ref, scale = read_jsonl(a[0]), read_jsonl(a[1]), float(a[2])
    trb, trd, nb, nd = read_jsonl(a[3]), read_jsonl(a[4]), int(a[5]), int(a[6])
    half = game_len(pos) / 2
    per, flips, miss = b1_values(pos, ref, scale, trb, trd, nb, nd)
    r, m95, N, G = by_game(pos, per)
    sd = math.sqrt(sum(x * x for x in per.values()) / max(1, N))
    print(f"B1 base {nb} / dev {nd} nodes: {N} positions from {G} games, different move in {flips} ({100 * flips / max(1, N):.1f}%), {miss} unscored ; "
          f"mean difference a move {1e3 * r:+.4f} +/- {1e3 * m95:.4f} per 1000 ; x {half:.1f} moves = {elo_of(r * half):+.2f} +/- {695 * m95 * half:.2f} Elo ; "
          f"sd a position {1e3 * sd:.2f} per 1000")
    # averaged over budgets from half to double
    acc = {}
    grid = [0.5, 0.63, 0.794, 1.0, 1.26, 1.587, 2.0]
    for f in grid:
        p2, _, _ = b1_values(pos, ref, scale, trb, trd, int(nb * f), int(nd * f))
        for pid, x in p2.items():
            acc.setdefault(pid, []).append(x)
    avg = {pid: sum(x) / len(grid) for pid, x in acc.items() if len(x) == len(grid)}
    r, m95, N, G = by_game(pos, avg)
    print(f"   averaged over budgets from half to double: {elo_of(r * half):+.2f} +/- {695 * m95 * half:.2f} Elo on {N} positions")


def first_found(tr, target):
    for nodes, mv, sc, d in tr:
        if mv == target:
            return nodes
    return None


def cmd_b2(a):
    pos, ref, scale = read_jsonl(a[0]), read_jsonl(a[1]), float(a[2])
    trs, trb, trd = read_jsonl(a[3]), read_jsonl(a[4]), read_jsonl(a[5])
    lo, hi, gap, speed = int(a[6]), int(a[7]), float(a[8]), float(a[9])
    per, both, cb, cd = {}, 0, 0, 0
    for pid in pos:
        r = ref.get(pid)
        if not r or not r.get("best") or r.get("n", 0) < 2 or pid not in trs or pid not in trb or pid not in trd:
            continue
        v = r["v"]
        best = r["best"]
        second = max(x for m, x in v.items() if m != best)
        if expect(v[best], scale) - expect(second, scale) < gap:
            continue
        ts = first_found(trs[pid]["t"], best)
        if ts is None or ts < lo or ts > hi:
            continue
        cap = 2 * max(trb[pid]["t"][-1][0], trd[pid]["t"][-1][0])
        tb, td = first_found(trb[pid]["t"], best), first_found(trd[pid]["t"], best)
        cb += tb is None
        cd += td is None
        both += 1
        per[pid] = math.log2(td or cap) - math.log2(tb or cap)
    r, m95, N, G = by_game(pos, per)
    sd = math.sqrt(sum((x - r) ** 2 for x in per.values()) / max(1, N - 1)) if N else float("nan")
    shift = r - math.log2(speed)
    print(f"B2 window {lo}-{hi} nodes, gap {gap}: {N} positions from {G} games ; not found by base {cb}, by dev {cd} ; "
          f"dev needs {r:+.4f} +/- {m95:.4f} doublings more nodes (sd a position {sd:.2f}) ; with speed {speed}: {shift:+.4f} doublings of time ; "
          f"at 100 Elo a doubling: {-100 * shift:+.2f} +/- {100 * m95:.2f}")


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    f = {"curve": cmd_curve, "quality": cmd_quality, "b1": cmd_b1, "b2": cmd_b2}.get(c)
    if not f:
        print(__doc__)
        sys.exit(1)
    f(sys.argv[2:])
