#!/usr/bin/env python3
"""ph work: the accepted work, a page for each piece in ~/.ph/phantom/work, with the source of its yes, its steps and its proof.

  ph work                       what waits for the host user, what stands still, what is at work and what is next (ls --json for a program)
  ph work ID                    the page of a piece

Of the session that has the piece:
  ph work ID going "COMMENT"        a step began or is done, or the plan changed. It wakes nobody
  ph work ID review "COMMENT"       the page of the step is ready for the host user
  ph work ID question "COMMENT"     you cannot go on without an answer: the question with your advice
  ph work ID stuck "COMMENT"        you cannot go on, and why
  ph work ID done "COMMENT"         all of it is finished, with what shows it
  ph work ID piece "WHAT: ITS CHECK"    one more piece of the Verification
  ph work ID checked N "PROOF"      piece N has passed its check against the real thing
  ph work ID failed N "WHY"         its check fails, so it is open again

Of the phantom alone:
  ph work add --title T --project P --yes "THE WORDS" --source SOURCE --ends "WHERE" --guess MINUTES
              [--steps V] [--begins V] [--piece "WHAT: ITS CHECK"]... [--after ID] [--found-in ID]
              SOURCE is where the yes can be looked up: "ledger 2026-12-28 14:08:09", "card dm7", "log 28 14:08" or "note FILE:LINE",
              each in quotes. The time of the yes is taken from there
              --steps V is for small work that never had the others. --begins V is for work whose ADRs have their yes already: it keeps
              R and A as steps that are behind it, with this yes
              MINUTES is what you think. The guess is that times what the last ten pieces took of it
  ph work import FILE           many at once: a line for each, as add and skip take them, and # before a remark. add ... --as NAME gives a piece a
                                name that --after and --found-in of other lines may use. Every line is looked at first, and then all are written
                                or none
  ph work yes ID "THE WORDS" SOURCE     other words of the yes, or another source for them
  ph work first ID              it is the next one
  ph work give ID PANE          to a session, which gets one message with the page
  ph work card SHORT            what the floor calls when a yes is sent: a card with --gives makes its piece and gives it, one with --work ID goes on
                                a step. You get one line on it. On a permission with a comment beside the yes the piece waits for you to give it
  ph work step ID STEP PAGE     Research, ADRs or Verification, and the page to look at
  ph work approved ID STEP "THE WORDS" SOURCE    the next step begins
  ph work end ID PROOF WHO [--why "REASON"]      PROOF is commit REPO SHA, file PATH or page ADDRESS. WHO has looked at it, and is not the
              session that did it. A commit has to be in main. The reason is asked for if the guess was far off.
              Its card goes from in progress by itself, and so it does after drop
  ph work drop ID "REASON"      SOURCE of a later no, or the ID that replaces it
  ph work check                 whether each source has its words and each proof is there, each yes has its piece, also one in a comment, on a page
                                or in the chat, what stands still, what has nothing new for an hour while its session works, and what is
                                under next though a session says it is at it. Sentences that are only perhaps a yes are counted; check --all lists them
  ph work skip SOURCE "WHY"     that yes needs no piece, or it was none"""
import argparse, fcntl, gzip, json, os, pathlib, random, re, shlex, statistics, subprocess, sys, time, zlib

PH = pathlib.Path(os.environ.get('PH_DIR') or pathlib.Path.home() / '.ph'); BOARDS = pathlib.Path(os.environ.get('WORK_BOARD') or PH / 'phantom/board')
WORK, BOARD, LEDGER, LOG = BOARDS.parent / 'work', BOARDS, PH / 'mandate-ledger.md', PH / 'phantom/log.md'
ME = os.environ.get('PH_PANE', ''); NOW = float(os.environ.get('WORK_NOW') or time.time())
STEPS = {'R': 'Research', 'A': 'ADRs', 'V': 'Verification'}; SIGNS = 'abcdefghjkmnpqrstuvwxyz23456789'   # as on the cards
HEAD = ('id', 'title', 'project', 'state', 'session', 'steps', 'step', 'page', 'checked', 'ends', 'yes', 'yes at', 'source', 'thought', 'guess', 'after', 'found in', 'order', 'started', 'ended', 'took', 'rest', 'imported', 'why', 'proof', 'seen by', 'replaced by')
OPEN = ('next', 'going'); LOCK = []

def refuse(why): sys.exit(f'work: refused, {why}')
def stamp(t=None): return time.strftime('%Y-%m-%d %H:%M', time.gmtime(NOW if t is None else t))
def when(s): return time.mktime(time.strptime(s, '%Y-%m-%d %H:%M')) - time.timezone if s else None
def alone():
    """From here on nobody else writes: two reports at the same moment would each write the page without the other's. It is over with the end of this command, or
    once ph is told something, which comes after all writing and may take long."""
    WORK.mkdir(parents=True, exist_ok=True); LOCK.append(open(WORK / '.lock', 'w')); fcntl.flock(LOCK[0], fcntl.LOCK_EX)
