# Trinity: fact sheet for the Visiting Referee

Rules and verified facts only: no plans, no forecasts, no agents'
conclusions. Kept by the advisor; any agent corrects it when a rule
changes or the referee gets a fact wrong (dated line at the end).
Last checked: 9 December 2026.

## What Trinity is
- A chess engine in Rust with a neural-network evaluation (NNUE), owned by
  Ayman Mikhail, who is not a programmer. Every line of code was written
  by Claude; Ayman sets goals and rules, runs the machines and approves.
- First commit 30 September 2026. Releases: 1.0.0 (12 October 2026),
  1.2.0 (frozen 1 December 2026). Public: github.com/ayman803/trinity.
- Trinity is not the first engine written by an AI. Other AI-coded
  engines exist (JustBot is one).
- Credits owed in any public text: the bullet trainer (network training),
  Leela and Stockfish training data, Syzygy tablebases (shakmaty-syzygy;
  Trinity is GPL-3.0-or-later), and that the code was written with Claude.

## Rules set by Ayman (standing)
- Goal (17 November 2026): CCRL 40/15 top 50 (best-versions list) by
  October 2027. Progress is reported as the gap between our estimate and
  the measured rating at rank 50, never an assumed one. Stop rule: if
  clearly off track, say so plainly; if progress flattens for several
  weeks, park Trinity (rule 8).
- Originality (3 December 2026): public ideas are allowed from their
  published descriptions in words, with the source named. Never read other
  engines' source code, commit logs or test logs; never copy any code,
  including snippets on the Wiki or in papers. A software fence blocks
  code hosts. Similarity checks run before every release.
- Only Ayman contacts CCRL and its testers (Graham Banks). No agent posts
  on forums, Discord or Reddit, and no AI-written forum messages.
- Network changes are merged only with Ayman's OK. The daily routine may
  merge a search, speed or clock change only after it passes its test
  with 0 crashes and 0 illegal moves (Ayman, 1 November 2026).
- Every change has its predicted gain written down before its test;
  results are logged next to predictions (ESTIMATES.md).

## How strength is measured (method facts)
- Self-play test (SPRT): candidate against the current version, on GitHub
  at 8 seconds + 0.08 a move; bounds [0, 5] Elo for a gain test, [-4, 1]
  for a "no harm" test; capped at about 36,000 games. Self-play Elo is
  not CCRL Elo; gains usually shrink against other engines.
- Calibration: matches against engines with CCRL ratings (akimbo,
  Patricia, Bread, Prune, Hobbes) on Ayman's PC, reported as the gap
  over release 1.0.0 measured the same night.
- CCRL games seen in Trinity's tournaments are played at 12 minutes +
  8 seconds a move.

## Ratings (CCRL 40/15 list of 8 December 2026 unless dated otherwise)
- Trinity 1.0.0: 3512, 484 games, rank 83-84.
- Trinity 1.2.0: 3472 +/- 113, 14 games (first entry; 6/14 scored).
- Rank 50 (list of 5 December): 3577 (rank 45: 3582; rank 55: 3569).
- Our own calibration (PC, 1-2 December, 40 moves/300 s): 1.2.0 3559,
  1.0.0 3517, gap +42 +/- 23 (pooled with an earlier pair about
  +51 +/- 18). An estimate on the calibration scale, not a CCRL rating.
- Opponents: JustBot 0.6.0 3601 (rank 38); Heimdall 1.5.2 3564 (rank 59).

## Record
- Last merged strength change: 19 November 2026 (a network, +5.54
  self-play). Nothing has been merged since 1.2.0 was frozen.
- Closed after failing in December: two ending-score changes
  (ending-pawns, ending-draws) and the first teacher-student network
  (ts900, -0.17 +/- 2.19 after 27,000 games).
- CCRL tournaments: "Hobnobbing with Royalty" (1.0.0): 28.5/60, tied 9th
  to 10th of 16. "Heimdall and the Rarog" (1.2.0, 12 engines, 44 games
  each): 12/26 after 9 December, 7th.

## Corrections log
- (none yet)
