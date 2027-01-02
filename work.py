#!/usr/bin/env python3
"""ph work: the accepted work, a page for each piece in ~/.ph/phantom/work, with the source of its yes and its proof. Where a
piece stands is not typed: it is looked up from the cards of the floor, the sessions of ph and git.

  ph work                       what waits for the host user, for a merge, a test run, another piece or its end, what stands still, is at work and is next (ls --json for a program)
  ph work ID                    the page of a piece, where it stands and by what, and all its cards with their answers

Of the session that has the piece:
  ph work ID branch [REPO BRANCH]... the branches it is built on, all of them, or without words the one of this folder. Once is enough: git tells the rest
  ph work ID going "COMMENT"        a step began or is done, or the plan changed. It wakes nobody
  ph work ID review "COMMENT"       the page of the step is ready for the host user
  ph work ID question "COMMENT"     you cannot go on without an answer: the question with your advice
  ph work ID stuck "COMMENT"        you cannot go on, and why
  ph work ID waits run "WHICH"     it is held up by a test run, until your next report
  ph work ID waits OTHER_ID         it is held up by another piece, until that one ends or you report again
  ph work ID done "COMMENT"         all of it is finished, with what shows it
  ph work ID piece "WHAT: ITS CHECK"    one more piece of the Verification
  ph work ID checked N "PROOF"      piece N has passed its check against the real thing
  ph work ID failed N "WHY"         its check fails, so it is open again

Of the phantom alone:
  ph work add --title T --project P --yes "THE WORDS" --source SOURCE --ends "WHERE"
              [--steps V] [--begins V] [--piece "WHAT: ITS CHECK"]... [--after ID] [--found-in ID]
              SOURCE is where the yes can be looked up: "ledger 2026-12-28 14:08:09", "card dm7", "log 2026-12-28 14:08" or "note FILE:LINE",
              each in quotes. The time of the yes is taken from there
              --steps V is for small work that never had the others. --begins V is for work whose ADRs have their yes already: it keeps
              R and A as steps that are behind it, with this yes
              [--guess MINUTES] is kept, and nothing counts with it
  ph work import FILE           many at once: a line for each, as add and skip take them, and # before a remark. add ... --as NAME gives a piece a
                                name that --after and --found-in of other lines may use. Every line is looked at first, and then all are written
                                or none
  ph work yes ID "THE WORDS" SOURCE     other words of the yes, or another source for them
  ph work first ID              it is the next one
  ph work give ID PANE          to a session, which gets one message with the page
  ph work card SHORT            what the floor calls when a yes is sent: a card with --gives makes its piece and gives it, one with --work ID goes on
                                a step. You get one line on it. On a permission with a comment beside the yes the piece waits for you to give it
  ph work ID cards SHORT...     cards that belong to it and do not name it themselves, as older ones
  ph work approved ID STEP "THE WORDS" SOURCE    a yes to a step that was not on a card. The next one begins
  ph work end ID PROOF WHO      PROOF is commit REPO SHA, file PATH or page ADDRESS. WHO has looked at it, and is not the
              session that did it. A commit has to be in main.
              Its card goes from in progress by itself, and so it does after drop
  ph work drop ID "REASON"      SOURCE of a later no, or the ID that replaces it
  ph work check                 whether each source has its words and each proof is there, each yes has its piece, also one in a comment, on a page
                                or in the chat, what is over and waits for its end, what stands still, what cannot be looked up, and what is
                                under next though a session says it is at it. Sentences that are only perhaps a yes are counted; check --all lists them
  ph work skip SOURCE "WHY"     that yes needs no piece, or it was none"""
import argparse, fcntl, functools, gzip, json, os, pathlib, random, re, shlex, subprocess, sys, threading, time, zlib
import store
from store import ever, kept_here, pages

PH = pathlib.Path(os.environ.get('PH_DIR') or pathlib.Path.home() / '.ph'); BOARDS = pathlib.Path(os.environ.get('WORK_BOARD') or next((p for p in (PH / 'phantom/floor', PH / 'phantom/board') if p.is_dir()), PH / 'phantom/floor'))
WORK, BOARD, LEDGER, LOG = BOARDS.parent / 'work', BOARDS, PH / 'mandate-ledger.md', PH / 'phantom/log.md'
ME = os.environ.get('PH_PANE', ''); NOW = float(os.environ.get('WORK_NOW') or time.time())
STEPS = {'R': 'Research', 'A': 'ADRs', 'V': 'Verification'}; SIGNS = 'abcdefghjkmnpqrstuvwxyz23456789'   # as on the cards
HEAD = ('id', 'title', 'project', 'session', 'branch', 'steps', 'page', 'ends', 'yes', 'yes at', 'source', 'cards', 'thought', 'guess', 'after', 'found in', 'order', 'started', 'ended', 'took', 'rest', 'imported', 'why', 'proof', 'seen by', 'replaced by', 'workstream')
OPEN = ('next', 'going'); LOCK = []
PLACES = ('waits for the host user', 'to be ended', 'not in use', 'waits for a merge', 'waits for a test run', 'waits for another piece', 'waits', 'stands still', 'unknown', 'at work', 'next', 'needs a card', 'done', 'dropped')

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
def path(id):
    """Where the page of a piece is. A new one waits in work/unsorted for its workstream, where there are any."""
    return pages(WORK).get(id) or WORK / ('unsorted' if (WORK / 'priority.md').exists() else '') / f'{id}.md'
def in_the_order():
    """A piece that a yes has just made gets its line in work/priority.md, if there is one. What is wrong with the list holds up no yes."""
    if not (WORK / 'priority.md').exists(): return
    os.environ['PH_WORK'] = str(WORK); import pieces
    try: all = pieces.files(); pieces.write(pieces.order(all), all)
    except (Exception, SystemExit) as e: print(f'it has no line in {WORK}/priority.md yet, since that has to be put right first: {e}')
class Unread(Exception): pass
def read(id, at=None):
    """A page, with where its piece is by it. Unread says why nothing can be done with it, and only for the faults of a page that are named here: one of our own is seen."""
    if not re.fullmatch(f'[{SIGNS}]{{3}}', id): raise Unread('its name is no ID')
    at = at or path(id)
    try: text = at.read_text()
    except OSError as e: raise Unread(e.strerror)
    except UnicodeDecodeError as e: raise Unread(f'byte {e.start + 1} is no letter')
    head, _, rest = text.partition('\n\n'); w = dict(l.split(': ', 1) if ': ' in l else (l.rstrip(':'), '') for l in head.split('\n')); small = w.get('id') == id and w.get('title') and '\n## Reports' in rest and not {'steps', 'project', 'order'} & {*w}; w = {k: w.get(k, '') for k in HEAD} | {'id': id, 'folder': at.parent.name}   # an older page also has a state and a step, which are looked up now
    w['state'] = 'dropped' if w['replaced by'] else 'done' if w['ended'] else 'going' if w['session'] else 'next'
    pieces, _, reports = rest.partition('## Reports\n'); w['pieces'] = [(m[1] == 'x', m[2], m[3] or '') for m in re.finditer(r'^- \[(.)\] (.*?)(?:\. Proof: (.*))?$', pieces, re.M)]; lines = reports.strip('\n').split('\n'); n = next((i for i, l in enumerate(lines) if not l.startswith('- ')), len(lines)); w['reports'] = [l[2:] for l in lines[:n]]
    # What somebody wrote on the page by hand is theirs, and stands behind the reports from then on.
    w['own'] = '\n'.join([l for l in head.split('\n') if re.split(r': |:$', l)[0] not in (*HEAD, 'state', 'step', 'checked')] + [l for l in pieces.split('\n') if l.strip() and not l.startswith('## Pieces, each') and not re.match(r'- \[.\] ', l)] + lines[n:]).strip('\n')
    if small: w['steps'] = 'V'   # a page of the small ph work, which writes none of the 3. Any other without steps has lost them, and nobody writes over it
    if not w['steps'].split() or not set(w['steps'].split()) <= set(STEPS): raise Unread('it does not say its steps')
    for k, number in (('order', int), ('started', when)):
        try: w[k] and (k == 'order' or w['state'] == 'going') and number(w[k])   # the start is only counted from while it goes on
        except ValueError: raise Unread(f'"{one_line(w[k])[:20]}" is no {"number" if k == "order" else "time"}, at {k}')
    return w