def ph(*a, quiet=False):
    if LOCK and a[0] != 'ls': LOCK.pop().close()
    r = subprocess.run([os.environ.get('PH_BIN', 'ph'), *a], capture_output=True, text=True)
    if r.returncode and not quiet: print(f'work: ph {a[0]} said: {(r.stderr or r.stdout).strip()}', file=sys.stderr)
    return r
def one_line(s): return re.sub(r'[\x00-\x1f\x7f-\x9f]', '', ' '.join(str(s).split()))   # it ends in a terminal

# ---- the pages
def load(id):
    f = WORK / f'{id}.md'
    if not re.fullmatch(f'[{SIGNS}]{{3}}', id) or not f.exists(): refuse(f'there is no work {id}. ph work lists it')
    head, _, rest = f.read_text().partition('\n\n'); w = {k: '' for k in HEAD} | dict(l.split(': ', 1) if ': ' in l else (l.rstrip(':'), '') for l in head.split('\n')); w['id'] = id
    pieces, _, reports = rest.partition('## Reports\n'); w['pieces'] = [(m[1] == 'x', m[2], m[3] or '') for m in re.finditer(r'^- \[(.)\] (.*?)(?:\. Proof: (.*))?$', pieces, re.M)]; lines = reports.strip('\n').split('\n'); n = next((i for i, l in enumerate(lines) if not l.startswith('- ')), len(lines)); w['reports'] = [l[2:] for l in lines[:n]]
    # What somebody wrote on the page by hand is theirs, and stands behind the reports from then on.
    w['own'] = '\n'.join([l for l in head.split('\n') if re.split(r': |:$', l)[0] not in HEAD] + [l for l in pieces.split('\n') if l.strip() and not l.startswith('## Pieces, each') and not re.match(r'- \[.\] ', l)] + lines[n:]).strip('\n'); return w
def save(w):
    n = sum(p[0] for p in w['pieces']); w['checked'] = f"{n} of {len(w['pieces'])}" if w['pieces'] and w['step'] == STEPS['V'] else ''
    text = '\n'.join(f'{k}: {one_line(w[k])}'.rstrip() for k in HEAD if w.get(k) not in ('', None)) + '\n\n## Pieces, each with its check\n\n'
    text += '\n'.join(f"- [{'x' if d else ' '}] {what}" + (f'. Proof: {p}' if p else '') for d, what, p in w['pieces']) + '\n\n## Reports\n\n' + '\n'.join(f'- {r}' for r in w['reports']) + '\n' + (f"\n{w['own']}\n" if w.get('own') else '')
    WORK.mkdir(parents=True, exist_ok=True); f = WORK / f"{w['id']}.md"; new = f.with_suffix('.new'); new.write_text(text); new.replace(f)
def all_work(): return [load(f.stem) for f in sorted(WORK.glob('???.md'))]
def report(w, word, text): w['reports'].append(f'{stamp()} {word}: {one_line(text)}')
def cards(): return [json.loads(f.read_text()) for f in BOARD.glob('*.json') if not f.name.endswith('.answer.json')]
def new_id(more=()):
    taken = {c.get('short') for c in cards()} | {*more} | {f.stem for f in WORK.glob('???.md')}
    if (f := BOARD / '.shorts').exists(): taken |= {l[:3] for l in f.read_text(errors='replace').splitlines()}   # the questions of sessions have theirs from the same pool
    while True:
        s = ''.join(random.choice(SIGNS) for _ in range(3))
        if s not in taken and any(c.isdigit() for c in s): return s

# ---- what can be looked up again
def source(s):
    """Why this source of a yes does not hold, or nothing."""
    if m := re.fullmatch(r'ledger (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)', s): return None if LEDGER.exists() and f'- {m[1]} UTC' in LEDGER.read_text() else f'{s} is not there'
    if m := re.fullmatch(r'card (\w{3})', s): return None if any(c.get('short') == m[1] for c in cards()) else f'{s} is not there'
    if m := re.fullmatch(r'log (?:\d{4}-\d\d-)?(\d\d \d\d:\d\d)', s): return None if LOG.exists() and re.search(rf'^- \d{{4}}-\d\d-{m[1]} UTC', LOG.read_text(), re.M) else f'{s} is not there'
    if m := re.fullmatch(r'note (.+):(\d+)', s):
        f = PH / 'notes' / os.path.expanduser(m[1]); return None if f.is_file() and len(f.read_text().split('\n')) >= int(m[2]) else f'{s} is not there'
    return 'a source is as: ledger 2026-12-28 14:08:09, card dm7, log 28 14:08, or note FILE:LINE'
