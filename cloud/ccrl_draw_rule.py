#!/usr/bin/env python3
"""What would CCRL's draw rule have done to Trinity's tournament games if
she had printed the ending-corrected score? (print-endings, the Visiting
Referee's question of 9 December 2026.)

  python3 -I cloud/ccrl_draw_rule.py <pgn files...>

The recorded rule of the two tournaments (ccrl/2026-11-21-tournament.md):
no draw is declared before move 60 except by repetition or tablebase;
after that a game is declared drawn when both engines show under 0.20.
For how many moves in a row is not recorded, so the tool first reads it
off the games (how long both scores had been under 0.20 when the drawn
games stopped) and then replays every game with several lengths.

Every game is replayed twice from its own file: with the scores as
printed, and with Trinity's score replaced by the one print-endings
would show (the same table as src/search.rs shown_score, applied to the
score she printed for that position). Her moves are the same either way;
only the point where a draw would be declared can move.
"""
import io
import json
import os
import re
import sys

import chess
import chess.pgn

sys.dont_write_bytecode = True
SCORE = re.compile(r"([+-]?\d+\.\d+|[+-]?M\d+|[+-]?#-?\d+)/\d+")
UP_TO_9 = [(15, 50), (20, 65), (25, 75), (30, 90), (35, 95)]
TO_13 = [(40, 70), (50, 80), (55, 85), (55, 90), (45, 100)]
LIGHT = chess.BB_LIGHT_SQUARES


def shown(score, board):
    """print-endings' printed score for the side to move (centipawns)."""
    pieces = chess.popcount(board.occupied)
    if pieces > 20 or abs(score) >= 2900:
        return score
    bishops = board.bishops
    alone = not (board.knights | board.rooks | board.queens)
    ocb = (alone and chess.popcount(bishops & board.occupied_co[chess.WHITE]) == 1
           and chess.popcount(bishops & board.occupied_co[chess.BLACK]) == 1
           and chess.popcount(bishops & LIGHT) == 1)
    if ocb:
        low, high = (10, 55) if pieces <= 9 else (10, 60) if pieces <= 13 else (25, 60)
    elif pieces <= 13:
        fav = board.turn if score >= 0 else (not board.turn)
        pawns = min(chess.popcount(board.pawns & board.occupied_co[fav]), 4)
        low, high = (UP_TO_9 if pieces <= 9 else TO_13)[pawns]
    else:
        return score
    size = min(abs(score), 400)
    factor = low * 400 + (high - low) * size
    return int(score * factor / 40000)


def cp(comment):
    m = SCORE.search(comment or "")
    if not m:
        return None
    t = m.group(1)
    if "M" in t or "#" in t:
        return -3000 if t.startswith("-") else 3000
    return int(round(float(t) * 100))


def read(path):
    games = []
    text = open(path, encoding="utf-8", errors="replace").read()
    handle = io.StringIO(text)
    while True:
        g = chess.pgn.read_game(handle)
        if g is None:
            break
        white, black = g.headers.get("White", ""), g.headers.get("Black", "")
        if "Trinity" not in white + black:
            continue
        tri_white = "Trinity" in white
        res = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(g.headers.get("Result"))
        if res is None:
            continue
        plies = []
        b = g.board()
        for node in g.mainline():
            e = cp(node.comment)
            mover_tri = (b.turn == chess.WHITE) == tri_white
            plies.append({"move": b.fullmove_number, "tri": mover_tri, "raw": e,
                          "shown": shown(e, b) if (e is not None and mover_tri) else e,
                          "pieces": chess.popcount(b.occupied)})
            b.push(node.move)
        games.append({"file": os.path.basename(path), "opp": black if tri_white else white,
                      "res": res if tri_white else 1.0 - res, "plies": plies, "end_move": b.fullmove_number})
    return games


def stop_ply(plies, key, run, limit=20, first_move=60):
    """Index of the ply after which the draw rule fires, or None."""
    count = 0
    for i, p in enumerate(plies):
        e = p[key]
        if e is None:
            count = 0
            continue
        if abs(e) < limit and p["move"] >= first_move:
            count += 1
            if count >= run:
                return i
        else:
            count = 0
    return None


def main():
    games = []
    for path in sys.argv[1:]:
        games += read(path)
    print("games of Trinity with a result: %d" % len(games))
    # 1. Read the rule's length off the drawn games.
    print()
    print("How long both printed scores had been under 0.20 (from move 60 on) when each drawn game stopped, in plies:")
    tails = []
    for g in games:
        if g["res"] != 0.5:
            continue
        n = 0
        for p in reversed(g["plies"]):
            if p["raw"] is not None and abs(p["raw"]) < 20 and p["move"] >= 60:
                n += 1
            else:
                break
        tails.append((n, g["end_move"], g["file"]))
    print("  " + ", ".join("%d" % t[0] for t in sorted(tails)))
    # 2. Replay with several lengths.
    for run in (2, 4, 6, 8, 10, 12, 16, 20):
        early_raw = changed = shorter = 0
        saved = lost = 0
        moves_saved = 0
        detail = []
        for g in games:
            a = stop_ply(g["plies"], "raw", run)
            b = stop_ply(g["plies"], "shown", run)
            last = len(g["plies"]) - 1
            if a is not None and a < last - 1:
                early_raw += 1          # the rule as assumed would have stopped the real game earlier: the length is too short
            if b is not None and (a is None or b < a) and b < last - 1:
                shorter += 1
                moves_saved += (last - b) // 2
                if g["res"] != 0.5:
                    changed += 1
                    if g["res"] == 1.0:
                        lost += 1
                    else:
                        saved += 1
                    detail.append("%s (%s): really %s for her; a draw would be declared at move %d of %d" % (
                        g["file"], g["opp"], "a win" if g["res"] == 1.0 else "a loss", g["plies"][b]["move"], g["end_move"]))
        print()
        print("rule length %2d plies: with the printed scores it contradicts %d real games (stops them before they really ended);"
              % (run, early_raw))
        print("    with the corrected score: %d games end sooner (%d moves saved in all); results changed: %d (wins turned into draws: %d, losses turned into draws: %d)"
              % (shorter, moves_saved, changed, lost, saved))
        for d in detail:
            print("      " + d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