def load(id):
    if not re.fullmatch(f'[{SIGNS}]{{3}}', id) or not path(id).exists(): refuse(f'there is no work {id}. ph work lists it')
    try: return read(id)
    except Unread as e: refuse(f'the page of {id} cannot be read: {e}. No program changes it, so put {path(id)} right by hand')
def save(w):
    text = '\n'.join(f'{k}: {one_line(w[k])}'.rstrip() for k in HEAD if w.get(k) not in ('', None)) + '\n\n## Pieces, each with its check\n\n'
    text += '\n'.join(f"- [{'x' if d else ' '}] {what}" + (f'. Proof: {p}' if p else '') for d, what, p in w['pieces']) + '\n\n## Reports\n\n' + '\n'.join(f'- {r}' for r in w['reports']) + '\n' + (f"\n{w['own']}\n" if w.get('own') else '')
    f = path(w['id']); f.parent.mkdir(parents=True, exist_ok=True); new = f.with_suffix('.new'); new.write_text(text); new.replace(f)
UNREAD = {}
def all_work():
    """Every piece whose page can be read. The others hold up none of them, and are in UNREAD with why."""
    out = []
    for id, at in sorted(pages(WORK).items()):
        try: out.append(read(id, at))
        except Unread as e: UNREAD[id] = str(e)
    return out
def says_unread(id, *words):
    """Whether a page that cannot be read has one of these in it. What can be seen of it still counts, so that nobody takes its yes or its card for free."""
    try: text = path(id).read_text(errors='replace')
    except OSError: return False
    return any(re.search(rf'(?<!\w){re.escape(x)}(?!\w)', text) for x in words)
def report(w, word, text): w['reports'].append(f'{stamp()} {word}: {one_line(text)}')
BROKEN = set()
def cards():
    out = []
    for f in BOARD.glob('*.json'):
        if f.name.endswith('.answer.json'): continue
        try: c = json.loads(f.read_text())
        except (OSError, ValueError): c = None
        out.append(c) if isinstance(c, dict) and c.get('id') else BROKEN.add(f.name)
    return out
def answer(c):
    """What was answered on a card. {} is a card without an answer, and None is one that cannot be read: then nobody knows what they said or wrote there."""
    f = BOARD / f"{c['id']}.answer.json"
    try: a = json.loads(f.read_text()) if f.exists() else {}
    except (OSError, ValueError): a = None
    if not isinstance(a, dict): BROKEN.add(f.name); return None
    return a
def names(c, w): return w['id'] in str(c.get('work') or '').split() or c.get('short') in w['cards'].split()
def cards_of(w, floor):
    """All its cards, the newest last: those that name it, that were put to it by hand, or that a yes of it comes from."""
    from_it = set(re.findall(r'\bcard (\w{3})\b', ' '.join([w['source'], *re.findall(r'\((card \w{3})\)', '\n'.join(w['reports']))]))); return sorted((c for c in floor if names(c, w) or c.get('short') in from_it), key=lambda c: c.get('asked') or 0)
def yes_on(c, id=None):
    """When they said yes on a card as it is asked now, or nothing. One that asks several things has it once each is answered. With a piece for each only the
    questions of this one count."""
    a = answer(c) or {}; all = (a.get('each') or [])[:len(c['asks'])] if c.get('asks') else [a.get('yes')]
    if all and all_sent(all) and len(its := str(c.get('work') or '').split()) == len(c.get('asks') or []) == len(all) > 1 and id in its: return max((x['sent'] for x, i in zip(all, its) if i == id and x.get('is') != 'no'), default=None)
    return max(x['sent'] for x in all) if all and len(all) >= len(c.get('asks') or [1]) and all_sent(all) and any(x.get('is') != 'no' for x in all) else None
def all_sent(xs): return all(x and x.get('sent') for x in xs)
def step_of(w, floor):
    """The step by the newest word on one: a card that names the piece, or a yes that was written down. After a yes comes the next."""
    mine, seen = w['steps'].split(), []
    for c in cards_of(w, floor):
        if names(c, w) and c.get('step') in STEPS.values():
            if answer(c) is None: return 'unknown'
            t = yes_on(c, w['id']); seen.append((stamp(t or c.get('asked') or 0), c['step'], bool(t)))
    seen += [(m[1], m[3], m[4] != ',') for r in w['reports'] if (m := re.match(r'(.{16}) (step: )?(Research|ADRs|Verification)( approved:|,)', r))]
    seen = sorted((s for s in seen if s[1][0] in mine), key=lambda s: (s[0], mine.index(s[1][0]), s[2]))   # in the same minute the later step is the newer word
    return STEPS[mine[min(mine.index(seen[-1][1][0]) + seen[-1][2], len(mine) - 1)] if seen else mine[0]]
def new_id(more=()):
    taken = {c.get('short') for c in cards()} | {*more} | ever(WORK)
    if (f := BOARD / '.shorts').exists(): taken |= {l[:3] for l in f.read_text(errors='replace').splitlines()}   # the questions of sessions have theirs from the same pool
    while True:
        s = ''.join(random.choice(SIGNS) for _ in range(3))
        if s not in taken and any(c.isdigit() for c in s): return s

# ---- what can be looked up again
def log(day='????-??-??'):
    """Their words: the older days, a file each in log/, and then log.md with the last ones. log.md is read first: a day that moves meanwhile is then there twice and not missed."""
    last = LOG.read_text(errors='replace') if LOG.exists() else ''
    return '\n'.join([*(f.read_text(errors='replace').rstrip('\n') for f in sorted((LOG.parent / 'log').glob(f'{day}.md'))), last])
def on(m):
    """The day files where such a time can stand, and what its line begins with. A time without its month, from before they had one, is looked for in each."""
    month = m[1] or r'\d{4}-\d\d-'   # not in the braces: the Python of macOS, 3.9, reads no backslash there
    return log((m[1] or '????-??-') + m[2][:2]), rf'^- ({month}{m[2]}) UTC'
def dated(s):
    """A time in the log with its month, since log 28 14:08 is there again a month later."""
    return f'log {said_at(s)}' if re.match(r'log \d\d ', s) and not source(s) else s
def source(s):
    """Why this source of a yes does not hold, or nothing."""
    if m := re.fullmatch(r'ledger (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)', s): return None if LEDGER.exists() and f'- {m[1]} UTC' in LEDGER.read_text(errors='replace') else f'{s} is not there'
    if m := re.fullmatch(r'card (\w{3})', s): c = next((c for c in cards() if c.get('short') == m[1]), None); return f'{s} is not there' if not c else f'the answer on {s} cannot be read' if answer(c) is None else None
    if m := re.fullmatch(r'log (\d{4}-\d\d-)?(\d\d \d\d:\d\d)', s): text, at = on(m); days = {x[1] for x in re.finditer(at, text, re.M)}; return f'{s} is not there' if not days else f'{s} is there on {len(days)} days, say its month: ' + ' or '.join(f'log {d}' for d in sorted(days)) if len(days) > 1 else None
    if m := re.fullmatch(r'note (.+):(\d+)', s):
        f = PH / 'notes' / os.path.expanduser(m[1]); return None if f.is_file() and len(f.read_text(errors='replace').split('\n')) >= int(m[2]) else f'{s} is not there'
    return 'a source is as: ledger 2026-12-28 14:08:09, card dm7, log 2026-12-28 14:08, or note FILE:LINE'
