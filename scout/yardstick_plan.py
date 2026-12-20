#!/usr/bin/env python3
"""Many changes in one test (method C of the faster-yardstick challenge;
Scout, 20 December 2026; plan in scout/2026-12-20-2.md).

The idea is the factorial experiment (R. A. Fisher, "The Design of
Experiments", 1935) on a balanced two-level table (R. Plackett and J.
Burman, Biometrika 33, 1946; here a 16-row Hadamard table): every change
gets an on/off switch; in each match side A has a chosen half of the
changes on and side B has exactly the others on. Every game then carries
information on every change, and each change's effect comes out with the
margin a test of it alone would have with all the games.

  design                         print the sixteen matches
  run <dir> <pairs> <seed>       play the sixteen matches (<pairs> each)
  singles <dir> <pairs> <seed>   each change alone against the default, and all together
  read <dir>                     the effects by the plan, against the one-at-a-time runs

The trial's switches are settings of the tuning build of main (cargo
feature "tune") and one time dose; they stand in for real ideas. Edit
FACTORS, ENGINE and NODES for another trial. A measuring tool only.
"""
import json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.environ.get("YS_ENGINE", "/tmp/claude-0/s/133732970674/scratchpad/yard/bin/main-tune")
NODES = int(os.environ.get("YS_NODES", "10000"))
HASH = os.environ.get("YS_HASH", "1")

# name, options when ON, node factor when ON
FACTORS = [
    ("rfp115", {"RFP_MARGIN": 115}, 1.0),
    ("lmp250", {"LMP_BASE": 250}, 1.0),
    ("fut120", {"FUT_BASE": 120, "FUT_MUL": 140}, 1.0),
    ("lmrdiv180", {"LMR_QUIET_DIV": 180}, 1.0),
    ("seeq45", {"SEE_QUIET": 45}, 1.0),
    ("nmp130", {"NMP_EVAL_DIV": 130}, 1.0),
    ("scale100", {"EVAL_SCALE": 100}, 1.0),
    ("time90", {}, 0.9),
]
COLS = [1, 2, 4, 8, 3, 5, 6, 9]  # eight balanced columns of the 16-row table; no match is another one with the sides swapped


def sign(row, col):
    return -1 if bin(row & col).count("1") % 2 else 1


def side(on):
    opts = {"Hash": HASH}
    nodes = float(NODES)
    for k, (name, o, nf) in enumerate(FACTORS):
        if on[k]:
            opts.update(o)
            nodes *= nf
    return f"{ENGINE}:{int(round(nodes))}:" + ",".join(f"{k}={v}" for k, v in opts.items())


def matches():
    out = []
    for r in range(16):
        s = [sign(r, c) for c in COLS]
        out.append((r, s, side([x > 0 for x in s]), side([x < 0 for x in s])))
    return out


def play(path, pairs, seed, a, b):
    subprocess.run([sys.executable, os.path.join(HERE, "yardstick.py"), "match", path, str(pairs), str(seed), a, b],
                   stdout=open(path.replace(".jsonl", ".log"), "a"), check=True)


def stats(path):
    rows = []
    for l in open(path):
        try:
            rows.append(json.loads(l))
        except Exception:
            pass
    n = len(rows)
    ps = [(r["a1"] + r["a2"]) / 2 for r in rows]
    mu = sum(ps) / n
    var = sum((x - mu) ** 2 for x in ps) / (n - 1)
    se = math.sqrt(var / n)
    g = [r["a1"] for r in rows] + [r["a2"] for r in rows]
    w, l = sum(1 for x in g if x == 1.0), sum(1 for x in g if x == 0.0)
    elo = -400 * math.log10(1 / mu - 1)
    see = se * 400 / (math.log(10) * mu * (1 - mu))
    return dict(n=n, w=w, l=l, d=len(g) - w - l, mu=mu, elo=elo, se=see)


