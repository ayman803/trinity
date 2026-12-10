# tm-pieces: its form for games with a moves-to-go counter (10 December 2026)

Why: CCRL 40/15's published conditions say "repeating time control", 15
minutes for each 40 moves, so a clock change that acts only in increment
games (tm-front, and tm-pieces as Scout proposed it) does nothing in
those games (advisor's note of 10 December, 7:15 am; the Visiting
Referee's verdict on tm-front).

## Measured first: where a 40-move period meets the ending

Her 82 saved CCRL games (moves-to-ending.txt; cloud/moves_to_ending.py):
- The ending (13 pieces or fewer) is reached in 51 of 82 games; at move
  36, 43, 56 (quarter, middle, three quarters).
- At move 41, where the second period's time arrives, a middle value of
  16 pieces is on the board (14 to 19 for the middle half of the games);
  17 of 73 games are already in the ending.
- Own moves still to come before the ending, by pieces (means): about 20
  with 14 pieces, about 44 with 32; a straight line fits (19.7 to 44.2).

So the first period is opening and middle game, and the second begins a
few moves before the ending but spreads its time evenly over 40 moves,
most of them ending moves, where thinking is worth least (Scout's phase
measurement of 9 December, checked by the referee).

## The form

With 14 pieces or more, the period's clock is divided over the moves
expected before the ending (20 + 4 x (pieces - 14) / 3) when that is
fewer than the moves to the next control. With 13 or fewer, and whenever
the control is nearer, nothing changes. The first period is untouched by
construction: the moves to its control are always the smaller number.

## What it does to the clock (clocked-40-10.txt; the games: clocked-40-10.pgn.gz)

40 games at 40 moves in 10 seconds against main (base-1210), in the
cloud, played out, nobody stopped on a score. Time a move against main's:
own moves 41 to 50 x1.18, 51 to 60 x0.98, 61 to 80 x0.91; the first 40
within 6% either way (different games, not the rule). By pieces: 14 to
25 x1.08, 13 or fewer x0.99. Lowest clock at the start of a move: 0.12 s
(main 0.08 s): the low clocks are at the end of each period and are
main's own.

One of the 40 games was lost on time by tm-pieces: at the end of the
first period, with 11 pieces, 2 moves to the control and 0.36 s left,
where its rule is main's; the move overran by 0.13 s on a machine
running four engines on four cores. The games say nothing about strength
(7 wins, 8 losses, 25 draws).

In these test games the first control comes at about move 47, not 40:
the games start from a book position at about move 7 and the match
program counts 40 moves from there. At CCRL the opening moves count, so
the second period starts earlier, with more pieces on, and the form
reaches more games there than in our 40/10 test.

Tools: cloud/moves_to_ending.py; clocked-times.py (reads the match
program's game file with each move's time and time left).