flat = lambda s: ' '.join(re.sub(r'\\+n|\\+(?=")', ' ', s).lower().split())
def words_at(s):
    """All that they said at that place."""
    if m := re.fullmatch(r'ledger (.*)', s): return re.search(rf'^- {m[1]} UTC.*(?:\n(?!- ).*)*', LEDGER.read_text(errors='replace'), re.M)[0]
    if m := re.fullmatch(r'log (\d{4}-\d\d-)?(.*)', s): text, at = on(m); return '\n'.join(x[0] for x in re.finditer(at + r'.*(?:\n(?!- ).*)*', text, re.M))
    if m := re.fullmatch(r'note (.+):(\d+)', s): l = (PH / 'notes' / os.path.expanduser(m[1])).read_text(errors='replace').split('\n'); n = int(m[2]); return '\n'.join(l[n - 1:n + 12])
    c = next(c for c in cards() if c.get('short') == s[5:]); a = answer(c); said = [a.get('yes'), *(a.get('each') or []), *(a.get('past') or [])]
    return '\n'.join([x['text'] for k in ('comments', 'whole', 'before') for x in a.get(k) or [] if x.get('sent')] + ['Yes: ' + c.get('yes', '') + ' ' + c.get('enter', '') + ' ' + ' '.join(c.get('asks') or []) for x in said if x and x.get('sent') and x.get('is') != 'no'])
def says(words, s):
    """Why these are not their words there. Parts of them with ... between are all looked for."""
    parts = [p.strip() for p in re.split(r'\.\.\.|\u2026', flat(words)) if p.strip()]
    if not parts: return 'there are no words in it'
    there = flat(words_at(s)); gone = [p for p in parts if p not in there]; return f'the words "{gone[0][:60]}" do not stand in {s}' if gone else None
def said_at(s):
    """When they said it, by the source and not by when somebody wrote it down here."""
    if m := re.fullmatch(r'ledger (.{16}):\d\d', s): return m[1]
    if m := re.fullmatch(r'log (\d{4}-\d\d-)?(.*)', s): text, at = on(m); return re.search(at, text, re.M)[1]
    if m := re.fullmatch(r'card (.*)', s):
        c = next(c for c in cards() if c.get('short') == m[1]); a = answer(c)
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

@functools.cache
def running():
    """The commits of what runs on this Mac: ph and its parts as ph says them, and the Floor by the first line of what it shows. Older ones say none."""
    try: floor = (BOARD / '.shown.txt').read_text(errors='replace').split('\n')[0]
    except OSError: floor = ''
    return tuple(re.findall(r'\b[0-9a-f]{40}\b', f"{store.ask_ph(op='version')} {floor}"))
def runs_of(repo):
    """Those of them that are commits of this repository. None: nothing of it runs here."""
    return ['git', '-C', repo, 'rev-list', '--no-walk', '--ignore-missing', *running(), '--']
NOT_RUN = re.compile(r'(checks|tests|tools|docs(?!/cards\.md$)|adrs|kb|\.github)/|[^/]*\.md$')   # the guide for cards is read by sessions as it lies here
MAINS = {}
@functools.cache
def to_run(repo, sha, here):
    """Whether a commit brings something for the program that is not in HERE, what runs. Tests and texts beside the program have nothing to arrive. Only what its branch brought
    counts, and not what main had from others: that is all below the newest commit of main itself that the branch stands on or took in."""
    r = subprocess.run(['git', '-C', repo, '-c', 'core.quotepath=off', 'log', '--topo-order', '--format=%x00%H %P', '--name-only', sha, '--not', *here], capture_output=True, text=True); branches(repo)
    if r.returncode: return True
    all = {c[0].split()[0]: (c[0].split()[1:], c[1:]) for c in (x.split('\n') for x in r.stdout.split('\0')[1:])}; mains = MAINS.get(repo, set()); tip = next(iter(all), None)
    others = all[tip][0][:1] if tip in mains else [c for c in all if c in mains][:1]; gone = set()
    while others:
        if (c := others.pop()) in all and c not in gone: gone.add(c); others += all[c][0]
    return any(f and not NOT_RUN.match(f) for c, (_, files) in all.items() if c not in gone for f in files)
def not_in_use(what):
    """Why the commit of a proof has not arrived on this Mac, or nothing. What is no commit, or of a repository of which nothing runs here, has nothing to arrive."""
    if not (m := re.fullmatch(r'commit (.+) ([0-9a-f]{7,40})', what)) or not running(): return None
    repo = os.path.expanduser(m[1]); here = subprocess.run(runs_of(repo), capture_output=True, text=True).stdout.split()
    if not here or not to_run(repo, m[2], tuple(here)): return None
    return f'it is finished and not in use: {pathlib.Path(repo).name} here is still at {here[0][:10]}, without {m[2]}'
