# Trinity scoreboard, extra data: CCRL weekly history, tournaments, the
# current round (wide network pairs at 40/300, 4-core games).
# Usage: python3 scoreboard_extra.py <trinity dir> <results dir> <out dir>
import re, glob, os, json, sys, csv
TR, RES, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)

# 1. CCRL weekly checks: ccrl/YYYY-MM-DD.md (not the tournament or 4cpu notes)
ccrl = []
for f in sorted(glob.glob(os.path.join(TR, 'ccrl', '20??-??-??.md'))):
    t = open(f, encoding='utf-8', errors='replace').read()
    day = os.path.basename(f)[:10]
    rat = re.findall(r'^- Rating: (\d{4}), error margin \+(\d+)', t, re.M)
    gam = re.findall(r'^- Games: (\d+)', t, re.M)
    rk = re.findall(r'^- Rank: (.*)$', t, re.M)
    r50 = re.search(r'^- Rank 50:.*?\b(3[4-7]\d\d)\b', t, re.M | re.S)
    row = {'date': day, 'rank50': int(r50.group(1)) if r50 else None}
    for i, v in enumerate(('v100', 'v120')):
        if i < len(rat):
            row[v + '_rating'] = int(rat[i][0]); row[v + '_pm'] = int(rat[i][1])
            row[v + '_games'] = int(gam[i]) if i < len(gam) else None
        else:
            row[v + '_rating'] = row[v + '_pm'] = row[v + '_games'] = None
    m = re.match(r'(\d+(?:-\d+)?)', rk[0].split('on the main')[0].strip()) if rk else None
    row['rank'] = m.group(1) if m and 'none' not in rk[0][:12].lower() else None
    row['gap'] = (row['rank50'] - row['v100_rating']) if row['rank50'] and row['v100_rating'] else None
    ccrl.append(row)

# 2. Tournaments (kept by the advisor in ccrl/tournaments.csv)
tours = []
p = os.path.join(TR, 'ccrl', 'tournaments.csv')
if os.path.exists(p):
    for r in csv.DictReader(open(p, encoding='utf-8')):
        g = int(r['games']); pts = float(r['points'])
        r.update(games=g, wins=int(r['wins']), draws=int(r['draws']), losses=int(r['losses']),
                 points=pts, engines=int(r['engines']), score=round(100 * pts / g, 1) if g else None)
        tours.append(r)

# 3. This round: 40/300 calibrations of main and the wide network, 1 thread, since 17 Dec
# A run whose upload failed (as on 19 December, 2026-12-19-01: "Connection
# was reset") has no file in test-results, but its whole result block is in
# the runner's saved output of that job. Such blocks are read from there,
# under the file name the upload would have used (Session, 20 December).
def recovered():
    have = set(os.path.basename(f) for f in glob.glob(os.path.join(RES, 'test-results', 'calibration-*.txt')))
    out = {}
    for f in sorted(glob.glob(os.path.join(RES, 'runner', 'output', '*.txt'))):
        t = open(f, encoding='utf-8', errors='replace').read()
        for m in re.finditer(r"CALIBRATION RESULT for '([^'\n]+)'[^\0]*?Logs: sprt\\results\\(\d{4}-\d\d-\d\d)_(\d\d)-(\d\d)_calibration", t):
            name = f"calibration-{m.group(2)}_{m.group(3)}-{m.group(4)}-{m.group(1)}.txt"
            if name not in have:
                out[name] = m.group(0)
    return out

import fnmatch
def runs(pattern):
    out = []
    texts = [(f, open(f, encoding='utf-8', errors='replace').read())
             for f in glob.glob(os.path.join(RES, 'test-results', pattern))]
    texts += [(n, t) for n, t in recovered().items() if fnmatch.fnmatch(n, pattern)]
    for f, t in texts:
        st = re.search(r'calibration-(\d{4}-\d\d-\d\d)_(\d\d)-(\d\d)-', os.path.basename(f))
        m = re.search(r"CALIBRATION RESULT for '([^']+)'", t)
        if not (st and m and 'tc 40/300' in t):
            continue
        g = [tuple(map(int, x)) for x in re.findall(r'Games: (\d+), Wins: (\d+), Losses: (\d+), Draws: (\d+)', t)]
        e = re.search(r'about (\d+) \(statistical \+/- (\d+)', t)
        out.append({'started': f'{st.group(1)}T{st.group(2)}:{st.group(3)}', 'build': m.group(1),
                    'rating': int(e.group(1)) if e else None, 'plusminus': int(e.group(2)) if e else None,
                    'games': sum(x[0] for x in g), 'wins': sum(x[1] for x in g),
                    'losses': sum(x[2] for x in g), 'draws': sum(x[3] for x in g)})
    return sorted(out, key=lambda r: r['started'])
one = [r for r in runs('calibration-*.txt') if r['build'] in ('main', 'net-wide-main') and r['started'] >= '2026-12-17T16:00']
from datetime import datetime
def ts(r): return datetime.fromisoformat(r['started'])
wide = [r for r in one if r['build'] == 'net-wide-main']; main = [r for r in one if r['build'] == 'main']
pairs, used = [], set()
for w in wide:
    best = min((m for m in main if id(m) not in used and abs((ts(m) - ts(w)).total_seconds()) < 13 * 3600),
               key=lambda m: abs((ts(m) - ts(w)).total_seconds()), default=None)
    if best: used.add(id(best))
    pairs.append({'pair': 0, 'night': min(w['started'], best['started'] if best else w['started'])[:10],
                  'wide': w['rating'], 'main': best['rating'] if best else None,
                  'gap': (w['rating'] - best['rating']) if best else None})
for m in main:
    if id(m) not in used:
        pairs.append({'pair': 0, 'night': m['started'][:10], 'wide': None, 'main': m['rating'], 'gap': None})
pairs.sort(key=lambda r: r['night'])
for i, r in enumerate(pairs, 1): r['pair'] = i

four = [r for r in runs('calibration-*-t4v4.txt') if r['build'] == 'main-t4v4']
for i, r in enumerate(four, 1): r['job'] = i

for name, rows in (('ccrl', ccrl), ('tournaments', tours), ('pairs', pairs), ('fourcore', four)):
    json.dump(rows, open(os.path.join(OUT, name + '.json'), 'w'), indent=0)
print(json.dumps({k: len(v) for k, v in (('ccrl', ccrl), ('tournaments', tours), ('pairs', pairs), ('fourcore', four))}))
