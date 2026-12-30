#!/usr/bin/env python3
"""The line at the foot stands on whichever card is open. When an answer to the lamp does not get in while the door is open, that line names the lamp and no key:
C-a y there says yes to the door. Each case plays these steps with real keys, in a Floor and with a ph of its own."""
import re, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor
import hand
from at_key import SUMMARY, Floor, bar, lacks
LAMP, DOOR = 'Which lamp comes next?', 'May the door be green?'
ENTER = ('--enter', 'shop', 'yes, hang it', 'no, wait')
# Of each: the card, what ph says to the yes for the lamp, what the foot says then, and the key that the row of the lamp names.
CASES = {
    'silent': ((), None, 'it may have gone out already', 'press once more'),
    'refused': ((), 'cannot write the file; nothing was sent', 'cannot write the file', 'send it again'),
    'no proof': (ENTER, 'ph has seen no key of the host user on the Phactory Floor just now; nothing was answered', "your yes didn't arrive as yours", 'press y once more'),
    'no proof later': ((), '', "your yes didn't arrive as yours", 'press y once more'),
}
def play(name, row=False):
    more, err, says, key = CASES[name]; f = Floor(name.replace(' ', '-') + '-row' * row); f.add(*more, title=LAMP); go = threading.Event()
    r = hand.store(f.d, 'add', 'door', '--title', DOOR, '--project', 'shop', '--kind', 'decision', '--summary', SUMMARY, '--yes', 'It is painted green.', '--no', 'It stays brown.', **f.more); assert not r.returncode, r.stderr
    def then(j):
        mine = j.get('op') == 'enter' and j.get('text') != 'ready' or j.get('op') == 'floor' and LAMP in j.get('text', '')
        if err == '' or not mine: return f.take(j)
        go.wait(60); return {'ok': False, 'err': err or 'too late'}
    f.ph.then = then; f.start(); there = lambda id: f.until(lambda: (f.h.state().get('screen'), f.h.state().get('id')) == ('entry', id))
    f.h.to('lamp'); f.h.does('\r', 700); f.ok('1. the lamp is open, and C-a y says yes to it', there('lamp'), f.h.state()); f.h.does('\x01y', 300)
    if err == '': f.until(lambda: 'it has arrived' in f.row()); f.h.settle(1500)
    f.h.to('door'); f.h.does('\r', 700); f.ok('2. the door is opened meanwhile', there('door') and says not in bar(f), f.h.state())
    if err: go.set()
    if err == '': lacks(f)
    f.ok('3. the answer to the lamp did not get in, and the foot of the door says something of it', f.until(lambda: says in bar(f) or LAMP in bar(f), 40), bar(f)); f.h.settle(900); foot = bar(f)
    print(f'    at the foot of the door: {foot}'); f.ok('the door is still open', there('door'), f.h.state()); f.ok('the foot of the door says which card that is', LAMP in foot and says in foot, foot); f.ok('and no key, which would answer the door', not re.search('press |once more|send it again', foot), foot)
    # NOT COVERED: the row after the door was answered. There the reason of a refused answer is gone, since the board keeps only the last one and any
    # answer empties it (self.refused). The row says '1 not sent' then, without why. So the row is looked at here, before that.
    if row:
        f.h.does('\x7f', 700); f.ok('the row of the lamp says the key', f.until(lambda: key in f.row()), f.row()); bad = f.end(); go.set(); return bad
    had = f.got(); f.h.does('\x01y', 900); f.until(lambda: DOOR in f.got()[len(had):]); new = f.got()[len(had):]; f.ok('4. C-a y there is a yes to the door, and not to the lamp', DOOR in new and 'Yes: It is painted green.' in new and LAMP not in new, new)
    bad = f.end(); go.set(); return bad
if __name__ == '__main__':
    if len(sys.argv) > 1: sys.exit(bool(play(sys.argv[1], len(sys.argv) > 2)))
    def one(n): r = subprocess.run([sys.executable, __file__, *n], capture_output=True, text=True); n = ', '.join(n); print(f'-- {n}\n{(r.stdout + r.stderr[-900:]).strip()}', flush=True); return n if r.returncode else None
    with ThreadPoolExecutor(8) as pool: bad = [b for b in pool.map(one, [(n, *more) for n in CASES for more in ((), ('the row',))]) if b]
    print('failed:', ', '.join(bad) or 'none'); sys.exit(bool(bad))
