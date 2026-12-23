#!/usr/bin/env python3
"""Extra look (made after the counts of scout/2026-12-23.md, section 1): in her draws that ended by
repetition or the fifty-move rule with her own last score within 0.10, what did the opponent print
and what did the referee say?   python3 -I draw_reach_look.py <list> <referee scores .jsonl> <engine>"""
import json, os, re, sys, collections
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "draw-endings.py")).read().replace("\nmain()\n", "\n")
ns = {}; exec(src, ns)
parse, kind = ns["parse"], ns["kind"]
files = [l.split()[0] for l in open(sys.argv[1]) if l.strip()]
ref = collections.defaultdict(dict)
for l in open(sys.argv[2]):
    r = json.loads(l); ref[r["file"]][r["ply"]] = r["cp"]
me = sys.argv[3]
rows = []
for f in files:
    tags, plies, scores, reason = parse(f)
    w, b = tags.get("White", ""), tags.get("Black", "")
    if me not in (w, b) or tags.get("Result") != "1/2-1/2": continue
    k = kind(reason)
    if k not in ("repetition", "fifty-move"): continue
    mw = (w == me)
    side = {"me": [], "opp": []}
    for i, s in enumerate(scores):
        if s is None: continue
        side["me" if (i % 2 == 0) == mw else "opp"].append(s)
    if not side["me"] or abs(side["me"][-1]) > 0.10: continue
    rs = ref.get(os.path.basename(f), {})
    line = [(p, (c if mw else -c)) for p, c in sorted(rs.items())]
    rows.append(dict(opp=(b if mw else w), moves=(len(plies) + 1) // 2, opp_last=side["opp"][-1] if side["opp"] else None,
                     ref_last=line[-1][1] if line else None, ref_peak=max(c for p, c in line) if line else None,
                     ref_low=min(c for p, c in line) if line else None, kind=k))
def show(label, rr):
    n = len(rr)
    if not n: return
    o = [r["opp_last"] for r in rr if r["opp_last"] is not None]
    a = sum(1 for x in o if x > 0.10); z = sum(1 for x in o if abs(x) <= 0.10); c = sum(1 for x in o if x < -0.10)
    rl = [r["ref_last"] for r in rr if r["ref_last"] is not None]
    e = sum(1 for x in rl if x >= 30); m = sum(1 for x in rl if abs(x) < 30); d = sum(1 for x in rl if x <= -30)
    e15 = sum(1 for x in rl if x >= 15); d15 = sum(1 for x in rl if x <= -15)
    pk = [r["ref_peak"] for r in rr if r["ref_peak"] is not None]
    lo = [r["ref_low"] for r in rr if r["ref_low"] is not None]
    p30 = sum(1 for x in pk if x >= 30); l30 = sum(1 for x in lo if x <= -30)
    print(f"{label}: {n} draws")
    print(f"   opponent's own last printed score: above +0.10 (it thought itself better) {a}, within 0.10 {z}, below -0.10 (it thought itself worse) {c}")
    print(f"   referee at the end, her view: +0.30 or more {e}, between {m}, -0.30 or less {d}   (+0.15 or more {e15}, -0.15 or less {d15}; of {len(rl)} with a referee score)")
    print(f"   referee earlier in the game: she had +0.30 or more at some point in {p30}, -0.30 or less at some point in {l30}")
show("All in reach", rows)
show("Before move 40", [r for r in rows if r["moves"] < 40])
show("Move 40 and later", [r for r in rows if r["moves"] >= 40])
for o in sorted(set(r["opp"] for r in rows)):
    show("Against " + o, [r for r in rows if r["opp"] == o])
