#!/usr/bin/env python3
"""The new ph work: a file for each piece of work, in the folder of its workstream, and work/priority.md with the order of all that are open.

  ph work                    the first 30, with where each one stands. ph work all prints every piece, ph work TAG one workstream
  ph work ID                 the file of a piece, and its path
  ph work add "TITLE" TAG [--at PLACE]
                             makes its file and its line, at the end or at that place
  ph work move ID PLACE      to that place, and the others close up
  ph work end ID PROOF WHO   PROOF is commit REPO SHA, file PATH, page ADDRESS, or no: REASON. WHO has looked at it, and is not its session
  ph work clean              days in work/done that are over 7 days old become a line for each piece, once GitHub has their files

All else is written in the files by whoever knows it: the words of the yes, the session, the checks, what comes first. A line of priority.md may be moved by
hand too: the next ph work puts the numbers, the headings, the titles and the tags right. A folder is a workstream, and a new one is made by hand."""
import argparse, datetime, fcntl, json, os, pathlib, re, subprocess, sys, time
PHANTOM = pathlib.Path(os.environ.get('PH_DIR') or pathlib.Path.home() / '.ph') / 'phantom'; WORK = pathlib.Path(os.environ.get('PH_WORK') or PHANTOM / 'work')
os.environ.setdefault('BOARD_DIR', str(next((p for p in (PHANTOM / 'floor', PHANTOM / 'board') if p.exists()), PHANTOM / 'floor')))
import store   # the cards, and one pool of IDs for them and the pieces
LIST, DONE = WORK / 'priority.md', WORK / 'done'; ID = f'[{store.SIGNS}]{{3}}'; LEVELS = (('Curated', 30), ('Rough', 60), ('Piled', None)); KEPT = 7
TOP = '# The order of all open work\n\nThe higher a line stands, the earlier it goes. `ph work` writes the numbers and the headings, and lines may be moved by hand.\n'

def refuse(why): sys.exit(f'work: refused, {why}')
def warn(what): print(f'work: {what}', file=sys.stderr)
def one_line(s): return re.sub(r'[\x00-\x1f\x7f-\x9f]', '', ' '.join(str(s).split()))
def head(path):
    """The fields at the top of a file, up to the first empty line."""
    return dict(l.split(': ', 1) for l in path.read_text(errors='replace').split('\n\n')[0].split('\n') if ': ' in l)
def files():
    """Every open piece: its ID and its file."""
    out = {}
    for p in sorted(WORK.glob('*/???.md')):
        if p.parent != DONE and re.fullmatch(ID, p.stem): out[p.stem] = p if p.stem not in out else refuse(f'{p.stem} is there twice: {out[p.stem]} and {p}. Put one of them away by hand')
    return out
def ended(): return {p.stem for p in DONE.glob('*/???.md')} | {m for p in DONE.glob('*.md') for m in re.findall(rf'^- ({ID}) ', p.read_text(), re.M)}
def order(all):
    """The IDs as they stand in the list, then those that it doesn't name. A line that says nothing we know stops all writing: somebody meant something by it."""
    ids, was = [], LIST.read_text() if LIST.exists() else ''
    for n, l in enumerate(was.removeprefix(TOP).split('\n'), 1 + (TOP.count('\n') if was.startswith(TOP) else 0)):
        if not l.strip() or l in [f'## {name}' for name, _ in LEVELS] + TOP.split('\n'): continue
        m = re.match(rf'(?:\d+\.|-)?\s*({ID})\b', l)
        if m and m[1] in all: m[1] in ids or ids.append(m[1])
        elif m and m[1] in ended(): pass
        else: refuse(f'line {n} of {LIST} names no open piece: {l[:70]}. Take it out, or put its file back')
    return ids + [i for i in all if i not in ids]
def write(ids, all):
    out, n = [TOP], 0
    for name, upto in LEVELS:
        if n and n >= len(ids): break
        out.append(f'\n## {name}\n\n' + ''.join(f'{n + k}. {i} {one_line(head(all[i]).get("title", "no title"))} #{all[i].parent.name}\n' for k, i in enumerate(ids[n:upto], 1))); n = upto or len(ids)
    store.put(LIST, ''.join(out))
def at(ids, place): return int(place) - 1 if re.fullmatch(r'[1-9]\d*', str(place)) else refuse('a place is a number, 1 or more')
def told(ids, id):
    n = ids.index(id); return f'{id} is at place {n + 1} of {len(ids)}' + (f', before {ids[n + 1]}' if n + 1 < len(ids) else ', the last one')

