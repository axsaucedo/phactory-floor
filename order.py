#!/usr/bin/env python3
"""The one order of all work, in a plain file: the higher a line stands, the earlier it goes. It will be `ph work` once it is agreed on.

  order.py [#TAG]               the list, or one workstream of it, each piece with its place
  order.py add "WHAT" --tag TAG --place N | --before ID | --after ID [--yes "WHERE THE YES IS"] [--you | --later]
                                a new piece. You hear its ID, its place and what it pushes back. With --yes it can begin
  order.py start ID SESSION [--why "REASON"]
                                that session is at it now. Refused while a higher piece could begin or too many are at work, unless you say why
  order.py end ID "PROOF"       it leaves the list, and stands with its proof in the file of what has ended. A no is an end too: "no: THE REASON"
  order.py mac [QUEUE.json]     the runs that wait for the machine, in the order of their pieces: the first line goes next. Without a file they are
                                read from stdin, a line for each: SESSION, a blank, and what it is
  order.py ids                  a piece that has no ID of its own gets one

The file is $PH_ORDER, or priorities.md in the phantom's folder. A line is "- STATE #TAG ID WHAT. SESSION", and all other lines stay as they are. Someone
may change it in an editor too: it is read anew each time."""
import argparse, fcntl, json, os, pathlib, re, subprocess, sys, time
PHANTOM = pathlib.Path(os.environ.get('PH_DIR') or pathlib.Path.home() / '.ph') / 'phantom'; os.environ.setdefault('BOARD_DIR', str(PHANTOM / 'board'))
import store   # one pool of IDs for cards and pieces
FILE = pathlib.Path(os.environ.get('PH_ORDER') or PHANTOM / 'priorities.md').resolve(); DONE = FILE.with_name(FILE.stem + '-done.md')
STATES = ('now', 'next', 'you', 'later'); AT_WORK = int(os.environ.get('PH_AT_WORK') or 10); LEVELS = (30, 30)
PIECE = re.compile(rf'- ({"|".join(STATES)}) #([a-z0-9-]+) (?:(?=[a-z]*[0-9])([{store.SIGNS}]{{3}}) )?(\S.*)')
EMPTY = '# The order of all work\n\nThe higher a line stands, the earlier it goes.\n\n## The order\n\n'

def refuse(why): sys.exit(f'order: refused, {why}')
def one_line(s): return ' '.join(s.split())
class Piece:
    def __init__(self, state, tag, id, what): self.state, self.tag, self.id, self.what = state, tag, id, what
    def __str__(self): return f'- {self.state} #{self.tag} ' + (f'{self.id} ' if self.id else '') + self.what
    def sessions(self):
        """The names at the end, behind the last full stop: "Tests in seconds. fast-tests, turns"."""
        m = re.search(r'\. ([a-z][a-z0-9-]*(?:, [a-z][a-z0-9-]*)*)$', self.what); return m[1].split(', ') if m else []
    def ids(self): return {self.id} - {None} | {i for g in re.findall(r'\(([^)]*)\)', self.what) for i in g.split(', ') if re.fullmatch(r'[a-z0-9]{3}', i)}
def read():
    """All lines of the file, with a Piece in place of each line that is one. A line that looks like a piece and is none would lose its place in silence."""
    out = []
    for n, l in enumerate((FILE.read_text() if FILE.exists() else EMPTY).split('\n'), 1):
        m = PIECE.fullmatch(l)
        if not m and re.match(r'- \S+ #', l): refuse(f'line {n} of {FILE} is no piece: {l[:60]}. It is "- STATE #TAG ID WHAT", and a state is {", ".join(STATES)}')
        out.append(Piece(*m.groups()) if m else l)
    return out
