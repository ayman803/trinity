# Trinity team conversation page.
# Reads the referee repository (inbox/, verdicts/ and their commit history),
# trinity's advisor-notes.md and the needs-ayman notices (a JSON file from the
# GitHub REST API), and writes one self-contained HTML page that shows the
# agents' exchanges as threads, newest first.
#
# Usage: python3 -I build_conversation.py <referee dir> <trinity dir> <out.html>
#        [--issues issues.json] [--comments comments.json] [--days 7]
import sys, os, re, json, html, subprocess, datetime as dt

args = sys.argv[1:]
def opt(name, default=None):
    if name in args:
        i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
    return default
ISSUES = opt('--issues'); COMMENTS = opt('--comments'); DAYS = int(opt('--days', '7'))
REF, TR, OUT = args[0], args[1], args[2]

UTC = dt.timezone.utc
def pacific(t):
    # Pacific time without a tz database: PST (UTC-8) from the first Sunday of
    # November to the second Sunday of March, PDT (UTC-7) otherwise.
    y = t.year
    def nth_sunday(month, n):
        d = dt.datetime(y, month, 1, tzinfo=UTC)
        d += dt.timedelta(days=(6 - d.weekday()) % 7)
        return d + dt.timedelta(weeks=n - 1)
    start = nth_sunday(3, 2) + dt.timedelta(hours=10)   # 2 am PST
    end = nth_sunday(11, 1) + dt.timedelta(hours=9)     # 2 am PDT
    off = -7 if start <= t < end else -8
    return t + dt.timedelta(hours=off), ('PDT' if off == -7 else 'PST')

NOW = dt.datetime.now(UTC)
SINCE = NOW - dt.timedelta(days=DAYS)

def git(*a, cwd=REF):
    return subprocess.run(['git', '-C', cwd, *a], capture_output=True, text=True).stdout

def who_from_commit(author, subject, text):
    s = subject
    if s.startswith('Referee'): return 'Referee'
    if s.startswith('Advisor reply'): return 'Advisor'
    m = re.match(r'Trinity inbox \(([^)]+)\)', s)
    if m:
        n = m.group(1).lower()
        if 'scout' in n: return 'Scout'
        if 'check' in n: return 'Check-in'
        if 'session' in n: return 'Session'
        return m.group(1)
    if s.startswith('Trinity inbox'): return 'Session'
    if s.startswith('Trinity:'): return 'Advisor'
    head = text[:400].lower()
    for k, v in (('(session', 'Session'), ('(scout', 'Scout'), ('advisor', 'Advisor')):
        if k in head: return v
    return 'Team'

# ---- referee repository: inbox items and verdicts, with their first commit
def first_commit(path):
    out = git('log', '--diff-filter=A', '--follow', '--format=%aI|%an|%s', '--', path).strip().splitlines()
    if not out: return None
    t, a, s = out[-1].split('|', 2)
    return dt.datetime.fromisoformat(t).astimezone(UTC), a, s

msgs = []   # dicts: thread, when, who, title, body, action
def title_and_body(text):
    lines = text.strip().splitlines()
    title = lines[0].lstrip('# ').strip() if lines else ''
    return title, '\n'.join(lines[1:]).strip()

def stem_of(name):
    s = name[:-3] if name.endswith('.md') else name
    return re.sub(r'-advisor-reply(-\d+)?$', '', s)

for folder in ('inbox', 'verdicts'):
    d = os.path.join(REF, folder)
    if not os.path.isdir(d): continue
    for name in sorted(os.listdir(d)):
        if not name.endswith('.md'): continue
        if 'trinity' not in name and 'referee-note' not in name: continue
        fc = first_commit(f'{folder}/{name}')
        if not fc: continue
        when, author, subject = fc
        if when < SINCE: continue
        text = open(os.path.join(d, name), encoding='utf-8', errors='replace').read()
        title, body = title_and_body(text)
        if folder == 'verdicts':
            who = 'Referee'
        else:
            who = who_from_commit(author, subject, text)
        action = ''
        m = re.search(r'^\**Action:?\**\s*(.+)$', text, re.M)
        if m: action = m.group(1).strip()
        msgs.append({'thread': 'ref:' + stem_of(name), 'when': when, 'who': who,
                     'title': title, 'body': body, 'action': action})

