#!/usr/bin/env python3
"""lasting.py <sides.txt> <ref.jsonl> [first N] [seed]: Ayman's count on the calibration games (10+0.1). A game counts as "a lasting lead" for a side when two or more
of its sampled positions (18 to 25 pieces) show that side ahead by 0.5 or more by the referee and none shows the other side ahead by 0.5 or more.
How often did the side with the lasting lead win, draw, lose: she, and her opponents."""
import collections, importlib.util, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("sc", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "sides-check.py")); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import numpy as np
d = sc.load(sys.argv[1:])
g = collections.defaultdict(list)
for k in range(len(d["lead"])):
    if d["clock"][k] == "10+0.1": g[d["game"][k]].append((d["lead"][k], d["res"][k], d["opp"][k]))
rows = []
for game, v in g.items():
    leads = [x[0] for x in v]
    if sum(l >= 0.5 for l in leads) >= 2 and not any(l <= -0.5 for l in leads): rows.append(("T", v[0][1], v[0][2], float(np.mean([l for l in leads if l >= 0.5]))))
    elif sum(l <= -0.5 for l in leads) >= 2 and not any(l >= 0.5 for l in leads): rows.append(("O", 1 - v[0][1], v[0][2], float(np.mean([-l for l in leads if l <= -0.5]))))
print("%d games at 10+0.1 with two or more scored positions: %d" % (len(g), sum(len(v) >= 2 for v in g.values())))
def line(sub, who):
    n = len(sub)
    if not n: return "%s: none" % who
    w = sum(r[1] == 1 for r in sub); dr = sum(r[1] == 0.5 for r in sub); l = n - w - dr
    return "%-28s %5d games, mean lead %.2f: won %d (%.1f%%), drew %d (%.1f%%), lost %d (%.1f%%); score %.1f%%" % (who, n, np.mean([r[3] for r in sub]), w, 100 * w / n, dr, 100 * dr / n, l, 100 * l / n, 100 * (w + dr / 2) / n)
for band, lo, hi in (("any lead of 0.5 or more", 0.5, 99), ("mean lead 0.5 to 1.5", 0.5, 1.5), ("mean lead 1.5 to 3.0", 1.5, 3.0)):
    print(band)
    print("   " + line([r for r in rows if r[0] == "T" and lo <= r[3] < hi], "Trinity with the lead"))
    print("   " + line([r for r in rows if r[0] == "O" and lo <= r[3] < hi], "opponents with the lead"))
    for o in sorted(set(r[2] for r in rows)):
        print("      " + line([r for r in rows if r[0] == "T" and r[2] == o and lo <= r[3] < hi], "she against " + o))
        print("      " + line([r for r in rows if r[0] == "O" and r[2] == o and lo <= r[3] < hi], o + " against her"))
