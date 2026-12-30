#!/usr/bin/env python3
"""The project stands first, and the session small beside it: in the question of a session, in a session that waits, and in a piece of work.
project.py FILE writes pictures beside FILE."""
import json, os, shutil, subprocess, sys, time
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
D = hand.TMP / 'project'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; d = P / 'phantom/board'; d.mkdir(parents=True); now = int(time.time()); stamp = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now))
panes = [{'pane': p, 'state': 'working'} for p in ('phone', 'radio', 'oven', 'till')]; (P / 'log.jsonl').write_text(''.join(json.dumps({**p, 'kind': '', 't': int((now - 600) * 1000)}) + '\n' for p in panes)); (P / 'mandate-ledger.md').write_text(f'- {stamp} UTC: the host user answered: Yes: go on\n')
waits = [{'n': 1, 'group': 'holds', 'kind': 'needs', 'pane': 'radio', 'state': 'idle', 'who': 'radio', 'message': 'Which song is first?', 'waiting_since': now - 60}]
ph = D / 'ph-stand-in'; ph.write_text(f"#!/bin/sh\n[ \"$1\" = ls ] && echo '{json.dumps(panes)}' && exit\n[ \"$1\" = waiting ] && echo '{json.dumps(waits)}' && exit\nexit 0\n"); ph.chmod(0o755)
def work(*a):
    r = subprocess.run([sys.executable, str(hand.ROOT / 'work.py'), *a], capture_output=True, text=True, env={**{k: v for k, v in os.environ.items() if not k.startswith('PH_')}, 'PH_DIR': str(P), 'PH_BIN': str(ph), 'PH_PANE': 'phantom'}); assert not r.returncode, r.stderr; return r.stdout.split()[0]
def piece(title, project, pane): i = work('add', '--title', title, '--project', project, '--yes', 'go on', '--source', f'ledger {stamp}', '--ends', 'it is there', '--guess', '30', '--steps', 'V'); work('give', i, pane); return i
A = piece('Paint the red boat', 'harbour', 'phone'); B = piece('Harbour: count the ships', 'harbour', 'radio')
q = lambda code, pane, folder, text='Trust this folder?', **k: {'code': code, 'pane': pane, 'name': pane, 'kind': 'dialog', 'agent': 'claude', 'about': 'It sorts the shelves', 'folder': folder, 'asks': text, 'yes': 'Enter', 'no': 'Escape', 'since': now - 100, 'text': text, **k}
same = lambda code, pane, folder: q(code, pane, folder, f'This session is {code} old.\n\n1. From a summary (recommended)\n2. All of it', yes='', no='', same='resume', options=[{'n': 1, 'words': 'From a summary (recommended)', 'marked': True, 'recommended': True, 'lasting': False}, {'n': 2, 'words': 'All of it', 'marked': False, 'recommended': False, 'lasting': False}])
f = D / 'asks.json'; put = lambda *all: (f.with_suffix('.new').write_text(json.dumps(all)), f.with_suffix('.new').replace(f)); put(q('a1', 'phone', '/x/shop'), q('b2', 'oven', '/x/bakery/.github/worktrees/bread'))
s = hand.pathlib.Path(f'/tmp/floor-project-{os.getpid()}.s'); srv = hand.Ph(s); X = {'PH_NOTES': str(D / 'sent.txt'), 'PH_BIN': str(ph), 'PH_ASKS': str(f), 'PH_SOCK': str(s)}; h = hand.Hand(d, 65, 47, **X); shows = lambda: (d / '.shown.txt').read_text(); sees = lambda *w: hand.until(h, lambda: all(x in shows() for x in w), 30)
try:
    ok('a question begins with the project of the piece that its session is at', sees('asks: harbour: '), shows()); ok('without a piece with that of its folder, also in a worktree', sees('asks: bakery: ') and 'bread: ' not in shows(), shows())
    ok('a session that waits begins with its project too', sees('harbour: Which song is first?'), shows())
    if len(sys.argv) > 1: h.settle(500); h.shot(sys.argv[1] + '-list.png')
    h.to('ask'); h.does('\r', 700); ok('and its page says which session it is', hand.until(h, lambda: any(n in g.read_text() for g in (d / '.pages').glob('ask*.md') for n in ('phone', 'oven'))), h.state()); h.does('\x7f', 500)
    put(same('c3', 'oven', '/x/bakery'), same('d4', 'till', '/x/bakery')); ok('two sessions of one project: it stands first', sees('bakery, 2 sessions: go on from a summary?'), shows())
    put(same('e5', 'oven', '/x/bakery'), same('f6', 'till', '/x/shop')); ok('of two projects: none does', sees(': 2 sessions: go on from a summary?') and 'bakery, 2' not in shows(), shows())
    h.does('w', 700); ok('a piece of work begins with its project, and names its session', sees('harbour: Paint the red boat (phone)'), shows()); ok('and says it once', sees(' Harbour: count the ships (radio)') and 'harbour: Harbour' not in shows(), shows())
    whole = (P / 'phantom/work' / f'{A}.md').read_bytes(); (P / 'phantom/work' / f'{A}.md').write_bytes(whole.replace(b'steps: V\n', b'')); ok('a piece whose page cannot be read says so, under unknown, and the others stay', hand.until(h, lambda: f'{A} Its page cannot be read' in shows() and 'does not say its steps' in shows(), 30) and 'Harbour: count the ships (radio)' in shows(), shows())
    h.does('f', 700); ok('and the cards are all there', sees(': 2 sessions: go on from a summary?') and sees('Which song is first?'), shows()); h.does('w', 700); (P / 'phantom/work' / f'{A}.md').write_bytes(whole); ok('put right by hand, it is back', hand.until(h, lambda: 'harbour: Paint the red boat (phone)' in shows(), 30), shows())
    if len(sys.argv) > 1:
        h.settle(500); h.shot(sys.argv[1] + '-work.png'); w = hand.Hand(d, 169, 51, **X); w.settle(4000); w.does('w', 900); w.shot(sys.argv[1] + '-wide.png'); w.kill()
finally: h.kill(); s.unlink(missing_ok=True)
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