flat = lambda s: ' '.join(re.sub(r'\\+n|\\+(?=")', ' ', s).lower().split())
def words_at(s):
    """All that they said at that place."""
    if m := re.fullmatch(r'ledger (.*)', s): return re.search(rf'^- {m[1]} UTC.*(?:\n(?!- ).*)*', LEDGER.read_text(), re.M)[0]
    if m := re.fullmatch(r'log (?:\d{4}-\d\d-)?(.*)', s): return '\n'.join(x[0] for x in re.finditer(rf'^- \d{{4}}-\d\d-{m[1]} UTC.*(?:\n(?!- ).*)*', LOG.read_text(), re.M))
    if m := re.fullmatch(r'note (.+):(\d+)', s): l = (PH / 'notes' / os.path.expanduser(m[1])).read_text().split('\n'); n = int(m[2]); return '\n'.join(l[n - 1:n + 12])
    c = next(c for c in cards() if c.get('short') == s[5:]); f = BOARD / f"{c['id']}.answer.json"; a = json.loads(f.read_text()) if f.exists() else {}; said = [a.get('yes'), *(a.get('each') or []), *(a.get('past') or [])]
    return '\n'.join([x['text'] for k in ('comments', 'whole', 'before') for x in a.get(k) or [] if x.get('sent')] + ['Yes: ' + c.get('yes', '') + ' ' + c.get('enter', '') + ' ' + ' '.join(c.get('asks') or []) for x in said if x and x.get('sent') and x.get('is') != 'no'])
def says(words, s):
    """Why these are not their words there. Parts of them with ... between are all looked for."""
    parts = [p.strip() for p in re.split(r'\.\.\.|\u2026', flat(words)) if p.strip()]
    if not parts: return 'there are no words in it'
    there = flat(words_at(s)); gone = [p for p in parts if p not in there]; return f'the words "{gone[0][:60]}" do not stand in {s}' if gone else None
def said_at(s):
    """When they said it, by the source and not by when somebody wrote it down here."""
    if m := re.fullmatch(r'ledger (.{16}):\d\d', s): return m[1]
    if m := re.fullmatch(r'log (?:\d{4}-\d\d-)?(.*)', s): return re.search(rf'^- (\d{{4}}-\d\d-{m[1]}) UTC', LOG.read_text(), re.M)[1]
    if m := re.fullmatch(r'card (.*)', s):
        c = next(c for c in cards() if c.get('short') == m[1]); f = BOARD / f"{c['id']}.answer.json"; a = json.loads(f.read_text()) if f.exists() else {}
        all = [x['sent'] for x in [a.get('yes'), *(a.get('each') or []), *(a.get('past') or []), *a.get('comments', []), *a.get('whole', [])] if x and x.get('sent')]; return stamp(max(all)) if all else ''
    return stamp((PH / 'notes' / os.path.expanduser(re.fullmatch(r'note (.+):\d+', s)[1])).stat().st_mtime)
def in_main(repo, sha):
    """A commit on a branch that nobody merged is no proof: approved work was lost that way."""
    git = lambda *a: subprocess.run(['git', '-C', repo, *a], capture_output=True, text=True)
    if git('cat-file', '-e', sha + '^{commit}').returncode: return f'commit {repo} {sha} is not there'
    main = next((b for b in ('main', 'master', 'origin/main', 'origin/master') if git('rev-parse', '-q', '--verify', b).returncode == 0), None)
    if not main: return f'{repo} has no main'
    return None if any(git('merge-base', '--is-ancestor', sha, b).returncode == 0 for b in (main, f'origin/{main}')) else f'commit {sha} is not in {main} of {repo}'
def proof(s):
    if m := re.fullmatch(r'commit (.+) ([0-9a-f]{7,40})', s): return in_main(os.path.expanduser(m[1]), m[2])
    if m := re.fullmatch(r'file (/.+|~/.+)', s): return None if pathlib.Path(os.path.expanduser(m[1])).exists() else f'{s} is not there'
    if re.fullmatch(r'page https?://\S+', s): return None
    return 'a proof is as: commit REPO SHA, file /WHOLE/PATH, or page ADDRESS'

# ---- what ph knows by itself
STATES = {}
def log_lines():
    """The log of ph, back over two weeks. Only today is in log.jsonl; each day before has a file of its own, by UTC, and is packed a moment after."""
    first = time.strftime('%Y-%m-%d', time.gmtime(NOW - 14 * 86400)); days = {}
    try: today = [open(PH / 'log.jsonl', errors='replace')]   # before the days are listed: what ph moves meanwhile is then read twice and not missed
    except OSError: today = []
    for f in sorted(PH.glob('log-*.jsonl.gz')) + sorted(PH.glob('log-*.jsonl')): days[f.name[4:14]] = f   # one that is not packed yet is whole, and the other may not be
    for day in sorted(d for d in days if d >= first):
        try:
            with (gzip.open if days[day].suffix == '.gz' else open)(days[day], 'rt', errors='replace') as lines: yield from lines
        except (OSError, EOFError, zlib.error): pass   # it was packed just now, or it is broken: the other days still count
    for f in today:
        with f: yield from f
