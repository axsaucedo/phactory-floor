#!/usr/bin/env python3
"""The board in a ph of our own, in a window of 169 by 51: beside another pane, zoomed, scrolled, clicked, and
a comment that arrives in the file that ph hands to the phantom. Keys and clicks go in as a terminal sends them."""
import json, shutil, subprocess, sys, time
import hand
from house import House, P
d = hand.TMP / 'panel' / 'board'; notes = d.parent / 'page-comments.txt'; state = d.parent / 'state'; bad = []
def ok(what, good, more=''):
    print('ok  ' if good else 'FAIL', what, '' if good else more)
    if not good: bad.append(what)
shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True); notes.unlink(missing_ok=True)
(d / 'other.md').write_text('# The other page\n\nIt is here.\n'); (d / 'done.md').write_text('# The three spikes are finished\n\n[the other page](other.md)\n\n' + 'A line of the page, which is long enough to scroll.\n\n' * 60)
H = House(169, 51); st = lambda: dict(p.split('=', 1) for p in state.read_text().split())
def until(f, s=20):   # a busy Mac takes longer for everything
    end = time.time() + s
    while not f() and time.time() < end: H.window(.2)
    return f()
try:
    e = hand.env(d); H.ph('new', '-n', 'talk', '/bin/sh'); H.window(1)
    H.ph('new', '--right', 'talk', '-n', 'board', 'env', f'PATH={e["PATH"]}', f'BOARD_DIR={d}', f'BOARD_STATE={state}', f'PH_NOTES={notes}', 'PH_BIN=/usr/bin/true', str(hand.BOARD)); n = H.window(3)[0]
    H.ph('focus', 'board'); H.window(1); ok('it stands beside another pane', n > 15 and st()['screen'] == 'overview', n)
    n = H.types('\x01z', 2)[0]; ok('C-a z: it is on the whole window, and not black', n > 15, n); n = H.types('\x01z', 2)[0]; ok('and back', n > 15, n)
    H.types('j', .5); until(lambda: st()['id'] == 'done'); H.types('\r', 1.5); until(lambda: st()['screen'] == 'entry'); ok('an entry opens', st()['id'] == 'done' and st()['screen'] == 'entry', st()); got = [0, 0]
    for k in ['\x04'] * 8 + ['\x15'] * 8 + ['\x04'] * 8: a, b = H.types(k, 0.25); got[0] += a; got[1] += b
    a, b = H.window(2.5); until(lambda: int(st()['line']) > 20); ok('down the page and up again no row is empty', got[0] + a > 40 and got[1] + b == 0, (got, a, b))
    H.types('\x15' * 12, 1.5); until(lambda: int(st()['line']) == 1); before = st()
    def sweep():
        for y in range(7, 16):
            for x in range(95, 125, 6):
                X, Y = x * 16 - 8, y * 33 - 16; H.types(f'\x1b[<0;{X};{Y}M\x1b[<0;{X};{Y}m', 0.25)
                if 'other' in st().get('keys', ''): return True
    ok('a click on a link opens that page in its place', sweep(), st()); H.types('\x7f', 1); ok('Backspace comes back', st().get('home') == '1' and 'other' not in st().get('keys', ''), st())
    H.types('j', 0.5); H.types('\r', 0.5); until(lambda: st()['editing'] == '1'); H.types('for the phantom', 0.5); H.types('\r', 0.5); until(lambda: st()['editing'] == '0' and st()['drafts'] == '1'); H.types('yes or no', 1); ok('plain letters answer nothing through ph either', not notes.exists() and st()['screen'] == 'entry', st())
    H.types('\x01\x01', .5); until(lambda: st().get('lit') == '1', 4); ok('C-a pressed twice reaches the board, and the buttons light', st().get('lit') == '1', st()); H.types('\r', 2); until(notes.exists); t = notes.read_text() if notes.exists() else ''
    ok('a comment arrives in the file for the phantom, with its entry and line', 'The three spikes are finished' in t and 'line ' in t and 'for the phantom' in t and not t.startswith(' '), t)
    ok('and the board goes on with the next entry', st()['id'] == 'logo', st())
finally: H.close()
print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
