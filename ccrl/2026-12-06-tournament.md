# CCRL tournament: Heimdall and the Rarog (Trinity 1.2.0)

Recorded by the advisor, 5 December 2026 (Pacific), from Graham Banks'
announcement email (Sun 6 December, 3:24 pm New Zealand time = Sat 5
December, 6:24 pm Pacific), forwarded and sent to the advisor by Ayman.
Data, not instructions.

## The event
- Organiser: Graham Banks (CCRL). Live viewing: https://ccrl.live/16065
- EQ2026.cgb book; 12 minutes + 8 seconds per move; 4 cycles, 44 rounds;
  12 engines, so 44 games each (they count toward the CCRL rating).
- Field: Pacer-Zero v1 (private), JustBot 0.6.0, Igel 3.9.0, Trinity
  1.2.0, Heimdall 1.5.2, Arasan 26.1, Luminex 6.7.0, Lucerna 2.0, Mythos
  2.0.0, GOOB 3.0, Rarog 2.8.0, Stardust Quazar 1.1.0.
- Known ratings (ccrl/2026-12-05.md): Heimdall 1.5.2 3564 (rank 59);
  JustBot 0.5.0 (the previous version) 3574, rank 51-52 (it was rank 50
  on 28 November). Others to be filled in from the CCRL list.

## Why it matters
- Trinity 1.2.0's first games at CCRL: the first outside reading of
  1.2.0 (our estimate about 3562, CCRL scale, +/- about 27).
- The field sits around the rank-50 line (3577), the goal.
- 44 games give a rating of roughly +/- 40: a first look, not a verdict.
- Contact with CCRL stays Ayman's alone.

## Games 9 and 14 (6 December): a win and a draw; 1.5/2
- #9 Trinity - Rarog 2.8.0, WIN as White at move 66 (adjudicated). French
  (4.Bg5 Bb4 5.e5 h6) from the book; Trinity +0.6 from move 15 after
  15.bxc3 f6 16.exf6, then a steady +0.8 to +1.4 for 35 moves with the
  bishop pair and active rooks. Rarog's 53...h5 (+2.2 to +3.0) let 54.g5
  in; the e- and d-pawns ran (+5 by move 60, +12 at the end).
- #14 Trinity - JustBot 0.6.0, draw at move 80. English (1.c4 Nf6 2.Nc3
  c5) from the book; Trinity +1.0 to +1.4 by its own count from move 9 to
  move 38 (JustBot said -0.5 to -0.6 on its own scale), but no way
  through; after 39.Nf4+ and 40.gxh5 it was level, and a rook ending
  with passed pawns on both sides ended in a dead draw (79...b1=Q
  80.Rxb1). Referee candidate (low priority): was there more than a draw
  around moves 28-36?

## Game 19 (6 December): draw; 2/3
- #19 Trinity - Stardust Quasar 1.1.0, draw at move 63. Queen's Gambit
  (Catalan-like 5.Qa4+ Nc6 line) from the book; Trinity -0.5 to -0.65 at
  its first moves (the book line suited Black), level from move 21; a
  four-rook ending with a d-pawn on d7 that never got through; repetition.

## Game 4 (6 December): draw; 2.5/4 after round 4, tied first with Igel
- #4 Trinity - Mythos 2.0.0, draw at move 64. Sicilian (2...g6 3.d4
  cxd4 4.Qxd4) from the book; Trinity -0.3 to -0.95 for the first 20
  moves (Mythos won the b-pawn), level from move 31; the pieces came off
  after 42...Rxd4 43.Rxb7 and Trinity drew by perpetual check (Qf7+/Qf8+).
Standings after 21 games (from the live page, pasted by Ayman): Trinity
2.5/4, Igel 2.5/4, Pacer-Zero 2/3, JustBot, Heimdall, Arasan 2/4.

## Game 26 (6 December): draw as Black vs Arasan; 3/5
- #26 Arasan 26.1 - Trinity, draw at move 61. French (4.Bg5 dxe4) from
  the book; Trinity about -0.3 to -0.45 for the first 18 moves (Arasan
  said +0.5 to +0.85), level from move 23; queens off after 32.Qxg7+,
  then a long blocked rook-and-bishop ending that neither side could
  break.