def log_of(pane):
    """When its state changed, and to what. The log is long, so it is read once for all of them."""
    if not STATES:
        STATES[''] = []
        for l in log_lines():
            if '"state"' not in l or '"op"' in l: continue
            try: e = json.loads(l)
            except ValueError: continue
            if e.get('state'): STATES.setdefault(e.get('pane'), []).append((e['t'] / 1000, e['state']))
        for s in STATES.values(): s.sort(key=lambda x: x[0])
    return STATES.get(pane, [])
def took(w):
    """How long its session was in a turn since it has the piece, and how long not, in minutes."""
    a = when(w['started']); work, at, busy = 0, a, False
    for t, s in log_of(w['session']):
        if t > NOW: break
        if t > at: work += (t - at) if busy else 0; at = t
        busy = s == 'working'
    work += (NOW - at) if busy else 0; return round(work / 60), max(0, round((NOW - a - work) / 60))
def standing(w, panes, floor):
    """Where it is, by what can be seen and not by what anybody wrote."""
    if w['state'] not in OPEN: return w['state'], ''
    if card := next((c for c in floor if c.get('work') == w['id'] and c['state'] == 'open'), None): return 'waits for the host user', card.get('short', '')
    if w['state'] == 'next': return 'next', ''
    p = next((p for p in panes if p['pane'] == w['session']), None)
    if not p or p.get('exit'): return 'stands still', ''
    if p['state'] == 'blocked' or p.get('needs'): return 'waits for the host user', ''
    log = log_of(w['session']); rests = p['state'] != 'working' and NOW - max([t for t, _ in log if t <= NOW] or [0], default=0) > 600
    return 'stands still' if rests else 'at work', ''
def rest_since(w, panes):
    log = [t for t, _ in log_of(w['session']) if t <= NOW]; m = round((NOW - max(log)) / 60) if log else 0; long = f'{m} min' if m < 60 else f'{m // 60} h'
    return f"{long}, its session {'rests' if any(p['pane'] == w['session'] for p in panes) else 'was closed'}"
def factor(): return statistics.median([int(w['took'] or 0) / int(w['thought']) for w in sorted((w for w in all_work() if w['state'] == 'done' and w['took'] and not w['imported']), key=lambda w: w['ended'])[-10:]] or [1 / 3])

# ---- the commands
def made(v, before=(), names={}):
    """A new piece out of the words of add, looked at and not written yet. BEFORE are those that will be written with it."""
    p = argparse.ArgumentParser(prog='ph work add'); p.error = lambda why: refuse(f'{why}. Words with a blank in them go in quotes, as --source "card dd5"')
    for k in ('title', 'project', 'yes', 'source', 'ends'): p.add_argument(f'--{k}', default='')
    p.add_argument('--begins', default=''); p.add_argument('--as', dest='name', default='')
    p.add_argument('--guess', type=int, default=0); p.add_argument('--steps', default='RAV'); p.add_argument('--piece', action='append', default=[]); p.add_argument('--after', default=''); p.add_argument('--found-in', default='')
    a = p.parse_args(v)
    for k, what in (('yes', 'the words of the host user, without which nothing is accepted'), ('source', 'where these words can be looked up'), ('title', 'what it is'), ('project', 'which project'), ('ends', 'where it ends'), ('guess', 'how many minutes of work you think it takes')):
        if not getattr(a, k): refuse(f'--{k} is missing: {what}')
    if why := source(a.source) or says(a.yes, a.source): refuse(why)
    steps = [s for s in 'RAV' if s in a.steps.upper().replace(' ', '')]
    if 'V' not in steps: refuse('--steps is RAV, or fewer of them, and V is always there')
    a.after, a.found_in = names.get(a.after, a.after), names.get(a.found_in, a.found_in); there = all_work() + list(before)
    for id in (a.after, a.found_in): id and id not in [w['id'] for w in before] and load(id)
    if same := next((w for w in there if flat(w['title']) == flat(a.title) and w['source'] == a.source), None): refuse(f"{same['id']} has this title and this source already")
    at = a.begins[:1].upper() or steps[0]
    if at not in steps: refuse(f"--begins is one of its steps, {' '.join(steps)}")
    w = dict.fromkeys(HEAD, '') | {'id': new_id([w['id'] for w in before]), 'title': a.title, 'project': a.project, 'state': 'next', 'steps': ' '.join(steps), 'step': STEPS[at], 'ends': a.ends, 'yes': a.yes, 'yes at': said_at(a.source), 'source': a.source, 'thought': a.guess, 'guess': max(1, round(a.guess * factor())), 'after': a.after, 'found in': a.found_in, 'order': max([int(x['order'] or 0) for x in there] or [0]) + 1, 'pieces': [(False, one_line(x), '') for x in a.piece], 'reports': []}
    for s in steps[:steps.index(at)]: report(w, f'{STEPS[s]} approved', f'{a.yes} ({a.source})')
    return w, a.name
