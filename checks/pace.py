#!/usr/bin/env python3
"""The pace of the day at the very top: its height by the window, the words at the pointer, the key that switches it, and that nothing below it
is hit wrong or lost. The metrics are a stand-in that writes the two files as phantom-metrics does, and writes them again after a while."""
import fcntl, os, shutil, signal, struct, subprocess, sys, termios, time
from concurrent.futures import ThreadPoolExecutor
import hand
OTHER = """#!/usr/bin/env python3
import json, os, sys, time
if BUSY:   # a Mac on which all starts at once: nothing answers at first
    if sys.argv[1:] == ['can']: time.sleep(5); sys.exit(BUSY == 'fails')
    if BUSY == 'fails' and not os.path.exists(LOG): open(LOG, 'a').close(); sys.exit(1)
    if not os.path.exists(LOG): time.sleep(6)
if sys.argv[1:] == ['can']: sys.exit(0)
if sys.argv[1] != 'strip' or OLD: sys.exit(1)
w, h, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; open(LOG, 'a').write('%d %d\\n' % (w, h))
def write(n):
    say = {'at': 0, 'old': False, 'left': 128, 'right': w - 14, 'top': 10, 'bottom': h - 10, 'number': {'left': 0, 'right': 120, 'words': ['the number', 'commits: %d' % n]},
           'points': [{'x': 128 + i * (w - 142) / 96, 'y': h / 2, 'words': ['point %d' % i, 'commits: %d' % n]} for i in range(97)]}
    for end, b in (('rgba', b''.join(bytes((40 + n, 20 + y // 33, 60, 255)) * w for y in range(h))), ('json', json.dumps(say).encode())):
        open(out + '.new', 'wb').write(b); os.replace(out + '.new', out + '.' + end)
write(1); time.sleep(SECOND); write(2)
"""
def start(name, cols=65, rows=47, old=False, second=2, keep=False, busy='', **more):
    D = hand.TMP / f'pace-{name}'; d = D / 'phantom/board'; log = D / 'log'
    if not keep: shutil.rmtree(D, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True, capture_output=True)
    m = D / 'metrics'; m.write_text(OTHER.replace('LOG', repr(str(log))).replace('OLD', repr(old)).replace('BUSY', repr(busy)).replace('SECOND', repr(second))); m.chmod(0o755)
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
def frames(h, keys, gap=0.03):
    """Each picture of a movement, as the rows that it put on the screen: row, then its pieces."""
    for n, k in enumerate(keys): time.sleep(gap if n else 0); h.send(k)
    raw, end = b'', time.time() + 1.2
    while time.time() < end:
        if hand.select.select([h.fd], [], [], 0.05)[0]: raw += os.read(h.fd, 1 << 16)
    all = []
    for part in raw.split(b'\x1b[?2026l')[:-1]: h.buf += part; h.read(); all.append({y: list(p) for y, p in h.rows.items()})
    h.buf += raw.split(b'\x1b[?2026l')[-1]; return all
def flies(h, ok, high, what):
    """The strip leaves with the list and comes back with it."""
    ids = lambda f, rows: [next((p[0] for p in f.get(y, [])), 0) for y in rows]; top = range(1, high + 1); h.does('g', 500); strip = ids(h.rows, top); list_ = {y: ids(h.rows, [y]) for y in range(high + 1, h.size[1] - 1)}
    def way(all):   # how many rows of it are gone in each picture, and whether what is left stands in one piece at the top
        out = []
        for f in all: left = [i for i in ids(f, top) if i in strip]; out.append(high - len(left) if left == strip[high - len(left):] and ids(f, top)[:len(left)] == left else -1)
        return out
    seen = lambda n: len(n) > 3 and (high < 3 or any(0 < g < high for g in n)); turns = []
    # A movement takes 190 ms of real time, so a full Mac paints few pictures of it. Each one is judged, and up to 3 are played until enough of one is seen, there and back.
    for _ in range(3):
        up = frames(h, '\r'); page = {y: ids(up[-1], [y]) for y in range(5, h.size[1] - 1)}; over = h.state().get('pace')
        def torn(f):   # the rows that are not the page's, the strip's or the list's. The head of the card goes up over the page, so its 4 rows are neither, where the first of them stands in this picture
            of_list = lambda y: ids(f, [y])[0] in strip or ids(f, [y]) in list_.values(); head = next(y for y in range(1, h.size[1]) if not of_list(y)); return [y for y in page if ids(f, [y]) != page[y] and not of_list(y) and not head <= y < head + 4]
        rows = [torn(f) for f in up]; left = way(frames(h, '\x7f')); stands = ids(h.rows, top) == strip and {y: ids(h.rows, [y]) for y in list_} == list_ and h.state().get('pace') == str(high)
        turns.append((way(up), rows, over, left, stands))
        if seen(turns[-1][0]) and seen(left): break
    gone, rows, over, left, stands = zip(*turns)
    ok(f'{what}: the strip leaves to the top with the list, in one piece', seen(gone[-1]) and all(-1 not in g and g == sorted(g) and g[-1] == high for g in gone), gone); ok(f'{what}: and the page stands still from the first picture on', not any(any(r) for r in rows), rows); ok(f'{what}: over a card it has no row', {*over} == {'0'}, over)
    ok(f'{what}: it comes back the same way', seen(left[-1]) and all(-1 not in l and l == sorted(l, reverse=True) and l[-1] == 0 for l in left), left); ok(f'{what}: and all stands where it stood', all(stands), h.state())
    a = h.state().get('id'); frames(h, '\r\x7fj'); h.settle(); ok(f'{what}: keys that come meanwhile count at once', h.state().get('screen') == 'overview' and h.state().get('id') != a and ids(h.rows, top) == strip and h.state().get('pace') == str(high), h.state()); h.does('g')