# ---- advisor notes (advisor to the Session) and their Done / Not done lines
notes_path = os.path.join(TR, 'advisor-notes.md')
if os.path.exists(notes_path):
    text = open(notes_path, encoding='utf-8', errors='replace').read()
    parts = re.split(r'^## ', text, flags=re.M)
    for p in parts[1:]:
        head, _, rest = p.partition('\n')
        m = re.match(r'(\d{4}-\d\d-\d\d)\s+(\d{1,2}):(\d\d)\s*(am|pm)\s*(PST|PDT)?\s*\(([^)]*)\):?\s*(.*)', head, re.I)
        if not m: continue
        d, hh, mm, ap, zone, by, title = m.groups()
        h = int(hh) % 12 + (12 if ap.lower() == 'pm' else 0)
        off = 7 if (zone or 'PST').upper() == 'PDT' else 8
        when = dt.datetime.fromisoformat(f'{d}T{h:02d}:{mm}:00').replace(tzinfo=UTC) + dt.timedelta(hours=off)
        if when < SINCE: continue
        note_lines, replies = [], []
        for line in rest.splitlines():
            if re.match(r'^(Done|Not done)\b', line.strip()):
                replies.append(line.strip())
            elif replies and line.strip() and not line.startswith('#'):
                replies[-1] += ' ' + line.strip()
            else:
                note_lines.append(line)
        key = 'note:' + d + head[:40]
        msgs.append({'thread': key, 'when': when, 'who': 'Advisor', 'title': 'Note for the team: ' + title,
                     'body': '\n'.join(note_lines).strip(), 'action': ''})
        for r in replies:
            mm2 = re.search(r'\((?:[^,()]*,\s*)?(\d{1,2}) December,?\s*(\d{1,2}):(\d\d)\s*(am|pm)', r)
            rw = when + dt.timedelta(seconds=1)
            if mm2:
                day, hh2, mi2, ap2 = mm2.groups()
                h2 = int(hh2) % 12 + (12 if ap2 == 'pm' else 0)
                try:
                    rw = dt.datetime(when.year, 12, int(day), h2, int(mi2), tzinfo=UTC) + dt.timedelta(hours=8)
                except ValueError:
                    pass
            who = 'Session'
            if re.match(r'^(Done|Not done)\s*\((advisor|scout)', r, re.I):
                who = 'Advisor' if 'advisor' in r[:30].lower() else 'Scout'
            msgs.append({'thread': key, 'when': max(rw, when + dt.timedelta(seconds=1)), 'who': who,
                         'title': '', 'body': r, 'action': ''})

# ---- needs-ayman notices (the Session asking Ayman) and their comments
if ISSUES and os.path.exists(ISSUES):
    issues = json.load(open(ISSUES))
    comments = json.load(open(COMMENTS)) if COMMENTS and os.path.exists(COMMENTS) else {}
    for i in issues:
        when = dt.datetime.fromisoformat(i['created_at'].replace('Z', '+00:00'))
        if when < SINCE: continue
        key = f"issue:{i['number']}"
        msgs.append({'thread': key, 'when': when, 'who': 'Session',
                     'title': f"#{i['number']} {i['title']}", 'body': i.get('body') or '',
                     'action': 'Open notice' if i.get('state') == 'open' else 'Closed'})
        for c in comments.get(str(i['number']), []):
            cw = dt.datetime.fromisoformat(c['created_at'].replace('Z', '+00:00'))
            body = c.get('body') or ''
            login = (c.get('user') or {}).get('login', '')
            if login != 'ayman803': who = 'Someone else (' + login + ')'
            elif re.search(r'—\s*the\s+(Session|advisor|referee|Scout)', body, re.I):
                who = re.search(r'—\s*the\s+(\w+)', body, re.I).group(1).capitalize()
            else: who = 'Ayman'
            msgs.append({'thread': key, 'when': cw, 'who': who, 'title': '', 'body': body, 'action': ''})

# ---- group into threads
threads = {}
for m in msgs:
    threads.setdefault(m['thread'], []).append(m)
order = sorted(threads.values(), key=lambda ms: max(x['when'] for x in ms), reverse=True)