def add(v): w, _ = made(v); save(w); print(f"{w['id']} is accepted: {w['title']}, a guess of {w['guess']} min")
def bring(file):
    try: lines = pathlib.Path(os.path.expanduser(file)).read_text().split('\n')
    except OSError as e: refuse(f'{file}: {e.strerror}')
    new, names, skips, bad = [], {}, [], []
    for n, l in enumerate(lines, 1):
        if not l.strip() or l.lstrip().startswith('#'): continue
        try:
            v = shlex.split(l)
            if v[0] == 'add':
                w, name = made(v[1:], new, names)
                if name in names: refuse(f'--as {name} is there twice')
                new.append(w); name and names.update({name: w['id']})
            elif v[0] == 'skip' and len(v) == 3: skips.append((v[1], v[2])); (why := source(v[1])) and refuse(why)
            else: refuse('a line is: add ..., or skip "SOURCE" "WHY"')
        except ValueError as e: bad.append(f'line {n}: {e}, so a quote is missing')
        except SystemExit as e: bad.append(f"line {n}: {str(e).removeprefix('work: refused, ')}")
    for w in new: w['imported'] = 'yes'   # when it began was not seen, so its time says nothing
    if bad: print('\n'.join(bad)); refuse(f'{len(bad)} of {len(new) + len(bad) + len(skips)} lines are not right, so nothing is written')
    done = []
    try:
        for w in new: save(w); done.append(w)
        for s in skips: skip(*s)
    except OSError as e:
        for w in done: (WORK / f"{w['id']}.md").unlink(missing_ok=True)
        refuse(f'{e}, so nothing is written')
    print('\n'.join(f"{w['id']} {w['title']}" for w in new)); print(f'{len(new)} pieces and {len(skips)} yeses that need none are written')
def reword(id, words='', *src):
    w = load(id); src = ' '.join(src)
    if not words or not src: refuse('it needs THE WORDS and their SOURCE')
    if why := source(src) or says(words, src): refuse(why)
    report(w, 'the yes is', f"now {words} ({src}), and was {w['yes']} ({w['source']})"); w.update({'yes': words, 'source': src, 'yes at': said_at(src)}); save(w); print(f'{id}: {words} ({src})')
def give(id, pane, comment=''):
    w = load(id); panes = [p['pane'] for p in json.loads(ph('ls', '--json').stdout or '[]')]
    if w['state'] not in OPEN: refuse(f"{id} is {w['state']}")
    if pane not in panes: refuse(f'there is no session {pane}')
    w.update(session=pane, state='going', started=w['started'] or stamp()); report(w, 'given', f'to {pane}'); save(w)
    ph('tell', pane, f"From the phantom, a piece of work for you, {id}: {w['title']}{'' if w['title'][-1] in '.?!' else '.'}{comment} It ends when: {w['ends']}. Its page: {WORK / (id + '.md')} . Report with: ph work {id} going, review, question, stuck or done, and your words behind it; ph work {id} piece \"WHAT: ITS CHECK\" for what you build, and ph work {id} checked N \"PROOF\" once a piece has passed its check against the real thing."); print(f'{id} is with {pane}')
def from_card(short):
    """The yes that was sent on a card: a new piece for the session that the card names, or the next step of the piece it is about."""
    c = next((c for c in cards() if c.get('short') == short), None) or refuse(f'there is no card {short}'); f = BOARD / f"{c['id']}.answer.json"; a = json.loads(f.read_text()) if f.exists() else {}
    sent = lambda x: x and x.get('sent'); each = (a.get('each') or [])[:len(c.get('asks') or [])]
    if c.get('asks') and not (len(each) == len(c['asks']) and all(map(sent, each))): return   # it goes on once each has its answer
    yes = [n for n, x in zip(c['asks'], each) if x.get('is') != 'no'] if c.get('asks') else [c.get('yes') or c.get('enter')] if sent(a.get('yes')) and a['yes'].get('is') != 'no' else []
    if not yes: return
    said = [x['text'] for k in ('comments', 'whole') for x in a.get(k) or [] if sent(x) and x['sent'] >= c.get('asked', 0)]; words, src = ' ... '.join(yes + said), f'card {short}'
    comment = f" The host user wrote beside the yes: \"{one_line(' / '.join(said))}\". If the comment changes what is to be done, ask the phantom before you begin." if said else ''; waits = bool(said) and c.get('kind') == 'permission'
    if c.get('work'):
        w = load(c['work']); w['state'] in OPEN or refuse(f"{w['id']} is {w['state']}, and the yes changes nothing there"); id, pane = w['id'], w['session']
        if c.get('step') and c['step'] == w['step']: approved(id, c['step'], words, *src.split())
        else: report(w, 'answered', f'{words} ({src})'); save(w); print(f'{id} has the answer')
        said_to = f"From the phantom, the host user said yes on card {short} to your piece {id}, {w['title']}: {' and '.join(yes)}{'' if yes[-1].endswith('.') else '.'}{comment} It stands at {load(id)['step']} now, and its page is {WORK / (id + '.md')} ."
    else:
        begins = {'Research': 'A', 'ADRs': 'V'}.get(c.get('step'), 'V'); w, _ = made(['--title', c['title'], '--project', c['project'], '--yes', words, '--source', src, '--ends', c['ends'], '--guess', str(c['guess']), '--steps', 'RAV' if c.get('step') in ('Research', 'ADRs') else 'V', '--begins', begins])
        save(w); id, pane = w['id'], c['gives']; print(f'{id} is made')
    if waits: return print(f'it waits for you, since a comment stands beside the yes: "{one_line(" / ".join(said))}". Then: ph work give {id} {pane or "PANE"}')
    if not pane or pane not in [p['pane'] for p in json.loads(ph('ls', '--json').stdout or '[]') if not p.get('exit')]: return print(f"no session has it: {pane or 'none'} is not there")
    if c.get('work'): ph('tell', pane, said_to); print(f'{pane} was told')
    else: give(id, pane, comment)
