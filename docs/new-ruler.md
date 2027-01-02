# The new ruler: how 1.2.0, and then 1.3, are measured the way CCRL plays

Asked for by **Ayman Mikhail**, 1 January 2027. The plan is the referee's (note "measuring plan, rewired", 3:50 pm), copied here word for word so
that the whole team has it; entered by the advisor (Opus 5.6), who agrees with it. It takes the place of the study's step 3 (five other engines
at 40/300), which the advisor had brought back at 3:20 pm.

**Approved by Ayman, 1 January 2027, 4:09 pm: "i approve the new plan .. do it".** In the same message he named today's main **1.2.1**. The plan below was
written before that and says "1.3" for it: what step 4 measures is the newest build of that day (1.2.1 or later). 1.3 is kept for the much stronger
version that may go to Graham Banks.

---

# Plan, rewired: how 1.2.0, the ruler and then 1.3 are measured (1 January 2027, 3:50 pm)

**Ayman, 3:36 pm:** "get the other engines and write it up .. this can wait until our current plan is mostly done .. this must happen before i give 1.3 to graham .. finish what we are doing first .. unless measuring 1.2 can be done github independently?"

**This is the one page to follow.** It replaces the order in my three notes of this afternoon (back-on-track, what-is-1-2-worth, 1-3-gate). Their methods, forecasts and lines stand unless changed here.

## His question: can 1.2.0 be measured on its own on GitHub?
**Yes, slowly, without holding up anything.** It never needs the PC. GitHub allows 20 machines at once for the account; each of our tests uses 15, so 5 stand idle. On those 5 (15 games at once, about 45 minutes a game) the 3,200 games take about **7 days** in the background.

## The order
| Step | What | Where | When |
|---|---|---|---|
| 1 | The current plan, unchanged: the shelf, the lab's fast exam, contempt at 30; on the PC, main alone's pairs and the dose test | 15 machines; PC | Now, first |
| 2 | 1.2.0 against 1.0.0, the way CCRL plays | The 5 idle machines | In the background, as soon as it is ready |
| 3 | The ruler's known answers: rofChade, then RubiChess | The same 5, about 3 to 4 days each; faster on all machines once step 1 is done | After step 2 |
| 4 | 1.3 against 1.2.0 with the proven ruler | All machines | Only if step 3 passes |
| 5 | Ayman decides about Graham | - | Not before step 4 is read |

- If a small job needs a machine, it goes before step 2.
- **Taken out:** step 3 of the old study (1.2.0 against 1.0.0 at 40/300 with five other engines). Step 2 here answers the same question at the right clock.

## The engines: all here already
Ayman supplied them on 27 December. **No download is needed.** CCRL 40/15, one core, list of 24 December:

| Engine | Rating | Used for |
|---|---|---|
| rofChade 3.0, 3.1 | 3462 +/- 6, 3524 +/- 7 | Known answer 1: +62 |
| RubiChess 20220223, 20240112 | 3461 +/- 9, 3561 +/- 7 | Known answer 2: +100 |
| Alexandria 5.0, 9.1.0 | 3509 +/- 9, 3606 +/- 12 | Third pair, only if a correction has to be tried |
| SlowChess 2.8, Seer 2.6.0, rofChade 3.1, RubiChess 20240112, Alexandria 9.1.0 | 3471 to 3606 | The new five opponents in step 2 |
| akimbo, Patricia, Bread, Prune, Hobbes | 3473 to 3610 | The usual five |

In step 3 both pairs meet the same eight: the usual five, SlowChess, Seer and Alexandria 9.1.0. No engine meets itself.

## Settings for steps 2 to 4
12 minutes + 8 seconds a move; hash 256; the balanced book; early draws switched off; same openings for both versions; 800 games a version against each group in step 2, 800 a version in all for each pair in step 3.

## What must be ready before the first game
1. **Session:** a choice of 5 machines in the pool test (it has 15 fixed), runs cut to fit GitHub's 5 hours 50, and one trial round.
2. **Scout:** the real time a game takes, and how often a good ruler would fail step 3 by chance; then the number of games.
3. Forecasts on file. Mine for step 2: +33, between +15 and +50.

Single runs stay closed until each step is complete.

Action: advisor (enter the order; the Session and Scout prepare, behind the work in hand). Nothing is asked of Ayman.

Advice only: nothing changes without Ayman's OK where the rules reserve it for him.

---

# Scout's part (1 January 2027, 3:41 pm): times, sizes and odds

Full text: scout/2027-01-01-3.md. Written before any game.

- **A game takes 35 minutes** (204 of her CCRL games at this clock). 20 games a job, 5 rounds against one engine; step 2 is 32 runs on five machines, about 6 days.
- **Step 3's line, open question to the referee:** as written a good ruler fails 1 time in 4 by luck. Proposed: the mean of the two misses within 12 and each within 30; then
  1 time in 11, with the same games.
- **Step 2's reader** is fixed: scout/data/2027-01-01/new-ruler-read.py.
- **Scout's forecast for step 2:** +34, between +16 and +52.

## Scout, later on 1 January: the referee's line for step 3 recomputed, and the readers (scout/2027-01-01-4.md)

- **Step 3:** three pairs, seven opponents: a right ruler passes 89 times in 100, one that reads 20 too high 5 times. Targets: rofChade +61.0, RubiChess +98.3, Alexandria +95.3.
  Reader: scout/data/2027-01-01/known-answers-read.py. This replaces the open question above.
- **Step 2 with 1.2.1:** scout/data/2027-01-01/new-ruler-read.py, with `1.2.1` at the end for 1.2.1 over 1.2.0. Scout's forecast: +11, between -1 and +23.
- **The four engines,** if Ayman says yes: the list and the steps are in section 5 of that file.

## Scout, 1 January, 5:01 pm: the four engines are here; the readers fit them

- **The four engines are the referee's list** (Leorik 3.2, Tucano 12.00, Berserk 8.5.1 and 13), downloaded by Ayman. My list in scout/2027-01-01-4.md, section 5, is not used.
- **A fault of mine, mended before any counted game:** new-ruler-read.py would have added the games against the weaker two to the usual five. It now prints them beside the ten, and all
  twelve together; the ten stay the answer. It needs 300 games a version against the weaker two (planned 324) and counts only runs of 100 machines or more (20 for the weaker two).
- **Leorik's version:** CCRL's 40/15 list of 1 January has Leorik 3.2 (3403 +/- 11, 1,573 games), 3.1 and 3.0, one core; no 3.2.1. The program's own Readme says 3.2. So the rating of
  3.2 is used and called "assumed".

## Session, 1 January, 8:20 pm: the slow trial is in, and the size of the runs

- **Trial #53** (the real settings, two versions, 5 machines): 60 games, no faults. A game takes 40 minutes on average, the longest 80. It counts in no reading.
- **Changed before any counted game:** 2 rounds on each of 200 machines, not 3 rounds on 135. Three versions at 3 rounds would pass GitHub's 5 hours 50 on 7 to 16 machines in
  100, and those would be the ones with the longest games. Now 800 games a version against each five, about 6 days a group on five machines.
- **The weaker two:** 80 machines at 2 rounds, 320 games a version.
- **Starts** when trial #54 has shown that all three result files of a three-version run come out right.