@functools.cache
def branches(repo):
    """Each branch of a repository: what git says of it, once for all pieces, and the commit that runs here where that does not have it yet. Nothing if there is no such repository."""
    git = lambda *a: subprocess.Popen(['git', '-C', repo, *a], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    mains = ['refs/heads/main', 'refs/heads/master', 'refs/remotes/origin/main', 'refs/remotes/origin/master']; r = git('for-each-ref', '--format=%(refname) %(objectname)', 'refs/heads', *mains[2:]); at = dict(l.split() for l in r.communicate()[0].splitlines())
    mains = [m for m in mains if m in at]
    if r.returncode or not mains: return None
    # Every start of git takes its time, so it is asked 3 times for all branches, and the last 2 at once. Of what runs here it is asked twice more.
    here = running() and subprocess.Popen(runs_of(repo), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); there, own = git('for-each-ref', *(f'--merged={m}' for m in mains), '--format=%(refname)', 'refs/heads'), git('rev-list', '--first-parent', *mains); there, own = (set(p.communicate()[0].split()) for p in (there, own)); MAINS[repo] = own; here = here.communicate()[0].split() if here else []
    used = set(git('for-each-ref', *(f'--merged={h}' for h in here), '--format=%(refname)', 'refs/heads').communicate()[0].split()) if here else at
    # A branch that stands on a commit of main itself has none of its own, or was only moved forward: that says nothing.
    return {n.removeprefix('refs/heads/'): (sha[:10], 'ahead' if n not in there else 'nothing' if sha in own else 'merged', () if n in used else tuple(here)) for n, sha in at.items() if n.startswith('refs/heads/')}
def built(w):
    """What git says of its branches: a word, and what it goes by."""
    said = []
    for b in (b for b in w['branch'].split(' | ') if b):
        repo, _, name = b.rpartition(' ')
        if not repo: return 'unknown', f'its page names no repository for the branch {name}'
        there = branches(repo)
        if there is None: return 'unknown', f'{repo} cannot be read, or has no main'
        if name not in there: return 'unknown', f'there is no branch {name} in {repo}'
        said.append((there[name][1], repo, name, there[name][0]))
    if ahead := [f'{n} of {pathlib.Path(r).name}' for s, r, n, _ in said if s == 'ahead']: return 'ahead', ', '.join(ahead)
    return ('merged', f'commit {said[-1][1]} {said[-1][3]}') if said and all(s[0] == 'merged' for s in said) else ('', '')

def waits_for_use(w):
    """What runs here in place of its branches, all of which are in main. Nothing if they are in use, or nothing of them runs here."""
    for repo, _, name in (b.rpartition(' ') for b in w['branch'].split(' | ') if b):
        sha, is_, old = (branches(repo) or {}).get(name, ('', '', ''))
        if old and is_ != 'ahead' and to_run(repo, sha, old): return f'{pathlib.Path(repo).name} here is still at {old[0][:10]}'

# ---- what ph knows by itself
@functools.cache
def sessions():
    """The sessions of ph by their name, or nothing if ph does not say."""
    r = ph('ls', '--json', quiet=True)
    try: return {p['pane']: p for p in json.loads(r.stdout) if not p.get('exit')} if r.returncode == 0 else None
    except ValueError: return None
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
def rests_since(pane):
    """When its state changed last. The log is read from its end, day by day, up to the first line that says it."""
    end, sign = NOW * 1000, f'"{pane}"'.encode()
    def days():
        try: today = open(PH / 'log.jsonl', 'rb')
        except OSError: today = None
        if today:
            with today: yield today.read()
        first = time.strftime('%Y-%m-%d', time.gmtime(NOW - 14 * 86400)); there = {}
        for f in sorted(PH.glob('log-*.jsonl.gz')) + sorted(PH.glob('log-*.jsonl')): there[f.name[4:14]] = f   # one that is not packed yet is whole, as above
        for day in sorted((d for d in there if d >= first), reverse=True):
            try:
                with (gzip.open if there[day].suffix == '.gz' else open)(there[day], 'rb') as f: yield f.read()
            except (OSError, EOFError, zlib.error): pass
    for text in days():
        at = len(text)
        while (at := text.rfind(sign, 0, at)) >= 0:
            a = text.rfind(b'\n', 0, at) + 1; z = text.find(b'\n', at); l = text[a:z if z >= 0 else None]; at = a
            if b'"state"' not in l or b'"op"' in l: continue
            try: e = json.loads(l)
            except ValueError: continue
            if e.get('state') and e.get('pane') == pane and e['t'] <= end: return e['t'] / 1000
def took(w):
    """How long its session was in a turn since it has the piece, and how long not, in minutes."""
    a = when(w['started']); work, at, busy = 0, a, False
    for t, s in log_of(w['session']):
        if t > NOW: break
        if t > at: work += (t - at) if busy else 0; at = t
        busy = s == 'working'
    work += (NOW - at) if busy else 0; return round(work / 60), max(0, round((NOW - a - work) / 60))
def last_word(w):
    """The last report of its session: the word and what is behind it."""
    return next(((m[1], m[2]) for r in reversed(w['reports']) if (m := re.match(r'.{16} (given|going|review|question|stuck|waits|done|piece|checked|failed)\b[^:]*: (.*)', r))), ('', ''))
def is_at(w, p, all):
    """Whether the session P is at this one of its pieces: yes, no, or nothing if it does not say. What it asks counts before what it says it is doing."""
    open = [x['id'] for x in all if x['session'] == w['session'] and x['state'] in OPEN]; said = []
    for text in (p.get('needs'), p.get('about')): said = said or next((n for part in (re.split(r'\bwaits? for ', text or '')[0], text or '') if (n := [i for i in [*open, *UNREAD] if re.search(rf'\b{i}\b', part)])), [])   # in 'aa2: waits for bb2' it is at aa2
    return w['id'] in said if said else True if open == [w['id']] else None
def standing(w, panes, floor, all):
    """Where it is, and by what. The first source that says something counts, and the order is in .github/adrs/002."""
    if w['state'] not in OPEN: return w['state'], ''
    if card := next((c for c in floor if c.get('state') == 'open' and names(c, w)), None): return 'waits for the host user', f"card {card.get('short')}"
    who = w['session']; p, at, asks = None, None, False; word, what = last_word(w); still = [x['id'] for x in all if x['state'] in OPEN]
    held = ('waits for a test run', what[4:]) if word == 'waits' and what.startswith('run ') else ('waits for another piece', what) if word == 'waits' and what in still else None
    after = ('waits for another piece', w['after']) if w['after'] in still and word != 'done' else None
    fresh = False   # a report of the one who has it now: what stands before the last 'given' is of another
    for r in w['reports']:
        if m := re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d) (given|going|review|question|piece|checked|failed)\b', r):
            try: fresh = m[2] != 'given' and (fresh or 0 <= NOW - when(m[1]) <= 20 * 60)
            except ValueError: pass   # a time by hand that is none
    if who and panes is None: return 'unknown', 'ph does not say what its session does'
    if p := (panes or {}).get(who) if who else None:
        asks, at = p.get('state') == 'blocked' or bool(p.get('needs')), is_at(w, p, all)
        if asks and at: return 'waits for the host user', f'{who} asks'
        if p.get('state') == 'working' and at: return 'at work', who
        if at and not held and (m := re.search(r'\bwaits? for (.+)', one_line(p.get('about') or ''))) and not m[1].startswith(w['id']): held = 'waits', m[1][:80]
        if p.get('state') == 'working' and at is None and word != 'done' and not held and not fresh: return 'unknown', f'{who} works, has several pieces and names none of them in ph about'
    git, by = built(w)   # what is true now counts before what was said once
    if git == 'unknown': return git, by
    if git == 'merged': return ('not in use', old) if (old := waits_for_use(w)) else ('to be ended', 'its branch is in main')
    if asks and at is None and word != 'done': return 'waits for the host user', f'{who} asks, and does not say about which piece'
    if who and not p and git != 'ahead' and word != 'done' and w['yes']: return 'stands still', f'{who} was closed'
    if held and (p or not who): return held
    if git == 'ahead': return after or ('waits for a merge', by)
    if word == 'done': return ('not in use', old) if (old := waits_for_use(w)) else ('to be ended', f'{who} said done')
    if not w['yes']: return 'needs a card', ''
    if not who: return 'next', ''
    if after: return after
    if fresh: return 'at work', who
    if at is False: return 'stands still', f'{who} is at another piece'
    t = rests_since(who); m = round((NOW - t) / 60) if t else None
    if m is None: return 'unknown', f'ph has no word on when {who} went to rest'
    if at and m <= 20: return 'at work', who   # it has just ended a turn, and says that it is at this one
    return 'stands still', f'{who} rests for ' + (f'{m} min' if m < 60 else f'{m // 60} h')
def lost(w, floor):
    """It has begun, and no open session has it. With an open card the host user has it, and if ph does not answer nobody knows."""
    return w['state'] in OPEN and bool(w['session'] or w['branch'] or last_word(w)[0] == 'done') and (not w['session'] or sessions() is not None and w['session'] not in sessions()) and not any(c.get('state') == 'open' and names(c, w) for c in floor)
def in_words(r):
    """The states that everybody reads: Running, Waits for, You, Ready, Stopped, Nobody has it, Finished but not in use, and Done. What has no yes yet is a You without a card, what
    still needs its end is Running, and what nobody can tell is Stopped with the reason: nobody is known to be on it."""
    is_, by = r['is'], r['by']
    if r['lost']:
        who = f"{r['session']} was closed" if r['session'] else ''; more = {'to be ended': 'its proof is still to come', 'not in use': f'finished, not in use: {by}', 'waits for a merge': f'waits for a merge, {by}', 'waits for another piece': f'waits for {by}', 'needs a card': 'it has no yes', 'next': ''}.get(is_, by if by != who else '')
        return 'Nobody has it' + (f', {who}' if who else '') + (f': {more}' if more else '')
    return {'not in use': f'Finished, not in use: {by}', 'at work': f'Running {by}', 'to be ended': ' '.join(['Running', r['session']]).strip() + ', its proof is still to come', 'waits for the host user': f'You, {by}', 'needs a card': 'You', 'waits for a test run': f'Waits for a test run, {by}',
        'waits for a merge': f'Waits for a merge, {by}', 'waits for another piece': f'Waits for {by}', 'waits': f'Waits for {by}', 'next': 'Ready' if r['ready'] else f"Waits for {r['after']}", 'done': 'Done', 'dropped': 'Dropped'}.get(is_, f'Stopped, {by}')
def ending(w):
    """The command that ends it, with what can be looked up filled in."""
    git, by = built(w); return f"ph work end {w['id']} {shlex.quote(by) if git == 'merged' else 'PROOF'} WHO"

