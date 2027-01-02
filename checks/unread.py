#!/usr/bin/env python3
"""One page of the work, or one answer on a card, that cannot be read stops nothing: an odd byte, a number that is none, no steps, or a file that nobody may open. The other pieces go
on, no program touches the page, its ID stays taken, and what hangs on it waits. All of it is made up, with a stand-in for ph and no floor."""
import atexit, json, os, pathlib, re, shutil, subprocess, sys
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'unread'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; W, B = P / 'phantom/work', P / 'phantom/board'; B.mkdir(parents=True); W.mkdir(); told, ls = D / 'told', D / 'ls.json'
ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\n[ "$1" = ls ] && exec cat {ls}\nprintf "%s|" "$@" >> {told}; echo >> {told}\n'); ph.chmod(0o755)
T0 = 1798440000; (P / 'phantom/log.md').write_text('- 2026-12-28 06:00 UTC, the host user said: yes, open the shop\n- 2026-12-28 06:01 UTC, the host user said: yes, open the bar\n')
X = {**{k: v for k, v in os.environ.items() if not k.startswith('PH_')}, 'PH_DIR': str(P), 'PH_BIN': str(ph), 'WORK_NOW': str(T0)}
def work(*a, by='phantom'): return subprocess.run([sys.executable, str(hand.ROOT / 'work.py'), *a], capture_output=True, text=True, env={**X, 'PH_PANE': by})
def store(*a, inp='', **more): return subprocess.run([sys.executable, str(hand.ROOT / 'store.py'), *a], input=inp, capture_output=True, text=True, env={**X, 'BOARD_DIR': str(B), **more})
def piece(id, n, **head):
    f = {'id': id, 'title': f'The {id}', 'project': 'shop', 'steps': 'V', 'ends': 'it is open', 'yes': 'yes, open the shop', 'yes at': '2026-12-28 06:00', 'source': 'log 28 06:00', 'order': str(n), **{k.replace('_', ' '): v for k, v in head.items()}}
    (W / f'{id}.md').write_text('\n'.join(f'{k}: {v}' for k, v in f.items() if v) + '\n\n## Pieces, each with its check\n\n\n\n## Reports\n\n')
SOCK = pathlib.Path(f'/tmp/floor-unread-{os.getpid()}.s'); PHS = hand.Ph(SOCK); X['PH_SOCK'] = str(SOCK); atexit.register(SOCK.unlink, missing_ok=True)
def card(short, yes='yes', **more):
    (B / f'c-{short}.json').write_text(json.dumps({'id': f'c-{short}', 'short': short, 'title': f'Is card {short} right?', 'project': 'shop', 'yes': 'It is open.', 'state': 'progress', 'asked': T0 - 6000, 'holds': False, 'parts': [], **more})); (B / f'c-{short}.answer.json').write_text(json.dumps({'yes': yes and {'is': yes, 'sent': T0 - 3000}, 'whole': [], 'comments': []})); hand.typed(PHS, B, f'c-{short}')
def begin():
    """Three whole pieces, one that waits for the bad one, and the bad one, b2d, still whole."""
    [f.chmod(0o644) or f.unlink() for f in W.glob('*') if f.is_file()]; [f.unlink() for f in B.glob('*') if f.is_file()]; told.write_text(''); ls.write_text(json.dumps([{'pane': 'shop', 'state': 'working', 'about': 'b2d: it opens the bar'}, {'pane': 'cart', 'state': 'idle'}]))
    for n, id in enumerate(('a2a', 'c2c', 'd2d'), 1): piece(id, n, **({'session': 'shop', 'started': '2026-12-28 06:00'} if id == 'd2d' else {}))
    piece('e2e', 4, after='b2d'); piece('b2d', 9, session='shop', started='2026-12-28 06:00', source='log 28 06:01', yes='yes, open the bar')
