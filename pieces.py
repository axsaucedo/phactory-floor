#!/usr/bin/env python3
"""The new ph work: a file for each piece of work, in the folder of its workstream, and work/priority.md with the order of all that are open.

  ph work                    the first 30, with where each one stands. ph work all prints every piece, ph work TAG one workstream
  ph work cards              the first 30 with their cards below them, and what you answered
  ph work ID                 the file of a piece, and its path
  ph work add "TITLE" TAG [--at PLACE] [--here]
                             makes its file and its line, at the end or at that place, and prints what stands around it. --here is for what may not go to GitHub: git keeps its
                             file on this Mac, and the list has only its ID
  ph work move ID PLACE      to that place, and the others close up
  ph work end ID PROOF WHO   PROOF is commit REPO SHA, file PATH, page ADDRESS, or no: REASON. WHO has looked at it, and is not its session
  ph work runs [QUEUE.json]  the runs that wait for the machine, in the order of their pieces: the first line goes next. A queue is a list of
                             [SESSION, MINUTES, WHAT], and without one a line of stdin is SESSION, a blank and what it is
  ph work clean              days in work/done that are over 7 days old become a line for each piece, once GitHub has their files

All else is written in the files by whoever knows it: the words of the yes, the session, the checks, what comes first. A line of priority.md may be moved by
hand too: the next ph work puts the numbers, the headings, the titles and the tags right. A folder is a workstream, and a new one is made by hand."""
import argparse, datetime, fcntl, json, os, pathlib, re, subprocess, sys, time
PHANTOM = pathlib.Path(os.environ.get('PH_DIR') or pathlib.Path.home() / '.ph') / 'phantom'; WORK = pathlib.Path(os.environ.get('PH_WORK') or PHANTOM / 'work')
os.environ.setdefault('BOARD_DIR', str(next((p for p in (PHANTOM / 'floor', PHANTOM / 'board') if p.exists()), PHANTOM / 'floor')))
import store   # the cards, and one pool of IDs for them and the pieces
LIST, DONE = WORK / 'priority.md', WORK / 'done'; ID = f'[{store.SIGNS}]{{3}}'; LEVELS = (('Curated', 30), ('Rough', 60), ('Piled', None)); KEPT = 7
INTRO = ('# The order of all open work', 'The higher a line stands, the earlier it goes. `ph work` writes the numbers and the headings, and lines may be moved by hand.')   # it stood over the first lists, and goes with the next writing

def refuse(why): sys.exit(f'work: refused, {why}')
def warn(what): print(f'work: {what}', file=sys.stderr)
def one_line(s): return re.sub(r'[\x00-\x1f\x7f-\x9f]', '', ' '.join(str(s).split()))
def head(path):
    """The fields at the top of a file, up to the first empty line."""
    return dict(l.split(': ', 1) for l in path.read_text(errors='replace').split('\n\n')[0].split('\n') if ': ' in l)
def files():
    """Every open piece: its ID and its file."""
    out = {}
    for p in [*sorted(WORK.glob('*/???.md')), *sorted(WORK.glob('???.md'))]:   # one right in work keeps its place too, and is named (main)
        if p.parent != DONE and re.fullmatch(ID, p.stem) and not (p.parent == WORK and head(p).get('ended')): out[p.stem] = p if p.stem not in out else refuse(f'{p.stem} is there twice: {out[p.stem]} and {p}. Put one of them away by hand')
    return out
def ended(): return store.ever(WORK) - {*files()}
def private(paths):
    """Those that git keeps on this Mac. The list and the weeks go to GitHub, so they say nothing of such a piece. Where git gives no answer nothing is written."""
    r = subprocess.run(['git', '-C', str(WORK), 'check-ignore', '--no-index', '-z', '--stdin'], input='\0'.join(map(str, paths)), capture_output=True, text=True, env={**os.environ, 'LC_ALL': 'C'})
    if r.returncode not in (0, 1) and 'not a git repository' not in r.stderr: refuse(f'git does not say which pages stay on this Mac: {one_line(r.stderr)[:200]}')
    return {pathlib.Path(p) for p in r.stdout.split('\0') if p}
