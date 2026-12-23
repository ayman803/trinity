#!/usr/bin/env python3
"""A callgrind file (plain positions and names; with or without --cache-sim=yes) summed into a few groups.
   python3 -I profile-groups.py <callgrind out> <source root>
Columns: share of instructions; with cache simulation also the share of estimated cycles
(instructions + 10 x first-level misses + 100 x last-level misses, callgrind's own estimate) and the misses."""
import collections, os, re, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "profile-read.py")).read().replace("\nmain()\n", "\n")
ns = {}; exec(src, ns); fn_ranges = ns["fn_ranges"]
path, root = sys.argv[1], os.path.abspath(sys.argv[2])
events = ["Ir"]; ranges = {}
def written(f, line):
    if f and f.startswith(root):
        if f not in ranges: ranges[f] = fn_ranges(f)
        c = [r for r in ranges[f] if r[0] <= line <= r[1]]
        return os.path.basename(f) + ":" + (max(c, key=lambda r: r[0])[2] if c else "-")
    if f and "/rustc/" in f: return "lib:" + f.split("/")[-1]
    return "c:" + os.path.basename(f or "?")
def group(fn, w):
    fn = fn or ""
    if "Shared>::new" in fn or "rdl_alloc_zeroed" in fn or "Searcher>::new" in fn or "Network" in fn and "load" in fn: return "start-up (not play)"
    if "memset" in fn: return "clearing memory (memset)"
    if "memcpy" in fn or "memmove" in fn: return "copying memory (memcpy)"
    if w == "nnue.rs:update_into": return "network: updating the first layer after a move"
    if "RefreshCache" in fn or w == "nnue.rs:refresh": return "network: rebuilding the first layer after a king move"
    if "::evaluate" in fn or w.startswith("nnue.rs:evaluate") or w.startswith("nnue.rs:screlu"): return "network: the output layer (evaluate)"
    if "qsearch" in fn and w in ("lib:avx2.rs", "lib:simd.rs", "lib:step_by.rs"): return "network: the output layer (evaluate)"
    if w.startswith("nnue.rs:"): return "network: finding which inputs changed"
    if "movegen::generate" in fn or w.startswith("movegen.rs:"): return "generating moves"
    if "see_ge" in fn: return "exchange test (SEE)"
    if "score_moves" in fn or "quiet_score" in fn or w in ("search.rs:cont_score", "search.rs:quiet_score", "search.rs:score_moves", "search.rs:score_quiets"): return "giving moves their order scores"
    if w in ("search.rs:pick", "search.rs:score"): return "picking the next move"
    if "make_move" in fn or w.startswith("board.rs:make_move") or w == "board.rs:move_piece": return "making a move on the board"
    if w.startswith("tt.rs:") or "TranspositionTable" in fn: return "hash table"
    if "negamax" in fn: return "the search itself (main)"
    if "qsearch" in fn: return "the search itself (quiescence)"
    if "update_quiet_histories" in fn or "update_" in fn: return "history updates"
    return "other"
tot = None; g = {}; cur_file = cur_fn = fl = None; skip = False
for l in open(path, errors="replace"):
    l = l.rstrip("\n")
    if not l: continue
    if l.startswith("events:"): events = l.split()[1:]; tot = [0] * len(events); continue
    if l.startswith("fl="): fl = cur_file = l[3:]; continue
    if l.startswith(("fi=", "fe=")): cur_file = l[3:]; continue
    if l.startswith("fn="): cur_fn = re.sub(r"'\d+$", "", re.sub(r"::h[0-9a-f]{16}$", "", l[3:])); cur_file = fl; continue
    if l.startswith("calls="): skip = True; continue
    if l[0].isdigit():
        if skip: skip = False; continue
        p = l.split(); line = int(p[0]); v = [int(x) for x in p[1:]] + [0] * (len(events) - len(p) + 1)
        if tot is None: tot = [0] * len(events)
        k = group(cur_fn, written(cur_file, line))
        a = g.setdefault(k, [0] * len(events))
        for i, x in enumerate(v[:len(events)]): a[i] += x; tot[i] += x
ix = {e: i for i, e in enumerate(events)}
def cest(a):
    if "D1mr" not in ix: return a[ix["Ir"]]
    return a[ix["Ir"]] + 10 * (a[ix["I1mr"]] + a[ix["D1mr"]] + a[ix["D1mw"]]) + 100 * (a[ix["ILmr"]] + a[ix["DLmr"]] + a[ix["DLmw"]])
play = {k: a for k, a in g.items() if not k.startswith("start-up")}
T = [sum(a[i] for a in play.values()) for i in range(len(events))]
print("events:", " ".join(events))
print("instructions in play: %d ; start-up left out: %d" % (T[0], sum(a[0] for k, a in g.items() if k.startswith("start-up"))))
cache = "D1mr" in ix
if cache:
    print("estimated cycles in play: %d ; first-level data misses %d ; last-level data misses %d" % (cest(T), T[ix["D1mr"]] + T[ix["D1mw"]], T[ix["DLmr"]] + T[ix["DLmw"]]))
print()
print("%-52s %7s %s" % ("group", "instr.", "est.cycles  L1 misses  LL misses" if cache else ""))
for k, a in sorted(play.items(), key=lambda t: -(cest(t[1]) if cache else t[1][0])):
    s = "%-52s %6.1f%%" % (k, 100 * a[0] / T[0])
    if cache:
        s += "  %6.1f%%   %6.1f%%   %6.1f%%" % (100 * cest(a) / cest(T), 100 * (a[ix["D1mr"]] + a[ix["D1mw"]]) / max(1, T[ix["D1mr"]] + T[ix["D1mw"]]), 100 * (a[ix["DLmr"]] + a[ix["DLmw"]]) / max(1, T[ix["DLmr"]] + T[ix["DLmw"]]))
    print(s)