last = lambda r: (r.stdout + r.stderr).strip().split('\n')[-1][:200]
broken_by = {
    'an odd byte': (lambda b: b.replace(b'The b2d', b'The \xffb2d'), 'is no letter'),
    'an order that is no number': (lambda b: b.replace(b'order: 9', b'order: nine'), '"nine" is no number'),
    'a start that is no time': (lambda b: b.replace(b'started: 2026-12-28 06:00', b'started: this morning'), '"this morning" is no time'),
    'no steps': (lambda b: b.replace(b'steps: V\n', b''), 'does not say its steps'),
    'nothing in it': (lambda b: b'', 'does not say its steps'),
    'a file that nobody may open': (None, 'denied'),
}
F = W / 'b2d.md'
for name, (change, why) in broken_by.items():
    begin(); rows = {r['id']: r for r in json.loads(work('ls', '--json').stdout)}; F.chmod(0) if change is None else F.write_bytes(change(F.read_bytes())); now = None if change is None else F.read_bytes(); was = F.stat()
    # ---- the rest goes on
    r = work('ls', '--json'); got = {x['id']: x for x in json.loads(r.stdout)} if not r.returncode else {}; ok(f'{name}: all other pieces are listed as before', bool(got) and all(got[i] == rows[i] for i in rows if i != 'b2d'), last(r) if not got else [(got[i], rows[i]) for i in rows if i != 'b2d' and got[i] != rows[i]])
    r = work(); ok(f'{name}: ph work says in one line which is missing', [l for l in r.stdout.split('\n') if 'b2d' in l and 'missing' in l] == r.stdout.split('\n')[:1] and 'The c2c' in r.stdout, last(r))
    r = work('check'); lines = [l for l in r.stdout.split('\n') if l.startswith('b2d: ')]; ok(f'{name}: check names it and says why', r.returncode == 1 and len(lines) == 1 and why in lines[0], last(r))
    r = work('add', '--title', 'The bell', '--project', 'shop', '--yes', 'open the shop', '--source', 'log 28 06:00', '--ends', 'it rings', '--steps', 'V'); ok(f'{name}: a piece can be added', r.returncode == 0, last(r))
    # ---- a command on it
    for a in (['b2d'], ['give', 'b2d', 'cart'], ['b2d', 'going', 'it opens'], ['end', 'b2d', f'file {ph}', 'phantom'], ['first', 'b2d'], ['drop', 'b2d', 'log 28 06:00']): r = work(*a); ok(f'{name}: refused with a sentence: ph work {" ".join(a[:2])}', r.returncode == 1 and r.stderr.startswith('work: refused, the page of b2d cannot be read') and why in r.stderr and r.stderr.count('\n') == 1, last(r))
    # ---- what hangs on it
    ok(f'{name}: what comes after it is not ready', got and got['e2e']['is'] == 'next' and not got['e2e']['ready'] and got['c2c']['ready'], got.get('e2e'))
    card('k3k', work='b2d a2a'); r = work('card', 'k3k'); ok(f'{name}: a yes on a card for it and another reaches the other, and what is said names the one that it did not reach', r.returncode == 0 and 'the page of b2d cannot be read' in r.stdout and 'a2a has the answer' in r.stdout and 'It is open. (card k3k)' in (W / 'a2a.md').read_text(), last(r))
    card('m3m', gives='cart', ends='it is lit', title='Light the lamp now?'); r = work('card', 'm3m'); ok(f'{name}: a yes on another card makes its piece and gives it', r.returncode == 0 and 'is made' in r.stdout and 'is with cart' in r.stdout, last(r))
    r = work('end', 'a2a', f'file {ph}', 'phantom') if not work('give', 'a2a', 'cart').returncode else work('a2a'); ok(f'{name}: a piece that is ended leaves a card alone that the bad one needs too', r.returncode == 0 and json.loads((B / 'c-k3k.json').read_text())['state'] == 'progress' and 'card k3k stays' in r.stdout, last(r))
    # ---- nobody touches it
    is_ = F.stat(); ok(f'{name}: no program has touched the page', (is_.st_ino, is_.st_mtime_ns, is_.st_mode) == (was.st_ino, was.st_mtime_ns, was.st_mode) and (now is None or F.read_bytes() == now) and not F.with_suffix('.new').exists())
    # ---- the floor, for a page whose letters can be read. The others are store.py's own to pass over
    if name in ('an odd byte', 'a file that nobody may open'): continue
    (B / '.work').write_text(work('ls', '--json').stdout); r = store('cards'); shown = {e['id']: e for e in json.loads(r.stdout)} if not r.returncode else {}; ok(f'{name}: the floor has its cards, the other pieces, and a row that says so', {'c-k3k', 'work-c2c', 'work-b2d'} <= {*shown} and 'cannot be read' in shown['work-b2d']['title'] and why in shown['work-b2d']['work']['by'] and shown['work-b2d']['work']['is'] == 'unknown', last(r))
    (B / '.work').write_text(json.dumps(list(rows.values()))); r = store('cards'); ok(f'{name}: also while its list is from before', r.returncode == 0 and 'c-k3k' in r.stdout, last(r))