def md(text):
    out, in_list = [], False
    for raw in text.splitlines():
        line = html.escape(raw.rstrip())
        line = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', line)
        line = re.sub(r'`([^`]+)`', r'<code>\1</code>', line)
        line = re.sub(r'(https?://[^\s<)]+)', r'<a href="\1" target="_blank" rel="noopener">\1</a>', line)
        if re.match(r'^#{1,6} ', raw):
            if in_list: out.append('</ul>'); in_list = False
            out.append('<p class="h">' + re.sub(r'^#{1,6} ', '', line) + '</p>')
        elif re.match(r'^\s*[-*] ', raw) or re.match(r'^\s*\d+\. ', raw):
            if not in_list: out.append('<ul>'); in_list = True
            out.append('<li>' + re.sub(r'^\s*([-*]|\d+\.) ', '', line) + '</li>')
        elif not raw.strip():
            if in_list: out.append('</ul>'); in_list = False
        else:
            if in_list: out.append('</ul>'); in_list = False
            out.append('<p>' + line + '</p>')
    if in_list: out.append('</ul>')
    return '\n'.join(out)

def fmt(t):
    p, z = pacific(t)
    return p.strftime('%a %d %b, ') + p.strftime('%I:%M %p').lstrip('0').lower() + ' ' + z

def thread_title(ms):
    first = sorted(ms, key=lambda x: x['when'])[0]
    t = first['title'] or first['body'][:80]
    t = re.sub(r'^(Verdict|Referee note to the advisor|Trinity):?\s*', '', t)
    return t

ROLE = {'Advisor': 'adv', 'Referee': 'ref', 'Session': 'ses', 'Scout': 'sco', 'Check-in': 'chk', 'Ayman': 'aym'}
cards = []
for ms in order:
    ms = sorted(ms, key=lambda x: x['when'])
    last = ms[-1]
    actions = [m['action'] for m in ms if m['action']]
    badge = ''
    if actions:
        a = actions[-1]
        cls = 'need' if 'Needs Ayman' in a or a == 'Open notice' else ('fix' if 'apply' in a.lower() else 'none')
        badge = f'<span class="act {cls}">{html.escape(a[:60])}</span>'
    who_list = ' → '.join(dict.fromkeys(m['who'] for m in ms))
    items = []
    for m in ms:
        role = ROLE.get(m['who'], 'oth')
        body = md(m['body'])
        long_body = len(m['body']) > 700
        title = f'<div class="mt">{html.escape(m["title"])}</div>' if m['title'] else ''
        act = f'<div class="ma">Action: {html.escape(m["action"])}</div>' if m['action'] and m['who'] == 'Referee' else ''
        content = (f'<details><summary>Read all</summary>{body}</details>' if long_body else body)
        preview = ''
        if long_body:
            first_para = next((l for l in m['body'].splitlines() if l.strip() and not l.startswith('#')), '')
            preview = '<p class="pv">' + html.escape(first_para[:300]) + ('…' if len(first_para) > 300 else '') + '</p>'
        items.append(f'<div class="msg {role}"><div class="who">{html.escape(m["who"])}'
                     f'<span class="when">{fmt(m["when"])}</span></div>{title}{preview}{content}{act}</div>')
    cards.append(f'<section class="thread"><header><h2>{html.escape(thread_title(ms))}</h2>'
                 f'<div class="meta">{html.escape(who_list)} · {len(ms)} message{"s" if len(ms) != 1 else ""} · '
                 f'last {fmt(last["when"])}</div>{badge}</header>{"".join(items)}</section>')

waiting = []
if ISSUES and os.path.exists(ISSUES):
    for i in json.load(open(ISSUES)):
        if i.get('state') == 'open':
            waiting.append(f'<li><a href="{html.escape(i["html_url"])}" target="_blank" rel="noopener">#{i["number"]} {html.escape(i["title"])}</a></li>')
