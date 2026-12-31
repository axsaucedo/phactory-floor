#!/usr/bin/env python3
"""The Phactory Work as a second screen of the floor, with made-up work and real keys: w opens it, Enter a piece, a comment there reaches the phantom once with
its ID, and Backspace alone leads back. screen.py [PICTURE] also draws it, at 65 and at 169 columns."""
import json, os, shutil, subprocess, sys, time
import hand
bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
    if not good: bad.append(what)
def until(what, secs=15):
    end = time.time() + secs
    while not what() and time.time() < end: h.settle(100)
    return what()
D = hand.TMP / 'screen'; shutil.rmtree(D, ignore_errors=True); P = D / 'ph'; d = P / 'phantom/board'; d.mkdir(parents=True); ls, told = D / 'ls.json', D / 'told'; told.write_text(''); log = P / 'log.jsonl'; now = time.time()
ph = D / 'ph-stand-in'; ph.write_text(f'#!/bin/sh\n[ "$1" = ls ] && cat {ls} && exit\n[ "$1" = waiting ] && echo "[]" && exit\nexit 0\n'); ph.chmod(0o755)
stamp = lambda ago: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now - ago * 60)); (P / 'mandate-ledger.md').write_text(f'- {stamp(0)} UTC: the host user answered: Yes: go on\n'); SRC = f'ledger {stamp(0)}'
ls.write_text(json.dumps([{'pane': p, 'state': s} for p, s in (('harbour', 'idle'), ('shop', 'working'))])); log.write_text(''.join(json.dumps({'pane': p, 'state': s, 'kind': '', 't': int((now - ago * 60) * 1000)}) + '\n' for p, ago, s in (('harbour', 80, 'working'), ('harbour', 10, 'idle'), ('shop', 48, 'working'), ('bakery', 700, 'working'), ('bakery', 675, 'idle'))))
def work(*a, ago=0, by='phantom'):
    r = subprocess.run([sys.executable, str(hand.ROOT / 'work.py'), *map(str, a)], capture_output=True, text=True, env={**{k: v for k, v in os.environ.items() if not k.startswith('PH_')}, 'PH_DIR': str(P), 'PH_BIN': str(ph), 'PH_PANE': by, 'WORK_NOW': str(now - ago * 60)}); assert r.returncode == 0, r.stderr; return r.stdout.split()[0] if r.stdout else ''
