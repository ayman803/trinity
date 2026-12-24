#!/usr/bin/env python3
"""Winning size (+1.00 by the referee) that is not won: how big the score got,
when it was reached, and how the game ended; Trinity next to the other engines.
(Scout, 23 December 2026; result in scout/2026-12-23-2.md. Exploratory: no
line was set.)

  python3 -I scout/won-size.py <gathered.json>

<gathered.json> is the file made by "scout/win-chain.py gather". A measuring
tool only: it changes nothing in the engine or the tests.
"""
import json, sys
sys.dont_write_bytecode = True
WIN, EDGE = 100, 30
rows = [r for r in json.load(open(sys.argv[1])) if not r["t"].lower().startswith("pc") and r["line"]]
is_her = lambda n: n.lower().startswith("trinity")
H, O = [], []
for r in rows:
    for sign, me in ((1, r["white"]), (-1, r["black"])):
        line = [(p, sign * v) for p, v in r["line"]]
        vals = [v for _, v in line]
        if max(vals) < WIN:
            continue
        i = next(i for i, v in enumerate(vals) if v >= WIN)
        d = dict(peak=max(vals), move=(line[i][0] + 1) // 2, out=sign * r["res"], last=vals[-1],
                 low_after=min(vals[i:]), plies=r["plies"], t=r["t"], file=r["file"],
                 start=(i == 0), opp=(r["black"] if sign == 1 else r["white"]))
        (H if is_her(me) else O).append(d)
def show(name, v):
    n = len(v)
    if not n:
        print("   %-30s none" % name); return
    w = sum(1 for d in v if d["out"] == 1); dr = sum(1 for d in v if d["out"] == 0); l = sum(1 for d in v if d["out"] == -1)
    print("   %-30s %4d: won %4d (%.0f%%), drawn %3d, lost %d" % (name, n, w, 100.0 * w / n, dr, l))
for who, v in (("she", H), ("the other engines", O)):
    print("\n%s: reached winning size in %d games" % (who, len(v)))
    print("  by the highest score reached")
    for lo, hi, nm in ((100, 150, "1.00 to 1.49"), (150, 300, "1.50 to 2.99"), (300, 10**9, "3.00 or more")):
        show(nm, [d for d in v if lo <= d["peak"] < hi])
    print("  by the move at which 1.00 was first reached")
    for lo, hi, nm in ((0, 25, "by move 25"), (26, 45, "moves 26 to 45"), (46, 10**9, "after move 45")):
        show(nm, [d for d in v if lo <= d["move"] <= hi])
    nw = [d for d in v if d["out"] != 1]
    print("  the %d not won: at the last scored position the score was 1.00 or more in %d, between 0.30 and 0.99 in %d, under 0.30 in %d ; it fell under 0.30 at some point after reaching 1.00 in %d" % (
        len(nw), sum(1 for d in nw if d["last"] >= WIN), sum(1 for d in nw if EDGE <= d["last"] < WIN), sum(1 for d in nw if d["last"] < EDGE),
        sum(1 for d in nw if d["low_after"] < EDGE)))
    print("  the not won: highest score reached, median %.2f ; length of game, median %d moves" % (
        sorted(d["peak"] for d in nw)[len(nw) // 2] / 100.0, sorted(d["plies"] for d in nw)[len(nw) // 2] // 2))
print("\nher games not won from winning size (file, opponent, peak, move of 1.00, last score, moves, result):")
for d in sorted((d for d in H if d["out"] != 1), key=lambda d: -d["peak"]):
    print("   %-10s %-22s %-28s peak %+6.2f at move %3d, last %+6.2f, %3d moves, %s" % (d["t"][:10], d["file"], d["opp"][:28], d["peak"] / 100.0, d["move"], d["last"] / 100.0, d["plies"] // 2, {0: "draw", -1: "LOST"}[d["out"]]))
