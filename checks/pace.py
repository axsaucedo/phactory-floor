#!/usr/bin/env python3
"""The pace of the day at the very top: its height by the window, the words at the pointer, the key that switches it, and that nothing below it
is hit wrong or lost. The metrics are a stand-in that writes the two files as phactory-metrics does, and writes them again after a while."""
import fcntl, json, os, shutil, signal, struct, subprocess, sys, termios, time
from concurrent.futures import ThreadPoolExecutor
import hand
OTHER = """#!/usr/bin/env python3
import json, os, sys, time
if sys.argv[1:] == ['can']: sys.exit(0)
if sys.argv[1] != 'strip' or OLD: sys.exit(1)
w, h, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; open(LOG, 'a').write('%d %d\\n' % (w, h))
def write(n):
    say = {'at': 0, 'old': False, 'left': 128, 'right': w - 14, 'top': 10, 'bottom': h - 10, 'number': {'left': 0, 'right': 120, 'words': ['the number', 'commits: %d' % n]},
           'points': [{'x': 128 + i * (w - 142) / 96, 'y': h / 2, 'words': ['point %d' % i, 'commits: %d' % n]} for i in range(97)]}
    for end, b in (('rgba', bytes((40 + n, 20, 60, 255)) * (w * h)), ('json', json.dumps(say).encode())):
        open(out + '.new', 'wb').write(b); os.replace(out + '.new', out + '.' + end)
write(1); time.sleep(SECOND); write(2)
"""
def start(name, cols=65, rows=47, old=False, second=2, keep=False, **more):
    D = hand.TMP / f'pace-{name}'; d = D / 'phantom/board'; log = D / 'log'
    if not keep: shutil.rmtree(D, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True, capture_output=True)
    m = D / 'metrics'; m.write_text(OTHER.replace('LOG', repr(str(log))).replace('OLD', repr(old)).replace('SECOND', repr(second))); m.chmod(0o755)
    h = hand.Hand(d, cols, rows, BOARD_METRICS=str(m), **more); return h, d, lambda: log.read_text().split('\n')[:-1] if log.exists() else []
def until(h, f, s=15):
    end = time.time() + s
    while not f() and time.time() < end: h.take(80, quiet=80)
    return bool(f())
def move(h, x, y): h.does(f'\x1b[<35;{int(x)};{int(y)}M', 200)
def size(h, cols, rows):
    h.size = (cols, rows); fcntl.ioctl(h.fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0)); os.kill(h.pid, signal.SIGWINCH); h.settle(500)
def first(h):
    """The first row that is not of the strip, by its pictures: the strip has one colour from edge to edge."""
    for y in range(1, h.size[1]):
        i = h.images.get(h.rows.get(y, [(0,)])[0][0]) if h.rows.get(y) else None
        if not i or i[2][:4] != i[2][-4:] or i[2][3] != 255: return y