# ---- the commands
def made(v, before=(), names={}):
    """A new piece out of the words of add, looked at and not written yet. BEFORE are those that will be written with it."""
    p = argparse.ArgumentParser(prog='ph work add'); p.error = lambda why: refuse(f'{why}. Words with a blank in them go in quotes, as --source "card dd5"')
    for k in ('title', 'project', 'yes', 'source', 'ends'): p.add_argument(f'--{k}', default='')
    p.add_argument('--begins', default=''); p.add_argument('--as', dest='name', default='')
    p.add_argument('--guess', type=int, default=0); p.add_argument('--steps', default='RAV'); p.add_argument('--piece', action='append', default=[]); p.add_argument('--after', default=''); p.add_argument('--found-in', default='')
    a = p.parse_args(v)
    for k, what in (('yes', 'the words of the host user, without which nothing is accepted'), ('source', 'where these words can be looked up'), ('title', 'what it is'), ('project', 'which project'), ('ends', 'where it ends')):
        if not getattr(a, k): refuse(f'--{k} is missing: {what}')
    if why := source(a.source) or says(a.yes, a.source): refuse(why)
    a.source = dated(a.source); steps = [s for s in 'RAV' if s in a.steps.upper().replace(' ', '')]
    if 'V' not in steps: refuse('--steps is RAV, or fewer of them, and V is always there')
    a.after, a.found_in = names.get(a.after, a.after), names.get(a.found_in, a.found_in); there = all_work() + list(before)
    for id in (a.after, a.found_in): id and id not in [w['id'] for w in before] and load(id)
    if same := next((w for w in there if flat(w['title']) == flat(a.title) and dated(w['source']) == a.source), None): refuse(f"{same['id']} has this title and this source already")
    at = a.begins[:1].upper() or steps[0]
    if at not in steps: refuse(f"--begins is one of its steps, {' '.join(steps)}")
    w = dict.fromkeys(HEAD, '') | {'id': new_id([w['id'] for w in before]), 'title': a.title, 'project': a.project, 'state': 'next', 'steps': ' '.join(steps), 'ends': a.ends, 'yes': a.yes, 'yes at': said_at(a.source), 'source': a.source, 'guess': a.guess or '', 'after': a.after, 'found in': a.found_in, 'order': max([int(x['order'] or 0) for x in there] or [0]) + 1, 'pieces': [(False, one_line(x), '') for x in a.piece], 'reports': []}
    for s in steps[:steps.index(at)]: report(w, f'{STEPS[s]} approved', f'{a.yes} ({a.source})')
    if unsure(a.source): report(w, 'note', f'{UNSURE} ({a.source})')
    return w, a.name
def add(v): w, _ = made(v); save(w); print(f"{w['id']} is accepted: {w['title']}")
def bring(file):
    try: lines = pathlib.Path(os.path.expanduser(file)).read_text().split('\n')
    except OSError as e: refuse(f'{file}: {e.strerror}')
    except UnicodeDecodeError as e: refuse(f'{file}: byte {e.start + 1} is no letter')
    new, names, skips, bad = [], {}, [], []
    for n, l in enumerate(lines, 1):
        if not l.strip() or l.lstrip().startswith('#'): continue
        try:
            v = shlex.split(l)
            if v[0] == 'add':
                w, name = made(v[1:], new, names)
                if name in names: refuse(f'--as {name} is there twice')
                new.append(w); name and names.update({name: w['id']})
            elif v[0] == 'skip' and len(v) == 3: skips.append((dated(v[1]), v[2])); (why := source(v[1])) and refuse(why)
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
        for w in done: path(w['id']).unlink(missing_ok=True)
        refuse(f'{e}, so nothing is written')
    print('\n'.join(f"{w['id']} {w['title']}" for w in new)); print(f'{len(new)} pieces and {len(skips)} yeses that need none are written')
def reword(id, words='', *src):
    w = load(id); src = ' '.join(src)
    if not words or not src: refuse('it needs THE WORDS and their SOURCE')
    if why := source(src) or says(words, src): refuse(why)
    src = dated(src); report(w, 'the yes is', f"now {words} ({src}), and was {w['yes']} ({w['source']})"); w.update({'yes': words, 'source': src, 'yes at': said_at(src)}); unsure(src) and report(w, 'note', f'{UNSURE} ({src})'); save(w); print(f'{id}: {words} ({src})')
def give(id, pane, comment=''):
    w = load(id); panes = sessions()
    if panes is None: refuse('ph does not say which sessions there are')
    if w['state'] not in OPEN: refuse(f"{id} is {w['state']}")
    if pane not in panes: refuse(f'there is no session {pane}')
    w.update(session=pane, state='going', started=w['started'] or stamp()); report(w, 'given', f'to {pane}'); save(w)
    unsafe = f" {UNSURE[0].upper()}{UNSURE[1:]} ({w['source']}), so ask the phantom before you do what can't be undone." if any(l.endswith(f"{UNSURE} ({w['source']})") for l in w['reports']) else ''
    ph('tell', pane, f"From the phantom, a piece of work for you, {id}: {w['title']}{'' if w['title'][-1] in '.?!' else '.'}{comment}{unsafe} It ends when: {w['ends']}. Its page: {path(id)} , and ph work {id} prints it with its cards and their answers. Once you have a branch, say it once, in its folder: ph work {id} branch. Report with: ph work {id} going, review, question, stuck or done, and your words behind it; ph work {id} piece \"WHAT: ITS CHECK\" for what you build, and ph work {id} checked N \"PROOF\" once a piece has passed its check against the real thing."); print(f'{id} is with {pane}')
def typed(c, a):
    """The messages of this card that the host user typed, by when they went out. ph says it, at this moment and out of its memory: the answer file is only what it is asked for."""
    return {t['sent']: t for t in a.get('told') or [] if isinstance(t, dict) and t.get('sent') and t.get('id') and store.whose(t['id'], t.get('text') or '') == 'typed'}
def allowed(c, x, n, theirs):
    """Whether they typed this answer, the Nth on the card, to the card as it stands now. The end of the ID says to what it was (allows in src/board.rs)."""
    t = theirs.get(x['sent']) or {'id': '', 'text': ''}; m = re.fullmatch(r'[^.]+\.([0-9a-f]{16})\.(\d+)\.([yn-]+)', t['id']); store.DIR = BOARD
    of_it = t['text'].split('\n')[0].endswith(f", entry {c['id']}), the owner says:")   # 2 cards that say the same have the same fingerprint
    return bool(m) and of_it and m[1] == store.asked_as(c['id']) and int(m[2]) == int(c.get('asked', 0) * 1000) and len(m[3]) == max(1, len(c.get('asks') or [])) and m[3][n] == ('n' if x.get('is') == 'no' else 'y')
UNSURE = 'ph does not confirm this yes'
def unsure(src):
    """Whether ph can't confirm a yes that is taken from a card. The page says so then."""
    c = next((c for c in cards() if src == f"card {c.get('short')}"), None)
    if not c: return False
    a = answer(c) or {}; each = (a.get('each') or [])[:len(c.get('asks') or [])]; keyed = typed(c, a); its = each if c.get('asks') else [a.get('yes')]
    return not (its and any(x and x.get('is') != 'no' for x in its) and all(x and x.get('sent') and allowed(c, x, n, keyed) for n, x in enumerate(its)))
