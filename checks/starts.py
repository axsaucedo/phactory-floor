#!/usr/bin/env python3
"""The Floor starts few programs while nothing happens: each start costs the whole Mac. ph is asked over its socket, and the list of the work is made when something has changed.
ph is a stand-in, and the sessions are made up."""
import json, os, pathlib, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
PANES = [{'name': 'docs', 'shown': 'blocked', 'state': 'waiting', 'needs': 'Red or green?', 'msg': 'Red or green?', 'about': 'the sign', 'kind': 'needs', 'yes': 'it is red', 'no': 'it is green', 'session': 's-1', 'exit': '', 'waiting_since': 100},
         {'name': 'shop', 'shown': 'working', 'state': 'busy', 'needs': '', 'msg': 'cuts "wood"', 'about': 'the shelf', 'kind': '', 'yes': '', 'no': '', 'session': 's-2', 'exit': '', 'waiting_since': 0}]
WAITS = [{'pane': 'docs', 'tab': 1, 'group': 'holds', 'who': 'docs', 'state': 'blocked', 'kind': 'needs', 'message': 'Red or green?', 'n': 7, 'waiting_since': 90}, {'pane': '', 'tab': 0, 'group': 'today', 'who': 'the Mac', 'state': 'gone', 'kind': '', 'message': 'A disk is full', 'n': 8, 'waiting_since': 80}]
def of(p): return {{'name': 'pane', 'shown': 'state', 'msg': 'message'}.get(k, k): v for k, v in p.items() if k != 'state'}

def floor(name, looking=True, socket=True, later=False):
    """A Floor with its stand-ins. Both ph and Python write down each start."""
    D = hand.TMP / 'starts' / name; shutil.rmtree(D, ignore_errors=True); d = D / 'phantom/board'; d.mkdir(parents=True); w = D / 'phantom/work'; w.mkdir(); log = D / 'started'; log.write_text('')
    (w / 'a2b.md').write_text('title: The shelf\nproject: shop\nstate: going\nsteps: V\nstep: verification\nyes: do it\nsource: card dm7\nguess: 30\nsession: shop\nstarted: 2026-01-01 10:00\n\n## Pieces, each with its check\n\n\n## Reports\n\n- 2026-01-01 10:00 going: begun\n')
    ls, waiting = D / 'ls.json', D / 'waiting.json'; ls.write_text(json.dumps([of(p) for p in PANES])); waiting.write_text(json.dumps([{**next((of(p) for p in PANES if p['name'] == x['pane']), {}), **x} for x in WAITS]))
    cli = D / 'ph'; cli.write_text(f'#!/bin/sh\necho "ph $1" >> {log}\n[ "$1" = waiting ] && cat {waiting}; [ "$1" = ls ] && cat {ls}; exit 0\n'); cli.chmod(0o755)
    py = D / 'bin/python3'; py.parent.mkdir(); py.write_text(f'#!/bin/sh\necho "$1" >> {log}\nexec {sys.executable} "$@"\n'); py.chmod(0o755); program = D / 'board-program'; shutil.copy(hand.WORK[0], program); later and w.rename(D / 'later')
    s = pathlib.Path(f'/tmp/floor-starts-{os.getpid()}.s'); srv = hand.Ph(s); srv.asked = 0
    def state(): srv.asked += 1; return {'ok': True, 'text': json.dumps({'tabs': [{'name': 'a', 'panes': PANES}], 'unopened': [], 'waiting': WAITS, 'looking': looking})}
    if socket: srv.state = state
    h = hand.Hand(d, 65, 40, pictures=False, PH_NOTES=str(D / 'notes'), PH_BIN=str(cli), PH_SOCK=str(s), PH_DIR=str(D), BOARD_BIN=str(program), BOARD_PYTHON=str(py), PATH=f'{py.parent}:{hand.env(d)["PATH"]}')
    return h, d, w, srv, lambda what: sum(what in l for l in log.read_text().split('\n')), s

def same():
    """The same rows, whichever way ph says it."""
    files = []
    for socket in (True, False):
        h, d, _, srv, n, s = floor('same' + str(socket), socket=socket); f = d / '.waiting'; hand.until(h, f.exists); files.append(json.loads(f.read_text()) if f.exists() else None); h.kill()
        if not socket: old = n('ph waiting')
    s.unlink(missing_ok=True); return [('ph says the same over its socket and by its commands', bool(files[0]) and files[0] == files[1], str(files)), ('a ph that knows no such question is asked by its commands', old > 0, old)]

def still(name, looking):
    h, d, w, srv, n, s = floor(name, looking); hand.until(h, (d / '.work').exists); h.take(16000, until=b'never'); a, asked = n('ph ls'), srv.asked; lists = n('store.py'); h.take(26000, until=b'never')
    more, looks, reads, by = n('ph ls') - a, srv.asked - asked, n('store.py') - lists, n('ph waiting'); page = w / 'a2b.md'; page.write_text(page.read_text().replace('The shelf', 'The long shelf')); t = time.time()
    came = hand.until(h, lambda: 'The long shelf' in (d / '.work').read_text(), 24 if looking else 8); took = time.time() - t; h.kill(); s.unlink(missing_ok=True); at = 'while they look at ph' if looking else 'while nobody looks'
    return [(f'{at}, 26 quiet seconds make the list of the work at most once', a > 0 and more <= 1, (a, more)), (f'{at}, they read the cards at most once', reads <= 1, reads), (f'{at}, no program of ph is started to ask it', looks > 2 and by == 0, (looks, by)),
            (f'{at}, a change of the work is there soon' if looking else f'{at}, a change of the work can wait', came == looking, round(took, 1))]

def fails():
    h, d, _, _, n, s = floor('fails', later=True); D = d.parent.parent; program = D / 'board-program'; hand.until(h, (d / '.waiting').exists); program.chmod(0); (D / 'later').rename(D / 'phantom/work'); h.take(8000, until=b'never'); none = not (d / '.work').exists(); program.chmod(0o755); came = hand.until(h, (d / '.work').exists, 35); h.kill(); s.unlink(missing_ok=True); return [('a list of the work that failed is made again soon, and not after a minute', none and came, (none, came))]

CASES = {'same': same, 'fails': fails, 'looks': lambda: still('looks', True), 'away': lambda: still('away', False)}
def one(name):
    r = subprocess.run([sys.executable, __file__, name], capture_output=True, text=True)
    try: return json.loads(r.stdout)
    except ValueError: return [(name, False, r.stderr[-400:])]
if __name__ == '__main__':
    if len(sys.argv) > 1: print(json.dumps(CASES[sys.argv[1]]()))
    else:
        with ThreadPoolExecutor(4) as pool: all = [x for r in pool.map(one, CASES) for x in r]
        for what, good, more in all: print('ok  ' if good else 'FAIL', what, '' if good else more)
        sys.exit(not all or any(not x[1] for x in all))