def ways(name):
    bad = []
    def ok(what, good, more=''):
        print('ok  ' if good else 'FAIL', what, '' if good else more, flush=True)
        if not good: bad.append(what)
    pace = lambda n: until(h, lambda: h.state().get('pace') == str(n) and (n == 0 or h.state().get('drawn') == '1'))
    words = lambda: h.state().get('words', '')
    if name in ('38', '65'):
        cols = int(name); h, d, log = start(name, cols); ok(f'seven rows at the top, in {cols} columns', pace(7), h.state()); h.settle(); ok('and all else begins under them', first(h) == 8, first(h))
        ok('it is asked for in the pixels of the pane', log() == [f'{cols * 16} 231'], log())
        x = 128 + 42 * (cols * 16 - 142) / 96; move(h, x + 2, 100); ok('the pointer finds its point of the day', until(h, lambda: words().startswith('point_42|')), h.state()); h.shot(hand.TMP / f'pace-{name}-pointer.png')
        move(h, 30, 100); ok('and the number', until(h, lambda: words().startswith('the_number|')), words()); move(h, 30, 400); ok('away from it nothing stands there', until(h, lambda: words() == ''), words())
        # The pointer leaves the pane at each side, from 3 places. ph says so once, as kitty does, with a place that means nothing: 0,0 is on the number.
        wide, high = cols * 16 - 1, h.size[1] * 33 - 1; stays = []
        for place, (px, py) in {'the number': (30, 100), 'the day': (x + 2, 100), 'the cards': (300, 700)}.items():
            for side, (ex, ey) in {'left': (0, py), 'right': (wide, py), 'top': (px, 0), 'bottom': (px, high)}.items():
                move(h, px, py); until(h, lambda: bool(words()) == (py == 100), 3); move(h, ex, ey); h.does('\x1b[<288;0;0M', 250); had = words(); h.take(500, quiet=500); stays += [(place, side, w) for w in (had, words()) if w]
        ok('when the pointer leaves the pane, at any side, its box goes at once and none opens', not stays, stays); move(h, 30, 100); ok('and it comes again with the pointer', until(h, lambda: words().startswith('the_number|')), words()); move(h, 30, 400)
        ok('what is counted later comes by itself', until(h, lambda: (move(h, 30, 100), words().endswith('commits:_2'))[1]), words()); move(h, 30, 400)
        click = lambda row: h.calm() or h.does(f'\x1b[<0;200;{row * 33 - 9}M\x1b[<0;200;{row * 33 - 9}m', 900) or until(h, lambda: h.state().get('screen') == 'entry') and h.state().get('id')
        back = lambda: h.state().get('screen') == 'overview' or h.does('\x7f', 700) or until(h, lambda: h.state().get('screen') == 'overview')
        h.does('p', 600); pace(2); bare = [click(row + 2) for row in (5, 11) if back()]; back(); h.does('p', 600); pace(7); h.settle()
        under = [click(row + 7) for row in (5, 11) if back()]; ok('a click under it opens the card that is there', bare == under and all(bare) and len({*bare}) == 2, (bare, under))
        ok('over a card there is no strip, and the card begins at the top', h.state().get('pace') == '0' and first(h) == 1, (h.state(), first(h)))
        back(); y = 47 * 33 - 10; w = 14 * 16 if cols == 65 else 11 * 16; h.does(f'\x1b[<0;{w};{y}M\x1b[<0;{w};{y}m', 700); ok('the row of keys is still hit in the last row', until(h, lambda: h.state().get('screen') == 'work'), h.state())
        ok('and the strip over the Work', h.state().get('pace') == '7' and first(h) == 8, first(h))
    if name.startswith('moves'):
        cols, rows, high = {'wide': (65, 47, 7), 'narrow': (38, 47, 7), 'low': (65, 28, 2)}[name.split()[1]]; h, d, log = start(name.replace(' ', '-'), cols, rows, second=0); ok('it is there', pace(high) and h.does('G') is None, h.state()); time.sleep(.5); h.settle(); flies(h, ok, high, name.split()[1])
    if name == 'low':
        h, d, log = start(name, 65, 28); ok('two rows in a low window', pace(2), h.state()); move(h, 30, 20); ok('with the words in one line', until(h, lambda: words().startswith('the_number')), words()); h.shot(hand.TMP / 'pace-low.png')
        size(h, 65, 15); ok('none in a very low one', pace(0), h.state()); size(h, 65, 47); ok('and seven again', pace(7), h.state()); h.settle(); ok('under which the list begins', first(h) == 8, first(h))
        size(h, 65, 30); ok('seven at thirty rows', pace(7), h.state()); size(h, 65, 29); ok('two at twenty nine', pace(2), h.state()); size(h, 38, 47); ok('and in a narrow one', pace(7) and log()[-1] == '608 231', log())
    if name == 'key':
        said = lambda: h.state().get('bar', '')
        for cols, rows in ((65, 47), (38, 47), (120, 47), (65, 30)):
            h, d, log = start(name, cols, rows); pace(7); h.does('p', 600); ok(f'{cols} by {rows}: p makes it small, and never leaves nothing', pace(2) and until(h, lambda: first(h) == 3), (h.state(), first(h))); ok('  and says so', 'small_chart' in said(), said())
            ok('  it is drawn for that height, and counted on', log()[-1] == f'{min(cols, 112) * 16} 66', log()); h.shot(hand.TMP / f'pace-p-{cols}x{rows}.png'); h.does('p', 600); ok('  p makes it large again', pace(7) and until(h, lambda: first(h) == 8) and 'large_chart' in said(), (h.state(), said())); h.kill()
        h, d, log = start(name, 65, 28); pace(2); h.does('p', 600); ok('in a low window it stays small, and p says why', pace(2) and '30_rows' in said() and first(h) == 3, h.state()); size(h, 65, 47); ok('and p has changed nothing', pace(7), h.state()); h.kill()
        h, d, log = start(name, busy='slow'); h.does('p', 600); ok('p before the metrics have answered leaves its rows, and says nothing untrue', h.state().get('pace') == '2' and 'p_for_large' in said(), h.state()); ok('and the small chart comes', until(h, lambda: h.state().get('drawn') == '1', 25) and pace(2), h.state()); h.kill()
        h, d, log = start(name, old=True); pace(0); h.does('p', 600); ok('with metrics that fail p says that it waits for them', 'no_metrics_yet' in said(), h.state()); h.kill()
        h, d, log = start(name, 38, 28); pace(2); h.does('p', 600); h.shot(hand.TMP / 'pace-p-38x28.png'); h.kill()
        h, d, log = start(name); pace(7); h.does('p', 600); pace(2); h.kill()
        h, d, log = start(name, keep=True); h.settle(); ok('it is small at the next start too', pace(2), h.state()); h.does('p', 600); ok('p brings the large one back', pace(7), h.state())
        h.does('?', 600); ok('it stands over the page of keys', until(h, lambda: first(h) == 8), first(h)); h.does('x', 600); ok('and after it', pace(7) and until(h, lambda: first(h) == 8), h.state())
    if name == 'old':
        h, d, log = start(name, old=True); ok('metrics that do not know it: no strip, and the room is given back', pace(0), h.state()); h.does('\r', 700); ok('and the Floor works', until(h, lambda: h.state().get('screen') == 'entry'), h.state())
    if name in ('slow', 'fails'):
        told = lambda: (d / '.shown.txt').read_text().split('\n')[0]; h, d, log = start(name, busy=name)
        if name == 'fails': ok('metrics that fail at the start: the room is given back, and the Floor says that its chart is missing', until(h, lambda: h.state().get('pace') == '0') and until(h, lambda: 'chart missing' in told()), (h.state(), told()))
        ok(f'the chart stands there all the same, with metrics that are {name} at the start', until(h, lambda: h.state().get('drawn') == '1', 25) and pace(7), h.state()); h.settle(); ok('over the list', first(h) == 8, first(h)); ok('and the Floor says so', until(h, lambda: 'chart there' in told()), told())
        h.settle(5000); ok('it stays', pace(7) and first(h) == 8, h.state()); ok('and the row of keys leads to the metrics', until(h, lambda: 'Metrics' in h.row), h.row[-300:])
    if name == 'well':   # the last picture is over a minute old, as on most of its rounds, and then the window changes
        h, d, log = start(name); got = []; read = h.read; h.read = lambda: (got.append(h.buf), read()); ok('the chart is there', until(h, lambda: h.state().get('drawn') == '1') and pace(7), h.state()); h.take(64000, quiet=64000)
        size(h, 60, 47); ok('a new size brings it anew', until(h, lambda: h.state().get('drawn') == '1') and pace(7), h.state()); h.does('p', 600); pace(2); h.does('p', 600); ok('and p too', pace(7) and until(h, lambda: h.state().get('drawn') == '1'), h.state())
        ok('and nobody says that there is none', b'No charts' not in b''.join(got))
    if name in ('lost', 'breaks', 'hangs'):   # of a Floor that runs: its command is renamed, as by an install with another name, or it ends with an error, or never
        said = lambda h, why: until(h, lambda: h.state().get('pace') == '1', 40) and until(h, lambda: why in b''.join(h.got))
        def heard(h): h.got = []; read = h.read; h.read = lambda: (h.got.append(h.buf), read()); return h
        h, d, log = start(name, BOARD_EVERY='2'); heard(h); ok('the chart is there', until(h, lambda: h.state().get('drawn') == '1') and pace(7), h.state()); m = d.parent.parent / 'metrics'; whole = m.with_name('other'); m.rename(whole)
        if name != 'lost': m.write_text('#!/bin/sh\n' + {'breaks': 'exit 1', 'hangs': f'echo $$ >> {d.parent.parent}/pids; exec sleep 300'}[name] + '\n'); m.chmod(0o755)
        if name == 'hangs': until(h, (d.parent.parent / 'pids').exists); size(h, 60, 47)   # a new size while it hangs
        ok('1 row stays and says why', said(h, {'lost': b'No charts: metrics does not start'}.get(name, b'No charts: metrics gives nothing new')), h.state())
        h.does('\r', 700); ok('and the Floor works', until(h, lambda: h.state().get('screen') == 'entry' and h.state().get('pace') == '0'), h.state()); h.does('\x7f', 700); ok('the row is there again over the list', until(h, lambda: h.state().get('pace') == '1'), h.state())
        if name == 'lost': size(h, 60, 47); size(h, 65, 47); h.settle(3000); ok('and after a new size too, though an old picture of it is there', h.state().get('pace') == '1', h.state())
        if name == 'lost': h.kill(); h = heard(hand.Hand(d, 65, 47, BOARD_METRICS=str(m), BOARD_EVERY='2')); ok('a Floor that starts without it says so too', said(h, b'No charts: metrics does not start'), h.state())
        m.unlink(missing_ok=True); m.symlink_to('other'); ok('it comes back by itself once the command works', until(h, lambda: h.state().get('pace') == '7' and h.state().get('drawn') == '1', 40) and until(h, lambda: first(h) == 8), (h.state(), first(h)))
        if name == 'hangs':
            def runs(p):
                try: os.kill(p, 0); return True
                except ProcessLookupError: return False
            pids = [int(p) for p in (d.parent.parent / 'pids').read_text().split()]; ok('and nothing that hung is left', pids and not any(map(runs, pids)), pids)
    if name == 'typed':
        h, d, log = start(name, second=4); pace(7); h.does('\r', 700); until(h, lambda: h.state().get('screen') == 'entry'); h.does('\r', 400); ok('a comment is open', until(h, lambda: h.state().get('editing') == '1'), h.state())
        h.does('the lamp ', 200); move(h, 300, 100); h.does('in the', 200); move(h, 300, 600); h.take(4500, quiet=4400); size(h, 65, 28); h.does(' p window', 300); size(h, 65, 47); h.does('\r', 700)
        got = lambda: [c['text'] for e in hand.entries(d) for c in (e.get('answer') or {}).get('comments', [])]
        ok('pointer, new numbers and a new size take no letter of it', until(h, lambda: 'the lamp in the p window' in got()), got())
    h.kill(); return bad
CASES = ('38', '65', 'low', 'key', 'old', 'slow', 'fails', 'lost', 'breaks', 'hangs', 'well', 'typed', 'moves wide', 'moves narrow', 'moves low')
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(ways(sys.argv[1])))
    def one(n): r = subprocess.run([sys.executable, __file__, n], capture_output=True, text=True); print((r.stdout + r.stderr[-900:]).strip(), flush=True); return n if r.returncode else None
    # A movement is judged by its pictures. Beside other cases it gets too few of them, so each has the program for itself.
    with ThreadPoolExecutor(3) as ex: bad = [n for n in ex.map(one, [c for c in CASES if not c.startswith('moves')]) if n]
    bad += [n for n in map(one, [c for c in CASES if c.startswith('moves')]) if n]
    print('failed:', ', '.join(bad) if bad else 'none'); sys.exit(bool(bad))