F.chmod(0o644)
# ---- an answer that cannot be read is not one that is not there
for name, data in {'an odd byte': lambda b: b.replace(b'lamp', b'l\xffmp'), 'a file that was cut off': lambda b: b[:40], 'no answer at all in it': lambda b: b'[]'}.items():
    def put(short, **more): card(short, **more); f = B / f'c-{short}.answer.json'; a = json.loads(f.read_text()); f.write_text(json.dumps({**a, 'whole': [{'text': 'the lamp too', 'at': 1, 'sent': None}]})); f.write_bytes(data(f.read_bytes())); return f, f.read_bytes()
    begin(); f, was = put('k3k', work='a2a'); r = work('drop', 'a2a', 'log 28 06:00'); ok(f'{name}: a card stays when its piece ends, and it says why', r.returncode == 0 and json.loads((B / 'c-k3k.json').read_text())['state'] == 'progress' and 'card k3k stays: its answer cannot be read' in r.stdout, last(r)); ok(f'{name}: the answer is as it was', f.read_bytes() == was)
    begin(); put('m3m', gives='cart', ends='it is lit'); have = {*W.glob('*.md')}; r = work('card', 'm3m'); ok(f'{name}: a yes there makes no piece, and the line for the phantom names the card', r.returncode == 1 and 'card m3m cannot be read' in r.stderr and r.stderr.count('\n') == 1 and {*W.glob('*.md')} == have, last(r))
    begin(); piece('a2a', 1, steps='R A V'); put('k3k', work='a2a', step='Research'); r = work('ls', '--json'); ok(f'{name}: the step is unknown', r.returncode == 0 and next(x for x in json.loads(r.stdout) if x['id'] == 'a2a')['step'] == 'unknown', last(r)); r = work('ls'); ok(f'{name}: and the list says so', re.search('  a2a  r a v, step unknown  ', r.stdout) and 'c-k3k.answer.json cannot be read' in r.stdout, r.stdout[:500])
    r = work('a2a'); ok(f'{name}: the page of a piece says it at the card', r.returncode == 0 and 'its answer cannot be read' in r.stdout, last(r)); r = work('approved', 'a2a', 'Research', 'yes, open the shop', 'log', '28', '06:00'); ok(f'{name}: a yes to a step can be written down all the same', r.returncode == 0 and r.stdout.strip() == 'a2a: unknown', last(r))
    begin(); piece('a2a', 1, source='card k3k', yes='it is open'); put('k3k'); r = work('check'); ok(f'{name}: check goes on, and names the piece whose yes stands there', r.returncode == 1 and 'a2a: the answer on card k3k cannot be read' in r.stdout and 'c-k3k.answer.json cannot be read' in r.stdout, last(r)); r = work('add', '--title', 'The bell', '--project', 'shop', '--yes', 'it is open', '--source', 'card k3k', '--ends', 'it rings', '--steps', 'V'); ok(f'{name}: it is no source of a yes', r.returncode == 1 and 'the answer on card k3k cannot be read' in r.stderr and r.stderr.count('\n') == 1, last(r))
