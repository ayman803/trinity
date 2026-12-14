#!/usr/bin/env python3
"""Steepness: does an engine's score rise with its opponents' weakness as fast as other engines' scores do?
(Scout, 14 December 2026; used for scout/2026-12-14-3.md, part 2)

Reads saved copies of CCRL's "Engine Details" pages (one per engine: its
results against each opponent, with the opponent's rating). Results only;
no engine is run and no game is read.

For each engine it fits two numbers to its results by opponent:
    expected score = 1 / (1 + 10^(-k (d + c) / 400))
    d = the engine's rating minus the opponent's, c = its own offset,
    k = its steepness (1 = the textbook curve); a draw counts half.
A flat engine (k well below the others') scores close to 50% against
weaker and stronger opponents alike: it draws the games it should win.
Margins come from drawing the engine's games again at random.

    python3 scout/steepness.py <her page.html> <neighbour page.html> [...]

It is a measuring tool only: it changes nothing in the engine or the tests.
"""
import html, math, random, re, sys

sys.dont_write_bytecode = True
ROW = re.compile(r"(\d{4}) \+\d+ [−-]\d+ \(([+−-]?\d+)\) [\d.]+ [−-] [\d.]+ \(\+(\d+)[−-](\d+)=(\d+)\)")
HEAD = re.compile(r"\n ?([^\n]+?)(?: #[\d‑-]+)? +\((\d{4}) \+(\d+) [−-](\d+) ?\) Quote")
SETS = 2000


def page(path):
    t = open(path, encoding="utf-8", errors="replace").read()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    m = HEAD.search(t)
    if not m:
        raise ValueError("no engine heading in %s" % path)
    name, own = m.group(1).strip(), int(m.group(2))
    rows = []
    for r in ROW.finditer(t[m.end():]):
        opp, w, l, d = int(r.group(1)), int(r.group(3)), int(r.group(4)), int(r.group(5))
        rows.append((own - opp, w, d, l))
    return name, own, rows


def fit(cells, k_fixed=None):
    """cells: (d, games, points). Returns (k, c). Newton on logit E = a + b d."""
    a, b = 0.0, (k_fixed if k_fixed is not None else 1.0) * math.log(10) / 400
    for _ in range(60):
        ga = gb = haa = hab = hbb = 0.0
        for d, n, p in cells:
            e = 1 / (1 + math.exp(-(a + b * d)))
            r, v = p - n * e, n * e * (1 - e)
            ga += r
            gb += r * d
            haa += v
            hab += v * d
            hbb += v * d * d
        if k_fixed is not None:
            step = ga / haa
            a += step
            if abs(step) < 1e-10:
                break
            continue
        det = haa * hbb - hab * hab
        if det <= 0:
            return float("nan"), float("nan")
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        a, b = a + da, b + db
        if abs(da) + abs(db) * 100 < 1e-10:
            break
    return b * 400 / math.log(10), (a / b if b else float("nan"))


def cells_of(rows):
    return [(d, w + dr + l, w + 0.5 * dr) for d, w, dr, l in rows if w + dr + l]


def again(rows, rng):
    """One new set of the same number of games, drawn from the engine's own games."""
    flat, weights = [], []
    for i, (d, w, dr, l) in enumerate(rows):
        for pts, n in ((1.0, w), (0.5, dr), (0.0, l)):
            if n:
                flat.append((i, pts))
                weights.append(n)
    n = sum(weights)
    new = {}
    for i, pts in rng.choices(flat, weights=weights, k=n):
        g, p = new.get(i, (0, 0.0))
        new[i] = (g + 1, p + pts)
    return [(rows[i][0], g, p) for i, (g, p) in new.items()]


