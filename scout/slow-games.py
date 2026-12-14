#!/usr/bin/env python3
"""Her slow-clock calibration games, whole (Scout, 14 December 2026).

Reads tools/net/data/calibration-slow-games.pgn (published by the PC's
Export-Sides: the complete 40/300 games of main against the rated
engines, each with a Source tag, every move with its printed score, depth
and seconds, and the match program's note on how the game ended).

  sides   positions of these games in the format of calibration-sides.txt,
          so that scout/sides-check.py and scout/sides-null.py read them as
          they read the fast games: 18 to 25 pieces, from ply 16, every Nth
          ply of each game (default 6; the first one shifts with the game's
          number so that not every game is cut at the same ply).

          python3 scout/slow-games.py sides <a Trinity build> <games.pgn> <out sides.txt> [N] [--skip <part of a Source name>]...

  ends    game by game: who held a lasting lead by the referee (two or more
          of the scored positions with the same side ahead by 0.5 or more,
          none with the other side ahead), how the game ended (won, lost;
          drawn by fifty moves, by repetition, by bare material or
          stalemate, or stopped as a draw by the match program), and how
          many of the leader's moves after the lead were part of a stretch
          of five or more moves in a row with the very same printed score.
          She against her opponents, all together and one by one.

          python3 scout/slow-games.py ends <a Trinity build> <games.pgn> <sides.txt> <referee scores.jsonl> [--skip ...]

The Trinity build is used only to list legal moves and to print positions.
The referee's scores come from scout/sides-check.py score. A measuring
tool only: it changes nothing in the engine or the tests.
"""
import collections, importlib.util, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tp", os.path.join(HERE, "table-pressure.py"))
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)

SCORE = re.compile(r"^\{\s*([+-]?(?:M\d+|\d+\.\d+))/(\d+)\s+([\d.]+)s")


def fen_of(helper, moves):
    helper.send("position startpos" + (" moves " + " ".join(moves) if moves else ""))
    helper.send("d")
    fen = None
    while True:
        l = helper.p.stdout.readline()
        if l.startswith("FEN: "):
            fen = l[5:].strip()
        if l.startswith("Key: "):
            return fen


def games_of(path, helper, skip=()):
    """Every game: tags, moves (engine notation), printed score of each move (pawns, mover's side; None for book and mate scores), FEN before each move and after the last."""
    text = open(path, encoding="utf-8", errors="replace").read()
    out = []
    for n, chunk in enumerate(re.split(r"\n\n(?=\[Event )", text.strip())):
        head, _, body = chunk.partition("\n\n")
        tags = dict(re.findall(r'\[(\w+) "([^"]*)"\]', head))
        src = tags.get("Source", "")
        if any(s in src for s in skip):
            continue
        tri_white = tags.get("White", "").lower().startswith("trinity")
        opp = (tags.get("Black") if tri_white else tags.get("White")) or "?"
        res = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(tags.get("Result"))
        if res is None:
            continue
        bd, moves, printed, fens, why = tp.Board(), [], [], [], ""
        try:
            for tok in re.findall(r"\{[^}]*\}|[^\s{}]+", body):
                if tok.startswith("{"):
                    m = SCORE.match(tok)
                    if moves and len(printed) == len(moves) - 1:
                        v = None
                        if m and not m.group(1).lstrip("+-").startswith("M") and "book" not in tok:
                            v = float(m.group(1))
                        printed.append(v)
                    if "," in tok:
                        why = tok.split(",", 1)[1].strip(" }")
                    continue
                tok = re.sub(r"^\d+\.+", "", tok)
                if not tok or tok in ("1-0", "0-1", "1/2-1/2", "*"):
                    continue
                if len(printed) < len(moves):
                    printed.append(None)
                fens.append(fen_of(helper, moves))
                u = tp.to_uci(tok, bd, helper.legal(moves))
                bd.push(u)
                moves.append(u)
        except Exception as ex:
            print("left out game %d of %s: %s" % (n + 1, src, ex), file=sys.stderr)
            continue
        while len(printed) < len(moves):
            printed.append(None)
        fens.append(fen_of(helper, moves))
        out.append(dict(n=n + 1, source=src, tri_white=tri_white, opp=opp.split()[0], res_white=res, moves=moves, printed=printed, fens=fens, why=why,
                        clock=tags.get("TimeControl", "?")))
    return out


def pieces(fen):
    return sum(c.isalpha() for c in fen.split()[0])


def args_and_skips(args):
    skip, rest, i = [], [], 0
    while i < len(args):
        if args[i] == "--skip":
            skip.append(args[i + 1])
            i += 2
        else:
            rest.append(args[i])
            i += 1
    return rest, skip


def open_helper(path):
    h = tp.Engine(path)
    h.send("uci")
    h.ready()
    return h


def numbering(games):
    """File numbers by Source name, game numbers within a file, as calibration-sides.txt has them."""
    srcs = sorted(set(g["source"] for g in games))
    fno = {s: k + 1 for k, s in enumerate(srcs)}
    cnt = collections.Counter()
    for g in games:
        cnt[g["source"]] += 1
        g["id"] = "%d.%d" % (fno[g["source"]], cnt[g["source"]])
    return srcs, fno, cnt


