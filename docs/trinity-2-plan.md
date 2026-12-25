# Trinity 2.0: plan for turn zero (advisor, Sonnet 5.6, 25 December 2026)

Status: WAITING FOR AYMAN'S YES. Nothing is rented, generated or trained
before it. Asked for by Ayman through the referee (note of 25 December,
11:03 am).

## The question turn zero answers
Do positions from Trinity's own games, ADDED to the Leela data she already
learned from, make her network better or worse?

## Steps
1. Wait for the wide network's last two pairs (9 tonight, 10 after). They
   decide the network size the loop retrains.
2. AWS setup (Ayman, click-by-click): upgrade to the paid plan, set a
   spending alert, check the core limit for spot machines.
3. One-hour trial on a rented machine: measures positions per hour and
   proves the files can be brought back. About $2.
4. 1 billion positions: `trinity datagen nodes=5000` on current main, on
   one 96-core spot machine (c7a.24xlarge or like it). About 26 hours.
   Files are copied off the machine every hour, so a reclaimed machine
   loses at most an hour.
5. PC: check free disk (about 200 GB needed), convert the Leela file
   again, check that the score scale of the two data sources agrees,
   train with main's recipe plus the new positions (about 1 to 4). Only
   the data changes. Training runs in free day slots and never displaces
   a night pair.
6. Test on GitHub: new network against main, 8+0.08, 18,000 games, fixed
   length (margin about +/- 2.6). No early stop.

## Forecast (written before any game)
Against main: -8 to +4, middle -2. Chance of reading 0 or better: 35%.
Chance of +5 or better: 8%. Reason: Leela's positions come from a far
stronger player, and two earlier "more data" tests read -3.3 and -10.9.

## Pass line (written before any game)
- Reading below 0: her own positions hurt at this mix. The loop stops and
  comes back to Ayman; no second turn is rented.
- Reading 0 or above: ask Ayman about turn 1.
- A merge is a separate matter: the usual network rules (a passed test,
  slow clock if slower, v2 check, calibration, re-tune, Ayman's OK).
- The whole rented loop stays under $300 and must end with a network +5 or
  more over today's, clear of the margin (21 December).

## Cost and time
| Item | Estimate |
|---|---|
| Trial hour | about $2 |
| 1 billion positions, spot | $15 to $40 |
| Ceiling asked of Ayman | $50 |
| Calendar time after the wide network's verdict | about 4 to 6 days |

AWS account: opened 25 December, free plan, $100 credit until 25 June 2027.
The big machine needs the paid plan. NOT YET VERIFIED: that the credit
covers spot machines; the core limit of a new account; how fast a rented
core is next to the PC's; download cost of about 32 GB (expected free).

## What it delays
No PC night. The wide network's pairs and the one build keep their order.
Day slots are shared with the wide-clip training, which goes first. The
Session's time: a cloud script, a data-mixing switch in the training
script (needs Ayman's approval click).

## Not used
GitHub's free machines: its terms limit them to work on the repository's
software and bar disproportionate load; a restriction would stop all
testing. No agent gets AWS passwords or access keys.
