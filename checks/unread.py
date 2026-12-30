#!/usr/bin/env python3
"""One page of the work that cannot be read stops nothing: an odd byte, a number that is none, no steps, or a file that nobody may open. The other pieces go
on, no program touches the page, its ID stays taken, and what hangs on it waits. All of it is made up, with a stand-in for ph and no floor."""
import json, os, pathlib, re, shutil, subprocess, sys, time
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
def card(short, yes='yes', **more):
    (B / f'c-{short}.json').write_text(json.dumps({'id': f'c-{short}', 'short': short, 'title': f'Is card {short} right?', 'project': 'shop', 'yes': 'It is open.', 'state': 'progress', 'asked': T0 - 6000, 'holds': False, 'parts': [], **more})); (B / f'c-{short}.answer.json').write_text(json.dumps({'yes': yes and {'is': yes, 'sent': T0 - 3000}, 'whole': [], 'comments': []}))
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
# ---- its ID stays taken: with all but two of the others gone from the pool, the new one is never b2d
begin(); F.write_bytes(b'\xff'); few = "import random, sys; sys.argv = ['work.py']; sys.path.insert(0, sys.argv.pop() and %r)\nimport %s as m\nm.random = type('R', (), {'choice': staticmethod(lambda s, n=iter('b2d' + 'b2d' + 'f2f' + 'f2f'): next(n) if isinstance(s, str) else ('b2d' if 'b2d' in s else 'free'))})\n%s"
r = subprocess.run([sys.executable, '-c', few % (str(hand.ROOT), 'work', 'print(m.new_id())')], capture_output=True, text=True, env=X); ok('a new piece never gets its ID', r.stdout.strip() == 'f2f', (r.stdout, r.stderr[-200:]))
(B / 'new.json').write_text(json.dumps({'id': 'new', 'title': 'A new one', 'state': 'open'})); r = subprocess.run([sys.executable, '-c', few % (str(hand.ROOT), 'store', "m.shorts(); print(m.json.loads((m.DIR / 'new.json').read_text())['short'])")], capture_output=True, text=True, env={**X, 'BOARD_DIR': str(B)}); ok('nor does a new card', r.stdout.strip() == 'free', (r.stdout, r.stderr[-200:]))
# ---- a yes that it holds is not called one without a piece
begin(); (P / 'mandate-ledger.md').write_text('- 2026-12-28 09:00:05 UTC: the host user answered on the Phactory Floor, by keys from a terminal window: "On the Phactory Floor, p4p \\"A bar?\\" (shop, entry bar), the owner says:\\n    Yes: it opens"\n'); piece('b2d', 9, source='card p4p', yes='it opens'); F.write_bytes(F.read_bytes() + b'\xff'); r = work('check'); ok('check does not ask for a second piece for its yes', 'ledger 2026' not in r.stdout and 'b2d: its page' in r.stdout, r.stdout + r.stderr[-200:]); (P / 'mandate-ledger.md').unlink()
# ---- a file whose name is no ID
begin(); (W / 'old.md').write_text((W / 'c2c.md').read_text()); r = work('ls', '--json'); ok('a file with a name that is no ID stops nothing, and is no piece', r.returncode == 0 and len(json.loads(r.stdout)) == 5, last(r)); r = work('check'); ok('and check names it', 'old: its page cannot be read: its name is no ID' in r.stdout, last(r))
# ---- a fault of our own is seen
begin(); r = subprocess.run([sys.executable, '-c', f"import sys; sys.argv = ['work.py']; sys.path.insert(0, {str(hand.ROOT)!r})\nimport work\nclass Bad(dict): __ior__ = None\nwork.re.split = lambda *a: 1 // 0\nwork.all_work()"], capture_output=True, text=True, env=X); ok('a fault of the program itself is no bad page', r.returncode == 1 and 'ZeroDivisionError' in r.stderr, last(r))
# ---- put right by hand, it is there again
begin(); good = F.read_bytes(); F.write_bytes(good + b'\xff'); work('ls'); F.write_bytes(good); ok('put right by hand, it is a piece as before', work('b2d').returncode == 0 and work('ls').stdout.count('  b2d  ') == 1 and 'missing' not in work('ls').stdout)
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
