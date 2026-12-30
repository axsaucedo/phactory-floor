#!/usr/bin/env python3
"""The row of keys at the foot is the same on every screen, and each key leads to its screen from every other one. The map and the metrics are
stand-ins that do what the 2D engine does for them: they show the row that they are given, and end with 10 and the place of the key."""
import json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hand
OTHER = """#!/usr/bin/env python3
import json, os, sys, termios, tty
if sys.argv[1:] == ['can']: sys.exit(0)
keys = json.loads(os.environ['FLOOR_KEYS'])
was = termios.tcgetattr(0); tty.setcbreak(0); open(LOG, 'a').write(json.dumps([NAME, os.environ['FLOOR_ROW'], keys, os.getpid()]) + '\\n'); rows = os.get_terminal_size(1).lines; sys.stdout.write('\\x1b[2J\\x1b[%d;1H%s' % (rows, os.environ['FLOOR_ROW'])); sys.stdout.flush(); code = None
while code is None:
    k = sys.stdin.read(1)
    if not k: sys.exit(0)   # the terminal is gone, and nothing comes any more
    code = 0 if k == '\\x7f' else 7 if k == '!' else next((10 + i for i, x in enumerate(keys) if x[0] == k and not x[3]), None)
termios.tcsetattr(0, termios.TCSANOW, was); sys.exit(code)
"""
def start(name, cols=65, **more):
    D = hand.TMP / f'row-{name}'; shutil.rmtree(D, ignore_errors=True); d = D / 'phantom/board'; subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True); log = D / 'log'; log.write_text('')
    for n in ('map', 'metrics'): p = D / n; p.write_text(OTHER.replace('LOG', repr(str(log))).replace('NAME', repr(n))); p.chmod(0o755)
    h = hand.Hand(d, cols, 40, pictures=False, PH_GRAPH=str(D / 'map'), BOARD_METRICS=str(D / 'metrics'), **more); time.sleep(.6); h.settle(); return h, lambda: [json.loads(l) for l in log.read_text().split('\n') if l], d
def until(h, f, s=12):
    end = time.time() + s
    while not f() and time.time() < end: h.take(80, quiet=80)
    return bool(f())
SCREENS = {'f': 'overview', 'w': 'work', 'm': 'map', 's': 'metrics'}
def at(h, log, n):
    """Which screen is open: the last program that said it is there, if it runs still, or what the board says."""
    try: os.kill(log()[-1][3], 0); return log()[-1][0]
    except (IndexError, OSError): return h.state().get('screen')
def ways(name):
    h, log, d = start(name); bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    there = lambda k: until(h, lambda: at(h, log, name) == SCREENS[k])
    if name == 'ways':
        for a in SCREENS:
            for b in SCREENS:
                if a == b: continue
                if at(h, log, name) != SCREENS[a]: h.does(a, 200); there(a)
                h.does(b, 200); ok(f'from {SCREENS[a]} to {SCREENS[b]}', there(b), (at(h, log, name), h.state()))
        h.does('f', 200); there('f'); h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry')
        n = len(log())
        for b in 'wmsf': h.does(b, 500); ok(f'on a card {b} is the key of the reader', h.state().get('screen') == 'entry' and len(log()) == n, (h.state(), log()[n:])); h.does('\x1b', 300)
        h.does('\x7f', 300); ok('Backspace leads to the list', there('f'), h.state()); h.does('w', 200); ok('and from there w to the work', there('w'), h.state())
    if name == 'row':
        h.kill(); h, log, d = start(name, 65); raw = lambda: h.buf; h.pictures = True; h.does('w', 500); h.does('m', 400); there('m'); h.does('s', 400); there('s'); h.does('\x7f', 500); there('f'); a = {n: (r, k) for n, r, k, _ in log()}; plain = lambda r: re.sub(r'\x1b\[[0-9;]*m', '', r)
        ok('both have the same words in the same place', len(a) == 2 and plain(a['map'][0]) == plain(a['metrics'][0]) and [k[:3] for k in a['map'][1]] == [k[:3] for k in a['metrics'][1]], a); row = plain(a['map'][0]) if a else ''
        ok('it names every screen, the keys and the way back, in 65 columns', all(w in row for w in ('f Floor', 'w Work', 'm Map', 's Metrics', '? Keys', '\u232b back')) and len(row) <= 65, (len(row), row)); ok('the columns of each key are those of its words', all(row[k[1]:k[2] + 1].strip().startswith(k[0]) for k in a['map'][1]), (row, a['map'][1])); ok('only its own is lit', [k[0] for k in a['map'][1] if k[3]] == ['m'] and [k[0] for k in a['metrics'][1] if k[3]] == ['s'], a)
        # A click on the row, in the board itself: w stands in its columns, in the last row.
        w = next(k for k in a['map'][1] if k[0] == 'w'); x, y = (w[1] + 1) * 16, 40 * 33 - 10; h.does(f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m', 500); ok('a click on it leads there', there('w'), h.state()); h.does('f', 300); h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does(f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m', 500); ok('on a card the way back stands there', there('f'), h.state())
    if name == 'words':
        h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does('\r', 400); until(h, lambda: h.state().get('editing') == '1'); h.does('what follows some more'); ok('in a comment they are letters', h.state().get('editing') == '1' and not log(), h.state()); h.does('\r', 600)
        ok('and the comment is whole', until(h, lambda: [c['text'] for c in hand.entry(d, 'logo')['answer']['comments']] == ['what follows some more']), hand.entry(d, 'logo')['answer']); [(h.send(c), h.take(90, quiet=90)) for c in 'was the red one']; h.settle(900); ok('words written after it has ended lead nowhere', h.state().get('screen') == 'entry' and not log(), (h.state(), log()))
        h.does('w', 900); ok('one by itself goes to the next word', h.state().get('screen') == 'entry', h.state()); h.does('\x7f', 700); h.does('w', 900); ok('from the list it leads there, and the comment stays', there('w'), h.state()); h.does('f', 300); there('f'); h.does('g\r', 700); ok('it is there as before', until(h, lambda: h.state().get('drafts') == '1'), h.state())
    if name == 'help':
        words = lambda: (d / '.shown.txt').read_text().split('\n')[1]; until(h, lambda: words() == 'the list'); h.does('?', 500); h.pictures = True; ok('? shows the keys, and sessions read that', until(h, lambda: words().startswith('the keys are shown')), words()); h.does('x', 500); ok('and any key leads back, for sessions too', h.state().get('screen') == 'overview' and until(h, lambda: words() == 'the list'), (h.state(), words())); h.does('m', 400); there('m'); ok('with the map open sessions read that', until(h, lambda: words().startswith('the map is shown')), words())
        h.does('\x7f', 500); ok('and the list again once it is left', there('f') and until(h, lambda: words() == 'the list'), words()); h.does('m', 400); there('m'); h.does('?', 600); h.does('x', 600); ok('from the map to the keys, and any key leads back to the map', there('m'), at(h, log, name)); h.does('?', 600); h.does('s', 400); ok('from there on to the metrics', there('s') and until(h, lambda: words().startswith('the metrics are shown')), (at(h, log, name), words())); h.does('!', 700); ok('one that breaks off leads to the board, and its words too', until(h, lambda: at(h, log, name) == 'overview' and words() == 'the list'), (at(h, log, name), words()))
    h.kill(); return bad
CASES = ('ways', 'row', 'words', 'help')
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(ways(sys.argv[1])))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(4) as pool: bad = [b for b in pool.map(one, CASES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