def from_card(short):
    """The yes that was sent on a card: a new piece for the session that the card names, or the next step of the piece it is about."""
    c = next((c for c in cards() if c.get('short') == short), None) or refuse(f'there is no card {short}'); a = answer(c)
    if a is None: refuse(f"the answer on card {short} cannot be read, so no piece is made and nobody has the yes. Put {BOARD / c['id']}.answer.json right by hand, and then: ph work card {short}")
    sent = lambda x: x and x.get('sent'); each = (a.get('each') or [])[:len(c.get('asks') or [])]
    if c.get('asks') and not (len(each) == len(c['asks']) and all(map(sent, each))): return   # it goes on once each has its answer
    yes = [n for n, x in zip(c['asks'], each) if x.get('is') != 'no'] if c.get('asks') else [c.get('yes') or c.get('enter')] if sent(a.get('yes')) and a['yes'].get('is') != 'no' else []
    its = str(c.get('work') or '').split(); alone = dict.fromkeys(its)
    # With a piece for each question, each hears only what was said to its own.
    if len(its) > 1 and len(its) == len(each): alone = {i: [(n, x.get('is')) for n, x, p in zip(c['asks'], each, its) if p == i] for i in its}
    elif its and not yes and sent(a.get('yes') or (each or [None])[0]): alone = {its[0]: [(c.get('no') or c['title'], 'no')]}
    if not yes and not (its and (each if c.get('asks') else sent(a.get('yes')))): return   # no answer is no no
    store.DIR = BOARD
    if store.older(a, store.asked_as(c['id'])): print(f'nothing began by the answer on card {short}: it was to an older text of it. board back {short} puts it up again, and they press once more'); return
    keyed = typed(c, a)
    if not all(allowed(c, x, n, keyed) for n, x in enumerate(each if c.get('asks') else [a['yes']])): print(f'nothing began by the answer on card {short}: ph does not confirm that the host user gave it to the card as it is now. board back {short} puts it up again, and they press once more'); return
    beside = [x for k in ('comments', 'whole') for x in a.get(k) or [] if sent(x) and x['sent'] >= c.get('asked', 0)]; sure = all(' '.join(x['text'].split()) in ' '.join((keyed.get(x['sent']) or {'text': ''})['text'].split()) for x in beside)
    said = [x['text'] for x in beside]; words, src, yes0 = ' ... '.join(yes + said), f'card {short}', yes
    comment = f" The host user wrote beside the yes: \"{one_line(' / '.join(said))}\". If the comment changes what is to be done, ask the phantom before you begin." if said else ''; waits = bool(said) and (c.get('kind') == 'permission' or not sure)   # words that ph does not confirm go to nobody before the phantom has looked
    quiet = c['id'] in kept_here([c], BOARD, WORK)
    there = lambda pane: pane and pane in (sessions() or {}); written = one_line(' / '.join(said)); tell = []
    for id, own in alone.items():
        yes = [n for n, is_ in own if is_ != 'no'] if own else yes0; words = ' ... '.join(yes + said)
        try: w = read(id)
        except Unread as e: print(f'the page of {id} cannot be read: {e}. The yes stands on card {short} and nobody else was told of it: put {path(id)} right by hand, and tell its session'); continue
        if w['state'] not in OPEN: print(f"{id} is {w['state']}, and the yes changes nothing there"); continue
        off = [n for n, is_ in own or [] if is_ == 'no']; theirs = 'yes' if quiet else words   # the head of the page has only what they said yes to
        if quiet: words = 'yes' + (' and no' if off else '')   # git keeps the card on this machine, and the page of the piece may go further
        elif yes and off: words = f"{' ... '.join(yes)} ... no: {' ... '.join([*off, *said])}"
        if not yes:
            report(w, 'answered', f"no ({src})" if quiet else f"no: {' ... '.join(off + said)} ({src})"); save(w); print(f'{id} has a no' + ('' if w['session'] else f". If it's off: ph work end {id} \"no: {src}\" phantom")); continue
        report(w, 'answered', f'{words} ({src})'); w['yes'] or w.update({'yes': theirs, 'source': src, 'yes at': said_at(src)}); save(w); pane = w['session']; print(f'{id} has the answer')
        if waits: print(f'it waits for you, since a comment stands beside the yes: "{written}". Then: ph work give {id} {pane or "PANE"}'); continue
        if not there(pane): print(f"no session has it: {pane or 'none'} is not there"); continue
        tell.append((pane, f"From the phantom, the host user said yes on card {short} to your piece {id}, {w['title']}: {' and '.join(yes)}{'' if yes[-1].endswith('.') else '.'}{f' They said no to: {one_line(chr(32).join(off))}' if off else ''}{comment}{' The card asked about other pieces too, and the comment may be about those.' if comment and len(its) > 1 else ''} It stands at {step_of(w, cards())} now, and ph work {id} prints its page and its cards."))
    for pane, text in tell: ph('tell', pane, text); print(f'{pane} was told')   # after all writing, since the first word to ph lets others write
    if c.get('work'): return
    if quiet and (WORK / 'priority.md').exists(): return print(f'no piece is made, since git keeps the card on this machine and a new page would not stay here. Make it with ph work add "TITLE" TAG --here, and then: ph work give ID {c["gives"]}')
    begins = {'Research': 'A', 'ADRs': 'V'}.get(c.get('step'), 'V'); w, _ = made(['--title', c['title'], '--project', c['project'], '--yes', words, '--source', src, '--ends', c['ends'], '--steps', 'RAV' if c.get('step') in ('Research', 'ADRs') else 'V', '--begins', begins])
    save(w); in_the_order(); id, pane = w['id'], c['gives']; print(f'{id} is made')
    if waits: return print(f'it waits for you, since a comment stands beside the yes: "{written}". Then: ph work give {id} {pane or "PANE"}')
    if not there(pane): return print(f"no session has it: {pane or 'none'} is not there")
    give(id, pane, comment)
def approved(id, name, words='', *src):
    src = ' '.join(src)
    w = load(id); full = STEPS.get(name[:1].upper()); mine = w['steps'].split()
    if full not in [STEPS[s] for s in mine]: refuse(f"{id} has the steps {w['steps']}")
    if not words or not src: refuse('a yes to a step needs its words and their source')
    if why := source(src) or says(words, src): refuse(why)
    report(w, f'{full} approved', f'{words} ({dated(src)})'); unsure(src) and report(w, 'note', f'{UNSURE} ({src})'); save(w); print(f"{id}: {step_of(w, cards())}")
def leave(w, why):
    """The cards of a piece that has ended go from in progress by themselves, so what stands there is what goes on."""
    is_of = lambda c, x: names(c, x) or x['source'] == f"card {c.get('short')}"
    for c in cards():
        if c.get('state') != 'progress' or not is_of(c, w) or any(x['state'] in OPEN and is_of(c, x) for x in all_work() if x['id'] != w['id']): continue
        if at := [i for i in UNREAD if i in str(c.get('work') or '').split() or says_unread(i, c.get('short') or c['id'])]: print(f"card {c['short']} stays: {at[0]} may need it, and its page cannot be read"); continue
        a = answer(c)
        if a is None: print(f"card {c['short']} stays: its answer cannot be read"); continue
        if any(x and not x.get('sent') for x in [a.get('yes'), *(a.get('each') or []), *(a.get('comments') or []), *(a.get('whole') or [])]): print(f"card {c['short']} stays: something is written or picked on it and not sent"); continue
        r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('store.py')), 'end', c['short'], one_line(why)], capture_output=True, text=True, env={**os.environ, 'BOARD_DIR': str(BOARD)}); print(f"card {c['short']} " + ('has gone too' if r.returncode == 0 else 'stays: ' + r.stderr.strip()))
def end(id, what='', who=''):
    w = load(id); n = sum(p[0] for p in w['pieces'])
    parts = w['pieces'] and n == len(w['pieces'])   # its parts were with several sessions, and all passed
    if w['state'] not in OPEN or w['state'] == 'next' and not parts and built(w)[0] != 'merged': refuse(f"{id} is {w['state']}" + (f", and {n} of {len(w['pieces'])} pieces have passed their check" if w['pieces'] else ''))
    if not what or not who: refuse('an end needs its PROOF, and WHO has looked at it')
    if bad := proof(what) or not_in_use(what): refuse(bad)
    if who == w['session']: refuse(f'{who} did it, so somebody else has to look at the proof')
    if n < len(w['pieces']): refuse(f"{n} of {len(w['pieces'])} pieces have passed their check")
    untimed = w['imported'] or not w['started']; work, rest = ('', '') if untimed else took(w)
    w.update(ended=stamp(), took=work, rest=rest, proof=what, **{'seen by': who}); report(w, 'ended', what); save(w); print(f'{id} is done' + ('' if untimed else f': {work} min of work, {rest} min of rest')); leave(w, f'over: {what}')