def step(id, name, page):
    w = load(id); full = STEPS.get(name[:1].upper()); full in [STEPS[s] for s in w['steps'].split()] or refuse(f"{id} has the steps {w['steps']}")
    w.update(step=full, page=page); report(w, 'step', f'{full}, {page}'); save(w)
def approved(id, name, words='', *src):
    src = ' '.join(src)
    w = load(id); full = STEPS.get(name[:1].upper()); mine = w['steps'].split()
    if full not in [STEPS[s] for s in mine]: refuse(f"{id} has the steps {w['steps']}")
    if not words or not src: refuse('a yes to a step needs its words and their source')
    if why := source(src) or says(words, src): refuse(why)
    i = [STEPS[s] for s in mine].index(full); report(w, f'{full} approved', f'{words} ({src})')
    if i + 1 < len(mine): w.update(step=STEPS[mine[i + 1]], page='')
    save(w); print(f"{id}: {w['step']}")
def leave(w, why):
    """The cards of a piece that has ended go from in progress by themselves, so what stands there is what goes on."""
    is_of = lambda c, x: c.get('work') == x['id'] or x['source'] == f"card {c.get('short')}"
    for c in cards():
        if c.get('state') != 'progress' or not is_of(c, w) or any(x['state'] in OPEN and is_of(c, x) for x in all_work() if x['id'] != w['id']): continue
        f = BOARD / f"{c['id']}.answer.json"; a = json.loads(f.read_text()) if f.exists() else {}
        if any(not x.get('sent') for k in ('comments', 'whole') for x in a.get(k) or []): print(f"card {c['short']} stays: something is written on it and not sent"); continue
        r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('store.py')), 'end', c['short'], one_line(why)], capture_output=True, text=True, env={**os.environ, 'BOARD_DIR': str(BOARD)}); print(f"card {c['short']} " + ('has gone too' if r.returncode == 0 else 'stays: ' + r.stderr.strip()))
def end(id, what='', who='', *more):
    w = load(id); why = more[1] if len(more) > 1 and more[0] == '--why' else ''; n = sum(p[0] for p in w['pieces'])
    parts = w['state'] == 'next' and w['pieces'] and n == len(w['pieces'])   # its parts were with several sessions, and all passed
    if w['state'] != 'going' and not parts: refuse(f"{id} is {w['state']}" + (f", and {n} of {len(w['pieces'])} pieces have passed their check" if w['pieces'] else ''))
    if not what or not who: refuse('an end needs its PROOF, and WHO has looked at it')
    if bad := proof(what): refuse(bad)
    if who == w['session']: refuse(f'{who} did it, so somebody else has to look at the proof')
    if n < len(w['pieces']): refuse(f"{n} of {len(w['pieces'])} pieces have passed their check")
    guess = int(w['guess']); untimed = w['imported'] or not w['started']; work, rest = ('', '') if untimed else took(w)
    if not untimed and (work > 2 * guess or work < guess / 2) and not why: refuse(f"it took {work} min and the guess was {guess}: say why with --why \"REASON\", and write what it teaches into kb/learnings/how-long-work-takes.md")
    w.update(state='done', ended=stamp(), took=work, rest=rest, why=why, proof=what, **{'seen by': who}); report(w, 'ended', what); save(w); print(f'{id} is done' + ('' if untimed else f': {work} min of work, {rest} min of rest, a guess of {guess}')); leave(w, f'over: {what}')