wait_html = ('<div class="wait"><b>Waiting on you</b><ul>' + ''.join(waiting) + '</ul></div>') if waiting else '<div class="wait none">Nothing is waiting on you.</div>'
p_now, z_now = pacific(NOW)
page = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trinity team conversation</title>
<meta name="claude:search" content="A running transcript of the messages between the Trinity chess engine project's AI agents: the advisor, the referee, the Session and Scout. Each topic is a thread of signed, timestamped messages, newest first, with notices waiting for the owner at the top. Like a team chat log or message board.">
<style>
:root {{ color-scheme:light dark; --bg:light-dark(#f6f5f2,#161614); --card:light-dark(#fff,#1f1f1d); --ink:light-dark(#1d1d1b,#ecebe6);
  --muted:light-dark(#6b6a66,#a3a19a); --line:light-dark(#e4e2dc,#33322e); --adv:light-dark(#2f5d8a,#7fb0e0); --ref:light-dark(#8a4b2f,#e0a07f);
  --ses:light-dark(#2f7a4f,#7fd0a0); --sco:light-dark(#6b4a8a,#c0a0e0); --chk:light-dark(#5a6b2f,#c0d07f); --aym:light-dark(#a0332a,#f08a80); --oth:light-dark(#555,#aaa); }}
:root[data-theme=light] {{ color-scheme:light }} :root[data-theme=dark] {{ color-scheme:dark }}
@media (prefers-reduced-motion:reduce) {{ *,*::before,*::after {{ animation:none!important; transition:none!important }} }}
* {{ box-sizing:border-box; min-width:0 }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.5 -apple-system, "Segoe UI", system-ui, sans-serif; }}
.wrap {{ max-width:760px; margin:0 auto; padding:16px 14px 48px; }}
h1 {{ font-size:21px; margin:4px 0 2px; }}
.sub {{ color:var(--muted); font-size:13px; margin-bottom:14px; }}
.legend span {{ display:inline-block; margin:0 10px 6px 0; font-size:12px; color:var(--muted); }}
.legend i {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px; vertical-align:middle; }}
.thread {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 14px; margin:12px 0; }}
.thread header h2 {{ font-size:16px; margin:0 0 3px; line-height:1.35; }}
.meta {{ color:var(--muted); font-size:12px; }}
.act {{ display:inline-block; margin-top:6px; font-size:12px; padding:2px 8px; border-radius:10px; border:1px solid var(--line); }}
.act.need {{ color:var(--aym); border-color:var(--aym); font-weight:600; }}
.act.fix {{ color:var(--ses); border-color:var(--ses); }}
.act.none {{ color:var(--muted); }}
.msg {{ border-left:3px solid var(--oth); padding:6px 0 6px 11px; margin-top:12px; }}
.msg.adv {{ border-color:var(--adv) }} .msg.ref {{ border-color:var(--ref) }} .msg.ses {{ border-color:var(--ses) }}
.msg.sco {{ border-color:var(--sco) }} .msg.chk {{ border-color:var(--chk) }} .msg.aym {{ border-color:var(--aym) }}
.who {{ font-weight:650; font-size:13px; }}
.msg.adv .who {{ color:var(--adv) }} .msg.ref .who {{ color:var(--ref) }} .msg.ses .who {{ color:var(--ses) }}
.msg.sco .who {{ color:var(--sco) }} .msg.chk .who {{ color:var(--chk) }} .msg.aym .who {{ color:var(--aym) }}
.when {{ font-weight:400; color:var(--muted); margin-left:8px; font-size:12px; }}
.mt {{ font-weight:600; margin-top:3px; }}
.ma {{ margin-top:4px; font-size:13px; font-weight:600; }}
.msg p {{ margin:5px 0; }} .msg p.h {{ font-weight:650; margin-top:9px; }} .msg ul {{ margin:4px 0 4px 18px; padding:0; }}
.pv {{ color:var(--muted); }}
details summary {{ cursor:pointer; color:var(--adv); font-size:13px; margin:4px 0; }}
code {{ font-size:12.5px; background:var(--line); padding:0 4px; border-radius:4px; }}
a {{ color:var(--adv); overflow-wrap:anywhere; }}
.wait {{ background:var(--card); border:2px solid var(--aym); border-radius:12px; padding:10px 14px; margin:10px 0 4px; }}
.wait.none {{ border-color:var(--line); color:var(--muted); }} .wait ul {{ margin:6px 0 0 18px; padding:0; }}
</style></head><body><div class="wrap">
<h1>Trinity team conversation</h1>
<div class="sub">Messages between the agents over the last {DAYS} days, newest topics first. Built {p_now.strftime('%a %d %b, %I:%M %p').replace(' 0', ' ').lower()} {z_now}; rebuilt every hour.</div>
<div class="legend"><span><i style="background:var(--adv)"></i>Advisor</span><span><i style="background:var(--ref)"></i>Referee</span><span><i style="background:var(--ses)"></i>Session</span><span><i style="background:var(--sco)"></i>Scout</span><span><i style="background:var(--aym)"></i>You</span></div>
{wait_html}
{''.join(cards) if cards else '<p>No messages in this period.</p>'}
</div></body></html>'''
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
open(OUT, 'w', encoding='utf-8').write(page)
print(json.dumps({'threads': len(order), 'messages': len(msgs)}))