def pieces(lines): return [l for l in lines if isinstance(l, Piece)]
def write(lines, order):
    """The pieces in this order, between the lines that are none. With three headings that have pieces the first two hold 30 each: what is pushed over the edge
    goes on under the next one."""
    heads = [i for i, l in enumerate(lines) if isinstance(l, str) and l.startswith('## ')]; parts = [lines[:heads[0]]] + [lines[a:b] for a, b in zip(heads, [*heads[1:], len(lines)])] if heads else [lines]
    full = [p for p in parts if pieces(p)] or parts[-1:]; sizes = [*LEVELS, None] if len(full) == 3 else [len(pieces(p)) for p in full[:-1]] + [None]; left = list(order)
    for p, n in zip(full, sizes):
        at = next((i for i, l in enumerate(p) if isinstance(l, Piece)), len(p) - 1 if p and p[-1] == '' else len(p)); mine, left = (left, []) if n is None else (left[:n], left[n:])
        p[:] = p[:at] + mine + [l for l in p[at:] if isinstance(l, str)]
    store.put(FILE, '\n'.join(str(l) for p in parts for l in p))
def find(order, id): return next((p for p in order if p.id == id), None) or refuse(f'no piece has the ID {id}')
def told(order, p): return f'{p.id or "---"} is at place {order.index(p) + 1} of {len(order)}'
def ids(order):
    """The first ID that a line names in brackets is its own, unless a line above has it already."""
    pool = store.taken() | {i for p in order for i in p.ids()} | set(re.findall(r'^- \S+ \S+ #\S+ (\S{3}) ', DONE.read_text() if DONE.exists() else '', re.M)); has = {p.id for p in order}; new = []
    for p in order:
        if p.id: continue
        p.id = next((i for g in re.findall(r'\(([^)]*)\)', p.what) for i in g.split(', ') if re.fullmatch(rf'(?=[a-z]*[0-9])[{store.SIGNS}]{{3}}', i) and i not in has), None) or store.a_new_one(pool) or refuse('no ID is left')
        has.add(p.id); new.append(p)
    return new

def add(lines, order, v):
    p = argparse.ArgumentParser(prog='order.py add'); p.error = refuse; p.add_argument('what'); p.add_argument('--tag', required=True); p.add_argument('--yes', default=''); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--place', type=int); g.add_argument('--before'); g.add_argument('--after'); s = p.add_mutually_exclusive_group(); s.add_argument('--you', action='store_true'); s.add_argument('--later', action='store_true'); a = p.parse_args(v)
    if not (what := one_line(a.what)): refuse('a piece needs its words')
    if not re.fullmatch(r'[a-z0-9-]+', tag := a.tag.removeprefix('#')): refuse('a tag is small letters, digits and -')
    if a.place is not None and a.place < 1: refuse('a place is 1 or more')
    at = min(a.place - 1, len(order)) if a.place else order.index(find(order, a.before or a.after)) + bool(a.after)
    new = Piece('later' if a.later else 'you' if a.you or not a.yes else 'next', tag, None, what + (f'{"" if what[-1] in ".?!" else "."} Yes: {one_line(a.yes)}.' if a.yes else '')); order.insert(at, new); ids(order)
    write(lines, order); back = order[at + 1:]
    print(told(order, new) + (f'. It pushes back {len(back)}, first: ' + '; '.join(f'{at + 2 + i} {p.id} {p.what[:50]}' for i, p in enumerate(back[:3])) if back else ', the last one'))
def start(lines, order, v):
    p = argparse.ArgumentParser(prog='order.py start'); p.error = refuse; p.add_argument('id'); p.add_argument('session'); p.add_argument('--why', default=''); a = p.parse_args(v); it = find(order, a.id)
    if not re.fullmatch(r'[a-z][a-z0-9-]*', a.session): refuse('a session is named by its pane')
    higher = [p for p in order[:order.index(it)] if p.state == 'next']; busy = sum(p.state == 'now' for p in order if p is not it); why = one_line(a.why)
    if not why and it.state != 'now':
        if higher: refuse(f'{len(higher)} above it can begin, first {order.index(higher[0]) + 1} {higher[0].id} {higher[0].what[:60]}. Start that one, or say --why')
        if busy >= AT_WORK: refuse(f'{busy} are at work, and {AT_WORK} is the most. End one, or say --why')
    old = it.sessions(); it.what = it.what[:-len(', '.join(old))].rstrip() if old else it.what; it.what = re.sub(r' Ahead: [^.]*\.$', '', it.what)
    if why: it.what += f'{"" if it.what[-1] in ".?!" else "."} Ahead: {why.replace(".", ",").rstrip(",")}.'
    it.what += f'{"" if it.what[-1] in ".?!" else "."} {a.session}'; it.state = 'now'; write(lines, order); print(f'{told(order, it)}, at work in {a.session}')
