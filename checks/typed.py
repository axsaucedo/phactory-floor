#!/usr/bin/env python3
"""Whoever goes on writing after a comment has ended, by Enter or by a click on the way back, sends nothing with it: an o in the next word is no key, and an n no answer.
A click on the page does not end it, and the words go on in it.
Only C-a and then o, y or n sends."""
import shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import hand
WORDS = 'the round lantern goes to the left of'; PAGE, BACK = (f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m' for x, y in ((300, 700), (30, 12)))   # in pixels: low on the page, and the way back to the list
def play(name, end, then, pace, sends, pick=None):
    d = hand.TMP / f'typed-{name.replace(" ", "-")}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
    h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); h.does('\r'); h.does(WORDS); h.does(end, 600)
    for c in then: h.send(c); h.take(pace, quiet=pace)
    h.settle(1200); says = (d / 'sent-to-the-phantom.txt'); words = [WORDS + (then if end == PAGE else '')]; hand.until(h, lambda: [c['text'] for c in hand.entry(d, 'logo')['answer']['comments']] == words)   # it is written down a little later
    sends and hand.until(h, lambda: says.exists() and says.read_text(), 9); s = h.state(); sent = says.read_text() if says.exists() else ''; a = hand.entry(d, 'logo')['answer']; h.kill()
    good = bool(sent) == sends and [c['text'] for c in a['comments']] == words and (a['yes'] or {}).get('is') == pick
    print('ok  ' if good else 'FAIL', name, '' if good else (s, sent, a), flush=True); return None if good else name
def moves(name, at, keys, word):
    """In the page a w goes to the next word, also quickly and beside a comment that is not sent. What is marked after it says where one stands."""
    d = hand.TMP / f'typed-{name.replace(" ", "-")}' / 'board'; shutil.rmtree(d.parent, ignore_errors=True); subprocess.run([sys.executable, str(hand.HERE / 'demo.py'), str(d)], check=True)
    h = hand.Hand(d, 100, 40, pictures=False); h.does('\r', 900); h.does('\r'); h.does('abc'); h.does('\r', 700)
    if at: h.does(at, 600)
    for c in keys: h.send(c); h.take(30, quiet=30)
    h.settle(800); s = h.state(); shown = (d / '.shown.txt').read_text(); h.does('v', 500); h.does('e', 500); h.does('\r', 600); h.does('here', 300); h.does('\r', 700)
    hand.until(h, lambda: any(c['text'] == 'here' for c in hand.entry(d, 'logo')['answer']['comments']), 15); a = hand.entry(d, 'logo')['answer']; got = [c['quote'] for c in a['comments'] if c['text'] == 'here']; h.kill()   # it is written down a little later
    good = got == [word] and s.get('screen') == 'entry' and 'had ended' not in shown + str(s)
    print('ok  ' if good else 'FAIL', name, '' if good else (got, s, a), flush=True); return None if good else name
MOVES = [('w three times', '0', 'www', 'the'), ('w b w', '0', 'wbw', 'sign'), ('w right after the comment', '', 'www', 'the')]
ALL = [('a click and one', PAGE, 'one or the other', 90, False), ('a click and another', PAGE, ' another one', 90, False), ('back and one', BACK, 'one or the other', 90, False), ('back and another', BACK, ' another one', 90, False), ('Enter and no', '\r', 'no, not that one', 120, False), ('Enter and only', '\r', 'only if it is blue', 60, False),
    ('Enter and to', '\r', 'to be sure of it', 200, False), ('Enter and add', '\r', 'add another one', 90, False), ('all at once', '\r', ['on second thought'], 60, False), ('C-a o sends', '\r', ['\x01\r'], 100, True), ('a single o sends nothing', '\r', 'o', 100, False), ('C-a y and an o behind it', '\r', ['\x01y', 'o'], 60, True, 'yes'), ('y and o at once', '\r', 'yo', 60, False), ('C-a y sends', '\r', ['\x01y'], 100, True, 'yes'), ('a single y sends nothing', '\r', 'y', 100, False), ('C-a n sends', '\r', ['\x01n'], 100, True, 'no'), ('a single n sends nothing', '\r', 'n', 100, False), ('Enter and yes', '\r', 'yes, the blue one', 90, False), ('Enter and not', '\r', 'not that one', 120, False), ('o and a key that is no letter', '\r', ['\x01\r\x1b[B'], 60, True), ('moving and then o', '\r', ['j', 'k', 'j', '', '', '', '', '\x01\r'], 100, True)]
if __name__ == '__main__':
    # Each has a program of its own, and the state file of a program is named by the process that began it.
    if len(sys.argv) > 1: sys.exit(next(f(*x) for f, xs in ((play, ALL), (moves, MOVES)) for x in xs if x[0] == sys.argv[1]) is not None)
    def one(x): r = subprocess.run([sys.executable, __file__, x[0]], capture_output=True, text=True); print((r.stdout + r.stderr[-600:]).strip(), flush=True); return x[0] if r.returncode else None
    with ThreadPoolExecutor(3) as pool: bad = [b for b in pool.map(one, ALL + MOVES) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
