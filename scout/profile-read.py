#!/usr/bin/env python3
"""Read a callgrind file written with --compress-pos=no --compress-strings=no and say where the
instructions go: by source file, and by the function each source line belongs to (so code the
compiler has folded into its caller is still counted where it was written).
   python3 -I profile-read.py <callgrind out> <source root, e.g. /home/user/trinity/src> [lines to list, default 45]"""
import collections, os, re, sys

def fn_ranges(path):
    """(first line, last line, name) of every fn in a Rust source file, by brace depth; nested fns keep their own."""
    out, stack, depth = [], [], 0
    try:
        lines = open(path, errors="replace").read().split("\n")
    except OSError:
        return []
    pending = None
    for i, l in enumerate(lines, 1):
        code = re.sub(r'//.*', '', l)
        code = re.sub(r'"(\\.|[^"\\])*"', '""', code)
        code = re.sub(r"'(\\.|[^'\\])'", "''", code)
        m = re.search(r'\bfn\s+([A-Za-z_][A-Za-z0-9_]*)', code)
        if m and pending is None:
            pending = (m.group(1), i)
        for ch in code:
            if ch == '{':
                if pending is not None:
                    stack.append((pending[0], pending[1], depth)); pending = None
                depth += 1
            elif ch == '}':
                depth -= 1
                if stack and stack[-1][2] == depth:
                    nm, st, _ = stack.pop(); out.append((st, i, nm))
            elif ch == ';' and pending is not None and depth == (stack[-1][2] + 1 if stack else 0):
                pending = None          # a declaration without a body
    return out

def main():
    path, root = sys.argv[1], os.path.abspath(sys.argv[2])
    top = int(sys.argv[3]) if len(sys.argv) > 3 else 45
    by_file = collections.Counter(); by_line = collections.Counter(); by_obj_fn = collections.Counter()
    cur_file = cur_fn = None; fl = None; skip = False; total = 0
    for l in open(path, errors="replace"):
        l = l.rstrip("\n")
        if not l: continue
        if l.startswith("fl="): fl = cur_file = l[3:]; continue
        if l.startswith(("fi=", "fe=")): cur_file = l[3:]; continue
        if l.startswith("fn="): cur_fn = l[3:]; cur_file = fl; continue
        if l.startswith("calls="): skip = True; continue
        if l[0].isdigit():
            if skip: skip = False; continue      # the cost of a call, counted in the callee
            p = l.split()
            if len(p) < 2: continue
            line, cost = int(p[0]), int(p[1])
            total += cost; by_file[cur_file] += cost; by_line[(cur_file, line)] += cost; by_obj_fn[(fl, cur_fn)] += cost
    print("instructions counted: %d" % total)
    def short(f):
        f = f or "?"
        if f.startswith(root): return "src" + f[len(root):]
        m = re.search(r'/(registry/src/[^/]+/)?([^/]+/src/.*)$', f)
        if "/rustc/" in f: return "rust library: " + f.split("/library/")[-1]
        return m.group(2) if m else f
    print("\nBy source file (2% and more):")
    for f, c in by_file.most_common():
        if c < 0.005 * total: break
        print("  %5.1f%%  %s" % (100 * c / total, short(f)))
    ranges = {}
    by_fn = collections.Counter()
    for (f, line), c in by_line.items():
        if f and f.startswith(root):
            if f not in ranges: ranges[f] = fn_ranges(f)
            cands = [r for r in ranges[f] if r[0] <= line <= r[1]]
            nm = max(cands, key=lambda r: r[0])[2] if cands else "(outside a fn)"
            by_fn[(short(f), nm)] += c
        else:
            by_fn[(short(f), "")] += c
    print("\nBy the function the code was written in (0.7% and more):")
    for (f, nm), c in by_fn.most_common(top):
        if c < 0.007 * total: break
        print("  %5.1f%%  %s %s" % (100 * c / total, f, nm))
    print("\nBy compiled function (where the folded code ended up; 1.5% and more):")
    for (f, nm), c in by_obj_fn.most_common(25):
        if c < 0.015 * total: break
        nm2 = re.sub(r'::h[0-9a-f]{16}$', '', nm or '?')
        print("  %5.1f%%  %s" % (100 * c / total, nm2[:110]))

main()