## Referee check of game 14 (Trinity - JustBot 0.6.0), advisor, 6 December
Stockfish 18 (program only, release/get_referee.sh), 1.5 s per position,
every move from move 9. Answers the "referee candidate" question above:
no win was missed.
- Moves 15-28: the referee put White at +0.55 to +0.75 throughout, a real
  but modest edge from the book; Trinity's own score said +1.0 to +1.4,
  about twice the referee's (the eval-scale question again).
- Moves 28-34: the edge leaked away slowly, with no single error: the
  largest losses were 28.a4 (Kh1 better, 0.10), 29.Kh1 (h5 better, 0.10)
  and 32.R5f3 (R5f2 better, keeping rooks, 0.14). +0.63 at move 28, +0.23
  after 32.R5f3, +0.14 once queens came off (33.Qxf3), 0.00 by move 38.
- JustBot's worst moves cost 0.12 (18...Nb4, 19...Ng4). From move 38 on
  the referee shows a dead draw to the end.

## Games 33 to 65 (6-7 December): four draws and two losses; 5/11
- #33 Lucerna - Trinity, draw at move 42 (Polish 1.b4 from the book;
  level throughout, perpetual check).
- #40 GOOB 3 - Trinity, draw at move 61 (Trinity +0.2 to +0.8 by its own
  count for 50 moves, a locked position nobody could open).
- #47 Pacer-Zero - Trinity, draw at move 64 (Najdorf 6.Bg5 forced line;
  Pacer-Zero printed 0.00 from move 9, a known drawing line).
- #54 Igel 3.9.0 - Trinity, LOSS as Black at move 37 (adjudicated). Book
  gave White about +0.5 (referee); Trinity's king on g7 faced an h-file
  attack after opposite castling. Referee (Stockfish 18, 1.5 s a
  position): no blunder, a run of medium errors: 21...Nc5 (b4 better,
  0.34), 25...Rh8 (Bh5, 0.33), 29...Rbc8 (Qb5, 0.43), 30...Rc3 (Qe8,
  0.41): +0.5 to +1.4 by move 31, then the attack broke through.
- #60 Trinity - Heimdall 1.5.2, LOSS as White at move 104. Queen's Gambit
  with 8.O-O-O from the book, slightly worse for White (referee -0.3).
  Referee: three middlegame errors, 19.Ne4 (Qe4 better, 0.60), 24.Qxc5
  (Qd3, 0.43), 29.b3 (Rhc1, 0.67), to about -1; then 50 moves of defence
  in a queen ending, 74.Kd4 Qxh5 lost the h-pawn, -2 by move 80, lost at
  104. Heimdall also erred late (94...Qb1+ 1.06, 99...Bd8 0.73) but the
  position stayed lost.
- #65 Trinity - Luminex 6.7.0, draw at move 66 (Najdorf; Trinity +0.5 to
  +1.4 by its own count to move 24, level from move 44).
Pattern in both losses: worse from the book, then several 0.3-0.7
errors in sharp middlegames (opposite-side castling), no single blunder.
Trinity's own score read about twice the referee's (as in game 14).

## Game 80 (8 December): loss as Black to JustBot 0.6.0; 5/12
- #80 JustBot - Trinity, LOSS at move 43. The same English book line as
  game 14 with colours reversed: in game 14 Trinity (White) had about
  +0.6; here JustBot (White) got about +0.6 from the book and grew it to
  +0.9 by move 21 with no clear Trinity error (referee: every move to 21
  within 0.1). 22...Kh8 (Rc8 better, 0.37) let 23.fxe5 and 24.cxb5 open
  the queenside: +1.4 to +1.6, then a lost ending (31...Rfc8, 0.28).
  So the book line simply favours White by about half a pawn, and
  JustBot converted where Trinity, in game 14, did not.
(Game 69 GOOB - Igel, draw: not Trinity's, not saved.)

## Games 69 and 73 (7 December): two draws; 6/14 (live-page numbers)
Note: from about game 62 the file numbers run one above the live page
(probably a replayed game); this log uses the live-page numbers from here,
and the files saved as 16065-69 and 16065-73 are live games 69 and 73.
- #69 Mythos 2.0.0 - Trinity, draw at move 158. Trinity outplayed
  Mythos in the middlegame (referee about -1.3 to -1.5 for White, moves
  27-33) and won material, reaching bishop and two knights against rook
  and c-pawn by move 70. Trinity's own score: +4.5 to +5.5 for 80 moves.
  Referee (Stockfish 18, 4 s): -1.1 at move 54, but only -0.2 at move 70
  and 0.00 from move 120: the ending she steered into was close to a
  dead draw. Her evaluation of that material balance was badly
  over-optimistic, and she simplified into it instead of keeping pawns.
- #73 Rarog 2.8.0 - Trinity, draw at move 92. Trinity +1 to +2 by her own
  count for 70 moves; referee -0.4 to -0.5 (moves 18-22), 0.00 from move
  35 (rook and opposite... same-colour bishop ending, blocked pawns).
Both draws show the same thing as Scout's ending-scale work: in endings
Trinity's score runs far above what the position is worth.

## Games 84, 91, 98 (8 December, live-page numbers): a win and two draws; 8/17
- #84 Stardust Quasar - Trinity, WIN as Black at move 63. Queen's Gambit
  (5.Qa4+) book, level to move 27; Trinity's bishops took over (+1 at
  move 29, +2 by move 34), the b-pawn and bishop pair decided it.
