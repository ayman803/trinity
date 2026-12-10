#!/usr/bin/env python3
"""How many of her own moves are still to come before the ending, by the
pieces on the board? (For tm-pieces' form in games with a moves-to-go
counter, advisor's note of 10 December 2026.)

  python3 -I cloud/moves_to_ending.py <pgn files...>

Reads game files (the CCRL tournament games in games/ccrl). For every
position with 14 pieces or more, counts the moves the side to move still
makes until 13 pieces or fewer are on the board (the "ending" of the
measurements of 8 and 9 December) or the game ends. Prints, by pieces,
the mean and the middle value; then where in the game the ending begins,
and how many pieces are on the board at moves 41 and 81 (the starts of
the second and third 40-move period).
"""
import io
import statistics
import sys

import chess
import chess.pgn

sys.dont_write_bytecode = True


def main():
    left = {}
    ending_at = []
    at41, at81, lengths = [], [], []
    games = 0
    for path in sys.argv[1:]:
        handle = io.StringIO(open(path, encoding="utf-8", errors="replace").read())
        while True:
            g = chess.pgn.read_game(handle)
            if g is None:
                break
            games += 1
            b = g.board()
            seq = []            # (side to move, pieces, fullmove) before each ply
            for node in g.mainline():
                seq.append((b.turn, chess.popcount(b.occupied), b.fullmove_number))
                b.push(node.move)
            lengths.append(b.fullmove_number)
            first = next((i for i, (_, p, _) in enumerate(seq) if p <= 13), None)
            end = first if first is not None else len(seq)
            if first is not None:
                ending_at.append(seq[first][2])
            for i, (side, p, _) in enumerate(seq[:end]):
                own_left = sum(1 for s, _, _ in seq[i:end] if s == side)   # this move included
                left.setdefault(p, []).append(own_left)
            for mv, store in ((41, at41), (81, at81)):
                hit = next((p for s, p, m in seq if m == mv and s == chess.WHITE), None)
                if hit is not None:
                    store.append(hit)
    print("games: %d; game length in moves: middle %d, mean %.0f" % (games, statistics.median(lengths), statistics.mean(lengths)))
    print("the ending (13 pieces or fewer) is reached in %d of them; at move: quarter %d, middle %d, three quarters %d"
          % (len(ending_at), statistics.quantiles(ending_at, n=4)[0], statistics.median(ending_at), statistics.quantiles(ending_at, n=4)[2]))
    for mv, store in ((41, at41), (81, at81)):
        if store:
            print("pieces on the board at move %d (%d games get there): middle %d, quarter %d, three quarters %d; already 13 or fewer in %d"
                  % (mv, len(store), statistics.median(store), statistics.quantiles(store, n=4)[0], statistics.quantiles(store, n=4)[2], sum(p <= 13 for p in store)))
    print()
    print("own moves still to come before the ending, this one included:")
    print("pieces   positions   mean   middle   quarter   three quarters")
    for p in sorted(left, reverse=True):
        v = left[p]
        if len(v) < 30:
            continue
        q = statistics.quantiles(v, n=4)
        print("%4d %11d %7.1f %7.0f %8.0f %10.0f" % (p, len(v), statistics.mean(v), statistics.median(v), q[0], q[2]))
    # A straight line through the means from 14 to 32 pieces, weighted by positions.
    pts = [(p, statistics.mean(v), len(v)) for p, v in left.items() if 14 <= p <= 32 and len(v) >= 30]
    w = sum(n for _, _, n in pts)
    mx = sum(p * n for p, _, n in pts) / w
    my = sum(y * n for _, y, n in pts) / w
    slope = sum(n * (p - mx) * (y - my) for p, y, n in pts) / sum(n * (p - mx) ** 2 for p, _, n in pts)
    print()
    print("straight line through the means: %.1f at 14 pieces, %.1f at 32 pieces (%.2f a piece)"
          % (my + slope * (14 - mx), my + slope * (32 - mx), slope))
    return 0


if __name__ == "__main__":
    sys.exit(main())
