#!/usr/bin/env python3
"""level-by-pieces.py: from LEVEL positions (referee within 0.30) of her calibration games at 10+0.1, how she scored, by the number of pieces on the board
and by opponent; and each side's share of leads at each stage. (Scout, 13 December 2026; scout/2026-12-13.md, section 2.)
If a stronger engine still beats her from positions that are level with 18-19 pieces as often as from positions level with 24-25, the damage is done after that."""
import collections, gzip, importlib.util, json, os, random, sys
sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..") + "/"
spec = importlib.util.spec_from_file_location("sc", R + "scout/sides-check.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import numpy as np
sc.DROP.add(11)
files, rows = sc.read_sides(R + "tools/net/data/calibration-sides.txt")
ref = {}
for l in gzip.open(R + "scout/data/2026-12-12/referee-2m.jsonl.gz", "rt"):
    d = json.loads(l)
    if d["cp"] is not None: ref[d["fen"]] = d["cp"]
data = []
for r in rows:
    if r["fen"] not in ref or files[r["file"]][1] != "10+0.1": continue
    p = r["fen"].split(); tw = r["colour"] == "w"
    lead = ref[r["fen"]] / 100 * (1 if (p[1] == "w") == tw else -1)
    data.append(dict(lead=lead, res=r["white"] if tw else 1 - r["white"], opp=r["opp"], game=r["game"], pcs=sum(c.isalpha() for c in p[0])))
print(len(data), "positions at 10+0.1")
rnd = random.Random(3)
def line(sub):
    n = len(sub)
    if n < 50: return "%5d  too few" % n
    w = sum(d["res"] == 1 for d in sub); l = sum(d["res"] == 0 for d in sub); s = 100 * sum(d["res"] for d in sub) / n
    bg = collections.defaultdict(list)
    for d in sub: bg[d["game"]].append(d["res"])
    gs = list(bg.values()); bs = []
    for _ in range(400):
        x = [v for g in (rnd.choice(gs) for _ in gs) for v in g]; bs.append(100 * sum(x) / len(x))
    bs.sort()
    return "%5d  won %4.1f%%  lost %4.1f%%  score %4.1f%% (%.1f to %.1f)" % (n, 100 * w / n, 100 * l / n, s, bs[10], bs[389])
for opp in ["all"] + sorted(set(d["opp"] for d in data)):
    sub = [d for d in data if opp == "all" or d["opp"] == opp]
    print("\n%s: all her positions scored %.1f%%; share level %.0f%%, she ahead by 0.5+ %.0f%%, opponent ahead by 0.5+ %.0f%%" % (
        opp, 100 * np.mean([d["res"] for d in sub]), 100 * np.mean([abs(d["lead"]) < 0.3 for d in sub]), 100 * np.mean([d["lead"] >= 0.5 for d in sub]), 100 * np.mean([d["lead"] <= -0.5 for d in sub])))
    for lo, hi in ((24, 25), (22, 23), (20, 21), (18, 19)):
        s2 = [d for d in sub if lo <= d["pcs"] <= hi]
        lv = [d for d in s2 if abs(d["lead"]) < 0.3]
        print("   %d-%d pieces: level %4.0f%% | she ahead 0.5+ %4.1f%% | opp ahead 0.5+ %4.1f%% | from LEVEL positions: %s" % (
            lo, hi, 100 * len(lv) / max(1, len(s2)), 100 * np.mean([d["lead"] >= 0.5 for d in s2]), 100 * np.mean([d["lead"] <= -0.5 for d in s2]), line(lv)))
