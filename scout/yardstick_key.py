#!/usr/bin/env python3
"""Stage 2 of the faster-yardstick challenge: the short-game yardstick (method A) on the answer key.

Plan and pass rule: scout/2026-12-20-2.md (sections 3b and 4). A measuring
tool only: it changes nothing in the engine, the tests or the scripts.

    python3 scout/yardstick_key.py run <built.txt> <bin dir> <speed bin dir> <out dir> <nodes> <hash> <pairs> <jitter> <items> [workers=3] [core=3] [speedbook=<file>] [lane=speed|games]

        For each item of the list in the plan file, in order:
        1. speed: the change's build against its base, same positions, 180,000
           nodes each, both on one processor core taking turns
           (scout/yardstick.py speed, 12 to 60 rounds, on until the ratio's 95%
           margin is 0.003 or less). <speed bin dir> holds the builds used for
           this (plain AVX2 code, like the full test's machines).
        2. games: <pairs> openings twice each at a fixed number of nodes; the base
           gets <nodes>, the change gets <nodes> times its speed ratio (the full
           test gives both the same time, so the faster build searches more).
        <built.txt> lists, for each item, the commit of the change and of its base
        (written when the builds were checked against the result files' bench
        numbers); binaries are <bin dir>/<commit>. <items> is like 1-20.
        Results: <out dir>/NN.speed.txt and <out dir>/NN.jsonl. Resumable.
        lane=speed does step 1 only for every item, lane=games does step 2 only
        and waits for an item's speed file if it is not there yet: the two can
        then run side by side (speed on its one core, games on the others). The
        measurements are the same ones either way.

    python3 scout/yardstick_key.py table <out dir> <own Elo per doubling> <own Elo per full-test Elo>

        The readings next to the full tests' results, and the pass rule's
        direction and order counts. The two numbers come from stage 1's time
        doses (fixed before stage 2).
"""
import math, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "2026-12-20-2.md")
PLAN = os.environ.get("YARD_PLAN", PLAN)   # added 22 December: another list in the same table format (scout/2026-12-22.md, section 6)
sys.path.insert(0, HERE)
import yardstick as ys


def key_items():
    """The primary list, read from the plan file's own table: number, name, Elo, margin."""
    items = []
    for line in open(PLAN):
        m = re.match(r"^\| (\d+) \| (\S+) .*\| ([+-]\d+\.\d+) \+/- (\d+\.\d+) \|\s*$", line)
        if m:
            items.append((int(m.group(1)), m.group(2), float(m.group(3)), float(m.group(4))))
    return items


def built(path):
    out = {}
    for line in open(path):
        m = re.match(r"^(\d+)-\S+ \| dev ([0-9a-f]{40}) .* ok \| base ([0-9a-f]{40}) .* ok", line)
        if m:
            out[int(m.group(1))] = (m.group(2), m.group(3))
    return out


def span(text):
    a, b = (text.split("-") + [text])[:2]
    return range(int(a), int(b) + 1)


def read_speed(path):
    if not os.path.exists(path):
        return None
    for line in open(path):
        m = re.match(r"^SPEED A/B ([\d.]+) \+/- ([\d.]+)", line)
        if m:
            return float(m.group(1)), float(m.group(2))
    return None


def run(argv):
    bt, bindir, spdir, out = argv[0], argv[1], argv[2], argv[3]
    nodes, hash_mb, pairs, jitter, want = int(argv[4]), argv[5], int(argv[6]), argv[7], span(argv[8])
    workers, core, book, lane = "3", "3", None, "both"
    for a in argv[9:]:
        if a.startswith("workers="):
            workers = a[8:]
        elif a.startswith("core="):
            core = a[5:]
        elif a.startswith("speedbook="):
            book = a[10:]
        elif a.startswith("lane="):
            lane = a[5:]
    if lane not in ("both", "speed", "games"):
        sys.exit("lane must be speed or games")
    os.makedirs(out, exist_ok=True)
    shas = built(bt)
    me = os.path.join(HERE, "yardstick.py")
    for num, name, elo, margin in key_items():
        if num not in want:
            continue
        if num not in shas:
            print(f"{num:02d} {name}: not built, skipped", flush=True)
            continue
        dev, base = shas[num]
        sp = os.path.join(out, f"{num:02d}.speed.txt")
        if read_speed(sp) is None and lane == "games":
            while read_speed(sp) is None:      # the speed lane is still measuring this item
                time.sleep(30)
        if read_speed(sp) is None:
            env = dict(os.environ, YARD_SPEED_CORE=core)
            if book:
                env["YARD_SPEED_BOOK"] = book
            part = sp + ".part"                # the finished file appears in one step
            with open(part, "w") as f:
                subprocess.run([sys.executable, me, "speed", os.path.join(spdir, dev), os.path.join(spdir, base),
                                "180000", "100", "12-60@0.003"], stdout=f, env=env, check=True)
            os.replace(part, sp)
        ratio, rm = read_speed(sp)
        if lane == "speed":
            print(f"{num:02d} {name}: speed {ratio:.4f} +/- {rm:.4f}", flush=True)
            continue
        a = f"{os.path.join(bindir, dev)}:{round(nodes * ratio)}:Hash={hash_mb}"
        b = f"{os.path.join(bindir, base)}:{nodes}:Hash={hash_mb}"
        log = os.path.join(out, f"{num:02d}.log")
        with open(log, "a") as f:
            subprocess.run([sys.executable, me, "match", os.path.join(out, f"{num:02d}.jsonl"), str(pairs), str(9000 + num),
                            a, b, f"jitter={jitter}", f"workers={workers}"], stdout=f, check=True)
        print(f"{num:02d} {name}: speed {ratio:.4f} ; " + ys.summary(list(ys.read_rows(os.path.join(out, f'{num:02d}.jsonl')).values())), flush=True)
    print("KEYSPEEDDONE" if lane == "speed" else "KEYRUNDONE", flush=True)


