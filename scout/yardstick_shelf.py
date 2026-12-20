#!/usr/bin/env python3
"""Method C on the shelf: the plan of matches and the reading (Scout, 20 December 2026).

Plan, rules and forecasts: scout/2026-12-20-3.md. A planning and reading
tool only: it changes nothing in the engine, the tests or the scripts.

    python3 scout/yardstick_shelf.py design <idea> <idea> ...

        The 16 matches for up to 15 ideas. The ideas are put in alphabetical
        order; idea number k (from 0) is bit k of the switch number. In each
        match side A has some ideas on and side B has exactly the others on.
        Printed for each match: the ideas on each side and both switch numbers.

    python3 scout/yardstick_shelf.py read <list file> <idea> <idea> ...

        <list file> has one line per finished match:  <match number 0-15> <result file>
        (a test-results/sprt-N.txt file; its "Ptnml(0-2)" line is used, side A
        being the file's first-named build), or
        <match number> ptnml <n0> <n1> <n2> <n3> <n4>.
        Prints each idea's reading, the picks (reading +0.5 or more), the
        combined estimate of the picked ideas with its margin, and the checks.

    python3 scout/yardstick_shelf.py simulate <number of ideas> <one idea's standard error>

        What the picking rule and the combined estimate do in made-up cases
        (20,000 tries each), so the rule's behaviour is known before the run.

How one idea is read: (1/16) x the sum over the matches of (+ or -) the
match's result, + where side A had the idea, - where side B had it. Every
game counts for every idea, so each idea is read with the margin of one test
of all 144,000 games. Columns of the table that carry no idea are read the
same way; they must read zero within their margin (a check on the margin
and on the ideas adding up).

Combined estimate: the picked ideas' readings are first pulled toward the
average of all the readings, by the amount the readings scatter beyond
their own noise (James and Stein 1961; Efron and Morris 1975; the margin
after Morris 1983), then added. Picking the best of several noisy readings
and adding them as they stand reads too high; this does not, or far less.
"""
import math, random, re, sys

COLS = [1, 2, 4, 8, 3, 5, 6, 9, 10, 12, 7, 11, 13, 14, 15]
PICK = 0.5


def h(r, c):
    return 1 if bin(r & c).count("1") % 2 == 0 else -1


def design(names):
    names = sorted(names)
    k = len(names)
    if not 1 <= k <= 15:
        sys.exit("1 to 15 ideas")
    print("Ideas in order (bit 0 first): " + ", ".join(f"{i}={n}" for i, n in enumerate(names)))
    print("match | side A has on | side B has on | switch number A | switch number B")
    for r in range(16):
        a = [i for i in range(k) if h(r, COLS[i]) == 1]
        b = [i for i in range(k) if h(r, COLS[i]) == -1]
        ma, mb = sum(1 << i for i in a), sum(1 << i for i in b)
        print(f"{r:2d} | {', '.join(names[i] for i in a) or '(none: main)'} | {', '.join(names[i] for i in b) or '(none: main)'} | {ma} | {mb}")
    # checks: every idea is on side A in 8 matches and side B in 8; any two ideas are together on a side in 8
    ok = all(sum(h(r, COLS[i]) for r in range(16)) == 0 for i in range(k)) and \
        all(sum(h(r, COLS[i]) * h(r, COLS[j]) for r in range(16)) == 0 for i in range(k) for j in range(i))
    mirrors = sum(1 for r in range(16) for q in range(r) if all(h(r, COLS[i]) == -h(q, COLS[i]) for i in range(k)))
    print(f"check: balanced and independent columns: {ok} ; matches that are another one with the sides swapped: {mirrors}")


def match_elo(n):
    tot = sum(n)
    xs = [0, 0.25, 0.5, 0.75, 1.0]
    mu = sum(x * c for x, c in zip(xs, n)) / tot
    var = sum(c * (x - mu) ** 2 for x, c in zip(xs, n)) / (tot - 1)
    se = math.sqrt(var / tot)
    elo = -400 * math.log10(1 / mu - 1)
    return elo, se * 400 / (math.log(10) * mu * (1 - mu)), tot


def shrink(x, v):
    """Readings pulled toward their average (equal variances v): average, the pull B, the pulled readings."""
    k = len(x)
    xb = sum(x) / k
    s = sum((t - xb) ** 2 for t in x)
    b = 1.0 if (k <= 3 or s <= 0) else min(1.0, (k - 3) * v / s)
    return xb, b, [xb + (1 - b) * (t - xb) for t in x]


def combined(x, v, pick):
    k = len(x)
    xb, b, th = shrink(x, v)
    m = len(pick)
    if m == 0:
        return 0.0, 0.0
    t = sum(th[i] for i in pick)
    var = m * v * (1 - b) + m * m * b * v / k
    if k > 3:
        var += (2 * b * b / (k - 3)) * sum(x[i] - xb for i in pick) ** 2
    return t, 1.96 * math.sqrt(var)


def chi2_95(df):
    # Wilson-Hilferty
    return df * (1 - 2 / (9 * df) + 1.645 * math.sqrt(2 / (9 * df))) ** 3