def drop(id, why=''):
    w = load(id); why or refuse('dropping needs a REASON: the SOURCE of a later no, or the ID that replaces it')
    if re.fullmatch(f'[{SIGNS}]{{3}}', why): load(why)
    elif bad := source(why): refuse(bad)
    w.update(ended=stamp(), **{'replaced by': why}); report(w, 'dropped', why); save(w); leave(w, f'dropped: {why}')
def first(id): w = load(id); w['order'] = min(int(x['order'] or 0) for x in all_work()) - 1; save(w)
def hear(id, word, *a):
    w = load(id)
    if word not in ('branch', 'cards', 'going', 'review', 'question', 'stuck', 'waits', 'done', 'piece', 'checked', 'failed'): refuse(f'{word} is no report: branch, going, review, question, stuck, waits, done, piece, checked or failed')
    if ME != 'phantom' and ME != w['session']: refuse(f"{w['session'] or 'nobody'} has it, and only that session reports on it")
    if word == 'branch': return on_branch(w, a)
    if word == 'waits':
        if a[:1] == ('run',) and len(a) == 2 and a[1].strip(): a = (f'run {one_line(a[1])}',)
        elif len(a) != 1 or a[0] == id or a[0] not in [x['id'] for x in all_work() if x['state'] in OPEN]: refuse('for what? run "WHICH", or the ID of another open piece')
    if word == 'cards':
        if gone := [s for s in a if s not in [c.get('short') for c in cards()]] or not a: refuse(f'there is no card {gone[0]}' if a else 'which cards? Their three signs')
        w['cards'] = ' '.join(dict.fromkeys([*w['cards'].split(), *a])); report(w, 'cards', ' '.join(a)); return save(w)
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
def on_branch(w, a):
    """The repository is written down and not the worktree, which goes with the merge."""
    git = lambda repo, *more: subprocess.run(['git', '-C', os.path.expanduser(repo), *more], capture_output=True, text=True).stdout.strip(); a = a or ('.', git('.', 'branch', '--show-current')); out = []
    if len(a) % 2 or not all(a): refuse('it is REPO BRANCH, for each of its branches, or nothing in a folder that is on it')
    for repo, name in zip(a[::2], a[1::2]):
        top = git(repo, 'rev-parse', '--path-format=absolute', '--git-common-dir'); repo = top.removesuffix('/.git') if top else refuse(f'{repo} is no repository'); there = branches(repo)
        if there is None: refuse(f'{repo} has no main')
        if name not in there: refuse(f'there is no branch {name} in {repo}')
        if name in ('main', 'master'): refuse(f'{name} is what it is merged into, and no branch of its own')
        out.append(f'{repo} {name}')
    w['branch'] = ' | '.join(out); report(w, 'branch', w['branch']); save(w); print(f"{w['id']} is on {w['branch']}")
def looked_up(all, floor, only=None):
    """Each piece with all that is looked up for it, or ONLY these, and then without the times, which take the whole log."""
    panes = sessions(); running(); those = [w for w in all if only is None or w['id'] in only]
    # The repositories are asked side by side, and branches keeps what each of them says.
    asks = [threading.Thread(target=branches, args=(r,)) for r in {b.rpartition(' ')[0] for w in those if w['state'] in OPEN for b in w['branch'].split(' | ')} - {''}]
    for t in asks: t.start()
    for t in asks: t.join()
    # And so is each branch that is in main and not in what runs here, since there are many of these between 2 builds.
    asks = [threading.Thread(target=waits_for_use, args=({'branch': b},)) for b in {b for w in those if w['state'] in OPEN for b in w['branch'].split(' | ')} - {''}]
    for t in asks: t.start()
    for t in asks: t.join()
    for w in those:
        where, by = standing(w, panes, floor, all); t = took(w) if only is None and w['state'] == 'going' and w['started'] else (w['took'] or 0, w['rest'] or 0); n = sum(p[0] for p in w['pieces']); step = step_of(w, floor)
        yield {**{k: w[k] for k in HEAD}, 'project': w['project'] or w.get('folder', ''), 'state': w['state'], 'step': step, 'checked': f"{n} of {len(w['pieces'])}" if w['pieces'] and step == STEPS['V'] else '', 'is': where, 'by': by, 'lost': lost(w, floor), 'at': bool(w['state'] in OPEN and (p := (panes or {}).get(w['session'])) and is_at(w, p, all)), 'card': by[5:] if by.startswith('card ') else '', 'end': ending(w) if where == 'to be ended' else '', 'took': t[0], 'rest': t[1], 'last': one_line((w['reports'] or [''])[-1])[17:]}
def rows(only=None, all=None):
    all = all or all_work(); out = list(looked_up(all, cards(), only)); ended = {w['id'] for w in all if w['state'] not in OPEN}
    for r in out: r['ready'] = r['is'] == 'next' and (not r['after'] or r['after'] in ended); r['says'] = in_words(r)
    f = WORK / 'priority.md'; at = {i: n for n, i in enumerate(re.findall(r'^\d+\. (\w{3}) ', f.read_text(errors='replace'), re.M))} if f.exists() else {}
    return sorted(out, key=lambda r: (PLACES.index(r['is']), at.get(r['id'], len(at)) if at else int(r['order'] or 0)))
def broken(): return [f'card {n} cannot be read, so ' + ('what was answered there' if n.endswith('.answer.json') else 'whether a piece waits on it') + ' is unknown' for n in sorted(BROKEN)]
def unread():
    """A line for each page that cannot be read, as the floor takes them: it shows them under unknown."""
    return [{**dict.fromkeys(HEAD, ''), 'id': id, 'title': 'Its page cannot be read', 'state': '', 'step': '', 'checked': '', 'is': 'unknown', 'by': why, 'says': f'Stopped, {why}', 'lost': False, 'at': False, 'card': '', 'end': '', 'took': 0, 'rest': 0, 'last': '', 'ready': False} for id, why in sorted(UNREAD.items()) if re.fullmatch(f'[{SIGNS}]{{3}}', id)]
def show(as_json=False):
    rs = rows()
    if as_json:
        rs += unread()
        if (f := WORK / 'priority.md').exists():   # with the one order of all work the Floor shows that, and the folder of a piece is its tag
            at = {i: n for n, i in enumerate(re.findall(r'^\d+\. (\w{3}) ', f.read_text(errors='replace'), re.M), 1)}; there = pages(WORK)
            for r in rs: r['place'] = at.get(r['id'], len(at) + 1); r['tag'] = there[r['id']].parent.name if r['id'] in there and r['is'] not in ('done', 'dropped') else r['workstream']
            rs.sort(key=lambda r: (r['is'] in ('done', 'dropped'), r['place']))
        return print(json.dumps(rs, ensure_ascii=False, indent=1))
    if UNREAD: print(f"missing here, since {'its page' if len(UNREAD) == 1 else 'their pages'} cannot be read: {', '.join(sorted(UNREAD))}. ph work check says why")
    for l in broken(): print(l)
    n = lambda p: sum(r['is'] == p for r in rs); none = sum(r['lost'] for r in rs); print(', '.join([f'{n(p)} {p}' for p in PLACES[:-2] if n(p)] + [f'{none} that nobody has'] * bool(none)) or 'no work is open'); was = ''
    for r in rs:
        if r['is'] == 'dropped' or r['is'] == 'done' and not r['ended'].startswith(stamp()[:10]): continue
        if r['is'] != was: was = r['is']; print(f'\n{was}')
        steps = ' '.join(s.lower() if STEPS[s] != r['step'] else s for s in r['steps'].split()) + (', step unknown' if r['step'] == 'unknown' else ''); print(f"  {r['id']}  {steps:<6}{', ' + r['checked'] + ' checked' if r['checked'] else ''}  {r['project']}: {r['title']}{' (' + r['by'] + ')' if r['by'] else ''}  {r['last'][:93]}")
        if r['end']: print(f"       {r['end']}")