def standing(all):
    """Where each one stands, looked up: a session that works on it, then an open card, then whether it has its yes."""
    try: panes = {p['pane']: p for p in json.loads(subprocess.run([os.environ.get('PH_BIN', 'ph'), 'ls', '--json'], capture_output=True, text=True, timeout=20).stdout)}
    except (OSError, ValueError, subprocess.TimeoutExpired): panes = None
    cards = [c for c in store.all_of_them() if c['state'] == 'open']; w = {i: head(p) for i, p in all.items()}; has = {}
    for i in w: has.setdefault(w[i].get('session'), []).append(i)
    def one(i):
        mine = [c.get('short') for c in cards if i in str(c.get('work') or '').split() or c.get('short') in w[i].get('cards', '').split()]; who = w[i].get('session', ''); p = (panes or {}).get(who); wait = f'card {" ".join(mine)}'
        named = [x for x in has[w[i].get('session')] if re.search(rf'\b{x}\b', f"{p.get('needs') or ''} {p.get('about') or ''}")] if p else []
        if p and p.get('state') == 'working' and (i in named or has[who] == [i]): return f'at work, {who}' + (f', {wait}' if mine else '')
        if mine: return f'waits for you, {wait}'
        if (after := w[i].get('after')) in all: return f'after {after}'
        if not w[i].get('yes'): return 'needs a card'
        if who and panes is None: return 'unknown, ph does not answer'
        if p and p.get('state') == 'working' and not named: return f'unknown, {who} has {len(has[who])} pieces and names none in ph about'
        return f'ready, {who} ' + ('is at another piece' if p and p.get('state') == 'working' else 'rests' if p else 'was closed') if who else 'ready'
    return {i: one(i) for i in all}
def show(ids, all, only=None):
    if not ids: return print('No work yet. Tell the phantom what you want, and it gets a place here.')
    rows = [(n, i) for n, i in enumerate(ids, 1) if (n <= 30 if only is None else only == 'all' or all[i].parent.name == only)]; is_ = standing(all)
    for n, i in rows: print(f'{n:3} {i} {one_line(head(all[i]).get("title", "no title"))} #{all[i].parent.name} · {is_[i]}')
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
        its = sorted(p for p in d.rglob('*') if not p.is_dir()); far = [p.name for p in its if p.is_symlink() or not (b := git('rev-parse', '-q', '--verify', f'FETCH_HEAD:./{p.relative_to(WORK)}').stdout.strip()) or b != git('hash-object', '--no-filters', str(p)).stdout.strip()]
        if far: warn(f'{d.name} stays: GitHub does not have {len(far)} of its {len(its)} files as they are here, first {far[0]}'); continue
        y, w, _ = datetime.date.fromisoformat(d.name).isocalendar(); week = DONE / f'{y}-w{w:02}.md'; had = week.read_text() if week.exists() else f'# Ended in week {w} of {y}\n\n'
        for p in its:
            h = head(p); line = f'- {p.stem} {one_line(h.get("title", ""))} #{h.get("workstream", "")} · {d.name} · yes: {one_line(h.get("yes", ""))[:120]} ({h.get("source", "")}) · {h.get("proof", "")}\n'
            if re.fullmatch(ID, p.stem) and f'- {p.stem} ' not in had: had += line
        store.put(week, had); [p.unlink() for p in its]; [x.rmdir() for x in sorted((x for x in d.rglob('*') if x.is_dir()), reverse=True)]; d.rmdir(); print(f'{d.name}: {len(its)} files went, and their lines stand in {week.name}')

if __name__ == '__main__':
    cmd, v = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else (None, [])
    if cmd in ('help', '--help', '-h'): print(__doc__); sys.exit()
    WORK.mkdir(parents=True, exist_ok=True); lock = open(WORK / '.lock', 'w'); fcntl.flock(lock, fcntl.LOCK_EX); all = files(); ids = order(all)
    if cmd in ('add', 'move', 'end', 'clean') and os.environ.get('PH_PANE', 'phantom') != 'phantom': refuse('only the phantom changes the order. ph tell phantom "TEXT" reaches it')
    if cmd == 'add':
        p = argparse.ArgumentParser(prog='ph work add'); p.error = refuse; p.add_argument('title'); p.add_argument('tag'); p.add_argument('--at', default=len(ids) + 1); a = p.parse_args(v); tag = a.tag.removeprefix('#'); n = at(ids, a.at)
        tags = sorted(d.name for d in WORK.iterdir() if d.is_dir() and d != DONE and not d.name.startswith('.'))
        if tag not in tags: refuse(f'there is no workstream {tag}. There are: {", ".join(tags) or "none"}. A new one is a folder in {WORK}, made by hand')
        if not (title := one_line(a.title)): refuse('a piece needs a title')
        id = store.a_new_one(store.taken() | {*all} | ended()) or refuse('no ID is left'); f = WORK / tag / f'{id}.md'; store.put(f, f'id: {id}\ntitle: {title}\n\n## Checks\n\n'); all[id] = f; ids.insert(n, id); write(ids, all); print(f'{told(ids, id)}. Its file: {f}')
    elif cmd == 'move':
        if len(v) != 2 or v[0] not in all: refuse('move takes the ID of an open piece and its PLACE')
        n = at(ids, v[1]); ids.remove(v[0]); ids.insert(n, v[0]); write(ids, all); print(told(ids, v[0]))
    elif cmd == 'end': end(ids, all, *v) if len(v) == 3 else refuse('end takes the ID, its PROOF and WHO has looked at it')
    elif cmd == 'clean': clean()
    elif cmd in all: print(f'{told(ids, cmd)}. {all[cmd]}\n\n{all[cmd].read_text().rstrip()}')
    elif cmd is None or cmd == 'all' or (cmd != 'done' and (WORK / cmd).is_dir()): write(ids, all); fcntl.flock(lock, fcntl.LOCK_UN); show(ids, all, cmd)
    else: refuse(f'there is no piece, workstream or command {cmd}. ph work help lists them')
