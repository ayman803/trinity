#!/usr/bin/env python3
"""Positions for the speed profile of 23 December: 24 of the PC's 826 slow games (every 34th in the list),
taken at moves 12, 20, 30, 40, 50 and 65 in turn (the last position if the game is shorter).
   python3 -I profile-positions.py <a Trinity build> <list of game files> <out file of UCI position lines>"""
import importlib.util, sys
sys.dont_write_bytecode = True
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
import os
ek = load("ek", os.path.join(os.path.dirname(os.path.abspath(__file__)), "edge-keeping.py"))
files = [l.split()[0] for l in open(sys.argv[2]) if l.strip()][::34][:24]
games = ek.read_games(sys.argv[1], files)
cyc = [12, 20, 30, 40, 50, 65]
with open(sys.argv[3], "w") as f:
    for j, g in enumerate(games):
        ply = min(2 * (cyc[j % 6] - 1), len(g["moves"]) - 1)
        f.write(ek.ch.where(g["fen"], g["moves"][:ply]) + "\n")
        print(g["file"], "move", ply // 2 + 1, "of", (len(g["moves"]) + 1) // 2)
