#!/usr/bin/env python3
"""Builds the same engine source in four ways and times them against each
other (24 December 2026; ESTIMATES.md, rows "pgo" and "lto").

  plain   as she is built today (cargo's default release settings)
  lto     one code unit, optimised across the whole program
  pgo     profile-guided: built with counters, run on `bench`, built again
  both    lto and pgo together

Method for pgo: the Rust compiler's two documented switches
(-Cprofile-generate, -Cprofile-use) and its own tool llvm-profdata
(rustup component add llvm-tools).

Timing: the 12 game positions of the PC's speed check, NOT among the bench
positions that make the profile (checked below), each searched to a fixed
depth, so all forms must report the same number of positions (nodes); the
forms take turns, and several copies run at once, as in the tests.

  python3 measure/build_forms.py build <out dir> [--cpu native] [--src .]
  python3 measure/build_forms.py time <out dir> [--rounds 10] [--copies 3] [--depth 13]
"""
import argparse, glob, os, re, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

EXE = ".exe" if os.name == "nt" else ""
FORMS = ["plain", "lto", "pgo", "both"]
LTO = {"CARGO_PROFILE_RELEASE_LTO": "fat", "CARGO_PROFILE_RELEASE_CODEGEN_UNITS": "1"}


def game_positions(src):
    text = open(os.path.join(src, "scripts", "speedcheck.ps1"), encoding="utf-8").read()
    fens = re.findall(r'^\s+"([^"]+ [wb] [^"]+)",?\s*$', text, re.M)
    bench = open(os.path.join(src, "src", "bench.rs"), encoding="utf-8").read()
    assert len(fens) == 12, len(fens)
    assert not [f for f in fens if f.split()[0] in bench], "a timing position is also a bench position"
    return fens


def cargo(src, target, flags, env):
    e = dict(os.environ, RUSTFLAGS=flags, **env)
    r = subprocess.run(["cargo", "build", "--release", "--bin", "trinity", "--target-dir", target],
                       cwd=src, env=e, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-3000:])
    return os.path.join(target, "release", "trinity" + EXE)


def profdata_tool():
    root = subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()
    hits = glob.glob(os.path.join(root, "lib", "rustlib", "*", "bin", "llvm-profdata" + EXE))
    return hits[0] if hits else sys.exit("llvm-profdata is missing: rustup component add llvm-tools")


def build_form(src, out, cpu, form):
    base = f"-C target-cpu={cpu}"
    env = LTO if form in ("lto", "both") else {}
    target = os.path.join(out, "target-" + form)
    if form in ("pgo", "both"):
        raw = os.path.join(out, "raw-" + form)
        exe = cargo(src, target + "-count", f"{base} -Cprofile-generate={raw}", env)
        subprocess.run([exe, "bench"], check=True, stdout=subprocess.DEVNULL)
        merged = os.path.join(out, form + ".profdata")
        subprocess.run([profdata_tool(), "merge", "-o", merged] + glob.glob(os.path.join(raw, "*.profraw")), check=True)
        base += f" -Cprofile-use={merged}"
    exe = cargo(src, target, base, env)
    dest = os.path.join(out, "eng-" + form + EXE)
    with open(exe, "rb") as a, open(dest, "wb") as b:
        b.write(a.read())
    os.chmod(dest, 0o755)
    return form, subprocess.check_output([dest, "bench"], text=True).split()[0]


def search_all(exe, fens, depth):
    """All positions at a fixed depth in one process: (nodes, seconds)."""
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def say(s):
        p.stdin.write(s + "\n"); p.stdin.flush()
    def until(word):
        last = ""
        for line in p.stdout:
            if line.startswith(word):
                return last
            if " nodes " in line:
                last = line
    say("uci"); until("uciok"); say("setoption name Hash value 16"); say("isready"); until("readyok")
    nodes, secs = 0, 0.0
    for f in fens:
        say("ucinewgame"); say("position fen " + f); say("isready"); until("readyok")
        t = time.perf_counter(); say(f"go depth {depth}"); last = until("bestmove")
        secs += time.perf_counter() - t
        nodes += int(re.search(r" nodes (\d+)", last).group(1))
    say("quit"); p.wait()
    return nodes, secs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["build", "time"]); ap.add_argument("out")
    ap.add_argument("--cpu", default="native"); ap.add_argument("--src", default=".")
    ap.add_argument("--rounds", type=int, default=10); ap.add_argument("--copies", type=int, default=3)
    ap.add_argument("--depth", type=int, default=13)
    a = ap.parse_args()
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    if a.what == "build":
        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(lambda f: build_form(a.src, out, a.cpu, f), FORMS))
        for f, b in res:
            print(f"{f}: bench {b}")
        sys.exit(0 if len({b for _, b in res}) == 1 else "STOP: the forms do not search the same tree")
    fens = game_positions(a.src)
    speed, seen = {f: [] for f in FORMS}, set()
    for r in range(a.rounds):
        for f in (FORMS if r % 2 == 0 else FORMS[::-1]):
            exe = os.path.join(out, "eng-" + f + EXE)
            with ThreadPoolExecutor(a.copies) as ex:
                for n, s in ex.map(lambda _: search_all(exe, fens, a.depth), range(a.copies)):
                    seen.add(n); speed[f].append(n / s)
    if len(seen) != 1:
        sys.exit(f"STOP: different node counts at depth {a.depth}: {sorted(seen)}")
    ref = statistics.median(speed["plain"])
    print(f"same positions searched by every form: {seen.pop()} at depth {a.depth}; {a.copies} copies at once, {a.rounds} rounds")
    k = a.copies
    for f in FORMS:
        m = statistics.median(speed[f])
        # paired by round: each round's mean against the plain build's in the same round
        pr = [sum(speed[f][i*k:(i+1)*k]) / sum(speed["plain"][i*k:(i+1)*k]) - 1 for i in range(a.rounds)]
        se = statistics.stdev(pr) / len(pr) ** 0.5 if len(pr) > 1 else 0
        print(f"{f}: median {m:,.0f} a second ({100*(m/ref-1):+.1f}%); by rounds {100*statistics.mean(pr):+.1f}% +/- {196*se:.1f}")


main()