def page(id):
    """The file as it is, and then what is looked up: where it stands, and its cards with all that was answered on them."""
    w = load(id); print(path(id).read_text().rstrip()); floor = cards(); r = rows([id])[0]
    print(f"\n## Looked up now\n\n- {r['says']}\n- step: {r['step']}"); r['end'] and print(f"- to end it: {r['end']}")
    for l in broken(): print(f'- {l}')
    mine = cards_of(w, floor); print('\n## Its cards\n' if mine else '\nIt has no cards.')
    for c in mine:
        a = answer(c) or {}; print(one_line(f"- {c.get('short')} {c['title']} ({c.get('step') or c.get('kind') or 'card'}, {'in progress' if c['state'] == 'progress' else 'over' if c['state'] == 'done' else c['state']}, asked {stamp(c.get('asked') or 0)})" + ('' if answer(c) is not None else ': its answer cannot be read')))
        said = [(x['sent'], x['text']) for k in ('comments', 'whole', 'before', 'past') for x in a.get(k) or [] if x.get('sent') and x.get('text')]
        said += [(x['sent'], ('no' if x.get('is') == 'no' else 'yes') + (f": {c['asks'][n]}" if n is not None and n < len(c.get('asks') or []) else '')) for n, x in [(None, a.get('yes')), *enumerate(a.get('each') or []), *((None, x) for x in a.get('past') or [])] if x and x.get('sent') and x.get('is')]
        for t, text in sorted(said, key=lambda s: s[0]): print(f'  - {stamp(t)} {one_line(text)}')
def check(whole=False):
    bad, perhaps, all = [], [], all_work(); skips = WORK / 'skipped.txt'; skipped = skips.read_text(errors='replace') if skips.exists() else ''; known = {dated(s) for s in {w['source'] for w in all} | {m for w in all for r in w['reports'] for m in re.findall(r'\(((?:ledger|card|log|note) [^)]*)\)', r)}}
    bad += [f"{id}: its page cannot be read: {why}. Put {path(id)} right by hand" for id, why in sorted(UNREAD.items())]
    for w in all:
        if w['yes'] and (why := source(w['source']) or says(w['yes'], w['source'])): bad.append(f"{w['id']}: {why}")
        if w['state'] == 'done' and not re.match(r'no: .*\S', w['proof']) and (why := proof(w['proof'])): bad.append(f"{w['id']}: {why}")
    first_day = min([w['yes at'] for w in all if w['yes at']] or [stamp()])[:10]
    for m in re.finditer(r'^- (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC: the host user answered (.*(?:\n(?!- ).*)*)', LEDGER.read_text(errors='replace') if LEDGER.exists() else '', re.M):
        card = re.search(r'(?:Phantom|Phactory) Floor, (\w{3}) ', m[2])
        if m[1][:10] < first_day or not re.search(r'(?:\\n|\n)\s*Yes\b', m[2]): continue
        if f'ledger {m[1]}' not in known and f'ledger {m[1]}' not in skipped and not (card and f'card {card[1]}' in known) and not any(says_unread(i, f'ledger {m[1]}', *([f'card {card[1]}'] if card else [])) for i in UNREAD): bad.append(f"ledger {m[1]}: a yes{' on card ' + card[1] if card else ''} without a piece of work, and no line why not")
    # An ok in their own words, on a card, on a page or in the chat. Which of them are a yes only somebody who reads them can say.
    OK = r'\b(yes|ye?p|yeah|ok|okay|approved?|agreed?|lgtm|do it|go ahead|looks? good|sounds good|let\'?s (?:do|go))\b'; mark = lambda s, text: s not in known and s not in skipped and perhaps.append(f'{s}: perhaps a yes, "{one_line(text)[:90]}"')
    for m in re.finditer(r'^- (\d{4}-\d\d-)(\d\d \d\d:\d\d) UTC, (?:the host user|he) said: (.*)', log(), re.M):
        if (m[1] + m[2])[:10] >= first_day and re.search(OK, m[3], re.I) and not re.match(r'On ("|the ((Phantom|Phactory) )?[Ff]loor)', m[3]): f'log {m[2]}:' in skipped or mark(f'log {m[1]}{m[2]}', m[3])
    for f in sorted((PH / 'notes').glob('*.txt')):
        if stamp(f.stat().st_mtime)[:10] < first_day: continue
        for n, l in enumerate(f.read_text(errors='replace').split('\n'), 1):
            if re.match(r'\S+:\d+: ', l) and re.search(OK, l.split(': ', 1)[1], re.I): mark(f'note {f.name}:{n}', l.split(': ', 1)[1])
    for c in cards():
        a = answer(c) or {}; hit = next((x['text'] for k in ('comments', 'whole', 'before') for x in a.get(k) or [] if x.get('sent') and stamp(x['sent'])[:10] >= first_day and re.search(OK, x['text'], re.I)), None)
        if hit and c.get('short'): mark(f"card {c['short']}", hit)
    bad += [f"{r['id']}: {r['says']}, {r['title']}" + (f". {r['end']}" if r['end'] else '') for r in rows() if r['is'] in ('to be ended', 'not in use', 'stands still', 'unknown') or r['lost']] + broken()
    to = {r['id']: r['by'] for r in rows() if r['is'] == 'waits for another piece'}   # each piece waits for 1 other, so a ring is found by walking on
    for i in to:
        ring = [i]
        while (n := to.get(ring[-1])) and n not in ring: ring.append(n)
        if n == i == min(ring): bad.append(f"{' and '.join(ring)}: they wait for each other, so none of them begins")
    for w in all:
        if w['state'] == 'next' and (n := next((n for n, p in (sessions() or {}).items() if p.get('state') == 'working' and re.search(rf'\b{w["id"]}\b', p.get('about') or '')), None)): bad.append(f"{w['id']}: stands under next, and {n} is at it: ph work give {w['id']} {n}")
    print('\n'.join(bad) or f'{len(all)} pieces: each source and each proof is there, and each yes in the ledger has its piece')
    perhaps = list(dict.fromkeys(perhaps))
    if perhaps: print('\n'.join(['', *perhaps]) if whole else f'\n{len(perhaps)} sentences are perhaps a yes: ph work check --all lists them')
    sys.exit(bool(bad))
def skip(src, why=''):
    if bad := source(src): refuse(bad)
    why or refuse('WHY does that yes need no piece?'); WORK.mkdir(parents=True, exist_ok=True); open(WORK / 'skipped.txt', 'a').write(f'{dated(src)}: {one_line(why)}\n')

if __name__ == '__main__':
    a = sys.argv[1:]; mine = {'add': lambda *v: add(list(v)), 'first': first, 'give': give, 'approved': approved, 'end': end, 'drop': drop, 'skip': skip, 'import': bring, 'yes': reword}
    try:
        if not a or a[0] == 'ls': show('--json' in a)
        elif a[0] in ('help', '--help', '-h'): print(__doc__)
        elif a[0] == 'check': check('--all' in a)
        elif a[0] == 'card' and len(a) == 2: alone(); from_card(a[1])   # the floor calls it, and all it does is written on the card and in its answer
        elif a[0] in mine:
            if ME != 'phantom': refuse('only the phantom adds, orders, hands out and ends work. Report with: ph work ID going "COMMENT"')
            alone(); mine[a[0]](*a[1:])
        elif len(a) == 1: page(a[0])
        else: alone(); hear(*a)
    except OSError as e: refuse(f'{e.strerror}: {e.filename}')
    except TypeError: refuse(f'that is not how it goes. ph work help tells: {shlex.join(a)[:80]}')