def ways(name):
    bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    pace = lambda n: until(h, lambda: h.state().get('pace') == str(n) and (n == 0 or h.state().get('drawn') == '1'))
    words = lambda: h.state().get('words', '')
    if name in ('38', '65'):
        cols = int(name); h, d, log = start(name, cols); ok(f'seven rows at the top, in {cols} columns', pace(7), h.state()); h.settle(); ok('and all else begins under them', first(h) == 8, first(h))
        ok('it is asked for in the pixels of the pane', until(h, lambda: len(log()) == 2) and log() == [f'{cols * 16} 231', f'{cols * 16} 66'], log())
        x = 128 + 42 * (cols * 16 - 142) / 96; move(h, x + 2, 100); ok('the pointer finds its point of the day', until(h, lambda: words().startswith('point_42|')), h.state()); h.shot(hand.TMP / f'pace-{name}-pointer.png')
        move(h, 30, 100); ok('and the number', until(h, lambda: words().startswith('the_number|')), words()); move(h, 30, 400); ok('away from it nothing stands there', until(h, lambda: words() == ''), words())
        ok('what is counted later comes by itself', until(h, lambda: (move(h, 30, 100), words().endswith('commits:_2'))[1]), words()); move(h, 30, 400)
        click = lambda row: h.does(f'\x1b[<0;200;{row * 33 - 9}M\x1b[<0;200;{row * 33 - 9}m', 900) or until(h, lambda: h.state().get('screen') == 'entry') and h.state().get('id')
        h.does('p', 600); pace(0); bare = [click(row) for row in (5, 9) if h.does('f', 700) is None]; h.does('f', 700); h.does('p', 600); pace(7); h.settle()
        under = [click(row + 7) for row in (5, 9) if h.does('f', 700) is None]; ok('a click under it opens the card that is there', bare == under and all(bare), (bare, under))
        ok('over a card the strip has two rows, and the card begins below it', h.state().get('pace') == '2' and h.state().get('drawn') == '1' and first(h) == 3, (h.state(), first(h)))
        y = 47 * 33 - 10; w = 14 * 16 if cols == 65 else 11 * 16; h.does(f'\x1b[<0;{w};{y}M\x1b[<0;{w};{y}m', 700); ok('the row of keys is still hit in the last row', until(h, lambda: h.state().get('screen') == 'work'), h.state())
        ok('and the strip over the Work', h.state().get('pace') == '7' and first(h) == 8, first(h))
    if name == 'low':
        h, d, log = start(name, 65, 28); ok('two rows in a low window', pace(2), h.state()); move(h, 30, 20); ok('with the words in one line', until(h, lambda: words().startswith('the_number')), words()); h.shot(hand.TMP / 'pace-low.png')
        size(h, 65, 15); ok('none in a very low one', pace(0), h.state()); size(h, 65, 47); ok('and seven again', pace(7), h.state()); h.settle(); ok('under which the list begins', first(h) == 8, first(h))
        size(h, 65, 30); ok('seven at thirty rows', pace(7), h.state()); size(h, 65, 29); ok('two at twenty nine', pace(2), h.state()); size(h, 38, 47); ok('and in a narrow one', pace(7) and until(h, lambda: '608 231' in log()), log())
    if name == 'key':
        h, d, log = start(name); pace(7); h.does('p', 600); ok('p takes it away', pace(0) and h.rows.get(1) is not None, h.state()); h.kill(); n = len(log())
        h, d, log = start(name, keep=True); h.settle(); ok('and it stays away at the next start', pace(0) and len(log()) == n, (h.state(), log())); h.does('p', 600); ok('p brings it back', pace(7), h.state())
        h.does('?', 600); ok('it stands over the page of keys', until(h, lambda: first(h) == 8), first(h)); h.does('x', 600); ok('and after it', pace(7) and until(h, lambda: first(h) == 8), h.state())
    if name == 'old':
        h, d, log = start(name, old=True); ok('metrics that do not know it: no strip, and the room is given back', pace(0), h.state()); h.does('\r', 700); ok('and the Floor works', until(h, lambda: h.state().get('screen') == 'entry'), h.state())
    if name == 'typed':
        h, d, log = start(name, second=4); pace(7); h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does('\r', 400); ok('a comment is open', until(h, lambda: h.state().get('editing') == '1'), h.state())
        h.does('the lamp ', 200); move(h, 300, 100); h.does('in the', 200); move(h, 300, 600); h.take(4500, quiet=4400); size(h, 65, 28); h.does(' p window', 300); size(h, 65, 47); h.does('\r', 700)
        got = lambda: [c['text'] for e in hand.entries(d) for c in (e.get('answer') or {}).get('comments', [])]
        ok('pointer, new numbers and a new size take no letter of it', until(h, lambda: 'the lamp in the p window' in got()), got())
    h.kill(); return bad
CASES = ('38', '65', 'low', 'key', 'old', 'typed')
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(ways(sys.argv[1])))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(3) as ex: bad = [n for n in ex.map(one, CASES) if n]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))