def table(argv):
    out, slope, k = argv[0], float(argv[1]), float(argv[2])
    rows = []
    for num, name, elo, margin in key_items():
        p = os.path.join(out, f"{num:02d}.jsonl")
        sp = read_speed(os.path.join(out, f"{num:02d}.speed.txt"))
        if not os.path.exists(p) or sp is None:
            continue
        s = ys.stats(list(ys.read_rows(p).values()))
        # the speed ratio's own uncertainty, as Elo, joins the games' margin
        e_speed = slope * math.log2(1 + sp[1])
        own_m = math.sqrt(s["err"] ** 2 + e_speed ** 2)
        rows.append(dict(num=num, name=name, full=elo, fm=margin, speed=sp[0], se=sp[1], own=s["elo"], om=own_m,
                         y=s["elo"] / k, ym=own_m / k, pairs=s["pairs"], w=s["w"], l=s["l"], d=s["d"], penta=s["penta"]))
    print(" #  change                full test        speed ratio       own Elo           as full-test Elo   pairs  W / L / D")
    for r in rows:
        print(f"{r['num']:2d}  {r['name']:20s} {r['full']:+7.2f} +/- {r['fm']:.2f}  {r['speed']:.4f} +/- {r['se']:.4f}  "
              f"{r['own']:+7.2f} +/- {r['om']:.2f}  {r['y']:+7.2f} +/- {r['ym']:.2f}   {r['pairs']:5d}  {r['w']} / {r['l']} / {r['d']}")
    known = [r for r in rows if abs(r["full"]) >= 1.5 * r["fm"]]
    ok = [r for r in known if (r["own"] > 0) == (r["full"] > 0)]
    print(f"\nRule 1, direction: {len(ok)} of {len(known)} items with a known direction read with the same sign"
          + ("" if len(ok) == len(known) else " ; wrong: " + ", ".join(r["name"] for r in known if r not in ok)))
    n_pairs = n_ok = 0
    wrong = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i], rows[j]
            if abs(a["full"] - b["full"]) > 1.5 * math.sqrt(a["fm"] ** 2 + b["fm"] ** 2):
                n_pairs += 1
                if (a["own"] > b["own"]) == (a["full"] > b["full"]):
                    n_ok += 1
                else:
                    wrong.append(f"{a['name']} / {b['name']}")
    print(f"Rule 2, order: {n_ok} of {n_pairs} pairs of items in a known order are ordered the same"
          + ("" if not wrong else " ; wrong: " + ", ".join(wrong)))
    if len(rows) >= 3:
        def ranks(v):
            o = sorted(range(len(v)), key=lambda i: v[i])
            r = [0] * len(v)
            for pos, i in enumerate(o):
                r[i] = pos
            return r
        ra, rb = ranks([r["full"] for r in rows]), ranks([r["own"] for r in rows])
        n = len(rows)
        rho = 1 - 6 * sum((x - y) ** 2 for x, y in zip(ra, rb)) / (n * (n * n - 1))
        inside = sum(1 for r in rows if abs(r["y"] - r["full"]) <= math.sqrt(r["ym"] ** 2 + r["fm"] ** 2))
        print(f"Rank agreement over {n} items (Spearman): {rho:+.2f}")
        print(f"Size: {inside} of {n} readings within the two margins combined of the full test's result (about 95% expected of a perfect yardstick)")


if __name__ == "__main__":
    if len(sys.argv) >= 11 and sys.argv[1] == "run":
        run(sys.argv[2:])
    elif len(sys.argv) == 5 and sys.argv[1] == "table":
        table(sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(1)
