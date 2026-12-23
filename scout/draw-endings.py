#!/usr/bin/env python3
"""How games end, from the match program's own game files (one game per file).
   python3 -I draw_endings.py <list of game files> <engine name, e.g. Trinity>
Counts are those fixed in scout/2026-12-23.md, section 1."""
import re, sys, collections

def parse(path):
    t = open(path, errors="replace").read()
    tags = dict(re.findall(r'\[(\w+) "([^"]*)"\]', t))
    body = t.split("\n\n", 1)[1] if "\n\n" in t else ""
    # moves with comments: "12. Nf3 {+0.17/21 6.621s} a5 {0.00/27 5.109s}"
    toks = re.findall(r'(\d+\.(?:\.\.)?)?\s*([A-Za-z][A-Za-z0-9+#=\-]*)\s*\{([^}]*)\}', body)
    plies = []
    for num, mv, com in toks:
        plies.append((mv, com))
    last = plies[-1][1] if plies else ""
    reason = ""
    m = re.search(r',\s*([^,}]*)$', last)
    if m:
        reason = m.group(1).strip()
    scores = []   # per ply: float or None (book)
    for mv, com in plies:
        m = re.match(r'\s*([+-]?\d+\.\d+|[+-]?M\d+)/', com)
        if m:
            s = m.group(1)
            scores.append(99.0 if s.startswith("+M") or s.startswith("M") else -99.0 if s.startswith("-M") else float(s))
        else:
            scores.append(None)
    return tags, plies, scores, reason

def kind(reason):
    r = reason.lower()
    if "3-fold" in r or "repetition" in r: return "repetition"
    if "fifty" in r or "50" in r: return "fifty-move"
    if "adjudication" in r: return "stopped by the match program"
    if "stalemate" in r: return "stalemate"
    if "insufficient" in r or "material" in r: return "bare material"
    return "other: " + reason

def band(moves):
    return "before move 40" if moves < 40 else "40 to 59" if moves < 60 else "60 and later"

def main():
    files = [l.split()[0] for l in open(sys.argv[1]) if l.strip()]
    me = sys.argv[2]
    res = collections.Counter(); kinds = {"me": collections.Counter(), "opp": collections.Counter()}
    by_opp = collections.defaultdict(collections.Counter); by_band = collections.defaultdict(collections.Counter)
    reach = {"me": collections.Counter(), "opp": collections.Counter()}
    reach_opp = collections.defaultdict(collections.Counter)
    games_opp = collections.Counter()
    stopped = {"me": collections.Counter(), "opp": collections.Counter()}
    early = collections.Counter(); n = 0
    lens = collections.defaultdict(list)
    for f in files:
        tags, plies, scores, reason = parse(f)
        w, b = tags.get("White", ""), tags.get("Black", "")
        if me not in (w, b): continue
        n += 1
        mine_white = (w == me)
        opp = b if mine_white else w
        games_opp[opp] += 1
        r = tags.get("Result", "*")
        my = "D" if r == "1/2-1/2" else ("W" if (r == "1-0") == mine_white else "L")
        res[my] += 1
        if my != "D": continue
        k = kind(reason)
        moves = (len(plies) + 1) // 2
        # the two sides' own printed scores, from their own view, in order
        side = {"me": [], "opp": []}
        for i, s in enumerate(scores):
            if s is None: continue
            white_ply = (i % 2 == 0)
            side["me" if white_ply == mine_white else "opp"].append(s)
        kinds["me"][k] += 1
        by_opp[opp][k] += 1
        by_band[band(moves)][k] += 1
        lens[k].append(moves)
        for who in ("me", "opp"):
            ss = side[who]
            if not ss: continue
            if k in ("repetition", "fifty-move"):
                if abs(ss[-1]) <= 0.10:
                    reach[who]["in reach"] += 1
                    if who == "me":
                        reach_opp[opp]["in reach"] += 1
                        if moves < 40: early["repetition or fifty-move before move 40, in reach"] += 1
                elif ss[-1] > 0.10: reach[who]["printed above +0.10"] += 1
                else: reach[who]["printed below -0.10"] += 1
            if k == "stopped by the match program":
                l8 = ss[-8:]
                if len(l8) == 8 and all(x == 0.0 for x in l8): stopped[who]["all eight exactly 0.00"] += 1
                elif any(x == 0.0 for x in l8): stopped[who]["some 0.00, some not"] += 1
                else: stopped[who]["none exactly 0.00"] += 1
        if k == "repetition" and moves < 40: early["repetition before move 40"] += 1
    d = res["D"]
    print(f"{me}: {n} games, W {res['W']} / D {d} / L {res['L']}")
    print("\n1. Her draws by the way they ended")
    for k, c in kinds["me"].most_common():
        ls = sorted(lens[k]); med = ls[len(ls)//2]
        print(f"   {k:32s} {c:4d}  {100*c/d:5.1f}% of draws   middle length {med} moves")
    print("   by opponent (draws; repetition / fifty-move / stopped / other):")
    for o in sorted(by_opp):
        c = by_opp[o]; t = sum(c.values())
        oth = t - c['repetition'] - c['fifty-move'] - c['stopped by the match program']
        print(f"     {o:22s} {t:4d} of {games_opp[o]} games: {c['repetition']} ({100*c['repetition']/t:.0f}%) / {c['fifty-move']} / {c['stopped by the match program']} ({100*c['stopped by the match program']/t:.0f}%) / {oth}")
    print("   by move number:")
    for bnd in ("before move 40", "40 to 59", "60 and later"):
        c = by_band[bnd]; t = sum(c.values())
        print(f"     {bnd:16s} {t:4d}: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
    print(f"   repetition draws before move 40: {early['repetition before move 40']} = {100*early['repetition before move 40']/d:.1f}% of draws")
    print("\n2. Reach (ended by repetition or the fifty-move rule, own last printed score within 0.10 of zero)")
    for who, label in (("me", me), ("opp", "her opponents")):
        c = reach[who]
        print(f"   {label:14s} in reach {c['in reach']} = {100*c['in reach']/n:.1f}% of the {n} games ; such draws with the last score above +0.10: {c['printed above +0.10']}, below -0.10: {c['printed below -0.10']}")
    print(f"   of hers, before move 40: {early['repetition or fifty-move before move 40, in reach']}")
    print("   hers by opponent: " + ", ".join(f"{o} {reach_opp[o]['in reach']} of {games_opp[o]} ({100*reach_opp[o]['in reach']/games_opp[o]:.0f}%)" for o in sorted(games_opp)))
    print("\n3. Draws stopped by the match program: the side's own last 8 printed scores")
    for who, label in (("me", me), ("opp", "her opponents")):
        c = stopped[who]; t = sum(c.values())
        if t:
            print(f"   {label:14s} " + ", ".join(f"{k} {v} ({100*v/t:.0f}%)" for k, v in c.most_common()) + f" ; of {t}")

main()