def end(lines, order, v):
    if len(v) != 2 or not v[1].strip(): refuse('end takes the ID and its PROOF, or "no: THE REASON"')
    it = find(order, v[0]); had = DONE.read_text() if DONE.exists() else '# What has ended, the newest last\n\n'
    # First there, then away from here: a stop between the two leaves it in both, and never in none.
    store.put(DONE, had + time.strftime('- %Y-%m-%d %H:%M ', time.gmtime()) + f'#{it.tag} {it.id} {it.what} Ended: {one_line(v[1])}\n'); order.remove(it); write(lines, order)
    print(f'{it.id} has ended. ' + (f'Next: {order.index(n) + 1} {n.id} {n.what[:60]}' if (n := next((p for p in order if p.state == 'next'), None)) else 'Nothing else can begin'))
def mac(order, v):
    """A run goes by the piece it names, else by that of its session or of the one that started it. A session with several pieces that names none goes by its
    lowest one, so that it gets ahead of nobody by saying nothing. Among the same piece the older run goes first."""
    text = pathlib.Path(v[0]).read_text() if v else sys.stdin.read()
    try: runs = [(r[0], r[2] if len(r) > 2 else '') for r in json.loads(text)] if v else [(l.split(None, 1) + [''])[:2] for l in text.splitlines() if l.strip()]
    except (ValueError, IndexError, TypeError): refuse(f'{v[0]} is no list of runs')
    try: parent = {p['pane']: p.get('parent') for p in json.loads(subprocess.run([os.environ.get('PH_BIN', 'ph'), 'ls', '--json'], capture_output=True, text=True, timeout=20).stdout)}
    except (OSError, ValueError, subprocess.TimeoutExpired): parent = {}; print('order: ph does not answer, so a run of a worker is found only by its own name', file=sys.stderr)
    def of(who, what):
        if named := [p for p in order if any(re.search(rf'\b{i}\b', what) for i in p.ids() if re.search(r'\d', i))]: return named[0], ''
        seen = set()
        while who and who not in seen:
            if its := [p for p in order if who in p.sessions()]: return its[-1], f'{who} has {len(its)} pieces, and the run names none' if len(its) > 1 else ''
            seen.add(who); who = parent.get(who)
        return None, 'no piece'
    rows = sorted(((order.index(p) + 1 if p else len(order) + 1, n, who, what, p, note) for n, (who, what) in enumerate(runs) for p, note in [of(who, what)]), key=lambda r: r[:2])
    for place, _, who, what, p, note in rows: print(f'{place if p else "-":>3} {p.id or "---" if p else "---"} {who:16} {one_line(what)[:90]}' + (f'   ({note})' if note else ''))

if __name__ == '__main__':
    cmd, v = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ('ls', [])
    if cmd in ('help', '--help', '-h'): print(__doc__); sys.exit()
    if cmd in ('add', 'start', 'end', 'ids'):
        if (me := os.environ.get('PH_PANE')) and me != 'phantom': refuse('only the phantom changes the order. ph tell phantom "TEXT" reaches it')
        FILE.parent.mkdir(parents=True, exist_ok=True); lock = open(FILE.with_name('.' + FILE.name + '.lock'), 'w'); fcntl.flock(lock, fcntl.LOCK_EX)
    lines = read(); order = pieces(lines)
    if cmd == 'add': add(lines, order, v)
    elif cmd == 'start': start(lines, order, v)
    elif cmd == 'end': end(lines, order, v)
    elif cmd == 'ids': new = ids(order); write(lines, order); print(f'{len(new)} of {len(order)} pieces got an ID')
    elif cmd == 'mac': mac(order, v)
    elif cmd == 'ls' or cmd.startswith('#'):
        if not order: print('No work yet. Tell the phantom what you want, and it gets a place here.')
        for n, p in enumerate(order, 1):
            if cmd == 'ls' or cmd == '#' + p.tag: print(f'{n:3} {p.state:5} {p.id or "---"} #{p.tag} {p.what}')
    else: refuse(f'there is no {cmd}. order.py help lists all')