def read(path, names):
    names = sorted(names)
    k = len(names)
    y, se = {}, {}
    for line in open(path):
        t = line.split()
        if not t or t[0].startswith("#"):
            continue
        r = int(t[0])
        if t[1] == "ptnml":
            n = [int(v) for v in t[2:7]]
        else:
            m = re.search(r"Ptnml\(0-2\): \[(\d+), (\d+), (\d+), (\d+), (\d+)\]", open(t[1]).read())
            n = [int(v) for v in m.groups()]
        y[r], se[r], pairs = match_elo(n)
        print(f"match {r:2d}: {pairs} pairs, side A minus side B {y[r]:+6.2f} +/- {1.96 * se[r]:.2f}")
    if len(y) < 16:
        print(f"{len(y)} of 16 matches in: the ideas cannot be read apart until all 16 are in.")
        return
    v = sum(s * s for s in se.values()) / 256
    sd = math.sqrt(v)
    est = {c: sum(h(r, c) * y[r] for r in range(16)) / 16 for c in range(16)}
    x = [est[COLS[i]] for i in range(k)]
    xb, b, th = shrink(x, v)
    print(f"\nOne idea's margin: +/- {1.96 * sd:.2f}")
    print("idea | reading | pulled toward the average | picked")
    pick = [i for i in range(k) if x[i] >= PICK]
    for i in range(k):
        print(f"{names[i]:20s} | {x[i]:+6.2f} | {th[i]:+6.2f} | {'yes' if i in pick else 'no'}")
    print(f"average of the readings {xb:+.2f} ; pull toward it {100 * b:.0f}% (100% = the readings scatter no more than noise)")
    t, mg = combined(x, v, pick)
    naive = sum(x[i] for i in pick)
    print(f"\nPicked (reading {PICK:+.1f} or more): {len(pick)} of {k}: {', '.join(names[i] for i in pick) or 'none'}")
    print(f"Combined estimate of the picked ideas: {t:+.2f} +/- {mg:.2f}   (their readings simply added: {naive:+.2f})")
    print(f"Reads +4 or more with its margin clear of zero: {'YES' if (t >= 4 and t - mg > 0) else 'NO'}")
    allsum = sum(x)
    print(f"All {k} ideas together, readings added: {allsum:+.2f} +/- {1.96 * sd * math.sqrt(k):.2f} ; match 0 alone (all on against main): {y[0]:+.2f} +/- {1.96 * se[0]:.2f}")
    nulls = [0] + COLS[k:]
    q = sum((est[c] / sd) ** 2 for c in nulls)
    print(f"Check, the {len(nulls)} columns that carry no idea: " + ", ".join(f"{est[c]:+.2f}" for c in nulls)
          + f" ; sum of squares in margins' units {q:.1f} (95% of the time below {chi2_95(len(nulls)):.1f})")


def simulate(k, sig):
    v = sig * sig
    cases = {
        "all zero": lambda r: [0.0] * k,
        "all +0.3 (the December average)": lambda r: [0.3] * k,
        "spread around +0.3 (sd 0.7)": lambda r: [r.gauss(0.3, 0.7) for _ in range(k)],
        "three at +2, the rest zero": lambda r: [2.0] * 3 + [0.0] * (k - 3),
        "two at +2, two at -2, the rest zero": lambda r: [2.0, 2.0, -2.0, -2.0] + [0.0] * (k - 4),
        "five at +1, the rest zero": lambda r: [1.0] * 5 + [0.0] * (k - 5),
        "one at +4, the rest zero": lambda r: [4.0] + [0.0] * (k - 1),
        "every idea +1 to +4": lambda r: [r.uniform(1, 4) for _ in range(k)],
    }
    print(f"{k} ideas, one idea's standard error {sig} (margin +/- {1.96 * sig:.2f}), picked at {PICK:+.1f} or more, 20,000 tries each")
    print("case | ideas picked | true worth of the picked | combined estimate minus truth | readings simply added minus truth | truth inside the margin | reads +4 or more and clear of zero")
    for name, f in cases.items():
        rng = random.Random(1)
        n = 20000
        m_sum = tr_sum = eb = nv = cov = covn = yes = 0
        for _ in range(n):
            beta = f(rng)
            x = [bb + rng.gauss(0, sig) for bb in beta]
            pick = [i for i in range(k) if x[i] >= PICK]
            tr = sum(beta[i] for i in pick)
            t, mg = combined(x, v, pick)
            m_sum += len(pick); tr_sum += tr; eb += t - tr; nv += sum(x[i] for i in pick) - tr
            if pick:
                covn += 1; cov += abs(t - tr) <= mg
            yes += (t >= 4 and t - mg > 0)
        print(f"{name} | {m_sum / n:.1f} | {tr_sum / n:+.2f} | {eb / n:+.2f} | {nv / n:+.2f} | {100 * cov / max(1, covn):.0f}% | {100 * yes / n:.1f}%")


if __name__ == "__main__":
    a = sys.argv
    if len(a) >= 3 and a[1] == "design":
        design(a[2:])
    elif len(a) >= 4 and a[1] == "read":
        read(a[2], a[3:])
    elif len(a) == 4 and a[1] == "simulate":
        simulate(int(a[2]), float(a[3]))
    else:
        print(__doc__)
        sys.exit(1)
