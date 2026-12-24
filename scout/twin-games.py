#!/usr/bin/env python3
"""Find the tournament games that are also in CCRL's own rating-game files, so
that no game is counted twice.
(Scout, 23 December 2026: 113 of her 564 CCRL rating games turned out to be
tournament games already counted on 22 December; scout/2026-12-23-2.md.)

  python3 -I scout/twin-games.py <gathered.json> <out prefix>

<gathered.json> (made by "scout/win-chain.py gather") holds the CCRL games
under the name "ccrl" and the tournaments' games under their own names. Two
records are the same game when the engines (first word of the name), the
length and the result agree and the referee's line agrees at 80% or more of
its positions. Writes <prefix>-all.json (every game once: CCRL's copy kept),
<prefix>-fresh.json (CCRL's games without her tournament games) and
<prefix>-twins.json (her CCRL games that are tournament games, with the other
engines' CCRL games for the curve).

A measuring tool only: it changes nothing in the engine or the tests.
"""
import collections, json, sys

sys.dont_write_bytecode = True
rows = json.load(open(sys.argv[1]))
pre = sys.argv[2]
her = lambda r: r["white"].lower().startswith("trinity") or r["black"].lower().startswith("trinity")
tok = lambda n: n.lower().split()[0]
key = lambda r: (tok(r["white"]), tok(r["black"]), r["plies"], r["res"])
cc = collections.defaultdict(list)
for r in rows:
    if r["t"] == "ccrl":
        cc[key(r)].append(r)
twin, keep = set(), []
tot, hit, hers_t, hers_hit = (collections.Counter() for _ in range(4))
for r in rows:
    if r["t"] == "ccrl":
        continue
    tot[r["t"]] += 1
    hers_t[r["t"]] += her(r)
    c = cc.get(key(r))
    ok = False
    if c:
        best = max(c, key=lambda x: sum(1 for a, b in zip(x["line"], r["line"]) if a == b))
        same = sum(1 for a, b in zip(best["line"], r["line"]) if a == b)
        if same >= 0.8 * min(len(best["line"]), len(r["line"])):
            ok = True
            twin.add(best["file"])
    if ok:
        hit[r["t"]] += 1
        hers_hit[r["t"]] += her(r)
    else:
        keep.append(r)
ccrl = [r for r in rows if r["t"] == "ccrl"]
her_twins = [r for r in ccrl if her(r) and r["file"] in twin]
for t in sorted(tot):
    print("%-26s games %4d, also in CCRL's files %4d ; hers %3d, also in CCRL's files %3d" % (t, tot[t], hit[t], hers_t[t], hers_hit[t]))
rel = collections.Counter("1.2.0" if "1.2.0" in r["white"] + r["black"] else "1.0.0" for r in her_twins)
print("her CCRL games that are tournament games: %d of %d (%s)" % (
    len(her_twins), sum(1 for r in ccrl if her(r)), ", ".join("%s %d" % kv for kv in sorted(rel.items()))))
json.dump(ccrl + keep, open(pre + "-all.json", "w"))
json.dump([r for r in ccrl if not (her(r) and r["file"] in twin)], open(pre + "-fresh.json", "w"))
json.dump([r for r in ccrl if not her(r) or r["file"] in twin], open(pre + "-twins.json", "w"))
print("written: every game once %d (hers %d) ; CCRL's games without her tournament games: hers %d" % (
    len(ccrl) + len(keep), sum(1 for r in ccrl + keep if her(r)), sum(1 for r in ccrl if her(r)) - len(her_twins)))