def main():
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "design":
        for r, s, a, b in matches():
            print(r, "".join("+" if x > 0 else "-" for x in s), "| A", a.split(":", 1)[1], "| B", b.split(":", 1)[1])
    elif c == "run":
        d, pairs, seed = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
        os.makedirs(d, exist_ok=True)
        for r, s, a, b in matches():
            play(os.path.join(d, f"plan{r:02d}.jsonl"), pairs, seed + r, a, b)
        print("PLANDONE")
    elif c == "singles":
        d, pairs, seed = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
        os.makedirs(d, exist_ok=True)
        off = [False] * len(FACTORS)
        for k, (name, o, nf) in enumerate(FACTORS):
            on = list(off)
            on[k] = True
            play(os.path.join(d, f"single-{name}.jsonl"), pairs, seed + 100 + k, side(on), side(off))
        play(os.path.join(d, "single-all.jsonl"), pairs, seed + 200, side([True] * len(FACTORS)), side(off))
        print("SINGLESDONE")
    elif c == "read":
        d = sys.argv[2]
        ms = matches()
        y = [stats(os.path.join(d, f"plan{r:02d}.jsonl")) for r, _, _, _ in ms]
        tot = sum(m["n"] for m in y)
        print(f"plan: 16 matches, {tot} pairs ({2 * tot} games)")
        for (r, s, a, b), m in zip(ms, y):
            print(f"  match {r:2d} {''.join('+' if x > 0 else '-' for x in s)}: {m['n']} pairs W{m['w']} L{m['l']} D{m['d']} {m['elo']:+7.2f} +/- {1.96 * m['se']:.2f}")
        K = len(FACTORS)
        beta = [sum(ms[j][1][k] * y[j]["elo"] for j in range(16)) / 16 for k in range(K)]
        se_b = math.sqrt(sum(m["se"] ** 2 for m in y)) / 16
        chi = sum(((y[j]["elo"] - sum(ms[j][1][k] * beta[k] for k in range(K))) / y[j]["se"]) ** 2 for j in range(16))
        print(f"  what the plan leaves unexplained: {chi:.1f} (16 matches, {K} effects; the 95% point for {16 - K} is "
              f"{ {8: 15.5, 9: 16.9, 10: 18.3}.get(16 - K, float('nan')) })")
        zsum, n_single = 0.0, None
        print("change | by the plan | alone | difference in standard errors")
        for k, (name, o, nf) in enumerate(FACTORS):
            p = os.path.join(d, f"single-{name}.jsonl")
            if os.path.exists(p):
                s1 = stats(p)
                z = (beta[k] - s1["elo"]) / math.sqrt(se_b ** 2 + s1["se"] ** 2)
                zsum += z * z
                n_single = s1["n"]
                print(f"  {name:10s} | {beta[k]:+7.2f} +/- {1.96 * se_b:.2f} | {s1['elo']:+7.2f} +/- {1.96 * s1['se']:.2f} ({s1['n']} pairs, W{s1['w']} L{s1['l']} D{s1['d']}) | {z:+.2f}")
            else:
                print(f"  {name:10s} | {beta[k]:+7.2f} +/- {1.96 * se_b:.2f} | not run")
        print(f"  agreement: sum of squares {zsum:.1f} (95% point for {K}: 15.5)")
        p = os.path.join(d, "single-all.jsonl")
        if os.path.exists(p):
            sa = stats(p)
            tot_b = sum(beta)
            se_t = se_b * math.sqrt(K)
            print(f"  all together: sum of the plan's effects {tot_b:+.2f} +/- {1.96 * se_t:.2f} ; measured {sa['elo']:+.2f} +/- {1.96 * sa['se']:.2f} "
                  f"({sa['n']} pairs, W{sa['w']} L{sa['l']} D{sa['d']})")
        if n_single:
            print(f"  margin by the plan {1.96 * se_b:.2f} with {tot} pairs in all; a run alone had {n_single} pairs")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
