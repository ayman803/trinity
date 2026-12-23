#!/usr/bin/env python3
"""Read same-openings pairs of calibration runs game by game (23 December 2026).

    python3 measure/pair_read.py <base file> <candidate file> [<base file> <candidate file> ...]

Each file is a calibration result written with fixed openings (it has
"By round" lines: scripts/calibrate.ps1 -SameOpenings or -Seed). The two
files of a pair must name the same openings number. For every opponent and
round both builds played the same opening as White and as Black, so the two
games of a round are compared build against build.

Printed: the candidate's score minus the base's as Elo, by opponent and in
total, with two margins (95%):
  - "apart": the usual one, each run's games counted as its own sample;
  - "paired": from the round-by-round differences, which drops the part of
    the luck the two runs share. It is the smaller one when the same
    openings do help, and it is the honest one for runs on the same
    openings. Both are shown so that the gain from pairing can be seen.
A reading tool only: it changes nothing.
"""
import math, re, sys

POINTS = {"W": 1.0, "D": 0.5, "L": 0.0}


def read(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    seed = re.search(r"^Openings: number (\d+)", text, re.M)
    out, opp = {}, None
    for line in text.splitlines():
        m = re.match(r"vs ([^\s:]+)", line)
        if m:
            opp = m.group(1)
            continue
        m = re.match(r"\s+By round[^:]*:\s*(.*)$", line)
        if m and opp:
            out[opp] = m.group(1).split()
            opp = None
    return (seed.group(1) if seed else None), out


def elo(p):
    return -400 * math.log10(1 / p - 1)


def slope(p):
    return 400 / math.log(10) / (p * (1 - p))


def main(args):
    if len(args) < 2 or len(args) % 2:
        sys.exit(__doc__)
    per_opp = {}
    for i in range(0, len(args), 2):
        sb, base = read(args[i])
        sc, cand = read(args[i + 1])
        if not base or not cand:
            sys.exit(f"no 'By round' lines in {args[i] if not base else args[i + 1]}: not a run on fixed openings")
        if sb != sc:
            sys.exit(f"{args[i]} and {args[i + 1]} have different openings numbers ({sb}, {sc}): not a pair")
        for opp in base:
            if opp not in cand:
                continue
            for rb, rc in zip(base[opp], cand[opp]):
                if "-" in rb or "-" in rc or len(rb) != 2 or len(rc) != 2:
                    continue  # a round one of the runs did not finish
                per_opp.setdefault(opp, []).append((sum(POINTS[x] for x in rb), sum(POINTS[x] for x in rc)))
    rows = list(per_opp.items()) + [("ALL", [x for v in per_opp.values() for x in v])]
    print("opponent | rounds | base score | candidate score | difference (Elo) | margin apart | margin paired")
    for opp, rounds in rows:
        n = len(rounds)
        if n < 2:
            continue
        pb = sum(b for b, _ in rounds) / (2 * n)
        pc = sum(c for _, c in rounds) / (2 * n)
        if not (0 < pb < 1 and 0 < pc < 1):
            print(f"{opp} | {n} | {100 * pb:.1f}% | {100 * pc:.1f}% | (a side scored everything or nothing)")
            continue
        # per-round score (two games), as a share of 1
        vb = sum((b / 2 - pb) ** 2 for b, _ in rounds) / (n - 1)
        vc = sum((c / 2 - pc) ** 2 for _, c in rounds) / (n - 1)
        d = [c / 2 - b / 2 for b, c in rounds]
        md = sum(d) / n
        vd = sum((x - md) ** 2 for x in d) / (n - 1)
        diff = elo(pc) - elo(pb)
        s = slope((pb + pc) / 2)
        apart = 1.96 * s * math.sqrt(vb / n + vc / n)
        paired = 1.96 * s * math.sqrt(vd / n)
        print(f"{opp} | {n} | {100 * pb:.2f}% | {100 * pc:.2f}% | {diff:+.1f} | +/- {apart:.1f} | +/- {paired:.1f}")


if __name__ == "__main__":
    main(sys.argv[1:])