def sides(args):
    args, skip = args_and_skips(args)
    engine, pgn, out = args[0], args[1], args[2]
    every = int(args[3]) if len(args) > 3 else 6
    h = open_helper(engine)
    games = games_of(pgn, h, skip)
    h.send("quit")
    srcs, fno, cnt = numbering(games)
    rows = []
    for k, g in enumerate(games):
        first = 16 + k % every
        for ply in range(first, len(g["moves"]), every):
            f = g["fens"][ply]
            if 18 <= pieces(f) <= 25:
                rows.append("%s ; %g ; %s ; %s ; %s" % (f, g["res_white"], "w" if g["tri_white"] else "b", g["opp"], g["id"]))
    with open(out, "w") as o:
        o.write("# <FEN> ; <White's result> ; <Trinity's colour> ; <opponent> ; <file>.<game>\n")
        o.write("# %d positions with 18 to 25 pieces, from ply 16 on, every %dth ply; %d games\n" % (len(rows), every, len(games)))
        for s in srcs:
            o.write("# file %d: %s ; %d games ; time control %s\n" % (fno[s], s, cnt[s], next(g["clock"] for g in games if g["source"] == s)))
        o.write("\n".join(rows) + "\n")
    print("%d games, %d positions written to %s" % (len(games), len(rows), out))


def kind_of_end(g):
    w = g["why"].lower()
    if g["res_white"] != 0.5:
        return "decisive"
    if "fifty" in w:
        return "fifty moves"
    if "repetition" in w:
        return "repetition"
    if "material" in w or "stalemate" in w:
        return "material or stalemate"
    return "stopped as drawn"


def ends(args):
    args, skip = args_and_skips(args)
    engine, pgn, sidesf, reff = args[0], args[1], args[2], args[3]
    h = open_helper(engine)
    games = games_of(pgn, h, skip)
    h.send("quit")
    numbering(games)
    ref = {}
    for l in open(reff):
        try:
            d = json.loads(l)
            if d["cp"] is not None:
                ref[d["fen"]] = d["cp"]
        except Exception:
            pass
    scored = collections.defaultdict(list)                  # game id -> (fen, referee lead from Trinity's side)
    for l in open(sidesf):
        if l.startswith("#") or not l.strip():
            continue
        p = [x.strip() for x in l.split(";")]
        if p[0] in ref:
            stm_white = p[0].split()[1] == "w"
            scored[p[4]].append((p[0], ref[p[0]] / 100.0 * (1 if stm_white == (p[2] == "w") else -1)))
    kinds = ("fifty moves", "repetition", "material or stalemate", "stopped as drawn")
    rows = []
    for g in games:
        sc = scored.get(g["id"], [])
        leads = [x[1] for x in sc]
        who = None
        if sum(l >= 0.5 for l in leads) >= 2 and not any(l <= -0.5 for l in leads):
            who = "T"
        elif sum(l <= -0.5 for l in leads) >= 2 and not any(l >= 0.5 for l in leads):
            who = "O"
        if who is None:
            continue
        size = sum(abs(l) for l in leads if abs(l) >= 0.5) / sum(abs(l) >= 0.5 for l in leads)
        leader_white = g["tri_white"] if who == "T" else not g["tri_white"]
        first = min(g["fens"].index(f) for f, l in sc if (l >= 0.5 if who == "T" else l <= -0.5))
        own = [g["printed"][i] for i in range(first, len(g["moves"])) if (i % 2 == 0) == leader_white]
        frozen, k = 0, 0
        while k < len(own):
            j = k
            while own[k] is not None and abs(own[k]) >= 0.30 and j + 1 < len(own) and own[j + 1] == own[k]:
                j += 1
            if j - k + 1 >= 5:
                frozen += j - k + 1
            k = j + 1
        res = g["res_white"] if leader_white else 1 - g["res_white"]
        rows.append(dict(who=who, opp=g["opp"], res=res, end=kind_of_end(g), size=size, own=len(own), frozen=frozen))
    print("%d games read; %d with two or more scored positions; %d with a lasting lead" % (len(games), sum(len(v) >= 2 for v in scored.values()), len(rows)))

    def line(sub, name):
        n = len(sub)
        if not n:
            return "%-26s none" % name
        w = sum(r["res"] == 1 for r in sub)
        l = sum(r["res"] == 0 for r in sub)
        t = "%-26s %4d games: won %3d (%.0f%%), lost %d, drawn %3d" % (name, n, w, 100 * w / n, l, n - w - l)
        t += " [" + ", ".join("%s %d" % (k, sum(r["end"] == k for r in sub)) for k in kinds) + "]"
        own = sum(r["own"] for r in sub)
        t += " ; frozen moves %d of %d (%.1f%%), games with a frozen stretch %d" % (sum(r["frozen"] for r in sub), own, 100 * sum(r["frozen"] for r in sub) / max(1, own), sum(r["frozen"] > 0 for r in sub))
        return t

    for band, lo, hi in (("any lasting lead of 0.5 or more", 0.5, 99), ("mean lead 0.5 to 1.5", 0.5, 1.5), ("mean lead 1.5 or more", 1.5, 99)):
        print(band)
        print("   " + line([r for r in rows if r["who"] == "T" and lo <= r["size"] < hi], "Trinity with the lead"))
        print("   " + line([r for r in rows if r["who"] == "O" and lo <= r["size"] < hi], "opponents with the lead"))
        for o in sorted(set(r["opp"] for r in rows)):
            print("      " + line([r for r in rows if r["who"] == "T" and r["opp"] == o and lo <= r["size"] < hi], "she against " + o))
            print("      " + line([r for r in rows if r["who"] == "O" and r["opp"] == o and lo <= r["size"] < hi], o + " against her"))
    allk = collections.Counter(kind_of_end(g) for g in games)
    print("all %d games ended: %s" % (len(games), dict(allk)))


if __name__ == "__main__":
    modes = {"sides": sides, "ends": ends}
    if len(sys.argv) < 5 or sys.argv[1] not in modes:
        print(__doc__)
        sys.exit(1)
    modes[sys.argv[1]](sys.argv[2:])
