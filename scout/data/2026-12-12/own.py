#!/usr/bin/env python3
"""own.py fens <sides.txt> <ref.jsonl> <out fens.txt>      the positions (10+0.1) where one side leads by 0.5 to 1.5 by the referee
   own.py report <sides.txt> <ref.jsonl> <own.jsonl>       her own score of those positions against the referee's, in thirds, and how the side ahead then scored"""
import collections, importlib.util, json, os, random, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("sc", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "sides-check.py")); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import numpy as np
mode = sys.argv[1]
d = sc.load(sys.argv[2:4])
keep = (d["clock"] == "10+0.1") & (np.abs(d["lead"]) >= 0.5) & (np.abs(d["lead"]) < 1.5)
if mode == "fens":
    fens = sorted(set(f for f, k in zip(d["fen"], keep) if k))
    open(sys.argv[4], "w").write("\n".join(fens) + "\n"); print(len(fens), "positions"); sys.exit()
own = {}
for l in open(sys.argv[4]):
    try:
        r = json.loads(l)
        if r.get("cp") is not None: own[r["fen"]] = r["cp"]
    except Exception: pass
rows = []
for k in np.nonzero(keep)[0]:
    f = d["fen"][k]
    if f not in own: continue
    parts = f.split(); pcs = sum(c.isalpha() for c in parts[0])
    # her score from Trinity's side: the sides file has Trinity's colour only through lead's sign convention, so rebuild it
    lead = d["lead"][k]                      # referee, Trinity's side
    tri_ahead = lead > 0
    rows.append(dict(game=d["game"][k], opp=d["opp"][k], R=abs(lead), tri_ahead=tri_ahead, pcs=pcs, res=d["res"][k], fen=f, stm_white=parts[1] == "w"))
# her own score is from the side to move; turn it to the side that is ahead by the referee: need Trinity's colour per row
files, raw = sc.read_sides(sys.argv[2])
col = {(r["fen"], r["game"]): r["colour"] for r in raw}
for r in rows:
    tri_white = col[(r["fen"], r["game"])] == "w"
    p_tri = own[r["fen"]] / 100.0 * (1 if r["stm_white"] == tri_white else -1)
    r["P"] = p_tri if r["tri_ahead"] else -p_tri            # her score of the lead, from the side that has it
    r["conv"] = r["res"] if r["tri_ahead"] else 1 - r["res"]  # the result of the side that has the lead
print("%d positions with a lead of 0.5 to 1.5 (10+0.1) and her own score; she is ahead in %d, the opponent in %d" % (len(rows), sum(r["tri_ahead"] for r in rows), sum(not r["tri_ahead"] for r in rows)))
# thirds within cells of like referee lead and like number of pieces, separately for the two groups
cells = collections.defaultdict(list)
for r in rows: cells[(r["tri_ahead"], (r["pcs"] - 18) // 2, int((r["R"] - 0.5) / 0.25))].append(r)
for c, v in cells.items():
    v.sort(key=lambda r: r["P"])
    for i, r in enumerate(v): r["third"] = min(2, 3 * i // len(v))
names = ("reads it low", "in the middle", "reads it high")
def table(sub):
    out = {}
    for g in (True, False):
        for t in range(3):
            s = [r for r in sub if r["tri_ahead"] == g and r["third"] == t]
            out[(g, t)] = (len(s), 100 * sum(r["conv"] for r in s) / max(1, len(s)), 100 * sum(r["conv"] == 1 for r in s) / max(1, len(s)),
                           float(np.median([r["P"] for r in s])) if s else 0, float(np.median([r["R"] for r in s])) if s else 0)
    return out
T = table(rows)
for g, who in ((True, "SHE is ahead"), (False, "the OPPONENT is ahead")):
    print(who + " (her score of the lead; the referee's; how the side ahead scored)")
    for t in range(3):
        n, s, w, p, rr = T[(g, t)]
        print("   she %-14s %5d positions: her score %+.2f, referee %+.2f (x%.1f) | side ahead scored %.1f%%, won %.1f%%" % (names[t], n, p, rr, p / rr if rr else 0, s, w))
bygame = collections.defaultdict(list)
for r in rows: bygame[r["game"]].append(r)
games = list(bygame); rnd = random.Random(8)
def stats(sub):
    t = table(sub)
    low = (t[(True, 1)][1] - t[(True, 0)][1]) - (t[(False, 1)][1] - t[(False, 0)][1])      # extra cost of a low reading when she is the one ahead
    high = (t[(True, 1)][1] - t[(True, 2)][1]) - (t[(False, 1)][1] - t[(False, 2)][1])     # extra cost of a high reading when she is the one ahead
    slope = (t[(True, 2)][1] - t[(True, 0)][1]) - (t[(False, 2)][1] - t[(False, 0)][1])
    return low, high, slope
base = stats(rows); bs = []
for _ in range(1000):
    sub = [r for g in (rnd.choice(games) for _ in games) for r in bygame[g]]
    bs.append(stats(sub))
bs = np.array(bs)
for k, label in enumerate(("extra fall of the result when she reads her OWN lead low (middle minus low, she ahead, minus the same when the opponent is ahead)",
                           "extra fall when she reads her own lead high (middle minus high, she ahead, minus the same when the opponent is ahead)",
                           "whole slope, high minus low: she ahead minus opponent ahead")):
    v = np.sort(bs[:, k]); print("%s: %+.1f points (95%%: %+.1f to %+.1f)" % (label, base[k], v[25], v[974]))
# her usual ratio and the share of clear under-readings
for g, who in ((True, "she ahead"), (False, "opponent ahead")):
    s = [r for r in rows if r["tri_ahead"] == g]
    ratio = np.array([r["P"] / r["R"] for r in s])
    print("%s: her score is x%.2f the referee's (median); under 1.0 times in %.1f%% of positions (side ahead scored %.1f%% there, %.1f%% elsewhere)" % (
        who, np.median(ratio), 100 * np.mean(ratio < 1.0), 100 * np.mean([r["conv"] for r in s if r["P"] / r["R"] < 1.0] or [0]), 100 * np.mean([r["conv"] for r in s if r["P"] / r["R"] >= 1.0] or [0])))