def measure(path, rng):
    name, own, rows = page(path)
    k, c = fit(cells_of(rows))
    ks = sorted(x for x in (fit(again(rows, rng))[0] for _ in range(SETS)) if x == x)
    lo, hi = ks[int(0.025 * len(ks))], ks[int(0.975 * len(ks)) - 1]
    n = sum(w + d + l for _, w, d, l in rows)
    pts = sum(w + 0.5 * d for _, w, d, l in rows)
    ds = [d for d, w, dr, l in rows for _ in range(w + dr + l)]
    mean = sum(ds) / n
    sd = (sum((x - mean) ** 2 for x in ds) / n) ** 0.5
    return dict(name=name, own=own, rows=rows, k=k, c=c, lo=lo, hi=hi, se=(hi - lo) / 3.92, games=n,
                score=pts / n, draws=sum(d for _, w, d, l in rows) / n, spread=sd, ks=ks)


def main(paths):
    rng = random.Random(14122026)
    her = measure(paths[0], rng)
    others = [measure(p, rng) for p in paths[1:]]
    print("%-36s %5s %6s %6s %7s  %-22s %s" % ("engine", "games", "score", "draws", "spread", "steepness k (95%)", "offset c"))
    for e in sorted([her] + others, key=lambda e: -e["k"]):
        print("%-36s %5d %5.1f%% %5.1f%% %7.0f  %5.2f (%5.2f to %5.2f)    %+5.0f%s" % (
            e["name"][:36], e["games"], 100 * e["score"], 100 * e["draws"], e["spread"], e["k"], e["lo"], e["hi"], e["c"],
            "   <-- her" if e is her else ""))
    ko = [e["k"] for e in others]
    mean = sum(ko) / len(ko)
    var = sum((x - mean) ** 2 for x in ko) / (len(ko) - 1)
    noise = sum(e["se"] ** 2 for e in others) / len(others)
    print("\n(spread = how far its opponents' ratings lie from its own on average, as a standard deviation, in Elo)")
    print("her neighbours (%d): average k %.3f; standard deviation %.3f, of which their own sampling noise explains about %.3f" % (
        len(ko), mean, var ** 0.5, noise ** 0.5))
    print("her k %.3f (%.3f to %.3f); her k as a share of her neighbours' average: %.2f (%.2f to %.2f)" % (
        her["k"], her["lo"], her["hi"], her["k"] / mean, her["lo"] / mean, her["hi"] / mean))
    place = 1 + sum(1 for x in ko if x > her["k"])
    print("her place by steepness: %d of %d (1 = steepest)" % (place, len(ko) + 1))
    verdict = "FLAT: her whole range lies below her neighbours' average" if her["hi"] < mean else (
        "steeper than her neighbours' average, whole range" if her["lo"] > mean else "not shown: her range includes her neighbours' average")
    print("rule: " + verdict)
    # her score by band, against the neighbours' average curve (her own offset refitted at their k)
    cells = cells_of(her["rows"])
    _, c_at = fit(cells, k_fixed=mean)
    print("\nher results by opponent rating (d = her rating minus the opponent's):")
    print("%-34s %5s %7s %9s %10s %9s" % ("band", "games", "W/D/L", "her score", "avg curve", "her curve"))
    for title, keep in (("opponents 50 or more above her", lambda d: d <= -50), ("opponents within 50", lambda d: -50 < d < 50),
                        ("opponents 50 or more below her", lambda d: d >= 50)):
        rs = [r for r in her["rows"] if keep(r[0])]
        n = sum(w + d + l for _, w, d, l in rs)
        if not n:
            print("%-34s %5d" % (title, 0))
            continue
        w, dr, l = sum(r[1] for r in rs), sum(r[2] for r in rs), sum(r[3] for r in rs)
        exp = lambda k, c: sum((x[1] + x[2] + x[3]) / (1 + 10 ** (-k * (x[0] + c) / 400)) for x in rs) / n
        print("%-34s %5d %7s %8.1f%% %9.1f%% %8.1f%%" % (title, n, "%d/%d/%d" % (w, dr, l), 100 * (w + 0.5 * dr) / n,
                                                       100 * exp(mean, c_at), 100 * exp(her["k"], her["c"])))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1:])