begin(); card('k3k', work='a2a'); (B / 'c-k3k.answer.json').unlink(); r = work('drop', 'a2a', 'log 28 06:00'); ok('a card without an answer goes with its piece as before', 'card k3k has gone too' in r.stdout, last(r))
for what, a in {'a yes': {'yes': {'is': 'yes', 'at': 1, 'sent': None}}, 'a no': {'yes': {'is': 'no', 'at': 1, 'sent': None}}, 'a pick on one of several things': {'yes': None, 'each': [{'is': 'yes', 'sent': 2}, {'is': 'no', 'sent': None}]}}.items():
    begin(); card('k3k', work='a2a', asks=['One', 'Two']); (B / 'c-k3k.answer.json').write_text(json.dumps({'comments': [], 'whole': [], **a})); r = work('drop', 'a2a', 'log 28 06:00'); ok(f'a card stays also with {what} that is not sent', json.loads((B / 'c-k3k.json').read_text())['state'] == 'progress' and 'card k3k stays' in r.stdout, last(r))
# ---- a card that is no card, and an odd byte where the yeses stand
begin(); (B / 'c-list.json').write_text('[]'); r = work('ls'); ok('a file that holds no card is named, and stops nothing', r.returncode == 0 and 'c-list.json cannot be read' in r.stdout, last(r))
LOG = P / 'phantom/log.md'; whole = LOG.read_bytes()
for f, what in ((LOG, 'the log'), (P / 'mandate-ledger.md', 'the ledger'), (W / 'skipped.txt', 'the list of what needs no piece')):
    begin(); had = f.read_bytes() if f.exists() else b''; f.write_bytes(had + b'- 2026-12-28 07:00:00 UTC, \xff\n'); r = work('check'); r2 = work('add', '--title', 'The bell', '--project', 'shop', '--yes', 'open the shop', '--source', 'log 28 06:00', '--ends', 'it rings', '--steps', 'V'); ok(f'an odd byte in {what} stops neither check nor add', 'Traceback' not in r.stderr and r2.returncode == 0, (last(r), last(r2))); f.write_bytes(had) if had else f.unlink()
(P / 'notes').mkdir(); (P / 'notes/p.txt').write_bytes(b'x.md:1: yes, open the \xff shop\nx.md:2: open the shop\n'); r = work('add', '--title', 'The gate', '--project', 'shop', '--yes', 'open the shop', '--source', 'note p.txt:1', '--ends', 'it shuts', '--steps', 'V'); ok('nor one in a note', r.returncode == 0, last(r)); (D / 'many').write_bytes(b'add \xff'); r = work('import', str(D / 'many')); ok('a list to import with one is refused with a sentence', r.returncode == 1 and r.stderr.startswith('work: refused') and r.stderr.count('\n') == 1, last(r))
begin(); LOG.chmod(0); r = work('check'); LOG.chmod(0o644); ok('a log that nobody may open is said in a sentence', r.returncode == 1 and r.stderr.startswith('work: refused') and 'log.md' in r.stderr and r.stderr.count('\n') == 1, last(r))
# ---- its ID stays taken: with all but two of the others gone from the pool, the new one is never b2d
begin(); F.write_bytes(b'\xff'); few = "import random, sys; sys.argv = ['work.py']; sys.path.insert(0, sys.argv.pop() and %r)\nimport %s as m\nm.random = type('R', (), {'choices': staticmethod(lambda s, k: 'b2d'), 'choice': staticmethod(lambda s, n=iter('b2d' + 'b2d' + 'f2f' + 'f2f'): next(n) if isinstance(s, str) else ('b2d' if 'b2d' in s else 'free'))})\n%s"
r = subprocess.run([sys.executable, '-c', few % (str(hand.ROOT), 'work', 'print(m.new_id())')], capture_output=True, text=True, env=X); ok('a new piece never gets its ID', r.stdout.strip() == 'f2f', (r.stdout, r.stderr[-200:]))
(B / 'new.json').write_text(json.dumps({'id': 'new', 'title': 'A new one', 'state': 'open', 'holds': False})); r = subprocess.run([sys.executable, '-c', few % (str(hand.ROOT), 'store', "m.shorts(); print(m.json.loads((m.DIR / 'new.json').read_text())['short'])")], capture_output=True, text=True, env={**X, 'BOARD_DIR': str(B)}); ok('nor does a new card', r.stdout.strip() == 'free', (r.stdout, r.stderr[-200:]))
# ---- a yes that it holds is not called one without a piece
for name in ('Phantom', 'Phactory'):   # the second one stands in all that was written down before 2027-01-02
    begin(); (P / 'mandate-ledger.md').write_text(f'- 2026-12-28 09:00:05 UTC: the host user answered on the {name} Floor, by keys from a terminal window: "On the {name} Floor, p4p \\"A bar?\\" (shop, entry bar), the owner says:\\n    Yes: it opens"\n'); piece('b2d', 9, source='card p4p', yes='it opens'); F.write_bytes(F.read_bytes() + b'\xff'); r = work('check'); ok(f'check does not ask for a second piece for its yes on the {name} Floor', 'ledger 2026' not in r.stdout and 'b2d: its page' in r.stdout, r.stdout + r.stderr[-200:]); (P / 'mandate-ledger.md').unlink()