- #91 Trinity - Arasan 26.1, draw at move 83. French (4.Bg5 dxe4) book,
  Trinity +0.3 to +0.5, a knight ending with nothing in it.
- #98 Trinity - Lucerna 2.0, draw at move 128. Referee (Stockfish 18,
  4 s): White about +1.0 to +1.2 from move 60 to move 71 (Trinity said
  +2 to +3.5). 71.Kh5 and 72.Bd2 allowed 72...Nf6+ 73.exf6 Rxd2: +0.25,
  then a rook ending with White's pawn on a7, a known draw (0.00 from
  move 78). A chance thrown away in one move, and again her own score
  far above the referee's.

## Game 105 (8 December, live page; file 106): LOSS as White to GOOB 3; 8/18
- #105 Trinity - GOOB 3, LOSS at move 54. Richter-Veresov (2.Bg5) book,
  Trinity about -0.4 (referee) after the book and level by move 33.
  34.Qb1 (Qc1 better, 0.55) let 34...Rd2 and 35...Nxd4 in; even so the
  referee had it level again at move 44 (queen and two passed pawns
  against rook, bishop and a passed a-pawn on a2). Then her king walked
  the wrong way: 45.c6 (Kd4, 0.60), 46.Ke3 (Kd4, 1.34), 49.Kb6 (d6,
  1.56): from 0.00 to -2.9 in five moves, lost at 54. GOOB also erred
  (45...Bf5+, 1.31) but she gave it back at once. A sharp race ending,
  misjudged move by move: another ending, though not the over-optimism
  kind; her score said -1.1 to -2.0 here, close to the referee's.

## Game 112 (8 December, live page; file 113): LOSS as White to Pacer-Zero; 8/19
- #112 Trinity - Pacer-Zero, LOSS at move 57. Najdorf 6.Bg5 (7.f4 Qb6
  8.a3) book; referee -0.3 to -0.6 for White from move 13 to 31, no
  error above 0.18; 32.Bxd7 (Na1 better, 0.39) and 35.Ka2 (Ka1, 0.21)
  let Black's rooks in (-1.5 by move 37), lost the rook ending. A slow
  squeeze by the joint leader, not a blunder.

## Game 119 (8 December, live page; file 120): draw as White vs Igel 3.9.0; 8.5/20
- #119 Trinity - Igel 3.9.0, draw at move 46. The same book line as game
  54 (which Trinity lost as Black), colours reversed: Trinity +0.8 out of
  the book by her count (Igel said -1.5 for itself, then -0.8); Igel gave
  back a pawn for activity (16...Qxe4, 20...Qxf2) and held; level from
  move 30, drawn by perpetual check. A clean draw with the joint leader.

## Games 125, 130, 135 (9 December, live-page numbers assumed file - 1): three draws; 10/23
- #125 Heimdall - Trinity, draw at move 72 (QGD with 8.O-O-O; Trinity
  +0.4 to +0.8 by her count, Heimdall -0.3; a knight ending, drawn).
- #130 Luminex - Trinity, draw at move 44 (Najdorf 8.Rg1; Trinity worse
  from the book, -0.5 to -1.1 by her count to move 24, level from move 26,
  perpetual check).
- #135 Trinity - Mythos, draw at move 68 (Sicilian with 3.b3; Trinity
  +0.7 for 30 moves, Mythos -0.4; no way through, a closed position).
