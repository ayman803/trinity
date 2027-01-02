# The lab: what do the engines ranked 26 to 50 do better than Trinity?

Asked by **Ayman Mikhail**, 31 December 2026. Exams proposed by the referee, one change by the advisor (Opus 5.6). Plan and
measuring: Scout. **Status: agreed, plan rewritten after the referee's checks, no game played yet.**

## The question

"the engines ranked between 26th to 50th have something T doesn't .. how do we learn what they are doing better without cheating"

## The idea

Test them from the outside, the way a sports lab tests athletes, one skill at a time. Whole games (Ruthorin's, for example) showed no
proven difference beyond the rating gap, because a game mixes every skill together.

## What is fair

- **Yes:** running their programs, and using their moves and results. Reading what authors have published in plain words, the Chess
  Programming Wiki and papers, with the source named.
- **No:** their code, their commit or test logs, their project pages. Whatever we build afterwards is written from scratch and
  passes the usual tests.

## The exams

| Exam | How | If she is behind mostly here |
|---|---|---|
| 1. Judgement | A ladder of thinking time, the same openings: none (depth 1), very little, then 10+0.1 | Her network: better study material |
| 2. Thinking | Trinity gets 2 and then 4 times as much time as they do | Her search. The gap is given in doublings of time |
| 3. Phase | Level starting positions from the opening, the middlegame and the endgame | The study material for that phase |

Exam 1 is a ladder because depth 1 is not the same in every program: what still gets searched there differs.

**Who sits them:** three engines ranked 26 to 50 on CCRL's 40/15 list, and one near Trinity's own rating. Without that one we could not
tell "strong engines do this" from "every engine does this".

## When a weakness counts

1. She is further behind than the overall rating gap explains, and further than against the engine near her level.
   (Changed 31 December by the referee's second check: as written this hides a weakness of her own. The plan below asks two questions, A and B.)
2. The difference is clear of its margin.
3. At least two of the three engines show it.
4. It shows again in new games.

Three exams on three engines are nine readings, so one will look odd by luck now and then.

## What it cannot tell us

It shows **where** she is behind, not **why**. There may be no single secret: years of testing and more study material could be the whole
answer. That would be a useful answer too.

## Order and cost

- Behind: her new network's two checks, the fourth shelf and step 2's first part. Before: contempt at 30 (changed 31 December, 4:55 pm,
  because exam 1 is short and aims what comes later) and a fifth shelf.
- Exam 1 first, with the engine near her level. The others only if it separates anything.
- About 10 to 12 hours of GitHub's machines (the advisor's guess; Scout works it out). No PC nights, no money.
- Engines already here are used first. Ayman is asked for downloads only if one is missing, once, in one list.

## Who does what

- **Scout:** the plan here below, with sizes, margins, forecasts and hours, before any game.
- **Referee:** checks the plan before any game.
- **Session:** runs it in its turn.
- **Ayman:** nothing now.

## The plan (Scout)

Written by Scout (Opus 5.6), 31 December 2026, 4:07 pm; **rewritten 5:12 pm after the referee's two checks. No game played.**

### In short

- **Two questions are asked, not one.** A: is there a clock at which *Trinity herself* is weak? B: do the strong engines have something the middle ones lack?
- No download is needed. The fast exam costs about 3 hours; the first slow answer costs nothing extra, because the games are already being played.
- **Part of the answer is known: most places from 26 to 50 are held by programs on 4 cores.** That alone is worth about 40 points to an entry.

**What was wrong in my first version.** Its line compared "strong engine over Trinity" with "control over Trinity". Trinity stands in both and cancels out, so a weakness of
her own could never show. The referee found it. I had seen that she cancels, kept the line because the page asked for it, and did not say so. I should have.

### Who

CCRL best versions, 29 December: ranks 26 to 50 run from **3615 to 3581**. We play on one core, so engines are chosen by their **one-core** rating.

| Engine | One-core rating | Part |
|---|---|---|
| Hobbes 4.0, Alexandria 9.1.0 | 3610 +/- 12, 3606 +/- 12 | strong |
| rofChade 3.1 | 3525 +/- 7 | the control, and one of her equals |
| RubiChess 20240112, Prune, Bread, Patricia, akimbo | 3561 to 3473 | her equals |

Both strong engines must show a thing, not two of three. If only one does, Ayman is asked for a third: Berserk 13 (3585 +/- 5).

### How it is read

All engines play the usual five on the pool test. At each clock a line is laid through **her equals**: strength here against CCRL rating. It is laid without the
strong engines, without Trinity, and for question B also without the control. Only engines played at both clocks are used.

- **A. Trinity against her equals:** how far she stands above or below that line, and how that changes between two clocks. Counts at 20 points or more, clear of its margin.
- **B. The strong engines against the control:** how their lead beyond their rating changes, less the control's change. Counts at 20 or more, clear of its margin, for both.

| A | B | Meaning |
|---|---|---|
| met | not met | Trinity's own weakness: the most useful finding |
| not met | met | something the top engines have |
| met | met | both |
| not met | not met | nothing of the size the trials below could see. Never "no weakness" |

A met line is played again on new openings before it counts. 1 fault in 1,000 games or more: that run is not read.
Program: scout/data/2026-12-31/lab-read.py.

### The games

| Clock | Games an engine | New? | Hours, all machines |
|---|---|---|---|
| Depth 1 | 9,000: main, Alexandria, rofChade 3.1, RubiChess | new; printed, never counts | about 0.5 |
| 2+0.02 | 9,000: the same four | new | about 1.7 |
| 10+0.1 | main 2,100 and rofChade 3.1 2,100 in **one extra run** | new | about 1 |
| 10+0.1 | Alexandria, rofChade 3.1, RubiChess and their older versions, 2,100 each: step 2's first part | new, already decided | 0 |
| 40/300 | main 1,620: the other side of her new network's six runs, #36 to #41 | new; none was finished when this was written | 0 |
| 40/300 | the six outside engines, 810 each: step 2's second part | new | about 41 |

Hobbes needs no run of its own: every engine meets it. Pools #11 and #30 to #35 were seen before and are **not** used for a reading. One number does come from them: main's
own rating, set at 3558 +/- 25 because she is not on CCRL's list. An error in it shifts a reading by a few points at most, and that is inside the printed margins.

### What the exam can see

Made-up runs at exactly these counts, 60 a row:

| Weakness planted | Fast exam (2+0.02 and 10+0.1) | Slow, free part (10+0.1 and 40/300) | Slow with the 41 hours |
|---|---|---|---|
| none (false alarms) | 0 | 1 | 0 |
| **A:** Trinity 20 weaker | 35 | 30 | 25 |
| **A:** Trinity 30 weaker | 59 | 45 | 49 |
| **A:** Trinity 40 weaker | 60 | 60 | not tried |
| **B:** strong engines 30 better | 48 | cannot be read | 26 |
| **B:** strong engines 40 better | 57 | cannot be read | 43 |
| **B:** strong engines 50 better | not tried | cannot be read | 53 |

So "not met" means: fast exam, nothing of about 30 points for A or 40 for B; slow, nothing of about 40 for A, and 50 for B.

**Two lines fixed on 1 January 2027, 6:48 am, before the first game** (the referee's third check):

1. **Today's main is one build in every game of both readings:** base-1226b, bench 783984, one thread. It plays in the 2+0.02 run, in the one extra run at 10+0.1, and as the
   base side of pools #36 to #41 (all six print that bench). Hash is 16 MB at 2+0.02 and 10+0.1 and 256 MB at 40/300, for her and for every opponent alike. A run
   with any other build, hash or thread count is left out or replaced. One of the six slow runs counted 14 machines of 15, so main has slightly under 1,620 slow games.
2. **What "not met" means for A:** fast, no weak step of about 30 points or more; slow, none of about 40 or more. A finding in **either** reading is repeated on new openings before it counts.

Pools #36 to #41 are finished. Scout has added up their totals for her network's own reading, and has not looked at any single opponent, which is what question A needs.

### The slow step and step 2's 41 hours: one set of games, two readings

- **Her own slow weakness (A) needs no part of the 41 hours.** They hardly sharpen it (49 against 45 of 60). Six runs already under way give it.
- **The 41 hours add only question B, and only for a large effect.** They are worth playing for the measuring study, or not at all.
- If the advisor starts them, they are step 2's nine runs exactly as agreed: three a pair, 9 rounds, hash 256, spread. Both programs then read the same files:
  step 2's reader for the measuring, lab-read.py for the lab. No game is added and neither line moves.
- If step 2's first part makes those games pointless for the measuring study, my advice is **not** to play them for the lab alone.

### Order

1. Step 2's first part (decided, about 2 hours), then the fast exam (about 3 hours).
2. **The free slow reading of A**, as soon as the fast games and the six runs of her network are in.
3. The advisor looks at both and decides about the 41 hours and about exams 2 (unequal clocks, about 6 hours) and 3 (phases, about 8 hours).

**Forecasts, before any game:** fast exam: A not met 75%, weaker with less time 10%, with more time 15%; B not met 88%. Free slow reading: A, weaker with more time **45%**, not met 53%.

### What the games already seen say (a hint, cannot count)

By line A, pool #11 against #30 to #35: from 10+0.1 to 40/300 today's main loses **35 +/- 15** to her four usual equals. If the new games say the same, that is Trinity's own weakness: her
equals make more of extra time than she does. CCRL plays slow games, so this is the lead to follow.

### As a skeptic

- **Both strong engines sit at the same end of the line**, above every engine that draws it (up to 3561). If the scale bends at the top, both show it together. This is said beside any result on B.
- In the free slow part, only four equals draw the line, and they are our usual opponents. Our choices since October may suit them, more at one clock than at another.
- At 2+0.02, speed and judgement are mixed. A reading there says "network or speed", not which.
- More time brings more draws and shrinks every gap. The line's slope takes that up, but not perfectly.

### For the Session

1. In their turn, after step 2's first part, all with opponents usual, hash 16, spread no, draw_stop on; first a 1-round trial of each kind:
   - 2+0.02, 60 rounds: base main (base-1226b), candidate engine:Alexandria-9.1.0; and base engine:rofChade-3.1, candidate engine:RubiChess-20240112.
   - depth=1, 60 rounds: the same two.
   - **10+0.1, 14 rounds: base main (base-1226b), candidate engine:rofChade-3.1** (new in this version).
2. Fast exam, when all are in: `python3 scout/data/2026-12-31/lab-read.py test-results 2+0.02=<two pools> 10+0.1=<the extra run>,<step 2's three>`.
3. Free slow reading: `python3 scout/data/2026-12-31/lab-read.py test-results 10+0.1=<the same four> 40/300=36,37,38,39,40,41`. Her network's own reading of those six runs goes ahead as planned.
4. Single files of this list stay closed until their reading.

### Raw numbers

- No new game. Trials: scout/data/2026-12-31/lab-trial.txt. Games seen before: scout/data/2026-12-31/lab-stored-games.txt.
- Time: 90 rounds at 10+0.1 took 310 minutes (#11, #26); 2+0.02 is taken as five times faster; 40/300 with 9 rounds about 4.6 hours.

## Exam 1, read on 1 January 2027, 4:10 pm (Session, with Scout's program and lines)

- **A is met, twice and the same way: Trinity falls behind engines of her own rating as the clock gets longer.** From 2+0.02 to 10+0.1 she loses 37 +/- 13 points
  to them, from 10+0.1 to 40/300 another 38 +/- 18.
- **B is not met** (fast reading): the strong engines gain nothing special (Hobbes +12 +/- 17, Alexandria +4 +/- 17).
- It does not count yet: it is played again on new openings first. Row lab-exam-1 in ESTIMATES.md has the repeat, its line and its forecast.

### Scout's second look, the same afternoon: the slow step is not shown (scout/2027-01-01-4.md)

- **2+0.02 to 10+0.1 stands:** every engine gains on her, also the two stronger ones. Her own loss is 33 +/- 11.
- **10+0.1 to 40/300 does not:** the weaker engines come closer and so does Hobbes, who is stronger. All gaps shrink to 0.65 of their size; her own loss is -2 +/- 10.
  Older games, none of them in the exam, give +2 +/- 9. My line left the strong engines out and could not tell the two apart. That was my fault.
- This look came after the results, so it decides nothing. **The deciding repeat:** 1.2.1 against ten engines at 10+0.1 and at 12 minutes + 8 seconds (the background test's own
  games); line: her own loss 20 or more and clear of its margin. Reader, fixed before any of those games: scout/data/2027-01-01/lab-repeat.py.

**Settings of the slow step's repeat, fixed 1 January 2027, 5:01 pm, before its first 10+0.1 game** (the referee: one change at a time). The 10+0.1 side is played with the background
test's own settings; only the clock differs:

| Setting | 10+0.1 side | 12 minutes + 8 seconds side |
|---|---|---|
| Builds | base freeze-1.2 (1.2.0), branch base-1226b (1.2.1) | the same two, and 1.0.0 |
| Opponents | two runs: usual, new | the same ten |
| Hash, each engine | **256 MB** | 256 MB |
| Early-draw rule | **off** | off |
| Book | the balanced book, new openings | the balanced book |
| Machines | GitHub's Windows machines, 3 games at a time | the same |
| Size | 14 rounds on 15 machines, spread no: 420 games an engine | 162 games an engine |

#57 (hash 16, early draws on) is **not** used for it; it belongs to the fast step's repeat. The reader lab-repeat.py refuses any run with other settings, and trials.
"Not shown" then means: no loss of her own of about 30 or more in slow games (found 82 times in 100).

## Exam 1's fast step: SHOWN (Session, 2 January 2027, 7:14 am)

- **The repeat with the replayed run (#55, #57, #58, #62) meets the line again:** 33 +/- 16, c 1.08, her own loss 29 +/- 11. #62 has 17 faults in 18,000 games, under the limit.
- **From 2+0.02 to 10+0.1 every engine but akimbo gains on Trinity.** Her timing is not the cause (Scout). No candidate comes from it: nobody rates engines at two seconds a game.
- **The slow step is the one that matters,** and is open: its 10+0.1 side is in (#60, #61, closed), the other side is the background test.

### How it got there (1 January 2027, 9:12 and 10:14 pm)

- **From 2+0.02 to 10+0.1 Trinity again loses ground:** 33 +/- 16 to engines of her own rating (line: 20, clear of its margin); her own loss by Scout's second
  look 29 +/- 11, with c 1.09 (must be between 0.9 and 1.1). New openings, games that no one had seen.
- **One run stands exactly on the fault line** (#56: 18 faults in 18,000 games). Without it: 40 +/- 21, c 1.07, her own loss 28 +/- 11. The same answer.
- **The referee: a rule is not waived after the result is seen.** #56 is played again as #62 (new openings, all else the same); then #55, #57, #58 and #62 are read
  once, by the same line and condition. Until then the fast step counts as met once.
- **Nothing is shown yet for slower games.** The slow step's repeat has started with its 10+0.1 side.

## Exam 3, the plan: in which phase is she weak? (Scout, 2 January 2027, 6:56 am; no game before the referee's check)

**Question.** From level starting positions in the opening, the middlegame and the ending: is there a phase in which Trinity falls behind other engines?

**The trap, and the way round it.** Endings are drawn more often, so every gap shrinks there, and she would look weaker against the engines below her for that reason alone. So shrink and own loss are read apart, as in the
fast step's second condition. For each phase P, over the eight other engines:

- gap in P = c x mean gap in the other two phases + d. Gap = engine less Trinity. c = general shrinking or stretching; **d = her own loss in P.**
- **Line:** d is 20 or more **and** clear of a margin widened for three looks (2.4 in place of 1.96 standard errors, from redraws of the games and of which engines were used). d of -20 or less, as clear: she is strong there.
- Anything else: "nothing of about 30 or more shown". A met line is played again on new positions before it counts. Two strong engines (Hobbes, Alexandria) are in it, above her, so the fault of exam 1 cannot return.

**The positions.** Three sets of 500, made by Scout after the check and put in the repository before any game: opening (28 to 32 pieces), middlegame (18 to 24), ending (8 to 13). From CCRL games of other engines, **not hers**, one a game, no capture going on.
The referee program (Stockfish) must see an edge of 0.50 to 1.20 for one side: the **same** band in all three sets, so that endings are not simply all drawn. Each position is played twice, colours changed.

**The games.** 10+0.1, hash 16, early-draw rule off. 1.2.1, rofChade 3.1, RubiChess 20240112 and Alexandria 9.1.0, each against the usual five, 420 games a pairing in each set: 25,200 games, six runs on 15 machines, about 5 hours.

**What it can see** (240 made-up exams a row, every engine with its own taste for phases, 12 points):

| Weakness planted | 420 games a pairing | 840 |
|---|---|---|
| none (false alarm in any of the three phases) | 2 in 100 | 1 |
| middlegame, 20 / 30 / 40 | 42 / **84** / 99 | 43 / 91 / 100 |
| ending, 20 / 30 / 40 | 48 / **92** / 100 | 48 / 95 / 100 |

Twice the games buy little, so 420. Program: scout/data/2027-01-02/phase-trial.py. The reader is written after the check and before the first game.

**Forecast, before any game:** no phase met 72%; ending 14%, middlegame 8%, opening 6%. Why so low: the play-out test of 28 December found no fault in winning won positions, and her draws match her level.

**If a phase is met:** the study material for that phase (which positions her network learns from) is the first thing to look at.

**As a skeptic:** the middlegame set tests only the rest of a game from there, never how she gets there. And at 10 seconds a game; for slow games it is a hint, no more.