def drop(id, why=''):
    w = load(id); why or refuse('dropping needs a REASON: the SOURCE of a later no, or the ID that replaces it')
    if re.fullmatch(f'[{SIGNS}]{{3}}', why): load(why)
    elif bad := source(why): refuse(bad)
    w.update(state='dropped', ended=stamp(), **{'replaced by': why}); report(w, 'dropped', why); save(w); leave(w, f'dropped: {why}')
def first(id): w = load(id); w['order'] = min(int(x['order'] or 0) for x in all_work()) - 1; save(w)
def hear(id, word, *a):
    w = load(id)
    if word not in ('going', 'review', 'question', 'stuck', 'done', 'piece', 'checked', 'failed'): refuse(f'{word} is no report: going, review, question, stuck, done, piece, checked or failed')
    if ME != 'phantom' and ME != w['session']: refuse(f"{w['session'] or 'nobody'} has it, and only that session reports on it")
    if word in ('checked', 'failed'):
        n = int(a[0]) if a and a[0].isdigit() else 0
        if not 1 <= n <= len(w['pieces']): refuse(f"which piece? {id} has {len(w['pieces'])}")
        if not a[1:]: refuse('a check needs its PROOF, or WHY it fails')
        w['pieces'][n - 1] = (word == 'checked', w['pieces'][n - 1][1], one_line(a[1]) if word == 'checked' else ''); report(w, f'{word} {n}', a[1])
    else:
        if not a or not a[0].strip(): refuse('a report needs its COMMENT')
        if word == 'piece': w['pieces'].append((False, one_line(a[0]), ''))
        report(w, word, a[0])
    save(w); say = f"{id} {w['title']}: {one_line(a[-1])}"
    if ME == 'phantom': return
    if word in ('question', 'stuck'): ph('needs', say)
    else: ph('needs', '--done', quiet=True)
    # A review and an end are told to the phantom. ph wakes it at once for words such as "ready" and "done", and gives it all others up to 15 minutes later.
    if word in ('review', 'done'): ph('tell', 'phantom', f"ph work, {'ready for review' if word == 'review' else word}: {say}")
    if word == 'done': ph('done', say)
def rows():
    panes, floor = json.loads(ph('ls', '--json').stdout or '[]'), cards(); out = []
    for w in all_work():
        where, card = standing(w, panes, floor); t = took(w) if w['state'] == 'going' else (w['took'] or 0, w['rest'] or 0); out.append({**{k: w[k] for k in HEAD}, 'is': where, 'card': card, 'took': t[0], 'rest': t[1], 'last': one_line((w['reports'] or [''])[-1])[17:], 'since': rest_since(w, panes) if where == 'stands still' else ''})
    ended = {r['id'] for r in out if r['state'] not in OPEN}
    for r in out: r['ready'] = r['is'] == 'next' and (not r['after'] or r['after'] in ended)
    place = lambda r: (['waits for the host user', 'stands still', 'at work', 'next', 'done', 'dropped'].index(r['is']), int(r['order'] or 0)); return sorted(out, key=place)
def show(as_json=False):
    rs = rows()
    if as_json: return print(json.dumps(rs, ensure_ascii=False, indent=1))
    ready = sum(int(r['guess']) for r in rs if r['ready']); print(f"{ready // 60} h {ready % 60} min of work is ready and needs nothing from the host user"); was = ''
    for r in rs:
        if r['is'] == 'dropped' or r['is'] == 'done' and not r['ended'].startswith(stamp()[:10]): continue
        if r['is'] != was: was = r['is']; print(f'\n{was}')
        steps = ' '.join(s.lower() if STEPS[s] != r['step'] else s for s in r['steps'].split()); print(f"  {r['id']}  {steps:<6}{', ' + r['checked'] + ' checked' if r['checked'] else ''}  {r['project']}: {r['title']}  ({'' if r['imported'] else str(r['took']) + ' of '}{r['guess']} min{', ' + r['session'] if r['session'] else ''}{', card ' + r['card'] if r['card'] else ''})  {r['last'][:93]}")