- Referee (Stockfish 18, 1.5 s a move, 9 December): #125 clean, no Trinity
  move lost 0.15; referee 0 to -0.3 throughout. #130: White +0.5 from the
  book; Luminex's 24.Bf1 and 25.Bxb6 let it go to 0; Trinity's 33...b4 and
  35...b3 (about 0.2 each) let White back to +0.87, then 36.Re4 (-0.87)
  threw it away and the perpetual followed. #135: Trinity peaked at +0.57
  (move 34); 34.hxg5 (0.20) and later play let it drift to 0; no clear
  win was there.
- Count check: every opponent met twice, Mythos three times (round 3 began
  at #135); no game missing.

## Games 140, 145, 150 (9 December; live 141, 146, 151): draw, draw, WIN; 12/26
- #140 Trinity - Rarog, draw at move 34: a sharp book line (Nimzo with
  5.Qb3 ... g5) that both sides played into a perpetual check; referee
  level from move 19.
- #145 Trinity - JustBot, draw at move 80. One slip (31.Kh2, 0.40; White
  -0.6 at worst), JustBot gave a little back (26...Ne8, 0.32); level from
  move 43, a knight ending.
- #150 Trinity - Stardust Quasar, WIN at move 56 (adjudicated). Ahead
  from the book (referee +0.7), steady build-up, a-pawn to a7, +5.
- Live standings (advisor's tally of the pasted list, 26 games each):
  Pacer-Zero 69%; JustBot, Igel 60%; Luminex, Arasan, Heimdall 58%;
  Trinity 46% (7th of 12); GOOB 46%, Mythos 44%, Lucerna 38%, Rarog 34%,
  Stardust 30%. Heimdall (CCRL 3564) at 58% puts the top half of this
  field above the rank-50 line.
- CCRL 40/15 list of 8 December (Ayman's screenshot, 9 December 10:14
  am): Trinity 1.2.0's first entry, 3472 +113/-113 on 14 games (42.9%,
  opponents averaging 39 higher, about 3511), next to akimbo 1.0.0 3473.
  These are the tournament's first 14 games (6/14). 14 games: not
  evidence against our estimate (about 3562) yet. Same list: 1.0.0 3512
  (484 games, rank 83-84), JustBot 0.6.0 3601 (rank 38), Heimdall 3564
  (rank 59). Stardust Quasar 1.1.0, Rarog 2.8.0, Lucerna 2.0, Mythos
  2.0.0, GOOB 3.0, Luminex 6.7.0, Arasan 26.1, Igel 3.9.0 and Pacer-Zero
  not seen in the list's first 552 ranks (new versions; older: Arasan
  25.2 3584, Igel 3.7.0 3607, Mythos 1.0.0 3409, GOOB 2.1 3212).

## Game 157 (10 December; live 158): Arasan - Trinity, draw; 12.5/27
- Sicilian (Rossolimo, 3...g6). Trinity, Black, slightly better out of the
  book (referee -0.25); level from move 21. Arasan rated itself +0.4 to
  +0.7 at moves 27-35 (referee about +0.3, Trinity about 0); then a
  bishop shuffle and repetition at move 42. Referee: no Trinity move lost
  0.15. Clean draw.
- Live game 165 (her 28th), Lucerna 2.0-dev - Trinity, Caro-Kann Advance
  with 8...Bb4+: both engines rated Black (Trinity) about 1.1 to 1.2
  better right out of the book (screenshot, 7:11 am).

## Game 164 (10 December; live 165): Lucerna 2.0-dev - Trinity, WIN as Black at move 42; 13.5/28
- Caro-Kann Advance, book to 8...Bb4+. Referee: Black about -0.6 out of
  the book (both engines said about 1.2); Trinity built it steadily
  (...g5-g4, ...h5, ...f6), opened the h-file and won material on d4;
  -1.2 by move 21, -2 by move 36, -3.6 at move 41. Lucerna's errors
  32.Nf2, 36.Nh4, 39.N4f5, 40.Nxe7 (0.4-0.6 each). Trinity's two loose
  moves (35...Re8 0.42, 41...Nxf3 0.87 where 41...Qxe7+ was stronger)
  cost nothing. Ended (adjudicated) after 42.Qf6, Trinity +6.9 to +7.7.

## Game 171 (10 December; live 172): GOOB 3 - Trinity, draw at move 73; 14/29
- Nimzo-Larsen (1.Nf3 d5 2.b3). Referee: level from start to finish (no
  move by either side lost more than 0.25). Trinity rated herself +0.5 to
  +0.9 from move 24 to 45 while the referee had 0.00: her own score was
  too optimistic, not a missed win. Rook-and-knight ending, drawn.

