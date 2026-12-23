#!/usr/bin/env python3
"""Who gets the first edge, when, and what becomes of it: Trinity's games
opponent by opponent.
(Scout, 23 December 2026; the two reads added in scout/2026-12-23-2.md,
section 3. Exploratory: no line was set for them.)

  python3 scout/first-edge.py <gathered.json> [name prefix, default pc]

<gathered.json> is the file made by "scout/win-chain.py gather": one record a
game with the referee's line at every second move. An edge is +0.30 or better
for one side at a scored position; winning size is +1.00. An edge that is
already there at the first scored position (the end of the book) is the
opening's, not earned, and is counted apart.

A measuring tool only: it changes nothing in the engine or the tests.
"""
import json, math, sys

sys.dont_write_bytecode = True
EDGE, WIN = 30, 100


def is_her(name):
    return name.lower().startswith("trinity")


def wilson(k, n):
    if n == 0:
        return float("nan"), float("nan")
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


def look(r):
    """One game from her side: None if she is not in it, else a dict."""
    if is_her(r["white"]):
        sign, opp = 1, r["black"]
    elif is_her(r["black"]):
        sign, opp = -1, r["white"]
    else:
        return None
    line = [(p, sign * v) for p, v in r["line"]]
    if not line:
        return None
    out = sign * r["res"]
    first = next(((i, p, v) for i, (p, v) in enumerate(line) if abs(v) >= EDGE), None)
    d = dict(opp=opp, out=out, who=None)
    if first is None:
        return d
    i, ply, v = first
    side = 1 if v > 0 else -1                     # +1: the first edge is hers
    after = [side * x for _, x in line[i:]]
    d.update(who=side, book=(i == 0), move=(ply + 1) // 2,
             grew=max(after) >= WIN,              # the edge reached winning size
             turned=min(after) <= -EDGE,          # the other side later had an edge of its own
             res=side * out)                      # result for the side that had the first edge
    return d


def bucket(m):
    return 0 if m <= 20 else (1 if m <= 40 else 2)


def fate(v):
    n = len(v)
    if not n:
        return "none"
    return "%d: winning size %d (%.0f%%), won %d, drawn %d, lost %d, the other side got an edge later %d" % (
        n, sum(1 for d in v if d["grew"]), 100.0 * sum(1 for d in v if d["grew"]) / n,
        sum(1 for d in v if d["res"] == 1), sum(1 for d in v if d["res"] == 0),
        sum(1 for d in v if d["res"] == -1), sum(1 for d in v if d["turned"]))


def main(args):
    rows = json.load(open(args[0]))
    pre = args[1] if len(args) > 1 else "pc"
    ds = [look(r) for r in rows if r["t"].lower().startswith(pre.lower())]
    ds = [d for d in ds if d]
    opps = sorted({d["opp"] for d in ds}) + ["ALL"]
    for o in opps:
        v = [d for d in ds if o == "ALL" or d["opp"] == o]
        e = [d for d in v if d["who"] is not None]
        earned = [d for d in e if not d["book"]]
        booked = [d for d in e if d["book"]]
        print("\n%s: %d games, she W%d D%d L%d ; no edge for either side at any scored position: %d (%.0f%%)" % (
            o, len(v), sum(1 for d in v if d["out"] == 1), sum(1 for d in v if d["out"] == 0),
            sum(1 for d in v if d["out"] == -1), len(v) - len(e), 100.0 * (len(v) - len(e)) / max(1, len(v))))
        hb, ob = [d for d in booked if d["who"] == 1], [d for d in booked if d["who"] == -1]
        print("  edge already there at the end of the book: hers %d, the opponent's %d" % (len(hb), len(ob)))
        h, p = [d for d in earned if d["who"] == 1], [d for d in earned if d["who"] == -1]
        lo, hi = wilson(len(h), len(earned))
        print("  first edge after the book: hers %d, the opponent's %d ; hers %.0f%% of %d (95%%: %.0f%% to %.0f%%)" % (
            len(h), len(p), 100.0 * len(h) / max(1, len(earned)), len(earned), lo, hi))
        names = ("up to move 20", "moves 21 to 40", "after move 40")
        for b in range(3):
            hh = [d for d in h if bucket(d["move"]) == b]
            pp = [d for d in p if bucket(d["move"]) == b]
            print("    %-15s hers %3d, the opponent's %3d" % (names[b], len(hh), len(pp)))
        print("  what became of her first edges:           " + fate(h))
        print("  what became of the opponent's first edges: " + fate(p))
        print("  (the book's edges) hers:                   " + fate(hb))
        print("  (the book's edges) the opponent's:         " + fate(ob))


if __name__ == "__main__":
    main(sys.argv[1:])