def floors(): return [x for x in ('board', 'floor') if not (WORK.parent / x).is_symlink()]   # after the change of its name the old one is a link, and git says nothing of what is behind a link
def keep_here(id):
    """The line for git comes before the file, since what is there may be on GitHub within seconds. The Floor makes a copy of each page in its own folder, which goes there too."""
    top = subprocess.run(['git', '-C', str(WORK), 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip(); f = pathlib.Path(top or '/nowhere') / '.gitignore'
    if not top or not f.exists(): refuse(f'there is no .gitignore above {WORK} that could keep it on this Mac')
    at = WORK.resolve().relative_to(pathlib.Path(top).resolve()); l = f.read_text().split('\n'); n = max((n for n, x in enumerate(l) if x.startswith(f'/{at}/**/')), default=len(l) - 1); l[n + 1:n + 1] = [f'/{at}/**/{id}.md', *(f'/{at.parent / x}/**/work-{id}.*' for x in ('board', 'floor'))]; store.put(f, '\n'.join(l))
def words(id, path, here): return f'{id} on this Mac' if path in here else f'{id} {one_line(head(path).get("title", "no title"))} #{path.parent.name}'
def order(all):
    """The IDs as they stand in the list, then those that it doesn't name. A line that says nothing we know stops all writing: somebody meant something by it."""
    ids, was = [], LIST.read_text() if LIST.exists() else ''
    for n, l in enumerate(was.split('\n'), 1):
        if not l.strip() or l in [f'## {name}' for name, _ in LEVELS] or l in INTRO: continue
        m = re.match(rf'(?:\d+\.|-)?\s*({ID})\b', l)
        if m and m[1] in all: m[1] in ids or ids.append(m[1])
        elif m and m[1] in ended(): pass
        else: refuse(f'line {n} of {LIST} names no open piece: {l[:70]}. Take it out, or put its file back')
    return ids + [i for i in all if i not in ids]
def write(ids, all):
    out, n, here = [], 0, private(all.values())
    for name, upto in LEVELS:
        if n and n >= len(ids): break
        out.append((f'\n## {name}\n\n' if n else '') + ''.join(f'{n + k}. {words(i, all[i], here)}\n' for k, i in enumerate(ids[n:upto], 1))); n = upto or len(ids)
    store.put(LIST, ''.join(out))
def at(ids, place): return int(place) - 1 if re.fullmatch(r'[1-9]\d*', str(place)) else refuse('a place is a number, 1 or more')
def told(ids, id):
    n = ids.index(id); return f'{id} is at place {n + 1} of {len(ids)}' + (f', before {ids[n + 1]}' if n + 1 < len(ids) else ', the last one')

def around(ids, all, id):
    """Where a new piece stands: in the top 10 those and its neighbours in its workstream, else its neighbours in the whole order. Nothing is looked up, so it is there at once."""
    n, here, mine = ids.index(id), private(all.values()), [i for i in ids if all[i].parent == all[id].parent]
    def line(i): l = f'{ids.index(i) + 1}. {words(i, all[i], here).removesuffix(f" #{all[i].parent.name}")}'; return f'**{l}**' if i == id else l
    def near(l): k = l.index(id); return [line(i) for i in l[max(0, k - 2):k + 3]]
    return '\n'.join(['Top 10', *map(line, ids[:10]), '', f'#{all[id].parent.name}', *near(mine)] if n < 10 else near(ids))

def queued(queue=None):
    """The runs that wait, and who started which session. Both may take long, so they are asked before anything is locked."""
    text = pathlib.Path(queue).read_text() if queue else sys.stdin.read()
    try:
        if queue and (not isinstance(q := json.loads(text), list) or [x for x in q if not isinstance(x, list) or not x]): raise ValueError
        its = [(str(x[0]), str(x[2]) if len(x) > 2 else '') for x in q] if queue else [(l.split(None, 1) + [''])[:2] for l in text.splitlines() if l.strip()]
    except (ValueError, TypeError, IndexError, KeyError): refuse(f'{queue} is no list of [SESSION, MINUTES, WHAT]')
    try: parent = {p['pane']: p.get('parent') for p in json.loads(subprocess.run([os.environ.get('PH_BIN', 'ph'), 'ls', '--json'], capture_output=True, text=True, timeout=20).stdout)}
    except (OSError, ValueError, subprocess.TimeoutExpired): parent = {}; warn('ph does not answer, so the runs of workers whose session has the piece stand last')
    return its, parent
def runs(ids, all, its, parent):
    """A run goes by the piece that it names, else by that of its session, else of the one that started the session. Of several pieces the lowest counts, so that nobody
    gets ahead by not saying which. Among the runs of one piece the older one is first, and a run without a piece is last."""
    has = {}
    for i in ids: has.setdefault(head(all[i]).get('session'), []).append(i)
    def of(who, what):
        if named := [i for i in ids if re.search(rf'\b{i}\b', what)]: return named[-1], ''
        seen = set()
        while who and who not in seen:
            if mine := has.get(who): return mine[-1], f'{who} has {len(mine)} pieces, and the run names none' if len(mine) > 1 else ''
            seen.add(who); who = parent.get(who)
        return None, 'no piece'
    rows = sorted(((ids.index(i) + 1 if i else len(ids) + 1, n, i, who, what, note) for n, (who, what) in enumerate(its) for i, note in [of(who, what)]), key=lambda x: x[:2])
    for place, _, i, who, what, note in rows: print(f'{place if i else "-":>3} {i or "---"} {who}: {one_line(what)}' + (f' ({note})' if note else ''))
def standing(all, only):
    """Where each one stands, as work.py looks it up for the Floor too, so that the list and the Floor never say two things."""
    os.environ['WORK_BOARD'] = str(store.DIR); import work
    every = work.all_work(); out = {r['id']: r['says'] for r in work.rows(only, every) + work.unread()}
    floor = work.cards(); return {i: out.get(i, 'Stopped, its page cannot be read') for i in only}, sum(work.lost(w, floor) for w in every)
def show(ids, all, only=None):
    if not ids: return print('No work yet. Tell the phantom what you want, and it gets a place here.')
    rows = [(n, i) for n, i in enumerate(ids, 1) if (n <= 30 if only in (None, 'cards') else only == 'all' or all[i].parent.name == only)]; (is_, lost), here = standing(all, [i for _, i in rows]), private(all.values())
    cards = store.all_of_them() if only == 'cards' else []
    if lost: print(f'Nobody has {lost} of the pieces that have begun. ph work all says which')
    for n, i in rows:
        print(f'{n:3} {words(i, all[i], here)} · {is_[i]}')
        for c, title, says in store.its_cards({**head(all[i]), 'id': i}, cards): print(f'      card {c}' + (f', {says}' if all[i] in here else f' {one_line(title)}, {says}'))
    if len(rows) < len(ids): print(f'{len(rows)} of {len(ids)}. ph work all prints every piece')

def proof(s):
    """Why this is no proof, or nothing."""
    if m := re.fullmatch(r'commit (\S+) ([0-9a-f]{7,40})', s):
        repo = os.path.expanduser(m[1]); on = [b for b in ('main', 'master', 'origin/main', 'origin/master') if subprocess.run(['git', '-C', repo, 'merge-base', '--is-ancestor', m[2], b], capture_output=True).returncode == 0]
        return None if on else f'{m[2]} is not in main of {repo}'
    if m := re.fullmatch(r'file ([/~].+)', s): return None if pathlib.Path(m[1]).expanduser().exists() else f'{m[1]} is not there'
    return None if re.fullmatch(r'page https?://\S+|no: .*\S', s) else 'a proof is as: commit REPO SHA, file /WHOLE/PATH, page ADDRESS, or no: REASON'
def end(ids, all, id, what, who):
    p = all.get(id) or refuse(f'there is no open piece {id}'); what, who = one_line(what), one_line(who)
    if why := proof(what): refuse(why)
    if not who or who == head(p).get('session'): refuse('WHO has looked at it, and is not the session that did it')
    if not what.startswith('no: ') and (left := re.findall(r'^- \[ \] (.*)', p.read_text(), re.M)): refuse(f'{len(left)} of its checks are open, first: {left[0][:70]}')
    os.environ['WORK_BOARD'] = str(store.DIR); import work; work.load(id)   # it refuses a page that cannot be read, so that nobody writes over it
    if why := work.not_in_use(what): refuse(why)
    top, gap, rest = p.read_text().partition('\n\n'); day = DONE / time.strftime('%Y-%m-%d', time.gmtime()); day.mkdir(parents=True, exist_ok=True)
    store.put(p, f'{top}\nworkstream: {p.parent.name}\nended: {time.strftime("%Y-%m-%d %H:%M", time.gmtime())}\nproof: {what}\nseen by: {who}{gap}{rest}'); p.rename(day / p.name)
    ids.remove(id); all.pop(id); write(ids, all); print(f'{id} has ended, and its file is {day / p.name}')
def clean():
    """A day goes only when GitHub's main has each of its files as it is here. The lines are written first, so a stop in between loses nothing."""
    git = lambda *a: subprocess.run(['git', '-C', str(WORK), *a], capture_output=True, text=True); old = datetime.datetime.now(datetime.timezone.utc).date() - datetime.timedelta(days=KEPT)
    days = [d for d in sorted(DONE.glob('????-??-??')) if d.is_dir() and re.fullmatch(r'\d{4}-\d\d-\d\d', d.name) and datetime.date.fromisoformat(d.name) < old]
    if not days: return print(f'nothing in {DONE} is over {KEPT} days old')
    if (r := git('fetch', '-q', 'origin', 'main')).returncode: refuse(f'GitHub does not answer, so nothing goes: {one_line(r.stderr)[:200]}')
    for d in days:
        its = sorted(p for p in d.rglob('*') if not p.is_dir()); stay = private(its); its = [p for p in its if p not in stay]; far = [p.name for p in its if p.is_symlink() or not (b := git('rev-parse', '-q', '--verify', f'FETCH_HEAD:./{p.relative_to(WORK)}').stdout.strip()) or b != git('hash-object', '--no-filters', str(p)).stdout.strip()]
        if far: warn(f'{d.name} stays: GitHub does not have {len(far)} of its {len(its)} files as they are here, first {far[0]}'); continue
        y, w, _ = datetime.date.fromisoformat(d.name).isocalendar(); week = DONE / f'{y}-w{w:02}.md'; had = week.read_text() if week.exists() else f'# Ended in week {w} of {y}\n\n'
        for p in its:
            h = head(p); line = f'- {p.stem} {one_line(h.get("title", ""))} #{h.get("workstream", "")} · {d.name} · yes: {one_line(h.get("yes", ""))[:120]} ({h.get("source", "")}) · {h.get("proof", "")}\n'
            if re.fullmatch(ID, p.stem) and not re.search(rf'^- {p.stem} ', had, re.M): had += line
        store.put(week, had); [p.unlink() for p in its]; [x.rmdir() for x in sorted((x for x in d.rglob('*') if x.is_dir()), reverse=True) if not any(x.iterdir())]; any(d.iterdir()) or d.rmdir()
        if its: print(f'{d.name}: {len(its)} files went, and their lines stand in {week.name}')

if __name__ == '__main__':
    cmd, v = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else (None, [])
    if cmd in ('help', '--help', '-h'): print(__doc__); sys.exit()
    asked = queued(*v[:1]) if cmd == 'runs' else None
    WORK.mkdir(parents=True, exist_ok=True); lock = open(WORK / '.lock', 'w'); fcntl.flock(lock, fcntl.LOCK_EX); all = files(); ids = order(all)
    if LIST.exists() and (lost := [p.name for p in all.values() if p.parent == WORK]): warn(f'{", ".join(lost)} in {WORK} belongs into the folder of a workstream')
    if cmd in ('add', 'move', 'end', 'clean') and os.environ.get('PH_PANE', 'phantom') != 'phantom': refuse('only the phantom changes the order. ph tell phantom "TEXT" reaches it')
    if cmd == 'add':
        p = argparse.ArgumentParser(prog='ph work add'); p.error = refuse; p.add_argument('title'); p.add_argument('tag'); p.add_argument('--at', default=len(ids) + 1); p.add_argument('--here', action='store_true'); a = p.parse_args(v); tag = a.tag.removeprefix('#'); n = at(ids, a.at)
        tags = sorted(d.name for d in WORK.iterdir() if d.is_dir() and d != DONE and not d.name.startswith('.'))
        if tag not in tags: refuse(f'there is no workstream {tag}. There are: {", ".join(tags) or "none"}. A new one is a folder in {WORK}, made by hand')
        if not (title := one_line(a.title)): refuse('a piece needs a title')
        id = store.a_new_one(store.taken() | {*all} | ended()) or refuse('no ID is left'); f = WORK / tag / f'{id}.md'; a.here and keep_here(id)
        its = [f, *(WORK.parent / x / '.pages' / f'work-{id}.md' for x in floors())]
        if len(private(its)) != (len(its) if a.here else 0): refuse(f'git does not keep {id} as it should, so nothing was made')
        store.put(f, f'id: {id}\ntitle: {title}\n\n## Pieces, each with its check\n\n## Reports\n\n'); all[id] = f; ids.insert(n, id); write(ids, all); print(f'{told(ids, id)}. Its file: {f}\n\n{around(ids, all, id)}')
    elif cmd == 'move':
        if len(v) != 2 or v[0] not in all: refuse('move takes the ID of an open piece and its PLACE')
        n = at(ids, v[1]); ids.remove(v[0]); ids.insert(n, v[0]); write(ids, all); print(told(ids, v[0]))
    elif cmd == 'end': end(ids, all, *v) if len(v) == 3 else refuse('end takes the ID, its PROOF and WHO has looked at it')
    elif cmd == 'clean': clean()
    elif cmd == 'runs': runs(ids, all, *asked)
    elif cmd in all: print(f'{told(ids, cmd)}. {all[cmd]}\n\n{all[cmd].read_text().rstrip()}')
    elif cmd in (None, 'all', 'cards') or (cmd != 'done' and (WORK / cmd).is_dir()): write(ids, all); fcntl.flock(lock, fcntl.LOCK_UN); show(ids, all, cmd)
    else: refuse(f'there is no piece, workstream or command {cmd}. ph work help lists them')
