#!/usr/bin/env python3
"""Two engines against the same opponents: who gets winning-size positions more often,
and who turns more of them into wins? (Scout, 24 December 2026; scout/2026-12-24-4.md.)

    python3 scout/two-engines.py <a Trinity build> <scores.jsonl> <list of game files> <name A> <name B> [resamples]

scores.jsonl: the referee engine's scores (scout/edge-keeping.py score). Names are the
first letters of the engines' names in the games. Prints A and B, then B minus A, with
95% ranges from resampling each engine's games. The splitting of the difference in games
won into its two parts takes the average of both orders. A measuring tool only.
"""
import importlib.util, json, os, random, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ek", os.path.join(HERE, "edge-keeping.py"))
ek = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ek)
WIN = 100


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))]


def shares(rows):
    n, r, w = len(rows), sum(a for a, _ in rows), sum(a and b for a, b in rows)
    won = sum(b for _, b in rows)
    return dict(reach=r / n, turn=w / r if r else None, both=w / n, won=won / n, n=n, r=r, w=w, all=won)


def main():
    engine, scores, lst, a, b = sys.argv[1:6]
    nboot = int(sys.argv[6]) if len(sys.argv) > 6 else 5000
    ref = {(r["file"], r["ply"]): r["cp"] for r in map(json.loads, open(scores)) if r["cp"] is not None}
    rows, gone = {a: [], b: []}, 0
    for g in ek.read_games(engine, [l.strip() for l in open(lst) if l.strip()]):
        for me in (a, b):
            side = 1 if g["white"].lower().startswith(me.lower()) else -1 if g["black"].lower().startswith(me.lower()) else 0
            if not side:
                continue
            reach = False
            for ply in ek.grid(g):
                cp = ref.get((g["file"], ply))
                if cp is None:
                    gone += 1
                    continue
                white = cp if g["white_first"] == (ply % 2 == 0) else -cp
                reach = reach or side * white >= WIN
            rows[me].append((reach, g["result"] == ("1-0" if side == 1 else "0-1")))
    print("positions without a score: %d" % gone)
    base = {e: shares(rows[e]) for e in rows}
    rng, boots = random.Random(3), []
    for _ in range(nboot):
        boots.append({e: shares([rng.choice(rows[e]) for _ in rows[e]]) for e in rows})
    for e in rows:
        s = base[e]
        f = lambda k: "%.0f%% (95%%: %.0f%% to %.0f%%)" % (100 * s[k], 100 * pct([x[e][k] for x in boots if x[e][k] is not None], .025),
                                                     100 * pct([x[e][k] for x in boots if x[e][k] is not None], .975))
        print("%-10s %d games, won %d ; reached winning size in %d: %s ; won %d of those %d: %s ; wins without a scored winning-size position: %d" % (
            e, s["n"], s["all"], s["r"], f("reach"), s["w"], s["r"], f("turn"), s["all"] - s["w"]))

    def line(label, fn):
        v = [x for x in (fn(z) for z in boots) if x is not None]
        print("%-52s %+5.1f points (95%%: %+.1f to %+.1f)" % (label, 100 * fn(base), 100 * pct(v, .025), 100 * pct(v, .975)))
    d = lambda k: (lambda z: None if z[a][k] is None or z[b][k] is None else z[b][k] - z[a][k])
    line("%s minus %s: reaches winning size" % (b, a), d("reach"))
    line("%s minus %s: wins it" % (b, a), d("turn"))
    line("%s minus %s: games won from winning size" % (b, a), d("both"))
    line("   of that, from reaching it more often", lambda z: None if None in (z[a]["turn"], z[b]["turn"]) else
         (z[b]["reach"] - z[a]["reach"]) * (z[a]["turn"] + z[b]["turn"]) / 2)
    line("   of that, from winning more of them", lambda z: None if None in (z[a]["turn"], z[b]["turn"]) else
         (z[b]["turn"] - z[a]["turn"]) * (z[a]["reach"] + z[b]["reach"]) / 2)


if __name__ == "__main__":
    if len(sys.argv) < 6:
        sys.exit(__doc__)
    main()