# ---- a file whose name is no ID
begin(); (W / 'old.md').write_text((W / 'c2c.md').read_text()); r = work('ls', '--json'); ok('a file with a name that is no ID stops nothing, and is no piece', r.returncode == 0 and len(json.loads(r.stdout)) == 5, last(r)); r = work('check'); ok('and check names it', 'old: its page cannot be read: its name is no ID' in r.stdout, last(r))
# ---- a branch without its repository
begin(); piece('b2d', 9, session='cart', started='2026-12-28 06:00', branch='feat/x'); r = work('ls', '--json'); rows = {x['id']: x for x in json.loads(r.stdout)} if not r.returncode else {}; ok('a branch without its repository holds up no other piece', len(rows) == 5, last(r)); r = work('b2d'); ok('and the piece says so', rows.get('b2d', {}).get('is') == 'unknown' and 'names no repository' in rows['b2d']['by'] and r.returncode == 0, (rows.get('b2d'), last(r)))
# ---- a card about several pieces, one of which has no page
begin(); F.unlink(); card('p4p', work='b2d c2c d2d'); r = work('card', 'p4p'); ok('a yes to several pieces goes on where a page is missing: the others have it, and the session is told', r.returncode == 0 and 'the page of b2d cannot be read: No such file' in r.stdout and all('answered:' in (W / f'{i}.md').read_text() for i in ('c2c', 'd2d')) and 'd2d' in told.read_text() and not F.exists(), (last(r), told.read_text()))
# ---- a card that says nothing of itself
begin(); (B / 'c-p4p.json').write_text('{}'); r = work('check'); r2 = work('ls', '--json'); ok('a card without an ID stops nothing, and is named', not r.stderr and 'card c-p4p.json cannot be read' in r.stdout and r2.returncode == 0, (last(r), last(r2)))
# ---- a fault of our own is seen
begin(); r = subprocess.run([sys.executable, '-c', f"import sys; sys.argv = ['work.py']; sys.path.insert(0, {str(hand.ROOT)!r})\nimport work\nclass Bad(dict): __ior__ = None\nwork.re.split = lambda *a: 1 // 0\nwork.all_work()"], capture_output=True, text=True, env=X); ok('a fault of the program itself is no bad page', r.returncode == 1 and 'ZeroDivisionError' in r.stderr, last(r))
# ---- put right by hand, it is there again
begin(); good = F.read_bytes(); F.write_bytes(good + b'\xff'); work('ls'); F.write_bytes(good); ok('put right by hand, it is a piece as before', work('b2d').returncode == 0 and work('ls').stdout.count('  b2d  ') == 1 and 'missing' not in work('ls').stdout)
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