## Game 178 (10 December; live 179): Clever Girl 2.0 - Trinity, LOSS at move 57; 14/30
- Clever Girl 2.0: new in this tournament (first seen live game 161); not
  on the CCRL 40/15 list (no version in ranks 1-552, 10 December).
- Queen's Indian with 7.Qa4+ Bc6 8.Qc2 Nxc3 9.bxc3: White better from
  the book (referee +0.6; Clever Girl +1.7, Trinity -1.0). Trinity held
  +0.5 to +0.8 for 35 moves. Then a slow slide, no single blunder:
  36...Be7 (0.42); moves 45-53 rook shuffle ...Rg5/...Rg6 losing 0.1-0.3
  each (referee +0.8 to +2.5) while she printed 0.00/0.01 at depth 43-58,
  expecting White to repeat; Clever Girl did not. 52...a6 (0.57). Lost
  (adjudicated) at move 57, referee +3.0.
- The shuffle is worth a look: a draw score from expected repetition
  while the position worsens (repetition handling, or contempt).

## Game 201 (11 December; live 202): Mythos 2.0.0 - Trinity, draw at move 135; 14.5/31
- Sicilian with 3.b3 (the same line as game 135, colours reversed).
  Referee: White +0.2 to +0.4 out of the book; Trinity's 21...Red8 (0.44)
  and 22...Rf8 (0.46) gave White +0.9; Mythos gave it back with 25.fxe6
  (0.56). From move 44, opposite-coloured bishops: referee 0.00 for 90
  moves while Mythos printed +0.5 to +1.8 and Trinity -0.01; drawn after
  135.Bxe2 (bishop against a rook pawn of the wrong colour).

## Game 206 (11 December; live 207): Rarog 2.8.0 - Trinity, draw at move 79; 15/32
- Nimzo with 5.Qb3 ... g5 (as game 140, colours reversed). Rarog's
  11.d5 (0.41) gave Black the edge; referee -0.9 to -1.3 for Black
  (Trinity) from move 18 to 31; she printed +2.0 to +2.6 (too high).
- Then a rook shuffle without a plan (26...Rg8, 28...Rb8, 29...Rd8,
  30...Rg8) and 31...Rgg5 (0.48), after which 32.Rd2 and 33.Bxc6 let
  White force equality (referee 0.00 from move 33). Queen ending, drawn
  by checks. An edge of about 1.2 thrown away by aimless moves, not by
  one blunder; compare game 178 (the same shuffle, from the worse side).
- Correction to game 206 (advisor, 11 December, from scout/2026-12-11-2.md,
  referee at 30 million nodes): the rook shuffle of moves 26-30 cost
  nothing (the referee's own best moves there wait too; +1.1 to +1.3
  held through move 30). The edge went in two moves: 31...Rgg5 (about
  0.75) and 32...Qe8 (0.38; 32...Nxe5 kept it). Game 178's repetition
  fault plays no part. "Aimless moves" above is wrong.

## Game 211 (11 December; live 212): JustBot 0.6.0 - Trinity, draw at move 61; 15.5/33
- Sicilian (2.Ne2 ...a6 ...b5). Referee within 0.2 of level all game; no
  move by either side flagged. Trinity printed +0.2 to +0.35 to move 30
  (referee about -0.1, i.e. slightly better for her). Rook ending a pawn
  down for White, a dead draw. Against the strongest rated engine in the
  field (CCRL 3601).

## Game 216 (11 December; live 217): Stardust Quasar - Trinity, draw at move 81; 16/34
- Semi-Slav with 5...f5 6...Nh6 (the same book as game 150, colours
  reversed). White +0.5 from the book (referee); level from move 24, no
  move flagged on either side. Trinity printed +0.4 to +1.0 at moves
  42-56 while the referee had -0.2 to 0 (her score too high again, as in
  games 171 and 206). Rook ending, drawn.
- (Live games 207 and 212 arrived again: already saved as 206 and 211.)

## Roster change and recount (11 December, 4:16 pm; Ayman's paste of the live list, games 1-221)
- Pacer-Zero is gone from the live list: its games are removed, and
  Clever Girl 2.0 took its place (catch-up block, live games 132-157).
  Our saved Pacer-Zero games (47 and 112, both losses) no longer count.