def check(whole=False):
    bad, perhaps, all = [], [], all_work(); skips = WORK / 'skipped.txt'; skipped = skips.read_text() if skips.exists() else ''; known = {w['source'] for w in all} | {m for w in all for r in w['reports'] for m in re.findall(r'\(((?:ledger|card|log|note) [^)]*)\)', r)}
    for w in all:
        if why := source(w['source']) or says(w['yes'], w['source']): bad.append(f"{w['id']}: {why}")
        if w['state'] == 'done' and (why := proof(w['proof'])): bad.append(f"{w['id']}: {why}")
    first_day = min([w['yes at'] for w in all] or [stamp()])[:10]
    for m in re.finditer(r'^- (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC: the host user answered (.*(?:\n(?!- ).*)*)', LEDGER.read_text() if LEDGER.exists() else '', re.M):
        card = re.search(r'Phactory Floor, (\w{3}) ', m[2])
        if m[1][:10] < first_day or not re.search(r'(?:\\n|\n)\s*Yes\b', m[2]): continue
        if f'ledger {m[1]}' not in known and f'ledger {m[1]}' not in skipped and not (card and f'card {card[1]}' in known): bad.append(f"ledger {m[1]}: a yes{' on card ' + card[1] if card else ''} without a piece of work, and no line why not")
    # An ok in their own words, on a card, on a page or in the chat. Which of them are a yes only somebody who reads them can say.
    OK = r'\b(yes|ye?p|yeah|ok|okay|approved?|agreed?|lgtm|do it|go ahead|looks? good|sounds good|let\'?s (?:do|go))\b'; mark = lambda s, text: s not in known and s not in skipped and perhaps.append(f'{s}: perhaps a yes, "{one_line(text)[:90]}"')
    for m in re.finditer(r'^- (\d{4}-\d\d-)(\d\d \d\d:\d\d) UTC, (?:the host user|he) said: (.*)', LOG.read_text() if LOG.exists() else '', re.M):
        if (m[1] + m[2])[:10] >= first_day and re.search(OK, m[3], re.I) and not re.match(r'On ("|the (Phactory )?[Ff]loor)', m[3]): mark(f'log {m[2]}', m[3])
    for f in sorted((PH / 'notes').glob('*.txt')):
        if stamp(f.stat().st_mtime)[:10] < first_day: continue
        for n, l in enumerate(f.read_text(errors='replace').split('\n'), 1):
            if re.match(r'\S+:\d+: ', l) and re.search(OK, l.split(': ', 1)[1], re.I): mark(f'note {f.name}:{n}', l.split(': ', 1)[1])
    for c in cards():
        f = BOARD / f"{c['id']}.answer.json"; a = json.loads(f.read_text()) if f.exists() else {}; hit = next((x['text'] for k in ('comments', 'whole', 'before') for x in a.get(k) or [] if x.get('sent') and stamp(x['sent'])[:10] >= first_day and re.search(OK, x['text'], re.I)), None)
        if hit and c.get('short'): mark(f"card {c['short']}", hit)
    bad += [f"{r['id']}: stands still, {r['title']} ({r['session'] or 'no session'})" for r in rows() if r['is'] == 'stands still']
    panes = {p['pane']: p for p in json.loads(ph('ls', '--json').stdout or '[]')}; doing = lambda p: one_line(p.get('about') or p.get('message') or 'nothing')[:120]
    for w in all:
        p = panes.get(w['session']); last = when(w['reports'][-1][:16] if w['reports'] else w['started']); m = round((NOW - last) / 60) if last else 0
        if w['state'] == 'going' and p and p.get('state') == 'working' and m >= 60: bad.append(f"{w['id']}: nothing new for {m // 60} h {m % 60} min, {w['title']}. {w['session']} says: {doing(p)}")
        if w['state'] == 'next' and (n := next((n for n, p in panes.items() if p.get('state') == 'working' and re.search(rf'\b{w["id"]}\b', p.get('about') or '')), None)): bad.append(f"{w['id']}: stands under next, and {n} is at it: ph work give {w['id']} {n}")
    print('\n'.join(bad) or f'{len(all)} pieces: each source and each proof is there, and each yes in the ledger has its piece')
    if perhaps: print('\n'.join(['', *perhaps]) if whole else f'\n{len(perhaps)} sentences are perhaps a yes: ph work check --all lists them')
    sys.exit(bool(bad))
def skip(src, why=''):
    if bad := source(src): refuse(bad)
    why or refuse('WHY does that yes need no piece?'); WORK.mkdir(parents=True, exist_ok=True); open(WORK / 'skipped.txt', 'a').write(f'{src}: {one_line(why)}\n')

if __name__ == '__main__':
    a = sys.argv[1:]; mine = {'add': lambda *v: add(list(v)), 'first': first, 'give': give, 'step': step, 'approved': approved, 'end': end, 'drop': drop, 'skip': skip, 'import': bring, 'yes': reword}
    try:
        if not a or a[0] == 'ls': show('--json' in a)
        elif a[0] in ('help', '--help', '-h'): print(__doc__)
        elif a[0] == 'check': check('--all' in a)
        elif a[0] == 'card' and len(a) == 2: alone(); from_card(a[1])   # the floor calls it, and all it does is written on the card and in its answer
        elif a[0] in mine:
            if ME != 'phantom': refuse('only the phantom adds, orders, hands out and ends work. Report with: ph work ID going "COMMENT"')
            alone(); mine[a[0]](*a[1:])
        elif len(a) == 1: load(a[0]); print((WORK / f'{a[0]}.md').read_text(), end='')
        else: alone(); hear(*a)
    except TypeError: refuse(f'that is not how it goes. ph work help tells: {shlex.join(a)[:80]}')