def add(title, project, guess, *more, ago=0): return work('add', '--title', title, '--project', project, '--yes', 'go on', '--source', SRC, '--ends', 'it is there', '--guess', guess * 3, *more, ago=ago)
panes = json.loads(ls.read_text()); ls.write_text(json.dumps(panes + [{'pane': 'bakery', 'state': 'idle'}]))
A = add('Signs for the harbour', 'harbour', 50, ago=90); work('give', A, 'harbour', ago=80); work('approved', A, 'R', 'go on', SRC, ago=60);
B = add('Opening hours in winter', 'bakery', 40, '--begins', 'V', '--piece', 'The sign: seen', '--piece', 'The page: read', ago=720); work('give', B, 'bakery', ago=700); work(B, 'checked', '1', 'seen', ago=680, by='bakery')
C = add('Every price with its tax', 'shop', 90, '--steps', 'V', ago=50); work('give', C, 'shop', ago=48); work(C, 'going', '31 of 112 prices, no trouble', ago=5, by='shop')
H = add('The oven is clean', 'bakery', 20, '--steps', 'V', ago=720); work('give', H, 'bakery', ago=700); work(H, 'done', 'it shines', ago=690, by='bakery')
E = add('Photos for the new bread', 'bakery', 40); F = add('A list of the ships of the day', 'harbour', 30, '--after', A); G = add('A quieter door bell', 'shop', 30, '--steps', 'V'); ls.write_text(json.dumps(panes))
hand.store(d, 'add', 'adrs', '--project', 'harbour', '--title', 'The signs: three decisions', '--kind', 'review', '--step', 'ADRs', '--work', A, '--summary', 'The harbour gets signs in two languages, and three things are open.', '--yes', 'The signs are painted.', '--no', 'Nothing is painted.', inp='Three decisions, each in one line.')
X = {'PH_NOTES': str(d / 'sent-to-the-phantom.txt'), 'PH_BIN': str(ph)}; h = hand.Hand(d, 65, 47, **X); st = h.state; words = lambda: (d / '.shown.txt').read_text(); order = [A, H, B, C, E, F, G]
try:
    ok('a card says which work it belongs to', until(lambda: 'The signs: three decisions' in words()) and hand.entry(d, 'adrs')['work'] == A, words()); h.does('w', 600); ok('w opens the work', until(lambda: st().get('screen') == 'work' and all(i in words() for i in order)), (st(), words()))
    at = [words().index(x) for x in order]; ok('what waits for them is first, then what is to be ended, stands still, is at work and is next', at == sorted(at) and [words().index(x) for x in ('waits for you', '\nto be ended', 'stands still', 'at work', 'next')] == sorted(words().index(x) for x in ('waits for you', '\nto be ended', 'stands still', 'at work', 'next')), words())
    ok('the first line counts what is open', '7 open, 1 for you, 1 to be ended, 1 still' in words().split('\n')[2], words().split('\n')[:4]); L = {i: next(l for l in words().split('\n') if i in l) for i in order}
    ok('each has its steps, its time and what is now', 'R done, ADRs waits for you' in L[A] and '70 min' in L[A] and 'bakery was closed' in L[B] and 'V, 1 of 2 checked' in L[B] and '31 of 112 prices' in L[C] and 'bakery said done' in L[H] and f'after {A}' in L[F], L); ok('work that has only V shows no other step', ' R' not in L[C].replace('Every', '') and 'ADRs' not in L[C], L[C])
    if len(sys.argv) > 1: h.shot(sys.argv[1] + '-65.png')
    [h.does('j', 200) for _ in range(3)]; ok('j goes down', st().get('id') == f'work-{C}', st()); h.does('\r', 800); ok('Enter opens the piece', st().get('screen') == 'entry' and st().get('id') == f'work-{C}', st())
    if len(sys.argv) > 1: h.shot(sys.argv[1] + '-piece.png')
    h.does('C', 300); h.does('with or without shipping?', 200); h.does('\r', 300); h.does('\x01\r', 900); sent = lambda: (d / 'sent-to-the-phantom.txt').read_text() if (d / 'sent-to-the-phantom.txt').exists() else ''
    ok('a comment reaches the phantom once, with the ID', until(lambda: 'shipping?' in sent()) and sent().count('shipping?') == 1 and C in sent(), sent()); h.does('\x7f', 600) if st().get('screen') == 'entry' else None; ok('Backspace goes back to the work', st().get('screen') == 'work', st()); h.does('\x7f', 600); ok('and once more to the floor', st().get('screen') == 'overview', st())
    ok('the work is not in the list of the floor', 'Every price' not in words(), words()); h.kill()
    if len(sys.argv) > 1: h = hand.Hand(d, 169, 51, **X); h.settle(6000); h.does('w', 900); until(lambda: C in words()); h.shot(sys.argv[1] + '-169.png'); h.kill()
    # A piece in each group there is, in the folders of the workstreams: all of it is drawn, and each piece opens and closes.
    d = D / 'all/phantom/board'; d.mkdir(parents=True); W = d.parent / 'work'; G = D / 'repo'; G.mkdir(); git = lambda *a: subprocess.run(['git', '-C', str(G), '-c', 'user.name=a', '-c', 'user.email=a@b.c', *a], check=True, capture_output=True)
    git('init', '-q', '-b', 'main'); git('commit', '-q', '--allow-empty', '-m', 'one'); git('checkout', '-q', '-b', 'out'); git('commit', '-q', '--allow-empty', '-m', 'two')
    def piece(id, *head, folder='yard', said=''): f = W / folder / f'{id}.md'; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(f'id: {id}\ntitle: The piece {id}\nsteps: V\n' + ''.join(f'{x}\n' for x in head) + f'\n## Pieces, each with its check\n\n\n\n## Reports\n\n{said}')
    yes = 'yes: go on'; piece('a2a', yes, 'session: oven'); piece('b2b', yes, 'session: harbour', said=f'- {stamp(9)[:16]} done: it is there\n'); piece('c2c', yes, f'branch: {G} out'); piece('d2d', yes, 'session: nobody'); piece('e2e', yes, 'session: mill'); piece('f2f', yes, 'session: mill'); piece('g2g', yes, 'session: shop'); piece('h2h', yes); piece('j2j'); piece('k2k', yes, 'started: ' + stamp(9)[:16], 'ended: ' + stamp(0)[:16], 'proof: it is there', folder=f'done/{stamp(0)[:10]}')
    (W / 'priority.md').write_text(''.join(f'{n}. {i} The piece {i} #yard\n' for n, i in enumerate(('a2a', 'b2b', 'c2c', 'd2d', 'e2e', 'f2f', 'g2g', 'h2h', 'j2j'), 1))); ls.write_text(json.dumps([{'pane': 'oven', 'state': 'blocked'}, {'pane': 'harbour', 'state': 'idle'}, {'pane': 'shop', 'state': 'working'}, {'pane': 'mill', 'state': 'working'}]))
    for cols, rows in ((65, 47), (169, 51)):
        h = hand.Hand(d, cols, rows, **{**X, 'PH_NOTES': str(d / 'sent-to-the-phantom.txt')}); st = h.state; until(lambda: st().get('screen') == 'overview'); h.does('w', 900); names = ('waits for you', 'to be ended', 'waits for a merge', 'stands still', 'unknown', 'at work', 'next', 'needs a card', 'done today'); lines = lambda: words().split('\n')
        ok(f'a piece in each of the 9 groups, and the work is drawn, at {cols} columns', until(lambda: st().get('screen') == 'work' and all(n in lines() for n in names)), (st(), [n for n in names if n not in lines()])); l = next((x for x in lines() if 'The piece j2j' in x), ''); ok('one that needs a card is not drawn as begun', 'V to come' in l, l); seen = set()
        for _ in range(10):
            was = st().get('id'); h.does('\r', 500); (st().get('screen'), st().get('id')) == ('entry', was) and seen.add(was); h.does('\x7f', 400); h.does('j', 200)
        ok(f'each opens, and Backspace leads back to the work, at {cols} columns', len(seen) == 10 and st().get('screen') == 'work', (seen, st())); h.does('\t', 400); ok('Tab ends nothing', os.waitpid(h.pid, os.WNOHANG)[0] == 0 and st().get('screen') == 'work', st()); h.kill()
    # A stranger has no work and no command ph work, which is a plugin of its own.
    new = d.parent / 'nobody/phantom/board'; new.mkdir(parents=True, exist_ok=True); h = hand.Hand(new, 100, 40, pictures=False); seen = lambda: (new / '.shown.txt').read_text() if (new / '.shown.txt').exists() else ''
    until(lambda: seen()); h.does('w', 600); ok('without any work the page says how it gets there, and names no command', until(lambda: 'No work is accepted yet' in seen()) and 'ph work' not in seen(), seen())
    r = hand.store(new, 'add', 'lamp', '--project', 'shop', '--title', 'Which lamp comes next?', '--kind', 'permission', '--summary', 'The shop has room for one more lamp. A yes costs an hour.', '--yes', 'It is bought.', '--no', 'The place stays empty.'); assert r.returncode == 0, r.stderr; until(lambda: h.state().get('entries') == '1'); h.settle(900); keys = h.state().get('keys', ''); h.does('\r', 900)
    ok('on an empty Work Enter opens no card of the Floor, and is not offered', h.state().get('screen') == 'work' and 'enter_open' not in keys, (keys, h.state())); h.does('\x7f', 600); ok('on the Floor it is', until(lambda: h.state().get('screen') == 'overview' and 'enter_open' in h.state().get('keys', '')), h.state()); h.kill()
except Exception: h.kill(); raise
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