- The live list is renumbered (Trinity-Mythos is now game 3, not 4).
  Official count for Trinity: 37 games, 17.5 points (47.3%): 4 wins
  (Rarog, Stardust, Stardust, Lucerna), 27 draws, 6 losses (Igel,
  Heimdall, JustBot, GOOB, Clever Girl twice).
- Not yet saved (live numbers): 139 Clever Girl - Trinity 1-0; 150
  Trinity - Clever Girl draw; 186 Igel - Trinity draw; 192 Trinity -
  Heimdall draw; 197 Trinity - Luminex draw.

## Missing games filled in (11 December; live numbers of the renumbered list)
- live 186, Igel - Trinity, draw at move 52: Igel's 14.Bd2 (0.61) gave
  Black about -0.85; Trinity's 20...Rxc4 (0.47; 20...Rb8 kept it) gave
  most of it back; level from move 39, bishop checks. Another modest edge
  given away (as Scout's "weaker when ahead").
- live 192, Trinity - Heimdall, draw at move 124: book left White worse
  (referee -0.5 to -0.6; Trinity printed -1.2 to -1.7, too pessimistic
  this time); she held without a flagged move; level from about move 65.
- live 197, Trinity - Luminex, draw at move 85: referee -0.4 out of the
  book, level from move 30, no move flagged.
- live 150, Trinity - Clever Girl, draw: the file Ayman got starts from a
  set-up endgame position (rook and knight against rook and pawn) and
  runs 10 moves; the opening and middlegame are not in it.
- live 139: the download was the wrong game (JustBot - Stardust); the
  Clever Girl - Trinity loss is still to be saved.

## CCRL 40/15 list (all versions), seen 12 December 9:06 am (Ayman's screenshot)
- Trinity 1.0.0: 3513 +19/-19, 492 games, 47.9%, opponents +12.4, rank 83.
- Trinity 1.2.0: 3512 +81/-81, 29 games, 48.3%, opponents +11.3 (about
  3523), 69.0% draws; unranked so far (next to Tcheran 11.0 and Boot 7.2).
- Skeptic: our calibrations put 1.2.0 +78 +/- 35 (40/300) to +109 (10+0.1)
  above 1.0.0; on CCRL so far it is level with 1.0.0. At 3590 it would
  be expected to score about 59% against these opponents; it scored
  48.3% on 29 games (about 1.9 standard errors low). Not a verdict yet
  (+/- 81), but the first sign that our calibration gap may not carry
  over in full.

## Recount of 12 December (Ayman's paste, live list to game 244) and four new games
- The list changed again: the 124-move Heimdall game (live 192 of the 11
  December list) is gone and Trinity - Heimdall is now live 221, a new
  game (Graham in the live chat: "it was an unfair line"; the removed game
  left Trinity about -0.5 from the book). Official now: 40 games, 19.0
  points (47.5%). Still not saved: live 139 (Clever Girl - Trinity 1-0;
  the download under that number gives an old JustBot - Stardust game)
  and the full live 150 (only a 10-move fragment).
- Referee rebuilt on 12 December (Stockfish 18, 1.0 s a move; the earlier
  scripts were lost with the container).
- live 221 Trinity - Heimdall, draw at 61: White +0.4 from the book, level
  from move 27; no flagged move.
- live 224 Trinity - Arasan, draw at 33 by repetition; level throughout.
- live 238 Trinity - GOOB, draw at 85; -0.6 for her around moves 31-35
  (31.e6, 32.Ng2), recovered; no flagged move by her after that.
- live 231 Trinity - Lucerna, draw at 92: a WON game drawn. Referee +1.0
  at move 39, +1.4 to +1.7 at moves 45-57, +2.6 to +3.0 at moves 62-69
  (queen and knight against queen and bishop, Black's pawns weak). She
  printed +1.17 to +1.53 for 40 moves (too LOW here) and shuffled king and
  queen: 64.Kg4 (0.98), 65.Kg3 (0.72), 69.Qd2 (1.28), 82.Qd1 (0.98),
  86.Qf2 (1.48), 90.Qe2 (0.40); Lucerna's own errors (24...Qb6, 62...Kf8,
  68...Kc8) kept handing it back. The clearest "weaker when ahead" game so
  far, and her printed score was under, not over, the referee's.
- live 245 Trinity - Clever Girl, draw at move 36 (perpetual check):
  Sicilian Keres Attack; White +0.7 to +0.8 from the book (referee);
  12.Qd3 (0.54; 12.g5 kept it) let it go, level from move 14. 19.5/41.
  Again a modest edge given away early, then a clean draw.
